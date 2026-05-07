import pandas as pd
import numpy as np
from app.utils import *


def get_all_funds_returns_lfp():
    try:
        query = """
        SELECT innercode InnerCode, secucode SecuCode, end_date EndDate, complex_log_return log_return
        FROM mf_return_orig
        WHERE end_date = (select max(end_date) from mf_return_orig)
        """
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.dropna(subset=['log_return'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        funds_daily_returns['simple_return'] = funds_daily_returns['log_return'].apply(lambda s: np.exp(s) - 1)
        return funds_daily_returns
    finally:
        pass


def get_mutual_fund_ret(fund_universe, date):
    # 从mutual_fund_ret_new表取daily return
    #
    # 基金池fund_universe: list of fund InnerCode
    # 日期date: datetime object
    # return: dataframe of rets
    fund_list_str = '(\'' + '\',\''.join(fund_universe) + '\')'
    query = """
            SELECT InnerCode, EndDate, (EXP(complex_log_return) - 1) as SimpleRet
            FROM zhijunfund.mutual_fund_ret_new
            WHERE InnerCode in %s and EndDate = '%s'
        """ % (fund_list_str, date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data["SimpleRet"] = data["SimpleRet"].astype(float)
    return data


def get_last_mf_ret_update_date():
    # 取最新一次daily return更新的日期
    #
    # return: datetime object

    query = """
        SELECT MAX(EndDate) as EndDate
        FROM zhijunfund.mutual_fund_ret_new
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data["EndDate"].loc[0]


def get_fund_original_nvs(code, start_date, end_date):
    query = """
    SELECT SecuCode, EndDate, UnitNV, AccuUnitNV, ComplexNV, EXP(complex_log_return) - 1 complex_return
    FROM zhijunfund.mutual_fund_ret_new WHERE SecuCode = '{code}' AND EndDate >= '{start_date}'
    AND EndDate <= '{end_date}' order by EndDate desc
    """.format(code=code, start_date=start_date, end_date=end_date)
    fund_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn())
    return fund_nv_and_return_period
