# -*- coding: utf-8 -*-

from __future__ import division
import pandas as pd
from app.utils import *
from pandas.tseries.offsets import DateOffset
from app.repository import QT_IndexQuote as QT_index
import numpy as np
from scipy import stats
from app.common.log import logger


def read_managed_funds(**kwargs):
    """
    Select funds managed by given managers in given types,
    both currently and historically.

    Manager_list and type_list shall both be lists of int.
    If *_list is not passed, all valid records will be selected.

    This version of manager index is based on fund types from
    zhijunfund.fund_types instead of FundTypeCode in JYDB.MF_FundArchives.
    """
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

    data = data.query("Type in [2, 3, 4, 8]")  # to be consistent with current setting
    data = data.drop(columns=['Type'])
    data.loc[data['third_class_code'].isin([101010, 101020, 161010]), 'first_class_code'] = 1
    data.loc[data['third_class_code'].isin([111010, 111020, 111040, 162010]), 'first_class_code'] = 2
    data.loc[data['third_class_code'].isin([111030, 121040, 121050, 121060, 121020, 121030, 163010]), 'first_class_code'] = 3
    data.loc[data['first_class_code'] == 13, 'first_class_code'] = 4
    data.loc[data['first_class_code'] == 14, 'first_class_code'] = 5
    data.loc[data['second_class_code'].isin([1020, 1120, 1220]), 'first_class_code'] = 6
    data.loc[data['first_class_code'] == 15, 'first_class_code'] = 9

    return data


def read_fundsize_managed(start_date, **kwargs):
    """
    Pass in optional kwarg (fund_list=[*InnerCode*])
    or (end_date='YYYY-mm-dd')
    to limit the search scope.
    """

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


def get_manager_index(managed_funds, size_ret):
    result = pd.DataFrame()
    for pc in managed_funds.PersonalCode.unique().tolist():
        size_ret_final = pd.DataFrame()
        t_fil_tmp = managed_funds[managed_funds.PersonalCode == pc]

        for ic in t_fil_tmp['InnerCode'].tolist():
            sdate = t_fil_tmp[t_fil_tmp.InnerCode == ic]['BeginDate'].iloc[0]
            edate = t_fil_tmp[t_fil_tmp.InnerCode == ic]['EndDate'].iloc[0]
            name = t_fil_tmp[t_fil_tmp.InnerCode == ic]['Name'].iloc[0]
            size_ret_tmp = size_ret[(size_ret.InnerCode == ic) & \
                                    (size_ret.EndDate >= sdate) & \
                                    (size_ret.EndDate <= edate)].copy()
            size_ret_tmp['PersonalCode'] = pc
            size_ret_tmp['Name'] = name

            # filter out weekly ret
            day_count = (size_ret_tmp['EndDate'].max() - size_ret_tmp['EndDate'].min()).days
            if size_ret_tmp.shape[0] < day_count / 2:
                continue
            size_ret_final = size_ret_final.append(size_ret_tmp)

        if size_ret_final.empty:
            continue
        index_raw = size_ret_final.sort_values('EndDate').dropna()

        if index_raw.empty:
            continue

        index_raw['size'] = index_raw['NV'].groupby(index_raw['EndDate']).transform('sum')

        tmp = index_raw.groupby('EndDate') \
            .apply(lambda x: (x['ret'] * x['NV'] / x['NV'].sum()).sum()) \
            .to_frame(name='manager_index_r').reset_index()

        # add the column of fund innercodes for reference
        index_raw = index_raw.merge(index_raw.groupby('EndDate'). \
                                    apply(lambda x: x['InnerCode'].unique().tolist()). \
                                    rename('fund_innercode'), on='EndDate')

        index_raw = index_raw[['EndDate', 'PersonalCode', 'Name',
                               'size', 'fund_innercode']]. \
            drop_duplicates(subset=['EndDate', 'PersonalCode'])
        index_raw = index_raw.merge(tmp, on='EndDate', how='inner')
        index_raw['fund_innercode'] = index_raw['fund_innercode'].apply(lambda x: sorted(x))

        result = result.append(index_raw)

    if result.empty:
        return pd.DataFrame()
    # for compatibility
    result = result.rename(columns={'EndDate': 'TradingDay'})
    result = result[['PersonalCode', 'Name', 'TradingDay',
                     'manager_index_r', 'size', 'fund_innercode']]

    return result


def read_manager_type(start_date, **kwargs):
    """
    Pass in optional kwarg (manager_list=[*PersonalCode*])
    to limit the search scope.
    """

    if 'manager_list' in kwargs:
        sub_1 = 'and PersonalCode in ' + \
                str(tuple(kwargs['manager_list'])).replace(',)', ')')
    else:
        sub_1 = ''

    query = """
            select distinct PersonalCode, TradingDay, manager_type
            from zhijunfund.fund_manager_type_topsis
            where TradingDay >= '%s'
            %s
            order by TradingDay asc
            """ % (start_date, sub_1)

    data = pd.read_sql(query, DbUtil.get_conn())

    return data


# copied from jxj's original index code. (Deprecated)
def cut_data_nan(data):
    temp = data.sort_values('TradingDay')
    temp['cut'] = (temp['TradingDay'] - temp['TradingDay'].shift(1)).apply(lambda x:x.days).fillna(181)
    temp['cut'] = (temp['cut'] > 180).astype(int)
    return temp


# copied from jxj's original index code. (Deprecated)
def manager_index_fillna(manager_index, index_data):
    def temp_use(data):
        reg_data = data.copy()
        mark = len(reg_data[np.isnan(reg_data['manager_index_r'])])
        # print(mark)
        if mark == 0:
            return reg_data
        elif mark <= 504:
            reg_data.sort_values('TradingDay', inplace=True)
            reg_data['temp'] = list(range(len(reg_data)))
            if reg_data[np.isnan(reg_data['manager_index_r'])]['temp'].iloc[0] >= 126:
                temp = reg_data.head(reg_data[np.isnan(reg_data['manager_index_r'])]['temp'].iloc[0])
                temp = temp.tail(756)
                beta, alpha, _, _, _ = stats.linregress(temp['rf'], temp['manager_index_r'])
                reg_data.loc[np.isnan(reg_data['manager_index_r']), 'if_fill'] = 1
                reg_data.loc[np.isnan(reg_data['manager_index_r']), 'manager_index_r'] = reg_data['rf'] * beta
                reg_data.fillna(method='ffill', inplace=True)
                del reg_data['temp']
                return reg_data
            else:
                reg_data.loc[np.isnan(reg_data['manager_index_r']), 'if_fill'] = 1
                reg_data.loc[np.isnan(reg_data['manager_index_r']), 'manager_index_r'] = reg_data['rf']
                reg_data.fillna(method='ffill', inplace=True)
                del reg_data['temp']
                return reg_data
        else:
            reg_data = reg_data.dropna()
            return reg_data

    def my_use(data):
        index_temp = index_data[(index_data['TradingDay'] >= min(data['TradingDay'])) &
                                (index_data['TradingDay'] <= max(data['TradingDay']))]
        reg_data = pd.merge(data, index_temp, on='TradingDay', how='right')
        mark = len(reg_data[np.isnan(reg_data['manager_index_r'])])
        # print(mark)
        if mark == 0:
            return reg_data.reset_index(drop=True)
        else:
            reg_data = cut_data_nan(data)
            reg_data = pd.merge(reg_data, index_temp, on='TradingDay', how='right')
            reg_data.sort_values('TradingDay', inplace=True)
            reg_data['cut'] = reg_data['cut'].fillna(0).cumsum()
            reg_data = reg_data.groupby('cut').apply(temp_use).reset_index(drop=True)
            del reg_data['cut']
            return reg_data

    reg_filled = manager_index.groupby('PersonalCode').apply(my_use)
    reg_filled.reset_index(drop=True, inplace=True)

    def my_use(data):
        temp = data.sort_values('TradingDay')
        temp['group'] = (temp['TradingDay'] - temp['TradingDay'].shift(1)).apply(lambda x: x.days).fillna(181)
        temp['group'] = (temp['group'] > 180).astype(int).cumsum()
        return temp

    reg_filled = reg_filled.groupby('PersonalCode').apply(my_use)
    reg_filled.reset_index(drop=True, inplace=True)

    return reg_filled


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
        type_list = [10, 11, 12, 13, 14, 15, 16]

    if if_composite:
        # /*module for manager_type: begin*/
        mtype = read_manager_type('2000-01-01')

        date_addon = mtype.groupby('PersonalCode').\
            apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()]).\
            reset_index(drop=True)

        # add a row for each PersonalCode with TradingDay = TradingDay.max()+1quarter
        # note: TradingDay in manager_type is always calendar quarter-end.
        date_addon = date_addon.rename(columns={'TradingDay': 'TradingDayPrev'})
        date_addon['TradingDay'] = date_addon['TradingDayPrev'] + pd.offsets.QuarterEnd(1)
        date_addon = date_addon[['PersonalCode', 'TradingDay', 'manager_type']]
        mtype = mtype.append(date_addon)

        # note: each PersonalCode should be asc by TradingDay
        res_mtype = mtype.groupby('PersonalCode').\
            apply(lambda x: x.set_index('TradingDay').
                  sort_index().
                resample('D').ffill().reset_index()).\
            reset_index(drop=True)
        # /*module for manager_type: end*/

    managed_funds = read_managed_funds(type_list=type_list)
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())
    # if 'type_list' in kwargs:
    #     type_list = kwargs['type_list']
    # else:
    #     type_list = [10, 11, 12, 13, 14, 15, 16]
    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i*6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                          (managed_funds['EndDate'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

        fund_list = managed_funds_tmp['InnerCode'].unique().tolist()
        if len(fund_list) == 0:
            continue

        # to ensure NV is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)
        size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
            .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

        res = get_manager_index(managed_funds_tmp, size_ret)
        if res.empty:
            return

        if if_composite:
            # merge with manager_type (for manager composite index)
            result = res.merge(res_mtype, on=['PersonalCode', 'TradingDay'], how='left')
            result['manager_type'].fillna(0, inplace=True)  # 0 for unclassified managers
        else:
            # set manager_type w.r.t. type_list (for manager performance synopsis)
            res['manager_type'] = define_first_class_manager_type(type_list[0])
            result = res

        result['manager_type'] = result['manager_type'].astype(int)
        result['if_fill'] = 0

        # ensure data type to avoid problem with DbHandleUtil
        result['fund_innercode'] = result['fund_innercode'].astype('str')

        if if_composite:
            DbHandleUtil.save('fund_manager_index', result)
        else:
            DbHandleUtil.save('fund_manager_index_topsis', result)
        print('batch '+str(i)+' finished')

    pass


def define_first_class_manager_type(fund_type):
    if fund_type == 10:
        manager_type = '101'
    elif fund_type == 11:
        manager_type = '102'
    elif fund_type == 12:
        manager_type = '103'
    elif fund_type == 13:
        manager_type = '104'
    elif fund_type == 14:
        manager_type = '105'
    elif fund_type == 15:
        manager_type = '109'
    return manager_type


# Fill the result from init_run() with CSI300. (Deprecated)
def get_filled_index():
    query = """
            select PersonalCode, Name, TradingDay, manager_index_r, 
                   size, fund_innercode, manager_type
            from zhijunfund.fund_manager_index
            """

    manager_index = pd.read_sql(query, DbUtil.get_conn())
    logger.info('got index')
    index_data = QT_index.get_index_data('000300',
                                         manager_index['TradingDay'].min().strftime('%Y-%m-%d'),
                                         manager_index['TradingDay'].max().strftime('%Y-%m-%d'))
    logger.info('got csi')
    manager_index['if_fill'] = 0
    manager_index = manager_index_fillna(manager_index, index_data)
    logger.info('filled')
    manager_index.loc[manager_index['if_fill'] == 1, 'size'] = 0
    manager_index.loc[manager_index['if_fill'] == 1, 'fund_innercode'] = '[]'
    del manager_index['group']
    del manager_index['rf']
    DbHandleUtil.save('fund_manager_index', manager_index)
    logger.info('succeeded')

    pass


def daily_run(if_composite=True, **kwargs):
    """
    Set if_composite to False when used for manager performance synopsis.

    Pass in type_list=[] to limit the scope of search;
    note that this is specifically for manager performance synopsis.
    """
    # note: as a daily task, past 1 month's records will be updated
    # for each run, so that funds' latest NVs can be caught.

    if 'type_list' in kwargs:
        type_list = kwargs['type_list']
    else:
        type_list = [10, 11, 12, 13, 14, 15, 16]

    if if_composite:
        # /*module for manager_type: begin*/
        mtype = read_manager_type('2020-01-01')

        date_addon = mtype.groupby('PersonalCode').\
            apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()]).\
            reset_index(drop=True)

        # add a row for each PersonalCode with TradingDay = TradingDay.max()+1quarter
        # note: TradingDay in manager_type is always calendar quarter-end.
        date_addon = date_addon.rename(columns={'TradingDay': 'TradingDayPrev'})
        # note: add two quarterend so as to leave a buffer zone for manual classifications
        date_addon['TradingDay'] = date_addon['TradingDayPrev'] + pd.offsets.QuarterEnd(2)
        date_addon = date_addon[['PersonalCode', 'TradingDay', 'manager_type']]
        mtype = mtype.append(date_addon)

        # note: each PersonalCode should be asc by TradingDay
        res_mtype = mtype.groupby('PersonalCode').\
            apply(lambda x: x.set_index('TradingDay').
                  sort_index().
                resample('D').ffill().reset_index()).\
            reset_index(drop=True)
        # /*module for manager_type: end*/

    managed_funds = read_managed_funds(type_list=type_list)
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())

    start_date = (pd.to_datetime('today') - DateOffset(months=1)) \
        .normalize()
    end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
    end_date = min(pd.to_datetime('today'), end_date).normalize()
    managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                      (managed_funds['EndDate'] >= start_date)].copy()
    managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
    managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

    fund_list = managed_funds_tmp['InnerCode'].unique().tolist()
    if len(fund_list) == 0:
        return

    # to ensure NV is available at start_date
    start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
        .strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date_size,
                                     end_date=end_date.strftime('%Y-%m-%d'),
                                     fund_list=fund_list)
    size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
        .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

    res = get_manager_index(managed_funds_tmp, size_ret)

    if if_composite:
        # merge with manager_type
        result = res.merge(res_mtype, on=['PersonalCode', 'TradingDay'], how='left')
        result['manager_type'].fillna(0, inplace=True)  # 0 for unclassified managers
    else:
        # set manager_type w.r.t. type_list (for manager performance synopsis)
        res['manager_type'] = define_first_class_manager_type(type_list[0])
        result = res

    result['manager_type'] = result['manager_type'].astype(int)
    result['if_fill'] = 0

    # ensure data type to avoid problem with DbHandleUtil
    result['fund_innercode'] = result['fund_innercode'].astype('str')

    if if_composite:
        DbHandleUtil.save('fund_manager_index', result)
        print('daily batch finished')
    else:
        DbHandleUtil.save('fund_manager_index_topsis', result)

    pass


def init_run_first_class():
    for i in [10, 11, 12, 13, 14, 15, 16]:
        init_run(if_composite=False, type_list=[i])

    pass


def daily_run_first_class():
    for i in [10, 11, 12, 13, 14, 15, 16]:
        daily_run(if_composite=False, type_list=[i])
    print('daily batch finished (first_class)')

    pass


"""
Prototype for weighted average manager rating system via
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

    fund_list = data['InnerCode'].unique().tolist()
    query = '''
            select distinct innercode InnerCode, second_class_code
            from zhijunfund.fund_type_orig
            where InnerCode in %s
            and second_class_code is not null
            ''' % str(tuple(fund_list)).replace(',)', ')')
    data_code = pd.read_sql(query, DbUtil.get_conn())

    res = data.merge(data_code, on='InnerCode', how='left')
    """
    res.loc[(res['first_class_code'] == 1) &
            (res['second_class_code'].isnull()), 'second_class_code'] = 101
    res.loc[(res['first_class_code'] == 2) &
            (res['second_class_code'].isnull()), 'second_class_code'] = 102
    res.loc[(res['first_class_code'] == 3) &
            (res['second_class_code'].isnull()), 'second_class_code'] = 103
    """
    res = res.dropna()  # or use right merge in the above step
    # for clarity in display
    res['second_class_code'] = res['second_class_code'].astype(int)

    return res


def get_manager_index_topsis(managed_funds, size_ret):
    result = pd.DataFrame()
    for pc in managed_funds.PersonalCode.unique().tolist():
        t_fil = managed_funds[managed_funds.PersonalCode == pc]

        for mt in t_fil.third_class_code.unique().tolist():
            size_ret_final = pd.DataFrame()
            t_fil_tmp = t_fil[t_fil.third_class_code == mt]

            for ic in t_fil_tmp['InnerCode'].tolist():
                sdate = t_fil_tmp[t_fil_tmp.InnerCode == ic]['BeginDate'].iloc[0]
                edate = t_fil_tmp[t_fil_tmp.InnerCode == ic]['EndDate'].iloc[0]
                name = t_fil_tmp[t_fil_tmp.InnerCode == ic]['Name'].iloc[0]
                size_ret_tmp = size_ret[(size_ret.InnerCode == ic) & \
                                        (size_ret.EndDate >= sdate) & \
                                        (size_ret.EndDate <= edate)].copy()
                size_ret_tmp['PersonalCode'] = pc
                size_ret_tmp['Name'] = name

                # filter out weekly ret
                day_count = (size_ret_tmp['EndDate'].max() - size_ret_tmp['EndDate'].min()).days
                if size_ret_tmp.shape[0] < day_count / 2:
                    continue
                size_ret_final = size_ret_final.append(size_ret_tmp)

            if size_ret_final.empty:
                continue
            index_raw = size_ret_final.sort_values('EndDate').dropna()

            if index_raw.empty:
                continue

            index_raw['size'] = index_raw['NV'].groupby(index_raw['EndDate']).transform('sum')

            tmp = index_raw.groupby('EndDate') \
                .apply(lambda x: (x['ret'] * x['NV'] / x['NV'].sum()).sum()) \
                .to_frame(name='manager_index_r').reset_index()

            # add the column of fund innercodes for reference
            index_raw = index_raw.merge(index_raw.groupby('EndDate').\
                            apply(lambda x: x['InnerCode'].unique().tolist()).\
                            rename('fund_innercode'), on='EndDate')

            index_raw = index_raw[['EndDate', 'PersonalCode', 'Name',
                                   'size', 'fund_innercode']].\
                                drop_duplicates(subset=['EndDate', 'PersonalCode'])
            index_raw = index_raw.merge(tmp, on='EndDate', how='inner')

            # 20? for second_class_type

            index_raw['manager_type'] = str(mt)

            index_raw['manager_type'] = index_raw['manager_type'].astype(int)

            index_raw['fund_innercode'] = index_raw['fund_innercode'].apply(lambda x: sorted(x))

            result = result.append(index_raw)

    # for compatibility
    result = result.rename(columns={'EndDate': 'TradingDay'})
    result = result[['PersonalCode', 'Name', 'TradingDay',
                     'manager_index_r', 'size', 'fund_innercode', 'manager_type']]

    return result


def init_run_topsis():
    managed_funds = read_managed_funds(type_list=[10, 11, 12, 14])  # only those with second classes
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())
    # managed_funds = append_second_class_code(managed_funds)

    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i * 6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                          (managed_funds['EndDate'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

        fund_list = managed_funds_tmp['InnerCode'].unique().tolist()
        if len(fund_list) == 0:
            continue
        # to ensure NV is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)
        size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
            .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

        res = get_manager_index_topsis(managed_funds_tmp, size_ret)

        res['if_fill'] = 0

        # ensure data type to avoid problem with DbHandleUtil
        res['fund_innercode'] = res['fund_innercode'].astype('str')

        DbHandleUtil.save('fund_manager_index_topsis', res)

    pass


def daily_run_topsis():
    # note: as a daily task, past 1 month's records will be updated
    # for each run, so that funds' latest NVs can be caught.

    managed_funds = read_managed_funds(type_list=[10, 11, 12, 14])  # only those with second classes
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())
    # managed_funds = append_second_class_code(managed_funds)

    start_date = (pd.to_datetime('today') - DateOffset(months=1)) \
        .normalize()
    end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
    end_date = min(pd.to_datetime('today'), end_date).normalize()
    managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                      (managed_funds['EndDate'] >= start_date)].copy()
    managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
    managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

    fund_list = managed_funds_tmp['InnerCode'].unique().tolist()
    if len(fund_list) == 0:
        return
    # to ensure NV is available at start_date
    start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
        .strftime('%Y-%m-%d')
    size_ret = read_fundsize_managed(start_date_size,
                                     end_date=end_date.strftime('%Y-%m-%d'),
                                     fund_list=fund_list)
    size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
        .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

    res = get_manager_index_topsis(managed_funds_tmp, size_ret)

    res['if_fill'] = 0

    # ensure data type to avoid problem with DbHandleUtil
    res['fund_innercode'] = res['fund_innercode'].astype('str')

    DbHandleUtil.save('fund_manager_index_topsis', res)
    print('daily batch finished')

    pass


"""
test for sina
"""


def init_run_temp():
    # data is saved on a yearly basis to avoid overloading.
    # note that a 13-month time series is read each time just to
    # ensure data integrity at overlapping periods.

    managed_funds = read_managed_funds(type_list=[6])
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())
    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i * 6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                          (managed_funds['EndDate'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

        fund_list = managed_funds_tmp['InnerCode'].unique().tolist()

        # to ensure NV is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed_temp(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)
        size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
            .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

        res = get_manager_index(managed_funds_tmp, size_ret)

        # merge with manager_type
        res['manager_type'] = 106  # ad hoc
        res['manager_type'] = res['manager_type'].astype(int)

        res['if_fill'] = 0

        # ensure data type to avoid problem with DbHandleUtil
        res['fund_innercode'] = res['fund_innercode'].astype('str')
        DbHandleUtil.save('fund_manager_index_temp_te', res)
        print('batch '+str(i)+' finished')

    pass


def init_run_topsis_temp():
    managed_funds = read_managed_funds(type_list=[6])
    managed_funds['EndDate'] = managed_funds['EndDate'] \
        .fillna(pd.to_datetime('today').normalize())
    managed_funds = append_second_class_code_temp(managed_funds)

    for i in range(1, 38, 1):
        start_date = (pd.to_datetime('today') - DateOffset(months=i * 6)) \
            .normalize()
        end_date = (pd.to_datetime(start_date) + DateOffset(months=7))
        end_date = min(pd.to_datetime('today'), end_date).normalize()
        managed_funds_tmp = managed_funds[(managed_funds['BeginDate'] <= end_date) &
                                          (managed_funds['EndDate'] >= start_date)].copy()
        managed_funds_tmp.loc[(managed_funds_tmp['BeginDate'] < start_date), 'BeginDate'] = start_date
        managed_funds_tmp.loc[(managed_funds_tmp['EndDate'] > end_date), 'EndDate'] = end_date

        fund_list = managed_funds_tmp['InnerCode'].unique().tolist()

        # to ensure NV is available at start_date
        start_date_size = (pd.to_datetime(start_date) - DateOffset(months=4)) \
            .strftime('%Y-%m-%d')
        size_ret = read_fundsize_managed_temp(start_date_size,
                                         end_date=end_date.strftime('%Y-%m-%d'),
                                         fund_list=fund_list)
        size_ret['NV'] = size_ret.groupby(['InnerCode'], sort=False)['NV'] \
            .apply(lambda x: x.ffill())  # size_ret is asc by EndDate in SQL

        res = get_manager_index_topsis(managed_funds_tmp, size_ret)

        res['if_fill'] = 0

        # ensure data type to avoid problem with DbHandleUtil
        res['fund_innercode'] = res['fund_innercode'].astype('str')

        DbHandleUtil.save('fund_manager_index_temp_te', res)

    pass


def append_second_class_code_temp(data):
    """
    Append second_class_code for mixed/bond funds.
    For the purpose of rating managers, only second_class_code
    from 1 to 6 is of interest.
    Note: not all mixed/bond funds hava a second_class_code,
    for default settings, 102 for mixed and 103 for bond.
    """

    # type_list: 1-偏股混合型，2-标准混合型，3-偏债混合型，
    #            4-可转债型，5-纯债型，6-进取债型，...
    #            101-股票型，102-混合型无二级分类，103-债券型无二级分类

    fund_list = data['InnerCode'].unique().tolist()
    query = '''
            select distinct InnerCode, second_class_code
            from zhijunfund.fund_type_orig
            where InnerCode in %s
            and second_class_code in (12,13,14,17,18)
            ''' % str(tuple(fund_list)).replace(',)', ')')
    data_code = pd.read_sql(query, DbUtil.get_conn())

    res = data.merge(data_code, on='InnerCode', how='left')

    res.loc[(res['first_class_code'] == 6) &
            (res['second_class_code'].isnull()), 'second_class_code'] = 906

    # for clarity in display
    res['second_class_code'] = res['second_class_code'].astype(int)

    return res


def read_fundsize_managed_temp(start_date, **kwargs):
    # for tracking error
    """
    Pass in optional kwarg (fund_list=[*InnerCode*])
    or (end_date='YYYY-mm-dd')
    to limit the search scope.
    """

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
                            (fnv.NVRDailyGrowthRate-bg.DailyBenchGR)/100 ret
            from MF_NetValue nv
            inner join
            MF_FundNetValueRe fnv
            on nv.InnerCode=fnv.InnerCode
            and nv.EndDate=fnv.TradingDay
            inner join
            MF_BenchmarkGrowthRate bg
            on bg.InnerCode=fnv.InnerCode
            and bg.EndDate=fnv.TradingDay
            where nv.EndDate>='%s'
            %s
            %s
            order by EndDate asc
            """ % (start_date, sub_1, sub_2)

    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return data


if __name__ == '__main__':

    pass
