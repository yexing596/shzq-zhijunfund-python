import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger


# def get_funds_returns(codes, start, end):
#     try:
#         query = """
#         SELECT secucode, innercode, end_date TradingDay, complex_log_return log_return
#         FROM mf_return
#         WHERE secucode in %s
#         AND end_date >= '%s'
#         AND end_date <= '%s'
#         """ % (str(tuple(codes)).replace(',)', ')'), start, end)
#         funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         funds_daily_returns = funds_daily_returns.sort_values(by=['secucode', 'TradingDay'])
#         funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
#         return funds_daily_returns
#     finally:
#         pass


def get_funds_returns(codes, start, end):
    try:
        query = """
        SELECT secucode SecuCode, end_date TradingDay, complex_log_return log_return
        FROM mf_return
        WHERE secucode in %s
        AND end_date >= '%s'
        AND end_date <= '%s'
        """ % (str(tuple(codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(by=['SecuCode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_funds_returns_priv(codes, start, end):
    try:
        query = """
        SELECT innercode, date EndDate, weekly_return_log log_return
        FROM pf_weekly_ret
        WHERE innercode in %s
        AND date >= '%s'
        AND date <= '%s'
        """ % (str(tuple(codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        funds_daily_returns = funds_daily_returns.sort_values(by=['innercode', 'EndDate'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_funds_returns_by_innercodes(fund_codes, start, end):
    try:
        query = """
        SELECT secucode, end_date TradingDay, complex_log_return log_return
        FROM mf_return
        WHERE innercode in %s
        AND end_date >= '%s'
        AND end_date <= '%s'
        """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(by=['secucode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_fund_interval_return(fund_innercode, start_date, end_date):
    query = """
    SELECT end_date, complexnv
    FROM mf_return
    WHERE innercode = {innercode}
    AND end_date >= '{start_date}'
    ORDER BY end_date asc
    LIMIT 1
    """.format(innercode=fund_innercode,
               start_date=start_date)
    fund_nv_and_return_start = pd.read_sql(query, DbUtil.get_conn())
    if fund_nv_and_return_start.empty:
        return np.nan
    query = """
    SELECT end_date, complexnv
    FROM mf_return
    WHERE innercode = {innercode}
    AND end_date > '{start_date}'
    AND end_date <= '{end_date}'
    ORDER BY end_date desc
    LIMIT 1
    """.format(innercode=fund_innercode, start_date=start_date,
               end_date=end_date)
    fund_nv_and_return_end = pd.read_sql(query, DbUtil.get_conn())
    if fund_nv_and_return_end.empty:
        return np.nan
    fund_nv_and_return_end = fund_nv_and_return_end.append(fund_nv_and_return_start)
    fund_nv_and_return_end = fund_nv_and_return_end.sort_values(by='end_date')
    fund_interval_return = fund_nv_and_return_end['complexnv'].iloc[-1] \
                           / fund_nv_and_return_end['complexnv'].iloc[0] - 1
    return fund_interval_return


def get_innercode_returns(fund_codes, start, end):
    try:
        query = """
        SELECT innercode, end_date TradingDay, complex_log_return log_return
        FROM mf_return
        WHERE innercode in %s
        AND end_date >= '%s'
        AND end_date <= '%s'
        """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(
            by=['innercode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns[
            'log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_complex_returns(fund_code, start, end):
    try:
        query = """
        SELECT innercode, end_date TradingDay, complexnv
        FROM mf_return
        WHERE innercode = %s
        AND end_date >= '%s'
        AND end_date <= '%s'
        """ % (str(fund_code), start, end)
        complex_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return complex_returns
    finally:
        pass


def get_fund_netvaluere(fund_code):
    try:
        query = """
        SELECT secucode, end_date, complexnv, complex_log_return
        FROM mf_return
        WHERE secucode = '%s'
        """ % (fund_code)

        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def get_fund_return_by_period(fund_code, start, end):
    try:
        query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_return
        WHERE secucode = '%s'
        and end_date >= '%s'
        and end_date < '%s'
        """ % (fund_code, start, end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def get_fund_start_end_nvs(fund):
    """

    提取目标基金池累计净值开始 和 结束
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    # secu_tuple = obtian_secu_tuple(fund_df)
    try:
        query = """SELECT secucode, complexnv,
                    end_date
                    FROM mf_return                 
                    where secucode = '%s' and end_date = (select max(end_date) from mf_return where secucode = '%s')
                """ % (fund, fund)
        daily_max = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        query1 = """SELECT secucode, complexnv,
                    end_date
                    FROM mf_return                 
                    where secucode = '%s' and end_date = (select min(end_date) from mf_return where secucode = '%s')
                """ % (fund, fund)
        daily_min = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))

        df = pd.concat([daily_max, daily_min])
        return df
    finally:
        pass
# def get_all_funds_returns_lfp():
#     try:
#         query = """
#         SELECT innercode, secucode, end_date, complex_log_return log_return
#         FROM mf_return
#         WHERE end_date = (select max(end_date) from mf_return)
#         """
#         funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
#         funds_daily_returns['simple_return'] = funds_daily_returns['log_return'].apply(lambda s: np.exp(s) - 1)
#         return funds_daily_returns
#     finally:
#         pass

def get_ret_max_date(innercodes, ret_type):
    """
    获取三张return表的最大日期
    :param innercodes:
    :param ret_type:
    :return:
    """
    logger.info('get{ret_type}_ret_max_date'.format(ret_type=ret_type))
    query = """
    SELECT innercode, max(end_date) as ret_end_date
    FROM mf{ret_type}_return
    WHERE innercode in ({innercodes})
    GROUP BY innercode
    ORDER BY innercode asc
    """.format(innercodes=','.join(str(i) for i in innercodes),
               ret_type=ret_type)
    ret_date = pd.read_sql(query, DbUtil.get_conn())
    return ret_date


def get_fund_ret_by_fund(secucode):
    query = """
    select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
    from mf_return
    where secucode = '%s'
    order by end_date 
    """ % (secucode)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_ret_by_fund_priv(fund_innercode, return_freq):
    if return_freq == 'weekly':
        query = """
        select innercode, date end_date, complexnv, weekly_return, weekly_return_log
        from pf_weekly_ret
        where innercode = %s
        order by date 
        """ % (fund_innercode)
    else:
        query = """
        select innercode, end_date, complexnv, weekly_return, weekly_return_log
        from pf_weekly_ret
        where innercode = %s
        order by date 
        """ % (fund_innercode)
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data


def get_fund_ret_by_date(secucode, date):
    try:
        query = """
        select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date = (
        select max(end_date) end_date
        from mf_return
        where secucode = '%s'
        and end_date < (
        select min(end_date) end_date
        from mf_return
        where secucode = '%s'
        and update_time > '%s'))
        
        UNION
        
        select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date >= (
        select min(end_date) end_date
        from mf_return
        where secucode = '%s'
        and update_time > '%s')
        """ % (secucode, secucode, secucode, date, secucode, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_last_date(secucode, date):
    try:
        query = """
        select max(end_date) end_date
        from mf_return
        where secucode = '%s'
        and end_date < (
        select min(end_date) end_date
        from mf_return
        where secucode = '%s'
        and update_time > '%s')
        """ % (secucode, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_max_ret_updatetime(secucode, table_name):
    query = """
    select end_date, update_time
    from %s
    where update_time = (
    select max(update_time)
    from %s
    where secucode = '%s')
    and secucode = '%s'
    order by end_date desc
    limit 1
    """ % (table_name, table_name, secucode, secucode)
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_time = max_time[max_time['update_time'].notnull()]
    if not max_time.empty:
        max_updatetime = max_time['update_time'].iloc[0]
        end_date = max_time['end_date'].iloc[0]
    else:
        max_updatetime = None
        end_date = None
    return max_updatetime, end_date


def get_min_date_by_updatetime(secucode, date):
    try:
        query = """
        select min(end_date) end_date
        from mf_return
        where secucode = '%s'
        and update_time > '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_min_date_by_end_date(secucode, date):
    try:
        query = """
        select min(end_date) end_date
        from mf_return
        where secucode = '%s'
        and end_date > '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_fund_ret(secucode, date):
    try:
        query = """
        select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date >= '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_ret_exclude_start_date(secucode, start_date, end_date):
    try:
        query = """
        select secucode, end_date, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date
        """ % (secucode, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_priv_fund_ret_exclude_start_date(innercode, start_date, end_date):
    try:
        query = """
        select innercode, date end_date, weekly_return_log
        from priv_fund.pf_weekly_ret
        where innercode = %s
        and date >= '%s'
        and date <= '%s'
        order by date
        """ % (innercode, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_fund_simple_return(fund_list, start_date, end_date):
    query = f"""
            select distinct secucode, end_date, exp(complex_log_return)-1 as ret
            from mf_return
            where secucode in {fund_list}
            and end_date > '{start_date}'
            and end_date <= '{end_date}'
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data



def get_funds_to_update_interval_return():
    query = """
    select max(end_date) end_date, secucode
    from mf_return
    where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    group by secucode 
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select max(end_date) end_date, secucode
        from mf_mfreturn
        where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        group by secucode 
        """
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.append(data1)

    query = """
    select max(end_date) interval_date, secucode
    from mf_interval_return_latest
    where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    group by secucode 
    """
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = pd.merge(data, data2, on='secucode', how='left')
    funds_to_update = data[(data['end_date'] >= data['interval_date'])|(data['interval_date'].isnull())]

    return funds_to_update


def get_fund_begin_netvalue(secucodes, date):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, min(end_date) end_date
    from mf_return
    where secucode in %s
    and end_date >= '%s'
    group by secucode) dt
    left join mf_return mf
    on mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_end_netvalue(secucodes):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, max(end_date) end_date
    from mf_return
    where secucode in %s
    group by secucode) dt
    left join mf_return mf
    on mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_before_begin_netvalue(secucodes, date):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, max(end_date) end_date
    from mf_return
    where secucode in %s
    and end_date < '%s'
    group by secucode) dt
    left join mf_return mf
    on mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_funds_to_update_interval_return_by_codes(secucodes):
    query = """
    select max(end_date) end_date, secucode
    from mf_return
    where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    and secucode in %s
    group by secucode 
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select max(end_date) end_date, secucode
        from mf_mfreturn
        where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        and secucode in %s
        group by secucode 
        """ % (str(tuple(secucodes)).replace(',)', ')'))
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.append(data1)

    query = """
    select max(end_date) interval_date, secucode
    from mf_interval_return_latest
    where end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    and secucode in %s
    group by secucode 
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = pd.merge(data, data2, on='secucode', how='left')
    funds_to_update = data[(data['end_date'] >= data['interval_date'])|(data['interval_date'].isnull())]

    return funds_to_update


def get_fund_return_without_start(code, start, end):
    try:
        query = """
        select secucode SecuCode, end_date EndDate, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date > '%s'
        and end_date <= '%s'
        order by end_date 
        """ % (code, start, end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def manager_platform_get_fund_nv(secucode, date):
    try:
        query = """select distinct fi.ChiNameAbbr, mf.complex_log_return, mf.end_date TradingDay
        from mf_return mf inner join fund_information fi on mf.secucode = fi.SecuCode 
        where mf.secucode = '%s' and mf.end_date >= '%s' order by mf.end_date
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_last_nv_date(secucode):
    try:
        query = """
        select end_date
        from mf_return 
        where secucode = '%s'
        order by end_date desc 
        limit 1
        """ % (secucode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_last_nv_date_before_date(secucode, date):
    try:
        query = """
        select end_date
        from mf_return
        where secucode = '%s'
        and end_date < '%s'
        order by end_date desc 
        limit 1
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_return_by_date_and_period(secucode, start_date, end_date):
    try:
        query = """
        select secucode, end_date, complex_log_return
        from mf_return
        where secucode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date
        """ % (secucode, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_return_by_date_and_type(secucodes, end_date, type_code):
    if type_code == 13:
        query = """
        select secucode, daily_profit/10000 as fund_return
        from mf_mfweeklyyield
        where secucode in ('{secucodes}')
        and end_date = '{end_date}'
        """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
                   end_date=end_date)
    else:
        #table_name = 'mf_return'
        query = """
        select secucode, exp(complex_log_return) - 1 fund_return
        from mf_return
        where secucode in ('{secucodes}')
        and end_date = '{end_date}'
        """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
                   end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_funds_unitnv_by_date_and_type(secucodes, end_date, type_code):
    if type_code == 13:
        # query = """
        # select secucode, 1 as unitnv
        # from mf_mfreturn
        # where secucode in ('{secucodes}')
        # and end_date = '{end_date}'
        # """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
        #            end_date=end_date)
        query = """
        select mr.secucode, 1 as unitnv 
        from mf_mfreturn mr join (
        select secucode, max(end_date) end_date
        from mf_mfreturn
        where secucode in ('{secucodes}')
        and end_date < '{end_date}'
        group by secucode) me
        on mr.secucode = me.secucode
        and mr.end_date = me.end_date
        """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
                   end_date=end_date)
    else:
        #table_name = 'mf_return'
        # query = """
        # select secucode, unitnv
        # from mf_return
        # where secucode in ('{secucodes}')
        # and end_date = '{end_date}'
        # """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
        #            end_date=end_date)
        query = """
        select mr.secucode, mr.unitnv 
        from mf_return mr join (
        select secucode, max(end_date) end_date
        from mf_return
        where secucode in ('{secucodes}')
        and end_date < '{end_date}'
        group by secucode) me
        on mr.secucode = me.secucode
        and mr.end_date = me.end_date
        """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
                   end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_returns_group_by_date(secucodes, start_date, end_date):
    if isinstance(secucodes,list) == False:
        secucodes = [secucodes]
    try:
        query = """
         select secucode ,(exp(sum( complex_log_return))-1 ) as interval_return
        from mf_return
        where secucode in {}
        and end_date >= '{}'
        and end_date <= '{}'
        group by secucode
        """.format(str(tuple(secucodes)).replace(',)', ')'), start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

#2015年开始的数据
def get_fund_returns_five_all_start_date():

    try:
        query = """
                 select secucode ,complex_log_return log_return ,end_date
                from mf_return 
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_managers_secucodes_date(end_time):

    try:
        query = """
                 select secucode ,complex_log_return log_return ,end_date
                from mf_return where end_date <= '{end_time}'
                union 
                 select secucode ,complex_log_return log_return ,end_date
                from mf_mfreturn where end_date <= '{end_time}'
                """.format(end_time=end_time)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass