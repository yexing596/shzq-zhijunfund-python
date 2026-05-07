import pandas as pd
import numpy as np
from app.utils import *


def get_funds_industry(funds, begin, end):
    try:
        query = """select InnerCode fundcode, EndDate ReportDate, 'QDII' Industry, MarketValue, RatioInNV
        from MF_QDIIPortfolioIndustry where InnerCode in ({InnerCodes}) and EndDate >= '{begin}'
        and EndDate <= '{end}' and IndustryType = 1
        """.format(InnerCodes=','.join(str(fund) for fund in funds), begin=begin, end=end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_invest_industry(fund, begin, end):
    try:
        query = """select InnerCode, EndDate ReportDate, 'QDII' Industry, MarketValue, RatioInNV
        from MF_QDIIPortfolioIndustry where InnerCode = %s and EndDate >= '%s'
        and EndDate <= '%s' and IndustryType = 1
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_qdii_industry_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, Standard standard, IndustryName industry, RatioInNV/100 ratio_nv, 
        MarketValue market_value
        from MF_QDIIPortfolioIndustry
        where InnerCode in %s
        and IndustryType != 1
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_qdii_industry_by_dates(innercodes, dates):
    try:
        query = """
        select EndDate report_date, Standard standard, IndustryName industry, RatioInNV/100 ratio_nv,
        MarketValue market_value
        from MF_QDIIPortfolioIndustry
        where InnerCode in %s
        and EndDate in %s
        and IndustryType != 1
        """ % (str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_qdiiindustry_updated_dates(innercodes, date):
    try:
        query = """
        select distinct EndDate report_date
        from MF_QDIIPortfolioIndustry
        where InnerCode in %s
        and UpdateTime > '%s'
        and IndustryType != 1
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass
