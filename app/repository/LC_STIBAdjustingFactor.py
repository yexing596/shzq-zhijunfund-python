import pandas as pd
from app.utils import *


def read_kc_share_adjusting_factor(stock_innercode):
    query = f"""
            select distinct ExDiviDate, RatioAdjustingFactor factor
            from LC_STIBAdjustingFactor
            where InnerCode = {stock_innercode}
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_factor


def read_kc_share_adjusting_factor_by_date(stock_innercode, update_time):
    query = f"""
            select distinct ExDiviDate, RatioAdjustingFactor factor, UpdateTime 
            from LC_STIBAdjustingFactor
            where InnerCode = {stock_innercode}
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data_factor = data_factor[data_factor['UpdateTime'] > update_time]
    return data_factor