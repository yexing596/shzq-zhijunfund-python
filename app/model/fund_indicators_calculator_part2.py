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

def calculate_fund_missing_rate(fundnv, b_mark):
    """
    筛选基金，将净值发布异常的基金剔除，保留正常发布净值
    的开放式基金；

    Parameters
    ----------
    fundpool : DataFrame
        DESCRIPTION.全基金池信息
    fundnv : DataFrame
        DESCRIPTION.全部基金净值信息
    b_mark : DataFrame
        DESCRIPTION.业绩基准，一般为沪深300指数行情数据

    Returns
    -------
    fund_unus : list
        DESCRIPTION.异常基金代码列表
    fund_regular : list
        DESCRIPTION.正常基金代码列表
    fund_data_less_stat : DataFrame
        DESCRIPTION.基金净值缺失统计表

    """

    jy = b_mark[['end_date', 'close']]
    jy = jy.rename(columns={'end_date': 'jy_date'})
    fund_date_lst = fundnv.end_date.tolist()
    s_day = fund_date_lst[0]
    e_day = fund_date_lst[-1]
    jy_fund = jy[(jy['jy_date'] >= s_day) & (jy['jy_date'] <= e_day)]
    if jy_fund.empty:
        return 1
    fund_actual_length = len(jy_fund)
    ret = pd.merge(jy_fund, fundnv, left_on='jy_date', right_on='end_date', how='outer')
    fund_less = len(ret[ret['fund_return'].isnull()])
    missing_rate = fund_less / fund_actual_length

    return missing_rate


def cal_all_indicators(lastday, fund_ret, periods, b_mark, risk_rate, this_year_first_day,
                       this_week_first_day, start_date, if_convert,b_mark_fix=None,fund_ret_mf=None):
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
            s_time = start_date # + relativedelta(days=1)
        else:
            s_time = lastday - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        if not if_convert:
            before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
            if not pd.isnull(before_s):
                before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
            else:
                before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]
            #end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            try:
                end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            except Exception as e:
                logger.info("计算指标发现异常:"+fund_ret.secucode.tolist()[-1])
                logger.info("计算指标发现异常："+str(e))
                return

        day_num = (e - s).days + 1
        if b_mark is not None and len(b_mark) > 0:
            benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                                   & (b_mark['end_date'] <= lastday)]
            #count = len(benchmark_net)
            #benchmark_net 中的InnerCode不为NULL
            #benchmark_net = benchmark_net[benchmark_net['InnerCode'].notnull()]
            #count_a = len(benchmark_net)
            #miss_rate = round(1-count_a/count)
            #logger.info("本周期净值缺失率："+str(miss_rate))
            fund = tmp_net[['end_date', 'fund_return']]
            benchmark = benchmark_net[['end_date', 'index_return']]
            fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')
            if fund_benchmark.empty:
                fund_benchmark = tmp_net[['end_date', 'fund_return']]
        else:
            fund_benchmark = tmp_net[['end_date', 'fund_return']]

        #关联无风险收益率
        #risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_daily']]
        fund_benchmark = pd.merge_asof(fund_benchmark, risk_rate, on='end_date')

        #fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.dropna()
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        asset_return_mf = None
        risk_return_mf = None
        if fund_ret_mf is not None:
            tmp_net_mf = fund_ret_mf[(fund_ret_mf['end_date'] >= s_time) & (fund_ret_mf['end_date'] <= lastday)]
            fund_mf = tmp_net_mf[['end_date', 'fund_return']]
            # 关联无风险收益率
            fund_mf = pd.merge_asof(fund_mf, risk_rate, on='end_date')
            fund_mf = fund_mf.dropna()
            fund_mf = fund_mf.sort_values(by='end_date')
            #asset_return_mf = fund_mf['fund_return']
            asset_return_mf = np.exp(fund_mf['fund_return']) - 1
            #risk_return_mf = fund_mf['rate_daily']
            risk_return_mf = np.exp(fund_mf['rate_daily']) - 1

        #只用于上行捕获率、下行捕获率、正收益概率（相对基准）、正回报水平（相对基准）
        fund_benchmark_fix = pd.DataFrame()
        if b_mark_fix is not None:
            # 关联基金收益率
            benchmark_net_fix = b_mark_fix[(b_mark_fix['end_date'] >= s_time) & (b_mark_fix['end_date'] <= lastday)]
            fund = tmp_net[['end_date', 'fund_return']]
            benchmark_fix = benchmark_net_fix[['end_date', 'index_return']]
            fund_benchmark_fix = pd.merge(fund, benchmark_fix, on='end_date', how='inner')

            fund_benchmark_fix = fund_benchmark_fix.dropna()
            fund_benchmark_fix = fund_benchmark_fix.sort_values(by='end_date')

            asset_return_fix = np.exp(fund_benchmark_fix['fund_return']) - 1
            index_return_fix = np.exp(fund_benchmark_fix['index_return']) - 1

        #if len(fund_benchmark) >= 1:
        if len(tmp_net) >= 1:
            #day_11 = fund_benchmark.end_date.tolist()[-1]
            day_11 = tmp_net.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if start_date <= s_time:
            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            interest_return = fund_benchmark['rate_daily']

            if if_convert:
                interval_return = calculate_interval_return(asset_return_log)
            else:
                interval_return = end_nv / before_nv - 1

            # annual_return = calculate_annual_return(asset_return_log, day_num)
            annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1
            # index_annual_return_ = calculate_annual_return(index_return_log, day_num)
            if len(asset_return) > 0:
                if fund_ret_mf is not None:
                    volatility = calculate_annualized_volatility(asset_return_mf, freq='daily')
                    non_volatility = calculate_volatility(asset_return_mf)
                    non_sharpe = calculate_shape_single(asset_return_mf, risk_return_mf)
                    sharpe = calculate_annualized_shape_single(asset_return_mf, risk_return_mf, freq='daily')
                else:
                    volatility = calculate_annualized_volatility(asset_return, freq='daily')
                    non_volatility = calculate_volatility(asset_return)
                    non_sharpe = calculate_shape_single(asset_return, interest_return)
                    sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='daily')
                #index_volatility = calculate_annualized_volatility(index_return, freq='daily')
                #ex_volatility = calculate_ex_annualized_volatility(asset_return, index_return, freq='daily')

                down_std = calculate_annualized_downside_volatility_single(asset_return, interest_return, freq='daily')
                non_down_std = calculate_downside_volatility_single(asset_return, interest_return)
                #ex_down_std = calculate_ex_downside_volatility(asset_return, index_return, freq='daily',interests=interest)

                maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log]))


                #maximum_return = calculate_maximum_return(asset_return_log)
                maximum_drawdown_recovery_days_number = calculate_maximum_drawdown_recovery_days_number(fund_benchmark[['end_date','fund_return']])
                maximum_drawdown_recovery_weeks_number = calculate_maximum_drawdown_recovery_weeks_number(fund_benchmark[['end_date','fund_return']])
                maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(fund_benchmark[['end_date','fund_return']])

                sortino = calculate_annualized_sortino_single(asset_return, interest_return, freq='daily')
                non_sortino = calculate_sortino_single(asset_return, interest_return)

                calmar = calculate_annualized_calmar(asset_return_log, day_num)
                non_calmar = calculate_calmar(asset_return_log)

                positive_ratio, positive_level = calculate_positive_ratio(asset_return)

                # new_high_num, new_high_probability = calculate_new_high_num(asset_return_log if p == 'all' else asset_return_log[1:])
                new_high_num, new_high_probability = calculate_new_high_num(asset_return_log)
            else:
                volatility = np.nan
                non_volatility = np.nan
                sharpe = np.nan
                non_sharpe = np.nan
                down_std = np.nan
                non_down_std = np.nan
                maximum_drawdown = np.nan
                maximum_drawdown_recovery_days_number = np.nan
                maximum_drawdown_recovery_weeks_number = np.nan
                maximum_drawdown_recovery_months_number = np.nan
                sortino = np.nan
                non_sortino = np.nan
                calmar = np.nan
                non_calmar = np.nan
                positive_ratio = np.nan
                positive_level = np.nan
                new_high_num = np.nan
                new_high_probability = np.nan


            #这些指标是基于市场指数计算
            capture_rate_upside = get_capture_rate(fund_benchmark_fix, upside=True)
            capture_rate_downside = get_capture_rate(fund_benchmark_fix, upside=False)

            ex_positive_ratio, ex_positive_level = calculate_ex_positive_ratio(asset_return_fix, index_return_fix)

            #if b_mark is not None and len(b_mark) > 0:
            if fund_benchmark is not None and len(fund_benchmark) > 0 and 'index_return' in fund_benchmark.columns:
                index_return_log = fund_benchmark['index_return']
                index_return = np.exp(fund_benchmark['index_return']) - 1

                #原始收益率序列，用于计算基准收益率和超额收益率
                index_return_log_orig = benchmark['index_return']
                index_return_orig = np.exp(benchmark['index_return']) - 1

                #基准收益率
                interval_index_return = calculate_interval_return(index_return_log_orig)
                index_annual_return = (1 + interval_index_return) ** (1 / (day_num / 365)) - 1

                #ex_interval_return = calculate_ex_return(asset_return_log, index_return_log)
                #ex_annual_return = calculate_ex_annual_return(asset_return_log, index_return_log, day_num)

                ex_interval_return = interval_return - interval_index_return
                ex_annual_return = annual_return - index_annual_return

                jensens = calculate_annualized_jensens_alpha_single(asset_return, index_return, interest_return,
                                                                    freq='daily')
                non_jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return)
                # jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily', interests=interest)

                alpha, beta = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq='daily')
                # alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='daily', interests=interest)

                # treynor = calculate_treynor(asset_return, beta_, freq='daily', interests=interest)

                treynor = calculate_annualized_treynor_single(asset_return, index_return, interest_return, freq='daily')
                non_treynor = calculate_treynor_single(asset_return, index_return, interest_return)

                tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='daily')
                non_tracking_error = calculate_tracking_error(asset_return, index_return)

                # information_ratio = (annual_return_ - index_annual_return_) / tracking_error
                # information_ratio = calculate_information_ratio(asset_return, index_return, freq='daily')
                information_ratio = calculate_annualized_information_ratio(asset_return, index_return, freq='daily')
                non_information_ratio = calculate_information_ratio(asset_return, index_return)

                # m2 = interest + (annual_return_ - interest) * index_volatility_ / volatility_
                m2 = calculate_m2(asset_return, index_return, interest_return, day_num, freq='daily')



            else:
                ex_interval_return = np.nan
                ex_annual_return = np.nan
                jensens = np.nan
                non_jensens = np.nan
                alpha = np.nan
                beta = np.nan
                treynor = np.nan
                non_treynor = np.nan
                tracking_error = np.nan
                non_tracking_error = np.nan
                information_ratio = np.nan
                non_information_ratio = np.nan
                m2 = np.nan

                # if b_mark_fix is not None and len(b_mark_fix) > 0:
                #     fund_benchmark = fund_benchmark_fix
                #     capture_rate_upside = get_capture_rate(fund_benchmark, upside=True)
                #     capture_rate_downside = get_capture_rate(fund_benchmark, upside=False)
                # else:
                #     capture_rate_upside = np.nan
                #     capture_rate_downside = np.nan
                #
                # ex_positive_ratio = np.nan
                # ex_positive_level = np.nan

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

            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)

    result.columns = ['end_date',
                    'interval_return','annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility', 'non_volatility', 'sharpe',
                    'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                    'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                    'maximum_drawdown_recovery_months_number',
                    'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar', 'non_calmar',
                    'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                    'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level', 'ex_positive_ratio',
                    'ex_positive_level', 'new_high_num', 'new_high_probability',
                      'period','period_start']
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens']
    return result


def cal_all_indicatorsc(lastday, fund_ret, periods, b_mark, this_year_first_day,
                       this_week_first_day, start_date, if_convert):
    res = list()
    for p in periods:
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = start_date + relativedelta(days=1)
        else:
            s_time = lastday - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')
        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if start_date < s_time:
            asset_return = fund_benchmark['fund_return']

            volatility_ = calculate_annualized_volatility(asset_return, freq='daily')
            non_volatility = calculate_volatility(asset_return)
            ret.append(day_11)
            ret.append(volatility_)
            ret.append(non_volatility)
            ret.append(p)
            ret.append(s_time)
            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            ret.append(s_time)
            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date',  'volatility', 'non_volatility', 'period',
                      'period_start']
    return result

# def cal_return_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day, week_first_day):
#
#     res = list()
#     for p in periods:
#         if p == 'thisyear':
#             s_time = parser.parse(this_year_first_day)
#         elif p == 'week':
#             s_time = parser.parse(week_first_day)
#         elif p == 'all':
#             s_time = fund_ret['end_date'].min()
#         else:
#             s_time = lastday - relativedelta(months=p)
#         # 基金最早的一个净值日期要小于时段的起始日期，而且基金最近14天内要公布过净值
#         tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
#         s = tmp_net['end_date'].min()
#         e = tmp_net['end_date'].max()
#         day_num = (e - s).days
#
#         benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
#                                & (b_mark['end_date'] <= lastday)]
#         fund = tmp_net[['end_date', 'fund_return']]
#         benchmark = benchmark_net[['end_date', 'index_return']]
#         fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
#         fund_benchmark = fund_benchmark.sort_values(by='end_date')
#         if len(fund_benchmark) >= 1:
#             day_11 = fund_benchmark.end_date.tolist()[-1]
#         else:
#             day_11 = np.nan
#         if p in ['week', 1, 'all']:
#             p1 = 0  # 如果时间区间是近1周或者近1月，只要有1个数据点就计算
#         elif p == 'thisyear':
#             p1 = int((dt.datetime.today() - parser.parse(this_year_first_day)).days / 31)
#             # 如果时间区间是今年以来，需满足数据点的个数大于今年以来足月份数中80%的交易日
#         else:
#             p1 = p
#             # 如果时间区间是其他月份数，需满足数据点的个数大于月份数中80%的交易日
#         ret = list()
#         if len(fund_benchmark) >= (p1 * 4 * 0.8 + 2):
#             asset_return = fund_benchmark['fund_return']
#             index_return = fund_benchmark['index_return']
#             merged_asset_return = asset_return[1:]
#             merged_index_return = index_return[1:]
#             interval_return_ = calculate_interval_return(merged_asset_return)
#             ex_interval_return_ = calculate_ex_return(merged_asset_return, merged_index_return)
#             annual_return_ = calculate_annual_return(merged_asset_return, day_num)
#             ex_annual_return_ = calculate_ex_annual_return(merged_asset_return, merged_index_return, day_num)
#             maximum_drawdown_ = calculate_maximum_drawdown(merged_asset_return)
#             maximum_return_ = calculate_maximum_return(merged_asset_return)
#
#             ret.append(day_11)
#             ret.append(interval_return_)
#             ret.append(ex_interval_return_)
#             ret.append(annual_return_)
#             ret.append(ex_annual_return_)
#             ret.append(maximum_drawdown_)
#             ret.append(maximum_return_)
#             ret.append(p)
#             res.append(ret)
#         else:
#             ret.append(day_11)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(p)
#             res.append(ret)
#
#     result = pd.DataFrame(res)
#     result.columns = ['end_date', 'interval_return', 'ex_interval_return',
#                       'annual_return', 'ex_annual_return', 'maximum_drawdown', 'maximum_return', 'period']
#
#     return result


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


def calculate_indicator_ranking(indicator, fund_all, fund_indicators):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    col = ['secucode', 'end_date', 'period', 'period_start', 'change_date']
    col.append(indicator)
    tmp = fund_indicators[col]
    # tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['secucode', 'fund_type']].merge(tmp, on='secucode')
    ret = list()
    for idx, group_ in tmp.groupby(['fund_type', 'period']):
        temp = group_.copy()
        temp_rank = temp[temp['period_start'] >= temp['change_date']]
        temp_no_rank = temp[temp['period_start'] < temp['change_date']]
        if indicator not in ['volatility', 'non_volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                             'down_std', 'ex_down_std', 'tracking_error']:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=False)
        else:
            temp_rank['rank'] = temp_rank.loc[:, indicator].rank(method='min', ascending=True)
        temp_rank['count'] = len(temp_rank.dropna())
        temp_no_rank['rank'] = np.nan
        temp_no_rank['count'] = np.nan
        temp_all = temp_rank.append(temp_no_rank)
        ret.append(temp_all)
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
        p_tmp = p_tmp.drop(['period', 'period_start', 'change_date'], axis=1)
        ret.append(p_tmp)

    return ret


def calculate_fund_indicators(request_id, type):
    ### 定义变量
    # 指标
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    # 数据加载区间
    today = dt.datetime.today()
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    # second_class_types = fund_all['second_class_type'].tolist()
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

    for i in np.arange(len(fund_all)):
        logger.info(i)
        secucode = fund_secucodes[i]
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
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            continue
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        if lastday < threshold_date:
            continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                        this_week_first_day, start_date, if_convert)
        indicators['secucode'] = secucode
        tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
        out.append(tmp)

    out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        # if i != 'interval_return':
        #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        DbHandleUtil.save('mf_' + i, out_o)
        # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
        # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
        #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}

def calculate_fund_indicators_new(request_id, type):
    ### 定义变量
    # 旧指标
    # indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                    'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                    'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
    #                    'information_ratio',
    #                    'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                    'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

    indicators_list = [
     'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility', 'non_volatility',
     'sharpe',
     'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
     'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
     'maximum_drawdown_recovery_months_number',
     'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor', 'calmar', 'non_calmar',
     'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
     'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level', 'ex_positive_ratio',
     'ex_positive_level', 'new_high_num', 'new_high_probability']

    # 获取基金池时间
    equity_benchmark = '000300'
    fi_benchmark = 'H11001'

    #上行捕获率、下行捕获率的市场指数取值：对债券基金、QDII基金-QDII债券基金、封闭式基金-封闭式债券基金，取“H11001 中证全债”，其他类型取“000985 中证全指”
    bond_benchmark = 'H11001' #'CBA00201'
    other_benchmark = '000985'

    # 数据加载区间
    today = dt.datetime.today()
    #today = pd.to_datetime('2024-10-19')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]
    #edate = "2023-11-20"
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['all','week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    # 20251201 考虑到运行时间比较长，将原任务拆分为2个，第二个取InnerCode大于等于410000的基金（共12263个）
    fund_all = fund_all[fund_all['innercode'] >= 410000]
    logger.info(f'[part2] fund_all: {len(fund_all)}')

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    bond_index_price = get_index_price_from_daily_quote(bond_benchmark, sdate, edate)
    bond_b_mark = get_index_return(bond_index_price)
    bond_b_mark = bond_b_mark.rename(columns={'log_return': 'index_return'})

    other_index_price = get_index_price_from_daily_quote(other_benchmark, sdate, edate)
    other_b_mark = get_index_return(other_index_price)
    other_b_mark = other_b_mark.rename(columns={'log_return': 'index_return'})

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

    fund_all = fund_all.rename(columns={'third_class_type': 'fund_type'})
    # 获取转型数据
    hist_converts = get_all_hist_convert()
    hist_converts = hist_converts.sort_values(by=['innercode', 'start_date'])
    hist_converts = hist_converts.drop_duplicates(subset=['innercode'], keep='last')
    hist_converts = hist_converts.merge(fund_all[['secucode', 'innercode']], how='left')
    # hist_converts = hist_converts[~hist_converts['secucode'].isnull()]
    hist_converts = hist_converts.rename(columns={'start_date': 'change_date'})
    hist_converts = hist_converts[['secucode', 'change_date']].reset_index(level=0, drop=True)

    # QDII计算T-2个交易日的数据；FOF计算T-3个交易日的数据；其他类型计算T-1个交易日的数据；
    # 获取最近一个交易日，FOF类型减3，QD类型减2天，其他类型减一天
    # edate为当天的日期

    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)
    #tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(edate, 3)
    #tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(edate, 4)
    lastDay = today.date() - relativedelta(days=1)

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        second_class_type = second_class_types[i]
        third_class_type = third_class_types[i]
        first_class_code = first_class_codes[i]
        start_date = start_dates[i]
        fund_change = hist_converts[hist_converts['secucode'] == secucode]
        if not fund_change.empty:
            if_convert = True
        else:
            if_convert = False
        logger.info('%s is cal' % str(secucode))
        # fund_ret = get_fund_ret_by_fund(secucode)
        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            #continue
            return

        ##避免周末重复计算，增加如下逻辑：当前日期-上一个交易日大于2，并且前一天没数据（有的货基有公布周末净值），则跳过
        # if (today - tradingDay_1).days > 1 and len(fund_ret[fund_ret["end_date"] == lastDay]) == 0:
        #     logger.info('重复计算，跳过')
        #     continue

        if first_class_code == 15:
            #FOF基金如果T-3当天有数据，则截取开始日期到tradingDay_3，否则跳过
            if len(fund_ret[fund_ret["end_date"] == tradingDay_3]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_3]
        elif first_class_code == 14:
            # QDII基金如果T-2当天有数据，则截取开始日期到tradingDay_2，否则跳过
            if len(fund_ret[fund_ret["end_date"] == tradingDay_2]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_2]
        else:
            #其他类型计算T - 1个交易日的数据
            if len(fund_ret[fund_ret["end_date"] == tradingDay_1]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_1]
                # 货币基金，优化波动率与夏普比率算法
                # ①波动率改为计算近7日年化收益率（MF_MFNetValue.LatestWeeklyYield）的波动率;
                # ②夏普比率改为（近7日年化收益率 - 无风险收益率的年化利率） / 近7日年化收益率标准差；
                # 新增一个df，记录货币基金7日年化收益率
                if third_class_type == '货币市场基金':
                    fund_ret_mf = get_LatestWeeklyYield_by_period(innercode, start_date, tradingDay_1) #2518
                    if len(fund_ret_mf) == 0:
                        fund_ret_mf["InnerCode"] = innercode
                        fund_ret_mf["end_date"] = start_date
                        fund_ret_mf["fund_return"] = 0
                        fund_ret_mf = pd.DataFrame(fund_ret_mf, index=[0])
                    else:
                        fund_ret_mf = fund_ret_mf.reset_index(level=0, drop=True)
                        if np.isnan(fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'].tolist()[0]):
                            fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'] = 0

        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        #fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        if lastday < threshold_date:
            #continue
            return
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        #if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
        #    b_mark = fi_b_mark
        #else:
        #    b_mark = equity_b_mark

        #(3)上行捕获率、下行捕获率的市场指数取值：对债券基金、QDII基金-QDII债券基金、封闭式基金-封闭式债券基金，取“CBA00201 中债-综合财富指数”，其他类型取“000985 中证全指”
        if first_class_type == '债券基金' or second_class_type in ('QDII债券基金', '封闭式债券基金'):
            b_mark_fix = bond_b_mark
        else:
            b_mark_fix = other_b_mark

        b_mark = get_benchmark_daily_return(innercode, sdate, edate)
        # if missing_rate < 0.15:
        ## 指标计算
        try:
            indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, risk_rate, this_year_first_day,
                                            this_week_first_day, start_date, if_convert,b_mark_fix,fund_ret_mf=fund_ret_mf)
            indicators['secucode'] = secucode
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            return

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 2)) as executor:
        temp = list(executor.map(calFundIndicators, [ i for i in np.arange(len(fund_all))]))

    out = pd.concat([df for df in temp])

    #out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    #fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    #for i in ["interval_return", "volatility"]:
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        # if i != 'interval_return':
        #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        #print("V")
        DbHandleUtil.save('mf_' + i, out_o)
        # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
        # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
        #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}

def calculate_fund_indicators_new_test(request_id, type):
    ### 定义变量
    # 指标
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    # 数据加载区间
    today = dt.datetime.today()
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]
    #edate = "2023-11-20"
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    fund_innercodes = fund_all['innercode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    first_class_codes = fund_all['first_class_code'].tolist()
    # second_class_types = fund_all['second_class_type'].tolist()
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

    # QDII计算T-2个交易日的数据；FOF计算T-3个交易日的数据；其他类型计算T-1个交易日的数据；
    # 获取最近一个交易日，FOF类型减3，QD类型减2天，其他类型减一天
    # edate为当天的日期

    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)
    #tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(edate, 3)
    #tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(edate, 4)
    lastDay = today.date() - relativedelta(days=1)

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        third_class_type = third_class_types[i]
        first_class_code = first_class_codes[i]
        start_date = start_dates[i]
        fund_change = hist_converts[hist_converts['secucode'] == secucode]
        if not fund_change.empty:
            if_convert = True
        else:
            if_convert = False
        logger.info('%s is cal' % str(secucode))
        # fund_ret = get_fund_ret_by_fund(secucode)
        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            #continue
            return

        ##避免周末重复计算，增加如下逻辑：当前日期-上一个交易日大于2，并且前一天没数据（有的货基有公布周末净值），则跳过
        # if (today - tradingDay_1).days > 1 and len(fund_ret[fund_ret["end_date"] == lastDay]) == 0:
        #     logger.info('重复计算，跳过')
        #     continue

        if first_class_code == 15:
            #FOF基金如果T-3当天有数据，则截取开始日期到tradingDay_3，否则跳过
            if len(fund_ret[fund_ret["end_date"] == tradingDay_3]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_3]
        elif first_class_code == 14:
            # QDII基金如果T-2当天有数据，则截取开始日期到tradingDay_2，否则跳过
            if len(fund_ret[fund_ret["end_date"] == tradingDay_2]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_2]
        else:
            #其他类型计算T - 1个交易日的数据
            if len(fund_ret[fund_ret["end_date"] == tradingDay_1]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_1]
                # 货币基金，优化波动率与夏普比率算法
                # ①波动率改为计算近7日年化收益率（MF_MFNetValue.LatestWeeklyYield）的波动率;
                # ②夏普比率改为（近7日年化收益率 - 无风险收益率的年化利率） / 近7日年化收益率标准差；
                # 新增一个df，记录货币基金7日年化收益率
                if third_class_type == '货币市场基金':
                    fund_ret_mf = get_LatestWeeklyYield_by_period(innercode, start_date, tradingDay_1) #2518
                    if len(fund_ret_mf) == 0:
                        fund_ret_mf["InnerCode"] = innercode
                        fund_ret_mf["end_date"] = start_date
                        fund_ret_mf["fund_return"] = 0
                        fund_ret_mf = pd.DataFrame(fund_ret_mf, index=[0])
                    else:
                        fund_ret_mf = fund_ret_mf.reset_index(level=0, drop=True)
                        if np.isnan(fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'].tolist()[0]):
                            fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'] = 0

        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        if lastday < threshold_date:
            #continue
            return
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        try:
            indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                            this_week_first_day, start_date, if_convert, fund_ret_mf=fund_ret_mf)
            indicators['secucode'] = secucode
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            return


    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 2)) as executor:
        temp = list(executor.map(calFundIndicators, [ i for i in np.arange(len(fund_all))]))

    out = pd.concat([df for df in temp])

    #out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    #fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    #for i in ["interval_return", "volatility"]:
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        # if i != 'interval_return':
        #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        #print("V")
        DbHandleUtil.save('mf_' + i, out_o,'tmp')
        # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
        # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
        #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}


def calculate_fund_indicators_by_date(baseDate):
    ### 定义变量
    # 指标
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'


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
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    fund_innercodes = fund_all['innercode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    first_class_codes = fund_all['first_class_code'].tolist()
    # second_class_types = fund_all['second_class_type'].tolist()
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

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        first_class_type = first_class_types[i]
        third_class_type = third_class_types[i]
        first_class_code = first_class_codes[i]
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
            #continue
            return

        ##当天没数据，则跳过
        if len(fund_ret[fund_ret["end_date"] == edate]) == 0:
            #continue
            return


        # 货币基金，优化波动率与夏普比率算法
        # ①波动率改为计算近7日年化收益率（MF_MFNetValue.LatestWeeklyYield）的波动率;
        # ②夏普比率改为（近7日年化收益率 - 无风险收益率的年化利率） / 近7日年化收益率标准差；
        # 新增一个df，记录货币基金7日年化收益率
        if third_class_type == '货币市场基金':
            fund_ret_mf = get_LatestWeeklyYield_by_period(innercode, start_date, edate) #2518

            if len(fund_ret_mf) == 0:
                fund_ret_mf["InnerCode"] = innercode
                fund_ret_mf["end_date"] = start_date
                fund_ret_mf["fund_return"] = 0
                fund_ret_mf = pd.DataFrame(fund_ret_mf, index=[0])
            else:
                fund_ret_mf = fund_ret_mf.reset_index(level=0, drop=True)
                if np.isnan(fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'].tolist()[0]):
                    fund_ret_mf.loc[fund_ret_mf.index == 0, 'fund_return'] = 0


        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        #if lastday < threshold_date:
        #    continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        try:
            indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                            this_week_first_day, start_date, if_convert, fund_ret_mf=fund_ret_mf)
            indicators['secucode'] = secucode
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            return

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    out = pd.concat([df for df in temp])
    #out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    #fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    #for i in ["interval_return", "volatility"]:
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        # if i != 'interval_return':
        #     out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        #DbHandleUtil.save('mf_' + i + "_test", out_o)
        DbHandleUtil.save('mf_' + i, out_o)
        # out_o = out_o.merge(fund_all[['secucode', 'innercode']], on='secucode', how='left')
        # if i not in ['ex_interval_return', 'maximum_return', 'm2', 'new_high_probability', 'jensens']:
        #     save_to_original_table(out_o, i)

    return {'if_success': 'success'}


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
        calculate_fund_indicators_by_date(baseDate)
        # 风险收益均值
        calculate_fund_indicator_mean_by_date(baseDate)

        # 这个表每天全量更新，跑历史数据入库没意义，只用于读取数据用
        #calculate_fund_return_risk_rank_by_date(baseDate)
        logDict["update_time"] = dt.datetime.now()

        # 记录读取重跑记录表
        DbHandleUtil.save('mf_rerun_log', pd.DataFrame(logDict, index=[0]), 'zhijunfund')



def calculate_fund_indicatorsc(request_id, type):
    ### 定义变量
    # 指标
    indicators_list = ['volatility', 'non_volatility']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    # 数据加载区间
    today = dt.datetime.today()
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    # second_class_types = fund_all['second_class_type'].tolist()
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

    for i in np.arange(len(fund_all)):
        logger.info('{}/{}'.format(i, len(fund_all)))
        secucode = fund_secucodes[i]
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
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            continue
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        # if (today - lastday).days >= 15:
        if lastday < threshold_date:
            continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        indicators = cal_all_indicatorsc(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                        this_week_first_day, start_date, if_convert)
        indicators['secucode'] = secucode
        tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
        logger.info(tmp)
        out.append(tmp)

    out = pd.concat(out)

    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    for i in indicators_list:
        logger.info(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        if i != 'interval_return':
            out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        DbHandleUtil.save('mf_' + i, out_o)


    return {'if_success': 'success'}


def save_to_original_table(df, indicator):
    df = df.rename(columns={indicator + '_thisyear': indicator + str('_0'),
                            indicator + '_week': indicator + str('_0p25'),
                            'rank_thisyear': 'rank_0',
                            'rank_all_num_thisyear': 'rank_all_num_0',
                            'rank_week': 'rank_0p25',
                            'rank_all_num_week': 'rank_all_num_0p25',
                            'secucode': 'SecuCode',
                            'innercode': 'InnerCode',
                            'end_date': 'EndDate'})
    if indicator == 'interval_return':
        df = df.drop([indicator + '_84', 'rank_84', 'rank_all_num_84',
                      indicator + '_120', 'rank_120', 'rank_all_num_120'], axis=1)
    else:
        df = df.drop([indicator + '_84', 'rank_84', 'rank_all_num_84',
                      indicator + '_120', 'rank_120', 'rank_all_num_120', indicator + '_all'], axis=1)
    DbHandleUtil.save('mf_' + indicator + '_1', df)


def calculate_fund_indicator_mean(request_id, type):
    # indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                   'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                   'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
    #                   'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                   'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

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

    today = dt.datetime.today()
    edate = str(today)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)

    #fund_types = get_third_class_type_category()
    fund_types = get_fund_type_category()
    first_codes = fund_types['first_class_code'].tolist()
    fund_types = fund_types['fund_type'].tolist()
    # fund_types = ['股票型', '混合型', '债券型', '指数型', 'QDII', 'FOF', 'ETF联接']
    dfs = list()
    nan_list = list()


    for indicator in indicator_list:
        dfs2 = list()
        logger.info(indicator)
        for i in np.arange(len(fund_types)):
        #for fund_type in fund_types:
            fund_type = fund_types[i]
            fund_code = first_codes[i]

            if fund_code == 15:
                tradeDay = tradingDay_3
            elif fund_code == 14:
                tradeDay = tradingDay_2
            else:
                tradeDay = tradingDay_1
            # logger.info(fund_type)
            df = get_fund_indicator_by_type_date(indicator, fund_type, tradeDay)
            df = df.replace({None: np.nan})
            if df.empty:
                nan_list.append(indicator)
                continue
            column_list = list(set(df.columns) - set(['end_date', 'fund_type']))
            end_date = df['end_date'].iloc[0]
            indicator_value = df.groupby('fund_type')[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars='fund_type',
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
            indicator_value['end_date'] = end_date
            dfs2.append(indicator_value)
        try:
            dfs2 = pd.concat(dfs2, ignore_index=True, sort=False)
        except:
            continue
        dfs.append(dfs2)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                         on=['fund_type', 'period', 'end_date'], how='outer'), dfs)

    # if len(nan_list) > 0:
    #     indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
    DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'zhijunfund')

    return {'if_success': 'success'}

def calculate_fund_indicator_mean_test(request_id, type):
    # indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                   'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                   'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
    #                   'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                   'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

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

    today = dt.datetime.today()
    edate = str(today)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)

    #fund_types = get_third_class_type_category()
    fund_types = get_fund_type_category()
    first_codes = fund_types['first_class_code'].tolist()
    fund_types = fund_types['fund_type'].tolist()
    # fund_types = ['股票型', '混合型', '债券型', '指数型', 'QDII', 'FOF', 'ETF联接']
    dfs = list()
    nan_list = list()


    for indicator in indicator_list:
        dfs2 = list()
        logger.info(indicator)
        for i in np.arange(len(fund_types)):
        #for fund_type in fund_types:
            fund_type = fund_types[i]
            fund_code = first_codes[i]

            if fund_code == 15:
                tradeDay = tradingDay_3
            elif fund_code == 14:
                tradeDay = tradingDay_2
            else:
                tradeDay = tradingDay_1
            # logger.info(fund_type)
            df = get_fund_indicator_by_type_date_test(indicator, fund_type, tradeDay)
            df = df.replace({None: np.nan})
            if df.empty:
                nan_list.append(indicator)
                continue
            column_list = list(set(df.columns) - set(['end_date', 'fund_type']))
            end_date = df['end_date'].iloc[0]
            indicator_value = df.groupby('fund_type')[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars='fund_type',
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
            indicator_value['end_date'] = end_date
            dfs2.append(indicator_value)
        try:
            dfs2 = pd.concat(dfs2, ignore_index=True, sort=False)
        except:
            continue
        dfs.append(dfs2)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                         on=['fund_type', 'period', 'end_date'], how='outer'), dfs)

    # if len(nan_list) > 0:
    #     indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
    DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'tmp')

    return {'if_success': 'success'}

def calculate_fund_indicator_mean_by_date_sp(request_id, type,baseDate):
    calculate_fund_indicator_mean_by_date(baseDate)

def calculate_fund_indicator_mean_by_date(baseDate):
    # indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
    #                   'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
    #                   'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
    #                   'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
    #                   'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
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

    fund_types = get_third_class_type_category()
    fund_types = fund_types['fund_type'].tolist()
    # fund_types = ['股票型', '混合型', '债券型', '指数型', 'QDII', 'FOF', 'ETF联接']
    dfs = list()
    nan_list = list()
    #for indicator in ["interval_return", "volatility"]:
    for indicator in indicator_list:
        dfs2 = list()
        logger.info(indicator)
        for fund_type in fund_types:
            logger.info(fund_type)
            df = get_fund_indicator_by_type_date(indicator, fund_type, baseDate)
            df = df.replace({None: np.nan})
            if df.empty:
                nan_list.append(indicator)
                continue
            column_list = list(set(df.columns) - set(['end_date', 'fund_type']))
            end_date = df['end_date'].iloc[0]
            indicator_value = df.groupby('fund_type')[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars='fund_type',
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
            indicator_value['end_date'] = end_date
            dfs2.append(indicator_value)
        try:
            dfs2 = pd.concat(dfs2, ignore_index=True, sort=False)
        except:
            continue
        dfs.append(dfs2)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                         on=['fund_type', 'period', 'end_date'], how='outer'), dfs)

    # if len(nan_list) > 0:
    #     indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
    DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'zhijunfund')

    return {'if_success': 'success'}


def calculate_fund_return_risk_rank(request_id, type):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    return_names = ['interval_return_{i}'.format(i=i) for i in periods]
    risk_names = ['volatility_{i}'.format(i=i) for i in periods]
    rank_queries = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in periods]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in periods]

    today = dt.datetime.today()
    edate = str(today)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    return_rank = get_non_monetary_fund_return_day(return_names, rank_queries,tradingDay_1)
    risk_rank = get_non_monetary_fund_risk_day(risk_names, rank_queries,tradingDay_1)
    return_rank_new, risk_rank_new = [], []
    for i in range(len(periods)):
        return_rank_temp = return_rank[['secucode', 'end_date', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_by_type'})
        return_rank_temp['period'] = periods[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_by_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['secucode', 'end_date', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'volatility',
                                                        rank_class_names[i]: 'risk_rank_by_type'})
        risk_rank_temp['period'] = periods[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['volatility'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('volatility').reset_index(drop=True)
        risk_rank_temp['risk_rank_by_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['secucode', 'end_date', 'period'], how='outer')
    DbHandleUtil.save('mf_return_risk_rank', rank_new, 'zhijunfund')
    return {'if_success': 'success'}

def calculate_fund_return_risk_rank_test(request_id, type):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    return_names = ['interval_return_{i}'.format(i=i) for i in periods]
    risk_names = ['volatility_{i}'.format(i=i) for i in periods]
    rank_queries = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in periods]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in periods]

    today = dt.datetime.today()
    edate = str(today)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    return_rank = get_non_monetary_fund_return_day_test(return_names, rank_queries,tradingDay_1)
    risk_rank = get_non_monetary_fund_risk_day_test(risk_names, rank_queries,tradingDay_1)
    return_rank_new, risk_rank_new = [], []
    for i in range(len(periods)):
        return_rank_temp = return_rank[['secucode', 'end_date', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_by_type'})
        return_rank_temp['period'] = periods[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_by_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['secucode', 'end_date', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'volatility',
                                                        rank_class_names[i]: 'risk_rank_by_type'})
        risk_rank_temp['period'] = periods[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['volatility'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('volatility').reset_index(drop=True)
        risk_rank_temp['risk_rank_by_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['secucode', 'end_date', 'period'], how='outer')
    DbHandleUtil.save('mf_return_risk_rank', rank_new, 'tmp')
    return {'if_success': 'success'}

def calculate_fund_return_risk_rank_by_date( baseDate):
    # 这个表每天全量更新，跑历史数据入库没意义，只用于读取数据用
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    return_names = ['interval_return_{i}'.format(i=i) for i in periods]
    risk_names = ['volatility_{i}'.format(i=i) for i in periods]
    rank_queries = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in periods]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in periods]
    return_rank = get_non_monetary_fund_return_day(return_names, rank_queries, baseDate)
    risk_rank = get_non_monetary_fund_risk_day(risk_names, rank_queries,baseDate)
    return_rank_new, risk_rank_new = [], []
    for i in range(len(periods)):
        return_rank_temp = return_rank[['secucode', 'end_date', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_by_type'})
        return_rank_temp['period'] = periods[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_by_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['secucode', 'end_date', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'volatility',
                                                        rank_class_names[i]: 'risk_rank_by_type'})
        risk_rank_temp['period'] = periods[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['volatility'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('volatility').reset_index(drop=True)
        risk_rank_temp['risk_rank_by_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['secucode', 'end_date', 'period'], how='outer')
    #DbHandleUtil.save('mf_return_risk_rank', rank_new, 'zhijunfund')
    return {'if_success': 'success'}

def calculate_fund_hist_indicator_mean():
    indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                      'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                      'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
                      'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                      'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
    fund_types = get_third_class_type_category()

    end = pd.to_datetime('today')
    begin = pd.to_datetime('2023-10-01')
    # dates = pd.to_datetime(['2021-03-31', '2021-04-30', '2021-05-31', '2021-06-30', '2021-08-31',
    #                         '2021-09-30', '2021-11-30', '2021-12-31', '2022-02-28'])
    end_dates = list(pd.date_range(begin, end + pd.offsets.MonthBegin(1), freq='M'))
    begin_dates = list(pd.date_range(begin, end + pd.offsets.MonthEnd(1), freq='MS'))
    for i in np.arange(len(begin_dates)):
        end_date = end_dates[i]
        begin_date = begin_dates[i]
        # for date in dates:
        #     begin_date = date
        #     end_date = date
        logger.info(begin_date)
        dfs = list()
        for indicator in indicator_list:
            logger.info(indicator)
            df = get_indicator_by_period(indicator, begin_date, end_date)
            if df.empty:
                continue
            column_list = list(set(df.columns) - set(['secucode', 'end_date', 'fund_type']))
            indicator_value = df.groupby(['fund_type', 'end_date'])[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars=['fund_type', 'end_date'],
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
            dfs.append(indicator_value)
        indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                             on=['fund_type', 'period', 'end_date'], how='outer'), dfs)
        DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'zhijunfund',
                          ext_sql="""DELETE FROM mf_indicator_mean WHERE fund_type like 'FOF'""")

    return {'if_success': 'success'}


def calculate_hist_fund_indicators_secucode(secucode):
    start_date = get_secucode_start_date(secucode)['start_date'].tolist()[0]
    if start_date == None:
        data_secucode = pd.DataFrame()
        data_secucode['secucode'] = [secucode]
        DbHandleUtil.save('fund_his_secucode', df=data_secucode, bind='zhijunfund', has_jsid=False)
        return {'{}:无数据'.format(secucode)}

    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    sdate = '1998-01-01'
    edate = '2021-12-31'

    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
    fund_types_by_code = get_all_funds_hist_secucode(secucode)
    fund_types_by_code = fund_types_by_code[fund_types_by_code['first_class_type'] != '已终止']
    third_class_type = fund_types_by_code['third_class_type'].iloc[-1]
    logger.info('%s is cal' % str(secucode))
    if third_class_type not in ['货币市场基金', '短期理财债券基金']:
        fund_ret = get_fund_return_by_period(secucode, sdate, edate)  # 获取基金在起始日期和截止日期之间的日收益率
    else:
        fund_ret = get_mfund_return_by_period(secucode, sdate, edate)

    fund_ret_time = fund_ret[fund_ret['end_date'] >= '2021-01-01']
    dates = fund_ret_time.end_date.tolist()
    if len(dates) >= 1:
        date_list = list()
        for date in dates:
            # logger.info(date)
            fund_types_by_date = fund_types_by_code[fund_types_by_code['start_date'] <= date]
            fund_type_by_date = fund_types_by_date.iloc[[-1]]
            first_class_type = fund_type_by_date['first_class_type'].iloc[-1]
            third_class_type = fund_type_by_date['third_class_type'].iloc[-1]
            this_week_first_day = find_week_first_day(date)
            this_year_first_day = find_first_day(date.strftime('%Y-%m-%d'))
            if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
                b_mark = fi_b_mark
            else:
                b_mark = equity_b_mark
            indicators = cal_all_indicators(date, fund_ret, periods, b_mark, this_year_first_day,
                                            this_week_first_day, start_date, if_convert=False)
            indicators['secucode'] = secucode
            indicators['fund_type'] = third_class_type
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'fund_type']]
            date_list.append(tmp)
        date_list = pd.concat(date_list)
        date_list = no_extreme(date_list, col=indicators_list)
        for indicator in indicators_list:
            col = ['secucode', 'end_date', 'period', 'fund_type']
            col.append(indicator)
            ret = list()
            data = date_list[col]
            for p in periods:
                p_tmp = data[data['period'] == p]
                p_tmp = p_tmp.rename(
                    columns={indicator: indicator + '_' + str(p)})
                del p_tmp['period']
                ret.append(p_tmp)
            out = reduce(lambda left, right: pd.merge(left, right,
                                                      on=['secucode', 'end_date', 'fund_type'],
                                                      how='outer'), ret)
            out_o = out.astype('object')
            if third_class_type in ['货币市场基金', '短期理财债券基金'] and indicator != 'interval_return':
                continue
            else:
                DbHandleUtil.save('mf_' + indicator, out_o)

    data_secucode = pd.DataFrame()
    data_secucode['secucode'] = [secucode]
    DbHandleUtil.save('fund_his_secucode', df=data_secucode, bind='zhijunfund', has_jsid=False)
    logger.info('{}:完成'.format(secucode))


def get_indicator_by_period(indicator, begin, end):
    try:
        query = """
        select secucode, end_date, {indicator}_week, {indicator}_1, {indicator}_3,{indicator}_6, 
        {indicator}_thisyear, {indicator}_12, {indicator}_24, {indicator}_36, {indicator}_60, {indicator}_84, {indicator}_120, {indicator}_all, fund_type
        from mf_{indicator}
        where end_date >= '{begin}'
        and end_date <= '{end}'
        """.format(indicator=indicator, begin=begin, end=end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def calculate_indicator_hist_ranking(indicator, df):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    ranking = list()
    for period in ranking_periods:
        col = ['secucode', 'end_date', '{indicator}_{period}'.format(indicator=indicator, period=period), 'fund_type']

        ret = list()
        for idx, group_ in df[col].groupby(['end_date', 'fund_type']):
            temp = group_.copy()
            if indicator not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                                 'down_std', 'ex_down_std', 'tracking_error']:
                temp['rank_{period}'.format(period=period)] = temp.loc[:,
                                                              '{indicator}_{period}'.format(indicator=indicator,
                                                                                            period=period)].rank(
                    method='min', ascending=False)
            else:
                temp['rank_{period}'.format(period=period)] = temp.loc[:,
                                                              '{indicator}_{period}'.format(indicator=indicator,
                                                                                            period=period)].rank(
                    method='min', ascending=True)
            temp['rank_all_num_{period}'.format(period=period)] = len(temp.dropna())
            temp['rank_{period}'.format(period=period)] = temp['rank_{period}'.format(period=period)].round().astype(
                'Int64')
            temp.loc[temp['rank_{period}'.format(period=period)].isnull(), 'rank_all_num_{period}'.format(
                period=period)] = np.nan
            ret.append(temp)
        result = pd.concat(ret)
        ranking.append(result)
    ranking_all = reduce(lambda left, right: pd.merge(left, right,
                                                      on=['secucode', 'end_date', 'fund_type'], how='outer'), ranking)
    ranking_all = pd.merge(ranking_all, df[['secucode', 'end_date', 'fund_type',
                                            '{indicator}_all'.format(indicator=indicator)]],
                           on=['secucode', 'end_date', 'fund_type'], how='left')
    return ranking_all


def calculate_fund_indicator_hist_ranking():
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
    end = pd.to_datetime('today')
    begin = pd.to_datetime('2023-10-01')
    end_dates = list(pd.date_range(begin, end + pd.offsets.MonthBegin(1), freq='M'))
    begin_dates = list(pd.date_range(begin, end + pd.offsets.MonthEnd(1), freq='MS'))
    # dates = pd.to_datetime(['2021-03-31', '2021-04-30', '2021-05-31', '2021-06-30', '2021-08-31',
    #                         '2021-09-30', '2021-11-30', '2021-12-31', '2022-02-28'])
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    fund_types['end_date'] = fund_types.groupby('secucode')['start_date'].shift(-1)
    fund_types = fund_types[['start_date', 'end_date', 'secucode', 'fund_type']].drop_duplicates()
    for i in np.arange(len(begin_dates)):
        # if i >= 18:
        logger.info(begin_dates)
        logger.info(i)
        # for date in dates:
        end_date = end_dates[i]
        begin_date = begin_dates[i]
        # begin_date = date
        # end_date = date
        logger.info(begin_date)
        for indicator in indicators_list:
            logger.info(indicator)
            df = get_indicator_by_period(indicator, begin_date, end_date)
            df = df.drop('fund_type', axis=1)
            df = df.rename(columns={'end_date': 'date'})
            if not df.empty:
                # 合并并筛选出符合条件的行
                df_result = pd.merge(df, fund_types, on='secucode')
                # 转型
                df_transform_result = df_result[
                    (df_result['date'] >= df_result['start_date']) & (df_result['date'] < df_result['end_date'])]
                # 未转型
                df_untransform_result = df_result[
                    (df_result['date'] >= df_result['start_date']) & (df_result['end_date'].isnull())]
                # 合并
                df_transform_result = df_transform_result.append(df_untransform_result)
                df_transform_result = df_transform_result.drop(['start_date', 'end_date'], axis=1)
                df_transform_result = df_transform_result.rename(columns={'date': 'end_date'})
                ranking = calculate_indicator_hist_ranking(indicator, df_transform_result)
                save_ranking(indicator=indicator, ranking=ranking)
    return {'if success': 'calculate_fund_indicator_hist_ranking success'}

def save_ranking(indicator, ranking):
    rank_count = len(ranking) // 20000 + (len(ranking) % 20000 > 0)
    for i in range(0, rank_count * 20000, 20000):
        # 获取当前批次的数据
        batch_ranking = ranking[i:i + 20000]
        # 保存到数据库
        DbHandleUtil.save('mf_{}'.format(indicator), batch_ranking, 'zhijunfund')
        logger.info('mf_{}_{}入库完毕！'.format(indicator, i // 20000))

def calculate_fund_indicators_hist_time(request_id, type, tradingDay=False):
    ### 定义变量
    # 指标
    if tradingDay:
        date = tradingDay
    else:
        date = '2023-08-25'
    indicators_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'non_volatility', 'ex_volatility',
                       'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var', 'm2', 'new_high_probability', 'jensens']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    # 数据加载区间
    today = pd.to_datetime(date).strftime("%Y-%m-%d")
    # today = pd.to_datetime('2022-03-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = today
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(pd.to_datetime(today) - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    start_dates = fund_all['start_date'].tolist()

    fund_all = fund_all.rename(columns={'third_class_type': 'fund_type'})
    # 获取转型数据
    hist_converts = get_all_hist_convert()
    hist_converts = hist_converts.sort_values(by=['innercode', 'start_date'])
    hist_converts = hist_converts.drop_duplicates(subset=['innercode'], keep='last')
    hist_converts = hist_converts.merge(fund_all[['secucode', 'innercode']], how='left')
    hist_converts = hist_converts.rename(columns={'start_date': 'change_date'})
    hist_converts = hist_converts[['secucode', 'change_date']].reset_index(level=0, drop=True)

    for i in np.arange(len(fund_all)):
        logger.info(i)
        secucode = fund_secucodes[i]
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
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            continue
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0
        # 剔除基金净值发布异常基金
        if lastday < threshold_date:
            continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', '标准指数债券基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
        ## 指标计算
        indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                        this_week_first_day, start_date, if_convert)
        indicators['secucode'] = secucode
        tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period', 'period_start']]
        out.append(tmp)

    out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        out_o = out.astype('object')
        DbHandleUtil.save('mf_' + i, out_o)
    return {'if_success': 'success'}

def calculate_fund_indicator_realtime(request_id, type, secuCode, period, end_date):
    #34个指标
    indicators_dict = {
        'get_interval_return':'interval_return', 'get_annualized_return':'annual_return',
        'get_excess_annualised_return_1':'ex_annual_return','get_excess_annualised_return':'ex_interval_return',
        'get_annualized_volatility_1':'volatility', 'get_annualized_volatility':'non_volatility',
        'get_shap_1':'sharpe','get_shap':'non_sharpe',
        'get_downside_volatility_1':'down_std', 'get_downside_volatility':'non_down_std',
        'get_max_drawdown':'maximum_drawdown',
        'get_mdd_recovery_days':'maximum_drawdown_recovery_days_number',
        'get_mdd_recovery_weeks':'maximum_drawdown_recovery_weeks_number',
        'get_mdd_recovery_months':'maximum_drawdown_recovery_months_number',
        'get_sortino_1':'sortino', 'get_sortino':'non_sortino',
        'get_jensens_1':'jensens', 'get_jensens':'non_jensens',
        'get_beta':'beta',
        'get_treynor_ratio_1':'treynor', 'get_treynor_ratio':'non_treynor',
        'get_calmar_1':'calmar', 'get_calmar':'non_calmar',
        'get_tracking_error_1':'tracking_error', 'get_tracking_error':'non_tracking_error',
        'get_information_ratio_1':'information_ratio','get_information_ratio':'non_information_ratio',
        'get_m2':'m2',
        'get_capture_rate_1':'capture_rate_upside','get_capture_rate':'capture_rate_downside',
        'get_winning_rate':'positive_ratio', 'get_winning_level':'positive_level',
        'get_winning_rate_ex':'ex_positive_ratio','get_winning_level_ex':'ex_positive_level',
        'get_new_num':'new_high_num', 'get_high_num':'new_high_probability'}

    result = {"code": 200, "data": {}}
    indicators_df = get_fund_indicator_by_date_secucode(secuCode, period, end_date)
    mean_df = get_fund_indicator_mean_by_date_secucode(secuCode, period, end_date)
    res = dict()
    for key, indicator in indicators_dict.items():
        flag = 1
        if key == 'get_max_drawdown':
            flag = -1
        try:
            try:
                avg = mean_df[indicator][0] * flag
                if avg is None:
                    avg = np.nan
            except Exception as e:
                avg = np.nan

            single_df = indicators_df[indicators_df["indicator"] == indicator]
            try:
                rank = single_df["rank"].tolist()[0]
                if rank is None:
                    rank = np.nan
            except Exception as e:
                rank = np.nan

            try:
                all_nm = single_df["rank_all"].tolist()[0]
                if all_nm is None:
                    all_nm = np.nan
            except Exception as e:
                all_nm = np.nan

            try:
                result = single_df["indicator_value"].tolist()[0] * flag
                if result is None:
                    result = np.nan
            except Exception as e:
                result = np.nan

            res[key] = {'secucode': secuCode, 'avg': avg, 'rank': rank, 'all_nm': all_nm,
               'result': result}

        except Exception as e:
            continue

    result = {"code": 200, "data": res}

    return result

def calculate_index_indicator_realtime(request_id, type, index_code, period, end_date):
    #36个指标
    indicators_dict = {
        'get_interval_return':'interval_return', 'get_annualized_return':'annual_return',
        'get_excess_annualised_return_1':'ex_annual_return','get_excess_annualised_return':'ex_interval_return',
        'get_annualized_volatility_1':'volatility', 'get_annualized_volatility':'non_volatility',
        'get_shap_1':'sharpe','get_shap':'non_sharpe',
        'get_downside_volatility_1':'down_std', 'get_downside_volatility':'non_down_std',
        'get_max_drawdown':'maximum_drawdown',
        'get_mdd_recovery_days':'maximum_drawdown_recovery_days_number',
        'get_mdd_recovery_weeks':'maximum_drawdown_recovery_weeks_number',
        'get_mdd_recovery_months':'maximum_drawdown_recovery_months_number',
        'get_sortino_1':'sortino', 'get_sortino':'non_sortino',
        'get_jensens_1':'jensens', 'get_jensens':'non_jensens',
        'get_beta':'beta',
        'get_treynor_ratio_1':'treynor', 'get_treynor_ratio':'non_treynor',
        'get_calmar_1':'calmar', 'get_calmar':'non_calmar',
        'get_tracking_error_1':'tracking_error', 'get_tracking_error':'non_tracking_error',
        'get_information_ratio_1':'information_ratio','get_information_ratio':'non_information_ratio',
        'get_m2':'m2',
        'get_capture_rate_1':'capture_rate_upside','get_capture_rate':'capture_rate_downside',
        'get_winning_rate':'positive_ratio', 'get_winning_level':'positive_level',
        'get_winning_rate_ex':'ex_positive_ratio','get_winning_level_ex':'ex_positive_level',
        'get_new_num':'new_high_num', 'get_high_num':'new_high_probability'}

    result = {"code": 200, "data": {}}
    if period == 'thisyear':
        period = '0'
    indicators_df = get_index_indicator_by_date_code(index_code,period, end_date)
    res = dict()
    for key, indicator in indicators_dict.items():
        #flag = 1
        #if key == 'get_max_drawdown':
        #    flag = -1

        try:
            result = indicators_df[indicator].tolist()[0]
            if result is None:
                result = np.nan
        except Exception as e:
            result = np.nan

        try:
            res[key] = {'secucode': index_code, 'result': result}

        except Exception as e:
            continue

    result = {"code": 200, "data": res}

    return result



def calculate_fund_hist_indicator_mean_hist_time(request_id, type, tradingDay=False):
    indicator_list = ['interval_return', 'ex_interval_return', 'annual_return', 'ex_annual_return', 'alpha', 'beta',
                      'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                      'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
                      'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                      'treynor', 'var', 'm2', 'new_high_probability', 'jensens']
    if tradingDay:
        date = tradingDay
    else:
        date = '2023-08-24'
    end = pd.to_datetime(date)

    begin_date = end
    end_date = end
    dfs = list()
    for indicator in indicator_list:
        logger.info(indicator)
        df = get_indicator_by_period(indicator, begin_date, end_date)
        if df.empty:
            continue
        column_list = list(set(df.columns) - set(['secucode', 'end_date', 'fund_type']))
        indicator_value = df.groupby(['fund_type', 'end_date'])[column_list].mean().reset_index()
        indicator_value = pd.melt(indicator_value, id_vars=['fund_type', 'end_date'],
                                  value_name=indicator, var_name='period')
        indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
        dfs.append(indicator_value)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                                                         on=['fund_type', 'period', 'end_date'], how='outer'), dfs)
    logger.info(indicator_mean)
    DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'zhijunfund')

    return {'if_success': 'success'}

if __name__ == '__main__':

    start = datetime.now()  # 程序开始时间,单位为秒
    calculate_fund_indicators_new("request_id", "type")
    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")
    #calculate_fund_indicators_new("request_id", "type")
    #input()
    # save_data()
    # print("V")
    #calculate_fund_indicator_hist_ranking()


    #start = datetime.now()  # 程序开始时间,单位为秒
    # secucode='023540'
    # indexcode = '000300'
    # period='36'
    # end_date='2025-10-24'
    # df=calculate_fund_indicator_realtime("request_id", "type", secucode, period, end_date)
    # print(df)
    # df=calculate_index_indicator_realtime("request_id", "type", indexcode, period, end_date)
    # print(df)
    #print("start_time:", start)

    #calculate_fund_indicators_new("request_id", "type")
    #calculate_fund_indicators_weekend("request_id", "type")
    #calculate_fund_indicator_mean("request_id", "type")
    #calculate_fund_return_risk_rank("request_id", "type")
    #calculate_fund_indicator_mean_test("request_id", "type")


    # query = """
    # e = pd.to_datetime('2006-12-01')
    # s_time = pd.to_datetime('2023-07-27')
    # day_num = (e - s_time).days + 1
    # logger.info(day_num)
    # select * from mf_interval_return
    # where end_date = '2022-03-11'
    # """
    # data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # data = data[['secucode', 'end_date', 'interval_return_week', 'interval_return_1', 'interval_return_3',
    #              'interval_return_6', 'interval_return_12', 'interval_return_24', 'interval_return_36',
    #              'interval_return_60', 'interval_return_84', 'interval_return_120', 'interval_return_all',
    #              'fund_type']]
