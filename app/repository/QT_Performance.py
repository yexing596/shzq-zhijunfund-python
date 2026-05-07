import pandas as pd
from app.utils import *


def get_stock_daily(start, end, fund_list):
    try:
        query = """
        SELECT qt.InnerCode, qt.TradingDay, qt.ChangePCT/100 AS ChangePCT
        FROM QT_Performance qt
        WHERE qt.TradingDay >= '%s' AND qt.TradingDay <= '%s'  
        AND qt.InnerCode IN %s
        UNION
        SELECT hk.InnerCode, hk.TradingDay, hk.ChangePCT/100 AS ChangePCT
        FROM QT_HKDailyQuote hk
        WHERE hk.TradingDay >= '%s' AND hk.TradingDay <= '%s'
        AND hk.InnerCode IN %s
        """ % (start, end, str(tuple(fund_list.unique())).replace(',)', ')'),
               start, end, str(tuple(fund_list.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_price_nv(stock_codes, e_day):
    try:
        query = """
        SELECT qt.InnerCode, qt.TradingDay, qt.ClosePrice,qt.TotalMV
        FROM QT_Performance qt
        WHERE qt.TradingDay >= '%s' and qt.InnerCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass

def get_one_price_nv(stock_codes, e_day):
    try:
        query = """
        SELECT qt.InnerCode, qt.TradingDay, qt.ClosePrice,qt.TotalMV
        FROM QT_Performance qt
        WHERE qt.TradingDay = '%s' and qt.InnerCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def read_stock_price(stock_innercode, start_date, end_date):
    query = f"""
                select distinct TradingDay date, ClosePrice close, OpenPrice open, HighPrice high, 
                LowPrice low, 100 * TurnoverVolume turnover_volume, TurnoverValue/100 turnover_value, 
                TurnoverRate turnover_rate
                from QT_Performance 
                where InnerCode = {stock_innercode}
                and TradingDay > '{start_date}'
                and TradingDay <= '{end_date}'
                order by TradingDay desc
                """
    data_stock = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_stock


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from QT_Performance where jsid > {jsid} order by jsid limit 500
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1


def get_stock_price_by_date(stock_codes, date):
    try:
        query = """
        SELECT InnerCode stock_innercode, TradingDay end_date, ClosePrice close_price, TotalMV total_mv
        FROM QT_Performance
        WHERE TradingDay = '%s' and InnerCode in %s
        """ % (date, str(tuple(stock_codes)).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_last_stock_price(stock_innercode, sdate, edate):
    try:
        query = """
        SELECT InnerCode stock_innercode, TradingDay end_date, ClosePrice close_price, TotalMV total_mv
        FROM QT_Performance
        WHERE TradingDay < '%s' 
        and TradingDay > '%s'
        and InnerCode = %s
        order by TradingDay desc limit 1
        """ % (edate, sdate, stock_innercode)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def read_stock_adj_ret(stock_code, current_date, start_date):
    query = f"""
            select distinct qp.TradingDay, qp.InnerCode, qp.ClosePrice, sm.SecuCode
            from QT_Performance qp
                inner join
                SecuMain sm
                on qp.InnerCode = sm.InnerCode
                and sm.SecuCategory = 1
            where sm.SecuCode = '{stock_code}'
            and qp.TradingDay <= '{current_date}'
            and qp.TradingDay > '{start_date}'
            order by qp.TradingDay desc
            """
    data_stock = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_stock


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from QT_Performance where jsid > {jsid} order by jsid limit 1000
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1