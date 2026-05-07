import pandas as pd
from app.utils import *


# note: nv is calculated by taking the average of asset classes' mv over ratio_nv,
# to avoid inaccuracy in case of funds with several share classes (e.g. 001236).


def get_max_update_time():
    query = """
                   select max(update_time) as update_time
                   from mf_fundtradeinfo 
                   """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = str(max_time['update_time'].tolist()[0])

    if max_updatetime  == 'None':
        max_updatetime = '2000-01-01'
    return max_updatetime


def get_fund_trading_info(max_updata, yesterday):
    query = """
               select InnerCode innercode,ReportDate report_date,BuyingCost buying_cost,SellingIncome selling_income,TurnoverRate turnover_rate
               from MF_FundTradeInfo  
             where XGRQ  >  '{}' and XGRQ <= '{}'

                       """.format(max_updata, yesterday)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data

