import pandas as pd
from app.utils import *

def get_price_nv_hk(stock_codes, e_day):
    try:
        query = """
        SELECT qt.InnerCode, qt.TradingDay, qt.ClosePrice,qt.HKStkMV
        FROM QT_HKDailyQuoteIndex qt
        WHERE qt.TradingDay >= '%s' and qt.InnerCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass

def get_one_price_nv_hk(stock_codes, e_day):
    try:
        query = """
        SELECT qt.InnerCode, qt.TradingDay, qt.ClosePrice,qt.HKStkMV
        FROM QT_HKDailyQuoteIndex qt
        WHERE qt.TradingDay = '%s' and qt.InnerCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass