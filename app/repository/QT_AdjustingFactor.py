import pandas as pd
from app.utils import *


def read_stock_price_factor(stock_code: str):
    query = f"""
            select distinct qaf.ExDiviDate, qaf.RatioAdjustingFactor factor
            from QT_AdjustingFactor qaf
                inner join
                SecuMain sm
                on qaf.InnerCode = sm.InnerCode
                and sm.SecuCategory = 1
            where sm.SecuCode = '{stock_code}'
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_factor


def read_stock_share_factor(stock_list, current_date):
    query = f"""
            select distinct qaf.ExDiviDate, sm.SecuCode stock_code, 
                            qaf.AccuBonusShareRatio factor
            from QT_AdjustingFactor qaf
                inner join
                SecuMain sm
                on qaf.InnerCode = sm.InnerCode
                and sm.SecuCategory = 1
            where sm.SecuCode in {str(tuple(stock_list)).replace(',)', ')')}
            and qaf.ExDiviDate <= '{current_date}'
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_factor


def read_a_share_adjusting_factor(stock_innercode):
    query = f"""
            select distinct ExDiviDate, RatioAdjustingFactor factor
            from QT_AdjustingFactor
            where InnerCode = {stock_innercode}
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data_factor


def read_a_share_adjusting_factor_by_date(stock_innercode, update_time):
    query = f"""
            select distinct ExDiviDate, RatioAdjustingFactor factor, XGRQ
            from QT_AdjustingFactor
            where InnerCode = {stock_innercode}
            order by ExDiviDate desc
            """
    data_factor = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data_factor = data_factor[data_factor['XGRQ'] > update_time]
    return data_factor

