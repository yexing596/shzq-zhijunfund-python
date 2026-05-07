import pandas as pd
from app.utils import *

def get_half_year_report_dates(funds, begin, end):
    query = """
    select InnerCode, EndDate
    from MF_IncomeStatementNew
    where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s'
    and Mark = 1 order by InnerCode, EndDate
    """ % (','.join(str(fund) for fund in funds), begin, end)
    dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    dates['temp'] = dates['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = dates[dates['temp'].isin(['06-30', '12-31'])]
    dates = dates[['InnerCode', 'EndDate']]
    return dates


def get_latest_half_year_report_date(fund_innercode):

    query = """
    select InnerCode, EndDate
    from MF_IncomeStatementNew
    where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
    and Mark = 1
    order by EndDate
    desc limit 1
    """ % (fund_innercode)

    half_year_report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    half_year_report_date['temp'] = half_year_report_date['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = half_year_report_date[half_year_report_date['temp'].isin(['06-30', '12-31'])]
    dates = dates[['InnerCode', 'EndDate']]
    return dates


def get_half_year_report_date_by_date(fund_innercode, date):

    query = """
    select InnerCode, EndDate
    from MF_IncomeStatementNew
    where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
    and Mark = 1
    and EndDate < '%s'
    order by EndDate desc 
    limit 1
    """ % (fund_innercode, date)

    half_year_report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    half_year_report_date['temp'] = half_year_report_date['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = half_year_report_date[half_year_report_date['temp'].isin(['06-30', '12-31'])]
    dates = dates[['InnerCode', 'EndDate']]

    return dates