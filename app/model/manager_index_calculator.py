# -*- coding: utf-8 -*-

from __future__ import division
import pandas as pd
from app.utils import *
from pandas.tseries.offsets import DateOffset
import numpy as np
from app.repository.fund_manager_information import get_all_managers


def read_managed_funds(**kwargs):
    """
    Select funds managed by given managers in given types,
    both currently and historically.

    Manager_list and type_list shall both be lists of int.
    If *_list is not passed, all valid records will be selected.

    This version of manager index is based on fund types from
    zhijunfund.fund_types instead of FundTypeCode in JYDB.MF_FundArchives.
    """
    # operate_type: 1-契约型封闭式，2-开放式，3-LOF，4-ETF，6-创新型封闭式，
    #       7-开放式(带固定封闭期)，8-ETF联接基金
    # type_list: 1-股票型，2-混合型，3-债券型，4-货币市场基金，5-QDII，
    #            6-指数型，7-ETF联接，8-短期理财债券基金，9-FOF，10-分级基金，
    #            11-保本型

    all_managers = get_all_managers()
    manager_codes = all_managers['manager_code'].tolist()
    n = len(manager_codes)
    k = int(n / 100)
    data = list()
    for i in range(0, k + 1):
        sub_list = manager_codes[100 * i: 100 * (i + 1)] if 100 * (i + 1) < n else manager_codes[100 * i: n]
        if len(sub_list) > 0:
            query = '''
                    select distinct mf.fund_code, mf.manager_code, mf.manager_name,
                    mf.accession_date as begin_date, mf.dimission_date as end_date,
                    fi.OperateType operate_type, ft.first_class_code, ft.second_class_code, ft.third_class_code
                    from manager_funds mf
                    inner join fund_information fi on mf.fund_code = fi.SecuCode
                    inner join fund_type_orig ft on fi.SecuCode = ft.secucode
                    where mf.post_name = 1
                    and ft.first_class_code in %s
                    and mf.manager_code in %s
                    ''' % (str(tuple(kwargs['type_list'])).replace(',)', ')'), str(tuple(sub_list)).replace(',)', ')'))
            df_manager_fund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            data.append(df_manager_fund)
    data = pd.concat(data, ignore_index=True, sort=False)
    data.loc[data['third_class_code'].isin([101010, 101020, 161010]), 'first_class_code'] = 1
    data.loc[data['third_class_code'].isin([111010, 111020, 111040, 162010]), 'first_class_code'] = 2
    data.loc[data['third_class_code'].isin([111030, 121040, 121050, 121060, 121020, 121030, 163010]), 'first_class_code'] = 3
    data.loc[data['first_class_code'] == 13, 'first_class_code'] = 4
    data.loc[data['first_class_code'] == 14, 'first_class_code'] = 5
    data.loc[data['second_class_code'].isin([1020, 1120, 1220]), 'first_class_code'] = 6
    data.loc[data['first_class_code'] == 15, 'first_class_code'] = 9
    data = data.query("operate_type in [2, 3, 4, 8]")  # to be consistent with current setting
    data = data.drop(columns=['operate_type'])

    return data


def read_fundsize_managed(start_date, **kwargs):
    """
    Pass in optional kwarg (fund_list=[*secucode*])
    or (end_date='YYYY-mm-dd')
    to limit the search scope.
    """

    if 'fund_list' in kwargs:
        sub_1 = 'and secucode in ' + \
                str(tuple(kwargs['fund_list'])).replace(',)', ')')
    else:
        sub_1 = ''

    if 'end_date' in kwargs:
        sub_2 = 'and end_date <= \'' + str(kwargs['end_date']) + '\''
    else:
        sub_2 = ''

    query1 = """
            select distinct secucode, report_date as end_date, size
            from fund_size
            where report_date >= '%s'
            %s
            order by report_date asc
            """ % (start_date, sub_1)
    data1 = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))

    query2 = """
            select distinct secucode, end_date, complex_log_return ret
            from mf_return
            where end_date >= '%s'
            %s
            %s
            order by end_date asc
            """ % (start_date, sub_1, sub_2)
    data2 = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))

    data = data1.merge(data2, on=['secucode', 'end_date'], how='outer')
    data = data.sort_values('end_date', ascending=True)
    data['size'] = data.groupby(['secucode'], sort=False)['size'].ffill()
    data = data.dropna()
    data['ret'] = np.exp(data['ret']) - 1

    return data


def define_first_class_manager_type(fund_type):
    if fund_type == 10:
        manager_type = 101
    elif fund_type == 11:
        manager_type = 102
    elif fund_type == 12:
        manager_type = 103
    elif fund_type == 13:
        manager_type = 104
    elif fund_type == 14:
        manager_type = 105
    elif fund_type == 15:
        manager_type = 109
    return manager_type


def get_manager_index(managed_funds, size_ret):
    result = pd.DataFrame()
    for pc in managed_funds.manager_code.unique().tolist():
        size_ret_final = pd.DataFrame()
        t_fil_tmp = managed_funds[managed_funds.manager_code == pc]

        for ic in t_fil_tmp['fund_code'].tolist():
            sdate = t_fil_tmp[t_fil_tmp.fund_code == ic]['begin_date'].iloc[0]
            edate = t_fil_tmp[t_fil_tmp.fund_code == ic]['end_date'].iloc[0]
            name = t_fil_tmp[t_fil_tmp.fund_code == ic]['manager_name'].iloc[0]
            size_ret_tmp = size_ret[(size_ret.secucode == ic) & \
                                    (size_ret.end_date >= sdate) & \
                                    (size_ret.end_date <= edate)].copy()
            size_ret_tmp['manager_code'] = pc
            size_ret_tmp['manager_name'] = name

            # weekly ret probe
            # find the first 3 dates that all have return data;
            # it is assumed that every date from the beginning of the 3 dates have daily return data.
            date_starter = size_ret_tmp['end_date'].min()
            while date_starter < size_ret_tmp['end_date'].max():
                ret_count = size_ret_tmp[(size_ret_tmp['end_date'] >= date_starter)
                             & (size_ret_tmp['end_date'] <= (date_starter + pd.DateOffset(days=2)))].shape[0]
                if ret_count == 3:
                    break
                else:
                    date_starter += pd.DateOffset(days=1)
            if date_starter <= (size_ret_tmp['end_date'].max() - pd.DateOffset(days=2)):
                size_ret_tmp = size_ret_tmp[size_ret_tmp['end_date'] >= date_starter]
                # second filter, in case some originally daily disclosing funds change to a lower frequency
                day_count = (size_ret_tmp['end_date'].max() - size_ret_tmp['end_date'].min()).days
                if size_ret_tmp.shape[0] < day_count / 2:
                    pass
                else:
                    size_ret_final = size_ret_final.append(size_ret_tmp)

        if size_ret_final.empty:
            continue
        index_raw = size_ret_final.sort_values('end_date').dropna()

        if index_raw.empty:
            continue

        # to avoid confusion, 'size_' is total size of managed funds for a manager and will be later renamed to 'size'
        index_raw['size_'] = index_raw['size'].groupby(index_raw['end_date']).transform('sum')

        tmp = index_raw.groupby('end_date') \
            .apply(lambda x: (x['ret'] * x['size'] / x['size'].sum()).sum()) \
            .to_frame(name='manager_return').reset_index()

        # add the column of fund innercodes for reference
        index_raw = index_raw.merge(index_raw.groupby('end_date'). \
                                    apply(lambda x: x['secucode'].unique().tolist()). \
                                    rename('fund_codes'), on='end_date')

        index_raw = index_raw[['end_date', 'manager_code', 'manager_name',
                               'size_', 'fund_codes']]. \
            drop_duplicates(subset=['end_date', 'manager_code'])
        index_raw = index_raw.merge(tmp, on='end_date', how='inner')
        index_raw['fund_codes'] = index_raw['fund_codes'].apply(lambda x: sorted(x))
        index_raw = index_raw.rename(columns={'size_': 'size'})

        result = result.append(index_raw)

    if result.empty:
        return pd.DataFrame()
    result = result[['manager_code', 'manager_name', 'end_date',
                     'manager_return', 'size', 'fund_codes']]

    return result


def init_run(if_composite=True, **kwargs):
    """
    Set if_composite to False when used for manager performance synopsis.

    Pass in type_list=[] to limit the scope of search;
    note that this is specifically for manager performance synopsis.
    """
    # data is saved on a yearly basis to avoid overloading.
    # note that a 13-month time series is read each time just to
    # ensure data integrity at overlapping periods.

    if 'type_list' in kwargs:
        type_list = kwargs['type_list']
    else:
        type_list = [10, 11, 12, 14, 15]

    managed_funds = read_managed_funds(type_list=type_list)
    managed_funds['end_date'] = managed_funds['end_date'] \
        .fillna(pd.to_datetime('today').normalize())
    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i*6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['begin_date'] <= end_date) &
                                          (managed_funds['end_date'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['begin_date'] < start_date), 'begin_date'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['end_date'] > end_date), 'end_date'] = end_date

        fund_list = managed_funds_tmp['fund_code'].unique().tolist()
        if len(fund_list) == 0:
            continue

        # to ensure size is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)

        res = get_manager_index(managed_funds_tmp, size_ret)
        if res.empty:
            return

        if if_composite:
            # one manager has only one composite index, hence manager_type not needed
            pass
        else:
            # set manager_type w.r.t. type_list (for manager performance synopsis)
            res['manager_type'] = define_first_class_manager_type(type_list[0])
            # res['manager_type'] = res['manager_type'].astype(int)

        # ensure data type to avoid problem with DbHandleUtil
        res['fund_codes'] = res['fund_codes'].astype('str')
        res = res.rename(columns={'manager_code': 'PersonalCode',
                                  'manager_name': 'Name',
                                  'end_date': 'TradingDay',
                                  'manager_return': 'manager_index_r',
                                  'fund_codes': 'fund_innercode'})
        res['if_fill'] = 0

        if if_composite:
            DbHandleUtil.save('fund_manager_index', res)
        else:
            DbHandleUtil.save('fund_manager_index_topsis', res)
        print('batch '+str(i)+' finished')

    pass


def daily_run(if_composite=True, **kwargs):
    """
    Set if_composite to False when used for manager performance synopsis.

    Pass in type_list=[] to limit the scope of search;
    note that this is specifically for manager performance synopsis.
    """
    # note: as a daily task, past 1 month's records will be updated
    # for each run, so that funds' latest sizes can be caught.

    if 'type_list' in kwargs:
        type_list = kwargs['type_list']
    else:
        type_list = [10, 11, 12, 14, 15]

    managed_funds = read_managed_funds(type_list=type_list)
    managed_funds['end_date'] = managed_funds['end_date'] \
        .fillna(pd.to_datetime('today').normalize())

    start_date = (pd.to_datetime('today') - DateOffset(months=1)) \
        .normalize()
    end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
    end_date = min(pd.to_datetime('today'), end_date).normalize()
    managed_funds_tmp = managed_funds[(managed_funds['begin_date'] <= end_date) &
                                      (managed_funds['end_date'] >= start_date)].copy()
    managed_funds_tmp.loc[(managed_funds_tmp['begin_date'] < start_date), 'begin_date'] = start_date
    managed_funds_tmp.loc[(managed_funds_tmp['end_date'] > end_date), 'end_date'] = end_date

    fund_list = managed_funds_tmp['fund_code'].unique().tolist()
    if len(fund_list) == 0:
        return

    # to ensure size is available at start_date
    start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
        .strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date_size,
                                     end_date=end_date.strftime('%Y-%m-%d'),
                                     fund_list=fund_list)

    res = get_manager_index(managed_funds_tmp, size_ret)

    if if_composite:
        # one manager has only one composite index, hence manager_type not needed
        pass
    else:
        # set manager_type w.r.t. type_list (for manager performance synopsis)
        res['manager_type'] = define_first_class_manager_type(type_list[0])
        # res['manager_type'] = res['manager_type'].astype(int)

    # ensure data type to avoid problem with DbHandleUtil
    res['fund_codes'] = res['fund_codes'].astype('str')
    res = res.rename(columns={'manager_code': 'PersonalCode',
                              'manager_name': 'Name',
                              'end_date': 'TradingDay',
                              'manager_return': 'manager_index_r',
                              'fund_codes': 'fund_innercode'})
    res['if_fill'] = 0

    if if_composite:
        DbHandleUtil.save('fund_manager_index', res)
    else:
        DbHandleUtil.save('fund_manager_index_topsis', res)

    pass


def init_run_first_class():
    for i in [10, 11, 12, 14, 15]:
        init_run(if_composite=False, type_list=[i])

    pass


def daily_run_first_class():
    for i in [10, 11, 12, 14, 15]:
        daily_run(if_composite=False, type_list=[i])
    print('daily batch finished (first_class)')

    pass


"""
The following is used for weighted average manager rating system via
inclusion of second_class_code.
Caveat: not all funds have second_class_code!
"""


def append_second_class_code(data):
    """
    Append second_class_code for all funds that have one.
    For the purpose of rating managers, only second_class_code
    from 1 to 6 is of interest; other second_class_codes are
    for research purposes.
    Note: not every fund has a second_class_code!
    """

    fund_list = data['fund_code'].unique().tolist()
    query = '''
            select distinct secucode as fund_code, second_class_code
            from fund_type_orig
            where secucode in %s
            and second_class_code is not null
            and second_class_code not in (19, 20)
            ''' % str(tuple(fund_list)).replace(',)', ')')
    data_code = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    res = data.merge(data_code, on='fund_code', how='left')
    res = res.dropna()  # or use right merge in the above step
    # for clarity in display
    res['second_class_code'] = res['second_class_code'].astype(int)

    return res


def get_manager_index_topsis(managed_funds, size_ret):
    result = pd.DataFrame()
    for pc in managed_funds.manager_code.unique().tolist():
        t_fil = managed_funds[managed_funds.manager_code == pc]

        for mt in t_fil.third_class_code.unique().tolist():
            size_ret_final = pd.DataFrame()
            t_fil_tmp = t_fil[t_fil.third_class_code == mt]

            for ic in t_fil_tmp['fund_code'].tolist():
                sdate = t_fil_tmp[t_fil_tmp.fund_code == ic]['begin_date'].iloc[0]
                edate = t_fil_tmp[t_fil_tmp.fund_code == ic]['end_date'].iloc[0]
                name = t_fil_tmp[t_fil_tmp.fund_code == ic]['manager_name'].iloc[0]
                size_ret_tmp = size_ret[(size_ret.secucode == ic) & \
                                        (size_ret.end_date >= sdate) & \
                                        (size_ret.end_date <= edate)].copy()
                size_ret_tmp['manager_code'] = pc
                size_ret_tmp['manager_name'] = name

                # weekly ret probe
                # find the first 3 dates that all have return data;
                # it is assumed that every date from the beginning of the 3 dates have daily return data.
                date_starter = size_ret_tmp['end_date'].min()
                while date_starter < size_ret_tmp['end_date'].max():
                    ret_count = size_ret_tmp[(size_ret_tmp['end_date'] >= date_starter)
                                             & (size_ret_tmp['end_date'] <= (date_starter + pd.DateOffset(days=2)))].shape[0]
                    if ret_count == 3:
                        break
                    else:
                        date_starter += pd.DateOffset(days=1)
                if date_starter <= (size_ret_tmp['end_date'].max() - pd.DateOffset(days=2)):
                    size_ret_tmp = size_ret_tmp[size_ret_tmp['end_date'] >= date_starter]
                    # second filter, in case some originally daily disclosing funds change to a lower frequency
                    day_count = (size_ret_tmp['end_date'].max() - size_ret_tmp['end_date'].min()).days
                    if size_ret_tmp.shape[0] < day_count / 2:
                        pass
                    else:
                        size_ret_final = size_ret_final.append(size_ret_tmp)


            if size_ret_final.empty:
                continue
            index_raw = size_ret_final.sort_values('end_date').dropna()

            if index_raw.empty:
                continue

            # to avoid confusion, 'size_' is total size of managed funds for a manager and will be later renamed to 'size'
            index_raw['size_'] = index_raw['size'].groupby(index_raw['end_date']).transform('sum')

            tmp = index_raw.groupby('end_date') \
                .apply(lambda x: (x['ret'] * x['size'] / x['size'].sum()).sum()) \
                .to_frame(name='manager_return').reset_index()

            # add the column of fund secucodes for reference
            index_raw = index_raw.merge(index_raw.groupby('end_date').\
                            apply(lambda x: x['secucode'].unique().tolist()).\
                            rename('fund_codes'), on='end_date')

            index_raw = index_raw[['end_date', 'manager_code', 'manager_name',
                                   'size_', 'fund_codes']].\
                                drop_duplicates(subset=['end_date', 'manager_code'])
            index_raw = index_raw.merge(tmp, on='end_date', how='inner')
            index_raw = index_raw.rename(columns={'size_': 'size'})

            # 20? for second_class_type
            if mt < 10:
                index_raw['manager_type'] = str(20) + str(mt)
            else:
                index_raw['manager_type'] = str(2) + str(mt)
            index_raw['manager_type'] = index_raw['manager_type'].astype(int)

            index_raw['fund_codes'] = index_raw['fund_codes'].apply(lambda x: sorted(x))

            result = result.append(index_raw)

    # for compatibility
    # result = result.rename(columns={'end_date': 'TradingDay'})
    result = result[['manager_code', 'manager_name', 'end_date',
                     'manager_return', 'size', 'fund_codes', 'manager_type']]

    return result


def init_run_topsis():
    managed_funds = read_managed_funds(type_list=[10, 11, 12, 14])  # only those with second classes
    managed_funds['end_date'] = managed_funds['end_date'] \
        .fillna(pd.to_datetime('today').normalize())
    managed_funds = append_second_class_code(managed_funds)

    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i * 6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['begin_date'] <= end_date) &
                                          (managed_funds['end_date'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['begin_date'] < start_date), 'begin_date'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['end_date'] > end_date), 'end_date'] = end_date

        fund_list = managed_funds_tmp['fund_code'].unique().tolist()
        if len(fund_list) == 0:
            continue
        # to ensure size is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)

        res = get_manager_index_topsis(managed_funds_tmp, size_ret)

        # ensure data type to avoid problem with DbHandleUtil
        res['fund_codes'] = res['fund_codes'].astype('str')
        res = res.rename(columns={'manager_code': 'PersonalCode',
                                  'manager_name': 'Name',
                                  'end_date': 'TradingDay',
                                  'manager_return': 'manager_index_r',
                                  'fund_codes': 'fund_innercode'})
        res['if_fill'] = 0

        DbHandleUtil.save('fund_manager_index_topsis', res)

    pass


def daily_run_topsis():
    # note: as a daily task, past 1 month's records will be updated
    # for each run, so that funds' latest sizes can be caught.

    managed_funds = read_managed_funds(type_list=[10, 11, 12, 14])  # only those with second classes
    managed_funds['end_date'] = managed_funds['end_date'] \
        .fillna(pd.to_datetime('today').normalize())
    # managed_funds = append_second_class_code(managed_funds)

    start_date = (pd.to_datetime('today') - DateOffset(months=1)) \
        .normalize()
    end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
    end_date = min(pd.to_datetime('today'), end_date).normalize()
    managed_funds_tmp = managed_funds[(managed_funds['begin_date'] <= end_date) &
                                      (managed_funds['end_date'] >= start_date)].copy()
    managed_funds_tmp.loc[(managed_funds_tmp['begin_date'] < start_date), 'begin_date'] = start_date
    managed_funds_tmp.loc[(managed_funds_tmp['end_date'] > end_date), 'end_date'] = end_date

    fund_list = managed_funds_tmp['fund_code'].unique().tolist()
    if len(fund_list) == 0:
        return
    # to ensure size is available at start_date
    start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
        .strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date_size,
                                     end_date=end_date.strftime('%Y-%m-%d'),
                                     fund_list=fund_list)

    res = get_manager_index_topsis(managed_funds_tmp, size_ret)

    # ensure data type to avoid problem with DbHandleUtil
    res['fund_codes'] = res['fund_codes'].astype('str')
    res = res.rename(columns={'manager_code': 'PersonalCode',
                              'manager_name': 'Name',
                              'end_date': 'TradingDay',
                              'manager_return': 'manager_index_r',
                              'fund_codes': 'fund_innercode'})
    res['if_fill'] = 0
    DbHandleUtil.save('fund_manager_index_topsis', res)
    print('daily batch finished')

    pass


if __name__ == '__main__':
    # mic = read_fundsize_managed('2020-12-31')
    # micc = read_managed_funds()
    # mic = daily_run()

    pass
