import pandas as pd
from app.utils import *


def get_key_bonds(fund, begin, end):
    try:
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.MarketValue, mf.RatioInNV, 
        se.SecuCode, se.SecuAbbr ChiNameAbbr, mf.HoldVolume SharesHolding
        from MF_BondPortifolioDetail mf inner join SecuMain se on se.InnerCode = mf.BondCode
        where mf.InnerCode = %s and mf.ReportDate >= '%s' 
        and mf.ReportDate <= '%s' and mf.IfInConvertibleTerm = 0
        """ % (str(fund), begin, end)
        port_data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """select mf.InnerCode fundcode, mf.ReportDate, mf.MarketValue, mf.RatioInNV, 
        se.SecuCode, se.SecuAbbr ChiNameAbbr, mf.HoldVolume SharesHolding
        from MF_BondPortifolioDetail mf inner join HK_SecuMain se on se.InnerCode = mf.BondCode
        where mf.InnerCode = %s and mf.ReportDate >= '%s' 
        and mf.ReportDate <= '%s' and mf.IfInConvertibleTerm = 0
        """ % (str(fund), begin, end)
        port_data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        port_data = port_data1.append(port_data2)
        port_data['temp'] = port_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        port_data = port_data[port_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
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
        query = """select InnerCode fund_code, ReportDate, BondCode StockInnerCode, 
        RatioInNV temp_ratio
        from MF_BondPortifolioDetail where InnerCode in %s and ReportDate in %s
        """ % (fund_list, date_list)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:

        query = """select InnerCode, ReportDate, BondCode StockInnerCode, 
        RatioInNV from MF_BondPortifolioDetail 
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
        """ % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        return data
    finally:
        pass


def get_key_bonds_by_fund(innercode):
    try:
        query = """ select mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr, mfb.RatioInNV as ratio_nv,
        mfb.IfInConvertibleTerm as if_in_convertible_term, mfb.InfoPublDate as info_date,cs.MS as bond_nature
        from MF_BondPortifolioDetail mfb
        join Bond_Code as bc on mfb.bondcode=bc.innercode
        left join CT_SystemConst cs on bc.BondNature= cs.DM
        where mfb.InnerCode in %s
        and cs.LB = 1243
        """ % (str(tuple(innercode)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_bonds_by_fof(innercode):
    try:
        query = """ 
        select DISTINCT tt.report_date,tt.bond_code,tt.bond_abbr,tt.if_in_convertible_term,tt.volume,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term,sum(t.volume) volume,
        sum(t.market_value) market_value from
        ((select mfb.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_BondPortifolioDetail mfb
				join Bond_Code as bc on mfb.bondcode=bc.innercode
				where mfb.InnerCode in %s order by mfb.ReportDate,mfb.MarketValue desc)
        union all
        (select a.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        (a.marketValue*mfb.RatioInNV) as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondPortifolioDetail mfb
        on a.FundInnerCode = mfb.InnerCode and a.ReportDate = mfb.ReportDate
				join Bond_Code as bc on mfb.bondcode=bc.innercode
        where a.InnerCode in %s order by mfb.ReportDate,(a.marketValue*mfb.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_BondPortifolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date
        """ % (str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_bonds_by_date(innercode, reportdate):
    try:
        query = """ select mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr, mfb.RatioInNV as ratio_nv,
        mfb.IfInConvertibleTerm as if_in_convertible_term, mfb.InfoPublDate as info_date,cs.MS as bond_nature
        from MF_BondPortifolioDetail mfb
        join Bond_Code bc on mfb.bondcode=bc.innercode
        left join CT_SystemConst cs on bc.BondNature= cs.DM
        where mfb.InnerCode in %s 
        and cs.LB = 1243
        and mfb.ReportDate = (
        select max(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s'))

        union

        select mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr, mfb.RatioInNV as ratio_nv,
        mfb.IfInConvertibleTerm as if_in_convertible_term, mfb.InfoPublDate as info_date,cs.MS as bond_nature
        from MF_BondPortifolioDetail mfb
        join Bond_Code bc on mfb.bondcode=bc.innercode
        left join CT_SystemConst cs on bc.BondNature= cs.DM
        where mfb.InnerCode in %s 
        and cs.LB = 1243
        and mfb.ReportDate >= (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s')

        """ % (str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'),
               str(tuple(innercode)).replace(',)', ')'), reportdate,
               str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'), reportdate)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_bonds_by_fof_and_date(innercode, reportdate):
    try:
        query = """ 
        (select DISTINCT tt.report_date,tt.bond_code,tt.bond_abbr,tt.if_in_convertible_term,tt.volume,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term,sum(t.volume) volume,
        sum(t.market_value) market_value from
        ((select mfb.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_BondPortifolioDetail mfb
				join Bond_Code as bc on mfb.bondcode=bc.innercode
				where mfb.InnerCode in %s and mfb.ReportDate = (
        select max(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s')) order by mfb.ReportDate,mfb.MarketValue desc)
        union all
        (select a.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        (a.marketValue*mfb.RatioInNV) as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondPortifolioDetail mfb
        on a.FundInnerCode = mfb.InnerCode and a.ReportDate = mfb.ReportDate and mfb.ReportDate = (
        select max(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s'))
				join Bond_Code as bc on mfb.bondcode=bc.innercode
        where a.InnerCode in %s order by mfb.ReportDate,(a.marketValue*mfb.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_BondPortifolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date)

        union

        (select DISTINCT tt.report_date,tt.bond_code,tt.bond_abbr,tt.if_in_convertible_term,tt.volume,tt.market_value,
        tt.market_value/b.CombNVII ratio_nv,c.InfoPublDate info_date from
        (select t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term,sum(t.volume) volume,
        sum(t.market_value) market_value from
        ((select mfb.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        mfb.marketValue as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_BondPortifolioDetail mfb
				join Bond_Code as bc on mfb.bondcode=bc.innercode
				where mfb.InnerCode in %s and mfb.ReportDate >= (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s') order by mfb.ReportDate,mfb.MarketValue desc)
        union all
        (select a.InnerCode,mfb.ReportDate as report_date , bc.SecuCode as bond_code, mfb.HoldVolume as volume, 
        (a.marketValue*mfb.RatioInNV) as market_value, bc.Secuabbr as bond_abbr,
        mfb.IfInConvertibleTerm as if_in_convertible_term from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondPortifolioDetail mfb
        on a.FundInnerCode = mfb.InnerCode and a.ReportDate = mfb.ReportDate and mfb.ReportDate >= (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s')
				join Bond_Code as bc on mfb.bondcode=bc.innercode
        where a.InnerCode in %s order by mfb.ReportDate,(a.marketValue*mfb.RatioInNV) desc)) t
        group by t.InnerCode,t.report_date,t.bond_code,t.bond_abbr,t.if_in_convertible_term
        order by t.InnerCode,t.report_date,sum(t.market_value) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.report_date
				left join jydb.MF_BondPortifolioDetail c
				on c.InnerCode = tt.InnerCode and c.ReportDate = tt.report_date)
        """ % (str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'),
               str(tuple(innercode)).replace(',)', ')'), reportdate,
               str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'), reportdate,
               str(tuple(innercode)).replace(',)', ')'),
               str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'), reportdate,
               str(tuple(innercode)).replace(',)', ')'), reportdate, str(tuple(innercode)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_date(innercode, date):
    try:
        query = """
        select max(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and ReportDate < (
        select min(ReportDate) report_date
        from MF_BondPortifolioDetail
        where InnerCode in %s
        and XGRQ > '%s')
        """ % (str(tuple(innercode)).replace(',)', ')'), str(tuple(innercode)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['report_date'].notnull()]
        return data
    finally:
        pass

