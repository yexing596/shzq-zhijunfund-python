import pandas as pd
from app.utils import *


def get_port_data(start):
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, mf.StockInnerCode, mf.RatioInNV, mf2.RatioInNV StockInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            left join MF_AssetAllocation mf2 on mf.InnerCode = mf2.InnerCode and mf.ReportDate = mf2.ReportDate
            where s.ListedState = 1 and mf.ReportDate >= '%s' and mf2.AssetTypeCode = 10020
            ''' % start
    port_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return port_data


def get_port_stocks(start):
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, s2.SecuCode StockCode, mf.RatioInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            inner join SecuMain s2 on s2.InnerCode = mf.StockInnerCode
            where s.ListedState = 1 and mf.ReportDate >= '%s'
            union
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, s3.SecuCode StockCode, mf.RatioInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            inner join HK_SecuMain s3 on s3.InnerCode = mf.StockInnerCode
            where s.ListedState = 1 and mf.ReportDate >= '%s'
            ''' % (start, start)
    port_data_stocks = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return port_data_stocks


def get_fund_port(database, start, end, fundcode):
    try:
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate as BeginDate, mf.StockInnerCode as InnerCode,
                mf.RatioInNV as Weight
                FROM %s mf
                where mf.ReportDate >= '%s' and mf.ReportDate <= '%s' and mf.InnerCode = %s
                """ % (database, start, end, fundcode)
        port_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return port_data
    finally:
        pass


def get_key_stocks(fund_code, begin, end):
    try:
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.SecuCode, se.SecuAbbr ChiNameAbbr, 
                mf.RatioInNV, mf.MarketValue
                FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (str(fund_code), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.SecuCode, se.SecuAbbr ChiNameAbbr, 
                mf.RatioInNV, mf.MarketValue
                FROM MF_KeyStockPortfolio mf inner join HK_SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (str(fund_code), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        port_data = port_data.sort_values(by=['ReportDate', 'RatioInNV'], ascending=[True, False])
        port_data = port_data.groupby('ReportDate').apply(lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
        if not port_data.empty:
            del port_data['temp']
        return port_data
    finally:
        pass


def get_funds_key_stocks(funds, begin, end):
    try:
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.SecuCode, se.SecuAbbr ChiNameAbbr,
                mf.RatioInNV, mf.MarketValue, mf.SharesHolding
                FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode in (%s) and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.SecuCode, se.SecuAbbr ChiNameAbbr,
                mf.RatioInNV, mf.MarketValue, mf.SharesHolding
                FROM MF_KeyStockPortfolio mf inner join HK_SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode in (%s) and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (','.join(str(fund) for fund in funds), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        port_data = port_data.sort_values(by=['fundcode', 'ReportDate', 'RatioInNV'], ascending=[True, True, False])
        port_data = port_data.groupby(['fundcode', 'ReportDate']).apply(lambda x: x.iloc[0:10]).\
            reset_index(level=0, drop=True).reset_index(level=0, drop=True)
        if not port_data.empty:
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
        from MF_KeyStockPortfolio where InnerCode in %s and ReportDate in %s
        """ % (fund_list, date_list)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stocks_lfp(f, pub_day):
    try:
        query = """
                        SELECT mf.InnerCode as fundcode, mf.ReportDate, se.InnerCode,se.SecuCode, se.SecuAbbr ChiNameAbbr, 
                        mf.RatioInNV, mf.MarketValue
                        FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
                        where mf.InnerCode = %s and mf.ReportDate = '%s'
                        order by RatioInNV desc 
                        limit 10
                        """ % (f, pub_day)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:

        query = """select InnerCode, ReportDate, StockInnerCode,
        RatioInNV from MF_KeyStockPortfolio
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
        """ % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        return data
    finally:
        pass


def get_key_stocks_innercode(fund_code, begin, end):
    try:
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.InnerCode, se.SecuAbbr ChiNameAbbr, 
                mf.RatioInNV, mf.MarketValue
                FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (str(fund_code), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """
                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.InnerCode, se.SecuAbbr ChiNameAbbr, 
                mf.RatioInNV, mf.MarketValue
                FROM MF_KeyStockPortfolio mf inner join HK_SecuMain se on se.InnerCode = mf.StockInnerCode
                where mf.InnerCode = %s and mf.ReportDate >= '%s' and mf.ReportDate <= '%s'
                """ % (str(fund_code), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        port_data = port_data.sort_values(by=['ReportDate', 'RatioInNV'], ascending=[True, False])
        port_data = port_data.groupby('ReportDate').apply(lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
        if not port_data.empty:
            del port_data['temp']
        return port_data
    finally:
        pass


def get_key_stocks(start, code):
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, mf.StockInnerCode, mf.RatioInNV, mf2.RatioInNV StockInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            left join MF_AssetAllocation mf2 on mf.InnerCode = mf2.InnerCode and mf.ReportDate = mf2.ReportDate
            where s.ListedState = 1 and mf.ReportDate >= '%s'and mf.InnerCode = %s and mf2.AssetTypeCode = 10020
            ''' % (start, code)
    port_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return port_data

def get_interval_key_stocks(start, end, code):
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, mf.StockInnerCode, mf.RatioInNV, mf2.RatioInNV StockInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            left join MF_AssetAllocation mf2 on mf.InnerCode = mf2.InnerCode and mf.ReportDate = mf2.ReportDate
            where s.ListedState = 1 and mf.ReportDate >= '%s' and mf.ReportDate <= '%s' and mf.InnerCode = %s and mf2.AssetTypeCode = 10020
            ''' % (start, end, code)
    port_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    port_data = port_data.sort_values(by=['ReportDate', 'RatioInNV'], ascending=[True, False])
    port_data = port_data.groupby('ReportDate').apply(lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
    return port_data


def get_key_stocks_lfp_remark(code, max_day):
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, mf.StockInnerCode, mf.RatioInNV, mf2.RatioInNV StockInNV
            FROM MF_KeyStockPortfolio mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            left join MF_AssetAllocation mf2 on mf.InnerCode = mf2.InnerCode and mf.ReportDate = mf2.ReportDate
            where mf.InnerCode = %s and mf2.AssetTypeCode = 10020 and mf.ReportDate='%s'
            ''' % (code, max_day)
    port_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    port_data = port_data.sort_values(by='RatioInNV', ascending=False)
    return port_data.iloc[:10]


def get_stocks_lfp_all(f, pub_day):
    try:
        query = """
                                SELECT mf.InnerCode as fundcode, mf.ReportDate, se.InnerCode,se.SecuCode, se.SecuAbbr ChiNameAbbr, 
                                mf.RatioInNV, mf.MarketValue
                                FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
                                where mf.InnerCode = %s and mf.ReportDate = '%s'
                                """ % (f, pub_day)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """
                                        SELECT mf.InnerCode as fundcode, mf.ReportDate, hk.InnerCode,hk.SecuCode, hk.SecuAbbr ChiNameAbbr, 
                                        mf.RatioInNV, mf.MarketValue
                                        FROM MF_KeyStockPortfolio mf inner join HK_SecuMain hk on hk.InnerCode = mf.StockInnerCode
                                        where mf.InnerCode = %s and mf.ReportDate = '%s'
                                        """ % (f, pub_day)
        hk_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data.append(hk_data)
        data = data.sort_values(by=['ReportDate', 'RatioInNV'], ascending=[True, False])
        data = data.iloc[0:10]
        return data
    finally:
        pass


def get_key_stocks_with_maincode(f, pub_day):
    try:
        query = """
            SELECT mf.InnerCode as fundcode, mf.ReportDate, se.InnerCode,se.SecuCode, se.SecuAbbr ChiNameAbbr, 
            mf.RatioInNV, mf.MarketValue
            FROM MF_KeyStockPortfolio mf inner join SecuMain se on se.InnerCode = mf.StockInnerCode
            where mf.InnerCode = (
              select InnerCode from zhijunfund.fund_information
              where SecuCode = (
                select MainCode from zhijunfund.fund_information
                where InnerCode = %s)) 
            and mf.ReportDate = '%s'
            order by RatioInNV desc limit 10
            """ % (f, pub_day)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_stocks_by_date(innercodes, date):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, InfoSource info_source, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_KeyStockPortfolio
        where InnerCode in %s 
        and ReportDate = (
        select max(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s'))

        UNION

        select ReportDate report_date, InfoPublDate info_date, InfoSource info_source, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_KeyStockPortfolio
        where InnerCode in %s 
        and ReportDate >= (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'), date,
               str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_stocks_by_fof_and_date(innercodes, date):
    try:
        query = """
        (select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date,c.InfoSource info_source from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_KeyStockPortfolio
				where InnerCode in %s and ReportDate = (
        select max(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s')) order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_KeyStockPortfolio b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate = (
        select max(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s'))
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_KeyStockPortfolio c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date)

        UNION

        (select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date,c.InfoSource info_source from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_KeyStockPortfolio
				where InnerCode in %s and ReportDate >= (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s') order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_KeyStockPortfolio b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate >= (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s')
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_KeyStockPortfolio c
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


def get_key_stocks_by_fund(innercodes):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, InfoSource info_source, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_KeyStockPortfolio
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_stocks_by_fof(innercodes):
    try:
        query = """
        select DISTINCT tt.report_date,tt.stock_innercode,tt.shares,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date,c.InfoSource info_source from
        (select t.InnerCode,t.report_date,t.stock_innercode,sum(t.shares) shares,sum(t.market_value) market_value from
        ((select InnerCode, ReportDate report_date, StockInnerCode stock_innercode, SharesHolding shares, MarketValue market_value 
				from jydb.MF_KeyStockPortfolio
				where InnerCode in %s order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate as report_date , b.StockInnerCode stock_innercode, b.SharesHolding shares,
        (a.MarketValue*b.RatioInNV) as market_value from jydb.MF_FundPortifolioDetail a
        join jydb.MF_KeyStockPortfolio b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
        where a.InnerCode in %s order by b.ReportDate,(a.marketValue*b.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.stock_innercode
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_KeyStockPortfolio c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_stocks_by_dates(innercodes, dates):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, InfoSource info_source, StockInnerCode stock_innercode,  
        SharesHolding shares, RatioInNV ratio_nv, MarketValue market_value
        from MF_KeyStockPortfolio
        where InnerCode in %s 
        and ReportDate in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_keystock_updated_dates(innercodes, date):
    try:
        query = """
        select distinct ReportDate report_date
        from MF_KeyStockPortfolio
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
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_KeyStockPortfolio
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass


if __name__ == '__main__':
    ss = get_key_stocks_lfp_remark(138169)