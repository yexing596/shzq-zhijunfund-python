import pandas as pd
from app.utils import *

def get_accumulated_nv(dates, code):
    try:
        query = """
        select InnerCode innercode, EndDate tradingDay, UnitNV, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode = %s
        and EndDate in %s
        """ % (code, str(tuple(dates)).replace(',)', ')'))
        accuunitnv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        accuunitnv = accuunitnv.sort_values(by='tradingDay')
        return accuunitnv
    finally:
        pass


def get_current_accumulated_nv(code):
    try:
        query = """
        select InnerCode innercode, EndDate tradingDay, UnitNV, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode = %s
        order by EndDate desc
        limit 2
        """ % (code)
        accuunitnv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        accuunitnv = accuunitnv.sort_values(by='tradingDay')
        return accuunitnv
    finally:
        pass


def get_monetary_daily_profit(innercodes, start_date):
    try:
        query = """
        select InnerCode, EndDate, DailyProfit
        from MF_NetValue
        where InnerCode in %s
        and EndDate >= '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), start_date)
        daily_profit = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_profit
    finally:
        pass


def get_funds_accuunit_nvs(innercodes, start_date):

    try:
        query = """
        select InnerCode, EndDate tradingDay, UnitNV, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode in %s
        and EndDate >= '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), start_date)
        fund_nvs = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_nvs = fund_nvs.sort_values(by=['innercode', 'tradingDay'])
        return fund_nvs
    finally:
        pass


def get_funds_update_accuunit_nvs(innercodes, start_date):

    try:
        query = """
        select InnerCode innercode, EndDate tradingDay, UnitNV, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode in %s
        and EndDate > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), start_date)
        fund_nvs = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_nvs = fund_nvs.sort_values(by=['innercode', 'tradingDay'])
        return fund_nvs
    finally:
        pass


def get_update_monetary_daily_profit(innercodes, start_date):
    try:
        query = """
        select InnerCode, EndDate, DailyProfit
        from MF_NetValue
        where InnerCode in %s
        and EndDate > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), start_date)
        daily_profit = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_profit = daily_profit.sort_values(by=['InnerCode', 'EndDate'])
        return daily_profit
    finally:
        pass


def get_nv_by_universe(fund_universe, date):
    # 获取universe对应的净值数据，用于指数计算
    #
    # fund_universe: list of funds
    # date: InfoPublDate
    fund_list_str = '(\'' + '\',\''.join(fund_universe) + '\')'
    query = """
        SELECT InnerCode, InfoPublDate, NV
        FROM  JYDB.MF_NetValue 
        WHERE  InnerCode in %s and InfoPublDate < '%s'
        ORDER BY InnerCode, InfoPublDate
    """ % (fund_list_str, date)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data["NV"].fillna(method = "ffill",inplace = True)
    result = data.groupby("InnerCode").tail(1)
    return result


def get_unit_net(InnerCode, start_date, today):
    query = """
    select InnerCode, EndDate, UnitNV, DailyProfit 
    from MF_NetValue 
    where innercode = %s
    and EndDate between '%s' and '%s' 

    """ % (InnerCode, start_date, today)  # quotation needed before dates

    unit_net = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return unit_net


def get_funds_historical_size(innercodes, start_date):
    try:
        query = """
        select InnerCode, EndDate, NV
        from MF_NetValue
        where InnerCode in %s
        and EndDate >= '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), start_date)

        fund_sizes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_sizes = fund_sizes.sort_values(by=['InnerCode', 'EndDate'])
        return fund_sizes
    finally:
        pass


def read_fund_nv(fund_list, date):
    """
    Note: fund_list is of type list.
    """

    query = """
            select distinct InnerCode, NV, EndDate
            from JYDB.MF_NetValue
            where InnerCode in %s
            and EndDate < '%s'
            and NV is not null
            """ % (str(tuple(fund_list)).replace(',)', ')'), date)

    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return data


def get_size_by_date(innercode, date):
    try:
        query = """
        select InnerCode, EndDate, NV
        from MF_NetValue
        where InnerCode = %s
        and EndDate <= '%s'
        and NV is not null
        limit 1
        """ % (str(tuple(innercode)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_size_by_fund(innercodes):
    try:
        query = """
        select InnerCode, EndDate, NV
        from MF_NetValue
        where InnerCode in %s
        and NV is not null
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_unit_nets(fund_innercodes, start_date, today):
    query = """
    select InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate
    from MF_NetValue 
    where innercode in %s
    and EndDate between '%s' and '%s' 

    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)  # quotation needed before dates

    unit_net = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return unit_net


def get_unit_net_by_date(fund_innercodes, date):
    query = """
    select InnerCode, EndDate, UnitNV, DailyProfit 
    from MF_NetValue 
    where innercode in %s
    and EndDate = '%s' 
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), date)  # quotation needed before dates

    unit_net = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return unit_net


def get_accuunit_nvs_by_fund(innercodes):
    query1 = """
    SELECT InnerCode innercode, EndDate end_date,
        UnitNV unitnv, AccumulatedUnitNV accuunitnv
    FROM MF_NetValue
    WHERE InnerCode in %s
    """ % (str(tuple(innercodes)).replace(',)', ')'))
    funds_nv = pd.read_sql(query1, DbUtil.get_conn('jydb'))

    if len(funds_nv) == 0:
        return pd.DataFrame(
            columns=['innercode', 'end_date', 'unitnv', 'accuunitnv'])
    funds_nv = funds_nv.sort_values(by='end_date', ascending=True)
    funds_nv = funds_nv.reset_index(drop=True)
    funds_nv.loc[funds_nv['accuunitnv'].isna(), 'accuunitnv'] = funds_nv['unitnv']

    return funds_nv


def get_accuunit_nvs_by_date(innercodes, date):

    try:
        query = """
        select InnerCode innercode, EndDate end_date,
           UnitNV unitnv, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode in %s
        and EndDate = (
        select max(EndDate) end_date
        from MF_NetValue
        where InnerCode in %s
        and EndDate < (
        select min(EndDate) end_date
        from MF_NetValue
        where InnerCode in %s
        and XGRQ > '%s'))

        UNION

        select InnerCode innercode, EndDate end_date,
           UnitNV unitnv, AccumulatedUnitNV accuunitnv
        from MF_NetValue
        where InnerCode in %s
        and EndDate >= (
        select min(EndDate) end_date
        from MF_NetValue
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if len(data) == 0:
            return pd.DataFrame(
                columns=['innercode', 'end_date', 'unitnv', 'accuunitnv'])

        data = data.sort_values(by='end_date', ascending=True)
        data = data.reset_index(drop=True)
        data.loc[data['accuunitnv'].isna(), 'accuunitnv'] = data['unitnv']
        return data
    finally:
        pass


def get_last_accuunitnv_date(innercodes, date):
    try:
        query = """
        select max(EndDate) end_date
        from MF_NetValue
        where InnerCode in %s
        and EndDate < (
        select min(EndDate) end_date
        from MF_NetValue
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_fund_size_by_codes(innercodes):
    try:
        query = """
        select InnerCode innercode, EndDate report_date, NV size
        from MF_NetValue 
        where InnerCode in %s
        and NV is not null
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_fund_size_by_codes_simple(innercodes):
    try:
        query = """
        select InnerCode innercode, EndDate report_date, NVII size, CombNVII total_size 
        from MF_ScaleAnalysis 
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_fund_size_by_codes_new(innercodes):
    # 基金份额取jydb.MF_SharesChange.EndShares（StatPeriod = 993 and EndDate <= 基金终止日期）
    # 单位净值取jydb.MF_NetValue.UnitNV（EndDate取小于等于MF_SharesChange.EndDate的最大值）
    try:
        data = pd.DataFrame()
        query_shares = """
        select InnerCode innercode, EndDate report_date, EndShares shares
        from MF_SharesChange 
        where InnerCode in %s
        and StatPeriod=993
        order by EndDate
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        shares = pd.read_sql(query_shares, DbUtil.get_conn('jydb'))

        query_netValue = """
        select EndDate report_date, UnitNV
        from MF_NetValue 
        where InnerCode in %s
        order by EndDate
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        netValue = pd.read_sql(query_netValue, DbUtil.get_conn('jydb'))

        if len(netValue) > 0 and len(shares) > 0:
            data = pd.merge_asof(shares, netValue, left_on='report_date', right_on='report_date', direction='backward')
            data['size'] = data['shares'] * data['UnitNV']
            data = data.dropna()
        return data
    finally:
        pass


def get_fund_size_by_date(innercodes, date):
    try:
        query = """
        select InnerCode innercode, EndDate report_date, NV size
        from MF_NetValue 
        where InnerCode in %s
        and NV is not null
        and XGRQ > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_fund_size_by_date_simple(innercodes, date):
    try:
        query = """
        select InnerCode innercode, EndDate report_date, NVII size, CombNVII total_size 
        from MF_ScaleAnalysis 
        where InnerCode in %s
        and UpdateTime > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_max_updatetime_all(table_name):
    query = """
    select max(update_time) update_time
    from %s
    """ % (table_name)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if max_updatetime['update_time'].loc[0] == None:
        return None
    max_updatetime = max_updatetime['update_time'].loc[0].strftime('%Y-%m-%d')
    return max_updatetime

def get_all_hist_funds_update(date):
    query = """
    select a.* from
    (
        select InnerCode innercode, SecuCode secucode, MainCode maincode, ListedState listed_state, 
        StartDate start_date, main_secucode
        from fund_information
    )a
    inner join
    (
        SELECT DISTINCT InnerCode  innercode
        FROM jydb.MF_SharesChange 
        WHERE StatPeriod=993
        and XGRQ > '{date}'
    )b
    ON a.innercode = b.innercode 
    """.format(date=date)

    all_funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return all_funds

def get_all_hist_funds_update_new(date):
    query = """
    select a.* from
    (
        select InnerCode innercode, SecuCode secucode, MainCode maincode, ListedState listed_state, 
        StartDate start_date, main_secucode
        from fund_information
    )a
    inner join
    (
        SELECT DISTINCT InnerCode  innercode
        FROM jydb.MF_ScaleAnalysis 
        where UpdateTime > '{date}'
    )b
    ON a.innercode = b.innercode 
    """.format(date=date)

    all_funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return all_funds


def get_fund_size_by_date_new(innercodes, date):

    # 基金份额取jydb.MF_SharesChange.EndShares（StatPeriod = 993 and EndDate <= 基金终止日期）
    # 单位净值取jydb.MF_NetValue.UnitNV（EndDate取小于等于MF_SharesChange.EndDate的最大值）
    try:
        query_shares = """
        select InnerCode innercode, EndDate report_date, EndShares shares
        from MF_SharesChange 
        where InnerCode in %s
        and StatPeriod=993
        and XGRQ > '%s'
        order by EndDate
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        shares = pd.read_sql(query_shares, DbUtil.get_conn('jydb'))

        if len(shares) == 0:
            return pd.DataFrame()

        query_netValue = """
        select EndDate report_date, UnitNV
        from MF_NetValue 
        where InnerCode in %s
        order by EndDate
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        netValue = pd.read_sql(query_netValue, DbUtil.get_conn('jydb'))

        if len(netValue) > 0 and len(shares) > 0:
            data = pd.merge_asof(shares, netValue, left_on='report_date', right_on='report_date',
                                 direction='backward')
            data['size'] = data['shares'] * data['UnitNV']
            data = data.dropna()
        return data
    finally:
        pass

def get_fund_unitnv(innercode, date):
    try:
        query = """
        select InnerCode innercode, EndDate report_date, UnitNV unitnv
        from MF_NetValue
        where InnerCode = %s
        and EndDate = '%s'
        """ % (innercode, date)
        start_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return start_nv
    finally:
        pass


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from MF_NetValue where jsid>{jsid}  order by jsid  limit 500
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1