import pandas as pd
import numpy as np
from app.utils import *


def get_funds_returns(codes, start, end):
    try:
        query = """
        SELECT SecuCode, InnerCode, EndDate TradingDay, complex_log_return log_return
        FROM mutual_fund_ret
        WHERE SecuCode in %s
        AND EndDate >= '%s'
        AND EndDate <= '%s'
        """ % (str(tuple(codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(by=['SecuCode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_funds_returns_by_innercodes(fund_codes, start, end):
    try:
        query = """
        SELECT SecuCode, EndDate TradingDay, complex_log_return log_return
        FROM mutual_fund_ret
        WHERE InnerCode in %s
        AND EndDate >= '%s'
        AND EndDate <= '%s'
        """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(by=['SecuCode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_fund_interval_return(fund_innercode, start_date, end_date):
    query = """
    SELECT EndDate, ComplexNV
    FROM mutual_fund_ret
    WHERE InnerCode = {InnerCode}
    AND EndDate >= '{start_date}'
    ORDER BY EndDate asc
    LIMIT 1
    """.format(InnerCode=fund_innercode,
               start_date=start_date)
    fund_nv_and_return_start = pd.read_sql(query, DbUtil.get_conn())
    if fund_nv_and_return_start.empty:
        return np.nan
    query = """
    SELECT EndDate, ComplexNV
    FROM mutual_fund_ret
    WHERE InnerCode = {InnerCode}
    AND EndDate > '{start_date}'
    AND EndDate <= '{end_date}'
    ORDER BY EndDate desc
    LIMIT 1
    """.format(InnerCode=fund_innercode, start_date=start_date,
               end_date=end_date)
    fund_nv_and_return_end = pd.read_sql(query, DbUtil.get_conn())
    if fund_nv_and_return_end.empty:
        return np.nan
    fund_nv_and_return_end = fund_nv_and_return_end.append(fund_nv_and_return_start)
    fund_nv_and_return_end = fund_nv_and_return_end.sort_values(by='EndDate')
    fund_interval_return = fund_nv_and_return_end['ComplexNV'].iloc[-1] \
                           / fund_nv_and_return_end['ComplexNV'].iloc[0] - 1
    return fund_interval_return


def get_InnerCode_returns(fund_codes, start, end):
    try:
        query = """
        SELECT InnerCode, EndDate TradingDay, complex_log_return log_return
        FROM mutual_fund_ret
        WHERE InnerCode in %s
        AND EndDate >= '%s'
        AND EndDate <= '%s'
        """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.sort_values(
            by=['InnerCode', 'TradingDay'])
        funds_daily_returns['log_return'] = funds_daily_returns[
            'log_return'].astype('float')
        return funds_daily_returns
    finally:
        pass


def get_complex_returns(fund_code, start, end):
    try:
        query = """
        SELECT InnerCode, EndDate TradingDay, complexnv
        FROM mutual_fund_ret
        WHERE InnerCode = %s
        AND EndDate >= '%s'
        AND EndDate <= '%s'
        """ % (str(fund_code), start, end)
        complex_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return complex_returns
    finally:
        pass


def get_fund_netvaluere(fund_code):

    try:
        query = """
        SELECT SecuCode, EndDate, complexnv, complex_log_return
        FROM mutual_fund_ret
        WHERE SecuCode = '%s'
        """ % (fund_code)

        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='EndDate')
        return complexnv
    finally:
        pass


def get_fund_netvaluere_by_period(fund_code, start, end):

    try:
        query = """
        SELECT SecuCode, EndDate, complexnv, complex_log_return fund_return
        FROM mutual_fund_ret
        WHERE SecuCode = '%s'
        and EndDate >= '%s'
        and EndDate < '%s'
        """ % (fund_code, start, end)

        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='EndDate')
        return complexnv
    finally:
        pass


def get_fund_start_end_nvs(fund):
    """

    提取目标基金池累计净值开始 和 结束
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    # secu_tuple = obtian_secu_tuple(fund_df)
    try:
        query = """SELECT SecuCode, complexnv,
                    EndDate
                    FROM mutual_fund_ret                 
                    where SecuCode = '%s' and EndDate = (select max(EndDate) from mutual_fund_ret where SecuCode = '%s')
                """ % (fund, fund)
        daily_max = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        query1 = """SELECT SecuCode, complexnv,
                    EndDate
                    FROM mutual_fund_ret                 
                    where SecuCode = '%s' and EndDate = (select min(EndDate) from mutual_fund_ret where SecuCode = '%s')
                """ % (fund, fund)
        daily_min = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))

        df = pd.concat([daily_max, daily_min])
        return df
    finally:
        pass
# def get_all_funds_returns_lfp():
#     try:
#         query = """
#         SELECT InnerCode, SecuCode, EndDate, complex_log_return log_return
#         FROM mutual_fund_ret
#         WHERE EndDate = (select max(EndDate) from mutual_fund_ret)
#         """
#         funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
#         funds_daily_returns['simple_return'] = funds_daily_returns['log_return'].apply(lambda s: np.exp(s) - 1)
#         return funds_daily_returns
#     finally:
#         pass

def get_fund_return_without_start(code, start, end):
    try:
        query = """
        select SecuCode, EndDate, complex_log_return
        from mutual_fund_ret
        where SecuCode = '%s'
        and EndDate > '%s'
        and EndDate <= '%s'
        order by EndDate 
        """ % (code, start, end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
