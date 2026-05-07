import pandas as pd
from app.utils import *


def get_stock_valuation_data(stock_code):
    query = """
                  select secucode as stock_code,tradingday as report_date,negotiablemv_direct 
                  from stock_valuation 
                  where secucode ='{}'
                  """.format(stock_code)
    datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    datas['temp'] = datas['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    data = datas[datas['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    return data


def get_stock_valuation_max_updatatime(stock_code):
    query = """
                  select max(tradingday) as tradingday
                  from stock_valuation 
                  where secucode ='{}'
                  """.format(stock_code)
    datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = str(datas['tradingday'].tolist()[0])
    if max_updatetime == 'None':
        max_updatetime = '1990-1-1'
    return max_updatetime