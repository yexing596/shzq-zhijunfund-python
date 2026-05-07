# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
计算各种指数的各种指标
@author: Administrator
"""

from __future__ import division
import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import relativedelta
from dateutil import parser
import math
import statsmodels.api as sm
from app.repository.index_daily_quote import get_index_close_price
from app.repository.QT_TradingDayNew import get_trading_days
from app.utils import *
from app.common.log import logger
from datetime import datetime


def price_to_rev(netlist):
    r = list()
    for i in range(1, len(netlist)):
        r.append(math.log(netlist[i] / netlist[i - 1]))

    return r


# 累计收益率
def cumror(netlist):
    '''
    :param netlist:净值曲线
    :return: 累计收益
    '''
    return math.pow(netlist[-1] / netlist[0], 1) - 1


# 累计超额收益率
def ex_cumror(netlist1, netlist2):
    cumror1 = cumror(netlist1)
    cumror2 = cumror(netlist2)

    return cumror1 - cumror2


# 年化收益率
def annror(netlist, days):
    '''
    :param netlist:净值曲线
    :return: 年化收益
    '''
    annror_ = (1 + cumror(netlist)) ** (1 / (days / 365)) - 1
    return annror_


# 超额年化收益率
def ex_annror(netlist1, netlist2, days):
    ex_annror_1 = annror(netlist1, days)
    ex_annror_2 = annror(netlist2, days)
    return ex_annror_1 - ex_annror_2


# 计算峰度
def kurtosis(netlist):
    r = price_to_rev(netlist)
    s = pd.Series(r)

    return s.kurt()


# 超额收益率的峰度
def ex_kurtosis(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    r2 = price_to_rev(netlist2)
    ex_r = list()
    for i in range(len(r1)):
        ex_r.append(r1[i] - r2[i])
    s = pd.Series(ex_r)

    return s.kurt()


# 计算偏度
def skewness(netlist):
    r = price_to_rev(netlist)
    s = pd.Series(r)

    return s.skew()


# 超额收益率的偏度
def ex_skewness(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    r2 = price_to_rev(netlist2)
    ex_r = list()
    for i in range(len(r1)):
        ex_r.append(r1[i] - r2[i])
    s = pd.Series(ex_r)

    return s.skew()


# 计算正收益率占比
def positive_ratio(netlist):
    r = price_to_rev(netlist)
    p = [i for i in r if i > 0]

    return len(p) / len(r)


# 计算超额收益率正收益占比
def ex_positive_ratio(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    r2 = price_to_rev(netlist2)
    ex_r = list()
    for i in range(len(r1)):
        ex_r.append(r1[i] - r2[i])

    p = [i for i in ex_r if i > 0]

    return len(p) / len(ex_r)


# 计算收益率年化波动率：
def volatility(netlist):
    r = price_to_rev(netlist)

    return np.std(r, ddof=1) * math.pow(252, 0.5)


# 计算超额收益率年化波动率
def ex_volatility(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    r2 = price_to_rev(netlist2)
    ex_r = list()
    for i in range(len(r1)):
        ex_r.append(r1[i] - r2[i])

    return np.std(ex_r, ddof=1) * math.pow(252, 0.5)


# 最大回撤率
def maxretrace(netlist):
    r = price_to_rev(netlist)
    asset_return = pd.Series(r)
    if len(asset_return) > 1:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min()
    else:
        mdd = np.nan
    return mdd


# 高水位回撤率
def avgretrace(netlist):
    '''
    :param list:netlist
    :return: 平均回撤率
    '''
    everyRetrace = list()
    for i in range(len(netlist) - 1):
        t = netlist[:(len(netlist) - i)]
        t_max = max(t)
        retrace = ((t_max - t[-1]) / t_max) * (0.9 ** (i))
        everyRetrace.append(retrace)

    return (sum(everyRetrace))


# 基于历史法计算Var
def var(netlist, a=0.01):
    '''
    :param list:netlist
    :return: 平均回撤率
    '''
    # from scipy.stats import norm

    r = price_to_rev(netlist)
    r_s = pd.Series(r)
    # r_s_p = r_s.rolling(period).apply(np.sum, raw=True)
    r_s = r_s.dropna()
    var = np.quantile(r_s, a, interpolation='linear')

    return (var)


def down_std(netlist):
    multiplier = 252
    r = price_to_rev(netlist)
    asset_return = pd.Series(r)

    target_return = 0.03 / multiplier

    if asset_return is not None:

        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan

    return downside_volatility


def ex_down_std(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    asset_return = pd.Series(r1)
    r2 = price_to_rev(netlist2)
    bemark = pd.Series(r2)
    multiplier = 252

    if asset_return is not None:

        downside_return = asset_return - bemark
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan

    return downside_volatility


# 收益风险指标
# 计算alpha，beta
def alpha_and_beta(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    asset_return = pd.Series(r1)
    r2 = price_to_rev(netlist2)
    index_return = pd.Series(r2)
    multiplier = 252
    rf = 0.03 / multiplier
    if asset_return is not None and index_return is not None:
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        alpha = model.params.iloc[0]
        alpha = multiplier * alpha
        if len(y) > 1:
            beta = model.params.iloc[1]
        else:
            beta = np.nan
    else:
        alpha = np.nan
        beta = np.nan

    return alpha, beta


# 夏普比率
def yearsharpRatio(netlist):
    r = price_to_rev(netlist)
    asset_return = pd.Series(r)
    multiplier = 252

    if asset_return is not None:

        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)

        sharpe_ratio = (annualized_return - 0.03) / annualized_vol

    else:
        sharpe_ratio = np.nan
    if sharpe_ratio > 90:
        return 90
    elif sharpe_ratio < -90:
        return -90
    return sharpe_ratio


# 索提诺比率
def sortinoratio(netlist):
    r = price_to_rev(netlist)
    asset_return = pd.Series(r)
    multiplier = 252

    if asset_return is not None:

        target_return = 0.03 / multiplier

        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility
        if sortino_ratio > 90:
            return 90
        elif sortino_ratio < -90:
            return -90
    else:
        sortino_ratio = np.nan

    return sortino_ratio


# 信息比率
def ir(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    asset_return = pd.Series(r1)
    r2 = price_to_rev(netlist2)
    index_return = pd.Series(r2)
    multiplier = 252

    if asset_return is not None and index_return is not None:

        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)

        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()

        information_ratio = (asset_annualized_return - index_annualized_return) / tracking_error
        if information_ratio > 90:
            information_ratio = 90
        elif information_ratio < -90:
            information_ratio = -90
    else:
        information_ratio = np.nan

    return information_ratio


# 收益回撤比
def rd(netlist, days):
    rd = annror(netlist, days) / maxretrace(netlist)
    if rd > 90:
        return 90
    elif rd < -90:
        return -90
    else:
        return rd


# 特雷诺比率
def treynor(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    asset_return = pd.Series(r1)
    r2 = price_to_rev(netlist2)
    index_return = pd.Series(r2)
    multiplier = 252
    rf = 0.03 / multiplier
    if asset_return is not None and index_return is not None:
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        # alpha = model.params[0]
        if len(y) > 1:
            beta = model.params.iloc[1]
        else:
            beta = np.nan

        annualized_return = multiplier * asset_return.mean()

        treynor_ratio = (annualized_return - 0.03) / beta
        if treynor_ratio > 90:
            return 90
        elif treynor_ratio < -90:
            return -90

    else:
        treynor_ratio = np.nan

    return treynor_ratio


def cal_indicator(mo, nv, month_period, b_mark, first_day, week_first_day, tradingdays):
    res = list()
    for idx, group in mo.groupby('code'):
        # print(idx)
        # print(group)
        # if idx not in [2940]:
        #     break
        tmp = group.copy()
        for p in month_period:
            # print(p)
            if p == 0:
                tmp['start_time'] = max(tradingdays[tradingdays['TradingDay'] <= first_day]['TradingDay'])
            elif p == '0p25':
                tmp['start_time'] = max(tradingdays[tradingdays['TradingDay'] <= week_first_day]['TradingDay'])
            else:
                tmp['start_time'] = tmp.TradingDay.apply(lambda x: max(tradingdays[tradingdays['TradingDay']
                                                                    <= x - relativedelta(months=p)]['TradingDay']))
            fund_net = nv[nv['code'] == idx]
            for itdx, row in tmp.iterrows():
                ret = list()
                s_time = row['start_time']
                e_time = row['TradingDay']
                day_count = (e_time - s_time).days
                tmp_net = fund_net[(fund_net['TradingDay'] >= s_time)
                                   & (fund_net['TradingDay'] <= e_time)]
                benchmark_net = b_mark[(b_mark['TradingDay'] >= s_time)
                                       & (b_mark['TradingDay'] <= e_time)]
                fund = tmp_net[['TradingDay', 'close']]
                benchmark = benchmark_net[['TradingDay', 'close']].rename(columns={'close': 'benchmark_close'})
                fund_benchmark = pd.merge(fund, benchmark, on='TradingDay', how='inner')
                fund_benchmark = fund_benchmark.sort_values(by='TradingDay')
                if p in ['0p25', 1]:
                    p1 = 0
                else:
                    p1 = p
                if len(fund_benchmark) >= (p1 * 20 * 0.8 + 1):
                    day_11 = fund_benchmark.TradingDay.tolist()[-1]
                    try:
                        fund_net_list = fund_benchmark.close.tolist()
                        benchmark_net_list = fund_benchmark.benchmark_close.tolist()
                        # InnerCode = idx
                        # EndDate = e_time
                        cumror_ = cumror(fund_net_list)
                        ex_cumror_ = ex_cumror(fund_net_list, benchmark_net_list)
                        annror_ = annror(fund_net_list, day_count)
                        ex_annror_ = ex_annror(fund_net_list, benchmark_net_list, day_count)
                        kurtosis_ = kurtosis(fund_net_list)
                        ex_kurtosis_ = ex_kurtosis(fund_net_list, benchmark_net_list)
                        skewness_ = skewness(fund_net_list)
                        ex_skewness_ = ex_skewness(fund_net_list, benchmark_net_list)
                        positive_ratio_ = positive_ratio(fund_net_list)
                        ex_positive_ratio_ = ex_positive_ratio(fund_net_list, benchmark_net_list)
                        volatility_ = volatility(fund_net_list)
                        ex_volatility_ = ex_volatility(fund_net_list, benchmark_net_list)
                        maxretrace_ = maxretrace(fund_net_list)
                        avgretrace_ = avgretrace(fund_net_list)
                        var_1 = var(fund_net_list)
                        # var_3 = var(fund_net_list, 3)
                        # var_5 = var(fund_net_list, 5)
                        down_risk_ = down_std(fund_net_list)
                        down_std_ = ex_down_std(fund_net_list, benchmark_net_list)
                        alpha_beta = alpha_and_beta(fund_net_list, benchmark_net_list)
                        yearsharpRatio_ = yearsharpRatio(fund_net_list)
                        sortinoratio_ = sortinoratio(fund_net_list)
                        ir_ = ir(fund_net_list, benchmark_net_list)
                        rd_ = rd(fund_net_list, day_count)
                        treynor_ = treynor(fund_net_list, benchmark_net_list)

                        ret.append(idx)
                        ret.append(day_11)
                        ret.append(cumror_)
                        ret.append(ex_cumror_)
                        ret.append(annror_)
                        ret.append(ex_annror_)
                        ret.append(kurtosis_)
                        ret.append(ex_kurtosis_)
                        ret.append(skewness_)
                        ret.append(ex_skewness_)
                        ret.append(positive_ratio_)
                        ret.append(ex_positive_ratio_)
                        ret.append(volatility_)
                        ret.append(ex_volatility_)
                        ret.append(maxretrace_)
                        ret.append(avgretrace_)
                        ret.append(var_1)
                        # ret.append(var_3)
                        # ret.append(var_5)
                        ret.append(down_risk_)
                        ret.append(down_std_)
                        ret.append(alpha_beta[0])
                        ret.append(alpha_beta[1])
                        ret.append(yearsharpRatio_)
                        ret.append(sortinoratio_)
                        ret.append(ir_)
                        ret.append(rd_)
                        ret.append(treynor_)
                        ret.append(p)
                        res.append(ret)

                    except:
                        ret.append(idx)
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
                        ret.append(p)
                        res.append(ret)
                else:
                    ret.append(idx)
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
                    res.append(ret)
    result = pd.DataFrame(res)
    result.columns = ['InnerCode', 'EndDate', 'cumror', 'ex_cumror'
        , 'annual_return', 'ex_annual_return', 'kurtosis', 'ex_kurtosis'
        , 'skewness', 'ex_skewness', 'positive_ratio'
        , 'ex_positive_ratio', 'volatility'
        , 'ex_volatility', 'maximum_drawdown', 'avgretrace'
        , 'var', 'down_std'
        , 'ex_down_std', 'alpha', 'beta', 'sharpe'
        , 'sortino', 'ir', 'rd', 'treynor', 'period']
    return result


# 列去极值
def filter_extreme_3sigma(series, n=3):  # 3 sigma
    mean = series.mean()
    std = series.std()
    max_range = mean + n * std
    min_range = mean - n * std
    return np.clip(series, min_range, max_range)


# 列去极值
def filter_extreme_MAD(series, n=10):  # 3 MAD
    median = series.quantile(0.5)
    new_median = ((series - median).abs()).quantile(0.50)
    max_range = median + n * new_median
    min_range = median - n * new_median
    return np.clip(series, min_range, max_range)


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
    # tmp = parser.parse(day)
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return res


def save_data():
    index_lst = ['000300', '000016', '000903', '399330', '000905', '000906', '000852', '000001', '399001', '399006',
                 '399005',
                 '000985', '000929', '000934', '000936', '000930', '000937', '000931', '000928', '000935', '000933',
                 '000932', '399372', '399373', '399374', '399375', '399376', '399377', 'HSI', '.GSPC', '.DJI', '.IXIC',
                 '.N225', '.FTSE', 'H11001', 'H11025', 'H11021', 'H11022', 'H11023', '000832', '930898', 'NHCI']
    # 获取基金池时间
    benchmark = '399300'
    # 数据加载区间
    today = datetime.today()
    sdate = str(today - relativedelta(months=62))[:10]
    # sdate = '2010-01-01'
    edate = str(today)[:10]
    tradingdays = get_trading_days(sdate, edate)
    # this_week_first_day = find_week_first_day(edate)
    # month_period = ['0p25', 0, 1, 3, 6, 12, 24, 36, 60]
    b_mark = get_index_close_price(benchmark, sdate, edate)
    out = list()
    for i in index_lst:
        logger.info('%s is cal' % str(i))
        nv = get_index_close_price(i, sdate, edate)
        if len(nv) > 0:
            lastday = nv.TradingDay.tolist()[-1]
            mo = nv[nv['TradingDay'] == lastday]
            this_week_first_day = find_week_first_day(lastday)
            this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
            ## 指标计算
            # 日频转月频的数据
            # print('cal_indicators')
            month_period = ['0p25', 0, 1, 3, 6, 12, 24, 36, 60]
            indicators = cal_indicator(mo, nv, month_period, b_mark, this_year_first_day,
                                       this_week_first_day, tradingdays)
            tmp = indicators[
                ['InnerCode', 'EndDate', 'cumror', 'annual_return', 'ex_annual_return', 'kurtosis', 'ex_kurtosis'
                    , 'skewness', 'ex_skewness', 'positive_ratio'
                    , 'ex_positive_ratio', 'volatility'
                    , 'ex_volatility', 'maximum_drawdown', 'avgretrace'
                    , 'var', 'down_std'
                    , 'ex_down_std', 'alpha', 'beta', 'sharpe'
                    , 'sortino', 'ir', 'rd', 'treynor', 'period']]
            out.append(tmp)
    result = pd.concat(out)
    result = result.rename(columns={'InnerCode': 'code', 'cumror': 'interval_return', 'avgretrace': 'avg_drawdown',
                                    'ir': 'information_ratio',
                                    'rd': 'return_to_drawdown'})
    result = result.dropna(subset=['EndDate'])
    indicators_list = ['interval_return', 'annual_return', 'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness',
                       'ex_skewness', 'positive_ratio', 'ex_positive_ratio', 'volatility', 'ex_volatility',
                       'maximum_drawdown', 'avg_drawdown', 'var', 'down_std', 'ex_down_std', 'alpha',
                       'beta', 'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown',
                       'treynor', 'new_high_probability', 'jensens']
    result = no_extreme(result, col=indicators_list)
    DbHandleUtil.save('index_indicators', result)
    return {'if_success': 'success'}


# 市场轮动表现接口
def get_market_performance(request_id, type):
    sub_funds = ['H11023', 'H11021', 'H11022', '000300', '000905', '399006', 'H11001', '000832', '000935', '000932', '000933']
    query = """select code, EndDate, interval_return, period
            from index_indicators 
            where code in %s and period in (1,3,6,12)
            order by code, period, EndDate desc
            """ % (str(tuple(sub_funds)).replace(',)', ')'))
    index_interval = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    interval_indicators = index_interval.groupby(['code', 'period']).first().reset_index()
    date_today = interval_indicators.EndDate.min()
    year_start = pd.to_datetime(datetime(date_today.year-3, 1, 1, 0, 0))
    query = """select index_code code, end_date date, growth_rate 
    from index_daily_quote 
    where index_code in %s and end_date >= '%s'
    """ % (str(tuple(sub_funds)).replace(',)', ')'), year_start)
    index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_return['calendar'] = index_return['date'].apply(lambda x: x.strftime('%Y'))
    index_returns = index_return.groupby(['code', 'calendar'])['growth_rate'].apply(lambda x: (x + 1).prod() - 1).reset_index()
    result = interval_indicators[interval_indicators.period == '1'][['code', 'EndDate', 'interval_return']].rename(columns={'interval_return': '1'})
    for i in ['3', '6', '12']:
        result = result.merge(interval_indicators[interval_indicators.period == i][['code', 'EndDate', 'interval_return']],
                          how='left', on=['code', 'EndDate']).rename(columns={'interval_return': i})
    for j in [str(date_today.year), str(date_today.year-1), str(date_today.year-2), str(date_today.year-3)]:
        result = result.merge(index_returns[index_returns.calendar == j][['code', 'growth_rate']],
                          how='left', on=['code']).rename(columns={'growth_rate': j})
    result = result.sort_values('1', ascending=False)
    return result


def calculate_indexes_latest_period_return(request_id, type, index_codes, frequency, end_date):
    end_date = pd.to_datetime(end_date)
    if frequency == 'month':
        begin_date = end_date - pd.offsets.MonthEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year) + '-' + str(end_date.month)
    elif frequency == 'quarter':
        begin_date = end_date - pd.offsets.QuarterEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year) + '-' + str(end_date.quarter)
    else:
        begin_date = end_date - pd.offsets.YearEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year)
    query = """
    select index_code, end_date, growth_rate
    from index_daily_quote
    where index_code in ('{codes}')
    and end_date >= '{start}'
    and end_date <= '{end}'
    order by index_code, end_date
    """.format(codes="','".join(str(i) for i in index_codes), start=begin_date, end=end_date)
    indexs_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    indexs_return = indexs_return.groupby('index_code')['growth_rate'].apply(lambda x: (x+1).cumprod().iloc[-1] - 1)
    indexs_return = indexs_return.reset_index()
    indexs_return = indexs_return.sort_values(by='index_code')
    indexs_return = indexs_return.rename(columns={'growth_rate': freq_column})
    indexs_return = indexs_return.pivot_table(columns='index_code', values=freq_column).reset_index()
    indexs_return = indexs_return.rename(columns={'index': 'enddate'})
    indexs_return = indexs_return.to_dict(orient='records')
    return indexs_return


def calculate_shzq_indexes_latest_period_return(request_id, type, index_codes, frequency, end_date):
    end_date = pd.to_datetime(end_date)
    if frequency == 'month':
        begin_date = end_date - pd.offsets.MonthEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year) + '-' + str(end_date.month)
    elif frequency == 'quarter':
        begin_date = end_date - pd.offsets.QuarterEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year) + '-' + str(end_date.quarter)
    else:
        begin_date = end_date - pd.offsets.YearEnd(1) + relativedelta(days=1)
        freq_column = str(end_date.year)
    query = """
        select index_code, end_date, growth_rate
        from shzq_index_daily_quote
        where index_code in ('{codes}')
        and end_date >= '{start}'
        and end_date <= '{end}'
        order by index_code, end_date
        """.format(codes="','".join(str(i) for i in index_codes), start=begin_date, end=end_date)
    shzq_indexs_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    shzq_indexs_return = shzq_indexs_return.groupby('index_code')['growth_rate'].apply(
        lambda x: (x + 1).cumprod().iloc[-1] - 1)
    shzq_indexs_return = shzq_indexs_return.reset_index()
    shzq_indexs_return = shzq_indexs_return.sort_values(by='index_code')
    shzq_indexs_return = shzq_indexs_return.rename(columns={'growth_rate': freq_column})
    shzq_indexs_return = shzq_indexs_return.pivot_table(columns='index_code', values=freq_column).reset_index()
    shzq_indexs_return = shzq_indexs_return.rename(columns={'index': 'enddate'})
    shzq_indexs_return = shzq_indexs_return.to_dict(orient='records')
    return shzq_indexs_return


if __name__ == '__main__':
    # n = get_market_performance(1, 1)
    request_id = '111'
    type = '222'
    end_date = '2022-09-05'
    index_codes = ["SZ101010","SZ101020","SZ102010","SZ102020","SZ111010"]
    # index_codes = ["CN6070", "CN6071", "CN6072", "CN6113", "CN6114", "CN6115", "CN6116",
    #                    "CN6117", "CN6118", "000985", "H11001"]
    frequency = 'month'
    df = calculate_shzq_indexes_latest_period_return(request_id, type, index_codes,
                                                frequency, end_date)
    print("V")
