from __future__ import division
import pandas as pd
from app.utils import *


def index_price(code, sdate, edate):
    """
    提取特定指数的行情
    """
    try:
        query = """
            select distinct s.SecuCode, s.SecuAbbr, q.ClosePrice, q.Tradingday, q.PrevClosePrice 
            from QT_IndexQuote q inner join SecuMain s
            on q.InnerCode=s.InnerCode and s.SecuCode='%s' and q.Tradingday<='%s' and q.Tradingday>='%s'
            order by Tradingday;
            """ % (code, edate, sdate)
        index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return index_data
    finally:

        pass


def get_index_portfolio_analysis_use(codes, begin, end):
    """
    提取特定指数的行情
    """
    try:
        if len(codes) == 0:
            code_list = "(" + str(codes[0]) + ")"
        else:
            code_list = str(tuple(codes))
        query = """
            select distinct s.SecuCode, q.TradingDay, (q.ClosePrice/q.PrevClosePrice-1) r_m 
            from QT_IndexQuote q inner join SecuMain s
            on q.InnerCode=s.InnerCode and s.SecuCode in %s
            and q.TradingDay>='%s' and q.TradingDay<='%s'
            order by SecuCode, TradingDay;
            """ % (code_list, begin, end)
        index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return index_data
    finally:

        pass





def get_last_tradingday_hk(today):
    try:
        query = """
        SELECT TradingDay
        FROM QT_IndexQuote
        WHERE InnerCode = 1001098 and TradingDay < '%s'
        """ % today
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_data.TradingDay.max()
        return daily_data.TradingDay.max()
    finally:
        pass


