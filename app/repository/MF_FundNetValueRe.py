import pandas as pd
from app.utils import *


def get_fund_historical_nvs(fund_codes, start, end):
    """
    获取基金的历史收益率数据

    Parameters
    ----------
    fund_codes : list
        基金证券代码
    start : str或datetime
        起始日期
    end : str或datetime
        结束日期

    Returns
    -------
    fund_returns : dataframe
        基金收益率

    """

    query = """
    SELECT SM.SecuCode, NV.TradingDay, NV.UnitNVRestored UnitNV
    FROM MF_FundNetValueRe NV
    JOIN SecuMain SM
    ON SM.InnerCode = NV.InnerCode
    WHERE SM.SecuCode in %s 
    AND SM.SecuCategory = 8
    AND SM.ListedState = 1
    AND NV.TradingDay >= '%s'
    AND NV.TradingDay <= '%s'
    """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)

    fund_nvs = pd.read_sql(query, DbUtil.get_conn('jydb'))

    fund_nvs = fund_nvs.sort_values(by=['SecuCode', 'TradingDay'])
    fund_nvs['UnitNV'] = fund_nvs['UnitNV'].astype('float')

    return fund_nvs


def get_fund_historical_simple_return(fund_codes, start, end):
    query = """
    SELECT SM.SecuCode, NV.TradingDay, NV.NVRDailyGrowthRate/100 as fund_return
    FROM MF_FundNetValueRe NV
    JOIN SecuMain SM
    ON SM.InnerCode = NV.InnerCode
    WHERE SM.SecuCode in %s 
    AND SM.SecuCategory = 8
    AND SM.ListedState = 1
    AND NV.TradingDay >= '%s'
    AND NV.TradingDay <= '%s'
    """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
    fund_returns = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_returns = fund_returns.sort_values(by=['SecuCode', 'TradingDay'])
    fund_returns['fund_return'] = fund_returns['fund_return'].astype('float')

    return fund_returns


def accumulated_unit_nv(fund_codes):
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV2.NV/100000000 NV, MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV INNER join MF_NetValue MFNV2 
                    on MFNV.InnerCode = MFNV2.InnerCode AND 
                    MFNV.TradingDay = MFNV2.EndDate where MFNV.InnerCode IN %s 
                    order by MFNV.TradingDay
                """ % str(tuple(fund_codes))
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_nv
    finally:
        pass


def accumulated_unit_nv_type(fund, start, end):
    """

    提取目标基金池累计净值数据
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
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (fund, start, end)
        conn = DbUtil.get_conn('jydb')
        daily_nv = pd.read_sql(query, conn)
        conn.close()
        return daily_nv
    finally:
        pass


def accumulated_unit_nv_rev(code, start, end):
    """

    提取目标基金池累计净值数据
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
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored, MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (code, start, end)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv = daily_nv.rename(columns={'TradingDay': 'EndDate'})
        return daily_nv
    finally:
        pass


def accumulated_unit_nv_indicator(fund, start, end):
    """

    提取目标基金池累计净值数据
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
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV                    
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (fund, start, end)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv['Y_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y'))

        return daily_nv
    finally:
        pass


def get_daily_index_use_syl(fund, begin, end):
    try:
        query1 = """SELECT DISTINCT InnerCode, NV, EndDate
                   FROM MF_NetValue 
                   where InnerCode = %s AND EndDate >= '%s' AND 
                   EndDate <= '%s' 
                """ % (fund, begin, end)
        daily_nv_1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
        daily_nv_1['NV'] = daily_nv_1['NV'].fillna(method='ffill') #pre-emptive fill-in
        daily_nv_1 = daily_nv_1.rename(columns={'EndDate':'TradingDay'})

        query2 = """SELECT DISTINCT MFNV.InnerCode,MFNV.NVRDailyGrowthRate/100 r,MFNV.TradingDay, 
               MFGR.DailyBenchGR/100 rf
               FROM MF_FundNetValueRe MFNV 
               Inner join MF_BenchmarkGrowthRate MFGR 
               on MFNV.InnerCode = MFGR.InnerCode AND MFNV.TradingDay = MFGR.EndDate 
               where MFNV.InnerCode = %s AND MFNV.TradingDay >= '%s' AND 
               MFNV.TradingDay <= '%s' 
                """ % (fund, begin, end)
        daily_nv_2 = pd.read_sql(query2, DbUtil.get_conn('jydb'))

        daily_nv = pd.merge(daily_nv_1, daily_nv_2, how='inner',
                            on=['InnerCode','TradingDay'])
        daily_nv = daily_nv[['InnerCode', 'r', 'NV', 'TradingDay', 'rf']] #preserve original column order

        return daily_nv
    finally:
        pass


def manager_platform_get_fund_nv(inner_code, start):
    try:
        query = """select distinct se.ChiNameAbbr, mf.unitNVRestored, mf.TradingDay
        from MF_FundNetValueRe mf inner join SecuMain se on mf.InnerCode = se.InnerCode 
        where mf.InnerCode = %s and mf.TradingDay >= '%s' order by mf.TradingDay
        """ % (str(inner_code), start)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_fund_start_and_end_nv(innercode, start_date, end_date):
    query = """
    select TradingDay, UnitNVRestored
    from MF_FundNetValueRe
    where InnerCode = %s
    and TradingDay < '%s'
    order by TradingDay desc
    limit 1
    """ % (innercode, start_date)
    start_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if start_nv.empty:
        query = """
        select TradingDay, UnitNVRestored
        from MF_FundNetValueRe
        where InnerCode = %s
        and TradingDay >= '%s'
        order by TradingDay
        limit 1
        """ % (innercode, start_date)
        start_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))

    query = """
    select TradingDay, UnitNVRestored
    from MF_FundNetValueRe
    where InnerCode = %s
    and TradingDay <= '%s'
    order by TradingDay desc
    limit 1
    """ % (innercode, end_date)
    end_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))

    end_nv = end_nv.append(start_nv)
    nvs = end_nv.sort_values(by='TradingDay')
    return nvs


def get_daily_growth(innercode, start_date, end_date):
    query = """
    select TradingDay, NVRDailyGrowthRate/100 as fund_return from MF_FundNetValueRe
    where InnerCode = %s and TradingDay >= '%s' and TradingDay <= '%s' order by TradingDay
    """ % (str(innercode), start_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def accumulated_unit_nv_rev_all(code):
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored, MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV
                    where MFNV.InnerCode = %s
                    order by MFNV.TradingDay
                """ % code
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv = daily_nv.rename(columns={'TradingDay': 'EndDate'})
        return daily_nv
    finally:
        pass


def get_daily_growth_lfp(innercode, s_day, all_data=1):
    if all_data == 1:
        query = """
        select TradingDay, NVRDailyGrowthRate/100 as fund_return from MF_FundNetValueRe
        where InnerCode = %s order by TradingDay
        """ % (str(innercode))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        query = """
        select TradingDay, NVRDailyGrowthRate/100 as fund_return from MF_FundNetValueRe
        where InnerCode = %s  and TradingDay >= '%s'
        """ % (str(innercode), s_day)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def get_nv_portfolio_analysis_use(fund_codes, begin_date, end_date):
    try:
        if len(fund_codes) == 1:
            fund_list = "(" + str(fund_codes[0]) + ")"
        else:
            fund_list = str(tuple(fund_codes))
        query = """select InnerCode, TradingDay, NVRDailyGrowthRate/100 fund_return 
        from MF_FundNetValueRe where InnerCode in %s and TradingDay >= '%s' 
        and TradingDay <= '%s' order by InnerCode, TradingDay
        """ % (fund_list, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def accumulated_unit_nv_good_funds_indicator(df, start):
    code_list = tuple(df['InnerCode'].unique())
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV                    
                    where MFNV.InnerCode in %s 
                    AND MFNV.TradingDay >= '%s'
                """ % (code_list, start)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_nv
    finally:
        pass


def get_complex_nv(dates, code):
    try:
        query = """
        select InnerCode, TradingDay, UnitNV, UnitNVRestored complexnv
        from MF_FundNetValueRe
        where InnerCode = %s
        and TradingDay in %s
        """ % (code, str(tuple(dates)).replace(',)', ')'))
        complexnv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return complexnv
    finally:
        pass


def get_current_complex_nv(code):
    try:
        query = """
        select InnerCode, TradingDay, UnitNV, UnitNVRestored complexnv
        from MF_FundNetValueRe
        where InnerCode = %s
        order by TradingDay desc 
        limit 2
        """ % (code)
        current_complex_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        current_complex_nv = current_complex_nv.sort_values(by='TradingDay')
        return current_complex_nv
    finally:
        pass


def get_funds_complex_nvs(innercodes, start_date, end_date):
    try:
        query = """
            SELECT InnerCode, TradingDay, UnitNV, UnitNVRestored
            FROM MF_FundNetValueRe
            WHERE InnerCode in %s
            AND TradingDay >= '%s'
            AND TradingDay <= '%s'
            """ % (str(tuple(innercodes)).replace(',)', ')'), start_date, end_date)
        fund_nvs = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_nvs = fund_nvs.sort_values(by=['InnerCode', 'TradingDay'])
        return fund_nvs
    finally:
        pass


def accumulated_unit_nv_indicator_all(fund):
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
        query = """SELECT DISTINCT InnerCode,UnitNVRestored,
                    TradingDay
                    FROM MF_FundNetValueRe                 
                    where InnerCode = %s and TradingDay = (select max(TradingDay) from MF_FundNetValueRe where InnerCode = %s)
                """ % (fund, fund)
        daily_max = pd.read_sql(query, DbUtil.get_conn('jydb'))

        query1 = """SELECT DISTINCT InnerCode,UnitNVRestored,
                    TradingDay
                    FROM MF_FundNetValueRe                 
                    where InnerCode = %s and TradingDay = (select min(TradingDay) from MF_FundNetValueRe where InnerCode = %s)
                """ % (fund, fund)
        daily_min = pd.read_sql(query1, DbUtil.get_conn('jydb'))

        df = pd.concat([daily_max,daily_min])
        return df
    finally:
        pass


def get_complex_nvs_by_fund(innercodes):
    if len(innercodes) > 1:
        sub = 'where InnerCode in ' + \
               str(tuple(innercodes)).replace(',)', ')')
    else:
        sub = 'where InnerCode = ' + str(innercodes[0])
    query1 = """
    SELECT InnerCode innercode, TradingDay end_date, UnitNV unitnv, GrowthRateFactor growth_rate_factor, 
    UnitNVRestored complexnv, JSID jsid
    FROM MF_FundNetValueRe
    %s
    """ % (sub)
    funds_nv = pd.read_sql(query1, DbUtil.get_conn('jydb'))

    if len(funds_nv) == 0:
        return pd.DataFrame(
            columns=['innercode', 'end_date', 'unitnv', 'growth_rate_factor', 'complexnv', 'jsid'])
    funds_nv = funds_nv.sort_values(by='end_date', ascending=True)
    funds_nv = funds_nv.reset_index(drop=True)
    funds_nv.loc[funds_nv['complexnv'].isna(), 'complexnv'] = funds_nv['unitnv']

    return funds_nv


def get_last_complexnv_date(innercodes, date):
    try:
        query = """
        select max(TradingDay) end_date
        from MF_FundNetValueRe
        where InnerCode in %s
        and TradingDay < (
        select min(TradingDay) end_date
        from MF_FundNetValueRe
        where InnerCode in %s
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_complex_nvs_by_date(innercodes, date):
    try:
        query = """
        select InnerCode innercode, TradingDay end_date, UnitNV unitnv, GrowthRateFactor growth_rate_factor, 
        UnitNVRestored complexnv
        from MF_FundNetValueRe
        where InnerCode in %s
        and TradingDay = (
        select max(TradingDay) end_date
        from MF_FundNetValueRe
        where InnerCode in %s
        and TradingDay < (
        select min(TradingDay) end_date
        from MF_FundNetValueRe
        where InnerCode in %s
        and UpdateTime > '%s'))

        UNION

        select InnerCode innercode, TradingDay end_date, UnitNV unitnv, GrowthRateFactor growth_rate_factor, 
        UnitNVRestored complexnv
        from MF_FundNetValueRe
        where InnerCode in %s
        and TradingDay >= (
        select min(TradingDay) end_date
        from MF_FundNetValueRe
        where InnerCode in %s
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        if len(data) == 0:
            return pd.DataFrame(
                columns=['innercode', 'end_date', 'unitnv', 'growth_rate_factor', 'complexnv'])

        data = data.sort_values(by='end_date', ascending=True)
        data = data.reset_index(drop=True)
        data.loc[data['complexnv'].isna(), 'complexnv'] = data['unitnv']
        return data
    finally:
        pass


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from MF_FundNetValueRe where jsid > {jsid} order by jsid limit 500
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1