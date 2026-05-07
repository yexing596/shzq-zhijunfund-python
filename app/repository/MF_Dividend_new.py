import pandas as pd
from app.utils import *


def get_dividend(InnerCode, start_date, today):
    # 各种date怎么选
    try:
        query = """
        select InnerCode, ExRightDate, ActualRatioAfterTax 
        from MF_Dividend 
        where innercode = %s
        and ExRightDate between '%s' and '%s'
    
        """ % (InnerCode, start_date, today)

        dividend = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return dividend

    finally:
        pass


def get_daily_nv_d(InnerCode):
    try:
        query = """
        select nv.InnerCode, nv.EndDate, UnitNV, DailyProfit, ExRightDate, ActualRatioAfterTax
        from MF_NetValue nv
        left join MF_Dividend d
        on nv.InnerCode = d.InnerCode
        and nv.EndDate = d.ExRightDate
        where nv.InnerCode = %s
        order by EndDate desc
        limit 2
        """ % (InnerCode)  # quotation needed before dates

        daily_nv_d = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return daily_nv_d
    finally:
        pass


def get_dividends(fund_innercodes, start_date, today):
    # 各种date怎么选
    try:
        query = """
        select InnerCode, ExRightDate, ReinvestDay, ActualRatioAfterTax 
        from MF_Dividend 
        where InnerCode in %s
        and ExRightDate between '%s' and '%s'
        """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)
        dividend = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return dividend
    finally:
        pass