import pandas as pd
from app.utils import *


def get_last_tradingday(today):
    try:
        query = """
        SELECT TradingDate,	IfTradingDay
        FROM QT_TradingDayNew
        WHERE SecuMarket=83 and TradingDate < '%s'
        """ % today
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_data = daily_data.query("IfTradingDay == 1")
        daily_data.TradingDate.max()
        return daily_data.TradingDate.max()
    finally:
        pass


# 获取交易日
def Trade_Day(sday):
    try:
        query = """ select Q.TradingDate, Q.IfTradingDay
                    from  QT_TradingDayNew Q
                    where Q.SecuMarket = 83 and Q.TradingDate >= '%s' and Q.TradingDate <= '2030-01-01'
                """ % sday
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # data = data.query("IfTradingDay==1")
        return data
    finally:

        pass
