# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
# 200624版本-叠加周频净值发布
@author: Administrator
"""
import datetime as dt
import random
from math import exp

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta
from dateutil import parser
from functools import reduce
import sys

from numpy import isin
from scipy import stats
from app.model.basic_func import *
from app.model.fund_ret_calculator_priv import get_funds_weekly_returns, get_index_weekly_returns, \
    calculate_funds_nv_miss_rate, get_last_trading_date_weekly

#from app.model.indicator_calculator import *
from app.model.indicator_calculator_new import *
from app.model.fund_return_risk import get_risk_earnings, get_risk_earnings_new
from app.repository.fund_information import *
from app.repository.fund_information_priv import fund_pool_rank_priv, get_priv_funds_weekly_return, \
    get_class_type_category, get_fund_indicator_by_type_date_category, get_priv_fund_return_day, get_priv_fund_risk_day, \
    save_fund_estimate_value, get_last_weekend, fund_pool_rank_priv_pj, fund_index_pool_rank_priv, \
    fund_index_pool_rank_priv_yearly, \
    get_priv_funds_index_weekly_return, get_priv_funds_sub_return, get_priv_funds_sub_return_yearly, \
    get_pivot_index_return_pri, get_priv_funds_sub_return_exclude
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

def saveData(out,edate):
    out['update_time'] = dt.datetime.now()
    del_sql = """delete from save_fund_indicators where end_date = '{end_date}'""".format(end_date=edate)

    if not out.empty:
        DbHandleUtil.save('save_fund_indicators', out, 'priv_fund',False,ext_sql=del_sql)

    logger.info("save_fund_indicators保存成功")

def readData(end_date):
    query = """
            select * from save_fund_indicators where end_date = '{end_date}'
            """.format(end_date=end_date)
    out = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return out

def cal_all_indicators(lastday, fund_ret, periods, b_mark,risk_rate, this_year_first_day,
                       this_week_first_day, start_date, week_dict):
    res = list()
    interest = get_risk_earnings('1年期国债利率', start_date, lastday)['risk']

    if interest != 'None':
        interest = float(interest)
    else:
        interest = 0.03

    for p in periods:
        #logger.info(p)
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            # s_time = pd.to_datetime(start_date) + relativedelta(days=1)
            s_time = pd.to_datetime(start_date)
        else:
            s_time = pd.to_datetime(lastday) - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        if p == 'week' or s == e:
            day_num = 7
        else:
            #first_day_of_week = (s - dt.timedelta(days=s.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            #day_num = (e - first_day_of_week).days
            day_num = (e - s).days+1

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        before2_s = fund_ret[fund_ret['end_date'] < before_s]['end_date'].max()
        before_e = fund_ret[fund_ret['end_date'] < lastday]['end_date'].max()
        # if not pd.isnull(before_s):
        #     before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
        # else:
        #     before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]
        # try:
        #     end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        # except Exception as e:
        #     logger.info("计算指标发现异常:" + fund_ret.secucode.tolist()[-1])
        #     logger.info("计算指标发现异常：" + str(e))
        #     return
        if p == 'all':
            before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]
            end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        else:
            if not pd.isnull(before_s):
                before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
            elif pd.isnull(before_s) and not pd.isnull(before2_s) and p in [12, 24, 36, 60, 84, 120, 'all']:
                before_nv = tmp_net[tmp_net['end_date'] == before2_s]['complexnv'].iloc[0]
            else:
                before_nv = np.nan
            if not pd.isnull(e):
                end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            elif pd.isnull(e) and not pd.isnull(before_e) and p in [12, 24, 36, 60, 84, 120, 'all']:
                end_nv = tmp_net[tmp_net['end_date'] == before_e]['complexnv'].iloc[0]
            else:
                end_nv = np.nan

        benchmark_net = b_mark[(b_mark['end_date'] > s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')

        # 关联无风险收益率
        # risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_weekly']]
        fund_benchmark = pd.merge_asof(fund_benchmark, risk_rate, on='end_date')

        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if pd.to_datetime(start_date) <= s_time:
            #asset_return = fund_benchmark['fund_return']
            #index_return = fund_benchmark['index_return']

            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            interest_return = fund_benchmark['rate_weekly']


            #interval_return_ = calculate_interval_return(asset_return)
            # if p == 'week' or s == e:
            #     interval_return = exp(fund_benchmark['fund_return'].tolist()[-1])-1
            if all(pd.notnull([before_nv, end_nv])):
                interval_return = end_nv / before_nv - 1
            else:
                interval_return = np.nan
            if pd.isnull(interval_return):
                annual_return = np.nan
                ex_interval_return = np.nan
                ex_annual_return = np.nan
            else:
                annual_return = calculate_annual_return_priv(interval_return, day_num)
                ex_interval_return = calculate_ex_return_priv(interval_return, index_return_log)
                ex_annual_return = calculate_ex_annual_return_priv(interval_return, index_return_log, day_num)

            volatility = calculate_annualized_volatility(asset_return, freq='weekly')
            non_volatility = calculate_volatility(asset_return)
            non_sharpe = calculate_shape_single(asset_return, interest_return)
            sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='weekly')

            down_std = calculate_annualized_downside_volatility_single(asset_return, interest_return, freq='weekly')
            non_down_std = calculate_downside_volatility_single(asset_return, interest_return)
            #ex_down_std = calculate_ex_downside_volatility(asset_return, index_return, freq='weekly', interests=interest)

            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log]))

            # maximum_return = calculate_maximum_return(asset_return_log)
            maximum_drawdown_recovery_days_number = calculate_maximum_drawdown_recovery_days_number(fund_benchmark[['end_date', 'fund_return']])
            maximum_drawdown_recovery_weeks_number = calculate_maximum_drawdown_recovery_weeks_number(fund_benchmark[['end_date', 'fund_return']])
            maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(fund_benchmark[['end_date', 'fund_return']])

            sortino = calculate_annualized_sortino_single(asset_return, interest_return, freq='周')
            non_sortino = calculate_sortino_single(asset_return, interest_return)

            jensens = calculate_annualized_jensens_alpha_single(asset_return, index_return, interest_return,freq='周')
            non_jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return)
            # jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily', interests=interest)

            alpha, beta = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq='weekly')
            #alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='weekly', interests=interest)

            #treynor_ = calculate_treynor(asset_return, beta_, freq='周', interests=interest)
            treynor = calculate_annualized_treynor_single(asset_return, index_return, interest_return, freq='周')
            non_treynor = calculate_treynor_single(asset_return, index_return, interest_return)

            calmar = calculate_annualized_calmar(asset_return_log, day_num)
            non_calmar = calculate_calmar(asset_return_log)

            #tracking_error = calculate_tracking_error(asset_return, index_return, freq='周')
            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='周')
            non_tracking_error = calculate_tracking_error(asset_return, index_return)


            #information_ratio_ = (annual_return_ - index_annual_return_) / tracking_error
            # information_ratio_ = calculate_information_ratio(asset_return, index_return, freq='daily')

            information_ratio = calculate_annualized_information_ratio(asset_return, index_return, freq='weekly')
            non_information_ratio = calculate_information_ratio(asset_return, index_return)

            #m2_ = interest + (annual_return_ - interest) * index_volatility_ / volatility_
            m2 = calculate_m2(asset_return, index_return, interest_return, day_num, freq='周')

            capture_rate_upside = get_capture_rate(fund_benchmark, upside=True)
            capture_rate_downside = get_capture_rate(fund_benchmark, upside=False)

            positive_ratio, positive_level = calculate_positive_ratio(asset_return)
            ex_positive_ratio, ex_positive_level = calculate_ex_positive_ratio(asset_return, index_return)

            if len(asset_return_log) >1:
                new_high_num, new_high_probability = calculate_new_high_num(asset_return_log if p == 'all' else asset_return_log[1:])
            else:
                new_high_num, new_high_probability = np.nan, np.nan

            week_miss_rate = 0.0
            if p == 'week':
                week_miss_rate = 0.0
            else:
                try:
                    week_miss_rate = 1 - len(asset_return) / week_dict[p]
                    week_miss_rate = 0 if week_miss_rate < 0 else week_miss_rate
                except:
                    week_miss_rate = np.nan

            #kurtosis_ = calculate_kurtosis(asset_return)
            #ex_kurtosis_ = calculate_ex_kurtosis(asset_return, index_return)
            #skewness_ = calculate_skewness(asset_return)
            #ex_skewness_ = calculate_ex_skewness(asset_return, index_return)
            #positive_ratio_ = calculate_positive_ratio(asset_return)
            #ex_positive_ratio_ = calculate_ex_positive_ratio(asset_return, index_return)
            #index_volatility_ = calculate_annualized_volatility(index_return, freq='weekly')
            #ex_volatility_ = calculate_ex_annualized_volatility(asset_return, index_return, freq='weekly')
            #var_ = calculate_historical_var(asset_return, cutoff=0.05)
            #return_to_drawdown_ = annual_return_ / maximum_drawdown_ if maximum_drawdown_ != 0 else np.nan
            #new_high_probability = calculate_new_high_num(asset_return)



            ret.append(day_11)
            ret.append(interval_return)
            ret.append(annual_return)
            ret.append(ex_interval_return)
            ret.append(ex_annual_return)
            ret.append(volatility)
            ret.append(non_volatility)
            ret.append(sharpe)
            ret.append(non_sharpe)
            ret.append(down_std)
            ret.append(non_down_std)
            ret.append(maximum_drawdown)
            ret.append(maximum_drawdown_recovery_days_number)
            ret.append(maximum_drawdown_recovery_weeks_number)
            ret.append(maximum_drawdown_recovery_months_number)
            ret.append(sortino)
            ret.append(non_sortino)
            ret.append(jensens)
            ret.append(non_jensens)
            ret.append(beta)
            ret.append(treynor)
            ret.append(non_treynor)
            ret.append(calmar)
            ret.append(non_calmar)
            ret.append(tracking_error)
            ret.append(non_tracking_error)
            ret.append(information_ratio)
            ret.append(non_information_ratio)
            ret.append(m2)
            ret.append(capture_rate_upside)
            ret.append(capture_rate_downside)
            ret.append(positive_ratio)
            ret.append(positive_level)
            ret.append(ex_positive_ratio)
            ret.append(ex_positive_level)
            ret.append(new_high_num)
            ret.append(new_high_probability)
            ret.append(week_miss_rate)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens', 'week_miss_rate']

    result.columns = ['end_date',
                      'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility',
                      'non_volatility', 'sharpe',
                      'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                      'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                      'maximum_drawdown_recovery_months_number',
                      'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar',
                      'non_calmar',
                      'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                      'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level',
                      'ex_positive_ratio',
                      'ex_positive_level', 'new_high_num', 'new_high_probability', 'week_miss_rate',
                      'period', 'period_start']
    return result


def cal_all_indicators_yearly(lastday, fund_ret, periods, risk_rate, this_year_first_day,
                       this_week_first_day, start_date):
    res = list()

    for p in periods:
        #logger.info(p)
        if p in ['year-1', 'year-2', 'year-3', 'year-4', 'year-5']:
            n = int(p.split('-')[-1])
            s_time = pd.to_datetime(str(int(lastday[:4]) - n) + '-' + '01-01')
            e_time = pd.to_datetime(str(int(lastday[:4]) - n) + '-' + '12-31')
            tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= e_time)]
            s = tmp_net['end_date'].min()
            e = tmp_net['end_date'].max()
        else:
            if p == 'thisyear':
                s_time = this_year_first_day
            elif p == 'week':
                s_time = this_week_first_day + relativedelta(days=1)
            elif p == 'all':
                #s_time = pd.to_datetime(start_date) + relativedelta(days=1)
                s_time = pd.to_datetime(start_date)
            else:
                s_time = pd.to_datetime(lastday) - relativedelta(months=p) + relativedelta(days=1)
            tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
            s = tmp_net['end_date'].min()
            e = tmp_net['end_date'].max()

        if p == 'week' or s == e:
            day_num = 7
        else:
            #first_day_of_week = (s - dt.timedelta(days=s.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            #day_num = (e - first_day_of_week).days
            day_num = (e - s).days + 1

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
        else:
            before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

        try:
            end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        except Exception as e:
            logger.info("计算指标发现异常:" + fund_ret.innercode.tolist()[-1])
            logger.info("计算指标发现异常：" + str(e))
            return


        fund = tmp_net[['end_date', 'fund_return']]


        # 关联无风险收益率
        # risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_weekly']]
        fund_benchmark = pd.merge_asof(fund, risk_rate, on='end_date')

        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if pd.to_datetime(start_date) <= s_time:

            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            interest_return = fund_benchmark['rate_weekly']

            #interval_return_ = calculate_interval_return(asset_return)
            if p == 'week' or s == e:
                interval_return = exp(fund_benchmark['fund_return'].tolist()[-1])-1
            else:
                interval_return = end_nv / before_nv - 1
            annual_return = calculate_annual_return_priv(interval_return, day_num)


            volatility = calculate_annualized_volatility(asset_return, freq='weekly')
            non_volatility = calculate_volatility(asset_return)
            non_sharpe = calculate_shape_single(asset_return, interest_return)
            sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='weekly')

            down_std = calculate_annualized_downside_volatility_single(asset_return, interest_return, freq='weekly')
            non_down_std = calculate_downside_volatility_single(asset_return, interest_return)
            #ex_down_std = calculate_ex_downside_volatility(asset_return, index_return, freq='weekly', interests=interest)

            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log]))

            #查询成分基金
            #1.根据innercode和日期查询最新的成分基金
            #2.成分基金最新日期净值的分位数

            ret.append(day_11)
            ret.append(interval_return)
            ret.append(annual_return)

            ret.append(volatility)
            ret.append(non_volatility)
            ret.append(sharpe)
            ret.append(non_sharpe)
            ret.append(down_std)
            ret.append(non_down_std)
            ret.append(maximum_drawdown)

            ret.append(p)
            ret.append(s_time)

            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)

            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens', 'week_miss_rate']

    result.columns = ['end_date',
                      'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility',
                      'non_volatility', 'sharpe',
                      'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                      'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                      'maximum_drawdown_recovery_months_number',
                      'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar',
                      'non_calmar',
                      'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                      'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level',
                      'ex_positive_ratio',
                      'ex_positive_level', 'new_high_num', 'new_high_probability', 'week_miss_rate',
                      'period', 'period_start']
    return result

def cal_all_indicators_index(lastday, fund_ret, periods, risk_rate, this_year_first_day,
                       this_week_first_day, start_date,sub_fund_ret,sample_size):
    res = list()

    for p in periods:
        #logger.info(p)

        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            #s_time = pd.to_datetime(start_date) + relativedelta(days=1)
            s_time = pd.to_datetime(start_date)
        else:
            s_time = pd.to_datetime(lastday) - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        if p == 'week' or s == e:
            day_num = 7
        else:
            #first_day_of_week = (s - dt.timedelta(days=s.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            #day_num = (e - first_day_of_week).days
            day_num = (e - s).days + 1

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
        else:
            before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

        try:
            end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        except Exception as e:
            logger.info("计算指标发现异常:" + fund_ret.innercode.tolist()[-1])
            logger.info("计算指标发现异常：" + str(e))
            return


        fund = tmp_net[['end_date', 'fund_return']]


        # 关联无风险收益率
        # risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_weekly']]
        fund_benchmark = pd.merge_asof(fund, risk_rate, on='end_date')

        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()

        year = np.nan
        is_annual = 0
        if pd.to_datetime(start_date) <= s_time:

            asset_return_log = np.log(fund_benchmark['fund_return'] + 1)

            asset_return = fund_benchmark['fund_return']

            interest_return = fund_benchmark['rate_weekly']

            if p == 'week' or s == e:
                interval_return = exp(fund_benchmark['fund_return'].tolist()[-1])-1
            else:
                interval_return = end_nv / before_nv - 1
            annual_return = calculate_annual_return_priv(interval_return, day_num)

            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log]))

            volatility = calculate_annualized_volatility(asset_return, freq='weekly')
            non_volatility = calculate_volatility(asset_return)

            non_sharpe = calculate_shape_single(asset_return, interest_return)
            sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='weekly')

            #查询成分基金
            if len(sub_fund_ret) > 0:
                sub_fund_period = sub_fund_ret['interval_return_' + str(p)]
                #if p == 'week':
                #    sub_fund_period = sub_fund_period[sub_fund_period.abs() < 1]

                sample_size = len(sub_fund_period.dropna())
                if len(sub_fund_period) >= 4:
                    q25 = sub_fund_period.quantile(1-0.25)  # 第25百分位数
                    q50 = sub_fund_period.quantile(0.50)  # 第50百分位数（中位数）
                    q75 = sub_fund_period.quantile(1-0.75)  # 第75百分位数
                else:
                    q25 = np.nan
                    q50 = np.nan
                    q75 = np.nan
                qmin= sub_fund_period.min()
                qmax= sub_fund_period.max()
                qmean= sub_fund_period.mean()
            else:
                q25 = np.nan
                q50 = np.nan
                q75 = np.nan
                qmin = np.nan
                qmax = np.nan
                qmean = np.nan



            ret.append(day_11)
            ret.append(year)
            ret.append(is_annual)
            ret.append(interval_return)
            ret.append(annual_return)
            ret.append(maximum_drawdown)
            ret.append(volatility)
            ret.append(non_volatility)
            ret.append(sharpe)
            ret.append(non_sharpe)
            ret.append(sample_size)
            ret.append(qmin)
            ret.append(q25)
            ret.append(q50)
            ret.append(q75)
            ret.append(qmax)
            ret.append(qmean)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(year)
            ret.append(is_annual)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens', 'week_miss_rate']

    result.columns = ['end_date','year','is_annual', 'interval_return', 'annual_return',
                      'maximum_drawdown',  'volatility','non_volatility',
                      'sharpe','non_sharpe',  'num',
                      'sub_return_min', 'sub_return_25', 'sub_return_50', 'sub_return_75',
                      'sub_return_max','sub_return_mean', 'period', 'period_start']
    return result

def cal_all_indicators_index_yearly(lastday, fund_ret, periods, risk_rate, this_year_first_day,
                       this_week_first_day, start_date,sub_fund_ret,sample_size):
    res = list()

    for p in periods:
        #logger.info(p)

        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            #s_time = pd.to_datetime(start_date) + relativedelta(days=1)
            s_time = pd.to_datetime(start_date)
        else:
            s_time = pd.to_datetime(lastday) - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        if p == 'week' or s == e:
            day_num = 7
        else:
            #first_day_of_week = (s - dt.timedelta(days=s.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            #day_num = (e - first_day_of_week).days
            day_num = (e - s).days + 1

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
        else:
            before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

        try:
            end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        except Exception as e:
            logger.info("计算指标发现异常:" + fund_ret.innercode.tolist()[-1])
            logger.info("计算指标发现异常：" + str(e))
            return


        fund = tmp_net[['end_date', 'fund_return']]


        # 关联无风险收益率
        # risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_weekly']]
        fund_benchmark = pd.merge_asof(fund, risk_rate, on='end_date')

        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()

        year = int(lastday[:4])
        is_annual = 1
        if pd.to_datetime(start_date) <= s_time:

            asset_return = fund_benchmark['fund_return']

            asset_return_log = np.log(fund_benchmark['fund_return'] + 1)

            interest_return = fund_benchmark['rate_weekly']

            if p == 'week' or s == e:
                interval_return = exp(fund_benchmark['fund_return'].tolist()[-1])-1
            else:
                interval_return = end_nv / before_nv - 1
            annual_return = calculate_annual_return_priv(interval_return, day_num)

            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log]))

            volatility = calculate_annualized_volatility(asset_return, freq='weekly')
            non_volatility = calculate_volatility(asset_return)

            non_sharpe = calculate_shape_single(asset_return, interest_return)
            sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='weekly')

            #查询成分基金
            if len(sub_fund_ret) > 0:
                sub_fund_period = sub_fund_ret['yearly_return']
                if len(sub_fund_period) >= 4:
                    q25 = sub_fund_period.quantile(1-0.25)  # 第25百分位数
                    q50 = sub_fund_period.quantile(0.50)  # 第50百分位数（中位数）
                    q75 = sub_fund_period.quantile(1-0.75)  # 第75百分位数
                else:
                    q25 = np.nan
                    q50 = np.nan
                    q75 = np.nan
                qmin= sub_fund_period.min()
                qmax= sub_fund_period.max()
                qmean= sub_fund_period.mean()
            else:
                q25 = np.nan
                q50 = np.nan
                q75 = np.nan
                qmin = np.nan
                qmax = np.nan
                qmean = np.nan



            ret.append(day_11)
            ret.append(year)
            ret.append(is_annual)
            ret.append(interval_return)
            ret.append(annual_return)
            ret.append(maximum_drawdown)
            ret.append(volatility)
            ret.append(non_volatility)
            ret.append(sharpe)
            ret.append(non_sharpe)
            ret.append(sample_size)
            ret.append(qmin)
            ret.append(q25)
            ret.append(q50)
            ret.append(q75)
            ret.append(qmax)
            ret.append(qmean)
            ret.append(p)
            ret.append(s_time)

            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(year)
            ret.append(is_annual)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)

            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens', 'week_miss_rate']

    result.columns = ['end_date','year','is_annual', 'interval_return', 'annual_return',
                      'maximum_drawdown',  'volatility','non_volatility',
                      'sharpe','non_sharpe',  'num',
                      'sub_return_min', 'sub_return_25', 'sub_return_50', 'sub_return_75',
                      'sub_return_max','sub_return_mean', 'period', 'period_start']
    return result


def filter_extreme(series):
    r_outliers = series > 10000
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


def binary_search_greater_than(sorted_lst, num, reverse):
    left, right = 0, len(sorted_lst) - 1
    result = None

    while left <= right:
        mid = left + (right - left) // 2
        if reverse:
            if sorted_lst[mid] < num:
                result = sorted_lst[mid]
                right = mid - 1  # 在左半部分继续查找更大的满足条件的值
            else:
                left = mid + 1   # 在右半部分查找
        else:
            if sorted_lst[mid] > num:
                result = sorted_lst[mid]
                right = mid - 1  # 在左半部分继续查找更小的满足条件的值
            else:
                left = mid + 1  # 在右半部分查找

    return result

def find_rank(number, list_of_numbers,reverse):
    # 对列表进行排序，如果列表已经排序，则不需要这一步
    sorted_list = sorted(list_of_numbers, reverse=reverse)
    #print(sorted_list)

    # 在排序后的列表中找到第一个大于或等于number的索引
    if not reverse and number >= sorted_list[-1]:
        return len(sorted_list)
    elif not reverse and number <= sorted_list[0]:
        return 1

    if reverse and number <= sorted_list[-1]:
        return len(sorted_list)
    elif reverse and number >= sorted_list[0]:
        return 1

    try:
        #rank = sorted_list.index(min(filter(lambda x: x >= number, sorted_list)))+1
        rank = sorted_list.index(binary_search_greater_than(sorted_list, number, reverse)) + 1
    except Exception as e:
        return np.nan


    return rank
def calculate_indicator_ranking(indicator, fund_all, fund_indicators):
    ranking_periods = ['all', 'week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    col = ['innercode', 'end_date', 'period', 'period_start']
    col.append(indicator)
    tmp = fund_indicators[col]
    # tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['innercode', 'fund_type', 'is_sample', 'source']].merge(tmp, on='innercode')
    ret = list()
    for idx, group_ in tmp.groupby(['fund_type', 'period', 'source']):
        temp = group_.copy()
        if idx[0] == '':
            temp['rank'] = np.nan
            temp['count'] = np.nan
            ret.append(temp)
            continue
        temp_rank = temp[temp['is_sample'] == 1]
        temp_no_rank = temp[temp['is_sample'] == 0]
        if indicator not in ['volatility', 'non_volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                             'down_std', 'ex_down_std', 'tracking_error']:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=False)
            reverse = True
        else:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=True)
            reverse = False
        temp_rank['count'] = len(temp_rank.dropna())
        temp_rank = temp_rank.dropna()
        if len(temp_rank) > 0 and len(temp_no_rank) > 0:
            indicator_value_list = temp_rank[indicator].tolist()
            temp_no_rank['rank'] = temp_no_rank[indicator].apply(lambda x: find_rank(x, indicator_value_list, reverse))
            temp_no_rank['count'] = len(temp_rank.dropna())
        else:
            temp_no_rank['rank'] = np.nan
            temp_no_rank['count'] = np.nan
        temp_all = temp_rank.append(temp_no_rank)
        ret.append(temp_all)
    if len(ret) == 0:
        return ret
    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result.loc[result['rank'].isnull(), 'count'] = np.nan
    ret = list()
    for p in ranking_periods:
        p_tmp = result[(result['period'] == str(p)) | (result['period'] == p)]
        # if p == 'week':
        #     p_tmp = result.query("period=='0p25'")
        # else:
        #     p_tmp = result.query("period==%s" % p)
        p_tmp = p_tmp.rename(
            columns={indicator: indicator + '_' + str(p), 'rank': 'rank_' + str(p), 'count': 'rank_all_num_' + str(p)})
        p_tmp = p_tmp.drop(['period', 'period_start'], axis=1)
        ret.append(p_tmp)

    return ret

def calculate_indicator_ranking_dx(indicator, fund_all, fund_indicators):
    if indicator not in ['interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return']:
        fund_indicators = fund_indicators[~(fund_indicators['week_miss_rate'] > 0.08)]
    ranking_periods = ['all', 'week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    col = ['innercode', 'end_date', 'period', 'period_start']
    col.append(indicator)
    tmp = fund_indicators[col]
    # tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['innercode', 'fund_type', 'is_sample', 'source']].merge(tmp, on='innercode')
    ret = list()
    for idx, group_ in tmp.groupby(['fund_type', 'period']):
        temp = group_.copy()
        if idx[0] == '':
            temp['rank'] = np.nan
            temp['count'] = np.nan
            ret.append(temp)
            continue
        temp_rank = temp[temp['source'] == 3]
        temp_no_rank = temp[temp['source'] == 2]
        if indicator not in ['volatility', 'non_volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                             'down_std', 'ex_down_std', 'tracking_error']:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=False)
            reverse = True
        else:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=True)
            reverse = False
        temp_rank['count'] = len(temp_rank.dropna())
        temp_rank = temp_rank.dropna()
        if len(temp_rank) > 0 and len(temp_no_rank) > 0:
            indicator_value_list = temp_rank[indicator].tolist()
            temp_no_rank['rank'] = temp_no_rank[indicator].apply(lambda x: find_rank(x, indicator_value_list, reverse))
            temp_no_rank['count'] = len(temp_rank.dropna())
        else:
            temp_no_rank['rank'] = np.nan
            temp_no_rank['count'] = np.nan
        temp_all = temp_rank.append(temp_no_rank)
        ret.append(temp_all)
    if len(ret) == 0:
        return ret
    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result.loc[result['rank'].isnull(), 'count'] = np.nan
    ret = list()
    for p in ranking_periods:
        p_tmp = result[(result['period'] == str(p)) | (result['period'] == p)]
        # if p == 'week':
        #     p_tmp = result.query("period=='0p25'")
        # else:
        #     p_tmp = result.query("period==%s" % p)
        p_tmp = p_tmp.rename(
            columns={indicator: indicator + '_' + str(p), 'rank': 'rank_' + str(p), 'count': 'rank_all_num_' + str(p)})
        p_tmp = p_tmp.drop(['period', 'period_start'], axis=1)
        ret.append(p_tmp)

    return ret

def calculate_indicator_ranking_new(indicator, fund_all, fund_indicators):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    col = ['innercode', 'end_date', 'period', 'period_start']
    col.append(indicator)
    tmp = fund_indicators[col]
    # tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['innercode', 'fund_type', 'is_sample', 'source']].merge(tmp, on='innercode')
    ret = list()
    for idx, group_ in tmp.groupby(['fund_type', 'period', 'source']):
        temp_rank = group_.copy()
        #temp = group_.copy()
        #temp_rank = temp[temp['period_start'] >= temp['change_date']]
        #temp_no_rank = temp[temp['period_start'] < temp['change_date']]
        if indicator not in ['volatility', 'non_volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                             'down_std', 'ex_down_std', 'tracking_error']:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=False)
        else:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=True)
        temp_rank['count'] = len(temp_rank.dropna())
        #temp_no_rank['rank'] = np.nan
        #temp_no_rank['count'] = np.nan
        #temp_all = temp_rank.append(temp_no_rank)
        #ret.append(temp_all)
        ret.append(temp_rank)
    if len(ret) == 0:
        return ret
    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result.loc[result['rank'].isnull(), 'count'] = np.nan
    ret = list()
    for p in ranking_periods:
        p_tmp = result[result['period'] == p]
        # if p == 'week':
        #     p_tmp = result.query("period=='0p25'")
        # else:
        #     p_tmp = result.query("period==%s" % p)
        p_tmp = p_tmp.rename(
            columns={indicator: indicator + '_' + str(p), 'rank': 'rank_' + str(p), 'count': 'rank_all_num_' + str(p)})
        p_tmp = p_tmp.drop(['period', 'period_start'], axis=1)
        ret.append(p_tmp)

    return ret


def calculate_fund_indicators_weekend(request_id, type):
    # 判断是不是周六，不是周六结束
    if dt.datetime.now().weekday() + 1 != 6:
        return
    # 判断需要重跑的日期T-6到T-10，（7，8，9，10，11）
    Runday = dt.datetime.today()
    RundayString = str(Runday)[:10]
    reRunDateList = [QT_TradingDayNew.get_pre_tradingday(RundayString, i) for i in range(6, 11)]


    for baseDate in reRunDateList:
        logger.info("现在重跑：" + str(baseDate))
        # 避免长假周六跑两次，读取重跑记录表，有记录则跳过
        if len(get_mf_rerun_log_day(baseDate)) > 0 :
            continue

        logDict = dict()
        logDict["end_date"] = baseDate
        logDict["start_time"] = dt.datetime.now()
        # 风险收益指标
        calculate_fund_indicators(baseDate)
        # 风险收益均值
        for source in [1, 2, 3]:
            for category in [1, 2]:
                calculate_fund_indicator_mean(baseDate,category,source)
                #calculate_fund_return_risk_rank(edate, category, source)


        # 这个表每天全量更新，跑历史数据入库没意义，只用于读取数据用
        #calculate_fund_return_risk_rank_by_date(baseDate)
        logDict["update_time"] = dt.datetime.now()

        # 记录读取重跑记录表
        DbHandleUtil.save('mf_rerun_log', pd.DataFrame(logDict, index=[0]), 'zhijunfund')

def calculate_fund_indicators(baseDate):
    ### 定义变量
    # 指标
    # indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                    'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                    'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
    #                    'information_ratio',
    #                    'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                    'treynor', 'var', 'm2', 'new_high_probability', 'jensens', 'week_miss_rate']

    indicators_list = [
     'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility', 'non_volatility',
     'sharpe',
     'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
     'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
     'maximum_drawdown_recovery_months_number',
     'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar', 'non_calmar',
     'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
     'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level', 'ex_positive_ratio',
     'ex_positive_level', 'new_high_num', 'new_high_probability', 'week_miss_rate']

    # 获取基金池时间
    equity_benchmark = '000300'
    fi_benchmark = 'H11001' #中证全债

    nh_benchmark = 'NHCI' #南华商品指数
    zzzz_benchmark = '000832' #中证转债
    zz500_benchmark = '000905' #中证500
    zz1000_benchmark = '000852' #中证1000

    # 数据加载区间
    today = baseDate
    #today = dt.datetime.today()
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]
    tradingdays = get_trading_days(sdate, edate)
    #threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）

    fund_all_dx = fund_pool_rank_priv(edate)
    fund_all_pj = fund_pool_rank_priv_pj(edate)
    logger.info(fund_all_dx)
    logger.info(fund_all_pj)

    if fund_all_dx is None and fund_all_pj is None:
        return {'if_success': 'no data'}

    if fund_all_dx is not None and fund_all_pj is None:
        fund_all = fund_all_dx
    if fund_all_dx is None and fund_all_pj is not None:
        fund_all = fund_all_pj
    if fund_all_dx is not None and fund_all_pj is not None:
        fund_all = pd.concat([fund_all_pj, fund_all_dx])

    if len(fund_all) == 0:
        return {'if_success': 'no data'}

    #fund_all.loc[fund_all['innercode'].isin ([258,656,1139,1238,1262,1307,1695,2185]) ,'is_sample'] = 1
    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    nh_index_price = get_index_price_from_daily_quote(nh_benchmark, sdate, edate)
    zzzz_index_price = get_index_price_from_daily_quote(zzzz_benchmark, sdate, edate)
    zz500_index_price = get_index_price_from_daily_quote(zz500_benchmark, sdate, edate)
    zz1000_index_price = get_index_price_from_daily_quote(zz1000_benchmark, sdate, edate)


    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = get_index_weekly_returns(equity_b_mark)
    equity_b_mark = equity_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = get_index_weekly_returns(fi_b_mark)
    fi_b_mark = fi_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    nh_b_mark = get_index_return(nh_index_price)
    nh_b_mark = get_index_weekly_returns(nh_b_mark)
    nh_b_mark = nh_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    zzzz_b_mark = get_index_return(zzzz_index_price)
    zzzz_b_mark = get_index_weekly_returns(zzzz_b_mark)
    zzzz_b_mark = zzzz_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    zz500_b_mark = get_index_return(zz500_index_price)
    zz500_b_mark = get_index_weekly_returns(zz500_b_mark)
    zz500_b_mark = zz500_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    zz1000_b_mark = get_index_return(zz1000_index_price)
    zz1000_b_mark = get_index_weekly_returns(zz1000_b_mark)
    zz1000_b_mark = zz1000_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', sdate, edate)

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    fund_innercodes = fund_all['innercode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    first_class_codes = fund_all['first_class_code'].tolist()
    second_class_types = fund_all['second_class_type'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    start_dates = fund_all['start_date'].tolist()
    nums = fund_all['num'].tolist()

    week_dict_orgi = {}
    #edate_time = pd.to_datetime(edate)

    #this_year_first_day = find_first_day(edate_time.strftime('%Y-%m-%d'))
    for p in periods:
        # logger.info(p)
        if p == 'thisyear':
            s_time = find_first_day(edate)
        elif p == 'week':
            continue
        elif p == 'all':
            continue
        else:
            s_time = pd.to_datetime(edate) - relativedelta(months=p) + relativedelta(days=1)
        week_dict_orgi[p] = get_last_trading_date_weekly(s_time, edate).shape[0]

    logger.info(len(fund_all))

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)
        week_dict = week_dict_orgi.copy()
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        second_class_type = second_class_types[i]
        third_class_type = third_class_types[i]
        first_class_code = first_class_codes[i]
        week_dict["all"] = nums[i] #成立以来的总周数
        start_date = start_dates[i]
        #fund_change = hist_converts[hist_converts['secucode'] == secucode]
        #if not fund_change.empty:
        #    if_convert = True
        #else:
        #    if_convert = False
        logger.info('%s is cal' % str(innercode))
        # fund_ret = get_fund_ret_by_fund(secucode)

        fund_ret = get_priv_funds_weekly_return([innercode], sdate, edate)
        #if third_class_type not in ['货币市场基金', '短期理财债券基金']:
        #fund_ret = get_fund_return_by_period(secucode, start_date, dt.datetime.strptime(edate,"%Y-%m-%d")  + relativedelta(days=1))  # 获取基金在起始日期和截止日期之间的日收益率
        if len(fund_ret) <= 1:
            #continue
            return


        fund_ret = fund_ret[["innercode","date","complexnv","weekly_return_log"]].rename(columns={'date': 'end_date', 'weekly_return_log': 'fund_return' })
        #secucode, end_date, complexnv, complex_log_return
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        #fund_ret = fund_ret.reset_index(level=0, drop=True)
        #fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        #if lastday < threshold_date:
        #    continue
        #this_week_first_day = find_week_first_day(lastday)

        edate_time = pd.to_datetime(edate)
        this_week_first_day = edate_time - dt.timedelta(days=edate_time.weekday())
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '管理期货':
            b_mark = nh_b_mark
        elif first_class_type == '可转债策略':
            b_mark = zzzz_b_mark
        elif first_class_type in ['股票市场中性','套利策略','债券与类固收策略']:
            b_mark = fi_b_mark
        elif first_class_type == '指数增强策略' and second_class_type == '中证500指增':
            b_mark = zz500_b_mark
        elif first_class_type == '指数增强策略' and second_class_type == '中证1000指增':
            b_mark = zz1000_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:


        ## 指标计算
        try:
            indicators = cal_all_indicators(edate, fund_ret, periods, b_mark, risk_rate, this_year_first_day,
                                            this_week_first_day, start_date, week_dict)
            indicators['innercode'] = innercode
            tmp = indicators[['innercode', 'end_date'] + indicators_list + ['period', 'period_start']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            print(e)
            return
            #continue

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 3)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    if len(temp) == 0:
        return {'if_success': 'no data'}
    out = pd.concat([df for df in temp])
    #out = pd.concat(out)

    out = out.drop_duplicates(subset=['innercode', 'period'])
    fund_info = fund_all[['innercode']]
    fund_indicators = fund_info.merge(out, on='innercode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    # 中间结果保存到临时表
    #saveData(fund_indicators,edate)
    #fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    #fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    #fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    #for i in ["interval_return", "volatility"]:
    category_dict = {'class_type': 1, 'vol_type': 2}
    for category in ['class_type', 'vol_type']:
        try:
            print("------"+category+"------")
            if 'fund_type' in fund_all.columns:
                fund_all.drop('fund_type', axis=1, inplace=True)
            fund_all = fund_all.rename(columns={category: 'fund_type'})
        except Exception as e:
            continue
        for i in indicators_list:
            print(i)
            #ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
            #ret = calculate_indicator_ranking_new(i, fund_all, fund_indicators)  # 计算指标排名
            ret = calculate_indicator_ranking_dx(i, fund_all, fund_indicators)  # 计算指标排名
            if len(ret) ==0:
                continue
            #需优化
            for num in range(len(ret)):
                if num == 0:
                    out = ret[num].copy()
                else:
                    out = out.merge(ret[num].iloc[:, [0, 5, 6, 7]].copy(), on='innercode', how='left')
                    # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
            # out = out.rename(columns={'first_class_type': 'fund_type'})
            out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
            out['category'] = category_dict[category]
            # if i != 'interval_return':
            #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
            out_o = out.astype('object')
            #if i == "week_miss_rate":
            DbHandleUtil.save('pf_' + i, out_o, 'priv_fund',False)
            # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
            # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
            #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}


def calculate_fund_index_indicators(baseDate=dt.datetime.today()):

    # 指标
    indicators_list = [ 'interval_return', 'annual_return',
     'maximum_drawdown', 'volatility', 'non_volatility',
     'sharpe', 'non_sharpe', 'num',
     'sub_return_min', 'sub_return_25', 'sub_return_50', 'sub_return_75',
     'sub_return_max', 'sub_return_mean']

    # 数据加载区间
    today = baseDate
    #today = dt.datetime.today()
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]

    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取私募基指数池
    fund_all = fund_index_pool_rank_priv(edate)

    if fund_all is None or len(fund_all) == 0:
        return {'if_success': 'no data'}


    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', sdate, edate)

    ## 循环计算基金指标
    out = list()
    fund_innercodes = fund_all['index_code'].tolist()
    start_dates = fund_all['base_date'].tolist()
    sample_sizes = fund_all['sample_size'].tolist()

    innercode_exclude = get_priv_funds_sub_return_exclude()

    logger.info(len(fund_all))

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)

        innercode = fund_innercodes[i]
        start_date = start_dates[i]

        sample_size = sample_sizes[i]

        logger.info('%s is cal' % str(innercode))
        # fund_ret = get_fund_ret_by_fund(secucode)

        fund_ret = get_priv_funds_index_weekly_return(innercode, sdate, edate)
        if len(fund_ret) < 1:
            #continue
            return

        # 获取子基金数据
        sub_fund_ret = get_priv_funds_sub_return(innercode, edate)
        sub_fund_ret = sub_fund_ret[~sub_fund_ret['innercode'].isin(innercode_exclude)]

        fund_ret = fund_ret[["index_code","end_date","close","growth_rate"]].rename(columns={'growth_rate': 'fund_return', 'close':'complexnv'})
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期


        edate_time = pd.to_datetime(edate)
        this_week_first_day = edate_time - dt.timedelta(days=edate_time.weekday())
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))


        ## 指标计算
        try:
            indicators = cal_all_indicators_index(edate, fund_ret, periods, risk_rate, this_year_first_day,
                                            this_week_first_day, start_date,sub_fund_ret,sample_size)
            indicators['code'] = innercode
            tmp = indicators[['code','end_date', 'year', 'is_annual'] + indicators_list +['period']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            print(e)
            return
            #continue

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 3)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    if len(temp) == 0:
        return {'if_success': 'no data'}
    out = pd.concat([df for df in temp])
    #out = pd.concat(out)

    out = out.drop_duplicates(subset=['code', 'period'])

    # 指标去极值
    out = no_extreme(out, col=indicators_list)

    out_o = out.astype('object')

    DbHandleUtil.save('pf_index_indicators', out_o, 'priv_fund',False)

    return {'if_success': 'success'}


def calculate_fund_indicators_yearly(baseDate=dt.datetime.today(),auto=True):
    ##支持手动运行
    ##每年一月份运行，跟着 calculate_fund_indicators 运行4次
    if pd.to_datetime(baseDate).month != 1 and auto:
        print('Not in January and auto, not executed')
        return {'if_success': 'no data'}

    # 指标
    indicators_list = ['interval_return', 'annual_return',
                       'maximum_drawdown', 'volatility', 'non_volatility',
                       'sharpe', 'non_sharpe', 'num',
                       'sub_return_min', 'sub_return_25', 'sub_return_50', 'sub_return_75',
                       'sub_return_max', 'sub_return_mean']

    # 数据加载区间
    today = baseDate
    year = int(str(today)[:4]) - 1

    sdate = '1990-01-01'
    edate = str(year)+'-12-31'

    periods = [12]

    # 计算逻辑
    ## 获取私募基指数池
    fund_all = fund_index_pool_rank_priv_yearly(year)

    if fund_all is None or len(fund_all) == 0:
        return {'if_success': 'no data'}

    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', sdate, edate)

    ## 循环计算基金指标
    out = list()
    fund_innercodes = fund_all['index_code'].tolist()
    start_dates = fund_all['base_date'].tolist()
    sample_sizes = fund_all['sample_size'].tolist()

    logger.info(len(fund_all))

    def calFundIndicators(i):
        # for i in np.arange(len(fund_all)):
        logger.info(i)

        innercode = fund_innercodes[i]
        start_date = start_dates[i]

        sample_size = sample_sizes[i]

        logger.info('%s is cal' % str(innercode))
        # fund_ret = get_fund_ret_by_fund(secucode)

        fund_ret = get_priv_funds_index_weekly_return(innercode, sdate, edate)
        if len(fund_ret) < 1:
            # continue
            return

        # 获取子基金数据
        sub_fund_ret = get_priv_funds_sub_return_yearly(innercode, edate)


        fund_ret = fund_ret[["index_code", "end_date", "close", "growth_rate"]].rename(
            columns={'growth_rate': 'fund_return', 'close': 'complexnv'})
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期

        edate_time = pd.to_datetime(edate)
        this_week_first_day = edate_time - dt.timedelta(days=edate_time.weekday())
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))

        ## 指标计算
        try:
            indicators = cal_all_indicators_index_yearly(edate, fund_ret, periods, risk_rate, this_year_first_day,
                                                  this_week_first_day, start_date, sub_fund_ret, sample_size)
            indicators['code'] = innercode
            indicators['period'] = 'year'
            indicators['end_date'] = np.nan
            tmp = indicators[['code', 'end_date', 'year', 'is_annual'] + indicators_list + ['period']]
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

    out = out.drop_duplicates(subset=['code', 'period'])

    # 指标去极值
    out = no_extreme(out, col=indicators_list)

    out_o = out.astype('object')

    DbHandleUtil.save('pf_index_indicators', out_o, 'priv_fund', False, ext_sql="""delete from pf_index_indicators where year = %s
            """ % (year))

    return {'if_success': 'success'}

def save_indicators_mid(request_id, type,edate):
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens', 'week_miss_rate']
    fund_all_dx = fund_pool_rank_priv(edate)
    fund_all_pj = fund_pool_rank_priv_pj(edate)

    if fund_all_dx is None and fund_all_pj is None:
        return {'if_success': 'no data'}

    fund_all = pd.concat([fund_all_pj, fund_all_dx])
    fund_indicators = readData(edate)
    # fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    # fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    # fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    # for i in ["interval_return", "volatility"]:
    category_dict = {'class_type': 1, 'vol_type': 2}
    for category in ['class_type', 'vol_type']:
        try:
            print("------" + category + "------")
            if 'fund_type' in fund_all.columns:
                fund_all.drop('fund_type', axis=1, inplace=True)
            fund_all = fund_all.rename(columns={category: 'fund_type'})
        except Exception as e:
            continue
        for i in indicators_list:
            print(i)
            start = datetime.now()  # 程序开始时间,单位为秒

            ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名

            end = datetime.now()
            run_time = end - start  # 程序的运行时间
            print("--计算指标排名run_time:", run_time)
            # 需优化
            for num in range(len(ret)):
                if num == 0:
                    out = ret[num].copy()
                else:
                    out = out.merge(ret[num].iloc[:, [0, 5, 6, 7]].copy(), on='innercode', how='left')
                    # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
            # out = out.rename(columns={'first_class_type': 'fund_type'})
            out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
            out['category'] = category_dict[category]
            #out['update_time'] = dt.datetime.now()
            #out['jsid'] = 1
            # if i != 'interval_return':
            #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
            out_o = out.astype('object')
            # if i == "week_miss_rate":
            start = datetime.now()  # 程序开始时间,单位为秒
            DbHandleUtil.save('pf_' + i, out_o, 'priv_fund',False)
            #engine = create_engine('mysql+pymysql://zhijun:shzq-123@10.2.1.169:3306/priv_fund?charset=utf8')
            #out.to_sql('pf_' + i, engine, if_exists='append', index=False, chunksize=10000)

            end = datetime.now()
            run_time = end - start  # 程序的运行时间
            print("--保存入库run_time:", run_time)
            # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
            # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
            #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}
def calculate_fund_indicator_mean(baseDate=dt.datetime.today(),category=1,source=3):
    # indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                   'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                   'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
    #                   'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                   'treynor', 'var', 'm2', 'new_high_probability', 'jensens']  #'week_miss_rate'

    indicator_list = [
     'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility', 'non_volatility',
     'sharpe',
     'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
     'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
     'maximum_drawdown_recovery_months_number',
     'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar', 'non_calmar',
     'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
     'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level', 'ex_positive_ratio',
     'ex_positive_level', 'new_high_num', 'new_high_probability']

    fund_types = get_class_type_category(category,source)
    fund_types = fund_types['fund_type'].tolist()
    dfs = list()
    nan_list = list()
    #for indicator in ["interval_return", "volatility"]:
    for indicator in indicator_list:
        dfs2 = list()
        logger.info(indicator)
        for fund_type in fund_types:
            logger.info(fund_type)
            df = get_fund_indicator_by_type_date_category(indicator, fund_type, baseDate, category, source)
            df = df.replace({None: np.nan})
            if df.empty:
                nan_list.append(indicator)
                continue
            column_list = list(set(df.columns) - set(['end_date', 'fund_type','source']))
            end_date = df['end_date'].iloc[0]
            indicator_value = df.groupby('fund_type')[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars='fund_type',
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
            indicator_value['end_date'] = end_date
            indicator_value['category'] = category
            indicator_value['source'] = source
            dfs2.append(indicator_value)
        try:
            dfs2 = pd.concat(dfs2, ignore_index=True, sort=False)
        except:
            continue
        dfs.append(dfs2)
    if len(dfs) > 0:
        indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                             on=['fund_type', 'period', 'end_date', 'category','source'], how='outer'), dfs)

        # if len(nan_list) > 0:
        #     indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
        DbHandleUtil.save('pf_indicator_mean', indicator_mean, 'priv_fund',False)

        return {'if_success': 'success'}
    else:
        return {'if_success': 'no data'}


def calculate_fund_return_risk_rank(baseDate=dt.datetime.today(),category=1,source=3):
    # 这个表每天全量更新，跑历史数据入库没意义，只用于读取数据用
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    return_names = ['interval_return_{i}'.format(i=i) for i in periods]
    risk_names = ['volatility_{i}'.format(i=i) for i in periods]
    rank_queries = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in periods]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in periods]
    return_rank = get_priv_fund_return_day(return_names, rank_queries, baseDate,category,source)
    risk_rank = get_priv_fund_risk_day(risk_names, rank_queries,baseDate,category,source)
    return_rank_new, risk_rank_new = [], []
    for i in range(len(periods)):
        return_rank_temp = return_rank[['innercode', 'end_date','category','source', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_by_type'})
        return_rank_temp['period'] = periods[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_by_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['innercode', 'end_date','category','source', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'volatility',
                                                        rank_class_names[i]: 'risk_rank_by_type'})
        risk_rank_temp['period'] = periods[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['volatility'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('volatility').reset_index(drop=True)
        risk_rank_temp['risk_rank_by_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['innercode', 'end_date', 'period','category','source'], how='outer')
    DbHandleUtil.save('pf_return_risk_rank', rank_new, 'priv_fund',False)
    return {'if_success': 'success'}


## 实时估值计算入库程序
def save_fund_estimate(request_id, type,baseDate=dt.datetime.today()):
    edate = str(baseDate)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)

    res=save_fund_estimate_value(tradingDay_2, tradingDay_1)
    DbHandleUtil.save('fund_estimate_value', res, 'jywinnet', False)
    return {'if_success': 'success'}

def calculate_fund_indicators_priv(request_id, type ,edate=None):
    if edate is None:
        #重算最近两个周末，获取最近两个周的最后一个工作日
        Runday = dt.datetime.today()
        RundayString = str(Runday)[:10]
        date_list=get_last_weekend(RundayString,2)
        if len(date_list)>0:
            for c_date in date_list:
                result = calculate_fund_indicators(c_date)
                if result["if_success"] == 'no data':
                    continue
                    #return result
                for source in [1, 2, 3]:
                    for category in [1, 2]:
                        calculate_fund_indicator_mean(c_date,category,source)
                        calculate_fund_return_risk_rank(c_date,category,source)
    else:
        result = calculate_fund_indicators(edate)
        if result["if_success"] == 'no data':
            return result
        for source in [1, 2, 3]:
            for category in [1, 2]:
                calculate_fund_indicator_mean(edate, category, source)
                calculate_fund_return_risk_rank(edate, category, source)

def calculate_fund_indicators_priv_by_date(request_id, type,date):
    #重算指定日期
    calculate_fund_indicators(date)
    for source in [1, 2, 3]:
        for category in [1, 2]:
            calculate_fund_indicator_mean(date, category, source)
            calculate_fund_return_risk_rank(date, category, source)


def pivot_index_return_pri(edate):
    ret = get_pivot_index_return_pri(edate)
    if len(ret) == 0:
        return {'if_success': 'no data'}
    DbHandleUtil.save('pf_interval_return_index', ret, 'priv_fund', False)
    return {'if_success': 'success'}

def calculate_fund_index_indicators_priv(request_id, type, end_date=None):
    #c_date = '2019-07-12'
    if end_date is None:
        #重算最近两个周末，获取最近两个周的最后一个工作日
        Runday = dt.datetime.today()
        RundayString = str(Runday)[:10]
        date_list=get_last_weekend(RundayString,3)
        if len(date_list)>0:
            for c_date in date_list:
                logger.info("calculate_fund_index_indicators")
                # 周频数据
                calculate_fund_index_indicators(c_date)

                logger.info("calculate_fund_indicators_yearly")
                # 上一年度数据，补数据时候要注意日期
                calculate_fund_indicators_yearly(c_date)

                logger.info("pivot_index_return_pri")
                # 行转列
                pivot_index_return_pri(c_date)
    else:
        logger.info("calculate_fund_index_indicators")
        # 周频数据
        calculate_fund_index_indicators(end_date)

        logger.info("calculate_fund_indicators_yearly")
        # 上一年度数据，补数据时候要注意日期
        calculate_fund_indicators_yearly(end_date)

        logger.info("pivot_index_return_pri")
        # 行转列
        pivot_index_return_pri(end_date)

        return {'if_success': 'success'}



if __name__ == '__main__':
    #calculate_fund_index_indicators("2025-03-14")
    # save_data()
    # print("V")
    #calculate_fund_indicator_hist_ranking()
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    #发版时候补数据
    #for c_date in ['2025-11-08','2024-11-01','2023-10-25','2022-10-18','2021-10-11','2020-10-04','2019-10-05','2018-10-05','2017-10-05','2016-10-05']:
    #    print(c_date)
    #    calculate_fund_indicators_yearly(c_date,False)

    # calculate_fund_index_indicators_priv("", "type")

    #优先计算区间收益率，风险收益指标，然后才是指数
    # arguments = sys.argv
    # dateList = arguments[1:]

    calculate_fund_indicators('2026-01-16')
    #for c_date in ['2024-11-08','2024-11-01','2024-10-25','2024-10-18','2024-10-11']:
    #    calculate_fund_indicators(c_date)

    #c_date = '2024-06-21'#'2024-07-19'
    #for source in [1, 2, 3]:
    #    for category in [1, 2]:
    #        calculate_fund_indicator_mean(c_date, category, source)
    #        calculate_fund_return_risk_rank(c_date, category, source)

    # calculate_fund_index_indicators_priv('request_id', 'type', end_date='2026-01-16')



    # 周频数据
    # calculate_fund_index_indicators('2026-01-16')

    # 上一年度数据，补数据时候要注意日期
    #calculate_fund_indicators_yearly('2025-03-01')

    # 行转列
    #pivot_index_return_pri(c_date)



    #res=calculate_fund_indicators_priv("request_id", "type","2024-07-25")
    # 示例
    # list_of_numbers = [3, 7, 9, 10, 12, 16]
    # #list_1 = [random.randint(1, 10) for _ in range(10)]
    # list_1 = [11]
    # list_of_numbers = [random.randint(1, 10) for _ in range(10)]
    # print(list_of_numbers)
    # number =  0.12
    # count=len(list_of_numbers)
    #
    # for number in list_1:
    #     rank=find_rank(number, list_of_numbers,True)
    #     print(f"The rank of {number} is {rank}/{count}")  # 输出: The rank of 9 is 3

    #save_fund_estimate("2024-07-05")
    # for c_date in ['2024-06-14','2024-06-21','2024-06-28']:
    #     #calculate_fund_indicators(c_date)
    #     save_indicators_mid("request_id", "type",c_date)
    #     #calculate_fund_indicators_weekend("request_id", "type")
    #     for i in [1,2]:
    #         calculate_fund_indicator_mean(c_date,i)
    #         calculate_fund_return_risk_rank(c_date,i)


    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")


