#%%
import pandas as pd
import numpy as np
from app.utils import *


#%%
def get_qdii_key_stock(funds, date):
    try:
        query = """
        select InnerCode, EndDate, SecuCode, SecuName, RatioInNV/100 RatioInNV
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and EndDate = '%s'
        and InvestType = 1
        and SerialNumber <= 10
        and ReportType in (17, 23, 61, 63)
        """ % (str(tuple(funds)).replace(',)', ')'), date)
        qdii_key_stocks = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return qdii_key_stocks
    finally:
        pass


def get_qd_funds_key_stock(funds, begin, end):
    try:
        # 港股
        query = """select mf.InnerCode fundcode, mf.EndDate ReportDate, mf.SecuInnerCode InnerCode,
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV / 100 RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr
        from MF_QDIIPortfolioDetail mf inner join HK_SecuMain se on se.InnerCode = mf.SecuInnerCode
        where mf.InnerCode in (%s) and mf.EndDate >= '%s' and mf.EndDate <= '%s'
        and mf.InvestType = 1 and mf.ReportType in (17, 23, 61, 63) and mf.SerialNumber <= 10
        and mf.SecuMarket = 72
        """ % (','.join(str(fund) for fund in funds), begin, end)
        key_stocks = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # 港股的中文名从HK_SecuMain里取

        # 美股及其他股市
        query = """
        select InnerCode fundcode, EndDate ReportDate, SecuInnerCode InnerCode, SharesHolding, MarketValue,
        RatioInNV / 100 RatioInNV, SecuCode, SecuName ChiNameAbbr from MF_QDIIPortfolioDetail
        where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s' and InvestType = 1
        and ReportType in (17, 23, 61, 63) and SerialNumber <= 10
        and SecuMarket != 72
        """ % (','.join(str(fund) for fund in funds), begin, end)
        key_stocks2 = pd.read_sql(query, DbUtil.get_conn('jydb'))

        key_stocks3 = key_stocks2[~key_stocks2['InnerCode'].isnull()]
        key_stocks3 = key_stocks3.drop_duplicates(subset=['fundcode', 'ReportDate', 'InnerCode'], keep='first')
        # 美股中有InnerCode的股票，有可能出现相同InnerCode但是中文名不一样的情况，对于相同的基金、季报日、股票InnerCode，保留第1行数据
        key_stocks4 = key_stocks2[key_stocks2['InnerCode'].isnull()]  # 美股中没有InnerCode的股票
        key_stocks = key_stocks.append(key_stocks3)
        key_stocks = key_stocks.append(key_stocks4)

        key_stocks['temp'] = key_stocks['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        key_stocks = key_stocks[key_stocks['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del key_stocks['temp']
        return key_stocks
    finally:
        pass


def get_qdii_key_bond(funds, date):
    try:
        query = """
        select InnerCode, EndDate, SecuCode, SecuName, RatioInNV/100 RatioInNV
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and EndDate = '%s'
        and InvestType = 2
        and SerialNumber <= 5
        and ReportType in (17, 23, 61, 63)
        """ % (str(tuple(funds)).replace(',)', ')'), date)
        qdii_key_bonds = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return qdii_key_bonds
    finally:
        pass


def get_funds_stock_details(funds, begin, end):
    try:
        # 港股
        query = """select mf.InnerCode fundcode, mf.EndDate ReportDate, mf.SecuInnerCode InnerCode,
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr
        from MF_QDIIPortfolioDetail mf inner join HK_SecuMain se on se.InnerCode = mf.SecuInnerCode
        where mf.InnerCode in (%s) and mf.EndDate >= '%s' and mf.EndDate <= '%s'
        and mf.InvestType = 1 and mf.ReportType in (5, 6)
        and mf.SecuMarket = 72
        """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        hk_codes = port_data1['InnerCode'].to_list()
        # 美股
        query = """
        select InnerCode fundcode, EndDate ReportDate, SecuInnerCode InnerCode, SharesHolding, MarketValue,
        RatioInNV, SecuCode, SecuName ChiNameAbbr from MF_QDIIPortfolioDetail
        where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s' and InvestType = 1
        and ReportType in (5, 6)
        and SecuMarket != 72
        """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data2 = port_data2[~port_data2['InnerCode'].isin(hk_codes)]
        port_data = port_data1.append(port_data2)
        # 除重港股，保留港股正确的SecuCode和ChiNameAbbr
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['06-30', '12-31'])]
        del port_data['temp']
        return port_data
    finally:
        pass


def get_bond_kinds(fund, begin, end):
    try:
        query = """select InnerCode fund_code, EndDate ReportDate, InvestType BondType, MarketValue, RatioInNV
        from MF_QDIIPortfolioDetail where InnerCode = %s and EndDate >= '%s'
        and EndDate <= '%s' and ReportType in (17, 23, 61, 63) and InvestType = 2
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_bond_grading(fund, begin, end, rate_type):
    try:
        query = """select InnerCode fund_code, EndDate ReportDate, InvestType BondType,
        MarketValue, RatioInNV
        from MF_QDIIPortfolioDetail where InnerCode = %s and EndDate >= '%s'
        and EndDate <= '%s' and ReportType in (17, 23, 61, 63) and InvestType = 2
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_key_bonds(fund, begin, end):
    try:
        query = """
        select InnerCode fundcode, EndDate ReportDate, MarketValue, RatioInNV, SecuCode,
        SecuName ChiNameAbbr, SharesHolding from MF_QDIIPortfolioDetail where InnerCode = %s and EndDate >= '%s'
        and EndDate <= '%s' and ReportType in (17, 23, 61, 63) and InvestType = 2 and SerialNumber <= 5
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


# def get_key_qdii_stocks_by_date(innercodes, date):
#     try:
#         query = """
#         select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode StockInnerCode,
#         SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, SecuName stock_abbr,
#         SecuMarket secumarket, HomeCountryDesc home_country
#         from MF_QDIIPortfolioDetail
#         where InnerCode in %s
#         and EndDate >= '%s'
#         and InvestType = 1
#         and ReportType in (17, 20, 23, 61, 63)
#         """ % (str(tuple(innercodes)).replace(',)', ')'), date)
#         data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#         return data
#     finally:
#         pass
#
#
# def get_key_qdii_stocks_by_fund(innercodes):
#     try:
#         query = """
#         select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode StockInnerCode,
#         SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, SecuName stock_abbr,
#         SecuMarket secumarket, HomeCountryDesc home_country
#         from MF_QDIIPortfolioDetail
#         where InnerCode in %s
#         and InvestType = 1
#         and ReportType in (17, 20, 23, 61, 63)
#         """ % (str(tuple(innercodes)).replace(',)', ')'))
#         data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#         return data
#     finally:
#         pass


def get_key_qdii_stocks_by_date(innercodes, date):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, 
        SecuName stock_abbr, SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s 
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate = (
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s'))

        UNION

        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, 
        SecuName stock_abbr, SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63) 
        and EndDate >= (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_key_qdii_stocks_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, 
        SecuName stock_abbr, SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_qdii_keystock_date(innercodes, date):
    try:
        query = """
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass


def get_qdii_stockdetail_by_date(innercodes, date):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, SecuName stock_abbr,
        SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s 
        and InvestType = 1
        and ReportType in (5, 6)
        and EndDate = (
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and UpdateTime > '%s'))

        UNION

        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, SecuName stock_abbr,
        SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and EndDate >= (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_qdii_stockdetail_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, InfoSource info_source, SecuInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode stock_code, SecuName stock_abbr,
        SecuMarket secumarket, HomeCountryDesc home_country
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_qdii_stockdetail_date(innercodes, date):
    try:
        query = """
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 1
        and ReportType in (5, 6)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass


def get_key_qdii_bonds_by_date(innercodes, date):
    try:
        query = """
        select InfoPublDate info_date, EndDate report_date, SecuCode bond_code, SecuName bond_abbr, 
        SharesHolding volume, MarketValue market_value, RatioInNV/100 ratio_nv, cx.bond_nature
        from MF_QDIIPortfolioDetail mfb
        LEFT JOIN
        (
        SELECT innercode,cs.MS AS bond_nature FROM Bond_Code bc
        LEFT JOIN CT_SystemConst cs ON bc.BondNature= cs.DM
        AND cs.LB = 1243 
        )cx
        ON mfb.SecuInnerCode = cx.innercode
        where mfb.InnerCode in %s 
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate = (
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s'))

        UNION

        select InfoPublDate info_date, EndDate report_date, SecuCode bond_code, SecuName bond_abbr, 
        SharesHolding volume, MarketValue market_value, RatioInNV/100 ratio_nv, cx.bond_nature
        from MF_QDIIPortfolioDetail mfb
        LEFT JOIN
        (
        SELECT innercode,cs.MS AS bond_nature FROM Bond_Code bc
        LEFT JOIN CT_SystemConst cs ON bc.BondNature= cs.DM
        AND cs.LB = 1243 
        )cx
        ON mfb.SecuInnerCode = cx.innercode
        where mfb.InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate >= (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_key_qdii_bonds_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, 
        SharesHolding volume, RatioInNV/100 ratio_nv, MarketValue market_value, SecuCode bond_code, SecuName bond_abbr, cx.bond_nature
        from MF_QDIIPortfolioDetail mfb
        LEFT JOIN
        (
        SELECT innercode,cs.MS AS bond_nature FROM Bond_Code bc
        LEFT JOIN CT_SystemConst cs ON bc.BondNature= cs.DM
        AND cs.LB = 1243 
	    )cx
	    ON mfb.SecuInnerCode = cx.innercode
        where mfb.InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_qdii_keybond_date(innercodes, date):
    try:
        query = """
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 2
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass


def get_key_qdii_funds_by_date(innercodes, date):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, SecuName fund_name, FundTypeDesc fund_type,
        OperateTypeDesc operate_type, RatioInNV/100 ratio_nv, MarketValue market_value
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and EndDate >= '%s'
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)

        query = """
        select EndDate report_date, InfoPublDate info_date, SecuName fund_name, FundTypeDesc fund_type,
        OperateTypeDesc operate_type, RatioInNV/100 ratio_nv, MarketValue market_value
        from MF_QDIIPortfolioDetail
        where InnerCode in %s 
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate = (
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s'))

        UNION

        select EndDate report_date, InfoPublDate info_date, SecuName fund_name, FundTypeDesc fund_type,
        OperateTypeDesc operate_type, RatioInNV/100 ratio_nv, MarketValue market_value
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate >= (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)

        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_qdii_funds_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, SecuName fund_name, FundTypeDesc fund_type,
        OperateTypeDesc operate_type, RatioInNV/100 ratio_nv, MarketValue market_value
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_qdii_keyfund_date(innercodes, date):
    try:
        query = """
        select max(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and EndDate < (
        select min(EndDate) report_date
        from MF_QDIIPortfolioDetail
        where InnerCode in %s
        and InvestType = 6
        and ReportType in (17, 20, 23, 61, 63)
        and UpdateTime > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass
