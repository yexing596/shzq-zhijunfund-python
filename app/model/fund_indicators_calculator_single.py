# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
# 200624版本-叠加周频净值发布
@author: Administrator
"""
import datetime as dt
import random
import sys
from math import exp
from datetime import datetime

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta
from dateutil import parser
from functools import reduce

from numpy import isin
from scipy import stats
from app.model.basic_func import *
from app.model.fund_ret_calculator_priv import get_funds_weekly_returns, get_index_weekly_returns, \
    calculate_funds_nv_miss_rate, get_last_trading_date_weekly
from app.model.index_indicators_calculator import get_index_monthly_returns

from app.model.indicator_calculator import *
from app.model.fund_return_risk import get_risk_earnings, get_week_start_date, get_week_end_date
from app.repository.fund_information import *
from app.repository.fund_information_priv import fund_pool_rank_priv, get_priv_funds_weekly_return, \
    get_class_type_category, get_fund_indicator_by_type_date_category, get_priv_fund_return_day, get_priv_fund_risk_day, \
    save_fund_estimate_value, get_last_weekend
from app.repository.mf_return import get_fund_return_by_period, get_fund_ret_by_fund
from app.repository.mf_mfreturn import get_mfund_return_by_period
from app.repository.mf_interval_return import *
from app.repository.mf_volatility import *
from app.repository.index_daily_quote import get_index_price_from_daily_quote
from app.repository.MF_BenchmarkGrowthRate import *
from app.repository.fund_hist_type import get_all_funds_hist_type
from app.repository.fund_type_category import get_third_class_type_category,get_fund_type_category
from app.repository.QT_TradingDayNew import get_trading_days
from app.utils import *
from app.common.log import logger
from app.repository.fund_hist_type import get_all_funds_hist_secucode
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository import QT_TradingDayNew
from app.repository.MF_MFNetValue import *
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from datetime import datetime
import pandas as pd
from sqlalchemy import create_engine

def getBaseInfo(start_date,end_date):
    ##-- 在统计开始日期6个月前已完成设立或转型，且统计截止日期时基金仍未终止
    ##-- 类型起始日小于等于统计区间前6个月的起始日期，且类型截止日期为空或者大于统计截止日期

    start_date_6_month = pd.to_datetime(start_date) + relativedelta(months=6)

    query = """
            	SELECT t1.*
                ,t2.FundType AS FundTypeCode
                ,t3.FundTypeName AS FundType
                ,t4.FundTypeName AS FundTypeLevel2
                ,t5.FundTypeName AS FundTypeLevel1 
                ,t6.AbnormalNotes
                ,IF(t6.AbnormalNotes IS NULL,1,0) IfRank
                FROM 
                (
                    -- 类型起始日小于等于统计区间前6个月的起始日期，且类型截止日期为空或者大于统计截止日期 -- 16898 10131
                    SELECT 
                    a.InnerCode
                    ,a.SecuCode
                    ,a.MainCode
                    ,b.SecuAbbr
                    ,c.InvestAdvisorAbbrName 
                    ,a.orig_startdate AS EstablishDate
                    ,a.expire_date AS ExpireDate
                    ,a.manager AS Manager
                    FROM zhijunfund.fund_information a
                    LEFT JOIN jydb.SecuMain b ON a.InnerCode = b.InnerCode
                    LEFT JOIN jydb.MF_InvestAdvisorOutline c ON a.company_code = c.InvestAdvisorCode
                    WHERE a.SecuCode = a.main_secucode AND a.orig_startdate <= '{start_date}' 
                    AND (a.expire_date IS NULL OR a.expire_date>'{end_date}') 	
                )t1
                INNER JOIN
                (
                -- 在统计开始日期6个月前已完成设立或转型，且统计截止日期时基金仍未终止
                    SELECT InnerCode,FundType FROM jywinnet.MFE_FundTypeChangeII a WHERE StartDate <= '{start_date}' AND (EndDate IS NULL OR EndDate > '{end_date}') -- 20819
                    AND NOT EXISTS (SELECT * FROM jywinnet.MFE_FundTypeChangeII b WHERE StartDate <= '{start_date}' AND (EndDate IS NULL OR EndDate > '{end_date}') AND a.InnerCode = b.InnerCode AND  a.StartDate < b.StartDate)
                )t2
                ON t1.InnerCode = t2.InnerCode
                LEFT JOIN jywinnet.MFE_FundTypeII t3 ON t3.FundTypeCode=t2.FundType
                LEFT JOIN jywinnet.MFE_FundTypeII t4 ON t4.FundTypeCode=t3.FNodeCode
                LEFT JOIN jywinnet.MFE_FundTypeII t5 ON t5.FundTypeCode=t4.FNodeCode
                LEFT JOIN
                (
                    SELECT InnerCode,GROUP_CONCAT(AbnormalNote) AbnormalNotes 
                    FROM
                    (
                        SELECT DISTINCT InnerCode,"统计区间基金暂停运作" AS AbnormalNote FROM jydb.MF_ListStatus WHERE ChangeType IN (71,72) AND ChangeDate > '{start_date}' AND ChangeDate <= '{end_date}'
                        UNION ALL
                        SELECT DISTINCT InnerCode,"统计区间基金净值异常" AS AbnormalNote FROM jywinnet.SHZQ_FundNavAbnormal WHERE IfEffected=1 AND TradingDay > '{start_date_6_month}' AND TradingDay <= '{end_date}'
                        UNION ALL
                        SELECT DISTINCT InnerCode,"统计区间季度末基金份额为0" AS AbnormalNote FROM jydb.MF_SharesChange WHERE StatPeriod=3 AND EndShares =0  AND EndDate > '{start_date}' AND EndDate <= '{end_date}'
                    )a
                    GROUP BY InnerCode
                )t6
                ON t1.InnerCode = t6.InnerCode
                -- where t1.SecuCode = "001764" 
                where t4.FundTypeName in ('主动投资股票基金','主动投资债券基金','普通FOF','养老目标日期FOF','养老目标风险FOF') or t5.FundTypeName = '混合基金'
                -- where t4.FundTypeName in ('普通FOF','养老目标日期FOF','养老目标风险FOF')
                -- where t4.FundTypeName in ('普通FOF')
            """.format(start_date=start_date,end_date=end_date,start_date_6_month=start_date_6_month)
    out = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return out

def getBaseInfoDownBeta(start_date,end_date):
    ##-- 在统计开始日期3.5年前已完成设立或转型，且统计截止日期时基金仍未终止
    ##-- 类型起始日小于等于统计区间前6个月的起始日期，且类型截止日期为空或者大于统计截止日期
    query = """
            	SELECT t1.*
                ,t2.FundType AS FundTypeCode
                ,t3.FundTypeName AS FundType
                ,t4.FundTypeName AS FundTypeLevel2
                ,t5.FundTypeName AS FundTypeLevel1 
                FROM 
                (
                    -- 类型起始日小于等于统计区间前6个月的起始日期，且类型截止日期为空或者大于统计截止日期 -- 16898 10131
                    SELECT 
                    a.InnerCode
                    ,a.SecuCode
                    ,a.MainCode
                    ,b.SecuAbbr
                    ,c.InvestAdvisorAbbrName 
                    ,a.orig_startdate AS EstablishDate
                    ,a.expire_date AS ExpireDate
                    ,a.manager AS Manager
                    FROM zhijunfund.fund_information a
                    LEFT JOIN jydb.SecuMain b ON a.InnerCode = b.InnerCode
                    LEFT JOIN jydb.MF_InvestAdvisorOutline c ON a.company_code = c.InvestAdvisorCode
                    WHERE a.orig_startdate <= '{start_date}' 
                    AND (a.expire_date IS NULL OR a.expire_date>'{end_date}') 	
                )t1
                INNER JOIN
                (
                -- 在统计开始日期6个月前已完成设立或转型，且统计截止日期时基金仍未终止
                    SELECT InnerCode,FundType FROM jywinnet.MFE_FundTypeChangeII a WHERE StartDate <= '{start_date}' AND (EndDate IS NULL OR EndDate > '{end_date}') -- 20819
                    AND NOT EXISTS (SELECT * FROM jywinnet.MFE_FundTypeChangeII b WHERE StartDate <= '{start_date}' AND (EndDate IS NULL OR EndDate > '{end_date}') AND a.InnerCode = b.InnerCode AND  a.StartDate < b.StartDate)
                )t2
                ON t1.InnerCode = t2.InnerCode
                LEFT JOIN jywinnet.MFE_FundTypeII t3 ON t3.FundTypeCode=t2.FundType
                LEFT JOIN jywinnet.MFE_FundTypeII t4 ON t4.FundTypeCode=t3.FNodeCode
                LEFT JOIN jywinnet.MFE_FundTypeII t5 ON t5.FundTypeCode=t4.FNodeCode
                -- where t1.SecuCode in ('001644','001917','519606','001043')  -- ('320020','002872','006003','006002','004292')
                -- t1.SecuCode in ('000082','008373','008374','008795','009062','009063')
                where t3.FundTypeName IN ('普通股票基金','偏股混合基金','灵活配置混合基金','偏债混合基金') OR t4.FundTypeName IN ('主动投资债券基金')
                
            """.format(start_date=start_date,end_date=end_date)
    out = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return out

def get_fund_monthly_return(innercode, sdate, edate):
    query = """
                 SELECT 
                 InnerCode
                ,end_date
                ,end_date_orig
                ,start_year 
                ,start_month
                ,complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY InnerCode  ORDER BY end_date) -1,9) AS monthly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY InnerCode ORDER BY end_date)),9)  AS monthly_return_log
                ,unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY InnerCode ORDER BY end_date) -1,9) AS unitnv_monthly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY InnerCode ORDER BY end_date)),9)  AS unitnv_monthly_return_log
                FROM
                (   
                    SELECT *  FROM
                    (
                        SELECT InnerCode 
                        ,LAST_DAY(TradingDay) end_date
                        ,TradingDay end_date_orig
                        ,YEAR(TradingDay) start_year
                        ,MONTH(TradingDay) start_month 
                        ,UnitNV AS unitnv
                        ,UnitNVRestored AS complexnv
                        ,row_number() OVER (PARTITION BY InnerCode, YEAR(TradingDay),MONTH(TradingDay)  ORDER BY InnerCode,TradingDay DESC) num
                        FROM jydb.MF_FundNetValueRe
                        WHERE InnerCode = {innercode}
                        AND TradingDay>='{start_date}'
                        AND TradingDay<='{end_date}'
                        ORDER BY InnerCode,TradingDay
                    )t1
                    WHERE num = 1
                )a
            """.format(innercode=innercode,start_date=sdate,end_date=edate)
    out = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return out

def get_fund_monthly_return_equity(innercode, sdate, edate):
    query = """
                 SELECT 
                 InnerCode
                ,end_date
                ,end_date_orig
                ,TradingDay
                ,start_year 
                ,start_month
                ,complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY InnerCode  ORDER BY end_date) -1,9) AS monthly_return
                FROM
                (   
                   SELECT a.*,b.TradingDay  FROM 
			        (
                        SELECT *  FROM
                        (
                            SELECT InnerCode 
                            ,LAST_DAY(TradingDay) end_date
                            ,TradingDay end_date_orig
                            ,YEAR(TradingDay) start_year
                            ,MONTH(TradingDay) start_month 
                            ,UnitNVRestored AS complexnv
                            ,row_number() OVER (PARTITION BY InnerCode, YEAR(TradingDay),MONTH(TradingDay)  ORDER BY InnerCode,TradingDay DESC) num
                            FROM jydb.MF_FundNetValueRe
                            WHERE InnerCode = {innercode}
                            AND TradingDay>='{start_date}'
                            AND TradingDay<='{end_date}'
                            ORDER BY InnerCode,TradingDay
                        )t1
                        WHERE num = 1
                    )a
                    LEFT JOIN
                    (
                        SELECT TradingDay, year_t,month_t
                        FROM
                        (  
                             SELECT 
                             TradingDay
                             ,YEAR(TradingDay) year_t
                             ,MONTH(TradingDay) month_t
                            ,row_number() OVER (PARTITION BY YEAR(TradingDay),MONTH(TradingDay)  ORDER BY TradingDay DESC) num
                             FROM jydb.QT_CSIIndexQuote
                             WHERE IndexCode = 9829 
                             AND TradingDay >= '{start_date}'
                             AND TradingDay <= '{end_date}'
                             ORDER BY TradingDay 
                        )t1 
                        WHERE num = 1
                    )b
                    ON a.start_year=b.year_t AND a.start_month=b.month_t
                )t
            """.format(innercode=innercode,start_date=sdate,end_date=edate)
    out = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return out

def cal_all_indicators_single(lastday, fund_ret,fund_ret_daily, df_trading_days, b_mark,interest_weekly_return, date_dict, start_date, isType1, isType2):
    res = list()

    for year, date_list in date_dict.items():
        #logger.info(year)

        s_time = date_list[1]
        lastday = date_list[0]

        tmp_net_daily = fund_ret_daily[(fund_ret_daily['end_date'] > s_time) & (fund_ret_daily['end_date'] <= lastday)]
        tmp_net = fund_ret[(fund_ret['end_date'] > s_time) & (fund_ret['end_date'] <= lastday)]

        # 20251024: 如果存在不完整的周收益，跳过计算 特雷诺、詹森、波动率、下行风险
        run_flag = False if len(tmp_net[tmp_net['valid'] == 0]) > 0 else True

        # 20251024 起始周，如包含区间之前的交易日，则剔除该周的数据
        date_min = tmp_net['end_date'].min()
        week_start = date_min - relativedelta(days=6)
        # logger.info(f'date_min:{date_min} week_start:{week_start}')
        df_tmp = df_trading_days[(df_trading_days['TradingDate'] >= week_start) &
                                 (df_trading_days['TradingDate'] <= date_min)]
        cnt = len(set(list(df_tmp['TradingDate'].dt.month) + [date_min.month]))
        # logger.info(f'cnt: {cnt}')
        if cnt > 1:
            tmp_net = tmp_net[tmp_net['end_date'] != date_min]

        benchmark_net = b_mark[(b_mark['end_date'] > s_time) & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', "year", "week", 'fund_return','fund_return_simple']]
        benchmark = benchmark_net[["year", "week", 'index_return','index_return_simple']]

        s = tmp_net_daily['end_date'].min()
        e = tmp_net_daily['end_date'].max()

        before_s = fund_ret_daily[fund_ret_daily['end_date'] <= s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret_daily[fund_ret_daily['end_date'] == before_s]['complexnv'].iloc[0]
        else:
            before_nv = fund_ret_daily[fund_ret_daily['end_date'] == s]['complexnv'].iloc[0]
        try:
            end_nv = fund_ret_daily[fund_ret_daily['end_date'] == e]['complexnv'].iloc[0]

            interval_return = end_nv / before_nv - 1


            interval_return_annual = (1 + interval_return) ** (1 / year) - 1

        except Exception as e:

            interval_return_annual = calculate_annual_return_daily(tmp_net_daily['fund_return'], year)

        tmp_net_daily = tmp_net_daily[['end_date', 'fund_return']]

        #fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
        #fund_benchmark = pd.merge_asof(fund, benchmark, on='end_date', direction ='nearest')
        fund_benchmark = pd.merge(fund, benchmark, on=['year', 'week'])
        fund_benchmark = pd.merge_asof(fund_benchmark, interest_weekly_return, on='end_date')
        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = lastday
        else:
            day_11 = np.nan

        ret = list()
        if pd.to_datetime(start_date) < pd.to_datetime(s_time):

            asset_return = fund_benchmark['fund_return']
            index_return = fund_benchmark['index_return']
            interest_return = fund_benchmark['weeklyrate']

            asset_return_simple = fund_benchmark['fund_return_simple']
            index_return_simple = fund_benchmark['index_return_simple']

            if isType1 and run_flag:
                #年化特雷诺
                alpha_, beta_ = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq='weekly')
                if beta_ == np.nan:
                    treynor = np.nan
                else:
                    treynor = calculate_treynor_single(asset_return, beta_, interest_return, freq='周')

                #年化詹森
                jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return, freq='周')
                #jensens = calculate_jensens_alpha_single_simple(asset_return_simple, index_return_simple, interest_return, freq='周')
            else:
                treynor = np.nan
                jensens = np.nan

            if isType2:
                #卡玛比率
                #interval_return_annual = calculate_annual_return_daily(tmp_net_daily['fund_return'], year)
                maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), tmp_net_daily['fund_return']]))
                calmar = interval_return_annual / abs(maximum_drawdown)

                if run_flag:
                    #年化波动率
                    volatility = calculate_annualized_volatility(asset_return, freq='weekly')
                    #年化下行风险
                    down_std = calculate_downside_volatility_single(asset_return, interest_return,freq='weekly')
                else:
                    volatility = np.nan
                    down_std = np.nan
            else:
                calmar = np.nan
                volatility = np.nan
                down_std = np.nan

            ret.append(day_11)
            ret.append(year)
            ret.append(s_time)
            ret.append(treynor)
            ret.append(jensens)
            ret.append(calmar)
            ret.append(volatility)
            ret.append(down_std)

            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(year)
            ret.append(s_time)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)

            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'period', 'period_start', 'treynor', 'jensens', 'calmar', 'volatility', 'down_std']
    return result

def cal_all_indicators_single_down_beta(fund_ret, b_mark,interest_weekly_return, date_dict, start_date):
    res = list()

    #分别计算三年期五年期

    for year, date_list in date_dict.items():
        #logger.info(year)

        s_time = date_list[1]
        lastday = date_list[0]

        tmp_net = fund_ret[(fund_ret['end_date'] > s_time) & (fund_ret['end_date'] <= lastday)]
        benchmark_net = b_mark[(b_mark['end_date'] > s_time) & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]

        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
        fund_benchmark = pd.merge_asof(fund_benchmark,interest_weekly_return,on='end_date')
        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        ret = list()
        if pd.to_datetime(start_date) <= pd.to_datetime(date_list[2]) and len(fund_benchmark) == 36:

            #下行beta
            down_beta = calculate_downside_beta(fund_benchmark)

            ret.append(lastday)
            ret.append(year)
            ret.append(s_time)
            ret.append(down_beta)
            ret.append(start_date)

            res.append(ret)
        else:
            ret.append(lastday)
            ret.append(year)
            ret.append(s_time)
            ret.append(np.nan)
            ret.append(start_date)

            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'period', 'period_start', 'down_beta','start_date']
    return result

def get_date_dict(date=dt.datetime.today(),num=100,min_date = "1990-01-01"):
    # 近一年、两年、……、N年、自然年度,计算到截止1990
    #date_dict = {1: ['2023-12-31', '2022-12-31', '2022-06-30'],2: ['2023-12-31', '2021-12-31', '2021-06-30']}
    if not isinstance(date, datetime):
        date = datetime.strptime(date, "%Y-%m-%d")

    # 计算上个月的最后一天
    last_day_of_previous_month = date.replace(day=1) - dt.timedelta(days=1)
    date_dict = dict()
    for i in range(1,num):

        year_ny = last_day_of_previous_month - relativedelta(years=i)

        year_ny_6m_ori = last_day_of_previous_month - relativedelta(years=i, months=6)
        year_ny_6m = (year_ny_6m_ori.replace(day=1) + relativedelta(months=1)) - dt.timedelta(days=1)

        date_dict[i]=[last_day_of_previous_month.strftime('%Y-%m-%d'),year_ny.strftime('%Y-%m-%d'),year_ny_6m.strftime('%Y-%m-%d')]

        if year_ny_6m < pd.to_datetime(min_date):
            break
    return date_dict

def get_date_dict_year(date=dt.datetime.today(),num=100,min_date = "1990-01-01"):
    # 自然年度,计算到截止1990
    #date_dict = {1: ['2023-12-31', '2022-12-31', '2022-06-30'],2: ['2023-12-31', '2021-12-31', '2021-06-30']}
    if not isinstance(date, datetime):
        date = datetime.strptime(date, "%Y-%m-%d")

    date_dict = dict()
    for i in range(1,num):
        year = date.year
        # 计算上个月的最后一天
        last_day_of_last_year = datetime(year - i, 12, 31)

        year_ny = datetime(year - i - 1, 12, 31)

        year_ny_6m = datetime(year - i - 1, 6, 30)

        date_dict[i]=[last_day_of_last_year.strftime('%Y-%m-%d'),year_ny.strftime('%Y-%m-%d'),year_ny_6m.strftime('%Y-%m-%d')]

        if year_ny_6m < pd.to_datetime(min_date):
            break
    return date_dict

def get_fund_weekly_return(secucode,innercode, start_date, end_date):
    #week_start_date = get_week_start_date(start_date)
    #week_end_date = get_week_end_date(end_date)

    week_start_date = start_date
    week_end_date = end_date

    query = """
            SELECT end_date EndDate, year, week, YEARWEEK(end_date,1) as year_week, weekly_return as fund_return_simple, 
                    log(1+weekly_return) as fund_weekly_return
            FROM mf_weekly_ret
            WHERE secucode = '{SecuCode}'
            AND end_date >= '{start_date}'
            AND end_date <= '{end_date}'
            order by end_date asc
        """.format(SecuCode=secucode, innercode=innercode,
                   start_date=week_start_date, end_date=week_end_date)
    fund_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    sql = f'''
        SELECT t1.year_week FROM 
            (
                SELECT year_week,MAX(TradingDate) end_date,COUNT(*) num
                FROM
                (
                    SELECT TradingDate 
                    ,YEARWEEK(TradingDate,1) year_week
                    FROM jydb.QT_TradingDayNew
                    WHERE TradingDate >= '{start_date}'
                    AND TradingDate <= '{end_date}'
                    AND IfTradingDay = 1
                    AND SecuMarket = 83
                )a
                GROUP BY year_week
                ORDER BY year_week
            )t1
            LEFT JOIN
            (

                SELECT year_week,MAX(TradingDay) end_date,COUNT(*) num
                FROM
                (   
                    SELECT  
                    TradingDay 
                    ,YEARWEEK(TradingDay,1) year_week
                    FROM jydb.MF_FundNetValueRe mf
                    INNER JOIN 
                    (SELECT TradingDate FROM jydb.QT_TradingDayNew WHERE IfTradingDay = 1 AND SecuMarket = 83) qt
                    ON mf.TradingDay=qt.TradingDate
                    WHERE InnerCode = {innercode}
                    AND TradingDay>='{start_date}'
                    AND TradingDay<='{end_date}'
                )a
                GROUP BY year_week
            )t2
            ON t1.year_week = t2.year_week
            WHERE t1.num-t2.num > 1
    '''
    fund_not_complete = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    fund_weekly_return['valid'] = np.where(fund_weekly_return['year_week'].isin(fund_not_complete['year_week']), 0, 1)
    fund_weekly_return = fund_weekly_return.drop('year_week', axis=1)
    return fund_weekly_return


def calculate_annual_return_daily(asset_return, year):
    if year != 0:
        annual_return = (1 + calculate_interval_return(asset_return)) ** (1 / year) - 1
    else:
        annual_return = np.nan
    return annual_return

def get_interest_weekly_return():

    query = """
    SELECT InfoPublDate as end_date,AdjustDate,TimeDeposit1Y,POWER((1+TimeDeposit1Y),1/52)-1 AS weeklyrate, TimeDeposit1Y/12 AS weeklyrate_s
    FROM jydb.Bond_RMBInterestRate
    ORDER BY InfoPublDate
    """

    # query = """
    # SELECT InfoPublDate as end_date,0.000288461538461538 AS weeklyrate
    # FROM jydb.Bond_RMBInterestRate
    # ORDER BY InfoPublDate
    # """

    interest_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return interest_weekly_return

# def get_fund_return_daily(fund_code, start, end):
#     try:
#         query = """
#         SELECT secucode, end_date, complexnv, complex_log_return fund_return
#         FROM mf_return
#         WHERE secucode = '%s'
#         and end_date >= '%s'
#         and end_date <= '%s'
#         """ % (fund_code, start, end)
#         complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         complexnv = complexnv.sort_values(by='end_date')
#         return complexnv
#     finally:
#         pass

def get_fund_return_daily(innercode, start, end):
    try:
        query = """
                 SELECT 
                 InnerCode
                ,end_date
                ,complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY InnerCode  ORDER BY end_date) -1,9) AS fund_return_simple
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY InnerCode ORDER BY end_date)),9)  AS fund_return
                FROM
            (   
                SELECT InnerCode 
                ,TradingDay end_date
                ,UnitNVRestored AS complexnv
                FROM jydb.MF_FundNetValueRe
                WHERE InnerCode = {innercode}
                AND TradingDay>='{start}'
                AND TradingDay<='{end}'
                ORDER BY InnerCode,TradingDay
            )a 
        
        
        """.format(innercode=innercode, start=start, end=end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass

def get_index_price_from_daily_quote_org(index_code, start_date, end_date):
    query = """
    SELECT TradingDay end_date,ClosePrice close
    FROM jydb.QT_CSIIndexQuote
    WHERE IndexCode = {index_code}
    AND TradingDay >= '{start_date}'
    AND TradingDay <= '{end_date}'
    order by TradingDay asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period

def get_index_price_date(date):
    query = """
        SELECT 
		 LAST_DAY(TradingDay) end_date
		 ,TradingDay
		 ,YEAR(TradingDay) year_t
		 ,MONTH(TradingDay) month_t
		 ,ClosePrice ClosePriceNew
		 FROM jydb.QT_CSIIndexQuote
		 WHERE IndexCode = 9829 
		 AND TradingDay = (SELECT MAX(TradingDay) FROM jydb.QT_CSIIndexQuote WHERE IndexCode = 9829 AND TradingDay<='{date}')
        """.format(date=date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period

def get_index_price_from_csi_new(index_code, start_date, end_date):
    query = """
    	SELECT end_date,TradingDay, year_t,month_t,ClosePrice
        FROM
        (  
             SELECT 
             LAST_DAY(TradingDay) end_date
             ,TradingDay
             ,YEAR(TradingDay) year_t
             ,MONTH(TradingDay) month_t
             ,ClosePrice 
             ,row_number() OVER (PARTITION BY YEAR(TradingDay),MONTH(TradingDay)  ORDER BY TradingDay DESC) num
             FROM jydb.QT_CSIIndexQuote
             WHERE IndexCode = {index_code}
             AND TradingDay >= '{start_date}'
             AND TradingDay <= '{end_date}'
             ORDER BY TradingDay 
        )a 
        WHERE num = 1
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period
def get_index_price_from_csi(index_code, start_date, end_date):
    query = """
    SELECT IndexCode index_code, TradingDay end_date,ClosePrice close
    FROM jydb.QT_CSIIndexQuote
    WHERE IndexCode = {index_code}
    AND TradingDay >= '{start_date}'
    AND TradingDay <= '{end_date}'
    order by TradingDay asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period

def get_index_price_from_bond(index_code, start_date, end_date):
    query = """
    SELECT InnerCode index_code,TradingDay end_date,IndexClosePrice close
    FROM jydb.Bond_ChinaBondIndexQuote
    WHERE InnerCode = {index_code}
    AND TradingDay >= '{start_date}'
    AND TradingDay <= '{end_date}'
    order by TradingDay asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def get_trading_days_all(end_date):
    # 交易日
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{end_date}'
              order by TradingDate
    '''
    df_trading_days = pd.read_sql(sql, DbUtil.get_conn('jydb'))
    logger.info(f'df_trading_days: {len(df_trading_days)}')
    return df_trading_days


def calculate_fund_indicators_single(baseDate=dt.datetime.today()):

    # 年化特雷诺   (普通股票基金、灵活配置混合基金、偏股混合基金)开放式主动投资股票基金、混合基金 当值为负时，不进行排名 大
    # 年化詹森     (普通股票基金、灵活配置混合基金、偏股混合基金)开放式主动投资股票基金、混合基金 大
    # 卡玛比率     开放式主动投资股票基金、混合基金、主动投资债券基金、普通FOF、设立或转型满5年的养老FOF基金 当值为负时，不进行排名 大
    # 年化波动率   开放式主动投资股票基金、混合基金、主动投资债券基金、普通FOF、设立或转型满5年的养老FOF基金 小
    # 年化下行风险 开放式主动投资股票基金、混合基金、主动投资债券基金、普通FOF、设立或转型满5年的养老FOF基金 小

    # 指标
    indicators_list = ['calmar', 'volatility', 'down_std', 'treynor',  'jensens']
    table_dict = {'calmar': ["SHZQ_Indicator_Calmar_Rank_BasicInfo", "SHZQ_Indicator_Calmar_Rank"],
                  'volatility': ["SHZQ_Indicator_Volatility_Rank_BasicInfo", "SHZQ_Indicator_Volatility_Rank"],
                  'down_std': ["SHZQ_Indicator_DownStd_Rank_BasicInfo", "SHZQ_Indicator_DownStd_Rank"],
                  'treynor': ["SHZQ_Indicator_Treynor_Rank_BasicInfo", "SHZQ_Indicator_Treynor_Rank"],
                  'jensens': ["SHZQ_Indicator_Jensens_Rank_BasicInfo", "SHZQ_Indicator_Jensens_Rank"]}

    # 数据加载区间 today调整为上个月最后一天
    today = pd.to_datetime(baseDate).replace(day=1) - dt.timedelta(days=1)
    sdate = '1990-01-01'
    edate = str(today)[:10]

    df_trading_days = get_trading_days_all(edate)

    # 获取基金池时间
    equity_benchmark = 18069  # 中证全指全收益 不是'000985'
    equity_index_price = get_index_price_from_daily_quote_org(equity_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = get_index_weekly_returns(equity_b_mark)
    equity_b_mark = equity_b_mark.rename(columns={'weekly_return_log': 'index_return','weekly_return': 'index_return_simple'})

    # 中国人民银行一年前定存计算
    interest_weekly_return = get_interest_weekly_return()
    interest_weekly_return = interest_weekly_return[["end_date","weeklyrate"]]

    #近一年、两年、……、N年、自然年度,计算到截止1990
    date_dict = get_date_dict(baseDate)


    year_ny_6m_ori = today - relativedelta(years=1, months=6)
    start_date = (year_ny_6m_ori.replace(day=1) + relativedelta(months=1)) - dt.timedelta(days=1)  #'2022-06-30'

    end_date = edate#'2023-12-31'

    baseInfo = getBaseInfo(start_date, end_date)
    baseInfo["EndDate"] = edate
    #fund_all = fund_pool_rank_priv(edate)
    fund_all = baseInfo.copy()
    fund_all = fund_all[fund_all['IfRank'] == 1]

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['SecuCode'].tolist()
    fund_innercodes = fund_all['InnerCode'].tolist()
    first_class_types = fund_all['FundTypeLevel1'].tolist()
    second_class_types = fund_all['FundTypeLevel2'].tolist()
    third_class_types = fund_all['FundType'].tolist()
    start_dates = fund_all['EstablishDate'].tolist()

    def calFundIndicators(i):
        # for i in np.arange(len(fund_all)):
        #logger.info(i)
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        second_class_type = second_class_types[i]
        third_class_type = third_class_types[i]
        start_date = start_dates[i]

        if i % 1000 == 0:
            logger.info(i)
            logger.info('%s is cal' % str(secucode))

        #logger.info('%s is cal' % str(secucode))

        fund_ret = get_fund_weekly_return(secucode,innercode, sdate, edate)
        # 20251024 周收益率截止日期改为周日
        fund_ret['EndDate'] = fund_ret['EndDate'] + pd.to_timedelta(6 - fund_ret['EndDate'].dt.dayofweek, unit='d')
        fund_ret_daily = get_fund_return_daily(innercode, sdate, edate)  # 获取基金在起始日期和截止日期之间的日收益率

        isType1 = False
        isType2 = False

        if third_class_type in ["普通股票基金", "灵活配置混合基金", "偏股混合基金"]:
            #(普通股票基金、灵活配置混合基金、偏股混合基金)开放式主动投资股票基金、混合基金
            isType1 = True

        # where t4.FundTypeName in ('主动投资股票基金','主动投资债券基金','普通FOF','养老目标日期FOF','养老目标风险FOF') or t5.FundTypeName = '混合基金'
        if first_class_type in ["混合基金"]:
            isType2 = True
        if second_class_type in ["主动投资股票基金", "主动投资债券基金", "普通FOF"]:
            isType2 = True
        if second_class_type in ["养老目标日期FOF", "养老目标风险FOF"] and start_date <= today - relativedelta(years=5):
            isType2 = True

        if len(fund_ret) <= 1:
            # continue
            return

        fund_ret = fund_ret[["EndDate", "year", "week", "fund_weekly_return", 'fund_return_simple', 'valid']].rename(
            columns={'EndDate': 'end_date', 'fund_weekly_return': 'fund_return'})

        ## 指标计算
        try:
            indicators = cal_all_indicators_single(edate, fund_ret,fund_ret_daily, df_trading_days, equity_b_mark, interest_weekly_return, date_dict, start_date, isType1, isType2)
            indicators['SecuCode'] = secucode
            tmp = indicators[['SecuCode', 'end_date'] + indicators_list + ['period', 'period_start']]
            # out.append(tmp)
            return tmp
        except Exception as e:
            print(e)
            return
            # continue

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 3)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    if len(temp) == 0:
        return {'if_success': 'no data'}
    out = pd.concat([df for df in temp])
    # out = pd.concat(out)

    fund_period_list = list()
    #近2年后数据替换
    for year, date_list in date_dict.items():
        logger.info("year:"+str(year))

        start = date_list[2]
        end = date_list[0]
        baseInfoPeriod = getBaseInfo(start, end)
        if len(baseInfo) < 0:
            continue
        fund_period = baseInfoPeriod[baseInfoPeriod['IfRank'] == 1]
        fund_period["period"] = year
        fund_period = fund_period[["SecuCode", "period"]]
        fund_period_list.append(fund_period)

    fund_periods = pd.concat([df for df in fund_period_list])
    out = out.merge(fund_periods,on=['SecuCode', 'period'], how='inner')


    out = out.drop_duplicates(subset=['SecuCode', 'period'])
    fund_info = fund_all[['SecuCode']]
    fund_indicators = fund_info.merge(out, on='SecuCode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)

    # 中间结果保存到临时表
    #saveDataSingle(fund_indicators)

    #当calmar和treynor值为负时，不进行排名，不同统计周期有区别，异常值

    #fund_calmar =fund_indicators[fund_indicators['calmar'] < 0]
    #fund_calmar['period'] = fund_calmar['period'].astype(str)
    #abnormal_calmar = fund_calmar.groupby('SecuCode')['period'].apply(lambda x : ','.join(x))

    #baseInfo=baseInfo.merge(abnormal_calmar, on="SecuCode",how = "left")
    #baseInfo.rename(columns={"period":"abnormal_calmar_period"}, inplace=True)


    #fund_treynor =fund_indicators[fund_indicators['treynor'] < 0]
    #fund_treynor['period'] = fund_treynor['period'].astype(str)
    #abnormal_treynor = fund_treynor.groupby('SecuCode')['period'].apply(lambda x : ','.join(x))

    #baseInfo = baseInfo.merge(abnormal_treynor, on="SecuCode", how="left")
    #baseInfo.rename(columns={"period": "abnormal_treynor_period"}, inplace=True)


    #将负值设为null，计算时不进行排名
    #fund_indicators.loc[fund_indicators['calmar'] < 0, 'calmar'] = np.nan
    #fund_indicators.loc[fund_indicators['treynor'] < 0, 'treynor'] = np.nan


    for i in indicators_list:
        logger.info("开始计算指标："+i)
        ret = calculate_indicator_ranking_single(i, fund_all, fund_indicators)  # 计算指标排名


        ret = ret[["end_date","InnerCode","SecuCode","period","IndicatorValue","Rank","RankPercent","FundType"]]
        ret.rename(columns={"end_date": "EndDate","period": "Period"}, inplace=True)

        #1、基金单一指标排名中所有二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据；
        # 定义需要排除的养老类型
        exclude_types = ["养老目标日期FOF", "养老目标风险FOF"]

        # 组合两个条件进行筛选
        ret = ret[
            (ret['Period'] >= 5) | (~ret['FundType'].str.contains('|'.join(exclude_types)))
            ]

        out_o = ret.astype('object')

        DbHandleUtil.save(table_dict[i][1], out_o, 'jywinnet', False,ext_sql="""delete from {table} where EndDate = '{date}'""".format(table=table_dict[i][1],date=edate))
        DbHandleUtil.save(table_dict[i][0], baseInfo, 'jywinnet', False,ext_sql="""delete from {table} where EndDate = '{date}'""".format(table=table_dict[i][0],date=edate))

    return {'if_success': 'success'}


def calculate_fund_indicators_single_down_beta(baseDate=dt.datetime.today()):

    # 指标
    indicators_list = ['down_beta']
    table_dict = ["SHZQ_Indicator_DownBeta_Rank_BasicInfo", "SHZQ_Indicator_DownBeta_Rank_Detail"]

    # 数据加载区间 today调整为上个月最后一天
    today = pd.to_datetime(baseDate).replace(day=1) - dt.timedelta(days=1)
    sdate = '1990-01-01'
    edate = str(today)[:10]

    # 获取基金池时间
    equity_benchmark = 9829 #"H00300"  # 沪深300全收益指数
    equity_index_price = get_index_price_from_csi(equity_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_log_return'})
    equity_b_mark = get_index_monthly_returns(equity_b_mark)
    equity_b_mark['end_date'] = equity_b_mark['end_date'].apply(lambda x: x.replace(day=1) + pd.offsets.MonthEnd())
    #equity_b_mark['end_date'] = equity_b_mark['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    equity_b_mark = equity_b_mark.rename(columns={'monthly_return': 'index_return'})

    #中债总指数
    bond_benchmark = 2968  # "CBA00301"  # 中债-总指数
    bond_index_price = get_index_price_from_bond(bond_benchmark, sdate, edate)
    bond_b_mark = get_index_return(bond_index_price)
    bond_b_mark = bond_b_mark.rename(columns={'log_return': 'index_log_return'})
    bond_b_mark = get_index_monthly_returns(bond_b_mark)
    bond_b_mark['end_date'] = bond_b_mark['end_date'].apply(lambda x: x.replace(day=1) + pd.offsets.MonthEnd())
    #bond_b_mark['end_date'] = bond_b_mark['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    bond_b_mark = bond_b_mark.rename(columns={'monthly_return': 'index_return'})

    # 中国人民银行一年前定存计算
    interest_weekly_return = get_interest_weekly_return()
    interest_weekly_return = interest_weekly_return[["end_date","weeklyrate_s"]]

    #近一年、两年、……、N年、自然年度,计算到截止1990
    #date_dict = get_date_dict(baseDate)
    date_dict = {}
    for i in [3]: #[3, 5]
        year_ny = (today - relativedelta(years=i)).replace(day=1) + relativedelta(months=1) - dt.timedelta(days=1)

        year_ny_6m_ori = today - relativedelta(years=i, months=5) #调整为5放开

        start_date = (year_ny_6m_ori.replace(day=1) + relativedelta(months=1)) - dt.timedelta(days=1)  #'2022-06-30'

        date_dict[i] = [today, year_ny, start_date]

    year_ny_6m_ori = today - relativedelta(years=3, months=5)
    start_date = (year_ny_6m_ori.replace(day=1)) - dt.timedelta(days=1)  # '2022-06-30'

    end_date = edate#'2023-12-31'

    baseInfo = getBaseInfoDownBeta(start_date, end_date)


    baseInfo["EndDate"] = edate

    #fund_all = fund_pool_rank_priv(edate)
    fund_all = baseInfo.copy()

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['SecuCode'].tolist()
    fund_innercodes = fund_all['InnerCode'].tolist()
    first_class_types = fund_all['FundTypeLevel1'].tolist()
    second_class_types = fund_all['FundTypeLevel2'].tolist()
    third_class_types = fund_all['FundType'].tolist()
    start_dates = fund_all['EstablishDate'].tolist()

    def calFundIndicators(i):
        # for i in np.arange(len(fund_all)):

        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        second_class_type = second_class_types[i]
        third_class_type = third_class_types[i]
        start_date = start_dates[i]

        if i % 1000 == 0:
            logger.info(i)
            logger.info('%s is cal' % str(secucode))

        if second_class_type == '主动投资债券基金' or third_class_type =='偏债混合基金':
            b_mark = bond_b_mark
            fund_ret = get_fund_monthly_return(innercode, sdate, edate)
        else:
            b_mark = equity_b_mark
            fund_ret = get_fund_monthly_return_equity(innercode, sdate, edate)
            fund_ret_diff = fund_ret.loc[(fund_ret['end_date_orig'] < fund_ret['TradingDay']) & (fund_ret['monthly_return'].notna())]
            if len(fund_ret_diff)>0:
                date_re = fund_ret_diff['end_date_orig'].tolist()
                equity_benchmark = 9829  # "H00300"  # 沪深300全收益指数
                equity_index_price = get_index_price_from_csi_new(equity_benchmark, sdate, edate)
                date_replace = []
                for date in date_re:
                    df = get_index_price_date(date)
                    date_replace.append(df)
                date_sp = pd.concat([df for df in date_replace])
                #替换
                merged_df = pd.merge(equity_index_price, date_sp[['year_t','month_t','ClosePriceNew']], on=['year_t','month_t'], how='left')
                merged_df["Close"] = merged_df['ClosePriceNew'].fillna(merged_df['ClosePrice'])
                merged_df['index_return'] = merged_df['Close'] / merged_df['Close'].shift(1)-1
                b_mark = merged_df
            else:
                b_mark = equity_b_mark

        b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
        fund_ret['end_date'] = fund_ret['end_date'].apply(lambda x: pd.to_datetime(x))



        if len(fund_ret) <= 1:
            # continue
            return

        #if second_class_type == '主动投资债券基金' or third_class_type =='偏债混合基金':
        #    b_mark = bond_b_mark
        #else :
        #    b_mark = equity_b_mark

        fund_ret = fund_ret[["end_date", "monthly_return"]].rename(columns={'monthly_return': 'fund_return'})


        ## 指标计算
        try:
            indicators = cal_all_indicators_single_down_beta(fund_ret, b_mark, interest_weekly_return, date_dict, start_date)
            indicators['SecuCode'] = secucode
            tmp = indicators[['SecuCode', 'end_date'] + indicators_list + ['period', 'period_start','start_date']]
            # out.append(tmp)
            return tmp
        except Exception as e:
            print(e)
            return
            # continue

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 3)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    if len(temp) == 0:
        return {'if_success': 'no data'}
    out = pd.concat([df for df in temp])
    out = out.rename(columns={'end_date': 'EndDate', 'down_beta': 'IndicatorValue',
                              'period': 'Period', 'period_start': 'PeriodStart',  'start_date': 'StartDate'})

    DbHandleUtil.save(table_dict[1], out, 'jywinnet', False, ext_sql="""delete from {table} where EndDate = '{date}'""".format(table=table_dict[1],date=edate))
    DbHandleUtil.save(table_dict[0], baseInfo, 'jywinnet', False, ext_sql="""delete from {table} where EndDate = '{date}'""".format(table=table_dict[0],date=edate))

    return {'if_success': 'success'}

def calculate_fund_indicators_single_down_beta_rank(baseDate=dt.datetime.today()):
    # 数据加载区间 today调整为上个月最后一天
    today = pd.to_datetime(baseDate).replace(day=1) - dt.timedelta(days=1)

    date_dict = {}
    for i in [3, 5]:
        year_ny_ori = today - relativedelta(years=i) + relativedelta(months=1)

        year_ny = (year_ny_ori.replace(day=1) + relativedelta(months=1)) - dt.timedelta(days=1)

        date_dict[i] = [today, year_ny]

    ret = []
    for i, date_list in date_dict.items():

        #start_date = date_list[1]
        #end_date = date_list[0]

        start_date = date_dict[i][1]
        end_date = date_dict[i][0]
        #三年期和五年前这里都计算最近36平均值 date_dict
        baseInfo = getDownBetaInfo(end_date)

        downBetaRank = getDownBetaRank(start_date,end_date,3)

        result = pd.merge(downBetaRank, baseInfo, on=['SecuCode'], how='inner')

        result['Period'] = i

        result['Rank'] = result.groupby(['EndDate', 'FundType'])['IndicatorValue'].rank(method='min', ascending=True)
        result['count'] = result.groupby(['EndDate', 'FundType'])['SecuCode'].transform('count')
        result['Rank'] = result['Rank'].round().astype('Int64')
        result['count'] = result['count'].round().astype('Int64')

        result['RankPercent'] = result['Rank'] / result['count']
        result['Rank'] = result['Rank'].astype('str') + "/" + result['count'].astype('str')

        result.drop('count', axis=1, inplace=True)

        ret.append(result)
    out = pd.concat([df for df in ret])
    out_o = out.astype('object')
    DbHandleUtil.save('SHZQ_Indicator_DownBeta_Rank', out_o, 'jywinnet', False)
    return {'if_success': 'success'}

def getDownBetaInfo(end_date):
    query = """
                SELECT EndDate,InnerCode,SecuCode,FundType FROM jywinnet.SHZQ_Indicator_DownBeta_Rank_BasicInfo 
                WHERE EndDate = '{end_date}' 
                -- AND SecuCode IN ('001644','001917','519606','001043')
            """.format(end_date=end_date)
    res = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    res['EndDate'] = res['EndDate'].apply(lambda x: pd.to_datetime(x) )
    return res

def getDownBetaRank(start_date,end_date,period=3):

    query = """
                    SELECT SecuCode,EndDate,IndicatorValue FROM jywinnet.SHZQ_Indicator_DownBeta_Rank_Detail 
                    WHERE EndDate <= '{end_date}' 
                    AND EndDate>= '{start_date}' 
                    AND Period = {period}
                    -- AND SecuCode IN ('000082','009062')
                    ORDER BY SecuCode,EndDate DESC
                """.format(start_date=start_date,end_date=end_date,period=period)
    fund_value = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    fund_value['EndDate'] = fund_value['EndDate'].apply(lambda x: pd.to_datetime(x) )

    query1 = """
                    SELECT DISTINCT SecuCode FROM jywinnet.SHZQ_Indicator_DownBeta_Rank_Detail
                    WHERE EndDate = '{end_date}'
                    AND Period = {period}
                    AND IndicatorValue is not null
                    -- AND SecuCode IN ('000082','009062')
                """.format(end_date=end_date,period=period)
    fund_secucode = pd.read_sql(query1, DbUtil.get_conn('jywinnet'))
    fund_secucode['key'] = 0

    #date_list= {'EndDate':  pd.date_range('2021-05-31','2024-04-30',freq = 'M')}
    date_list = {'EndDate': pd.date_range(start_date, end_date, freq='M')}

    df_date = pd.DataFrame(date_list)
    df_date['key'] = 0
    #df2 = pd.DataFrame({'innercode': ['11', '12', '13', '14']})
    #df2['key'] = 0

    fund_all_date = pd.merge(fund_secucode,df_date, how='outer', on='key')
    fund_all_date = fund_all_date.sort_values(by=['SecuCode', 'EndDate'], ascending=[True,False]).reset_index(drop=True)

    fund_all = pd.merge(fund_all_date[['SecuCode', 'EndDate']],fund_value, how='left', on=['EndDate','SecuCode'])

    fund_all["IndicatorValue"] = fund_all.groupby("SecuCode")['IndicatorValue'].transform(
        lambda x: x.fillna(method='ffill'))

    group_mean_values= fund_all.groupby('SecuCode')['IndicatorValue'].mean().reset_index()

    #group_mean_values['Rank'] = group_mean_values['IndicatorValue'].rank(method='min', ascending=True)

    return group_mean_values


def saveData(out,edate):
    out['update_time'] = dt.datetime.now()
    del_sql = """delete from save_fund_indicators where end_date = '{end_date}'""".format(end_date=edate)

    if not out.empty:
        DbHandleUtil.save('save_fund_indicators', out, 'priv_fund',False,ext_sql=del_sql)

    logger.info("save_fund_indicators保存成功")

def saveDataSingle(out):
    out['update_time'] = dt.datetime.now()

    engine = DbUtil.get_engine('tmp')
    out.to_sql('save_fund_indicators_single', engine, if_exists='append', index=False)
    logger.info('save_fund_indicators_single new_data write done')

def readData(end_date):
    query = """
            select * from save_fund_indicators where end_date = '{end_date}'
            """.format(end_date=end_date)
    out = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return out
def filter_extreme(series):
    r_outliers = series > 1000
    l_outliers = series < -1000
    series[r_outliers] = np.nan
    series[l_outliers] = np.nan

    return series

# 指标集合去极值
def no_extreme(df, col):
    tmp = df.copy()
    for i in col:
        tmp.loc[:, i] = filter_extreme(tmp.loc[:, i])
    return tmp

def find_first_day(day):
    year_start = pd.to_datetime(day[:4] + '-' + '01-01')
    return year_start

def find_week_first_day(day):
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return res
def calculate_indicator_ranking_single(indicator, fund_all, fund_indicators):
    ranking_periods = list(range(1, 30))
    col = ['SecuCode', 'end_date', 'period', 'period_start']
    col.append(indicator)
    tmp = fund_indicators[col]
    #tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['SecuCode','InnerCode', 'FundType']].merge(tmp, on='SecuCode')
    ret = list()


    for idx, group_ in tmp.groupby(['FundType', 'period']):

        if indicator in ['calmar', 'treynor']:
            temp = group_.copy()
            temp_rank = temp[temp[indicator] >= 0]
            temp_no_rank = temp[temp[indicator] < 0]
        else:
            temp_rank = group_.copy()

        #indicators_list = ['calmar', 'volatility', 'down_std', 'treynor',  'jensens']
        if indicator not in ['volatility', 'non_volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                             'down_std', 'ex_down_std', 'tracking_error']:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=False)
        else:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=True)
        temp_rank['count'] = len(temp_rank.dropna())
        temp_rank = temp_rank.dropna()

        if indicator in ['calmar', 'treynor']:
            temp_no_rank['rank'] = np.nan
            temp_no_rank['count'] = np.nan
            temp_all = temp_rank.append(temp_no_rank)
            ret.append(temp_all)
        else:
            ret.append(temp_rank)



    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result['count'] = result['count'].round().astype('Int64')

    result['Rank'] = result['rank'].astype('str')+"/"+result['count'].astype('str')
    result['RankPercent'] = result['rank'] / result['count']

    # 参与排名的样本小于10只的类型不进行排名，不同统计周期有区别
    result.loc[(result['count'] < 10) | (result['count'].isna()), 'Rank'] = np.nan
    result.loc[(result['count'] < 10) | (result['count'].isna()), 'RankPercent'] = np.nan



    result.rename(columns={indicator: "IndicatorValue"}, inplace=True)


    return result


def get_tradingday(start, day_num):

    query = """
    SELECT TradingDate date
    FROM jydb.QT_TradingDayNew
         WHERE TradingDate >= '%s'
         AND IfTradingDay = 1
         AND SecuMarket = 83
         ORDER BY TradingDate 
         limit %s  
    """ % (start, day_num)

    pre_tradingday = pd.read_sql(query, DbUtil.get_conn("jydb"))
    if pre_tradingday.empty:
        return None
    tradingday = pre_tradingday.date.tolist()
    tradingday = [str(date)[:10] for date in tradingday]

    return tradingday



def calculate_fund_indicators_single_month():

    #月初第一天
    start = dt.datetime.today().replace(day=1) #- dt.timedelta(days=1)
    #查询交易表当月的前五个交易日
    start = str(start)[:10]
    tradingday = get_tradingday(start, 5)

    Runday = str(dt.datetime.today())[:10]


    if Runday in tradingday:

        logger.info("现在重跑：" + str(Runday))

        # 单一指标-5个除下行beta
        calculate_fund_indicators_single(Runday)
        # 单一指标-下行beta
        calculate_fund_indicators_single_down_beta(Runday)
        calculate_fund_indicators_single_down_beta_rank(Runday)
    else:
        logger.info("不在重跑时间段（每个月前五个交易日）：" + str(Runday))


if __name__ == '__main__':
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    arguments = sys.argv
    status = '0'

    if len(arguments) > 1:
        status = arguments[1]

    if status == '1':
        for date1 in ['2025-01-03', '2025-02-03', '2025-03-03', '2025-04-03', '2025-05-03', '2025-06-03', '2025-07-03', '2025-08-03', '2025-09-03']:
            calculate_fund_indicators_single(date1)

    if status == '2':
        year = 2025
        while True:
            year = year - 1
            print(year)
            if year < 1990:
                break
            edate = str(year) + '-01-20'
            print(edate)
            calculate_fund_indicators_single(edate)

    if status == '0':
        calculate_fund_indicators_single_month()


    #补数据
    #    1992 1996 2000 2004 2008 2012 2016 2020 2024
    #三年 1995 1999 2003 2007 2011 2015 2019 2023 2027
    #五年 1997 2001 2005 2009 2013 2017 2021 2025 2029
    #for year in ['1995','1997','1999','2001','2003','2005','2007','2009','2011','2013','2015','2017','2019','2021']:

    #for year in ['2019', '2021']:
    #    calculate_fund_indicators_single_down_beta(year+"-03-03")
    #for year in ['2021-11-11','2021-12-11','2022-01-11','2022-04-11','2022-07-11','2022-08-11','2023-01-11']:
    #calculate_fund_indicators_single_down_beta('2022-11-11')
    #calculate_fund_indicators_single_down_beta_rank("2024-08-03")

    # start_date = "2018-09-03"
    # # #start_date = "2020-12-03"
    # orgin_date = "2018-10-01"
    # for i in range(1000):
    #    date = datetime.strptime(start_date, '%Y-%m-%d')
    #    new_date = date - relativedelta(months= i)
    #    if new_date <= pd.to_datetime(orgin_date):
    #        break
    #    print("开始："+new_date.strftime('%Y-%m-%d'))
    #    calculate_fund_indicators_single_down_beta(new_date.strftime('%Y-%m-%d'))
    #    #calculate_fund_indicators_single_down_beta_rank(new_date.strftime('%Y-%m-%d'))



    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")


