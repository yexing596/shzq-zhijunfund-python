import pandas as pd
from app.utils import *


def get_bond_grading(fund, begin, end, rate_type):
    try:
        query = """select InnerCode fund_code, EndDate ReportDate, BondCreditRating BondType, 
        MarketValue, NV, MarketValue/NV RatioInNV
        from MF_BondCreditGrading where InnerCode = %s and EndDate >= '%s' 
        and EndDate <= '%s' and TCRType = %s and BondCreditRating != '合计'
        """ % (str(fund), begin, end, str(rate_type))
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['06-30', '12-31'])]
        del size_data['temp']
        return size_data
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
        query = """select InnerCode fund_code, EndDate ReportDate, BondCreditRating BondType, 
        MarketValue/NV temp_ratio
        from MF_BondCreditGrading where InnerCode in %s and EndDate in %s
        and TCRType = %s and BondCreditRating != '合计'
        """ % (fund_list, date_list, str(rating_type))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:

        query = """select InnerCode, EndDate ReportDate, BondCreditRating BondType, 
        MarketValue/NV RatioInNV from MF_BondCreditGrading 
        where InnerCode = %s and EndDate >= '%s' and EndDate <= '%s'
        and TCRType = %s and BondCreditRating != '合计'
        """ % (str(fund_code), begin, end, str(rating_type))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        return data
    finally:
        pass


def get_bondrating_by_fund(innercodes):
    try:
        query = """
        select InfoPublDate info_date, EndDate report_date, TCRType rating_type,
        BondCreditRating bond_rating, MarketValue market_value,
        MarketValue/NV ratio_nv
        from MF_BondCreditGrading
        where InnerCode in %s
        and BondCreditRating != '合计'
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondrating_by_fof(innercodes):
    try:
        query = """
        select DISTINCT c.SecuCode secucode,d.InfoPublDate info_date,tt.EndDate report_date,tt.TCRType rating_type,
        tt.BondCreditRating bond_rating,tt.MarketValue market_value,tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating,sum(t.MarketValue) MarketValue from
        ((select InnerCode,EndDate,TCRType,BondCreditRating,MarketValue from jydb.MF_BondCreditGrading 
		where InnerCode in %s and BondCreditRating != '合计' order by EndDate,MarketValue desc)
        union all
        (select a.InnerCode,b.EndDate,b.TCRType,b.BondCreditRating,(a.MarketValue * (b.MarketValue/b.NV)) MarketValue 
        from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondCreditGrading b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.EndDate
        where a.InnerCode in %s and b.BondCreditRating != '合计' 
        order by b.EndDate,(a.MarketValue * (b.MarketValue/b.NV)) desc)) t
        group by t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating
        order by t.InnerCode,t.EndDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.EndDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode
        left join jydb.MF_BondCreditGrading d
        on d.InnerCode = tt.InnerCode and d.EndDate = tt.EndDate 
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondrating_by_date(innercodes, dates):
    try:
        query = """
        select InfoPublDate info_date, EndDate report_date, TCRType rating_type,
        BondCreditRating bond_rating, MarketValue market_value,
        MarketValue/NV ratio_nv
        from MF_BondCreditGrading
        where InnerCode in %s 
        and EndDate in %s
        and BondCreditRating != '合计'
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondrating_by_fof_and_dates(innercodes, dates):
    try:
        query = """
        select DISTINCT c.SecuCode secucode,d.InfoPublDate info_date,tt.EndDate report_date,tt.TCRType rating_type,
        tt.BondCreditRating bond_rating,tt.MarketValue market_value,tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating,sum(t.MarketValue) MarketValue from
        ((select InnerCode,EndDate,TCRType,BondCreditRating,MarketValue from jydb.MF_BondCreditGrading 
		where InnerCode in %s and BondCreditRating != '合计' and EndDate in %s order by EndDate,MarketValue desc)
        union all
        (select a.InnerCode,b.EndDate,b.TCRType,b.BondCreditRating,(a.MarketValue * (b.MarketValue/b.NV)) MarketValue 
        from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondCreditGrading b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.EndDate and b.EndDate in %s
        where a.InnerCode in %s and b.BondCreditRating != '合计'
        order by b.EndDate,(a.MarketValue * (b.MarketValue/b.NV)) desc)) t
        group by t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating
        order by t.InnerCode,t.EndDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.EndDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode
        left join jydb.MF_BondCreditGrading d
        on d.InnerCode = tt.InnerCode and d.EndDate = tt.EndDate 
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_updated_dates(innercodes, date):
    try:
        query = """
        select distinct EndDate report_date
        from MF_BondCreditGrading
        where InnerCode in %s
        and UpdateTime > '%s'
        and BondCreditRating != '合计'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass
