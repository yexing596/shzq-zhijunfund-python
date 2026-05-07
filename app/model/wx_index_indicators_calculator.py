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
from app.model.basic_func import *
#from app.model.indicator_calculator import *
from app.model.indicator_calculator_new import *
from app.model.fund_return_risk import get_risk_earnings, get_risk_earnings_new
from app.model.product_summary import get_ci_historical_nv_and_return, get_index_return_aligned_with_fund_date, \
    get_cumulative_nv_and_return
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

def get_ci_return_aligned_index_return(index_code, start_date, end_date, ci_unitnv_and_return, original_need=0):

    index_return = get_recommend_daily_quote(index_code, start_date, end_date)
    index_return.loc[0, 'log_return'] = 0

    if not index_return.empty:
        index_return_aligned_with_unitnv = get_index_return_aligned_with_fund_date(
            ci_unitnv_and_return, index_return)
        index_cumulative_nv_and_return_aligned_with_unitnv = get_cumulative_nv_and_return(
            index_return_aligned_with_unitnv, 'index')
        index_cumulative_return_aligned_with_unitnv = index_cumulative_nv_and_return_aligned_with_unitnv[
            ['EndDate', 'cumulative_return']].rename(columns={'cumulative_return': 'recommend_cumulative_return'})
    else:
        index_cumulative_return_aligned_with_unitnv = pd.DataFrame(columns=['EndDate', 'recommend_cumulative_return'])
    if original_need:
        return index_return
    return index_cumulative_return_aligned_with_unitnv

def get_index_recommend_performance(request_id, type, index_id, start_date, end_date):
    return_list = ['unitnv_return']
    cumreturn_list = ['unitnv_cumulative_return']
    index_code = index_id

    query = """
    select end_date
    from index_daily_quote_recommend
    where index_code = '%s'
    and end_date <= '%s'
    order by end_date desc 
    limit 1
    """ % (index_id, start_date)
    last_nv_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    if not last_nv_date.empty:
        start_date = last_nv_date['end_date'].iloc[0]
    ci_unitnv_and_return = get_ci_historical_nv_and_return(index_id, start_date, end_date, 0)
    ci_unitnv_and_return = ci_unitnv_and_return.drop_duplicates()
    ci_unitnv_and_return['EndDate'] = pd.to_datetime(ci_unitnv_and_return['EndDate'])
    if not ci_unitnv_and_return.empty:
        start = ci_unitnv_and_return['EndDate'].iloc[0]
        ci_unitnv_and_return.loc[ci_unitnv_and_return['EndDate'] == start, return_list] = 0
        ci_unitnv_and_return[cumreturn_list] = (1 + ci_unitnv_and_return[return_list]).cumprod() - 1
        ci_cumulative_unitnv_and_return = ci_unitnv_and_return.drop(columns=return_list, axis=1)

        ci_cumulative_return_unitnv = ci_cumulative_unitnv_and_return[['EndDate'] + cumreturn_list]

        index_cumulative_return_unitnv = get_ci_return_aligned_index_return(
            index_code, start, end_date, ci_unitnv_and_return)

        ci_cumulative_return_unitnv = pd.merge(index_cumulative_return_unitnv,ci_cumulative_return_unitnv,
                                               on='EndDate', how='left')


        cum_return = ci_cumulative_return_unitnv.ffill()

        ci_performance = {'cumulative_return_unitnv': cum_return
                          }
    else:
        ci_performance = pd.DataFrame()
    return ci_performance


def get_recommend_daily_quote(index_code, start_date, end_date):
    query = """
    SELECT end_date EndDate,log_return_recommend log_return  FROM index_daily_quote_recommend
    where index_code = '{index_code}' 
    and end_date >= '{start_date}'
    and end_date <= '{end_date}'

    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    #index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period

def get_index_recommendation_innercode():
    query = """
    SELECT SM.SecuCode index_code ,MAX(qt.end_date) max_date,MIN(qt.end_date) min_date
    FROM jywinnet.sgp_index_recommendation qt
    JOIN jydb.SecuMain SM 
    ON qt.InnerCode = SM.InnerCode
    WHERE qt.factorName = 'indexPosition'
    GROUP BY SM.SecuCode
    """
    index_recommendation = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return index_recommendation

def get_index_recommendation(index_code):
    query = """
    SELECT qt.end_date,qt.InnerCode,SM.SecuCode index_code,qt.factorValue FROM jywinnet.sgp_index_recommendation qt
    JOIN jydb.SecuMain SM 
    ON qt.InnerCode = SM.InnerCode
    WHERE qt.factorName = 'indexPosition'
    and SM.SecuCode = '%s'
    """ % (index_code)

    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.sort_values(by=['end_date'])
    return index_price_period
def get_index_return(index_code, start, end):

    query = """
    SELECT index_code , end_date , growth_rate simple_return, LOG(growth_rate + 1) log_return
    FROM index_daily_quote
    WHERE index_code = '%s'
    AND end_date >= '%s'
    AND end_date <= '%s'
    """ % (index_code, start, end)

    index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    index_return = index_return.sort_values(by=['end_date'])
    #index_return['log_return'] = index_return['log_return'].astype('float')

    return index_return

def wx_index_daily_quote_commend(request_id, type):
    try:
        #获取推荐指数index_code,以及查询日期最小值和最大值
        innercodes = get_index_recommendation_innercode()
        index_codes = innercodes['index_code'].tolist()
        max_dates = innercodes['max_date'].tolist()
        min_dates = innercodes['min_date'].tolist()

        res = pd.DataFrame()
        for i in np.arange(len(index_codes)):
            index_code = index_codes[i]
            max_date = max_dates[i]
            min_date = min_dates[i]

            #查询指数原始收益率
            index_net = get_index_return(index_code, min_date, max_date)

            #查询推荐指数收益率
            recom_net = get_index_recommendation(index_code)

            tmp_net = pd.merge_asof(index_net, recom_net[['end_date','InnerCode', 'factorValue']], on=['end_date'], allow_exact_matches=False)
            tmp_net = tmp_net.dropna()

            #合并列表
            res = pd.concat([res, tmp_net])
        res['simple_return_recommend'] = res['simple_return'] * res['factorValue']
        res['log_return_recommend'] = np.log(1+res['simple_return_recommend'])

        DbHandleUtil.save('index_daily_quote_recommend', res, 'zhijunfund',has_jsid=False, ext_sql="""truncate index_daily_quote_recommend""")

        return res
    except Exception as e:
        print(e)
        return None


def get_index_category_performance(end_date):

    query = """
    SELECT TypeCodeLevel1,TypeCodeLevel2, IFNULL(TypeCodeLevel3,TypeCodeLevel2) TypeCodeLevel3
    -- a.IndexCode ,a.IndexInnerCode ,IndexName,TypeCodeLevel1,TypeCodeLevel2,TypeCodeLevel3,TypeCodeLevel1Name,TypeCodeLevel2Name,TypeCodeLevel3Name
    ,b.EndDate end_date,period, interval_return,annual_return,volatility,non_volatility,maximum_drawdown,sharpe,non_sharpe
    FROM
    (
        SELECT * 
        FROM jywinnet.SHZQ_IndexType_TracedIndex 
        WHERE IfLatest =1 AND (TypeCodeLevel3Name NOT IN ('其他') or TypeCodeLevel3Name is null)
        -- AND TypeCodeLevel1 = 101 AND TypeCodeLevel3Name NOT IN ('北交所','科创板','其他')
    )a
    LEFT JOIN 
    (
        SELECT *
        FROM zhijunfund.index_indicators 
        WHERE EndDate = '{end_date}' -- IN ('2025-09-19','2024-12-31','2023-12-29','2022-12-30','2021-12-31','2020-12-31','2019-12-31','2018-12-28','2017-12-29','2016-12-30')
        AND period IN (12,36)
    )b
    ON a.IndexCode = b.CODE
    WHERE b.code IS NOT NULL
    """.format(end_date=end_date)

    index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    #index_return = index_return.sort_values(by=['end_date'])
    #index_return['log_return'] = index_return['log_return'].astype('float')

    return index_return

def get_last_trading_day_yearly():

    query = """
    SELECT DATE_FORMAT(MAX(TradingDate), '%Y-%m-%d') TradingDate 
    FROM jydb.QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate < CONCAT(YEAR(CURDATE()), '-01-01')
    AND TradingDate >= '2016-12-01'
    AND IfTradingDay = 1
    GROUP BY YEAR(TradingDate)
    ORDER BY TradingDate DESC
    """

    last_trading_day_df = pd.read_sql(query, DbUtil.get_conn('jydb'))

    last_trading_days = last_trading_day_df['TradingDate'].tolist()

    return last_trading_days

def get_last_trading_day_index():

    query = """
    SELECT MAX(EndDate) EndDate FROM zhijunfund.index_indicators 
    """

    last_trading_day_df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    #最后一条记录
    last_trading_day = last_trading_day_df['EndDate'].iloc[0]

    return last_trading_day

def calculate_median_metrics(df):
    """
    计算按TypeCodeLevel2和period分组的金融指标中位数
    :param df: 包含金融指标的DataFrame
    :return: 分组中位数结果DataFrame
    """
    metrics = [
        'interval_return', 'annual_return', 'volatility',
        'non_volatility', 'maximum_drawdown', 'sharpe', 'non_sharpe'
    ]

    # 检查必要字段是否存在
    required_cols = ['end_date', 'TypeCodeLevel1', 'TypeCodeLevel2', 'TypeCodeLevel3', 'period'] + metrics
    if not all(col in df.columns for col in required_cols):
        missing = [col for col in required_cols if col not in df.columns]
        raise ValueError(f"缺少必要列: {missing}")

    # 计算分组中位数
    median_df = df.groupby(['end_date', 'TypeCodeLevel1', 'TypeCodeLevel2', 'TypeCodeLevel3', 'period'])[metrics].median().reset_index()

    return median_df
def wx_index_category_performance(request_id, type, is_all=False):

    all_days = []
    if is_all:
        last_trading_days = get_last_trading_day_yearly()
        all_days.extend(last_trading_days)
    last_day_index = get_last_trading_day_index()
    all_days.append(str(last_day_index)[:10])

    for end_date in all_days:

        #获取指数分类和指数的相关指标
        index_category_info = get_index_category_performance(end_date)

        #根据TypeCodeLevel2 和 period 取interval_return,annual_return,volatility,non_volatility,maximum_drawdown,sharpe,non_sharpe的中位数
        index_category_performance = calculate_median_metrics(index_category_info)

        #保存数据
        DbHandleUtil.save('index_category_performance', index_category_performance, 'zhijunfund', has_jsid=False)

    return {'if_success': 'success'}

if __name__ == '__main__':

    start = datetime.now()  # 程序开始时间,单位为秒

    #改成定时任务
    res = wx_index_daily_quote_commend("request_id", "type")

    res = wx_index_category_performance("request_id", "type", True)

    #res = get_index_recommend_performance("request_id", "type", '930997', '2020-09-18', '2025-09-05')

    print(res)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")

