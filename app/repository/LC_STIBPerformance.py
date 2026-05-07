import pandas as pd
from app.utils import *

def get_kc_stock_price_by_date(stock_codes, date):
    try:
        query = """
        SELECT InnerCode stock_innercode, TradingDay end_date, ClosePrice close_price, TotalMV/10000 total_mv
        FROM LC_STIBPerformance
        WHERE TradingDay = '%s' and InnerCode in %s
        """ % (date, str(tuple(stock_codes)).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_last_kc_stock_price(stock_innercode, sdate, edate):
    try:
        query = """
        SELECT InnerCode stock_innercode, TradingDay end_date, ClosePrice close_price, TotalMV/10000 total_mv
        FROM LC_STIBPerformance
        WHERE TradingDay < '%s' 
        and TradingDay > '%s'
        and InnerCode = %s
        order by TradingDay desc limit 1
        """ % (edate, sdate, stock_innercode)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def read_kc_stock_price(stock_innercode, start_date, end_date):
    query = f"""
                select distinct TradingDay date, ClosePrice close, OpenPrice open, HighPrice high, 
                LowPrice low, 100 * TurnoverVolume turnover_volume, TurnoverValue turnover_value, 
                TurnoverRate turnover_rate
                from LC_STIBPerformance 
                where InnerCode = {stock_innercode}
                and TradingDay > '{start_date}'
                and TradingDay <= '{end_date}' 
                order by TradingDay desc
                """
    data_stock = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_stock


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from LC_STIBPerformance where jsid > {jsid} order by jsid limit 500
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1