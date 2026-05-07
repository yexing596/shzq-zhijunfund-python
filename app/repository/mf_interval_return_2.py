import pandas as pd
from app.utils import *


def get_interval_rev(fund):
    query = """SELECT * FROM mf_interval_return_2 where DATE_SUB(CURDATE(), INTERVAL 6 DAY) <= EndDate and  InnerCode = %s""" % fund
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_some_indicators_lfp():
    try:
        query1 = """select InnerCode, interval_return_12, rank_12, rank_all_num_12
                   from mf_interval_return_2
                   where EndDate= (select max(EndDate) from mf_interval_return_2)
                """
        data1 = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        data1 = data1.rename(
            columns={'rank_12': 'interval_return_rank_12', 'rank_all_num_12': 'interval_return_rank_all_num_12'})

        query2 = """select InnerCode, maximum_drawdown_12, rank_12, rank_all_num_12
                   from mf_maximum_drawdown_2
                   where EndDate = (select max(EndDate) from mf_maximum_drawdown_2)
                """
        data2 = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
        data2 = data2.rename(
            columns={'rank_12': 'maximum_drawdown_rank_12', 'rank_all_num_12': 'maximum_drawdown_rank_all_num_12'})

        query3 = """select InnerCode, volatility_12, rank_12, rank_all_num_12
                   from mf_volatility_2
                   where EndDate = (select max(EndDate) from mf_volatility_2)
                """
        data3 = pd.read_sql(query3, DbUtil.get_conn('zhijunfund'))
        data3 = data3.rename(
            columns={'rank_12': 'volatility_rank_12', 'rank_all_num_12': 'volatility_rank_all_num_12'})

        query4 = """select InnerCode, sharpe_12, rank_12, rank_all_num_12
                   from mf_sharpe_2
                   where EndDate = (select max(EndDate) from mf_sharpe_2)
                """
        data4 = pd.read_sql(query4, DbUtil.get_conn('zhijunfund'))
        data4 = data4.rename(
            columns={'rank_12': 'sharpe_rank_12', 'rank_all_num_12': 'sharpe_rank_all_num_12'})

        tmp = data1.merge(data2, on='InnerCode', how='outer')
        tmp = tmp.merge(data3, on='InnerCode', how='outer')
        tmp = tmp.merge(data4, on='InnerCode', how='outer')
        return tmp
    finally:
        pass
