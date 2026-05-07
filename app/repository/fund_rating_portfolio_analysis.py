import pandas as pd
from app.utils import *


def get_portfolio_analysis(fund):
    try:
        query = """select InnerCode, stock_CRn, industry_CRn,industry_1,industry_2,industry_3, period
                   from fund_rating_portfolio_analysis
                   where InnerCode = %s  and ReportDate = (select max(ReportDate) from fund_rating_portfolio_analysis)
                """ % fund
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_analysis_lfp():
    try:
        query = """select InnerCode, stock_CRn, industry_CRn, period
                   from fund_rating_portfolio_analysis
                   where ReportDate = (select max(ReportDate) from fund_rating_portfolio_analysis)
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_analysis_all():
    try:
        query = """select InnerCode, stock_CRn, industry_CRn,industry_1,industry_2,industry_3, period
                   from fund_rating_portfolio_analysis
                   where ReportDate = (select max(ReportDate) from fund_rating_portfolio_analysis)
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_analysis_by_codes(code_list):
    try:
        query = """select SecuCode, industry_1, industry_2, industry_3
                   from fund_rating_portfolio_analysis
                   where ReportDate = (select max(ReportDate) from fund_rating_portfolio_analysis)
                   and period = 0
                   and SecuCode in %s
                """ % (str(tuple(code_list)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_label_hold_time(secucodes):
    try:
        query = "select max(ReportDate) as ReportDate from fund_rating_portfolio_analysis"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['ReportDate'].isnull().all():
            return pd.DataFrame()
        end_date = data['ReportDate'].iloc[0]
        query = """select SecuCode, holding_time       
        from fund_rating_portfolio_analysis where ReportDate = '%s' and period = 1
        and SecuCode in %s
        """ % (end_date, str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass