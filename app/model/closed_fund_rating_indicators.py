# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
@author: Administrator
"""

from __future__ import division
import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import relativedelta
import math
import statsmodels.api as sm
from scipy import stats
from app.repository.MF_FundArchives import fund_pool_rank
from app.repository.MF_FundNetValueRe import accumulated_unit_nv_indicator
from app.repository.QT_IndexQuote import index_price
from app.repository.fund_type import get_fund_type
from app.utils import *
from app.common.log import logger


def select_fund_pool(fund, fundnv, b_mark):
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
    fund_lst = list()
    fund_lst.append(fund)
    ac_nv = fundnv.copy()
    jy = b_mark[['Tradingday', 'ClosePrice']]
    jy = jy.rename(columns={'Tradingday': 'jy_date', 'ClosePrice': 'jy_ClosePrice'})
    if len(ac_nv) > 0:
        result = list()
        for i in fund_lst:
            res = list()
            # print(i)
            fund = i
            fund_nv = ac_nv[ac_nv['InnerCode'] == fund]
            fund_nv = fund_nv[['EndDate', 'AccumulatedUnitNV']]
            fund_date_lst = fund_nv.EndDate.tolist()
            if len(fund_date_lst) > 0:
                s_day = fund_date_lst[0]
                e_day = fund_date_lst[-1]
                jy_fund = jy[(jy['jy_date'] >= s_day) & (jy['jy_date'] <= e_day)]
                fund_actual_length = len(jy_fund)
                ret = pd.merge(jy_fund, fund_nv, left_on='jy_date', right_on='EndDate', how='outer')
                is_nan_num = ret.isna().sum()
                fund_less = is_nan_num.iloc[3]
                fund_more = is_nan_num.iloc[0]
                res.append(i)
                res.append(fund_actual_length)
                res.append(fund_less)
                res.append(fund_more)
                result.append(res)
        fund_data_less_stat = pd.DataFrame(result)
        fund_data_less_stat.columns = ['innercode', 'data_ length', 'fund_data_less', 'fund_data_more']
        fund_data_less_stat['valid_ratio'] = fund_data_less_stat['fund_data_less'] / fund_data_less_stat['data_ length']
        fund_unus = fund_data_less_stat.query("valid_ratio > 0.15").innercode.to_list()
        fund_regular = fund_data_less_stat.query("valid_ratio <= 0.15").innercode.to_list()
        return fund_unus, fund_regular, fund_data_less_stat
    else:
        return [], [], []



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

    return np.std(r, ddof=1) * math.pow(52, 0.5)


# 计算超额收益率年化波动率
def ex_volatility(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    r2 = price_to_rev(netlist2)
    ex_r = list()
    for i in range(len(r1)):
        ex_r.append(r1[i] - r2[i])

    return np.std(ex_r, ddof=1) * math.pow(52, 0.5)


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
    var = var / math.pow(5, 0.5)
    return var


def down_std(netlist):
    multiplier = 52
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
    multiplier = 52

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
    multiplier = 52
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
    multiplier = 52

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
    multiplier = 52

    if asset_return is not None:

        target_return = 0.03 / multiplier

        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility

    else:
        sortino_ratio = np.nan

    return sortino_ratio


# 信息比率
def ir(netlist1, netlist2):
    r1 = price_to_rev(netlist1)
    asset_return = pd.Series(r1)
    r2 = price_to_rev(netlist2)
    index_return = pd.Series(r2)
    multiplier = 52

    if asset_return is not None and index_return is not None:

        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)

        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()

        information_ratio = (asset_annualized_return - index_annualized_return) / tracking_error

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
    multiplier = 52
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


def cal_indicator(mo, fund_nv_backfill, month_period, b_mark):
    res = list()
    for idx, group in mo.groupby('InnerCode'):
        # print(idx)
        # if idx not in [2940]:
        #     break
        tmp = group.copy()
        for p in month_period:
            # print(p)
            tmp['start_time'] = tmp.EndDate.apply(lambda s: s - relativedelta(months=p))
            fund_net = fund_nv_backfill[fund_nv_backfill['InnerCode'] == idx]
            for itdx, row in tmp.iterrows():
                ret = list()
                s_time = row['start_time']
                e_time = row['EndDate']
                day_count = (e_time - s_time).days
                tmp_net = fund_net[(fund_net['EndDate'] >= s_time)
                                   & (fund_net['EndDate'] <= e_time)]
                benchmark_net = b_mark[(b_mark['Tradingday'] >= s_time)
                                       & (b_mark['Tradingday'] <= e_time)]
                fund = tmp_net[['EndDate', 'AccumulatedUnitNV']]
                benchmark = benchmark_net[['Tradingday', 'ClosePrice']]
                fund_benchmark = pd.merge(fund, benchmark, left_on='EndDate'
                                          , right_on='Tradingday', how='inner')
                fund_benchmark = fund_benchmark.sort_values(by='EndDate')
                if len(tmp_net) >= p * 4 * 0.8:
                    day_11 = fund_benchmark.EndDate.tolist()[-1]
                    try:
                        fund_net_list = fund_benchmark.AccumulatedUnitNV.tolist()
                        benchmark_net_list = fund_benchmark.ClosePrice.tolist()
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
                        # ret.append(np.nan)
                        # ret.append(np.nan)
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
                    # ret.append(np.nan)
                    # ret.append(np.nan)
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


# 指标集合去极值
def no_extreme(df, col):
    tmp = df.copy()
    for i in col:
        tmp.loc[:, i] = filter_extreme_MAD(tmp.loc[:, i])
    return tmp


def rank_fund(fund, rev_daily):
    tmp = fund[['InnerCode', 'first_class_type']].merge(rev_daily, on='InnerCode')
    ret = list()
    ind_lst = tmp.columns.tolist()[4:-1]
    for idx, group_ in tmp.groupby(['first_class_type', 'period']):
        print(idx)
        temp = group_.copy()
        for i in ind_lst:
            if i not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'avg_drawdown', 'var',
                         'down_std', 'ex_down_std']:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=False)
            else:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=True)
        temp['rank_all_num'] = len(temp)
        ret.append(temp)
    result = pd.concat(ret)
    return result


def save_data():
    ### 定义变量
    # 获取基金池时间
    benchmark = '399300'
    #  每周公布净值
    u_lst = [18791, 19154, 19155, 20254, 20255, 23078, 23079, 23383, 23384, 23703, 23704, 23883, 23997, 23998, 24038,
             24312, 24313, 24465, 24466, 24499, 24500, 24534, 24540, 24541, 24914, 24973, 24974, 29844, 30159, 30332,
             30333, 30336, 30337, 30343, 30465, 30466, 30473, 30516, 30684, 30685, 30749, 30750, 32852, 33173, 33174,
             34871, 37199, 37672, 37673, 38079, 38080, 39393, 40374, 40375, 40976, 41859, 42826, 43040, 43041, 43369,
             43615, 43616, 45122, 48348, 49100, 49393, 53446, 53801, 53987, 54459, 55715, 57050, 61230, 61880, 62158,
             64090, 64195, 65570, 65571, 66243, 66244, 67399, 67400, 68260, 68261, 70145, 70146, 70543, 70545, 71311,
             71652, 72888, 74085, 74086, 74907, 75505, 76931, 77373, 77940, 78667, 78789, 82553, 82936, 82950, 82951,
             84563, 84564, 84846, 84847, 85238, 85239, 85465, 86614, 86615, 86839, 87479, 88216, 88229, 89205, 89385,
             89386, 90504, 91207, 91208, 91778, 92001, 92002, 92005, 92006, 92099, 92459, 92460, 93301, 93302, 93550,
             94375, 94376, 95204, 95205, 95369, 95370, 95871, 95872, 95879, 96648, 96649, 96661, 96662, 97001, 97003,
             97523, 98722, 99029, 99030, 99036, 100082, 100083, 100084, 100085, 100129, 100130, 100854, 102716, 102717,
             103087, 103088, 103352, 104135, 104747, 105129, 105724, 106226, 106530, 106531, 106937, 106938, 107080,
             107595, 107597, 108875, 108876, 109646, 109647, 109969, 109970, 109971, 110422, 110820, 111683, 111811,
             112643, 112644, 113171, 113802, 113803, 116181, 116380, 117050, 117051, 117693, 117694, 117986, 118411,
             118412, 118413, 118414, 118541, 119610, 119611, 119612, 119886, 119957, 119958, 120302, 121244, 122004,
             122005, 122277, 122278, 122279, 123758, 124121, 126749, 127888, 127889, 128788, 128789, 130090, 131823,
             134530, 134531, 135689, 135690, 136202, 136203, 136338, 136339, 136680, 136890, 136892, 139033, 139215,
             139216, 139405, 139539, 139541, 139565, 139568, 141506, 141507, 142095, 143048, 143289, 143291, 143293,
             143636, 145140, 145320, 145810, 145853, 145854, 146600, 146666, 147255, 148281, 148282, 148516, 149451,
             149774, 150065, 150067, 150068, 150256, 150675, 150863, 150864, 150880, 150881, 151612, 151673, 151977,
             151984, 151985, 152351, 152904, 153188, 153199, 153900, 153901, 154163, 154567, 154568, 154569, 154718,
             155253, 155254, 155700, 155704, 156122, 156365, 156707, 157417, 157636, 157661, 157876, 157946, 157965,
             158725, 158727, 158729, 158732, 158733, 158961, 158963, 158965, 159012, 159196, 159197, 159889, 160467,
             160478, 160731, 161011, 161172, 161528, 161529, 161661, 161859, 161860, 162176, 162312, 162577, 162578,
             162979, 162980, 163184, 163999, 164193, 164540, 165540, 165553, 165554, 165690, 165706, 165707, 166083,
             166084, 166257, 166264, 166265, 166464, 166492, 166493, 166506, 167445, 167861, 167877, 168045, 168053,
             168054, 168055, 168056, 168636, 168637, 168844, 168853, 168854, 169092, 169339, 169448, 169449, 169633,
             169636, 169847, 170034, 170049, 170050, 170816, 171338, 171339, 171532, 172624, 172637, 172803, 173568,
             173976, 174218, 174220, 174421, 174679, 174680, 175423, 175424, 175775, 175984, 176006, 176183, 176996,
             177001, 177004, 177005, 177694, 177831, 177843, 177844, 177845, 177911, 178229, 178648, 178939, 179055,
             179056, 179359, 179579, 179932, 179953, 179977, 180196, 180252, 180774, 180979, 181461, 181735, 181878,
             181879, 181914, 181915, 182164, 182165, 182854, 183310, 183929, 184964, 185049, 185071, 185348, 186710,
             187092, 187804, 189042, 189591, 189595, 190477, 190478, 190479, 190941, 192749, 193039, 193622, 193829,
             194038, 194251, 194252, 194425, 194852, 194853, 195113, 195605, 195834, 195858, 195867, 197038, 198661,
             198663, 199636, 199637, 200471, 201633, 202478, 202916, 203115, 203808, 203811, 204237, 205097, 205127,
             205412, 205413, 206076, 206374, 206375, 206563, 207499, 207705, 207706, 208019, 208805, 208807, 209216,
             210018, 210648, 211694, 211695, 211976, 212143, 212162, 212371, 212538, 212687, 212699, 213178, 213314,
             213451, 213452, 214258, 214469, 214470, 214941, 215353, 217959, 218146, 219575, 220062, 220080, 220632,
             220638, 222946, 222947, 222948, 223101, 223707, 223718, 223981, 225187, 226081, 227006, 227014, 227285,
             227470, 228095, 228302, 228303, 228500, 228753, 228754, 229202, 229428, 229429, 229459, 229461, 229636,
             230275, 230276, 230968, 231375, 231376, 231445, 231446, 231683, 231684, 232291, 232302, 232303, 232310,
             232316, 232317, 232319, 232320, 232321, 232322, 232449, 232693, 233150, 233152, 233627, 233630, 234143,
             234233, 234234, 234750, 234751, 235318, 235363, 235364, 235365, 235367, 235371, 235377, 235378, 235737,
             235738, 236012, 236013, 237251, 237253, 237652, 237653, 238009, 238011, 238231, 238240, 238241, 238480,
             238481, 239367, 239368, 239533, 239897, 239898, 240657, 241129, 241130, 241131, 241687, 241688, 241904,
             241905, 242473, 242671, 242833, 243061, 243062, 243063, 243246, 243251, 243252, 243253, 243629, 243653,
             244137, 244147, 244408, 244964, 244965, 245938, 246143, 246456, 246815, 246818, 246819, 247652, 247653,
             247654, 247945, 249173, 250335, 250592, 251061, 251351, 252181, 252183, 252184, 252527, 252530, 253621,
             254437, 254449, 254450, 254451, 254452, 254616, 254617, 254618, 254757, 254856, 254857, 255554, 255558,
             255559, 255793, 255794, 255797, 255801, 255802, 255803, 255804, 256841, 257092, 257095, 257096, 257412,
             257660, 257661, 257662, 257663, 257668, 258671, 258913, 259232, 259861, 260011, 260983, 261253, 261256,
             261257, 261954, 262241, 262553, 262554, 262555, 263239, 263290, 263291, 263860, 263861, 263872, 264422,
             264425, 264426, 264427, 264428, 264429, 264649, 265214, 265419, 265420, 265860, 265861, 265865, 266659,
             266946, 266948, 267208, 267493, 268129, 268130, 268132, 268424, 268426, 268427, 268646, 268747, 268750,
             268754, 268755, 268758, 268759, 268760, 268781, 268783, 269156, 269189, 269201, 269562, 269563, 270131,
             270141, 270142, 270421, 270457, 270458, 270459, 271331, 271334, 271350, 271764, 272109, 272227, 272231,
             272728, 272733, 272734, 272738, 272743, 273008, 273009, 273024, 273025, 273032, 274647, 274649, 274686,
             274969, 274970, 275658, 275659, 275660, 276412, 276415, 276878, 277196, 277438, 277439, 277864, 277865,
             277867, 277869, 278129, 278406, 278761, 278762, 279511, 280271, 280275, 280276, 280277, 280278, 281782,
             281787, 281811, 282380, 282666, 282667, 283016, 283017, 283280, 283288, 284582, 284587, 284840, 284857,
             285154, 285491, 285492, 285493, 285494, 286097, 286326, 286908, 286909, 287160, 287161, 287166, 287167,
             287445, 287446, 287677, 288109, 288110, 288350, 288351, 288352, 288963, 289822, 289823, 290123, 290126,
             290128, 291281, 291282, 291288, 291315, 292309, 292310, 293539, 293540, 294519, 295155, 295157, 296444,
             296445, 296800]
    # 数据加载区间
    today = datetime.datetime.today()
    sdate = str(today - relativedelta(months=62))[:10]
    # sdate = '2010-01-01'
    edate = str(today)[:10]
    month_period = [1, 3, 6, 12, 24, 36, 60]
    # 加载数据库配置
    # 计算逻辑
    fund_all = fund_pool_rank(str(today - relativedelta(months=1))[:10])
    my_fund_type = get_fund_type()
    my_fund_type = my_fund_type.drop_duplicates(subset=['InnerCode'])
    my_fund_type = my_fund_type[my_fund_type['ListedState'] == 1]
    fund_ = fund_all[fund_all.InnerCode.isin(u_lst)]
    fund_ = fund_.merge(my_fund_type[['InnerCode', 'first_class_type']], on='InnerCode')

    ## 提取净值
    ## 获取指数行情
    b_mark = index_price(benchmark, sdate, edate)
    out = list()
    for i in fund_['InnerCode']:
        logger.info('%s is cal' % str(i))
        # print(str(i) + ' is cal')
        nv = accumulated_unit_nv_indicator(i, sdate, edate)
        # print('finish get values')
        # 规模回填
        # 剔除基金净值发布异常基金
        nv_f_na = nv.rename(columns={'TradingDay': 'EndDate', 'UnitNVRestored': 'AccumulatedUnitNV'})
        nv_f_na.sort_values(by='EndDate',inplace=True)
        date_lst = nv_f_na.EndDate.drop_duplicates().sort_values().tolist()
        now_trading_day = date_lst[-1]
        ## 指标计算
        # 日频转月频的数据
        # print('cal_indicators')
        mo = nv_f_na[nv_f_na['EndDate'] == now_trading_day]
        month_period = [1, 3, 6, 12, 24, 36, 60]
        indicators = cal_indicator(mo, nv_f_na, month_period, b_mark)
        tmp = indicators[
            ['InnerCode', 'EndDate', 'cumror', 'annual_return', 'ex_annual_return', 'kurtosis', 'ex_kurtosis'
                , 'skewness', 'ex_skewness', 'positive_ratio'
                , 'ex_positive_ratio', 'volatility'
                , 'ex_volatility', 'maximum_drawdown', 'avgretrace'
                , 'var', 'down_std'
                , 'ex_down_std', 'alpha', 'beta', 'sharpe'
                , 'sortino', 'ir', 'rd', 'treynor', 'period']]
        out.append(tmp)

    out = pd.concat(out)
    # out.to_csv("indicators_dep.csv", encoding='gbk')
    # out = pd.read_csv("indicators_dep.csv", index_col=0)
    out = out.drop_duplicates(subset=['InnerCode', 'period'])
    out.columns = ['InnerCode', 'EndDate', 'interval_return', 'annual_return', 'ex_annual_return', 'kurtosis',
                   'ex_kurtosis'
        , 'skewness', 'ex_skewness', 'positive_ratio'
        , 'ex_positive_ratio', 'volatility'
        , 'ex_volatility', 'maximum_drawdown', 'avg_drawdown'
        , 'var', 'down_std'
        , 'ex_down_std', 'alpha', 'beta', 'sharpe'
        , 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'period']
    fund_info = fund_all[['InnerCode', 'SecuCode']]
    to_base = fund_info.merge(out, on='InnerCode')

    to_base_11 = no_extreme(to_base, col=['annual_return', 'ex_annual_return', 'sharpe', 'sortino', 'information_ratio',
                                          'return_to_drawdown', 'treynor'])
    to_base_11['EndDate'] = to_base_11['EndDate'].mode()[0]
    to_base_11_loss_nan = to_base_11.dropna(subset=['annual_return', 'volatility'])
    indicators_list = to_base_11_loss_nan.columns.tolist()[3:-1]
    for i in indicators_list:
        print(i)
        col = ['InnerCode', 'SecuCode', 'EndDate', 'period']
        col.append(i)
        tmp = to_base_11_loss_nan[col]
        tmp = fund_[['InnerCode', 'first_class_type']].merge(tmp, on='InnerCode')
        ret = list()
        for idx, group_ in tmp.groupby(['first_class_type', 'period']):
            print(idx)
            temp = group_.copy()
            if i not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'avg_drawdown', 'var',
                         'down_std', 'ex_down_std']:
                temp['rank'] = temp.loc[:, i].rank(method='first', ascending=False)
            else:
                temp['rank'] = temp.loc[:, i].rank(method='first', ascending=True)
            temp['Count'] = len(temp)
            ret.append(temp)
        result = pd.concat(ret)
        result['rank'] = result['rank'].round().astype('Int64')
        ret = list()
        for p in month_period:
            p_tmp = result.query("period==%s" % p)
            p_tmp = p_tmp.rename(
                columns={i: i + '_' + str(p), 'rank': 'rank_' + str(p), 'Count': 'rank_all_num_' + str(p)})
            del p_tmp['period']
            ret.append(p_tmp)

        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 4, 5, 6]].copy(), on='InnerCode', how='left')
        out = out.rename(columns={'first_class_type': 'fund_type'})
        out_o = out.astype('object')
        out_o.to_csv('result/mf_' + i + '_1' + '.csv', encoding='gbk')
        # DbHandleUtil.save('mf_' + i + '_1', out_o)
    return "success"


if __name__ == '__main__':
    # save_data()
    print("V")
