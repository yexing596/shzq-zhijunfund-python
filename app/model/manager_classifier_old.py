# -*- coding: utf-8 -*-
"""
Created on Sat Nov 21 14:18:10 2020

@author: shau
"""

from __future__ import division
from app.utils import *
import pandas as pd
import numpy as np
from pandas.tseries.offsets import DateOffset
import os
from app.common.log import logger


def read_managed_funds(**kwargs):
    '''
    Select funds managed by given managers in given types,
    both currently and historically.

    Manager_list and type_list shall both be lists of int.
    If *_list is not passed, all valid records will be selected.

    This version of manager index is based on fund types from
    zhijunfund.fund_types instead of FundTypeCode in JYDB.MF_FundArchives.
    '''
    # Type: 1-契约型封闭式，2-开放式，3-LOF，4-ETF，6-创新型封闭式，
    #       7-开放式(带固定封闭期)，8-ETF联接基金
    # type_list: 1-股票型，2-混合型，3-债券型，4-货币型，5-QDII，
    #            6-指数型，7-ETF联接，8-理财型，9-FOF，10-分级基金，
    #            11-保本型

    if 'manager_list' in kwargs:
        sub1 = 'and fm.PersonalCode in ' + \
               str(tuple(kwargs['manager_list'])).replace(',)', ')')
    else:
        sub1 = ''

    if 'type_list' in kwargs:
        sub2 = 'and ft.first_class_code in ' + \
               str(tuple(kwargs['type_list'])).replace(',)', ')')
    else:
        sub2 = ''

    query = '''
            select distinct fm.InnerCode, fm.PersonalCode, fm.Name,
            fm.AccessionDate as BeginDate,fm.DimissionDate as EndDate,
            MF.Type, ft.first_class_code, ft.second_class_code, ft.third_class_code
            from MF_FundManagerNew fm
            inner join MF_FundArchives MF on fm.InnerCode = MF.InnerCode
            inner join zhijunfund.fund_type_orig ft on MF.InnerCode=ft.InnerCode
            where fm.postname = 1
            %s
            %s
            ''' % (sub1, sub2)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    # under current settings, manager_type is no longer needed for topsis ratings
    # for the classification purpose only, all funds should be included. 20210112.
    # data = data.query("Type in [2, 3, 4, 8]")  # to be consistent with current setting
    data = data.drop(columns=['Type'])

    # If second_class_code=3, change first_class_code from 2 to 3.
    data.loc[data['third_class_code'].isin([101010, 101020, 161010]), 'first_class_code'] = 1
    data.loc[data['third_class_code'].isin([111010, 111020, 111040, 162010]), 'first_class_code'] = 2
    data.loc[data['third_class_code'].isin([111030, 121040, 121050, 121060, 121020, 121030, 163010]), 'first_class_code'] = 3
    data.loc[data['first_class_code'] == 13, 'first_class_code'] = 4
    data.loc[data['first_class_code'] == 14, 'first_class_code'] = 5
    data.loc[data['second_class_code'].isin([1020, 1120, 1220]), 'first_class_code'] = 6
    data.loc[data['first_class_code'] == 15, 'first_class_code'] = 9

    data = data.drop(columns=['second_class_code', 'third_class_code', 'Type'])

    return data


def read_fundsize_managed(start_date, **kwargs):
    '''
    Pass in optional kwarg (fund_list=[*InnerCode*])
    or (end_date='YYYY-mm-dd')
    to limit the search scope.
    '''

    if 'fund_list' in kwargs:
        sub_1 = 'and nv.InnerCode in ' + \
                str(tuple(kwargs['fund_list'])).replace(',)', ')')
    else:
        sub_1 = ''

    if 'end_date' in kwargs:
        sub_2 = 'and nv.EndDate<=\'' + str(kwargs['end_date']) + '\''
    else:
        sub_2 = ''

    query = """
            select distinct nv.InnerCode, nv.EndDate, nv.NV, 
                            fnv.NVRDailyGrowthRate/100 ret
            from MF_NetValue nv
            inner join
            MF_FundNetValueRe fnv
            on nv.InnerCode=fnv.InnerCode
            and nv.EndDate=fnv.TradingDay
            where nv.EndDate>='%s'
            %s
            %s
            order by EndDate asc
            """ % (start_date, sub_1, sub_2)

    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return data


# It is recommended to use this module directly for initialization
# by moving quarter_end to be the input param
# and looping through all quarter-end dates needed.
def manager_classifier_stockbond(data, threshold_2, threshold_3):
    assert (threshold_2 >= 0.5 and threshold_3 >= 0.5), \
        "threshold_* is presumed to be larger than or equal to 0.5"

    # count types for each manager
    type_count = data.groupby('PersonalCode').apply(lambda x: x['manager_type'].count())

    # single-type managers
    type_1 = data[data['PersonalCode'].isin(type_count[type_count == 1].index)]

    # double-type managers
    type_2 = data[data['PersonalCode'].isin(type_count[type_count == 2].index)].copy()
    type_2['total_size'] = type_2['size'].groupby(type_2['PersonalCode']).transform('sum')
    type_2['weight'] = type_2['size'] / type_2['total_size']
    type_2 = type_2[type_2['weight'] > threshold_2]

    # triple-type managers
    type_3 = data[data['PersonalCode'].isin(type_count[type_count == 3].index)].copy()
    type_3['total_size'] = type_3['size'].groupby(type_3['PersonalCode']).transform('sum')
    type_3['weight'] = type_3['size'] / type_3['total_size']
    type_3 = type_3[type_3['weight'] > threshold_3]

    result = type_1.append(type_2.append(type_3), sort=True) \
        [['PersonalCode', 'Name', 'TradingDay', 'manager_type']].reset_index(drop=True)
    # managers requiring manual inspection
    residual = data[~data['PersonalCode'].isin(result['PersonalCode'].tolist())]. \
        sort_values('PersonalCode').reset_index(drop=True)
    residual['weight'] = (residual['size'] /
                          residual.groupby('PersonalCode')['size'].transform('sum'))
    residual = residual[['PersonalCode', 'Name', 'TradingDay',
                         'size', 'weight', 'manager_type']]

    print("Unclassified: %s"
          % (residual['PersonalCode'].unique().shape[0]))

    # DbHandleUtil.save('fund_manager_type_topsis', result)
    return result, residual
    # pass


def manager_classifier(s_date, threshold_2, threshold_3):
    # designed to be month-end trading dates, i.e. monthly updating
    end_date = pd.to_datetime(s_date) - pd.offsets.MonthEnd(1)
    result = pd.DataFrame()

    # note: type[4,8,9,10] are defined as non_types (not rated), and are only
    # included for labelling purposes: some managers only manager non_types funds.
    # If a manager is in charge of any of the following fund_types:
    # equity, bond, index, qdii,
    # their manager_type will be determined only based on NVs of these 4 types of funds.
    managed_funds = read_managed_funds(type_list=[10, 11, 12, 13, 14, 15, 16])
    managed_funds['EndDate'] = managed_funds['EndDate']. \
        fillna(pd.to_datetime('today').normalize())
    managed_funds = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                  (managed_funds['EndDate'] > end_date)]

    fund_list = managed_funds['InnerCode'].unique().tolist()

    start_date = (end_date - DateOffset(months=4)). \
        strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date,
                                     end_date=end_date.strftime('%Y-%m-%d'),
                                     fund_list=fund_list)
    size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV']. \
        apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

    size_ret = size_ret[size_ret.EndDate == size_ret.EndDate.max()]
    managed_funds = managed_funds[['InnerCode', 'PersonalCode', 'Name', 'first_class_code']]
    # newly opened funds might not have NV
    res = managed_funds.merge(size_ret, on='InnerCode', how='inner')

    # merge fund_type 1&2 to manager_type 1;
    # merge fund_type 6&7 to manager_type 6;
    # change fund_type 3 to manager_type 2.
    res['first_class_code'] = res['first_class_code'].replace([2, 3], [1, 2])
    res = res[['PersonalCode', 'Name', 'EndDate', 'NV', 'first_class_code']].copy()
    # note: transform('sum') will be 0.0 if all summands are NaN
    res['size'] = res.groupby(['PersonalCode', 'first_class_code'])['NV'].transform('sum')
    res = res.drop(columns=['NV'])
    res = res.drop_duplicates(subset=['PersonalCode', 'first_class_code'])
    res = res[res['size'] != 0]
    res = res.rename(columns={'EndDate': 'TradingDay', 'first_class_code': 'manager_type'})

    # 1. take non_type
    # note: non_type refers to 4-货币型，8-理财型，9-FOF，10-分级基金
    res['special'] = res['manager_type'].isin([4, 9, 12])  # tag for non_type
    special = res.groupby('PersonalCode')['special'].all()
    non_list = special[special].index.tolist()
    tmp = res[res['PersonalCode'].isin(non_list)]\
        [['PersonalCode', 'Name', 'TradingDay', 'manager_type', 'size']].copy()

    tmp['total_size'] = tmp.groupby('PersonalCode')['size'].transform('sum')
    tmp['weight'] = tmp['size'] / tmp['total_size']
    # keep the manager_type with the highest weight
    tmp = tmp[tmp['weight'] == tmp.groupby('PersonalCode')['weight'].transform('max')]
    tmp = tmp[['PersonalCode', 'Name', 'TradingDay', 'manager_type']]
    # mostly redundant, but needed in case there are several equally highest weights.
    tmp.drop_duplicates(subset=['PersonalCode'], inplace=True)
    result = result.append(tmp)

    # 2. del all non_type
    res = res[~res['manager_type'].isin([4, 9, 12])].copy()
    # note:  weight resetting is to be repeated each time some manager_type is deleted.
    res['total_size'] = res.groupby('PersonalCode')['size'].transform('sum')
    res['weight'] = res['size'] / res['total_size']

    # 3. take qd_type
    qd_list = res[(res['manager_type'] == 5)
                  & (res['weight'] > 0.5)] \
        ['PersonalCode'].unique().tolist()

    # 4. weight - set type (0.5)
    tmp = res[res['PersonalCode'].isin(qd_list)] \
        [['PersonalCode', 'Name', 'TradingDay', 'manager_type']].copy()
    tmp['manager_type'] = 5
    tmp.drop_duplicates(subset=['PersonalCode'], inplace=True)
    result = result.append(tmp)

    # 5. del all qd_type
    # note: first, here all records related to managers in qd_list are removed,
    # second, all fund_type-5 fund records are removed.
    # This removal process is therefore different to step 2.
    # Same applies to "del all index_type" below.
    res = res[~res['PersonalCode'].isin(qd_list)]
    res = res[~res['manager_type'].isin([5])].copy()
    # note:  weight resetting is to be repeated each time some manager_type is deleted.
    res['total_size'] = res.groupby('PersonalCode')['size'].transform('sum')
    res['weight'] = res['size'] / res['total_size']

    # 6. take index_type
    index_list = res[(res['manager_type'] == 6)
                     & (res['weight'] > 0.5)] \
        ['PersonalCode'].unique().tolist()

    # 7. weight - set type (0.5)
    tmp = res[res['PersonalCode'].isin(index_list)] \
        [['PersonalCode', 'Name', 'TradingDay', 'manager_type']].copy()
    tmp['manager_type'] = 6
    tmp.drop_duplicates(subset=['PersonalCode'], inplace=True)
    result = result.append(tmp)

    # 8. del all index_type
    res = res[~res['PersonalCode'].isin(index_list)]
    res = res[~res['manager_type'].isin([6])].copy()

    # 9. take all rest (stock/mixed/bond)
    res = res[['PersonalCode', 'Name', 'TradingDay',
               'size', 'manager_type']]

    # 10. original classifier
    tmp, residual = manager_classifier_stockbond(res, threshold_2, threshold_3)
    result = result.append(tmp)

    return result, residual


# Note: this is a previous version that uses quarterly manual classification.
def init_run():
    for i in range(76):
        s_date = pd.to_datetime('2021-07-01') - pd.offsets.MonthBegin(i*3)
        res, residual = manager_classifier(s_date, 0.5, 0.5)
        res['if_manual'] = 0

        # duplicity check
        if res.duplicated(subset=['TradingDay', 'PersonalCode']).any():
            print('Found duplicates.')
        else:
            DbHandleUtil.save('fund_manager_type_topsis', res)
            print(str(s_date) + 'finished \n')

    # add manual classification for 2020-09-30
    res, residual = manager_classifier('2021-07-01', 0.5, 0.5)
    res['if_manual'] = 0
    # change the path if run on the server
    manual_class = pd.read_excel('manual_classification_20200930.xlsx',
                                 index_col=None, na_values=['NA'],
                                 usecols="B:H")
    manual_class = manual_class[manual_class.if_pick == 1]
    manual_class['if_manual'] = 1

    res = res.append(manual_class[['PersonalCode', 'Name',
                                   'TradingDay', 'manager_type',
                                   'if_manual']]).reset_index(drop=True)
    # duplicity check
    if res.duplicated(subset=['TradingDay', 'PersonalCode']).any():
        print('Found duplicates.')
    else:
        DbHandleUtil.save('fund_manager_type_topsis', res)

    pass


# Example: run on the 1st quarter of 2021 for "2020-12-31".
# Note: although in DB, only quarterly records are saved, this is run on a monthly basis;
# that is, any changes within a quarter are caught in monthly updates.
def quarterly_run():
    """
    note: manual_classification.xlsx will always be read as an overlay,
    clear the content or delete the file if no manual modification is needed.
    manual_classification.xlsx structure:
    PersonalCode: int
    Name: str (for reference only)
    manager_type: int
    """
    s_date = pd.to_datetime('today').normalize() - pd.offsets.QuarterEnd(1)
    # s_date is added one day for compatibility
    res, residual = manager_classifier((s_date + DateOffset(days=1)), 0.5, 0.5)
    res['if_manual'] = 0

    # rerun the whole function if needed to apply the manual classification overlay.
    # The xls file should be in the same directory!
    # Also note: only xls files are readable by xlrd.
    # About the path to manual_classification.xls:
    # note that os.getcwd() returns '.../fundrating-python/' if called via Flask,
    # but '.../fundrating-python/app/model/' if called locally.
    if os.path.isfile('app/model/manual_classification.xls'):
        manual_class = pd.read_excel('app/model/manual_classification.xls',
                                     index_col=None)
        manual_class = manual_class.dropna()
        manual_class = manual_class.rename(columns={'manager_code': 'PersonalCode',
                                                    'manager_name': 'Name'})
        manual_class = manual_class.drop_duplicates(subset='PersonalCode')
        manual_class['if_manual'] = 1
        manual_class['TradingDay'] = s_date

        change_list = res[res['PersonalCode'].isin(
            manual_class['PersonalCode'].tolist())]['PersonalCode'].tolist()
        res = res[~res['PersonalCode'].isin(change_list)]
        manual_class = manual_class[manual_class['PersonalCode'].isin(change_list)]

        res = res.append(manual_class[['PersonalCode', 'Name',
                                       'TradingDay', 'manager_type',
                                       'if_manual']]).reset_index(drop=True)
    # duplicity check
    if res.duplicated(subset=['TradingDay', 'PersonalCode']).any():
        print('Found duplicates.')
    else:
        DbHandleUtil.save('fund_manager_type_topsis', res)

    pass


# archive. to be deleted...
def quarterly_prerun():
    # Generate xlsx file for manual classification.
    # use manual classification in last period for reference
    # change the path accordingly!
    s_date = pd.to_datetime('today')
    res, residual = manager_classifier(s_date, 0.8, 0.5)

    manual_class_tmp = pd.read_excel('manual_classification_20200930.xlsx',
                                 index_col=None, na_values=['NA'],
                                 usecols="B:H")
    manual_class_tmp = manual_class_tmp[manual_class_tmp.if_pick == 1]\
        [['PersonalCode', 'manager_type']].\
        rename(columns={'manager_type': 'prev_type'})
    # the order of columns needs to be fixed so that quarterly_run()
    # can be run without modifications.
    residual['if_pick'] = None
    residual = residual.merge(manual_class_tmp, on='PersonalCode', how='left')
    residual['prev_type'] = residual['prev_type'].map({1: '1', 2: '2', np.nan: 'NA'})
    residual.to_excel('manual_classification_20201231.xlsx')

    pass


if __name__ == '__main__':
    # quarterly_run()

    pass
