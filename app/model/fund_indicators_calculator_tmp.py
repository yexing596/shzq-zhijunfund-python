# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
# 200624版本-叠加周频净值发布
@author: Administrator
"""
import datetime as dt

import pandas as pd
from dateutil.relativedelta import relativedelta
from dateutil import parser
from functools import reduce
from scipy import stats
from sqlalchemy import create_engine

from app.model.basic_func import *
from app.model.indicator_calculator_new import *

from app.repository.fund_information import *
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

def get_fund_benchmark_daily_return_by_date(secucode, start , end):
    try:
        query = """
        SELECT sc.SecuCode as index_code, mf.EndDate end_date, log(mf.DailyBenchGR/100+1) index_log_return
        FROM MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode =sc.InnerCode
        WHERE sc.SecuCode = '{}'
        and mf.EndDate >='{}' and mf.EndDate <='{}'
        ORDER BY mf.EndDate
        """ .format(secucode, start, end)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_benchmark_return = fund_benchmark_return.dropna()
        return fund_benchmark_return
    finally:
        pass

def get_indexFund_benchmark_daily_return_by_date(secucode, start , end):
    try:
        query = """
        SELECT c.SecuCode AS index_code, b.TradingDay end_date, LOG(b.ValueDailyGrowthRate/100+1) index_log_return
        FROM
        (
        SELECT InnerCode, TracedIndexCode FROM jydb.`MF_InvestTargetCriterion` WHERE InvestTarget=7 AND ExecuteDate <= "2024-12-31" AND (CancelDate>="2024-12-31" OR CancelDate IS NULL) GROUP BY InnerCode, TracedIndexCode 
        )a
        INNER JOIN
        (
        SELECT IndexCode,TradingDay,ValueDailyGrowthRate FROM jydb.MF_IndexReturnHis
        )b
        ON a.TracedIndexCode =b.IndexCode
        INNER JOIN jywinnet.`SHZQ_TB_FundSample` c
        ON a.InnerCode = c.InnerCode
        WHERE  c.SecuCode = '{}' 
        AND b.TradingDay >='{}' AND b.TradingDay <='{}'
        ORDER BY b.TradingDay
        """ .format(secucode, start, end)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_benchmark_return = fund_benchmark_return.dropna()
        return fund_benchmark_return
    finally:
        pass

# 累计收益率
def calculate_interval_return(asset_return):
    '''
    :param r: 收益率序列
    :return: 累计收益
    '''
    interval_return = (np.exp(asset_return.cumsum()) - 1).iloc[-1]
    return interval_return


# def calculate_annual_return(asset_return, day_num):
#     if day_num != 0:
#         annual_return = (1 + calculate_interval_return(asset_return)) ** (1 / (day_num / 250)) - 1
#     else:
#         annual_return = np.nan
#     return annual_return

# def calculate_annual_return_new(before_nv,end_nv, day_num):
#     if day_num != 0:
#         annual_return = (end_nv / before_nv) ** (1 / (day_num / 250)) - 1
#     else:
#         annual_return = np.nan
#     return annual_return

def cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                       this_week_first_day, start_date, if_convert, fund_ret_mf=None):
    res = list()

    for p in periods:

        s_time = lastday - relativedelta(years=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()


        if not if_convert:
            before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
            if not pd.isnull(before_s):
                before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
            else:
                before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]
            # end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            try:
                end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            except Exception as e:
                logger.info("计算指标发现异常:" + fund_ret.secucode.tolist()[-1])
                logger.info("计算指标发现异常：" + str(e))
                return


        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        #day_num = len(fund_benchmark)
        day_num = (e - s).days + 1

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if start_date <= s_time:
            #asset_return = fund_benchmark['fund_return']
            #index_return = fund_benchmark['index_return']

            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            annual_return = calculate_annual_return(asset_return_log, day_num)
            index_annual_return = calculate_annual_return(index_return_log, day_num)

            #tracking_error = calculate_tracking_error(asset_return, index_return, freq='daily')
            #information_ratio_ = (annual_return_ - index_annual_return_) / tracking_error

            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='daily')

            information_ratio = calculate_annualized_information_ratio(asset_return, index_return, freq='daily')


            ret.append(day_11)
            ret.append(annual_return)
            ret.append(index_annual_return)
            ret.append(tracking_error)
            ret.append(information_ratio)
            ret.append(p)
            ret.append(s_time)


            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'annual_return','index_annual_return', 'tracking_error', 'information_ratio', 'period','period_start']
    return result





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

def fund_pool_rank_new():
    try:
        query = """
                select SecuCode secucode, InnerCode innercode, FundTypeName1 first_class_type,FundTypeName2 second_class_type, 
                FundTypeName3 third_class_type, EstablishmentDate start_date
                from jywinnet.SHZQ_TB_FundSample 
                where EstablishmentDate <= "2022-01-01" and CreateTime>'2025-01-01'
                and FundTypeName3 <> '货币市场基金'  -- and FundTypeName3  like '%指数%'
                -- and SecuCode = "007124"
                -- and SecuCode in ("011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
                -- and SecuCode in ("018687","011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
                """


        # query = """
        # select fi.SecuCode secucode, fi.InnerCode innercode, ft.first_class_type, ft.second_class_type,
        # ft.third_class_type, ft.first_class_code, ft.second_class_code, ft.third_class_code, fi.StartDate start_date
        # from fund_information fi
        # join fund_type_orig ft
        # on fi.SecuCode = ft.secucode
        # where fi.ListedState in (1, 9)
        # and fi.StartDate < '%s'
        # -- and fi.SecuCode in ("011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        # -- and fi.SecuCode in ("018687","011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        # """ % sday
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return fund_info_data
    finally:
        pass

def get_fund_return_by_period_new(fund_code, start, end):
    try:
        query = """
        SELECT 
        b.SecuCode secucode
        , a.TradingDay end_date
        , a.UnitNVRestored complexnv
        , LOG(1 + a.NVRDailyGrowthRate / 100)  fund_return 
        FROM jydb.MF_FundNetValueRe a
        LEFT JOIN zhijunfund.fund_information b
        ON a.InnerCode =b.InnerCode
        WHERE b.SecuCode = '%s'
        AND a.NVRDailyGrowthRate IS NOT NULL
        AND a.TradingDay >= '%s' 
        AND a.TradingDay < '%s' 
        ORDER BY a.TradingDay 
        """ % (fund_code, start, end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def calculate_fund_indicators_by_date(baseDate):
    ### 定义变量
    # 指标
    # indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                    'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                    'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
    #                    'information_ratio',
    #                    'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                    'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
    indicators_list = ['annual_return', 'index_annual_return', 'tracking_error', 'information_ratio']
    # 获取基金池时间
    equity_benchmark = '000300'

    # 数据加载区间
    today = baseDate
    sdate = '2019-12-28'
    edate = str(today)[:10]

    periods = [3, 5]

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank_new()

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})



    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    fund_innercodes = fund_all['innercode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    start_dates = fund_all['start_date'].tolist()

    fund_all = fund_all.rename(columns={'third_class_type': 'fund_type'})
    # 获取转型数据
    hist_converts = get_all_hist_convert()
    hist_converts = hist_converts.sort_values(by=['innercode', 'start_date'])
    hist_converts = hist_converts.drop_duplicates(subset=['innercode'], keep='last')
    hist_converts = hist_converts.merge(fund_all[['secucode', 'innercode']], how='left')
    # hist_converts = hist_converts[~hist_converts['secucode'].isnull()]
    hist_converts = hist_converts.rename(columns={'start_date': 'change_date'})
    hist_converts = hist_converts[['secucode', 'change_date']].reset_index(level=0, drop=True)

    #def calFundIndicators(i):
    for i in np.arange(len(fund_all)):
        logger.info(i)
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        third_class_type = third_class_types[i]
        start_date = start_dates[i]
        fund_change = hist_converts[hist_converts['secucode'] == secucode]
        if not fund_change.empty:
            if_convert = True
        else:
            if_convert = False
        logger.info('%s is cal' % str(secucode))
        # fund_ret = get_fund_ret_by_fund(secucode)
        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            fund_ret = get_fund_return_by_period(secucode, start_date, dt.datetime.strptime(edate,"%Y-%m-%d")  + relativedelta(days=1))  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, dt.datetime.strptime(edate,"%Y-%m-%d") + relativedelta(days=1))
        if len(fund_ret) <= 1:
            continue
            #return


        #lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期

        lastday = datetime.strptime("2024-12-31", "%Y-%m-%d")
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        #fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        #if lastday < threshold_date:
        #    continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        
        if "指数" not in third_class_type:
            fund_benchmark_price = get_fund_benchmark_daily_return_by_date(secucode, start_date,lastday)
        else:
            fund_benchmark_price = get_indexFund_benchmark_daily_return_by_date(secucode, start_date,lastday)
            
        if len(fund_benchmark_price) >0:
            benchmark_b_mark = fund_benchmark_price.rename(columns={'index_log_return': 'index_return'})
            b_mark = benchmark_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        try:
            indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                            this_week_first_day, start_date, if_convert, fund_ret_mf=fund_ret_mf)
            indicators['secucode'] = secucode
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
            out.append(tmp)
            #return tmp
        except Exception as e:
            #return
            continue

    #with ThreadPoolExecutor(max_workers=min(cpu_count(), 2)) as executor:
    #    temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    #out = pd.concat([df for df in temp])
    out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    #fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']



    return fund_indicators


# 写入数据库
def insertData(tb, df):
    try:
        # 先删除记录
        #engine = create_engine('mysql+pymysql://zhijun:shzq-123@10.2.1.169:3306/test_ye?charset=utf8')
        engine = create_engine('mysql+pymysql://jjtygl:shzq-123@10.102.1.197:13306/tmp?charset=utf8')
        df.to_sql(tb, engine, if_exists='append', index=False,chunksize=10000)

    except Exception as e:
        print(e)
        #print("insertData" + tb + dic)
        input()

if __name__ == '__main__':
    # save_data()
    # print("V")
    #calculate_fund_indicator_hist_ranking()

    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    baseDate="2025-01-01"
    res = calculate_fund_indicators_by_date(baseDate)

    DbHandleUtil.save('fund_indicators', res, 'tmp',has_jsid=False)
    # 将DataFrame写入Excel文件
    #excel_file_path = r'D:\\结果.xlsx'  # 替换为你想要保存的Excel文件路径
    #res.to_excel(excel_file_path, index=False)

    #保存到数据库
    #insertData("fund_indicators", res)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")


