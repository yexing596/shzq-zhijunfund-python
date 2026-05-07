import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fund_original_nvs(code, start_date, end_date):
    query = """
    SELECT secucode SecuCode, end_date EndDate, unitnv UnitNV, complexnv ComplexNV, EXP(complex_log_return) - 1 complex_return
    FROM mf_return WHERE secucode = '{code}' AND end_date >= '{start_date}'
    AND end_date <= '{end_date}' order by end_date desc
    """.format(code=code, start_date=start_date, end_date=end_date)
    fund_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_nv_and_return_period


def get_all_funds_returns(secucodes, date):
    try:
        query = """
        SELECT innercode InnerCode, secucode SecuCode, end_date EndDate, complex_log_return log_return
        FROM mf_return_orig
        WHERE end_date = '%s'
        and secucode in %s
        """ % (date, str(tuple(secucodes)).replace(',)', ')'))
        funds_daily_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_returns = funds_daily_returns.dropna(subset=['log_return'])
        funds_daily_returns['log_return'] = funds_daily_returns['log_return'].astype('float')
        funds_daily_returns['simple_return'] = funds_daily_returns['log_return'].apply(lambda s: np.exp(s) - 1)
        return funds_daily_returns
    finally:
        pass