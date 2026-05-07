import pandas as pd
from app.utils import *

def get_last_tradingday(date):
    """
    获取小于等于某一天的最后一个工作日

    Parameters
    ----------
    date : str或datetime
        日期

    Returns
    -------
    last_tradingday : datetime
        小于等于某一天的最后一个工作日

    """

    query = """
    SELECT TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate <= '%s'
    AND IfTradingDay = 1
    ORDER BY TradingDate DESC
    limit 1
    """ % (date)

    last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if last_tradingday.empty:
        return None
    last_tradingday = last_tradingday['TradingDay'].iloc[0]

    return last_tradingday

def get_last_tradingday_include(date):
    """
    获取小于等于某一天的最后一个工作日

    Parameters
    ----------
    date : str或datetime
        日期

    Returns
    -------
    last_tradingday : datetime
        小于等于某一天的最后一个工作日

    """

    query = """
    SELECT TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate <= '%s'
    AND IfTradingDay = 1
    ORDER BY TradingDate DESC
    limit 1
    """ % (date)

    last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if last_tradingday.empty:
        return None
    last_tradingday = last_tradingday['TradingDay'].iloc[0]

    return last_tradingday

def get_pre_tradingday(start, day_num):
    """
    获取最近一个有指数价格的日期之前N天的日期

    Parameters
    ----------
    day_num : int
        天数

    Returns
    -------
    pre_tradingday : datetime
        最近一个有指数价格的日期之前N天的日期

    """

    query = """
    SELECT TradingDate date
    FROM QT_TradingDayNew
         WHERE TradingDate <= '%s'
         AND IfTradingDay = 1
         AND SecuMarket = 83
         ORDER BY TradingDate DESC
         limit %s  
    """ % (start, day_num)

    pre_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if pre_tradingday.empty:
        return None
    pre_tradingday = pre_tradingday.date.tolist()[-1]

    return pre_tradingday


def get_trading_days(start, end):

    try:
        query = """    
        SELECT TradingDate TradingDay
        FROM QT_TradingDayNew
            WHERE TradingDate >= '%s' 
            and TradingDate <= '%s'
            AND IfTradingDay = 1
            AND SecuMarket = 83
        """ % (start, end)
        tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if not tradingday.empty:
            tradingday = tradingday.sort_values(by='TradingDay')
        else:
            tradingday = pd.DataFrame(columns=['TradingDay'], dtype=object)
        return tradingday
    finally:
        pass


def get_last_tradingday_before_date(date):

    try:
        query = """
            SELECT TradingDate TradingDay
            FROM QT_TradingDayNew
            WHERE TradingDate < '%s'
            AND IfTradingDay = 1
            AND SecuMarket = 83
            ORDER BY TradingDate DESC
            limit 1  
        """ % (date)
        last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
        last_tradingday = last_tradingday['TradingDay'].iloc[0]
        return last_tradingday
    finally:
        pass


def get_dates(start, end):

    try:
        query = """
        SELECT TradingDate TradingDay, IfTradingDay
        FROM QT_TradingDayNew
        WHERE TradingDate >= '%s'
        AND TradingDate <= '%s'
        AND SecuMarket = 83
        ORDER BY TradingDate DESC
        """ % (start, end)
        dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return dates
    finally:
        pass


def get_next_tradingday(date):
    """
    获取大于等于某一天的最后一个工作日
    input: date, str或datetime
    """

    query = """
    SELECT TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate >= '%s'
    AND IfTradingDay = 1
    ORDER BY TradingDate
    limit 1
    """ % (date)

    next_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if next_tradingday.empty:
        return None
    result = next_tradingday['TradingDay'].iloc[0]
    return pd.to_datetime(result)


def get_available_tradingdays(start, end):
    query = """
    SELECT TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE TradingDate > '%s' 
    AND TradingDate <= '%s'
    AND IfTradingDay = 1
    AND SecuMarket = 83
    """ % (start, end)

    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if tradingdays.empty:
        return pd.DataFrame()
    tradingdays = tradingdays.sort_values(by='TradingDay')
    return tradingdays


def get_second_last_tradingday(date):

    try:
        query = """
            SELECT TradingDate TradingDay
            FROM QT_TradingDayNew
            WHERE TradingDate < '%s'
            AND IfTradingDay = 1
            AND SecuMarket = 83
            ORDER BY TradingDate DESC
            limit 2  
        """ % (date)
        last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
        last_tradingday = last_tradingday['TradingDay'].iloc[1]
        return last_tradingday
    finally:
        pass


def get_third_last_tradingday(date):

    try:
        query = """
            SELECT TradingDate TradingDay
            FROM QT_TradingDayNew
            WHERE TradingDate < '%s'
            AND IfTradingDay = 1
            AND SecuMarket = 83
            ORDER BY TradingDate DESC
            limit 3  
        """ % (date)
        last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
        last_tradingday = last_tradingday['TradingDay'].iloc[2]
        return last_tradingday
    finally:
        pass


def get_period_tradingdays(start_date, end_date, if_hk=1):
    if if_hk:
        SecuMarket = [83, 72]
    else:
        SecuMarket = [83]
    query = """
    SELECT distinct TradingDate as end_date
    FROM QT_TradingDayNew
    WHERE IfTradingDay = 1
    AND SecuMarket in ({SecuMarket})
    AND TradingDate >= '{start_date}'
    AND TradingDate <= '{end_date}'
    order by TradingDate asc
    """.format(SecuMarket=','.join(str(m) for m in SecuMarket),
               start_date=start_date, end_date=end_date)
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return tradingdays


def get_three_tradingday(date):
    """
    获取每个月前3天
    input: date, str或datetime
    """

    query = """
    SELECT TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate >= '%s'
    AND IfTradingDay = 1
    ORDER BY TradingDate
    limit 3
    """ % (date)

    next_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if next_tradingday.empty:
        return None
    result = next_tradingday['TradingDay'].iloc[-1]
    return pd.to_datetime(result).strftime('%Y-%m-%d')