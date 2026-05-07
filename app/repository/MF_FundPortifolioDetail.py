import pandas as pd
from app.utils import *


def get_fund_port(fund_code, begin, end):
    try:
        query = """select InnerCode, FundInnerCode fund_code, RatioInNV/100 RatioInNV, ReportDate 
        from MF_FundPortifolioDetail where InnerCode = %s and ReportDate >= '%s'
        and ReportDate <= '%s'""" % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        data = data.drop_duplicates()
        return data
    finally:
        pass


def get_key_funds_by_date(innercodes, date):
    try:
        query = """
        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail
        where InnerCode in %s 
        and InfoSource in (17, 61, 23, 63) 
        and ReportDate = (
        select max(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (17,61,23,63)
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (17,61,23,63)
        and UpdateTime > '%s'))

        UNION

        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail 
        where InnerCode in %s
        and InfoSource in (17, 61, 23, 63) 
        and ReportDate >= (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (17, 61, 23, 63) 
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_funds_by_fund(innercodes):
    try:
        query = """
        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail
        where InnerCode in %s and InfoSource in (17, 61, 23, 63) 
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_funddetail_by_date(innercodes, date):
    try:
        query = """
        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail
        where InnerCode in %s 
        and InfoSource in (5, 6, 63, 61)
        and ReportDate = (
        select max(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (5, 6, 63, 61)
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (5, 6, 63, 61)
        and UpdateTime > '%s'))

        UNION

        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail
        where InnerCode in %s 
        and InfoSource in (5, 6, 63, 61)
        and ReportDate >= (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (5, 6, 63, 61)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_funddetail_by_fund(innercodes):
    try:
        query = """
        select ReportDate report_date, FundInnerCode fund_innercode, SharesHolding shares, MarketValue
        market_value, RatioInNV/100 ratio_nv, InfoPublDate info_date, IfManagerFund if_manager_fund
        from MF_FundPortifolioDetail
        where InnerCode in %s and InfoSource in (5, 6, 63, 61)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_funddetail_date(innercodes, date):
    try:
        query = """
        select max(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (5, 6, 63, 61)
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (5, 6, 63, 61)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass


def get_last_keyfund_date(innercodes, date):
    try:
        query = """
        select max(ReportDate) "report_date"
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (17, 61, 23, 63) 
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_FundPortifolioDetail
        where InnerCode in %s
        and InfoSource in (17, 61, 23, 63) 
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass