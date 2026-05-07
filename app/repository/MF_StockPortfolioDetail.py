import pandas as pd
import datetime as dt
from app.utils import *


def get_stock_details(fund, begin, end):
    try:
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.StockInnerCode InnerCode, 
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr
        from MF_StockPortfolioDetail mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
        where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
        """ % (str(fund), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.StockInnerCode InnerCode, 
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr 
        from MF_StockPortfolioDetail mf inner join HK_SecuMain se on se.InnerCode = mf.StockInnerCode
        where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
        """ % (str(fund), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['06-30', '12-31'])]
        del port_data['temp']
        return port_data
    finally:
        pass


def get_funds_stock_details(funds, begin, end):
    try:
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.StockInnerCode InnerCode,
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr
        from MF_StockPortfolioDetail mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
        where mf.InnerCode in (%s) and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
        """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.StockInnerCode InnerCode,
        mf.SharesHolding, mf.MarketValue, mf.RatioInNV, se.SecuCode, se.SecuAbbr ChiNameAbbr
        from MF_StockPortfolioDetail mf inner join HK_SecuMain se on se.InnerCode = mf.StockInnerCode
        where mf.InnerCode in (%s) and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
        """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['06-30', '12-31'])]
        del port_data['temp']
        return port_data
    finally:
        pass


def industry_analysis_use(port_data, rating_type):
    try:
        if len(port_data) == 1:
            fund_list = "(" + str(port_data['fund_code'].loc[0]) + ")"
            date_list = "('" + str(port_data['ReportDate'].loc[0]) + "')"
        else:
            fund_list = str(tuple(port_data['fund_code']))
            date_list = str(tuple(port_data['ReportDate'].apply(lambda x: str(x))))
        query = """select InnerCode fund_code, ReportDate, StockInnerCode, 
        RatioInNV temp_ratio
        from MF_StockPortfolioDetail where InnerCode in %s and ReportDate in %s
        """ % (fund_list, date_list)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_detail_date(fund_innercode, start_date):
    try:
        query = """
        select ReportDate
        from MF_StockPortfolioDetail
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
        and ReportDate <= '%s'
        order by ReportDate desc limit 1
        """ % (fund_innercode, start_date)
        last_detail_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if not last_detail_date.empty:
            last_detail_date = last_detail_date['ReportDate'].iloc[0]
        else:
            last_detail_date = None
        return last_detail_date

    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:

        query = """select InnerCode, ReportDate, StockInnerCode, 
        RatioInNV from MF_StockPortfolioDetail 
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
        """ % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['06-30', '12-31'])]
        del data['temp']
        return data

    finally:
        pass


def get_stock_portfolio_details(fund_innercode, start_date, end_date):
    today = dt.date.today()
    start_year = start_date.year
    start_month = start_date.month
    if start_month <= 6:
        last_half_report_date = dt.date(start_year - 1, 12, 31)
    else:
        last_half_report_date = dt.date(start_year, 6, 30)
    if (today - last_half_report_date).days > 365:
        last_detail_date = last_half_report_date
    else:
        last_detail_date = get_last_detail_date(fund_innercode, start_date)

    if last_detail_date is not None:
        query = """
        select ReportDate as TradingDay, 
          StockInnerCode as InnerCode, RatioInNV as Weight
        from MF_StockPortfolioDetail
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
        and ReportDate = '%s' 
        """ % (fund_innercode, last_detail_date)
        stock_portfolio_start_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        stock_portfolio_start_details = pd.DataFrame(columns=['TradingDay', 'InnerCode', 'Weight'])

    query = """
        select ReportDate as TradingDay, 
          StockInnerCode as InnerCode, RatioInNV as Weight
        from MF_StockPortfolioDetail
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
        and ReportDate > '%s'
        and ReportDate <= '%s'
        order by ReportDate asc
        """ % (fund_innercode, start_date, end_date)
    stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
    stock_portfolio_details = stock_portfolio_details.append(stock_portfolio_start_details)
    stock_portfolio_details = stock_portfolio_details.sort_values(by='TradingDay')

    return stock_portfolio_details


def get_stock_portfolio_details_by_date(fund_innercode, date):
    query = """
        select ReportDate as TradingDay, 
          StockInnerCode as InnerCode, RatioInNV as Weight
        from MF_StockPortfolioDetail
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
        and ReportDate = '%s'
        """ % (fund_innercode, date)
    stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
    stock_portfolio_details = stock_portfolio_details.sort_values(by='InnerCode')
    return stock_portfolio_details


def get_stock_portfolio_details_by_date_lfp(date, fund_innercode):
    try:
        query = """
            select InnerCode,ReportDate , StockInnerCode , RatioInNV
            from MF_StockPortfolioDetail
            where InnerCode = %s
            and ReportDate = '%s'
            """ % (fund_innercode, date)
        stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
        stock_portfolio_details = stock_portfolio_details.sort_values(by='InnerCode')
        return stock_portfolio_details
    finally:
        pass

def get_stock_portfolio_details_interval_lfp(s, e, fund_innercode):
    try:
        query = """
            select InnerCode,ReportDate , StockInnerCode , RatioInNV
            from MF_StockPortfolioDetail
            where InnerCode = %s
            and ReportDate >= '%s' and ReportDate <= '%s'
            """ % (fund_innercode, s,e)
        stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
        stock_portfolio_details = stock_portfolio_details.sort_values(by='InnerCode')
        return stock_portfolio_details
    finally:
        pass


def get_stockdetail_by_date(innercodes, date):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_StockPortfolioDetail
        where InnerCode in %s 
        and ReportDate = (
        select max(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s'))

        UNION

        select ReportDate report_date, InfoPublDate info_date, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_StockPortfolioDetail
        where InnerCode in %s 
        and ReportDate >= (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stockdetail_by_fof_and_date(innercodes, date):
    try:
        query = """
        (select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_StockPortfolioDetail
				where InnerCode in %s and ReportDate = (
        select max(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s')) order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_StockPortfolioDetail b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate = (
        select max(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s'))
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_StockPortfolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date)

        UNION

        (select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_StockPortfolioDetail
				where InnerCode in %s and ReportDate >= (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s') order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_StockPortfolioDetail b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate >= (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s')
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_StockPortfolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date)
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), date, str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stockdetail_by_fund(innercodes):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_StockPortfolioDetail
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_stockdetail_by_fof(innercodes):
    try:
        query = """
        select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_StockPortfolioDetail
				where InnerCode in %s order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_StockPortfolioDetail b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_StockPortfolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass


def get_stockdetail_by_dates(innercodes, dates):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_StockPortfolioDetail
        where InnerCode in %s 
        and ReportDate in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stockdetail_updated_dates(innercodes, date):
    try:
        query = """
        select distinct ReportDate report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_date(innercodes, date):
    try:
        query = """
        select max(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_StockPortfolioDetail
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass
