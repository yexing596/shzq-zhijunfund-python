import pandas as pd
from app.utils import *


def get_invest_industry(fund, begin, end):
    try:
        query = """select InnerCode, ReportDate, IndustryName Industry, MarketValue, RatioInNV 
        from MF_InvestIndustry where InnerCode = %s and ReportDate >= '%s' 
        and ReportDate <= '%s' and InduStandard = 22 and IndustryCode not in  (1, 10001)
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_funds_industry(funds, begin, end):
    try:
        query = """select InnerCode fundcode, ReportDate, IndustryName Industry, MarketValue, RatioInNV
        from MF_InvestIndustry where InnerCode in ({InnerCodes}) and ReportDate >= '{begin}'
        and ReportDate <= '{end}' and InduStandard = 22 and IndustryName not like '%合计%'
        """.format(InnerCodes=','.join(str(fund) for fund in funds), begin=begin, end=end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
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
        query = """select InnerCode fund_code, ReportDate, IndustryName Industry, 
        RatioInNV temp_ratio from MF_InvestIndustry 
        where InnerCode in %s and ReportDate in %s
        and InduStandard = 22 and IndustryCode != 10001
        """ % (fund_list, date_list)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:
        query = """select InnerCode, ReportDate, IndustryName Industry, 
        RatioInNV from MF_InvestIndustry 
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s' 
        and InduStandard = 22 and IndustryCode != 10001
        """ % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        return data
    finally:
        pass


def get_investindustry_updated_dates(innercodes, date):
    try:
        query = """
        select  InfoPublDate info_date,ReportDate report_date,InvestType invest_type,
       InduStandard standard,IndustryCode industry_code,InduDiscCode indudisc_code,
       IndustryName industry,MarketValue market_value,RatioInNV ratio_nv from MF_InvestIndustry
        where InnerCode in %s
        and InfoPublDate > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_mf_investindustry_updatetime(secucode):
    query = """
            select max(info_date) update_time
            from mf_investindustry where secucode = '{}'
            """.format(secucode)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    max_updatetime = str(max_updatetime['update_time'].tolist()[0])
    if max_updatetime == 'None':
        max_updatetime = '1998-1-1'
    return max_updatetime