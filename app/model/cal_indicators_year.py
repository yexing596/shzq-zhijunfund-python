# -*- coding: utf-8 -*-
"""
Created on Tue Feb  4 14:45:14 2020
取股票型基金的累计净值数据计算如下月频指标：
本脚本是计算月频指标的正式脚本，作为今后计算
全部指标的主脚本
净值类：
N 为滚动时间窗口分别取 3个月，6个月，12个月，24个月，36个月
1、近N期内累计收益率、超额收益率
2、近N期内年化收益率、超额收益率
3、近N期内收益率、超额收益率偏度
4、近N期内收益率、超额收益率峰度
5、近N期内正收益率、超额收益率占比
6、近N期内收益率、超额收益率的波动率
7、近N期内最大回撤率
8、近N期内高水位回撤率
9、 近N期内一日VAR值
10、近N期内三日VAR值
11、近N期内五日VAR值
12、近N期内十日VAR值
13、近N期贝塔系数
14、近N期夏普比率
15、近N期索提诺比率
16、近N期收益回撤比
17、近N期阿尔法系数
18、近N期下行风险
19、近N期下行标准差
20、近N期信息比率
21、近N期特雷诺比率
基本信息类：
1、基金规模
2、基金规模增长率
3、基金份额
4、基金份额增长率
5、基金存续时间
持股偏好类：
1、基金仓位
2、基金仓位变化率
3、持股集中度
4、持股行业集中度
5、持股TOP 10 市值加权PE
6、持股TOP 10 市值加权PB
7、基金持仓比例
@author: lufeipeng
"""

from __future__ import division
import pandas as pd
import numpy as np
import math
from scipy import stats
from datetime import timedelta
from app.utils import *
from app.repository.fund_manager_index_topsis import get_manager_index_topsis_by_type
from app.repository.fund_type_category import get_fund_type_category
from app.repository import index_daily_quote as QT_index
from app.common.log import logger


def year_minus_num(date, num):
    year = int(date[:4])
    m_d = date[4:]

    return str(year - num) + m_d


# 计算峰度
def kurtosis(relist):
    #r = price_to_rev(netlist)
    s = pd.Series(np.log(1 + relist))

    return s.kurt()

#jxj

# 超额收益率的峰度
def ex_kurtosis(relist1, relist2):
    r1 = pd.Series(relist1)
    r2 = pd.Series(relist2)
    ex_r = np.log(1 + r1) - np.log(1 + r2)
    
    return ex_r.kurt()


# 计算偏度
def skewness(relist):
    #r = price_to_rev(netlist)
    s = pd.Series(np.log(1+relist))

    return s.skew()


# 超额收益率的偏度
def ex_skewness(relist1, relist2):
    r1 = pd.Series(relist1)
    r2 = pd.Series(relist2)
    ex_r = np.log(1 + r1) - np.log(1 + r2)

    return ex_r.skew()


# 计算正收益率占比
def positive_ratio(relist):

    return sum([int(i>0) for i in relist]) / len(relist)


# 计算超额收益率正收益占比
def ex_positive_ratio(relist1, relist2):
    ex_r = np.log(relist1 + 1) - np.log(relist2 + 1)

    return sum([int(i>0) for i in ex_r]) / len(ex_r)


# 计算收益率年化波动率：
def volatility(relist):
    
    return np.std(np.log(relist+1), ddof=1) * 252 ** 0.5


# 计算超额收益率年化波动率
def ex_volatility(relist1, relist2):
    ex_r = np.log(relist1 + 1) - np.log(relist2 + 1)
    return np.std(ex_r, ddof=1) * 252 ** 0.5


# 最大回撤率
def maxretrace(relist):
    '''
    :param list:netlist
    :return: 最大历史回撤
    '''
    netlist = (relist + 1).cumprod()
    Max = max(0.0001, ((np.maximum.accumulate(netlist) - netlist) /
                       np.maximum.accumulate(netlist)).max())

    return Max


# 高水位回撤率
def avgretrace(relist):
    '''
    :param list:netlist
    :return: 平均回撤率
    '''
    netlist = (relist + 1).cumprod()
    everyRetrace = (((np.maximum.accumulate(netlist) - netlist) /
                     np.maximum.accumulate(netlist)) *
                    np.power(0.9, range(len(netlist) - 1, -1, -1)))

    return (sum(everyRetrace))


# 基于历史法计算Var 
def var(relist, N, a=0.01):
    '''
    :param list:netlist
    :return: 平均回撤率
    '''
    # from scipy.stats import norm
    r_s_p = np.log(relist+1).rolling(N).apply(np.sum, raw=True).dropna(how = 'any')
    var = r_s_p.quantile(a)

    return (var)


def down_risk(relist):
    r_d = [min(i, 0) ** 2 for i in np.log(relist+1)]

    return (sum(r_d) / (len(r_d) - 1)) ** 0.5


def down_std(relist1, relist2):
    r = np.log(relist1+1) - np.log(relist2+1)
    r_d = [min(i, 0) ** 2 for i in r]

    return (sum(r_d) / (len(r_d) - 1)) ** 0.5


# 收益风险指标
# 计算alpha，beta
def alpha_and_beta(relist1, relist2):
    slope, intercept, r_value, p_value, std_err = stats.linregress(np.log(relist2+1), np.log(relist1+1))
    # we assume that a beta less than 0.001 is only possible due to broken data
    if slope < 0.001:
        return [np.nan, np.nan]

    return [intercept, slope]


# 夏普比率
def yearsharpRatio(relist):
    if np.std(np.log(relist+1)) == 0:
        return np.nan
    else:
        return (np.mean(np.log(relist+1))-0.0001) / np.std(np.log(relist+1), ddof=1) * 252 ** 0.5


# 索提诺比率
def sortinoratio(relist):
    op_row = [i for i in np.log(relist+1) if i < 0]
    if np.std(op_row) < 1e-4:
        return np.nan
    else:
        return np.mean(op_row) / np.std(op_row, ddof=1) * 252 ** 0.5


# 信息比率
def ir(relist1, relist2):
    ex_r = np.log(relist1+1) - np.log(relist2+1)
    if np.std(ex_r) != 0:
        return np.mean(ex_r) / np.std(ex_r, ddof=1) * math.pow(252, 0.5)
    else:
        return np.nan


# MRAR(2)
# Note the Excess Return in MRAR is just actual return in this function for simplicity.
def mrar(relist):

    return (((1+relist)**-2).sum()/relist.shape[0])**(-252/2)-1


# jinxiaojie
# 历史指标计算函数
def next_year(now, period):
    return now + timedelta(period * 365)


def cal_indicator_v(data_all, period_year, manager_type, if_init=True):
    """
    用于计算21个净值类指标
    
    Parameters
    ----------
    data_all: DataFrame 
        DESCRIPTION.基金累计净值数据
    period_year: int 
        DESCRIPTION.滚动窗口（年）
    if_init: bool
          
    Returns
    ------- 
    result: DataFrame
        DESCRIPTION.基金指标历史数据
    """
    def cal_use(data_day):
        data = data_day.reset_index(drop=True)
        if len(data[data['TradingDay'] >= next_year(data['TradingDay'].min(), period_year)].index) == 0:
            # print('no')
            return pd.DataFrame()

        # note: period here might be off by 1 or more days due to 1), leap years (next_year() is using a constant
        # length of 365 days), and 2), the arbitrary nature of number of trading days between any 1-year interval.
        # The problem can be left as it is though, since indicators here are only intended for rating purposes.\
        # syl 20210510
        period = min(data[data['TradingDay'] >= next_year(data['TradingDay'].min(), period_year)].index)
        net = (pd.Series(data['manager_index_r'])+1).cumprod()
        netf = pd.Series(data['rf'] + 1).cumprod()
        r = pd.Series(data['manager_index_r'])
        rf = pd.Series(data['rf'])
        data['cumror'] = list(net / net.shift(period) - 1)
        data['temp'] = list(netf / netf.shift(period) - 1)
        data['ex_cumror'] = data['cumror'] - data['temp']
        data['annual_return'] = (data['cumror'] + 1) ** (1 / period_year) - 1
        data['ex_annual_return'] = (data['ex_cumror'] + 1) ** (1 / period_year) - 1
        del data['temp']

        null_list = [x for x in data.index if x < period]
        cal_day_list = [x for x in data.index if x >= period]

        # data = data.loc[null_list + cal_day_list]

        # for monthly_run, reduce unnecessary calc dates
        if if_init:
            data['kurtosis'] = [np.nan] * len(null_list) + list(map(lambda x: kurtosis(r[x - period: x]), cal_day_list))
            data['ex_kurtosis'] = [np.nan] * len(null_list) + list(map(lambda x: ex_kurtosis(r[x - period: x],rf[x - period: x]), cal_day_list))
            data['skewness'] = [np.nan] * len(null_list) + list(map(lambda x: skewness(r[x - period: x]), cal_day_list))
            data['ex_skewness'] = [np.nan] * len(null_list) + list(map(lambda x: ex_skewness(r[x - period: x],rf[x - period: x]), cal_day_list))

            data['positive_ratio'] = [np.nan] * len(null_list) + list(map(lambda x: positive_ratio(r[x - period: x]), cal_day_list))
            data['ex_positive_ratio'] = [np.nan] * len(null_list) + list(map(lambda x: ex_positive_ratio(r[x - period: x],rf[x - period: x]), cal_day_list))
            data['volatility'] = [np.nan] * len(null_list) + list(map(lambda x: volatility(r[x - period: x]), cal_day_list))
            data['ex_volatility'] = [np.nan] * len(null_list) + list(map(lambda x: ex_volatility(r[x - period: x],rf[x - period: x]), cal_day_list))
            data['maximum_drawdown'] = [np.nan] * len(null_list) + list(map(lambda x: maxretrace(r[x - period: x]), cal_day_list))
            data['avg_drawdown'] = [np.nan] * len(null_list) + list(map(lambda x: avgretrace(r[x - period: x]), cal_day_list))
            data['var'] = [np.nan] * len(null_list) + list(map(lambda x : var(r[x - period: x],1), cal_day_list))
            alpha_beta = [[np.nan, np.nan]] * len(null_list) + list(map(lambda x: alpha_and_beta(r[x - period: x],rf[x - period: x]), cal_day_list))
            data['beta'] = [x[1] for x in alpha_beta]
            data['sharpe'] = [np.nan] * len(null_list) + list(map(lambda x: yearsharpRatio(r[x - period: x]), cal_day_list))
            data['sortino'] = [np.nan] * len(null_list) + list(map(lambda x: sortinoratio(r[x - period: x]), cal_day_list))
            data['rd'] = data['annual_return'] / data['maximum_drawdown']
            data['alpha'] = [x[0] for x in alpha_beta]
            data['down_std'] = [np.nan] * len(null_list) + list(map(lambda x: down_risk(r[x - period: x]), cal_day_list))
            data['ex_down_std'] = [np.nan] * len(null_list) + list(map(lambda x: down_std(r[x - period: x], rf[x - period: x]), cal_day_list))
            data['ir'] = [np.nan] * len(null_list) + list(map(lambda x: ir(r[x - period: x], rf[x - period: x]), cal_day_list))
            data['treynor'] = data['cumror'] / data['beta']
            data['mrar'] = [np.nan] * len(null_list) + list(map(lambda x: mrar(r[x - period: x]), cal_day_list))
        else:
            data_num = min(len(cal_day_list), 40)
            data = data.tail(data_num)
            cal_day_list = cal_day_list[-data_num:]
            if data_num < 40:
                print(data.index)

            data['kurtosis'] = list(map(lambda x: kurtosis(r[x - period: x]), cal_day_list[-data_num:]))
            data['ex_kurtosis'] = list(map(lambda x: ex_kurtosis(r[x - period: x], rf[x - period: x]),
                                           cal_day_list[-data_num:]))
            data['skewness'] = list(map(lambda x: skewness(r[x - period: x]), cal_day_list[-data_num:]))
            data['ex_skewness'] = list(map(lambda x: ex_skewness(r[x - period: x], rf[x - period: x]),
                                           cal_day_list[-data_num:]))
            data['positive_ratio'] = list(map(lambda x: positive_ratio(r[x - period: x]), cal_day_list[-data_num:]))
            data['ex_positive_ratio'] = list(map(lambda x: ex_positive_ratio(r[x - period: x], rf[x - period: x]),
                                                 cal_day_list[-data_num:]))
            data['volatility'] = list(map(lambda x: volatility(r[x - period: x]), cal_day_list[-data_num:]))
            data['ex_volatility'] = list(map(lambda x: ex_volatility(r[x - period: x], rf[x - period: x]),
                                             cal_day_list[-data_num:]))
            data['maximum_drawdown'] = list(map(lambda x: maxretrace(r[x - period: x]), cal_day_list[-data_num:]))
            data['avg_drawdown'] = list(map(lambda x: avgretrace(r[x - period: x]), cal_day_list[-data_num:]))
            data['var'] = list(map(lambda x: var(r[x - period: x], 1), cal_day_list[-data_num:]))
            alpha_beta = list(map(lambda x: alpha_and_beta(r[x - period: x], rf[x - period: x]),
                                  cal_day_list[-data_num:]))
            data['beta'] = [x[1] for x in alpha_beta]
            data['sharpe'] = list(map(lambda x: yearsharpRatio(r[x - period: x]), cal_day_list[-data_num:]))
            data['sortino'] = list(map(lambda x: sortinoratio(r[x - period: x]), cal_day_list[-data_num:]))
            data['rd'] = data['annual_return'] / data['maximum_drawdown']
            data['alpha'] = [x[0] for x in alpha_beta]
            data['down_std'] = list(map(lambda x: down_risk(r[x - period: x]), cal_day_list[-data_num:]))
            data['ex_down_std'] = list(map(lambda x: down_std(r[x - period: x], rf[x - period: x]),
                                           cal_day_list[-data_num:]))
            data['ir'] = list(map(lambda x: ir(r[x - period: x], rf[x - period: x]), cal_day_list[-data_num:]))
            data['treynor'] = data['cumror'] / data['beta']
            data['mrar'] = list(map(lambda x: mrar(r[x - period: x]), cal_day_list[-data_num:]))

        del data['cumror']
        del data['ex_cumror']

        # print('ok')
        
        return data
    
    data_all.sort_values(['PersonalCode', 'TradingDay'], inplace=True)
    a = list()
    for idx, group in data_all.groupby(['PersonalCode', 'group']):
        logger.info(idx)
        data = group.copy()
        data = cal_use(data)
        if data.empty:
            logger.info('no data')
            continue
        data['manager_type'] = manager_type
        del data['manager_index_r']
        del data['rf']
        del data['group']
        data['period'] = period_year
        DbHandleUtil.save('fund_manager_indicators_value', data)
        # a.append(data)
    # result = pd.concat(a, ignore_index=True, sort=False)

    # result = data_all.groupby(['PersonalCode', 'group']).apply(cal_use)
    # if result.empty:
    #     return result
    # result.reset_index(drop=True, inplace=True)
    # del result['manager_index_r']
    # del result['rf']
    # del result['group']
    # result['period'] = period_year
    
    return {'if_success': 'success'}


def data_preprocess(data):
    data.loc[data['manager_index_r'] > 0.1, 'manager_index_r'] = 0
    data.loc[data['manager_index_r'] < -0.1, 'manager_index_r'] = 0

    def my_use(data_per):
        temp = data_per.sort_values('TradingDay')
        temp['group'] = (temp['TradingDay'] - temp['TradingDay'].shift(1)).apply(lambda x: x.days).fillna(181)
        temp['group'] = (temp['group'] > 180).astype(int).cumsum()
        return temp
    data = data.groupby('PersonalCode').apply(my_use)
    data.reset_index(drop=True, inplace=True)
    return data

####################################


def init_run():
    begin_date = '2010-01-01'
    end_date = '2021-10-30'

    # type_list: 201-偏股混合型，202-标准混合型，203-偏债混合型，
    #            204-可转债型，205-纯债型，206-进取债型，...
    #            101-股票型
    # fund_types = get_fund_type_category()
    # fund_types = fund_types[fund_types['first_class_code'].isin([10, 11, 12])]
    # manager_types = fund_types['third_class_code'].unique().tolist()
    manager_types = [102, 103, 105]
    for manager_type in manager_types:
        logger.info('manager_type: %s' % manager_type)
        index_code = '000300' if manager_type in [101, 102, 105] else 'H11001'
        index_data = QT_index.get_index_data(index_code, begin_date, end_date)
        #!!! manager_index tablename has been changed 20200106
        ac_nv = get_manager_index_topsis_by_type(begin_date, end_date, manager_type)
        del ac_nv['size']
        ac_nv = pd.merge(ac_nv, index_data, on='TradingDay', how='inner')
        ac_nv = data_preprocess(ac_nv)
        logger.info('start save data')

        # 计算净值类指标历史数据
        period_list = [1, 3, 5]
        for period_year in period_list:
            if manager_type == 102 and period_year == 1:
                continue
            logger.info('period year: %s' % period_year)
            result_temp = cal_indicator_v(ac_nv, period_year, manager_type)
            # result_temp['manager_type'] = manager_type
            # logger.info('head: %s ' % result_temp.head())
            logger.info('end cal_indicator_v')
            # result_temp.to_csv(str(period_year) + 'temp.csv', index=False)
            # DbHandleUtil.save('fund_manager_indicators_value', result_temp)

    pass


# Only indicators at month-ends are needed for manager rating;
# this task could be run on a monthly basis to reduce server workload.
def monthly_run():
    # note that begin_date is set 1 more month forward than necessary for safety,
    # data already saved in DB will be updated, same as manager_index_new.daily_run().
    begin_date = (pd.to_datetime('today')-pd.offsets.DateOffset(months=61)).strftime('%Y-%m-%d')
    end_date = pd.to_datetime('today').strftime('%Y-%m-%d')

    # type_list: 201-偏股混合型，202-标准混合型，203-偏债混合型，
    #            204-可转债型，205-纯债型，206-进取债型，...
    #            101-股票型
    # fund_types = get_fund_type_category()
    # fund_types = fund_types[fund_types['first_class_code'].isin([10, 11, 12])]
    # manager_types = fund_types['third_class_code'].unique().tolist()
    manager_types = [101, 102, 103, 105]
    for manager_type in manager_types:
        index_code = '000300' if manager_type in [101, 102, 105] else 'H11001'
        index_data = QT_index.get_index_data(index_code, begin_date, end_date)
        ac_nv = get_manager_index_topsis_by_type(begin_date, end_date, manager_type)
        del ac_nv['size']
        ac_nv = pd.merge(ac_nv, index_data, on='TradingDay', how='inner')
        ac_nv = data_preprocess(ac_nv)
        logger.info('start save data')

        # 计算净值类指标历史数据
        period_list = [1, 3, 5]
        for period_year in period_list:
            result_temp = cal_indicator_v(ac_nv, period_year, manager_type, if_init=False)
            # result_temp['manager_type'] = manager_type
            # max_date = fmi.get_max_date('fund_manager_indicators_value_test', manager_type)
            # result_temp = result_temp[result_temp['TradingDay'] >= max_date]
            logger.info('end cal_indicator_v')
            # result_temp.to_csv(str(period_year) + 'temp.csv', index=False)
            # DbHandleUtil.save('fund_manager_indicators_value', result_temp)
    pass


if __name__ == '__main__':
    a = init_run()
    pass
