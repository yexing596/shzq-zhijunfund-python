# -*- coding: utf-8 -*-
"""
Created on Sat Nov 21 14:18:10 2020

@author: shau
"""

from __future__ import division
from app.utils import *
import pandas as pd
from pandas.tseries.offsets import DateOffset
import os
from app import extensions


def read_managed_funds(**kwargs):
    """
    Select funds managed by given managers in given types,
    both currently and historically.

    Manager_list and type_list shall both be lists of int.
    If *_list is not passed, all valid records will be selected.

    This version of manager index is based on fund types from
    zhijunfund.fund_types instead of FundTypeCode in JYDB.MF_FundArchives.
    """
    # type_list: 1-股票型，2-混合型，3-债券型，4-货币市场基金，5-QDII，
    #            6-指数型，7-ETF联接，8-理财型，9-FOF，10-分级基金，
    #            11-保本型

    if 'manager_list' in kwargs:
        sub1 = 'and fm.manager_code in ' + \
               str(tuple(kwargs['manager_list'])).replace(',)', ')')
    else:
        sub1 = ''

    if 'type_list' in kwargs:
        sub2 = 'and ft.first_class_code in ' + \
               str(tuple(kwargs['type_list'])).replace(',)', ')')
    else:
        sub2 = ''

    query = '''
            select distinct mf.fund_code secucode, mf.manager_code, mf.manager_name,
            mf.accession_date as begin_date, mf.dimission_date as end_date,
            ft.first_class_code, ft.second_class_code, ft.third_class_code
            from manager_funds mf
            inner join fund_information fi on mf.fund_code = fi.SecuCode
            inner join fund_type_orig ft on fi.SecuCode = ft.secucode
            where mf.post_name = 1
            %s
            %s
            ''' % (sub1, sub2)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    # If second_class_code=3, change first_class_code from 2 to 3,
    # that is, pianzhaihunhe is treated as bond fund for manager classification.
    data.loc[data['third_class_code'].isin([101010, 101020, 161010]), 'first_class_code'] = 1
    data.loc[data['third_class_code'].isin([111010, 111020, 111040, 162010]), 'first_class_code'] = 2
    data.loc[data['third_class_code'].isin([111030, 121040, 121050, 121060, 121020, 121030, 163010]), 'first_class_code'] = 3
    data.loc[data['first_class_code'] == 13, 'first_class_code'] = 4
    data.loc[data['first_class_code'] == 14, 'first_class_code'] = 5
    data.loc[data['second_class_code'].isin([1020, 1120, 1220]), 'first_class_code'] = 6
    data.loc[data['first_class_code'] == 15, 'first_class_code'] = 9

    data = data.drop(columns=['second_class_code', 'third_class_code'])

    return data


def read_fundsize_managed(start_date, end_date, **kwargs):
    '''
    Pass in optional kwarg (fund_list=[*secucode*])
    to limit the search scope.
    '''

    if 'fund_list' in kwargs:
        sub_1 = 'and secucode in ' + \
                str(tuple(kwargs['fund_list'])).replace(',)', ')')
    else:
        sub_1 = ''

    query = """
            select distinct secucode, report_date, size
            from fund_size
            where report_date >= '%s'
            and report_date <= '%s'
            %s
            order by report_date asc
            """ % (start_date, end_date, sub_1)

    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data


# It is recommended to use this module directly for initialization
# by moving quarter_end to be the input param
# and looping through all quarter-end dates needed.
def manager_classifier_stockbond(data, threshold_2, threshold_3):
    assert (threshold_2 >= 0.5 and threshold_3 >= 0.5), \
        "threshold_* is presumed to be larger than or equal to 0.5"

    # count types for each manager
    type_count = data.groupby('manager_code').apply(lambda x: x['manager_type'].count())

    # single-type managers
    type_1 = data[data['manager_code'].isin(type_count[type_count == 1].index)]

    # double-type managers
    type_2 = data[data['manager_code'].isin(type_count[type_count == 2].index)].copy()
    type_2['total_size'] = type_2['size'].groupby(type_2['manager_code']).transform('sum')
    type_2['weight'] = type_2['size'] / type_2['total_size']
    type_2 = type_2[type_2['weight'] > threshold_2]

    # triple-type managers
    type_3 = data[data['manager_code'].isin(type_count[type_count == 3].index)].copy()
    type_3['total_size'] = type_3['size'].groupby(type_3['manager_code']).transform('sum')
    type_3['weight'] = type_3['size'] / type_3['total_size']
    type_3 = type_3[type_3['weight'] > threshold_3]

    result = type_1.append(type_2.append(type_3), sort=True) \
        [['manager_code', 'manager_name', 'end_date', 'manager_type']].reset_index(drop=True)
    # managers requiring manual inspection
    residual = data[~data['manager_code'].isin(result['manager_code'].tolist())]. \
        sort_values('manager_code').reset_index(drop=True)
    residual['weight'] = (residual['size'] /
                          residual.groupby('manager_code')['size'].transform('sum'))
    residual = residual[['manager_code', 'manager_name', 'end_date',
                         'size', 'weight', 'manager_type']]

    print("Unclassified: %s"
          % (residual['manager_code'].unique().shape[0]))

    # DbHandleUtil.save('fund_manager_type_topsis', result)
    return result, residual
    # pass


def manager_classifier(s_date, threshold_2, threshold_3):
    # designed to be month-end trading dates, i.e. monthly updating
    end_date = pd.to_datetime(s_date) - pd.offsets.MonthEnd(1)
    result = pd.DataFrame()

    # note: type[4,9,12] are defined as non_types (not rated), and are only
    # included for labelling purposes: some managers only manager non_types funds.
    # If a manager is in charge of any of the following fund_types:
    # equity, bond, index, qdii,
    # their manager_type will be determined only based on NVs of these 4 types of funds.
    managed_funds = read_managed_funds(type_list=[10, 11, 12, 13, 14, 15, 16])
    managed_funds['end_date'] = managed_funds['end_date']. \
        fillna(pd.to_datetime('today').normalize())
    managed_funds = managed_funds[(managed_funds['begin_date'] <= end_date) &
                                  (managed_funds['end_date'] > end_date)]
    fund_list = managed_funds['secucode'].unique().tolist()

    start_date = (end_date - DateOffset(months=4)).strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date,
                                     end_date,
                                     fund_list=fund_list)
    size_ret = size_ret.groupby('secucode')\
        .apply(lambda x: x[x['report_date'] == x['report_date'].max()])\
        .reset_index(drop=True)
    # for compatibility reason, all latest report_dates for each secucode are set to be quarter end
    size_ret['report_date'] = end_date.strftime("%Y-%m-%d")

    managed_funds = managed_funds[['secucode', 'manager_code', 'manager_name', 'first_class_code']]
    # newly opened funds might not have NV
    res = managed_funds.merge(size_ret, on='secucode', how='inner')

    # merge fund_type 1&2 to manager_type 1;
    # merge fund_type 6&7 to manager_type 6;
    # change fund_type 3 to manager_type 2.
    res['first_class_code'] = res['first_class_code'].replace([2, 3], [1, 2])
    res = res[['manager_code', 'manager_name', 'report_date', 'size', 'first_class_code']].copy()
    # note: transform('sum') will be 0.0 if all summands are NaN
    res['size'] = res.groupby(['manager_code', 'first_class_code'])['size'].transform('sum')
    # res = res.drop(columns=['size'])
    res = res.drop_duplicates(subset=['manager_code', 'first_class_code'])
    res = res[res['size'] != 0]
    res = res.rename(columns={'report_date': 'end_date', 'first_class_code': 'manager_type'})

    # 1. take non_type
    # note: non_type refers to 4-货币市场基金，9-FOF，12-REITs
    res['special'] = res['manager_type'].isin([4, 9, 12])  # tag for non_type
    special = res.groupby('manager_code')['special'].all()
    non_list = special[special].index.tolist()
    tmp = res[res['manager_code'].isin(non_list)]\
        [['manager_code', 'manager_name', 'end_date', 'manager_type', 'size']].copy()

    tmp['total_size'] = tmp.groupby('manager_code')['size'].transform('sum')
    tmp['weight'] = tmp['size'] / tmp['total_size']
    # keep the manager_type with the highest weight
    tmp = tmp[tmp['weight'] == tmp.groupby('manager_code')['weight'].transform('max')]
    tmp = tmp[['manager_code', 'manager_name', 'end_date', 'manager_type']]
    # mostly redundant, but needed in case there are several equally highest weights.
    tmp.drop_duplicates(subset=['manager_code'], inplace=True)
    result = result.append(tmp)

    # 2. del all non_type
    res = res[~res['manager_type'].isin([4, 9, 12])].copy()
    # note:  weight resetting is to be repeated each time some manager_type is deleted.
    res['total_size'] = res.groupby('manager_code')['size'].transform('sum')
    res['weight'] = res['size'] / res['total_size']

    # 3. take qd_type
    qd_list = res[(res['manager_type'] == 5)
                  & (res['weight'] > 0.5)] \
        ['manager_code'].unique().tolist()

    # 4. weight - set type (0.5)
    tmp = res[res['manager_code'].isin(qd_list)] \
        [['manager_code', 'manager_name', 'end_date', 'manager_type']].copy()
    tmp['manager_type'] = 5
    tmp.drop_duplicates(subset=['manager_code'], inplace=True)
    result = result.append(tmp)

    # 5. del all qd_type
    # note: first, here all records related to managers in qd_list are removed,
    # second, all fund_type-5 fund records are removed.
    # This removal process is therefore different to step 2.
    # Same applies to "del all index_type" below.
    res = res[~res['manager_code'].isin(qd_list)]
    res = res[~res['manager_type'].isin([5])].copy()
    # note:  weight resetting is to be repeated each time some manager_type is deleted.
    res['total_size'] = res.groupby('manager_code')['size'].transform('sum')
    res['weight'] = res['size'] / res['total_size']

    # 6. take index_type
    index_list = res[(res['manager_type'] == 6)
                     & (res['weight'] > 0.5)] \
        ['manager_code'].unique().tolist()

    # 7. weight - set type (0.5)
    tmp = res[res['manager_code'].isin(index_list)] \
        [['manager_code', 'manager_name', 'end_date', 'manager_type']].copy()
    tmp['manager_type'] = 6
    tmp.drop_duplicates(subset=['manager_code'], inplace=True)
    result = result.append(tmp)

    # 8. del all index_type
    res = res[~res['manager_code'].isin(index_list)]
    res = res[~res['manager_type'].isin([6])].copy()

    # 9. take all rest (stock/mixed/bond)
    res = res[['manager_code', 'manager_name', 'end_date',
               'size', 'manager_type']]

    # 10. original classifier
    tmp, residual = manager_classifier_stockbond(res, threshold_2, threshold_3)
    result = result.append(tmp)

    return result, residual


def init_run():
    for i in range(76):
        s_date = pd.to_datetime('2021-07-01') - pd.offsets.MonthBegin(i*3)
        res, residual = manager_classifier(s_date, 0.5, 0.5)
        res['if_manual'] = 0

        # rerun the whole function if needed to apply the manual classification overlay.
        # The xls file should be in the same directory!
        # Also note: only xls files are readable by xlrd.
        if os.path.isfile('app/model/manual_classification.xls'):
            manual_class = pd.read_excel('app/model/manual_classification.xls',
                                         index_col=None)
            manual_class = manual_class.dropna()
            manual_class = manual_class.drop_duplicates(subset='manager_code')
            manual_class['if_manual'] = 1
            manual_class['end_date'] = s_date

            change_list = res[res['manager_code'].isin(
                manual_class['manager_code'].tolist())]['manager_code'].tolist()
            res = res[~res['manager_code'].isin(change_list)]
            manual_class = manual_class[manual_class['manager_code'].isin(change_list)]

            res = res.append(manual_class[['manager_code', 'manager_name',
                                           'end_date', 'manager_type',
                                           'if_manual']]).reset_index(drop=True)
        # duplicity check
        if res.duplicated(subset=['end_date', 'manager_code']).any():
            print('Found duplicates.')
        else:
            res = res.rename(columns={'end_date': 'TradingDay',
                                      'manager_code': 'PersonalCode',
                                      'manager_name': 'Name'
                                      })
            DbHandleUtil.save('fund_manager_type_topsis', res)

    pass


def get_manager_assetallocation_by_date(date):
    try:
        query = """
        select manager_code, report_date, asset_type, ratio_asset
        from manager_assetallocation
        where report_date = '%s'
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
# Example: run on the 1st quarter of 2021 for "2020-12-31".

def manager_classifier_modify(date, res):
    data = get_manager_assetallocation_by_date(date)
    data = data.sort_values(by=['manager_code', 'ratio_asset'], ascending=[True, False])
    data = data.drop_duplicates(subset=['manager_code'], keep='first')
    res = res.merge(data[['manager_code', 'asset_type']], on='manager_code', how='left')
    res.loc[res['asset_type'] == '债券', 'manager_type'] = 2
    # res.loc[res['asset_type'] == '股票', 'manager_type'] = 2
    res.loc[res['asset_type'] == '银行存款', 'manager_type'] = 4
    res = res.drop('asset_type', axis=1)
    return res


def quarterly_run():
    """
    note: manual_classification.xlsx will always be read as an overlay,
    clear the content or delete the file if no manual modification is needed.
    manual_classification.xlsx structure:
    manager_code: int
    manager_name: str (for reference only)
    manager_type: int
    """
    s_date = pd.to_datetime('today').normalize() - pd.offsets.QuarterEnd(1)
    # s_date is added one day for compatibility
    res, residual = manager_classifier((s_date + DateOffset(days=1)), 0.5, 0.5)
    res['if_manual'] = 0
    res = manager_classifier_modify(s_date, res)
    # rerun the whole function if needed to apply the manual classification overlay.
    # The xls file should be in the same directory!
    # Also note: only xls files are readable by xlrd.
    # About the path to manual_classification.xls:
    # note that os.getcwd() returns '.../zhijunfund/' if called via Flask,
    # but '.../zhijunfund/app/model/' if called locally.
    if extensions.start_app:  # to adjust file path accordingly
        pathtofile = 'app/model/manual_classification.xls'
    else:
        pathtofile = 'manual_classification.xls'
    if os.path.isfile(pathtofile):
        manual_class = pd.read_excel(pathtofile, index_col=None)
        manual_class = manual_class.dropna()
        manual_class = manual_class.drop_duplicates(subset='manager_code')
        manual_class['if_manual'] = 1
        manual_class['end_date'] = s_date

        change_list = res[res['manager_code'].isin(
            manual_class['manager_code'].tolist())]['manager_code'].tolist()
        res = res[~res['manager_code'].isin(change_list)]
        manual_class = manual_class[manual_class['manager_code'].isin(change_list)]

        res = res.append(manual_class[['manager_code', 'manager_name',
                                       'end_date', 'manager_type',
                                       'if_manual']]).reset_index(drop=True)
    # duplicity check
    if res.duplicated(subset=['end_date', 'manager_code']).any():
        print('Found duplicates.')
    else:
        res = res.rename(columns={'end_date': 'TradingDay',
                         'manager_code': 'PersonalCode',
                         'manager_name': 'Name'})
        DbHandleUtil.save('fund_manager_type_topsis', res)

    pass


if __name__ == '__main__':
    # quarterly_run()

    pass
