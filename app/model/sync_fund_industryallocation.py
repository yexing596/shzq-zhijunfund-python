import math

import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository.SHZQ_CustomIndexDailyGR import get_main_index_code
from app.repository.fund_industryallocation import get_max_stockindustry_updatetime
from app.repository.fund_type import get_all_funds_type
from app.repository.MF_KeyStockPortfolio import get_key_stocks_by_fund, get_key_stocks_by_dates, \
    get_keystock_updated_dates
from app.repository.MF_StockPortfolioDetail import get_stockdetail_by_dates, get_stockdetail_by_fund, \
    get_stockdetail_updated_dates
from app.repository.MF_QDIIPortfolioIndustry import get_qdii_industry_by_fund, get_qdii_industry_by_dates, \
    get_qdiiindustry_updated_dates
from app.repository.LC_ExgIndustry import get_industry_port_use_zhijunfund

from app.utils import *
from app.common.log import logger
from dateutil.relativedelta import relativedelta
import sys
from app.model.return_attribution import get_period_tradingdays
import asyncio


def calculate_industry_allocation(df, standards, secucode, port_type, if_delete):
    # 获取行业分类，并计算每个行业的ratio_nv和market_value
    stock_innercodes = df['stock_innercode'].unique().tolist()
    for standard in standards:
        # 获取每个standard的行业数据
        stock_industries = get_industry_port_use_zhijunfund(standard=standard, innercodes=stock_innercodes)
        df_industry = pd.merge(df, stock_industries,
                      left_on='stock_innercode', right_on='innercode', how='left')
        df_industry['industry'] = df_industry['industry'].fillna('其他')
        industry_allocation = df_industry.groupby(['report_date', 'industry'])\
                            [['ratio_nv', 'market_value']].sum().reset_index()
        industry_allocation['secucode'] = secucode
        industry_allocation['standard'] = standard
        industry_allocation['port_type'] = port_type
        if if_delete:
            dates = pd.to_datetime(industry_allocation['report_date'].unique().tolist())
            DbHandleUtil.save('fund_industryallocation', industry_allocation, 'zhijunfund',
                              ext_sql="""delete from fund_industryallocation
                              where secucode = '%s' and standard = %s and port_type = %s 
                              and report_date in %s
                              """ % (secucode, standard, port_type, str(tuple(dates)).replace(',)', ')')),
                              del_data=True)
        else:
            DbHandleUtil.save('fund_industryallocation', industry_allocation, 'zhijunfund')


def get_key_stocks_by_fof(innercodes):
    try:
        query = """
        select tt.ReportDate report_date,tt.StockInnerCode stock_innercode,tt.MarketValue market_value,
        tt.MarketValue/b.CombNVII ratio_nv from
        (select t.ReportDate,t.StockInnerCode,sum(t.MarketValue) MarketValue from
        ((select ReportDate,StockInnerCode,MarketValue from jydb.MF_KeyStockPortfolio where InnerCode in %s
        order by ReportDate,MarketValue desc)
        union all
        (select b.ReportDate,b.StockInnerCode,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_KeyStockPortfolio b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
        where a.InnerCode in %s order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.ReportDate,t.StockInnerCode
        order by t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode in %s and b.EndDate = tt.ReportDate
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_key_stocks_by_fof_and_dates(innercodes, dates):
    try:
        query = """
        select c.SecuCode secucode,tt.ReportDate report_date,tt.StockInnerCode stock_innercode,tt.MarketValue market_value,
        tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.ReportDate,t.StockInnerCode,sum(t.MarketValue) MarketValue from
        ((select InnerCode,ReportDate,StockInnerCode,MarketValue from jydb.MF_KeyStockPortfolio where InnerCode in %s
        and ReportDate in %s order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate,b.StockInnerCode,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_KeyStockPortfolio b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate in %s
        where a.InnerCode in %s order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.InnerCode,t.ReportDate,t.StockInnerCode
        order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stockdetail_by_fof(innercodes):
    try:
        query = """
        select tt.ReportDate report_date,tt.StockInnerCode stock_innercode,tt.MarketValue market_value,
        tt.MarketValue/b.CombNVII ratio_nv from
        (select t.ReportDate,t.StockInnerCode,sum(t.MarketValue) MarketValue from
        ((select ReportDate,StockInnerCode,MarketValue from jydb.MF_StockPortfolioDetail where InnerCode in %s
        order by ReportDate,MarketValue desc)
        union all
        (select b.ReportDate,b.StockInnerCode,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_StockPortfolioDetail b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
        where a.InnerCode in %s order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.ReportDate,t.StockInnerCode
        order by t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode in %s and b.EndDate = tt.ReportDate
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stockdetail_by_fof_and_dates(innercodes, dates):
    try:
        query = """
        select c.SecuCode secucode,tt.ReportDate report_date,tt.StockInnerCode stock_innercode,tt.MarketValue market_value,
        tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.ReportDate,t.StockInnerCode,sum(t.MarketValue) MarketValue from
        ((select InnerCode,ReportDate,StockInnerCode,MarketValue from jydb.MF_StockPortfolioDetail where InnerCode in %s
        and ReportDate in %s order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate,b.StockInnerCode,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_StockPortfolioDetail b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate in %s
        where a.InnerCode in %s order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.InnerCode,t.ReportDate,t.StockInnerCode
        order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode        
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def sync_fund_industryallocation(request_id, type):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()
    fund_types = get_all_funds_type()  # secucode,maincode,first_class_type,listed_state
    port_types = [0, 1]
    standards = [28, 24, 22, 37, 38]
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode']==secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        if fund_first_type != 'QDII基金':
            for port_type in port_types:
                max_updatetime = get_max_stockindustry_updatetime(secucode, port_type)
                if port_type == 0:
                    if max_updatetime.empty:
                        if fund_first_type != 'FOF':
                            # df中有report_date,info_date,info_source,stock_innercode,shares,ratio_nv,market_value
                            df = get_key_stocks_by_fund(main_innercodes)
                            if not df.empty:
                                df = get_top10_keyassets(df)
                                calculate_industry_allocation(df, standards, secucode, port_type, if_delete=False)
                        else:
                            df = get_key_stocks_by_fof(main_innercodes)
                            if not df.empty:
                                df = get_top10_keyassets(df)
                                calculate_industry_allocation(df, standards, secucode, port_type, if_delete=False)
                    else:
                        max_updatetime = max_updatetime['update_time'].iloc[0]
                        updated_dates = get_keystock_updated_dates(main_innercodes, max_updatetime)
                        if not updated_dates.empty:
                            dates = updated_dates['report_date'].tolist()
                            if fund_first_type != 'FOF':
                                df = get_key_stocks_by_dates(main_innercodes, dates)
                                if not df.empty:
                                    df = get_top10_keyassets(df)
                                    calculate_industry_allocation(df, standards, secucode, port_type, if_delete=True)
                            else:
                                df = get_key_stocks_by_fof_and_dates(main_innercodes, dates)
                                if not df.empty:
                                    df = get_top10_keyassets(df)
                                    calculate_industry_allocation(df, standards, secucode, port_type, if_delete=True)
                else:
                    if max_updatetime.empty:
                        if fund_first_type != 'FOF':
                            df = get_stockdetail_by_fund(main_innercodes)
                            if not df.empty:
                                calculate_industry_allocation(df, standards, secucode, port_type, if_delete=False)
                        else:
                            df = get_stockdetail_by_fof(main_innercodes)
                            if not df.empty:
                                calculate_industry_allocation(df, standards, secucode, port_type, if_delete=False)
                    else:
                        max_updatetime = max_updatetime['update_time'].iloc[0]
                        updated_dates = get_stockdetail_updated_dates(main_innercodes, max_updatetime)
                        if not updated_dates.empty:
                            dates = updated_dates['report_date'].tolist()
                            if fund_first_type != 'FOF':
                                df = get_stockdetail_by_dates(main_innercodes, dates)
                                if not df.empty:
                                    calculate_industry_allocation(df, standards, secucode, port_type, if_delete=True)
                            else:
                                df = get_stockdetail_by_fof_and_dates(main_innercodes, dates)
                                if not df.empty:
                                    calculate_industry_allocation(df, standards, secucode, port_type, if_delete=True)
        else:
            port_type = 1
            max_updatetime = get_max_stockindustry_updatetime(secucode, port_type)
            if max_updatetime.empty:
                df = get_qdii_industry_by_fund(main_innercodes)
                df = modify_qdii_industry_name(df)
                if not df.empty:
                    df['secucode'] = secucode
                    df['port_type'] = port_type
                    DbHandleUtil.save('fund_industryallocation', df, 'zhijunfund')
            else:
                max_updatetime = max_updatetime['update_time'].iloc[0]
                updated_dates = get_qdiiindustry_updated_dates(main_innercodes, max_updatetime)
                if not updated_dates.empty:
                    dates = updated_dates['report_date'].tolist()
                    df = get_qdii_industry_by_dates(main_innercodes, dates)
                    df = modify_qdii_industry_name(df)
                    if not df.empty:
                        df['secucode'] = secucode
                        df['port_type'] = port_type
                        DbHandleUtil.save('fund_industryallocation', df, 'zhijunfund',
                                          ext_sql="""delete from fund_industryallocation 
                                                     where secucode = '%s' 
                                                     and port_type = %s
                                                     and report_date in %s""" %
                                                    (secucode, port_type, str(tuple(dates)).replace(',)', ')')),
                                                    del_data=True)


def modify_qdii_industry_name(df):
    df.loc[df['industry'].isin(['电信业务', '电信服务', '通信服务']), 'industry'] = '通讯业务'
    df.loc[df['industry'] == '保健', 'industry'] = '医疗保健'
    df.loc[df['industry'] == '材料', 'industry'] = '原材料'
    df.loc[df['industry'] == '非必需消费品', 'industry'] = '非日常生活消费品'
    df.loc[df['industry'] == '必需消费品', 'industry'] = '日常消费品'
    return df

def fund_industryallocation_filter(request_id, type,baseDate=dt.datetime.today()):

    #修改sync_fund_industryallocation_task
    #季度结束后第2个月的第1个工作日，计算上季度数据，每周六执行


    # 将输入日期转换为 pandas 的 Timestamp
    baseDate = pd.to_datetime(baseDate)
    baseDate = baseDate.replace(hour=0, minute=0, second=0, microsecond=0)
    logger.info(baseDate)

    # 使用weekday()方法获取星期的天数，0代表周一，1代表周二，以此类推，6代表周六
    weekday = baseDate.weekday()

    # 判断是否是周六周日,先跑一段时间，22点在任务save_fund_asset_type一起跑，等稳定后，改成周六和周日跑
    # if weekday != 5 and weekday != 6:
    #     logger.info("今天不是周六周日，跳过执行")
    #     return



    # 获取季度的结束日期
    quarter_end = baseDate + pd.offsets.QuarterEnd(-1)

    # 计算季度结束后第2个月的日期
    second_month_after_quarter_end = quarter_end + pd.DateOffset(months=2)

    # 找到该月份的第一个日期
    first_day_of_second_month = second_month_after_quarter_end.replace(day=1)

    if baseDate > first_day_of_second_month:
        end_date_0 = (dt.date.today() + pd.offsets.QuarterEnd(-1)).strftime("%Y-%m-%d")
    else:
        end_date_0 = (dt.date.today() + pd.offsets.QuarterEnd(-2)).strftime("%Y-%m-%d")

    #半年报：9月的第1个工作日；年报：4月的第1个工作日
    if baseDate >= pd.datetime(baseDate.year, 9, 1):
        end_date_1 = (pd.datetime(baseDate.year, 6, 30)).strftime("%Y-%m-%d")
    elif baseDate >= pd.datetime(baseDate.year, 4, 1):
        end_date_1 = (pd.datetime(baseDate.year-1, 12, 31)).strftime("%Y-%m-%d")
    else:
        end_date_1 = (pd.datetime(baseDate.year-1, 6, 30)).strftime("%Y-%m-%d")


    date_list_0 = []
    date_list_1 = []
    date_list_0.append(end_date_0)
    date_list_1.append(end_date_1)
    for i in [1 , 2, 3, 5]:
        date_list_0.append((pd.to_datetime(end_date_0) - relativedelta(years=i)).strftime("%Y-%m-%d"))
        date_list_1.append((pd.to_datetime(end_date_1) - relativedelta(years=i)).strftime("%Y-%m-%d"))

    logger.info(date_list_0)
    logger.info(date_list_1)

    for port_type in [0,1]:

        logger.info(port_type)
        if port_type == 0:
            date_list = date_list_0
        else :
            date_list = date_list_1

        # 申万:38 中证:28 中信:37 证监会:22
        for standard in [38, 28, 37, 22]:
            logger.info(standard)
            query = """
                        SELECT t1.SecuCode
                        ,t1.standard
                        ,t1.industry
                        ,{port_type} AS port_type
                        ,t1.avg_ratio_5year
                        ,t2.avg_ratio_3year
                        ,t3.avg_ratio_2year
                        ,t4.avg_ratio_1year
                        ,t5.avg_ratio_lastest
                    FROM 
                    (
                    
                        SELECT a.SecuCode,standard,industry
                        ,AVG(b.ratio_nv) avg_ratio_5year
                        FROM fund_information a
                        INNER JOIN 
                        (
                        SELECT secucode ,report_date,standard,industry,ratio_nv,port_type FROM zhijunfund.fund_industryallocation t1
                        WHERE port_type = {port_type}  
                        -- and report_date = '2024-09-30' 
                        AND report_date <= '{end_date0}' AND  report_date > '{end_date4}' 
                        -- AND standard IN (38,28,37,22)
                        AND standard = {standard}
                        -- and secucode = '080001'
                        )b
                        ON a.SecuCode = b.secucode
                        GROUP BY a.SecuCode,standard,industry
                    )t1
                    LEFT JOIN
                    (
                        SELECT a.SecuCode
                        ,standard
                        ,industry
                        ,AVG(b.ratio_nv) avg_ratio_3year
                        FROM fund_information a
                        INNER JOIN 
                        (
                        SELECT secucode ,report_date,standard,industry,ratio_nv FROM fund_industryallocation t1
                        WHERE port_type = {port_type} 
                        AND report_date <= '{end_date0}' AND  report_date > '{end_date3}'
                        -- AND standard IN (38,28,37,22)
                        AND standard = {standard}
                        )b
                        ON a.SecuCode = b.secucode
                        GROUP BY a.SecuCode,standard,industry
                    )t2
                    ON t1.SecuCode = t2.SecuCode AND t1.standard = t2.standard AND t1.industry =t2.industry 
                    LEFT JOIN
                    (
                        SELECT a.SecuCode
                        ,standard
                        ,industry
                        ,AVG(b.ratio_nv) avg_ratio_2year
                        FROM fund_information a
                        INNER JOIN 
                        (
                        SELECT secucode ,report_date,standard,industry,ratio_nv FROM fund_industryallocation t1
                        WHERE port_type = {port_type} 
                        AND report_date <= '{end_date0}' AND  report_date > '{end_date2}'
                        -- AND standard IN (38,28,37,22)
                        AND standard = {standard}
                        )b
                        ON a.SecuCode = b.secucode
                        GROUP BY a.SecuCode,standard,industry
                    )t3
                    ON t1.SecuCode = t3.SecuCode AND t1.standard = t3.standard AND t1.industry =t3.industry 
                    LEFT JOIN
                    (
                        SELECT a.SecuCode
                        ,standard
                        ,industry
                        ,AVG(b.ratio_nv) avg_ratio_1year
                        FROM fund_information a
                        INNER JOIN 
                        (
                        SELECT secucode ,report_date,standard,industry,ratio_nv FROM fund_industryallocation t1
                        WHERE port_type = {port_type} 
                        AND report_date <= '{end_date0}' AND  report_date > '{end_date1}'
                        -- AND standard IN (38,28,37,22)
                        AND standard = {standard}
                        )b
                        ON a.SecuCode = b.secucode
                        GROUP BY a.SecuCode,standard,industry
                    )t4
                    ON t1.SecuCode = t4.SecuCode AND t1.standard = t4.standard AND t1.industry =t4.industry 
                    LEFT JOIN
                    (
                        SELECT a.SecuCode
                        ,standard
                        ,industry
                        ,b.ratio_nv avg_ratio_lastest
                        FROM fund_information a
                        INNER JOIN 
                        (
                        SELECT secucode ,report_date,standard,industry,ratio_nv FROM fund_industryallocation t1
                        WHERE port_type = {port_type} 
                        AND report_date = '{end_date0}' 
                        -- report_date <= '2024-09-30' AND  report_date > '2023-09-30' 
                        -- AND standard IN (38,28,37,22)
                        AND standard = {standard}
                        )b
                        ON a.SecuCode = b.secucode
                    )t5
                    ON t1.SecuCode = t5.SecuCode AND t1.standard = t5.standard AND t1.industry =t5.industry  
                        """ .format(port_type=port_type,standard= standard, end_date0=date_list[0], end_date1=date_list[1], end_date2=date_list[2], end_date3=date_list[3], end_date4=date_list[4])
            df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

            if len(df)==0:
                continue
            DbHandleUtil.save('fund_industryallocation_filter', df, 'zhijunfund',has_jsid=False,
                              ext_sql="""delete from fund_industryallocation_filter
                               where port_type = {port_type} and standard = {standard}""".format(port_type=port_type,standard=standard),
                              del_data=True)

def fund_type_filter(request_id, type,baseDate=dt.datetime.today()):
    # 修改sync_fund_industryallocation_task
    # 季度结束后第2个月的第1个工作日，计算上季度数据，每周六执行

    # 将输入日期转换为 pandas 的 Timestamp
    baseDate = pd.to_datetime(baseDate)
    baseDate = baseDate.replace(hour=0, minute=0, second=0, microsecond=0)
    logger.info(baseDate)

    # 使用weekday()方法获取星期的天数，0代表周一，1代表周二，以此类推，6代表周六
    weekday = baseDate.weekday()

    # 判断是否是周六日
    # if weekday != 5 and weekday != 6:
    #     logger.info("今天不是周六周日，跳过执行")
    #     return

    # 获取季度的结束日期
    quarter_end = baseDate + pd.offsets.QuarterEnd(-1)

    # 计算季度结束后第2个月的日期
    second_month_after_quarter_end = quarter_end + pd.DateOffset(months=2)

    # 找到该月份的第一个日期
    first_day_of_second_month = second_month_after_quarter_end.replace(day=1)

    if baseDate > first_day_of_second_month:
        end_date_0 = (dt.date.today() + pd.offsets.QuarterEnd(-1)).strftime("%Y-%m-%d")
    else:
        end_date_0 = (dt.date.today() + pd.offsets.QuarterEnd(-2)).strftime("%Y-%m-%d")

    # 半年报：9月的第1个工作日；年报：4月的第1个工作日
    if baseDate >= pd.datetime(baseDate.year, 9, 1):
        end_date_1 = (pd.datetime(baseDate.year, 6, 30)).strftime("%Y-%m-%d")
    elif baseDate >= pd.datetime(baseDate.year, 4, 1):
        end_date_1 = (pd.datetime(baseDate.year - 1, 12, 31)).strftime("%Y-%m-%d")
    else:
        end_date_1 = (pd.datetime(baseDate.year - 1, 6, 30)).strftime("%Y-%m-%d")

    date_list_0 = []
    date_list_1 = []
    date_list_0.append(end_date_0)
    date_list_1.append(end_date_1)
    for i in [1, 2, 3, 5]:
        date_list_0.append((pd.to_datetime(end_date_0) - relativedelta(years=i)).strftime("%Y-%m-%d"))
        date_list_1.append((pd.to_datetime(end_date_1) - relativedelta(years=i)).strftime("%Y-%m-%d"))

    logger.info(date_list_0)
    logger.info(date_list_1)

    table_dict = {'fund_style_squared_up': 0, 'fund_style_squared_up_all_stock': 1}

    for table,port_type in table_dict.items():

        logger.info(table)
        logger.info(port_type)
        if port_type == 0:
            date_list = date_list_0
        else:
            date_list = date_list_1

        query = """
                    SELECT 
                    t1.SecuCode
                    ,t1.style
                    ,{port_type} AS port_type
                    ,t1.avg_ratio_5year
                    ,t2.avg_ratio_3year
                    ,t3.avg_ratio_2year
                    ,t4.avg_ratio_1year
                    ,t5.avg_ratio_lastest
                    FROM
                    (
                        SELECT SecuCode,style,AVG(Ratio) AS avg_ratio_5year
                        FROM
                        (
                             SELECT SecuCode,scale AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', 1) AS scale,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date4}'        
                             ) t1
                             GROUP BY SecuCode,scale
                    
                             UNION ALL
                    
                             SELECT SecuCode,worth AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', -1) AS worth,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date4}'
                             ) t1
                             GROUP BY SecuCode,worth
                        )a GROUP BY SecuCode,style
                    )t1
                    LEFT JOIN 
                    (
                        SELECT SecuCode,style,AVG(Ratio) AS avg_ratio_3year
                        FROM
                        (
                             SELECT SecuCode,scale AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', 1) AS scale,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date3}'        
                             ) t1
                             GROUP BY SecuCode,scale
                    
                             UNION ALL
                    
                             SELECT SecuCode,worth AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', -1) AS worth,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date3}'
                             ) t1
                             GROUP BY SecuCode,worth
                        )a GROUP BY SecuCode,style
                    )t2
                    on t1.SecuCode = t2.SecuCode and t1.style = t2.style
                    LEFT JOIN 
                    (
                        SELECT SecuCode,style,AVG(Ratio) AS avg_ratio_2year
                        FROM
                        (
                             SELECT SecuCode,scale AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', 1) AS scale,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date2}'        
                             ) t1
                             GROUP BY SecuCode,scale
                    
                             UNION ALL
                    
                             SELECT SecuCode,worth AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', -1) AS worth,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date2}'
                             ) t1
                             GROUP BY SecuCode,worth
                        )a GROUP BY SecuCode,style
                    )t3
                    on t1.SecuCode = t3.SecuCode and t1.style = t3.style
                    LEFT JOIN 
                    (
                        SELECT SecuCode,style,AVG(Ratio) AS avg_ratio_1year
                        FROM
                        (
                             SELECT SecuCode,scale AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', 1) AS scale,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date1}'        
                             ) t1
                             GROUP BY SecuCode,scale
                    
                             UNION ALL
                    
                             SELECT SecuCode,worth AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', -1) AS worth,Ratio
                               FROM {table}
                               WHERE EndDate <= '{end_date0}' AND EndDate > '{end_date1}'
                             ) t1
                             GROUP BY SecuCode,worth
                        )a GROUP BY SecuCode,style
                    )t4
                    on t1.SecuCode = t4.SecuCode and t1.style = t4.style
                    LEFT JOIN 
                    (
                        SELECT SecuCode,style,AVG(Ratio) AS avg_ratio_lastest
                        FROM
                        (
                             SELECT SecuCode,scale AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', 1) AS scale,Ratio
                               FROM {table}
                               WHERE EndDate = '{end_date0}' 
                             ) t1
                             GROUP BY SecuCode,scale
                    
                             UNION ALL
                    
                             SELECT SecuCode,worth AS style,SUM(Ratio) AS Ratio
                             FROM
                             (
                               SELECT SecuCode,EndDate,SUBSTRING_INDEX(Style, '-', -1) AS worth,Ratio
                               FROM {table}
                               WHERE EndDate = '{end_date0}' 
                             ) t1
                             GROUP BY SecuCode,worth
                        )a GROUP BY SecuCode,style
                    )t5
                    on t1.SecuCode = t5.SecuCode and t1.style = t5.style
                    """.format(port_type=port_type, table=table, end_date0=date_list[0],
                               end_date1=date_list[1], end_date2=date_list[2], end_date3=date_list[3],
                               end_date4=date_list[4])
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        if len(df) == 0:
            continue
        DbHandleUtil.save('fund_type_filter', df, 'zhijunfund', has_jsid=False,
                          ext_sql="""delete from fund_type_filter
                           where port_type = {port_type}""".format(port_type=port_type),
                          del_data=True)

def fund_assetallocation_filter(request_id, type,baseDate=dt.datetime.today()):
    # 修改sync_fund_industryallocation_task
    # 季度结束后第2个月的第1个工作日，计算上季度数据，每周六执行

    # 将输入日期转换为 pandas 的 Timestamp
    baseDate = pd.to_datetime(baseDate)
    baseDate = baseDate.replace(hour=0, minute=0, second=0, microsecond=0)
    logger.info(baseDate)

    # 使用weekday()方法获取星期的天数，0代表周一，1代表周二，以此类推，6代表周六
    weekday = baseDate.weekday()

    # 判断是否是周六日
    # if weekday != 5 and weekday != 6:
    #     logger.info("今天不是周六周日，跳过执行")
    #     return

    # 获取季度的结束日期
    quarter_end = baseDate + pd.offsets.QuarterEnd(-1)

    # 计算季度结束后第2个月的日期
    second_month_after_quarter_end = quarter_end + pd.DateOffset(months=2)

    # 找到该月份的第一个日期
    first_day_of_second_month = second_month_after_quarter_end.replace(day=1)

    if baseDate > first_day_of_second_month:
        end_date = (dt.date.today() + pd.offsets.QuarterEnd(-1)).strftime("%Y-%m-%d")
    else:
        end_date = (dt.date.today() + pd.offsets.QuarterEnd(-2)).strftime("%Y-%m-%d")



    date_list = []
    date_list.append(end_date)
    for i in [1, 2, 3, 5]:
        date_list.append((pd.to_datetime(end_date) - relativedelta(years=i)).strftime("%Y-%m-%d"))

    logger.info(date_list)


    query = """
                SELECT 
                t1.secucode
                ,t1.asset_type_code
                ,t1.asset_type
                ,t1.avg_ratio_5year
                ,t2.avg_ratio_3year
                ,t3.avg_ratio_2year
                ,t4.avg_ratio_1year
                ,t5.avg_ratio_lastest
                FROM
                (
                    SELECT secucode,asset_type_code,asset_type,AVG(ratio_nv) AS avg_ratio_5year
                    FROM  zhijunfund.fund_assetallocation 
                    WHERE asset_type_code IN (10020,10010)  
                    AND report_date <= '{end_date0}' AND report_date > '{end_date4}'
                    GROUP BY secucode,asset_type_code,asset_type
                )t1
                LEFT JOIN 
                (
                    SELECT secucode,asset_type_code,AVG(ratio_nv) AS avg_ratio_3year
                    FROM  zhijunfund.fund_assetallocation 
                    WHERE asset_type_code IN (10020,10010)  
                    AND report_date <= '{end_date0}' AND report_date > '{end_date3}'
                    GROUP BY secucode,asset_type_code
                )t2
                on t1.secucode = t2.secucode and t1.asset_type_code = t2.asset_type_code
                LEFT JOIN 
                (
                    SELECT secucode,asset_type_code,AVG(ratio_nv) AS avg_ratio_2year
                    FROM  zhijunfund.fund_assetallocation 
                    WHERE asset_type_code IN (10020,10010)  
                    AND report_date <= '{end_date0}' AND report_date > '{end_date2}'
                    GROUP BY secucode,asset_type_code
                )t3
                on t1.secucode = t3.secucode and t1.asset_type_code = t3.asset_type_code
                LEFT JOIN 
                (
                    SELECT secucode,asset_type_code,AVG(ratio_nv) AS avg_ratio_1year
                    FROM  zhijunfund.fund_assetallocation 
                    WHERE asset_type_code IN (10020,10010)  
                    AND report_date <= '{end_date0}' AND report_date > '{end_date1}'
                    GROUP BY secucode,asset_type_code
                )t4
                on t1.secucode = t4.secucode and t1.asset_type_code = t4.asset_type_code
                LEFT JOIN 
                (
                    SELECT secucode,asset_type_code,AVG(ratio_nv) AS avg_ratio_lastest
                    FROM  zhijunfund.fund_assetallocation 
                    WHERE asset_type_code IN (10020,10010)  
                    AND report_date = '{end_date0}' 
                    GROUP BY secucode,asset_type_code
                )t5
                on t1.secucode = t5.secucode and t1.asset_type_code = t5.asset_type_code
                """.format(end_date0=date_list[0],
                           end_date1=date_list[1], end_date2=date_list[2], end_date3=date_list[3],
                           end_date4=date_list[4])
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    if len(df) == 0:
        sys.exit()
    DbHandleUtil.save('fund_assetallocation_filter', df, 'zhijunfund', has_jsid=False,
                      ext_sql="""truncate table fund_assetallocation_filter""",
                      del_data=True)

def get_return_forecast_filter(request_id, type,baseDate=dt.datetime.today()):

    # 获取最近一个交易日，非当日
    end_date = get_last_tradingday(baseDate.strftime("%Y-%m-%d"))
    end_date = pd.to_datetime(end_date)

    one_year = (end_date + relativedelta(years=-1) + relativedelta(days=1)).strftime("%Y-%m-%d")
    three_years = (end_date + relativedelta(years=-3) + relativedelta(days=1)).strftime("%Y-%m-%d")
    five_years = (end_date + relativedelta(years=-5) + relativedelta(days=1)).strftime("%Y-%m-%d")

    period_dict = {'all':'1990-01-01','5':five_years,'3':three_years,'1':one_year}

    #已经改到spark上运行，python代码只跑200条测试
    query = """SELECT secucode FROM mf_return WHERE end_date ='{end_date}' limit 200 """.format(end_date=end_date.strftime("%Y-%m-%d"))
    secucodes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    secucode_list = secucodes['secucode'].tolist()
    secucode_count = len(secucode_list)

    #获取区间：成立以来、近5年、近3年、近1年；持有区间：持有3个月、持有6个月、持有1年、持有3年

    #每次从secucode_list拿出100个secucode 进行遍历

    interval = 100
    for i in range(0, math.ceil(secucode_count / interval)):
        start_id = i * interval
        end_id = (i + 1) * interval

        logger.info("计算开始：" + str(start_id) + "-----" + str(end_id))
        secucodes = secucode_list[start_id:end_id]

        for period, start_date in period_dict.items():
            logger.info("    ---计算开始：" + period + "-----" + start_date)

            query = """
            SELECT 
                secucode
                ,SUM(IF(lag_66_return > 0, 1, 0))/SUM(IF(lag_66_return IS NOT NULL, 1, 0)) AS ratio_66
                ,SUM(IF(lag_126_return > 0, 1, 0))/SUM(IF(lag_126_return IS NOT NULL, 1, 0)) AS ratio_126
                ,SUM(IF(lag_252_return > 0, 1, 0))/SUM(IF(lag_252_return IS NOT NULL, 1, 0)) AS ratio_252
                ,SUM(IF(lag_756_return > 0, 1, 0))/SUM(IF(lag_756_return IS NOT NULL, 1, 0)) AS ratio_756
                FROM 
                (
                        SELECT 
                        secucode
                        ,end_date
                        ,complexnv
                        ,complex_log_return
                        ,lag(complexnv,66,0) OVER (PARTITION BY secucode  ORDER BY end_date) lag_66
                        ,lag(complexnv,126,0) OVER (PARTITION BY secucode  ORDER BY end_date) lag_126
                        ,lag(complexnv,252,0) OVER (PARTITION BY secucode  ORDER BY end_date) lag_252
                        ,lag(complexnv,756,0) OVER (PARTITION BY secucode  ORDER BY end_date) lag_756
                        ,ROUND(complexnv/lag(complexnv,66,0) OVER (PARTITION BY secucode  ORDER BY end_date) -1,10) AS lag_66_return
                        ,ROUND(complexnv/lag(complexnv,126,0) OVER (PARTITION BY secucode  ORDER BY end_date) -1,10) AS lag_126_return
                        ,ROUND(complexnv/lag(complexnv,252,0) OVER (PARTITION BY secucode  ORDER BY end_date) -1,10) AS lag_252_return
                        ,ROUND(complexnv/lag(complexnv,756,0) OVER (PARTITION BY secucode  ORDER BY end_date) -1,10) AS lag_756_return
                        FROM 
                        (
                        SELECT secucode,end_date,complexnv,complex_log_return
                        ,ROW_NUMBER() over (PARTITION BY secucode  ORDER BY end_date) AS num 
                        FROM mf_return a WHERE secucode IN {secucodes} and end_date>='{start_date}' and end_date <='{end_date}'
                        )t1
                        WHERE num >1
                    )aa
                    GROUP BY secucode
                    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'),
                        end_date=end_date.strftime("%Y-%m-%d"),start_date=start_date)
            df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

            df['end_date'] = end_date.strftime("%Y-%m-%d")
            df['period'] =period

            if len(df) == 0:
                continue
            DbHandleUtil.save('fund_return_forecast_filter', df, 'zhijunfund', has_jsid=False)

    return 'success'


def calculate_industry_allocation_index(df, standards, innercode, if_delete):
    # 获取行业分类，并计算每个行业的ratio_nv和market_value
    stock_innercodes = df['stock_innercode'].unique().tolist()
    for standard in standards:
        # 获取每个standard的行业数据
        stock_industries = get_industry_port_use_zhijunfund(standard=standard, innercodes=stock_innercodes)
        df_industry = pd.merge(df, stock_industries,
                      left_on='stock_innercode', right_on='innercode', how='left')
        df_industry['industry'] = df_industry['industry'].fillna('其他')
        industry_allocation = df_industry.groupby(['report_date', 'industry'])\
                            [['ratio_nv']].sum().reset_index()
        industry_allocation['innercode'] = innercode
        industry_allocation['standard'] = standard
        if if_delete:
            dates = pd.to_datetime(industry_allocation['report_date'].unique().tolist())
            DbHandleUtil.save('index_industryallocation', industry_allocation, 'zhijunfund',False,
                              ext_sql="""delete from index_industryallocation
                              where innercode = '%s' and standard = %s 
                              and report_date in %s
                              """ % (innercode, standard, str(tuple(dates)).replace(',)', ')')),
                              del_data=True)
        else:
            DbHandleUtil.save('index_industryallocation', industry_allocation, 'zhijunfund',False)

def calculate_industry_allocation_index_new(df, standards, innercode, date):
    # 获取行业分类，并计算每个行业的ratio_nv和market_value
    stock_innercodes = df['stock_innercode'].unique().tolist()
    for standard in standards:
        # 获取每个standard的行业数据
        stock_industries = get_industry_port_use_zhijunfund(standard=standard, innercodes=stock_innercodes)
        df_industry = pd.merge(df, stock_industries,
                      left_on='stock_innercode', right_on='innercode', how='left')
        df_industry['industry'] = df_industry['industry'].fillna('其他')
        industry_allocation = df_industry.groupby(['report_date', 'industry'])\
                            [['ratio_nv']].sum().reset_index()
        industry_allocation['innercode'] = innercode
        industry_allocation['standard'] = standard
        industry_allocation['report_date'] = date
        DbHandleUtil.save('index_industryallocation', industry_allocation, 'zhijunfund',False)



def get_max_stockindustry_updatetime_index(innercode):
    query = """
    select max(update_time) update_time
    from index_industryallocation
    where innercode = '%s'
    """ % (innercode)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = max_updatetime[max_updatetime['update_time'].notnull()]
    return max_updatetime

def get_stockdetail_by_index(innercode):
    try:
        query = """
        select EndDate report_date,InnerCode stock_innercode,Weight ratio_nv
        from LC_IndexComponentsWeight 
        where IndexCode = %s -- and EndDate = '2025-04-30'
        """ % (innercode)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data
    finally:
        pass

def get_stockdetail_by_dates_index(innercode, dates):
    try:
        query = """
        select EndDate report_date,InnerCode stock_innercode,Weight ratio_nv
        from LC_IndexComponentsWeight 
        where IndexCode = %s
        and EndDate in %s
        """ % (innercode, str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def get_stockdetail_by_dates_index_new(innercode, date):
    try:
        query = """
        select EndDate report_date,InnerCode stock_innercode,Weight ratio_nv
        from LC_IndexComponentsWeight 
        where IndexCode = {innercode}
        and EndDate = (select max(EndDate) from LC_IndexComponentsWeight where IndexCode= {innercode} and EndDate <= '{date}' )
        """.format(innercode=innercode, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass
def get_stockdetail_updated_dates_index(innercode, date):
    try:
        query = """
        select distinct EndDate report_date -- ,InnerCode stock_innercode,Weight ratio_nv
        from LC_IndexComponentsWeight
        where IndexCode = %s
        and UpdateTime > '%s'
        """ % (innercode, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

def sync_index_industryallocation_old(request_id, type):
    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    funds = main_index_codes['InnerCode'].tolist()

    # 申万:38 中证:28 中信:37 证监会:22
    #standards = [28, 24, 22, 37, 38]
    standards = [37, 38]
    for innercode in funds:
        logger.info(innercode)
        max_updatetime = get_max_stockindustry_updatetime_index(innercode)

        if max_updatetime.empty:
            df = get_stockdetail_by_index(innercode)
            if not df.empty:
                calculate_industry_allocation_index(df, standards, innercode,  if_delete=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            updated_dates = get_stockdetail_updated_dates_index(innercode, max_updatetime)
            if not updated_dates.empty:
                dates = updated_dates['report_date'].tolist()
                df = get_stockdetail_by_dates_index(innercode, dates)
                if not df.empty:
                    calculate_industry_allocation_index(df, standards, innercode, if_delete=True)

def sync_index_industryallocation(request_id, type, date=None):

    if date is None:
        today = dt.datetime.today()
        date = str(today)[:10]

    # 重点指数 SHZQ_IndexType_TracedIndex

    end_date = get_last_tradingday(date)
    main_index_codes = get_main_index_code()
    funds = main_index_codes['InnerCode'].tolist()

    # 申万:38 中证:28 中信:37 证监会:22
    #standards = [28, 24, 22, 37, 38]
    standards = [37, 38]
    for innercode in funds:
        logger.info(innercode)

        df = get_stockdetail_by_dates_index_new(innercode, end_date)
        if not df.empty:
            calculate_industry_allocation_index_new(df, standards, innercode, end_date)

if __name__ == '__main__':
    #ss = get_return_forecast_filter('request_id', 'type')
    #ss = fund_industryallocation_filter('request_id', 'type')
    #ss = fund_type_filter('request_id', 'type')
    #ss = fund_assetallocation_filter('request_id', 'type')

    #指数成分股行业占比
    ss = sync_fund_industryallocation('request_id', 'type')
