# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
计算各种指数的各种指标
@author: Administrator
"""
from concurrent.futures.thread import ThreadPoolExecutor
from math import exp
from multiprocessing import cpu_count

from dateutil.relativedelta import relativedelta

from app.model import fund_ret_calculator, fund_ret_calculator_priv
from app.model.fund_indicators_calculator import find_week_first_day, find_first_day, no_extreme
from app.model.fund_return_risk import get_risk_earnings_new, get_index_weekly_return, get_risk_earnings
#from app.model.fund_indicators_calculator import *
#from app.model.indicator_calculator import *
from app.model.indicator_calculator_new import *
from app.model.fund_ret_calculator import get_start_date
from app.repository import QT_TradingDayNew
from app.repository.MF_BenchmarkGrowthRate import get_fund_benchmark_code, get_fund_benchmark_daily_return_new
from app.repository.MF_MFNetValue import get_LatestWeeklyYield_by_period
from app.repository.QT_TradingDayNew import get_trading_days
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository.SHZQ_CustomIndexDailyGR import get_custom_index_code, get_sz_index_code, \
    get_custom_component_index_code, get_main_index_code
from app.repository.fund_change_new import get_all_hist_convert
from app.repository.fund_information_priv import get_last_weekend
from app.repository.fund_manager_information import *
from app.model.basic_func import get_index_return
from app.repository.index_daily_quote import *
from app.repository.mf_mfreturn import get_mfund_return_by_period
from app.repository.mf_return import get_fund_return_by_period
from app.repository.shzq_index_category import get_shzq_index_category
from app.repository.shzq_index_daily_quote import *
# from app.repository.fund_manager_type import get_all_listed_managers
# from app.repository.fund_manager_index import get_manager_index_all
from app.utils import *
from app.common.log import logger
import sys

def cal_index_all_indicators(lastday, fund_ret, periods, b_mark, risk_rate, this_year_first_day,
                             this_week_first_day, start_date, b_beta=None):
    res = list()
    for p in periods:
        # print(p)
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = start_date #+ relativedelta(days=1)
        else:
            s_time = lastday - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret[fund_ret['end_date'] == before_s]['close'].iloc[0]
        else:
            before_nv = tmp_net[tmp_net['end_date'] == s]['close'].iloc[0]
        try:
            end_nv = tmp_net[tmp_net['end_date'] == e]['close'].iloc[0]
        except Exception as e:
            logger.info("计算指标发现异常:" + fund_ret.secucode.tolist()[-1])
            logger.info("计算指标发现异常：" + str(e))
            return

        day_num = (e - s).days + 1

        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')

        if b_beta is not None:
            beta_benchmark_net = b_beta[(b_beta['end_date'] >= s_time)
                                   & (b_beta['end_date'] <= lastday)]
            b_beta_net = beta_benchmark_net[['end_date', 'beta_index_return']]
            fund_benchmark = pd.merge(fund_benchmark, b_beta_net, on='end_date', how='left')

        # 关联无风险收益率
        risk_rate = risk_rate[['end_date', 'rate_daily']]
        fund_benchmark = pd.merge_asof(fund_benchmark, risk_rate, on='end_date')

        #fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.dropna()
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan
            continue

        ret = list()
        if start_date <= s_time and len(fund_benchmark) >= 1:
            # if len(fund_benchmark) > (p1 * 20 * 0.8 + 1):
            #asset_return = fund_benchmark['fund_return']
            #index_return = fund_benchmark['index_return']

            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            # 原始收益率序列，用于计算基准收益率和超额收益率
            index_return_log_orig = benchmark['index_return']
            index_return_orig = np.exp(benchmark['index_return']) - 1

            interest_return = fund_benchmark['rate_daily']

            #interval_return = calculate_interval_return(asset_return_log)
            interval_return = end_nv / before_nv - 1


            #annual_return = calculate_annual_return(asset_return_log, day_num)
            annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1
            #index_annual_return_ = calculate_annual_return(index_return_log, day_num)


            if 'close' in b_mark.columns:
                try:
                    before_s = b_mark[b_mark['end_date'] < s_time]['end_date'].max()
                    if not pd.isnull(before_s):
                        before_nv = b_mark[b_mark['end_date'] == before_s]['close'].iloc[0]
                    else:
                        before_nv = b_mark[b_mark['end_date'] == s]['close'].iloc[0]

                    end_nv = b_mark[b_mark['end_date'] == e]['close'].iloc[0]
                    interval_index_return = end_nv / before_nv - 1
                except Exception as e:
                    # 基准收益率
                    interval_index_return = calculate_interval_return(index_return_log_orig)
            else:
                interval_index_return = calculate_interval_return(index_return_log_orig)
            index_annual_return = (1 + interval_index_return) ** (1 / (day_num / 365)) - 1

            #ex_interval_return = calculate_ex_return(asset_return_log, index_return_log)
            #ex_annual_return = calculate_ex_annual_return(asset_return_log, index_return_log, day_num)

            ex_interval_return = interval_return - interval_index_return
            ex_annual_return = annual_return - index_annual_return

            #ex_interval_return = calculate_ex_return(asset_return_log, index_return_log)
            #ex_annual_return = calculate_ex_annual_return(asset_return_log, index_return_log, day_num)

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

            jensens = calculate_annualized_jensens_alpha_single(asset_return, index_return, interest_return, freq='daily')
            non_jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return)
            #jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily', interests=interest)

            if b_beta is not None:
                beta_index_return = np.exp(fund_benchmark['beta_index_return']) - 1
                beta_index_return_log = fund_benchmark['beta_index_return']
                alpha, beta = calculate_alpha_and_beta_single(asset_return, beta_index_return, interest_return, freq='daily')
                treynor = calculate_annualized_treynor_single(asset_return, beta_index_return, interest_return,
                                                              freq='daily')
                non_treynor = calculate_treynor_single(asset_return, beta_index_return, interest_return)
            else:
                alpha, beta = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq='daily')
                treynor = calculate_annualized_treynor_single(asset_return, index_return, interest_return,
                                                              freq='daily')
                non_treynor = calculate_treynor_single(asset_return, index_return, interest_return)

            #treynor = calculate_treynor(asset_return, beta_, freq='daily', interests=interest)



            calmar = calculate_annualized_calmar(asset_return_log, day_num)
            non_calmar = calculate_calmar(asset_return_log)

            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='daily')
            non_tracking_error = calculate_tracking_error(asset_return, index_return)

            # information_ratio = (annual_return_ - index_annual_return_) / tracking_error
            # information_ratio = calculate_information_ratio(asset_return, index_return, freq='daily')
            information_ratio = calculate_annualized_information_ratio(asset_return,index_return, freq='daily')
            non_information_ratio = calculate_information_ratio(asset_return, index_return)

            #m2 = interest + (annual_return_ - interest) * index_volatility_ / volatility_
            m2 = calculate_m2(asset_return, index_return, interest_return,day_num, freq='daily')

            capture_rate_upside = get_capture_rate(fund_benchmark, upside=True)
            capture_rate_downside = get_capture_rate(fund_benchmark, upside=False)

            positive_ratio, positive_level = calculate_positive_ratio(asset_return)
            ex_positive_ratio, ex_positive_level = calculate_ex_positive_ratio(asset_return, index_return)

            new_high_num, new_high_probability = calculate_new_high_num(asset_return_log)

            #var_ = calculate_historical_var(asset_return, cutoff=0.05)
            #return_to_drawdown_ = annual_return_ / maximum_drawdown_ if maximum_drawdown_ != 0 else np.nan
            #kurtosis_ = calculate_kurtosis(asset_return)
            #ex_kurtosis_ = calculate_ex_kurtosis(asset_return, index_return)
            #skewness_ = calculate_skewness(asset_return)
            #ex_skewness_ = calculate_ex_skewness(asset_return, index_return)


            # interval_return_ = calculate_interval_return(asset_return)
            # ex_interval_return_ = calculate_ex_return(asset_return, index_return)
            # annual_return_ = calculate_annual_return(asset_return, day_num)
            # index_annual_return_ = calculate_annual_return(index_return, day_num)
            # ex_annual_return_ = calculate_ex_annual_return(asset_return, index_return, day_num)
            # kurtosis_ = calculate_kurtosis(asset_return)
            # ex_kurtosis_ = calculate_ex_kurtosis(asset_return, index_return)
            # skewness_ = calculate_skewness(asset_return)
            # ex_skewness_ = calculate_ex_skewness(asset_return, index_return)
            # positive_ratio_ = calculate_positive_ratio(asset_return)
            # ex_positive_ratio_ = calculate_ex_positive_ratio(asset_return, index_return)
            # volatility_ = calculate_annualized_volatility(asset_return, freq='daily')
            # index_volatility_ = calculate_annualized_volatility(index_return, freq='daily')
            # ex_volatility_ = calculate_ex_annualized_volatility(asset_return, index_return, freq='daily')
            # maximum_drawdown_ = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return]))
            # maximum_return_ = calculate_maximum_return(asset_return)
            # var_ = calculate_historical_var(asset_return, cutoff=0.05)
            # down_std_ = calculate_downside_volatility(asset_return, freq='daily')
            # ex_down_std_ = calculate_ex_downside_volatility(asset_return, index_return, freq='daily')
            # alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='daily')
            # sharpe_ = (annual_return_ - 0.03) / volatility_
            # sortino_ = (annual_return_ - 0.03) / down_std_
            # tracking_error = calculate_tracking_error(asset_return, index_return, freq='daily')
            # information_ratio_ = (annual_return_ - index_annual_return_) / tracking_error
            # # information_ratio_ = calculate_information_ratio(asset_return, index_return, freq='daily')
            # return_to_drawdown_ = annual_return_ / maximum_drawdown_
            # treynor_ = (annual_return_ - 0.03) / beta_
            # m2_ = 0.03 + (annual_return_ - 0.03) * index_volatility_ / volatility_
            # new_high_probability = calculate_new_high_num(asset_return)
            # jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily')

            # ret.append(day_11)
            # ret.append(interval_return_)
            # ret.append(ex_interval_return_)
            # ret.append(annual_return_)
            # ret.append(ex_annual_return_)
            # ret.append(kurtosis_)
            # ret.append(ex_kurtosis_)
            # ret.append(skewness_)
            # ret.append(ex_skewness_)
            # ret.append(positive_ratio_)
            # ret.append(ex_positive_ratio_)
            # ret.append(volatility_)
            # ret.append(ex_volatility_)
            # ret.append(maximum_drawdown_)
            # ret.append(maximum_return_)
            # ret.append(var_)
            # ret.append(down_std_)
            # ret.append(ex_down_std_)
            # ret.append(alpha_)
            # ret.append(beta_)
            # ret.append(sharpe_)
            # ret.append(sortino_)
            # ret.append(information_ratio_)
            # ret.append(return_to_drawdown_)
            # ret.append(treynor_)
            # ret.append(m2_)
            # ret.append(p)
            # ret.append(s_time)
            # ret.append(new_high_probability)
            # ret.append(jensens)
            #
            # res.append(ret)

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
            # ret.append(day_11)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(np.nan)
            # ret.append(p)
            # ret.append(s_time)
            # ret.append(np.nan)
            # ret.append(np.nan)
            #
            # res.append(ret)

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
    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens']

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
    return result


def cal_all_indicators_track(lastday, fund_ret, periods, b_mark, this_year_first_day,
                       this_week_first_day, start_date):
    res = list()

    for p in periods:
        #logger.info(p)
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = start_date #+ relativedelta(days=1)
        else:
            s_time = lastday - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
        if not pd.isnull(before_s):
            before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
        else:
            before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

        try:
            end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
        except Exception as e:
            logger.info("计算指标发现异常：" + str(e))
            return




        day_num = (e - s).days + 1

        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')


        #fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.dropna()
        fund_benchmark = fund_benchmark.sort_values(by='end_date')


        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan
            continue

        ret = list()
        if start_date <= s_time and len(fund_benchmark) >= 1:
            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            # 原始收益率序列，用于计算基准收益率和超额收益率
            index_return_log_orig = benchmark['index_return']
            index_return_orig = np.exp(benchmark['index_return']) - 1

            try:
                interval_return = end_nv / before_nv - 1
            except Exception as e:
                interval_return = calculate_interval_return(asset_return_log)

            annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1


            if 'close' in b_mark.columns:
                before_s = b_mark[b_mark['end_date'] < s_time]['end_date'].max()
                if not pd.isnull(before_s):
                    before_nv = b_mark[b_mark['end_date'] == before_s]['close'].iloc[0]
                else:
                    before_nv = b_mark[b_mark['end_date'] == s]['close'].iloc[0]

                try:
                    end_nv = b_mark[b_mark['end_date'] == e]['close'].iloc[0]
                    interval_index_return = end_nv / before_nv - 1
                except Exception as e:
                    # 基准收益率
                    interval_index_return = calculate_interval_return(index_return_log_orig)
            else:
                interval_index_return = calculate_interval_return(index_return_log_orig)
            index_annual_return = (1 + interval_index_return) ** (1 / (day_num / 365)) - 1

            #ex_interval_return = calculate_ex_return(asset_return_log, index_return_log)
            #ex_annual_return = calculate_ex_annual_return(asset_return_log, index_return_log, day_num)

            ex_interval_return = interval_return - interval_index_return
            ex_annual_return = annual_return - index_annual_return

            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='daily')
            non_tracking_error = calculate_tracking_error(asset_return, index_return)

            information_ratio = calculate_annualized_information_ratio(asset_return,index_return, freq='daily')
            non_information_ratio = calculate_information_ratio(asset_return, index_return)


            ret.append(day_11)
            ret.append(ex_interval_return)
            ret.append(ex_annual_return)
            ret.append(tracking_error)
            ret.append(non_tracking_error)
            ret.append(information_ratio)
            ret.append(non_information_ratio)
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
            ret.append(p)
            ret.append(s_time)

            res.append(ret)

    result = pd.DataFrame(res)

    result.columns = ['end_date', 'ex_interval_return', 'ex_annual_return','tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio',
                      'period','period_start']

    return result


def cal_index_all_indicators_week(lastday, fund_ret, periods, b_mark, risk_rate, this_year_first_day,
                             this_week_first_day, start_date):
    res = list()

    for p in periods:
        # logger.info(p)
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
            # first_day_of_week = (s - dt.timedelta(days=s.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            # day_num = (e - first_day_of_week).days
            day_num = (e - s).days + 1


        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')

        # 关联无风险收益率
        # risk_rate = risk_rate[(risk_rate['end_date'] >= s_time)
        #                       & (risk_rate['end_date'] <= lastday)]
        risk_rate = risk_rate[['end_date', 'rate_weekly']]
        fund_benchmark = pd.merge_asof(fund_benchmark, risk_rate, on='end_date')

        #fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.dropna()
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan

        ret = list()
        if pd.to_datetime(start_date) <= s_time:
            # asset_return = fund_benchmark['fund_return']
            # index_return = fund_benchmark['index_return']

            asset_return_log = fund_benchmark['fund_return']
            asset_return = np.exp(fund_benchmark['fund_return']) - 1

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            interest_return = fund_benchmark['rate_weekly']

            # interval_return_ = calculate_interval_return(asset_return)
            if p == 'week' or s == e:
                interval_return = exp(fund_benchmark['fund_return'].tolist()[-1]) - 1
            else:
                interval_return = calculate_interval_return(asset_return_log)
            annual_return = calculate_annual_return_priv(interval_return, day_num)

            ex_interval_return = calculate_ex_return_priv(interval_return, index_return_log)
            ex_annual_return = calculate_ex_annual_return_priv(interval_return, index_return_log, day_num)

            volatility = calculate_annualized_volatility(asset_return, freq='weekly')
            non_volatility = calculate_volatility(asset_return)
            non_sharpe = calculate_shape_single(asset_return, interest_return)
            sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='weekly')

            down_std = calculate_annualized_downside_volatility_single(asset_return, interest_return, freq='weekly')
            non_down_std = calculate_downside_volatility_single(asset_return, interest_return)
            # ex_down_std = calculate_ex_downside_volatility(asset_return, index_return, freq='weekly', interests=interest)

            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return]))

            # maximum_return = calculate_maximum_return(asset_return_log)
            maximum_drawdown_recovery_days_number = calculate_maximum_drawdown_recovery_days_number(
                fund_benchmark[['end_date', 'fund_return']])
            maximum_drawdown_recovery_weeks_number = calculate_maximum_drawdown_recovery_weeks_number(
                fund_benchmark[['end_date', 'fund_return']])
            maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
                fund_benchmark[['end_date', 'fund_return']])

            sortino = calculate_annualized_sortino_single(asset_return, interest_return, freq='周')
            non_sortino = calculate_sortino_single(asset_return, interest_return)

            jensens = calculate_annualized_jensens_alpha_single(asset_return, index_return, interest_return, freq='周')
            non_jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return)
            # jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily', interests=interest)

            alpha, beta = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq='weekly')
            # alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='weekly', interests=interest)

            # treynor_ = calculate_treynor(asset_return, beta_, freq='周', interests=interest)
            treynor = calculate_annualized_treynor_single(asset_return, index_return, interest_return, freq='周')
            non_treynor = calculate_treynor_single(asset_return, index_return, interest_return)

            calmar = calculate_annualized_calmar(asset_return_log, day_num)
            non_calmar = calculate_calmar(asset_return_log)

            # tracking_error = calculate_tracking_error(asset_return, index_return, freq='周')
            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq='周')
            non_tracking_error = calculate_tracking_error(asset_return, index_return)

            # information_ratio_ = (annual_return_ - index_annual_return_) / tracking_error
            # information_ratio_ = calculate_information_ratio(asset_return, index_return, freq='daily')

            information_ratio = calculate_annualized_information_ratio(asset_return, index_return, freq='weekly')
            non_information_ratio = calculate_information_ratio(asset_return, index_return)

            # m2_ = interest + (annual_return_ - interest) * index_volatility_ / volatility_
            m2 = calculate_m2(asset_return, index_return, interest_return, day_num, freq='周')

            capture_rate_upside = get_capture_rate(fund_benchmark, upside=True)
            capture_rate_downside = get_capture_rate(fund_benchmark, upside=False)

            positive_ratio, positive_level = calculate_positive_ratio(asset_return)
            ex_positive_ratio, ex_positive_level = calculate_ex_positive_ratio(asset_return, index_return)

            if len(asset_return_log) > 1:
                new_high_num, new_high_probability = calculate_new_high_num(
                    asset_return_log if p == 'all' else asset_return_log[1:])
            else:
                new_high_num, new_high_probability = np.nan, np.nan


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
                      'ex_positive_level', 'new_high_num', 'new_high_probability',
                      'period', 'period_start']
    return result

# 指数的跟踪指数基金指标计算
def calculate_index_indicators_track(request_id, type):

    indicators_list = ['ex_interval_return', 'ex_annual_return',
                       'tracking_error', 'non_tracking_error',
                       'information_ratio', 'non_information_ratio']

    # 数据加载区间
    today = dt.datetime.today()
    # today = pd.to_datetime('2024-10-19')
    sdate = '1990-01-01'
    edate = str(today)[:10]
    # edate = "2023-11-20"
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['all', 'week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]

    # 计算逻辑
    fund_all = fund_pool_rank_track(str(today - relativedelta(days=2))[:10])

    #获取所有指数行情，提前准备
    benchmark_list = fund_all['indexcode'].unique().tolist()
    benchmark_dict = dict()
    logger.info("指数总共有："+str(len(benchmark_list)))
    i = 0
    for benchmark_code in benchmark_list:
        if i % 50 == 0:
            logger.info("已处理："+str(i)+"个")
        benchmark_index_price = get_index_price_from_daily_quote(benchmark_code, sdate, edate)
        if len(benchmark_index_price) == 0:
            continue
        benchmark_res = get_index_return(benchmark_index_price)
        res = benchmark_res.rename(columns={'log_return': 'index_return'})
        benchmark_dict[benchmark_code] = res
        i += 1

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    fund_innercodes = fund_all['innercode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    first_class_codes = fund_all['first_class_code'].tolist()
    # second_class_types = fund_all['second_class_type'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    start_dates = fund_all['start_date'].tolist()
    index_codes = fund_all['indexcode'].tolist()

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
    # tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(edate, 3)
    # tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(edate, 4)
    lastDay = today.date() - relativedelta(days=1)

    def calFundIndicators(i):
    #for i in np.arange(len(fund_all)):
        logger.info(i)
        fund_ret_mf = None
        secucode = fund_secucodes[i]
        innercode = fund_innercodes[i]
        indexcode = index_codes[i]
        first_class_type = first_class_types[i]
        third_class_type = third_class_types[i]
        first_class_code = first_class_codes[i]
        start_date = start_dates[i]
        fund_change = hist_converts[hist_converts['secucode'] == secucode]

        logger.info('%s is cal' % str(secucode))
        # fund_ret = get_fund_ret_by_fund(secucode)
        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
        if len(fund_ret) <= 1:
            #continue
            return

        if first_class_code == 15:
            # FOF基金如果T-3当天有数据，则截取开始日期到tradingDay_3，否则跳过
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
            # 其他类型计算T - 1个交易日的数据
            if len(fund_ret[fund_ret["end_date"] == tradingDay_1]) == 0:
                #continue
                return
            else:
                fund_ret = fund_ret[fund_ret["end_date"] <= tradingDay_1]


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

        b_mark = benchmark_dict.get(indexcode, None)  #[indexcode]

        if b_mark is None:
            return
            #continue

        ## 指标计算
        try:
            indicators = cal_all_indicators_track(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                            this_week_first_day, start_date)
            indicators['secucode'] = secucode
            tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period']]
            #out.append(tmp)
            return tmp
        except Exception as e:
            return
            #continue

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 2)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    out = pd.concat([df for df in temp])
    #fund_indicators = pd.concat(out)

    fund_indicators = out.drop_duplicates(subset=['secucode', 'period'])

    fund_indicators = no_extreme(fund_indicators, col=indicators_list)

    #fund_indicators_o = fund_indicators.astype('object')

    DbHandleUtil.save('index_indicators_track', fund_indicators,'zhijunfund', has_jsid=False)
    return {'if_success': 'success'}



def fund_pool_rank_track(sday):
    try:
        query = """
        SELECT fi.SecuCode secucode, fi.InnerCode innercode, ft.first_class_type, ft.second_class_type, 
        ft.third_class_type, ft.first_class_code, ft.second_class_code, ft.third_class_code, fi.StartDate start_date,t1.IndexInnerCode,t2.SecuCode indexcode
        FROM fund_information fi 
        JOIN fund_type_orig ft 
        ON fi.SecuCode = ft.secucode
        JOIN jywinnet.SHZQ_TracedIndex_Fund t1
        ON fi.InnerCode = t1.InnerCode
        JOIN jydb.SecuMain t2
        ON t1.IndexInnerCode = t2.InnerCode
        WHERE t1.IfExecuted = 1 AND  fi.ListedState IN (1, 9)
        and fi.StartDate < '%s'
        -- and fi.InnerCode in (2406,2413,2416,2595,2612,688112)
        -- and fi.SecuCode in ("050002")
        -- and fi.SecuCode in ("011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        -- and fi.SecuCode in ("018687","011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        """ % sday
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_info_data
    finally:
        pass


def calculate_index_indicators(request_id, type):
    index_lst = ['000300', '000016', '000903', '399330', '000905', '000906', '000852', '000001', '399001', '399006',
                 '399005', '000688', 'CBA00301',
                 '000985', '000929', '000934', '000936', '000930', '000937', '000931', '000928', '000935', '000933',
                 '000932', '399372', '399373', '399374', '399375', '399376', '399377', 'HSI', '.GSPC', '.DJI', '.IXIC',
                 '.N225', '.FTSE', 'H11001', 'H11006', 'H11007', 'H11008', 'H11073', 'H11009', 'H11010', 'H11002',
                 'H11003', 'H11004', 'H11005',
                 'H11025', 'H11021', 'H11022', 'H11023', '000832', '930898', '000923',
                 '801170', '801210', '801760', '801160', '801010', '801030', '801150', '801200', '801740', '801110',
                 '801710', '801720', '801180', '801050', '801890', '801880', '801080', '801730', '801130', '801230',
                 '801750', '801140', '801770', '801020', '801040', '801780', '801790', '801120', '100000011', 'Y00021',
                 'H00985', 'Y00029', 'Y00050JJ', 'CN6070', 'CN6071', 'CN6072', 'CN6113', 'CN6114', 'CN6115', 'CN6116',
                 'CN6117', 'CN6118', '399371', '399370', 'NHCI',
                 'CBA00101', 'CBA04502', 'NHII', 'NHAI', 'NHECI', 'NHMI', 'NHPMI', 'NHNFI', 'NHFI', 'NHAUP', 'NHSCR',
                 'h00985', '892400', 'H20455', 'SPXT', '302000', '664245', 'HSIRH', 'SPXT', 'NH0100', 'CBA00101',
                 'H00985', 'CBA00101', '931078', 'NHAUP', 'AGCI', '000014.DL', '000201.ESCI', 'IMCI',
                 '932047', '931059', 'HSIRH', 'N225', 'CIS51001R', 'VN30', 'FISAULM', '899700', 'SPXT',
                 'GDAXI', 'CAC40', 'FTSE', '990500', 'CBA20101', 'TNX', 'A00230', 'SPGSCLTR', 'DWRTF'
                 ]

    shzq_indexes = get_shzq_index_category()
    shzq_codes = shzq_indexes['index_code'].tolist()
    index_lst = index_lst + shzq_codes

    #自定义指数
    custom_index_codes = get_custom_index_code()
    custom_index_lst = custom_index_codes['index_code'].tolist()
    index_lst = index_lst + custom_index_lst

    #上证指数shzq_index_daily_quote
    sz_index_codes = get_sz_index_code()
    sz_index_lst = sz_index_codes['index_code'].tolist()
    index_lst = index_lst + sz_index_lst

    #自定义指数的成分指数
    custom_component_index_codes = get_custom_component_index_code()
    custom_component_index_lst = custom_component_index_codes['index_code'].tolist()
    index_lst = index_lst + custom_component_index_lst

    #重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['index_code'].tolist()
    index_lst = index_lst + main_index_lst

    index_lst = list(set(index_lst))
    #index_lst = ['SZ153060'] #930632 000300
    # indicators_list = ['alpha', 'annual_return', 'beta', 'interval_return', 'ex_interval_return', 'down_std',
    #                    'ex_annual_return', 'ex_down_std', 'ex_kurtosis', 'ex_positive_ratio', 'ex_skewness',
    #                    'ex_volatility', 'information_ratio', 'kurtosis', 'maximum_drawdown', 'maximum_return',
    #                    'positive_ratio', 'return_to_drawdown', 'sharpe', 'skewness', 'sortino', 'treynor', 'var',
    #                    'volatility', 'm2', 'new_high_probability', 'jensens']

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
    # 数据加载区间
    today = dt.datetime.today()
    sdate = '1900-01-01'
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    # sdate = '2010-01-01'
    edate = str(today)[:10]
    #edate = str(end_date)[:10]
    #edate = '2025-07-04'
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})


    #benchmark_list = ["H00985", "892400", "H20455", "SPXT", "302000", "664245", "HSIRH", "SPXT", "NHCI",  "CBA00101"]
    benchmark_list = ["H00985", "892400", "712129", "SPXT", "302000", "HSIRH", "SPXT", "NHCI",  "CBA00101"]
    benchmark_dict1 = {"101": "H00985", "102": "892400", "103_302": "712129", "103_305_306": "SPXT", "103_304": "302000",
                      "103_303": "892400", "104_307": "HSIRH", "104_0": "SPXT", "105": "NHCI", "106": "CBA00101"}
    benchmark_dict = dict()
    for benchmark_code in benchmark_list:
        benchmark_index_price = get_index_price_from_daily_quote(benchmark_code, sdate, edate)
        if len(benchmark_index_price) == 0:
            continue
        benchmark_res = get_index_return(benchmark_index_price)
        res = benchmark_res.rename(columns={'log_return': 'beta_index_return'})
        benchmark_dict[benchmark_code] = res

    #中证全指全收益指数          股票 h00985.CSI
    #MSCI全球指数              跨境 - 全球 892400.MI
    #中证沪港深500全收益指数     跨境 - 区域 - 大陆与香港  H20455.CSI
    #标准普尔500总回报指数       跨境 - 区域 - 东亚，中国及美国  SPXT.GI
    #MSCI亚太地区指数           跨境 - 区域 - 亚太  302000.MI
    #MSCI东南亚可投资市场指数    跨境 - 区域 - 东南亚  664245.MI
    #恒生指数(总股息累计指数)    跨境 - 单一市场 - 香港  HSIRH.HI
    #标准普尔500总回报指数      跨境 - 单一市场 - 美国，德国，法国，日本，英国，沙特  SPXT.GI
    #南华商品收益率指数         商品  NH0100.NHF  NHCI
    #中债 - 新综合指数         债券 CBA00101.CS

    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', sdate, edate)

    out = list()
    for i in index_lst:
        benchmark_type =get_index_benchmark_type(i)
        b_beta = None
        if benchmark_type != '' and benchmark_type in benchmark_dict:
            b_beta = benchmark_dict[benchmark_type]
        logger.info('%s is cal' % str(i))
        index_price = get_index_price_from_daily_quote(i, sdate, edate)  # 获取指数在起始日期和截止日期之间的日收益率
        index_ret = get_index_return(index_price)
        if len(index_ret) == 0:
            index_ret = get_shzq_index_price(i, sdate, edate)
            index_ret['log_return'] = np.log(index_ret['close'] / index_ret['close'].shift(1))
        if len(index_ret) == 0:
            continue

        for column_name in index_ret:
            column = index_ret[column_name]
            #column[column == float('inf') or column == float('-inf')] = float('nan')
            column[np.isinf(column)] = np.nan

        start_date = get_index_baseDate(i)
        if start_date is None:
            start_date = index_ret.end_date.tolist()[0]
        else:
            start_date = (pd.to_datetime(start_date) + relativedelta(days=1))
        lastday = index_ret.end_date.tolist()[-1]
        if lastday < start_date:
            continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if i in ['H11001', 'H11025', 'H11023', '000832', '930898', 'Y00021', '100000011', 'H11006',
                 'H11007', 'H11008', '000923', 'H11073', 'H11009', 'H11010', 'H11002', 'H11003',
                 'H11004', 'H11005', 'Y00029', 'Y00050JJ', 'SZ120000', 'SZ130000', 'SZ121000',
                 'SZ122000', 'SZ163000', 'SZ121040', 'SZ121050', 'SZ121060', 'SZ121020', 'SZ122010', 'CBA00301']:

            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        index_ret = index_ret.rename(columns={'log_return': 'fund_return'})
        if len(index_ret.dropna()) == 0:
            continue
        indicators = cal_index_all_indicators(lastday, index_ret, periods, b_mark, risk_rate, this_year_first_day,
                                              this_week_first_day, start_date, b_beta)
        indicators['index_code'] = i
        tmp = indicators[['index_code', 'end_date'] + indicators_list + ['period']]
        out.append(tmp)

    index_indicators = pd.concat(out)
    index_indicators = no_extreme(index_indicators, col=indicators_list)
    index_indicators = index_indicators.rename(columns={'index_code': 'code', 'end_date': 'EndDate'})
    # index_indicators = index_indicators.drop(['maximum_return', 'ex_interval_return'], axis=1)
    index_indicators.loc[index_indicators['period'] == 'week', 'period'] = '0p25'
    index_indicators.loc[index_indicators['period'] == 'thisyear', 'period'] = '0'
    DbHandleUtil.save('index_indicators', index_indicators, 'zhijunfund')
    return {'if_success': 'success'}


def calculate_index_indicators_week(request_id, type):
    index_lst = ['000300', '000016', '000903', '399330', '000905', '000906', '000852', '000001', '399001', '399006',
                 '399005', '000688', 'CBA00301',
                 '000985', '000929', '000934', '000936', '000930', '000937', '000931', '000928', '000935', '000933',
                 '000932', '399372', '399373', '399374', '399375', '399376', '399377', 'HSI', '.GSPC', '.DJI', '.IXIC',
                 '.N225', '.FTSE', 'H11001', 'H11006', 'H11007', 'H11008', 'H11073', 'H11009', 'H11010', 'H11002',
                 'H11003', 'H11004', 'H11005',
                 'H11025', 'H11021', 'H11022', 'H11023', '000832', '930898', '000923',
                 '801170', '801210', '801760', '801160', '801010', '801030', '801150', '801200', '801740', '801110',
                 '801710', '801720', '801180', '801050', '801890', '801880', '801080', '801730', '801130', '801230',
                 '801750', '801140', '801770', '801020', '801040', '801780', '801790', '801120', '100000011', 'Y00021',
                 'H00985', 'Y00029', 'Y00050JJ', 'CN6070', 'CN6071', 'CN6072', 'CN6113', 'CN6114', 'CN6115', 'CN6116',
                 'CN6117', 'CN6118', '399371', '399370', 'NHCI',
                 'CBA00101', 'CBA04502', 'NHII', 'NHAI', 'NHECI', 'NHMI', 'NHPMI', 'NHNFI', 'NHFI', 'NHAUP', 'NHSCR',
                 'h00985', '892400', 'H20455', 'SPXT', '302000', '664245', 'HSIRH', 'SPXT', 'NH0100', 'CBA00101',
                 'H00985', 'CBA00101', '931078', 'NHAUP', 'AGCI', '000014.DL', '000201.ESCI', 'IMCI',
                 '932047', '931059', 'HSIRH', 'N225', 'CIS51001R', 'VN30', 'FISAULM', '899700', 'SPXT',
                 'GDAXI', 'CAC40', 'FTSE', '990500', 'CBA20101', 'TNX', 'A00230', 'SPGSCLTR', 'DWRTF'
                 ]

    shzq_indexes = get_shzq_index_category()
    shzq_codes = shzq_indexes['index_code'].tolist()
    index_lst = index_lst + shzq_codes

    #自定义指数
    custom_index_codes = get_custom_index_code()
    custom_index_lst = custom_index_codes['index_code'].tolist()
    index_lst = index_lst + custom_index_lst

    #上证指数shzq_index_daily_quote
    sz_index_codes = get_sz_index_code()
    sz_index_lst = sz_index_codes['index_code'].tolist()
    index_lst = index_lst + sz_index_lst

    #自定义指数的成分指数
    custom_component_index_codes = get_custom_component_index_code()
    custom_component_index_lst = custom_component_index_codes['index_code'].tolist()
    index_lst = index_lst + custom_component_index_lst

    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['index_code'].tolist()
    index_lst = index_lst + main_index_lst

    index_lst = list(set(index_lst))
    # indicators_list = ['alpha', 'annual_return', 'beta', 'interval_return', 'ex_interval_return', 'down_std',
    #                    'ex_annual_return', 'ex_down_std', 'ex_kurtosis', 'ex_positive_ratio', 'ex_skewness',
    #                    'ex_volatility', 'information_ratio', 'kurtosis', 'maximum_drawdown', 'maximum_return',
    #                    'positive_ratio', 'return_to_drawdown', 'sharpe', 'skewness', 'sortino', 'treynor', 'var',
    #                    'volatility', 'm2', 'new_high_probability', 'jensens']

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
    # 数据加载区间
    today = dt.datetime.today()
    #today = '2024-11-01'
    sdate = '1900-01-01'
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    # sdate = '2010-01-01'
    edate = str(today)[:10]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    #equity_b_mark = get_index_return(equity_index_price)
    #equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    #fi_b_mark = get_index_return(fi_index_price)
    #fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = fund_ret_calculator_priv.get_index_weekly_returns(equity_b_mark)
    equity_b_mark = equity_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fund_ret_calculator_priv.get_index_weekly_returns(fi_b_mark)
    fi_b_mark = fi_b_mark.rename(columns={'weekly_return_log': 'index_return'})

    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', sdate, edate)

    out = list()
    for i in index_lst:
        logger.info('%s is cal' % str(i))

        #index_price = get_index_price_from_daily_quote(i, sdate, edate)  # 获取指数在起始日期和截止日期之间的日收益率
        #index_ret = get_index_return(index_price)
        #if len(index_ret) == 0:
        #    index_ret = get_shzq_index_price(i, sdate, edate)
        #    index_ret['log_return'] = np.log(index_ret['close'] / index_ret['close'].shift(1))
        #if len(index_ret) == 0:
        #    continue

        index_ret = get_index_weekly_return(i, sdate, edate)
        if len(index_ret) == 0:
            continue
        index_ret['weekly_return_log'] = np.log(index_ret['index_weekly_return'] + 1)
        #EndDate, year, week, weekly_return index_weekly_return
        index_ret = index_ret[["EndDate", "weekly_return_log"]].rename(columns={'EndDate': 'end_date', 'weekly_return_log': 'fund_return'})

        start_date = index_ret.end_date.tolist()[0]
        lastday = index_ret.end_date.tolist()[-1]
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if i in ['H11001', 'H11025', 'H11023', '000832', '930898', 'Y00021', '100000011', 'H11006',
                 'H11007', 'H11008', '000923', 'H11073', 'H11009', 'H11010', 'H11002', 'H11003',
                 'H11004', 'H11005', 'Y00029', 'Y00050JJ', 'SZ120000', 'SZ130000', 'SZ121000',
                 'SZ122000', 'SZ163000', 'SZ121040', 'SZ121050', 'SZ121060', 'SZ121020', 'SZ122010', 'CBA00301']:

            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        #index_ret = index_ret.rename(columns={'log_return': 'fund_return'})
        if len(index_ret.dropna()) == 0:
            continue
        try:
            indicators = cal_index_all_indicators_week(lastday, index_ret, periods, b_mark, risk_rate, this_year_first_day,
                                                  this_week_first_day, start_date)
        except Exception as e:
            continue
        indicators['index_code'] = i
        tmp = indicators[['index_code', 'end_date'] + indicators_list + ['period']]
        out.append(tmp)

    index_indicators = pd.concat(out)
    index_indicators = no_extreme(index_indicators, col=indicators_list)
    index_indicators = index_indicators.rename(columns={'index_code': 'code', 'end_date': 'EndDate'})
    # index_indicators = index_indicators.drop(['maximum_return', 'ex_interval_return'], axis=1)
    index_indicators.loc[index_indicators['period'] == 'week', 'period'] = '0p25'
    index_indicators.loc[index_indicators['period'] == 'thisyear', 'period'] = '0'
    DbHandleUtil.save('index_indicators_week', index_indicators, 'zhijunfund')
    return {'if_success': 'success'}

def calculate_hist_index_indicators():
    # index_lst = ['Y00021', 'H00985', 'Y00029', 'Y00050JJ', 'CN6070', 'CN6071', 'CN6072', 'CN6113', 'CN6114', 'CN6115',
    #              'CN6116', 'CN6117', 'CN6118']
    index_lst = ['NHCI']
    #shzq_indexes = get_shzq_index_category()
    #index_lst = shzq_indexes['index_code'].tolist() + ['399371', '399370']

    indicators_list = ['alpha', 'annual_return', 'beta', 'interval_return', 'ex_interval_return', 'down_std',
                       'ex_annual_return', 'ex_down_std', 'ex_kurtosis', 'ex_positive_ratio', 'ex_skewness',
                       'ex_volatility', 'information_ratio', 'kurtosis', 'maximum_drawdown', 'maximum_return',
                       'positive_ratio', 'return_to_drawdown', 'sharpe', 'skewness', 'sortino', 'treynor', 'var',
                       'volatility', 'm2', 'new_high_probability', 'jensens']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'
    # 数据加载区间
    today = dt.datetime.today()
    sdate = pd.to_datetime('1990-01-01')
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    # sdate = '2010-01-01'
    edate = str(today)[:10]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]

    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    # out = list()
    for i in index_lst:
        logger.info('%s is cal' % str(i))
        index_price = get_index_price_from_daily_quote(i, sdate, edate)  # 获取指数在起始日期和截止日期之间的日收益率
        index_ret = get_index_return(index_price)
        if len(index_ret) == 0:
            index_ret = get_shzq_index_price(i, sdate, edate)
            index_ret['log_return'] = np.log(index_ret['close'] / index_ret['close'].shift(1))
        if len(index_ret) == 0:
            continue
        date_list = list()
        dates = sorted(index_ret[index_ret['end_date'] >= '2019-01-01']['end_date'].tolist())
        for date in dates[1:]:
            logger.info(date)
            this_week_first_day = find_week_first_day(date)
            this_year_first_day = find_first_day(date.strftime('%Y-%m-%d'))
            if i in ['SZ120000', 'SZ130000', 'SZ121000', 'SZ122000', 'SZ163000', 'SZ121040', 'SZ121050', 'SZ121060',
                     'SZ121020', 'SZ122010']:
                b_mark = fi_b_mark
            else:
                b_mark = equity_b_mark
            start_date = index_ret.end_date.tolist()[0]
            index_ret = index_ret.rename(columns={'log_return': 'fund_return'})
            indicators = cal_index_all_indicators(date, index_ret, periods, b_mark, this_year_first_day,
                                                  this_week_first_day, start_date)
            indicators['index_code'] = i
            tmp = indicators[['index_code', 'end_date'] + indicators_list + ['period']]
            date_list.append(tmp)
        date_list = pd.concat(date_list)
        date_list = no_extreme(date_list, col=indicators_list)
        index_indicators = date_list.rename(columns={'index_code': 'code', 'end_date': 'EndDate'})
        # index_indicators = index_indicators.drop(['maximum_return', 'ex_interval_return'], axis=1)
        index_indicators.loc[index_indicators['period'] == 'week', 'period'] = '0p25'
        index_indicators.loc[index_indicators['period'] == 'thisyear', 'period'] = '0'
        DbHandleUtil.save('index_indicators', index_indicators, 'zhijunfund')


# def calculate_mfm_index_indicators(request_id, type):
#     all_managers = get_all_managers()
#     all_managers = all_managers[all_managers['listed_state']==1].reset_index(level=0, drop=True)
#     indicators_list = ['interval_return', 'annual_return', 'maximum_drawdown',
#                        'maximum_return', 'volatility', 'sharpe']
#     equity_benchmark = '000300'
#     fi_benchmark = 'H11001'
#     sdate = pd.to_datetime('2000-01-01')
#     edate = dt.datetime.today()
#     equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
#     fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
#     equity_b_mark = get_index_return(equity_index_price)
#     equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
#     fi_b_mark = get_index_return(fi_index_price)
#     fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})
#     manager_types = get_all_listed_managers()
#     out = list()
#     for i in np.arange(len(all_managers)):
#         manager_code = all_managers['manager_code'].iloc[i]
#         manager_name = all_managers['manager_name'].iloc[i]
#         manager_type = manager_types[manager_types['manager_code'] == manager_code]
#         logger.info(manager_name)
#         if manager_type.empty:
#             continue
#         manager_type = manager_type['manager_type'].iloc[0]
#         if manager_type in [2, 4, 8]:
#             benchmark = fi_b_mark
#             index_code = fi_benchmark
#         else:
#             benchmark = equity_b_mark
#             index_code = equity_benchmark
#         manager_index = get_manager_index_all(manager_code)
#         benchmark = pd.merge(manager_index[['end_date']], benchmark[['end_date', 'index_return']],
#                              on='end_date', how='inner')
#         if benchmark.empty:
#             continue
#         asset_return = benchmark['index_return']
#         max_date = benchmark['end_date'].max()
#         min_date = benchmark['end_date'].min()
#         day_num = (max_date - min_date).days
#         interval_return_ = calculate_interval_return(asset_return)
#         if day_num == 0:
#             annual_return_ = np.nan
#         else:
#             annual_return_ = calculate_annual_return(asset_return, day_num)
#         maximum_drawdown_ = calculate_maximum_drawdown(asset_return)
#         maximum_return_ = calculate_maximum_return(asset_return)
#         volatility_ = calculate_annualized_volatility(asset_return, freq='daily')
#         sharpe_ = calculate_sharpe_ratio(asset_return, freq='daily')
#         ret = list()
#         ret.append(max_date)
#         ret.append(index_code)
#         ret.append(manager_code)
#         ret.append(manager_name)
#         ret.append(interval_return_)
#         ret.append(annual_return_)
#         ret.append(maximum_drawdown_)
#         ret.append(maximum_return_)
#         ret.append(volatility_)
#         ret.append(sharpe_)
#         ret.append(manager_type)
#         out.append(ret)
#
#     result = pd.DataFrame(out)
#     result.columns = ['end_date', 'index_code', 'manager_code', 'manager_name', 'interval_return', 'annual_return',
#                       'maximum_drawdown', 'maximum_return', 'volatility', 'sharpe', 'manager_type']
#     result = no_extreme(result, col=indicators_list)
#     DbHandleUtil.save('mfm_index_indicators', result, 'zhijunfund')
#
#     return {'if_success': 'success'}

def calculate_indexes_period_return(request_id, type):

    index_lst = ['000300', '000016', '000903', '399330', '000905', '000906', '000852', '000001', '399001', '399006',
                 '399005', '000688', 'CBA00301',
                 '000985', '000929', '000934', '000936', '000930', '000937', '000931', '000928', '000935', '000933',
                 '000932', '399372', '399373', '399374', '399375', '399376', '399377', 'HSI', '.GSPC', '.DJI', '.IXIC',
                 '.N225', '.FTSE', 'H11001', 'H11006', 'H11007', 'H11008', 'H11073', 'H11009', 'H11010', 'H11002',
                 'H11003', 'H11004', 'H11005',
                 'H11025', 'H11021', 'H11022', 'H11023', '000832', '930898', '000923',
                 '801170', '801210', '801760', '801160', '801010', '801030', '801150', '801200', '801740', '801110',
                 '801710', '801720', '801180', '801050', '801890', '801880', '801080', '801730', '801130', '801230',
                 '801750', '801140', '801770', '801020', '801040', '801780', '801790', '801120', '100000011', 'Y00021',
                 'H00985', 'Y00029', 'Y00050JJ', 'CN6070', 'CN6071', 'CN6072', 'CN6113', 'CN6114', 'CN6115', 'CN6116',
                 'CN6117', 'CN6118', '399371', '399370', 'NHCI',
                 'CBA00101', 'CBA04502', 'NHII', 'NHAI', 'NHECI', 'NHMI', 'NHPMI', 'NHNFI', 'NHFI', 'NHAUP', 'NHSCR',
                 'h00985', '892400', 'H20455', 'SPXT', '302000', '664245', 'HSIRH', 'SPXT', 'NH0100', 'CBA00101',
                 'H00985', 'CBA00101', '931078', 'NHAUP', 'AGCI', '000014.DL', '000201.ESCI', 'IMCI',
                 '932047', '931059', 'HSIRH', 'N225', 'CIS51001R', 'VN30', 'FISAULM', '899700', 'SPXT',
                 'GDAXI', 'CAC40', 'FTSE', '990500', 'CBA20101', 'TNX', 'A00230', 'SPGSCLTR', 'DWRTF'
                 ]

    shzq_indexes = get_shzq_index_category()
    shzq_codes = shzq_indexes['index_code'].tolist()
    index_lst = index_lst + shzq_codes

    # 自定义指数
    # custom_index_codes = get_custom_index_code()
    # custom_index_lst = custom_index_codes['index_code'].tolist()
    # index_lst = index_lst + custom_index_lst

    # 上证指数shzq_index_daily_quote
    sz_index_codes = get_sz_index_code()
    sz_index_lst = sz_index_codes['index_code'].tolist()
    index_lst = index_lst + sz_index_lst

    # 自定义指数的成分指数
    custom_component_index_codes = get_custom_component_index_code()
    custom_component_index_lst = custom_component_index_codes['index_code'].tolist()
    index_lst = index_lst + custom_component_index_lst

    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['index_code'].tolist()
    index_lst = index_lst + main_index_lst

    index_lst = list(set(index_lst))

    for index_code in index_lst:
        logger.info(index_code)
        max_updatetime1, date1 = get_max_index_ret_updatetime(index_code, table_name='index_weekly_ret')
        # mf_weekly_ret中该基金最大的update_time和对应的end_date
        max_updatetime2, date2 = get_max_index_ret_updatetime(index_code, table_name='index_monthly_ret')
        max_updatetime3, date3 = get_max_index_ret_updatetime(index_code, table_name='index_quarterly_ret')
        max_updatetime4, date4 = get_max_index_ret_updatetime(index_code, table_name='index_yearly_ret')
        max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
        if None in max_updatetimes:
            max_updatetime = None
        else:
            max_updatetime = min(max_updatetimes)

        if max_updatetime is None:
            df = get_index_ret_by_code(index_code)
            if df.empty:
                continue
            week_start = date1
            month_start = date2
            quarter_start = date3
            year_start = date4
        else:
            min_date = get_min_index_date_by_updatetime(index_code, max_updatetime)
            if min_date.empty:
                min_date = get_min_shzq_index_date_by_updatetime(index_code, max_updatetime)
            if min_date.empty:
                continue
            start_date, week_start, month_start, quarter_start, year_start = get_start_date(min_date)
            df = get_index_ret(index_code, start_date)
            if df.empty:
                df = get_shzq_index_ret(index_code, start_date)
            if df.empty:
                continue

        weekly_return = get_index_weekly_returns(df)
        if week_start is not None:
            weekly_return = weekly_return[weekly_return['end_date'] > week_start]
            DbHandleUtil.save('index_weekly_ret', weekly_return, 'zhijunfund',
                              ext_sql="""delete from index_weekly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, week_start),
                              del_data=False)
        else:
            DbHandleUtil.save('index_weekly_ret', weekly_return, 'zhijunfund')

        monthly_return = get_index_monthly_returns(df)
        if month_start is not None:
            monthly_return = monthly_return[monthly_return['end_date'] > month_start]
            DbHandleUtil.save('index_monthly_ret', monthly_return, 'zhijunfund',
                              ext_sql="""delete from index_monthly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, month_start),
                              del_data=False)
        else:
            DbHandleUtil.save('index_monthly_ret', monthly_return, 'zhijunfund')

        quarterly_return = get_index_quarterly_returns(df)
        if quarter_start is not None:
            quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
            DbHandleUtil.save('index_quarterly_ret', quarterly_return, 'zhijunfund',
                              ext_sql="""delete from index_quarterly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, quarter_start),
                              del_data=False)
        else:
            DbHandleUtil.save('index_quarterly_ret', quarterly_return, 'zhijunfund')

        yearly_return = get_index_yearly_returns(df)
        if year_start is not None:
            yearly_return = yearly_return[yearly_return['end_date'] > year_start]
            DbHandleUtil.save('index_yearly_ret', yearly_return, 'zhijunfund',
                              ext_sql="""delete from index_yearly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, year_start),
                              del_data=False)
        else:
            DbHandleUtil.save('index_yearly_ret', yearly_return, 'zhijunfund')

    #自定义指数，全量更新
    calculate_custom_indexes_period_return()

    return {'if_success': 'success'}

def calculate_custom_indexes_period_return(index_code=None):
    custom_index_lst = list()
    if index_code is None:
        custom_index_codes = get_custom_index_code()
        if len(custom_index_codes) == 0:
            return {'if_success': 'success'}
        custom_index_lst = custom_index_codes['index_code'].tolist()
    else:
        custom_index_lst.append(index_code)
    for index_code in custom_index_lst:
        logger.info(index_code)
        df = get_index_ret_by_code(index_code)
        if df.empty:
            continue

        weekly_return = get_index_weekly_returns(df)

        DbHandleUtil.save('index_weekly_ret', weekly_return, 'zhijunfund',
                              ext_sql="""delete from index_weekly_ret  where index_code = '%s' """ % (index_code))


        monthly_return = get_index_monthly_returns(df)

        DbHandleUtil.save('index_monthly_ret', monthly_return, 'zhijunfund',
                              ext_sql="""delete from index_monthly_ret  where index_code = '%s' """ % (index_code))


        quarterly_return = get_index_quarterly_returns(df)

        DbHandleUtil.save('index_quarterly_ret', quarterly_return, 'zhijunfund',
                              ext_sql="""delete from index_quarterly_ret where index_code = '%s' """ % (index_code))


        yearly_return = get_index_yearly_returns(df)

        DbHandleUtil.save('index_yearly_ret', yearly_return, 'zhijunfund',
                              ext_sql="""delete from index_yearly_ret  where index_code = '%s' """ % (index_code))

def calculate_benchmark_period_return(request_id, type):

    #新增业绩比较基准，把基金的业绩基准当成一种指数，MF_BenchmarkGrowthRate
    fund_benchmark_code = get_fund_benchmark_code()
    fund_benchmark_codes = fund_benchmark_code['SecuCode'].tolist()
    index_lst = fund_benchmark_codes

    for index_code in index_lst:
        logger.info(index_code)
        max_updatetime1, date1 = get_max_index_ret_updatetime(index_code, table_name='benchmark_weekly_ret')
        # mf_weekly_ret中该基金最大的update_time和对应的end_date
        max_updatetime2, date2 = get_max_index_ret_updatetime(index_code, table_name='benchmark_monthly_ret')
        max_updatetime3, date3 = get_max_index_ret_updatetime(index_code, table_name='benchmark_quarterly_ret')
        max_updatetime4, date4 = get_max_index_ret_updatetime(index_code, table_name='benchmark_yearly_ret')
        max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
        if None in max_updatetimes:
            max_updatetime = None
        else:
            max_updatetime = min(max_updatetimes)

        if max_updatetime is None:
            df = get_fund_benchmark_daily_return_new(index_code)
            if df.empty:
                continue
            week_start = date1
            month_start = date2
            quarter_start = date3
            year_start = date4
        else:
            min_date = get_min_benchmark_date_by_updatetime(index_code, max_updatetime)
            if min_date.empty:
                continue
            start_date, week_start, month_start, quarter_start, year_start = get_start_date(min_date)
            df = get_benchmark_ret(index_code, start_date)
            if df.empty:
                continue

        weekly_return = get_index_weekly_returns(df)
        if week_start is not None:
            weekly_return = weekly_return[weekly_return['end_date'] > week_start]
            DbHandleUtil.save('benchmark_weekly_ret', weekly_return, 'zhijunfund',
                              ext_sql="""delete from benchmark_weekly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, week_start),
                              del_data=False)
        else:
            DbHandleUtil.save('benchmark_weekly_ret', weekly_return, 'zhijunfund')

        monthly_return = get_index_monthly_returns(df)
        if month_start is not None:
            monthly_return = monthly_return[monthly_return['end_date'] > month_start]
            DbHandleUtil.save('benchmark_monthly_ret', monthly_return, 'zhijunfund',
                              ext_sql="""delete from benchmark_monthly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, month_start),
                              del_data=False)
        else:
            DbHandleUtil.save('benchmark_monthly_ret', monthly_return, 'zhijunfund')

        quarterly_return = get_index_quarterly_returns(df)
        if quarter_start is not None:
            quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
            DbHandleUtil.save('benchmark_quarterly_ret', quarterly_return, 'zhijunfund',
                              ext_sql="""delete from benchmark_quarterly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, quarter_start),
                              del_data=False)
        else:
            DbHandleUtil.save('benchmark_quarterly_ret', quarterly_return, 'zhijunfund')

        yearly_return = get_index_yearly_returns(df)
        if year_start is not None:
            yearly_return = yearly_return[yearly_return['end_date'] > year_start]
            DbHandleUtil.save('benchmark_yearly_ret', yearly_return, 'zhijunfund',
                              ext_sql="""delete from benchmark_yearly_ret 
                                        where index_code = '%s' 
                                        and end_date >= '%s'""" % (index_code, year_start),
                              del_data=False)
        else:
            DbHandleUtil.save('benchmark_yearly_ret', yearly_return, 'zhijunfund')

    return {'if_success': 'success'}

# %%
def get_index_weekly_returns(df):
    weekly_columns = ['index_code', 'end_date', 'year', 'week', 'weekly_return']
    return_list = ['index_log_return']
    return_weekly_list = ['weekly_return']
    index_weekly_ret = df.copy()
    index_weekly_ret['calendar'] = index_weekly_ret['end_date'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    index_weekly_return = index_weekly_ret.groupby(['index_code', 'calendar']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    index_weekly_return = index_weekly_return.rename(columns=dict(zip(return_list, return_weekly_list)))
    index_weekly_return = index_weekly_return.reset_index()
    index_weekly_return['year'] = index_weekly_return['calendar'].apply(lambda x: x[0])
    index_weekly_return['week'] = index_weekly_return['calendar'].apply(lambda x: x[1])
    index_weekly_return['end_date'] = pd.to_datetime(index_weekly_return['end_date'])
    index_weekly_return['weekly_return'] = np.exp(index_weekly_return['weekly_return']) - 1
    index_weekly_return = index_weekly_return[weekly_columns]
    return index_weekly_return


# %%
def get_index_monthly_returns(df):
    monthly_columns = ['index_code', 'end_date', 'year', 'month', 'monthly_return']
    return_list = ['index_log_return']
    return_monthly_list = ['monthly_return']
    index_monthly_ret = df.copy()
    index_monthly_ret['year'], index_monthly_ret['month'] = \
        index_monthly_ret['end_date'].apply(lambda x: x.year), \
        index_monthly_ret['end_date'].apply(lambda x: x.month)
    index_monthly_return = index_monthly_ret.groupby(['index_code', 'year', 'month']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    index_monthly_return = index_monthly_return.reset_index()
    index_monthly_day = index_monthly_ret.groupby('index_code').resample('M', on='end_date')[
        ['end_date', 'year', 'month']].last()
    index_monthly_day = index_monthly_day.drop('end_date', axis=1).reset_index()
    index_monthly_return = index_monthly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                        return_monthly_list + ['real'])))
    index_monthly_return = index_monthly_day.merge(index_monthly_return, on=['index_code', 'year', 'month'], how='left')
    index_monthly_return.loc[index_monthly_return['real'].isna(), 'real'] = index_monthly_return['end_date']
    index_monthly_return = index_monthly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    index_monthly_return['year'] = index_monthly_return['end_date'].apply(lambda x: x.year)
    index_monthly_return['month'] = index_monthly_return['end_date'].apply(lambda x: x.month)
    index_monthly_return['end_date'] = pd.to_datetime(index_monthly_return['end_date'])
    index_monthly_return['monthly_return'] = np.exp(index_monthly_return['monthly_return']) - 1
    index_monthly_return = index_monthly_return[monthly_columns]
    return index_monthly_return


def get_index_quarterly_returns(df):
    quarterly_columns = ['index_code', 'end_date', 'year', 'quarter', 'quarterly_return']
    return_list = ['index_log_return']
    return_quarterly_list = ['quarterly_return']
    index_quarterly_ret = df.copy()
    index_quarterly_ret['year'], index_quarterly_ret['quarter'] = \
        index_quarterly_ret['end_date'].apply(lambda x: x.year), \
        index_quarterly_ret['end_date'].apply(lambda x: x.quarter)
    index_quarterly_return = index_quarterly_ret.groupby(['index_code', 'year', 'quarter']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    index_quarterly_return = index_quarterly_return.reset_index()
    index_quarterly_day = index_quarterly_ret.groupby('index_code').resample('Q', on='end_date')[
        ['end_date', 'year', 'quarter']].last()
    index_quarterly_day = index_quarterly_day.drop('end_date', axis=1).reset_index()
    index_quarterly_return = index_quarterly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                            return_quarterly_list + ['real'])))
    index_quarterly_return = index_quarterly_day.merge(index_quarterly_return,
                                                       on=['index_code', 'year', 'quarter'], how='left')
    index_quarterly_return.loc[index_quarterly_return['real'].isna(), 'real'] = index_quarterly_return['end_date']
    index_quarterly_return = index_quarterly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    index_quarterly_return['year'] = index_quarterly_return['end_date'].apply(lambda x: x.year)
    index_quarterly_return['quarter'] = index_quarterly_return['end_date'].apply(lambda x: x.quarter)
    index_quarterly_return['end_date'] = pd.to_datetime(index_quarterly_return['end_date'])
    index_quarterly_return['quarterly_return'] = np.exp(index_quarterly_return['quarterly_return']) - 1
    index_quarterly_return = index_quarterly_return[quarterly_columns]
    return index_quarterly_return


def get_index_yearly_returns(df):
    yearly_columns = ['index_code', 'end_date', 'year', 'yearly_return']
    return_list = ['index_log_return']
    return_yearly_list = ['yearly_return']
    index_yearly_ret = df.copy()
    index_yearly_ret['year'] = index_yearly_ret['end_date'].apply(lambda x: x.year)
    index_yearly_return = index_yearly_ret.groupby(['index_code', 'year']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    index_yearly_return = index_yearly_return.reset_index()
    index_yearly_day = index_yearly_ret.groupby('index_code').resample('Y', on='end_date')[
        ['end_date', 'year']].last()
    index_yearly_day = index_yearly_day.drop('end_date', axis=1).reset_index()
    index_yearly_return = index_yearly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_yearly_list + ['real'])))
    index_yearly_return = index_yearly_day.merge(index_yearly_return, on=['index_code', 'year'], how='left')
    index_yearly_return.loc[index_yearly_return['real'].isna(), 'real'] = index_yearly_return['end_date']
    index_yearly_return = index_yearly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    index_yearly_return['year'] = index_yearly_return['end_date'].apply(lambda x: x.year)
    index_yearly_return['end_date'] = pd.to_datetime(index_yearly_return['end_date'])
    index_yearly_return['yearly_return'] = np.exp(index_yearly_return['yearly_return']) - 1
    index_yearly_return = index_yearly_return[yearly_columns]
    return index_yearly_return


if __name__ == '__main__':
    #calculate_index_indicators_track('request_id', 'type')
    #input()
    #date = '2025-10-09'
    calculate_index_indicators("request_id", "type")
    print('over')

    # #input()
    # date_list = ['2024-12-31','2023-12-29','2022-12-30','2021-12-31','2020-12-31','2019-12-31','2018-12-28','2017-12-29','2016-12-30']
    # for date in date_list:
    #      print(date)
    #      calculate_index_indicators("request_id", "type",end_date=date)
    # print('over')
    # input()
    # #周收益先跑一遍
    # #calculate_indexes_period_return('request_id', 'type')
    # #input()
    # #calculate_index_indicators("request_id", "type")
    # #calculate_index_indicators_week("request_id", "type",end_date='2025-04-03')
    # #input()
    # # SELECT * FROM index_daily_quote  -- sync_index_daily_quote.py 699
    # # SELECT * FROM index_weekly_ret  -- index_indicators_calculator.py  calculate_indexes_period_return  991
    # # SELECT * FROM index_indicators  -- index_indicators_calculator.py  calculate_index_indicators 608
    # # SELECT * FROM index_indicators_week where code = 'NHAI'
    #
    # arguments = sys.argv
    #
    # end_date = dt.datetime.today()
    # num = 1
    #
    # if len(arguments) > 2:
    #    end_date = arguments[1]
    #    num = int(arguments[2])
    # elif len(arguments) > 1:
    #    end_date = arguments[1]
    #    num = 1
    # #end_date = '2024-09-30'
    # #num = 1
    # # save_data()
    # #calculate_index_indicators('', '')
    # #calculate_index_indicators("request_id", "type")
    #
    # #calculate_index_indicators_week("request_id", "type",end_date=end_date)
    # #calculate_indexes_period_return("request_id", "type")
    # #calculate_hist_index_indicators()
    # #calculate_benchmark_period_return("request_id", "type")
    # #calculate_custom_indexes_period_return('CI900000042')
    # #2024-12-06 40
    # date_list = get_last_weekend(end_date, num)
    # for date in date_list:
    #     logger.info(date)
    #     calculate_index_indicators_week("request_id", "type", end_date=date)