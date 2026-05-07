#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Apr 10 10:55:58 2020

@author: yunongwu
"""

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta
from sklearn.covariance import MinCovDet
import statsmodels.api as sm
from cvxopt import matrix
from cvxopt.solvers import qp, options

from app.model import optimization_repository
from app.model import calculate_indicators
from app.model.black_litterman_model import omega_confident
from app.model.black_litterman_model import BlackLittermanModel
from app.repository import QT_TradingDayNew, index_daily_quote, \
    fund_information, MF_FundNetValueRe, mf_return, mf_mfreturn
from app.model.assets_analysis import *
from app.model.portfolio_analysis import get_portfolio_performance, get_portfolio_return_risk_indicators
from app.repository.fund_change_new import get_hist_innercodes
from app.repository.fund_type import get_funds_types
from app.utils import *
from app.common.log import logger

#%%
def start_date(start, period):

    if period == 'one_month':
        start_date = start + relativedelta(months=-1)

    elif period == 'three_month':
        start_date = start + relativedelta(months=-3)

    elif period == 'six_month':
        start_date = start + relativedelta(months=-6)

    elif period == 'one_year':
        start_date = start + relativedelta(years=-1)

    else:
        start_date = QT_TradingDayNew.get_pre_tradingday(start, int(period))

    return start_date

'''
def get_fund_historical_return(fund_codes, start, end):
    fund_nvs = MF_FundNetValueRe.get_fund_historical_nvs(fund_codes, start, end)
    fund_nvs['log_return'] = fund_nvs.groupby('SecuCode')['UnitNV'].apply(
                                            lambda x: np.log(x / x.shift(1)))
    fund_nvs = fund_nvs.dropna()
    
    fund_returns = fund_nvs[['SecuCode', 'TradingDay', 'log_return']]

    return fund_returns
'''

def nv_fillback(fund_return, index_return, fund_code):
    """
    基金净值回填

    Parameters
    ----------
    fund_r : list
        DESCRIPTION.正常基金列表
    fundnv : DataFrame
        DESCRIPTION.基金净值信息
    b_mark : DataFrame
        DESCRIPTION.业绩基准行情，一般为沪深300行情

    Returns
    -------
    ss : TYPE
        DESCRIPTION.

    """

    fund_date_lst = fund_return.TradingDay.tolist()
    s_day = fund_date_lst[0]
    e_day = fund_date_lst[-1]
    index_return_t = index_return[(index_return['TradingDay'] >= s_day)
                                  & (index_return['TradingDay'] <= e_day)]
    ret = pd.merge(index_return_t, fund_return, on='TradingDay', how='left')
    idx = np.where(np.isnan(ret.log_return))[0]

    if len(idx) > 0:
        for id_ in idx:
            if id_ < 126:
                ret.loc[ret.index == id_, 'log_return'] = ret.iloc[id_]['index_return']
            else:
                g_tmp = ret.iloc[:id_, :].copy()
                g_tmp = g_tmp.dropna()
                x = g_tmp['index_return']
                y = g_tmp['log_return']
                x = sm.add_constant(x)
                model = sm.OLS(y, x).fit()
                alpha = model.params[0]
                if len(model.params) > 1:
                    beta = model.params[1]
                else:
                    beta = np.nan
                ret.loc[ret.index == id_, 'log_return'] = alpha + beta*ret.iloc[id_]['index_return']
    ret['SecuCode'] = ret['SecuCode'].fillna(fund_code)
    return ret


def standardize_series(s, num, fund_type):
    mean, std = np.nanmean(s), np.nanstd(s, ddof=1)

    if fund_type == 'bond':
        r_outliers = s > mean + num * std
        l_outliers = s < mean - num * std
        s[r_outliers] = 0
        s[l_outliers] = 0
    elif fund_type == 'stock':
        r_outliers = s > 0.1
        l_outliers = s < -0.1
        s[r_outliers] = mean + num * std
        s[l_outliers] = mean - num * std

    return s


def outlier_method(df, fund_codes, fund_type, by=[]):

    num = 3
    if len(by) > 0:
        for ff in fund_codes:
            df[ff] = df.groupby(by)[ff].apply(standardize_series, num=num, fund_type=fund_type)
    elif len(by) == 0:
        for ff in fund_codes:
            df[ff] = standardize_series(df[ff], num=num, fund_type=fund_type)

    return df


def preprocess_stock_fund_return(fund_codes, fund_returns, index_return):
    stock_fund_returns = pd.DataFrame()
    for fund_code in fund_codes:
        fund_return_t = fund_returns[fund_returns['SecuCode'] == fund_code]
        fund_return_t = fund_return_t.sort_values(by='TradingDay')
        fund_return_by_code = nv_fillback(fund_return_t, index_return, fund_code)
        stock_fund_returns = stock_fund_returns.append(fund_return_by_code)

    stock_fund_returns = stock_fund_returns.pivot_table(
                                    index='TradingDay', values='log_return',
                                    columns='SecuCode').reset_index().rename_axis(None, axis=1)

    stock_fund_returns = outlier_method(stock_fund_returns, fund_codes,
                                        fund_type='stock', by=[])

    stock_fund_returns = pd.melt(stock_fund_returns, id_vars='TradingDay',
                                 value_name='log_return', var_name='SecuCode')

    return stock_fund_returns


def preprocess_bond_fund_return(fund_codes, fund_returns, index_return):
    bond_fund_returns = pd.DataFrame()
    for fund_code in fund_codes:
        fund_return_t = fund_returns[fund_returns['SecuCode'] == fund_code]
        fund_return_t = fund_return_t.sort_values(by='TradingDay')
        fund_return_by_code = nv_fillback(fund_return_t, index_return, fund_code)
        bond_fund_returns = bond_fund_returns.append(fund_return_by_code)

    bond_fund_returns = bond_fund_returns.pivot_table(
                        index='TradingDay',
                        values='log_return',
                        columns='SecuCode').reset_index().rename_axis(None, axis=1)

    bond_fund_returns = outlier_method(bond_fund_returns, fund_codes,
                                       fund_type='bond', by=[])

    bond_fund_returns = pd.melt(bond_fund_returns, id_vars='TradingDay',
                                value_name='log_return', var_name='SecuCode')

    return bond_fund_returns


def preprocess_fund_return(fund_returns):
    start_date = fund_returns['TradingDay'].min()
    end_date = fund_returns['TradingDay'].max()
    fund_codes = fund_returns.SecuCode.unique().tolist()
    fund_type = get_funds_types(fund_codes)
    stock_fund_codes = fund_type[fund_type['first_class_type'].isin(['股票基金', '混合基金',
                                                             'QDII基金', 'FOF'])].SecuCode.tolist()
    bond_fund_codes = fund_type[(fund_type['first_class_type'] == '债券基金')
                                & (fund_type['second_class_type'] != '短期理财债券基金')].SecuCode.tolist()
    monetary_fund_codes = fund_type[fund_type['second_class_type'].isin(['货币市场基金', '短期理财债券基金'])].SecuCode.tolist()
    if len(stock_fund_codes) > 0:
        index_return = get_index_return(index_code='000300', start_date=start_date, end_date=end_date)
        stock_fund_returns = preprocess_stock_fund_return(fund_codes, fund_returns, index_return)
    else:
        stock_fund_returns = pd.DataFrame(columns=['TradingDay', 'SecuCode', 'log_return'])

    if len(bond_fund_codes) > 0:
        index_return = get_index_return(index_code='H11001', start_date=start_date, end_date=end_date)
        bond_fund_returns = preprocess_bond_fund_return(fund_codes, fund_returns, index_return)
    else:
        bond_fund_returns = pd.DataFrame(columns=['TradingDay', 'SecuCode', 'log_return'])

    if len(monetary_fund_codes) > 0:
        index_return = get_index_return(index_code='H11025', start_date=start_date, end_date=end_date)
        monetary_fund_returns = preprocess_bond_fund_return(fund_codes, fund_returns, index_return)
    else:
        monetary_fund_returns = pd.DataFrame(columns=['TradingDay', 'SecuCode', 'log_return'])

    fund_returns = stock_fund_returns.append(bond_fund_returns)
    fund_returns = fund_returns.append(monetary_fund_returns)

    return fund_returns


def calculate_index_return(index_price):
    index_price['index_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
    index_price = index_price.dropna()
    index_price = index_price[['TradingDay', 'index_return']]
    return index_price


def get_index_return(index_code, start_date, end_date):
    index_price = index_daily_quote.get_index_close_price(index_code, start_date, end_date)
    index_return = calculate_index_return(index_price)

    return index_return


# %%
# =============================================================================
#                             期望收益率计算
# =============================================================================

def get_asset_historical_return(asset_type, codes, start, period):
    hist_start = start_date(start, period)

    max_listed_date = fund_information.get_max_listed_date(codes)
    if start < max_listed_date:
        start = max_listed_date

    if asset_type == 'fund':
        # secucodes_all = get_fund_codes_together(codes)
        #         # secucodes_list = secucodes_all.LastSecuCode.tolist()
        #         # fund_returns = mf_return.get_funds_returns(secucodes_list, start=hist_start, end=start)
        asset_return = mf_return.get_funds_returns(codes, start=hist_start, end=start)
        # fund_returns = fund_returns.rename(columns={'SecuCode': 'LastSecuCode'})
        # fund_returns = pd.merge(fund_returns, secucodes_all, on='LastSecuCode', how='left')
        # asset_return = fund_returns.drop(['LastSecuCode', 'InnerCode'], axis=1)
        non_monetary_codes = asset_return.SecuCode.unique().tolist()
        monetary_codes = np.setdiff1d(codes, non_monetary_codes)
        if len(monetary_codes) > 0:
            monetary_returns = mf_mfreturn.get_monetary_fund_historical_return(fund_codes=monetary_codes,
                                                                               start=hist_start, end=start)
            asset_return = asset_return.append(monetary_returns)
        asset_return = asset_return.sort_values(by=['SecuCode', 'TradingDay'])

    elif asset_type == 'index':
        asset_return = index_daily_quote.get_index_historical_return(codes,
                                                        start=hist_start, end=start)

    if len(asset_return) > 0:
        asset_return = asset_return.pivot_table(
            columns='SecuCode', index='TradingDay',
            values='log_return').reset_index().rename_axis(None, axis=1)
        dates = QT_TradingDayNew.get_dates(hist_start, start)
        asset_return = pd.merge(asset_return, dates, on='TradingDay', how='left')
        asset_return.loc[asset_return['IfTradingDay'] == 2, codes] = asset_return[codes].fillna(0)

    return asset_return


def get_asset_historical_mean_returns(asset_returns, return_estimation_method):
    """
    获取对应资产类别下资产的历史收益率均值

    Parameters
    ----------
    codes : list
        证券代码
    period : str
        计算历史收益率的时段长度
    asset_type : str
        资产类别

    Returns
    -------
    mean_returns : dataframe
        历史收益率均值

    """

    if len(asset_returns) > 0:
        if return_estimation_method != 'robust':
            mean_returns = asset_returns.mean()
            mean_returns = mean_returns.reset_index()
            mean_returns = mean_returns.rename(columns={0: 'log_return'})
        else:
            code_list = asset_returns.columns.tolist()
            asset_return = asset_returns.dropna()
            robust_fit = MinCovDet().fit(asset_return)
            mean_returns = robust_fit.location_
            mean_returns = pd.DataFrame({'SecuCode': code_list,
                                         'log_return': mean_returns})
        mean_returns['log_return'] = 252 * mean_returns['log_return']

        mean_returns = mean_returns.rename(columns={'log_return': 'expected_return'})
    else:
        mean_returns = pd.DataFrame()

    return mean_returns


def optimization_mean_prep(expected_return_method, asset_returns,
                           optimization_constraints, asset_volatility,
                           return_estimation_method):
    """
    计算资产在给定方法下的期望收益率

    Parameters
    ----------
    expected_return_method : str
        期望收益的计算方法有alpha转换器法和历史收益法两种
    codes : str
        资产代码
    optimization_constraints : dataframe
        约束条件
    asset_volatility : dataframe
        资产预期波动率，有一列SecuCode，有一列asset_volatility
    period : str
        历史收益率法取的时段长度

    Returns
    -------
    mean : TYPE
        DESCRIPTION.

    """

    if expected_return_method == 'alpha_converter':
        # alpha转换器法计算资产的期望收益
        mean = optimization_constraints[['SecuCode', 'rating', 'certainty']]

        mean = pd.merge(mean, asset_volatility, on='SecuCode', how='left')
        mean.loc[mean['rating'] == 1, 'score'] = -1.28
        mean.loc[mean['rating'] == 2, 'score'] = -0.52
        mean.loc[mean['rating'] == 3, 'score'] = 0
        mean.loc[mean['rating'] == 4, 'score'] = 0.52
        mean.loc[mean['rating'] == 5, 'score'] = 1.28

        mean.loc[mean['certainty'] == -1, 'IC'] = 0.05
        mean.loc[mean['certainty'] == 0, 'IC'] = 0.1
        mean.loc[mean['certainty'] == 1, 'IC'] = 0.15

        mean['expected_return'] = 252 * mean['score'] * mean['IC'] * mean['asset_volatility']

    elif expected_return_method == 'historical_mean':
        # 历史收益法计算资产的期望收益
        mean = get_asset_historical_mean_returns(asset_returns, return_estimation_method)

    return mean


# %%
# =============================================================================
#                             期望协方差、波动率计算
# =============================================================================
def optimization_covariance_prep(asset_returns, risk_estimation_method):

    if len(asset_returns) > 0:

        if risk_estimation_method != 'robust':
            asset_returns = asset_returns.dropna()
            asset_cov = asset_returns.cov()
        else:
            asset_returns = asset_returns.dropna()
            robust_fit = MinCovDet().fit(asset_returns)
            asset_cov = robust_fit.covariance_
        code_list = asset_returns.columns.tolist()
        asset_cov = pd.DataFrame(asset_cov, columns=code_list)
        asset_cov = 252 * asset_cov
        asset_variance = np.diagonal(asset_cov)
        asset_volatility = np.sqrt(asset_variance)
        asset_volatility = pd.DataFrame({'SecuCode': code_list,
                                         'asset_volatility': asset_volatility})
    else:
        asset_cov = pd.DataFrame()
        asset_volatility = pd.DataFrame({'SecuCode': [], 'asset_volatility': []})

    return asset_volatility, asset_cov


# %%
# =============================================================================
#                             约束条件处理
# =============================================================================
def get_group_optimization_constraints(optimization_constraints):
    # 用户可能并未把所有资产都分到某一个分组下，因此存在不属于任意分组的资产
    ungrouped = optimization_constraints[optimization_constraints['group_name'] == '']
    if len(ungrouped) > 0:
        optimization_constraints.loc[optimization_constraints['group_name'] == '', 'group_name'] = \
            optimization_constraints.loc[optimization_constraints['group_name'] == ''].index
        # 将用户未分组的每一个资产当做一个分组，分组名称记为该行的index
    # 给每一个分组赋予单独的数字id
    group_names = optimization_constraints['group_name'].unique().tolist()
    group_ids = pd.DataFrame({'group_name': group_names,
                              'group_id': np.arange(len(group_names))})

    optimization_constraints = pd.merge(optimization_constraints, group_ids,
                                        on='group_name', how='left')

    return optimization_constraints


def optimization_constraints_prep_cvx(optimization_constraints):
    N = (optimization_constraints).shape[0]  # 资产数量
    I = np.identity(N)
    Z = np.zeros(N)
    O = np.ones(N)

    ineq_cons = -I
    ineq_targets = Z

    eq_cons = O
    eq_targets = np.array([1.0])

    if 'group_name' in optimization_constraints.columns:
        # 有分组约束下的处理
        optimization_constraints = get_group_optimization_constraints(optimization_constraints)  # 赋予资产分组id
        group_names = optimization_constraints['group_name'].unique().tolist()
        groups = np.zeros((len(optimization_constraints), len(group_names)))
        # 构建一个分组的矩阵，行数为资产个数N，列数为分组个数K

        for i in np.arange(len(optimization_constraints)):
            print(i)
            groups[i, optimization_constraints['group_id'].iloc[i]] = 1
            # 若第i个资产属于第j分组，则(i, j) = 1, 其余element为0

        group_lower_bounds = np.array(optimization_constraints.drop_duplicates(
            subset='group_id', keep='first')['group_lower_bound'])  # 获得各个分组的lower_bound
        group_upper_bounds = np.array(optimization_constraints.drop_duplicates(
            subset='group_id', keep='first')['group_upper_bound'])  # 获得各个分组的upper_bound
        #  group_lower_bounds和group_upper_bounds均为1*k的矩阵

        G = np.concatenate((-groups.T, groups.T))
        # G为2*K行、N列，第1个K行N列：若第i个资产属于第j分组，则(j, i) = -1，
        # 第2个K行N列：若第i个资产属于第j分组，则(j, i) = 1
        group_bounds = np.concatenate((-1 * group_lower_bounds, group_upper_bounds))
        # group_bounds为2K个元素的array，前K个元素为分组约束的最小权重*(-1)，后K个元素为分组约束的最大权重
        ineq_cons = np.concatenate((ineq_cons, G))
        # ineq_cons为(N+2K)行，N列。前N*N为单位矩阵*(-1)。
        ineq_targets = np.concatenate((ineq_targets, group_bounds))
        # ineq_targets为(N+2K)个元素的array，前N个元素为0

    if 'lower_bound' in optimization_constraints.columns:
        lb_bounds = optimization_constraints.lower_bound.values
        ineq_targets[0:N] = -lb_bounds
        # 若单个资产有最小权重约束，将ineq_targets的前N个元素改为 对应最小权重约束*(-1)
    if 'upper_bound' in optimization_constraints.columns:
        ub_bounds = optimization_constraints.upper_bound.values
        ineq_cons = np.concatenate((ineq_cons, I))
        # ineq_cons在此前的基础上再加上1个N*N的单位矩阵，为2*(N+K)行、N列的矩阵
        ineq_targets = np.concatenate((ineq_targets, ub_bounds))
        # ineq_targets在此前的基础上再加上N个资产的最大权重约束，总共为2(N+K)个元素

    constraints = {'ineq_cons': ineq_cons, 'ineq_targets': ineq_targets,
                   'eq_cons': eq_cons, 'eq_targets': eq_targets}
    return constraints


def min_variance_cvx(mean_returns, cov_matrix, ineq_cons, ineq_targets,
                     eq_cons, eq_targets, min_ret=None):
    """
    minimize    (1/2)*x'*P*x + q'*x
    subject to  G*x <= h
                A*x = b.

    q is an n x 1 dense 'd' matrix.
    G is an m x n dense or sparse 'd' matrix.
    h is an m x 1 dense 'd' matrix.
    A is a p x n dense or sparse 'd' matrix.
    b is a p x 1 dense 'd' matrix or None.
    """
    if len(mean_returns) != cov_matrix.shape[0]:
        raise ValueError('mean and cov have different number of assets')
    else:
        num_assets = cov_matrix.shape[0]

    R = mean_returns.reshape([1, num_assets])
    mu = mean_returns.min() if min_ret is None else min_ret
    q = matrix(0.0, (num_assets, 1))  # the linear part in obeject function

    ineq_cons = np.concatenate((ineq_cons, -R))  # 2(N+K)+1行，N列
    ineq_targets = np.append(ineq_targets, -mu)  # 2(N+K)+1个元素
    options['show_progress'] = False
    x = qp(matrix(cov_matrix), q, matrix(ineq_cons), matrix(ineq_targets),
           matrix(eq_cons).T, matrix(eq_targets))['x']

    return np.array(x).reshape(-1)


def return_bounds_cvx(mean_returns, constraints):
    """
    minimize    (1/2)*x'*P*x + q'*x
    subject to  G*x <= h
                A*x = b.

    q is an n x 1 dense 'd' matrix.
    G is an m x n dense or sparse 'd' matrix.
    h is an m x 1 dense 'd' matrix.
    A is a p x n dense or sparse 'd' matrix.
    b is a p x 1 dense 'd' matrix or None.
    """
    #    num_assets = cov_matrix.shape[0]
    num_assets = len(mean_returns)
    ineq_cons = constraints['ineq_cons']
    ineq_targets = constraints['ineq_targets']
    eq_cons = constraints['eq_cons']
    eq_targets = constraints['eq_targets']

    p = matrix(0.0, (num_assets, num_assets))  # 生成N*N元素为0的矩阵
    q = matrix(mean_returns)  # 生成N行1列的矩阵

    options['show_progress'] = False
    x_min = qp(p, q, matrix(ineq_cons), matrix(ineq_targets),
               matrix(eq_cons).T, matrix(eq_targets))['x']
    x_max = qp(p, -q, matrix(ineq_cons), matrix(ineq_targets),
               matrix(eq_cons).T, matrix(eq_targets))['x']

    ret_min = np.array(q.T * x_min)
    ret_max = np.array(q.T * x_max)

    return ret_min, ret_max


def resampled_min_variance_cvx(mean_returns, cov_matrix, ineq_cons, ineq_targets,
                eq_cons, eq_targets, min_ret=None, n_scenarios=None, n_rv=None):
    if len(mean_returns) != cov_matrix.shape[0]:
        raise ValueError('mean and cov have different number of assets')
    else:
        num_assets = cov_matrix.shape[0]

    n_scenarios = 1000 if n_scenarios is None else n_scenarios
    n_rv = 10 * num_assets if n_rv is None else n_rv

    #    target = mean_returns.min() if min_ret is None else min_ret
    all_weights = np.empty((n_scenarios, num_assets))
    all_weights[:] = np.nan
    flag = 0
    # generate n_rv from a multivariate normal for n_scearios times
    for i in range(0, n_scenarios):
        data = np.random.multivariate_normal(mean_returns, cov_matrix, n_rv)
        # data是一个n_rv行，num_assets列的ndarray
        mu_scenario = np.mean(data, axis=0)  # num_assets行，1列的ndarray
        cov_scenario = np.cov(data.T)  # num_assets行，num_assets列的ndarray
        try:
            if mu_scenario.max() > min_ret:  # only if max ret is lager than target
                weights = min_variance_cvx(
                    mu_scenario, cov_scenario, ineq_cons,
                    ineq_targets, eq_cons, eq_targets, min_ret)
                if np.abs(np.nansum(weights) - 1) > 0.1 and np.nansum(weights) != 0:
                    flag = flag + 1
                else:
                    all_weights[i] = weights
        except:
            flag = flag + 1

    ave_weight = np.nanmean(all_weights, axis=0)
    return ave_weight


def get_min_variance_cvx(codes, mean_returns, cov_matrix,
                         constraints, settings, min_ret):
    ineq_cons = constraints['ineq_cons']
    ineq_targets = constraints['ineq_targets']
    eq_cons = constraints['eq_cons']
    eq_targets = constraints['eq_targets']

    method = settings['method']
    n_scenarios = settings['n_scenarios']
    n_rv = settings['n_rv']

    if np.min(mean_returns) != np.max(mean_returns):
        if method == 'robust':
            min_risk = resampled_min_variance_cvx(
                mean_returns, cov_matrix, ineq_cons, ineq_targets,
                eq_cons, eq_targets, min_ret, n_scenarios, n_rv)
        else:
            min_risk = min_variance_cvx(
                mean_returns, cov_matrix, ineq_cons,
                ineq_targets, eq_cons, eq_targets, min_ret)

        min_risk_portfolio = pd.DataFrame({'SecuCode': codes,
                                           'optimized_ratio': min_risk})

        return min_risk_portfolio

# Equal Weight
def get_equal_weight_portfolio(codes):

    equal_weight_portfolio = pd.DataFrame({'SecuCode': codes,
                                'optimized_ratio': np.repeat(1 / len(codes), len(codes))})

    return equal_weight_portfolio


# =============================================================================
#                           根据相应优化目标计算最优组合
# =============================================================================

def choose_optimized_portfolio_cvx(codes, mean_returns, cov_matrix, constraints,
                    settings, optimization_method, max_vol, min_ret, risk_free_rate):
    if optimization_method == 'min_risk':
        optimized_portfolio = get_min_variance_cvx(codes, mean_returns, cov_matrix,
                                                   constraints, settings, min_ret)
    elif optimization_method == 'equal_weight':
        optimized_portfolio = get_equal_weight_portfolio(codes)

    return optimized_portfolio


def get_optimization_results(request_id, type,
        asset_type, selected_start, selected_end, optimization_method,
        expected_return_method, user_defined_return, return_estimation_method,
        risk_estimation_method, robust_method, provided_portfolio, comparison_method,
        index_code, min_ret, max_vol, optimization_constraints, period):
    """


    Parameters
    ----------
    index_code : str
        基准
    asset_type : str
        资产类型
    optimization_method : str
        优化目标
    comparison_method : str
        比较组合
    selected_start : str
        开始日期
    selected_end : str
        结束日期
    expected_return_method : str
        预期收益
    cash : float
        现金金额
    optimization_constraints : list
        约束条件
    provided_portfolio : list
        当前组合
    risk_aversion : int
        风险厌恶
    max_vol : float
        目标最大日波动率

    Returns
    -------
    None.

    """
    start = pd.to_datetime(selected_start)  # 将前端str格式的日期转换成datetime
    end = pd.to_datetime(selected_end)

    optimization_constraints = pd.DataFrame(optimization_constraints)  # 将前端list格式的约束条件转换成dataframe
    optimization_constraints = optimization_constraints.sort_values(by='SecuCode')

    provided_portfolio = pd.DataFrame(provided_portfolio)  # 将前端list格式的当前组合转换成dataframe

    start = QT_TradingDayNew.get_last_tradingday(start)
    codes = sorted(optimization_constraints.SecuCode.tolist())
    chinames = fund_information.get_fund_chinames_by_codes(codes)
    listed_dates = fund_information.get_listed_date(codes)
    listed_dates['StartDate'] = listed_dates['StartDate'].apply(lambda x: x + relativedelta(months=6))
    list_threshold_date = start_date(start, period)
    change_codes = listed_dates[listed_dates['StartDate'] > list_threshold_date]['SecuCode'].tolist()
    if len(change_codes) > 0:
        change_chinames = chinames[chinames['SecuCode'].isin(change_codes)]['SecuAbbr'].tolist()
        print(change_chinames)
        if len(change_chinames) == 1:
            error_message = change_chinames[0] + ' 的上市时间较短，请重新选择上市时间不晚于' + \
                            list_threshold_date.strftime('%Y-%m-%d') + '日的资产进行优化'
        elif len(change_chinames) > 1:
            removal = ','
            reverse_removal = removal[::-1]
            replacement = ' 和'
            reverse_replacement = replacement[::-1]
            fund_names = ", ".join(change_chinames)[::-1].replace(reverse_removal, reverse_replacement, 1)[::-1].\
                            replace(",", "、")
            error_message = fund_names + ' 的上市时间较短，请重新选择上市时间不晚于' + \
                            list_threshold_date.strftime('%Y-%m-%d') + '日的资产进行优化'
        results = {'error_message': error_message}
        return results
    optimization_constraints = optimization_constraints.reset_index(level=0, drop=True)

    asset_returns = get_asset_historical_return(asset_type, codes, start, period)

    return_length = len(asset_returns)

    nan_list = []
    for code in codes:
        if code in asset_returns.columns:
            if len(asset_returns[asset_returns[code].isnull()]) / return_length > 0.05:
                nan_list = nan_list + [code]
        else:
            nan_list = nan_list + [code]
    if len(nan_list) > 0:
        nan_chinames = chinames[chinames['SecuCode'].isin(nan_list)]['SecuAbbr'].tolist()
        if len(nan_chinames) == 1:
            error_message = nan_chinames[0] + ' 的收益率数据缺失较多，请重新选择资产进行优化'
        elif len(nan_chinames) > 1:
            removal = ','
            reverse_removal = removal[::-1]
            replacement = ' 和'
            reverse_replacement = replacement[::-1]
            fund_names = ", ".join(nan_chinames)[::-1].replace(reverse_removal, reverse_replacement, 1)[::-1].\
                            replace(",", "、")
            error_message = fund_names + ' 的收益率数据缺失较多，请重新选择资产进行优化'
        results = {'error_message': error_message}
        return results
    asset_returns = asset_returns.drop('IfTradingDay', axis=1)
    asset_returns = pd.melt(asset_returns, var_name='SecuCode', value_name='log_return', id_vars='TradingDay')

    asset_returns = preprocess_fund_return(asset_returns)
    asset_returns = asset_returns.pivot_table(
        columns='SecuCode', index='TradingDay',
        values='log_return')

    asset_volatility, asset_cov = optimization_covariance_prep(
        asset_returns, risk_estimation_method)
    cov_matrix = np.array(asset_cov)

    if expected_return_method != 'user_defined':
        asset_mean_returns = optimization_mean_prep(
            expected_return_method, asset_returns,
            optimization_constraints, asset_volatility,
            return_estimation_method)
        mean_returns = np.array(asset_mean_returns['expected_return'])
    else:
        user_defined_return = pd.DataFrame(user_defined_return)
        user_defined_return = user_defined_return.sort_values(by='SecuCode')
        mean_returns = np.array(user_defined_return['expected_return'])

    # get optimization constraints
    constraints = optimization_constraints_prep_cvx(optimization_constraints)
    # find expected return range w.r.t contraints and mean returns
    ret_min, ret_max = return_bounds_cvx(mean_returns, constraints)
    if min_ret >= ret_max or min_ret <= ret_min:
        # error type 1: return target is out of mean return bounds
        results = {
            'error_message': '目标年化收益率的范围需要在' + str(round(100 * ret_min.ravel()[0] + 0.005, 2))
                             + '%' + ' 和 ' + str(round(100 * ret_max.ravel()[0] - 0.005, 2)) + '%之间'}
        return results
    # mean-variance settings for resample methods
    n_scenarios = 1000
    n_rv = len(codes) * 5
    resample_settings = {'n_scenarios': n_scenarios, 'n_rv': n_rv, 'method': robust_method}

    optimized_portfolio = choose_optimized_portfolio_cvx(
        codes, mean_returns, cov_matrix, constraints,
        resample_settings, optimization_method,
        max_vol, min_ret, risk_free_rate=0.03)

    optimized_portfolio = pd.merge(optimized_portfolio, chinames, on='SecuCode', how='left')

    if comparison_method != 'user_defined':
        comparison_portfolio = choose_optimized_portfolio_cvx(
            codes, mean_returns, cov_matrix, constraints,
            resample_settings, comparison_method,
            max_vol, min_ret, risk_free_rate=0.03)
    else:
        comparison_portfolio = provided_portfolio
        comparison_portfolio = comparison_portfolio.rename(columns={'weight': 'optimized_ratio'})
        comparison_portfolio = comparison_portfolio.sort_values(by='SecuCode')

    comparison_portfolio = pd.merge(comparison_portfolio, chinames, on='SecuCode', how='left')
    portfolios = {'optimized_portfolio': optimized_portfolio,
                  'comparison_portfolio': comparison_portfolio}
    fund_info = fund_information.get_fund_innercodes(codes)
    fund_info = fund_info.sort_values(by='SecuCode')
    fund_codes = fund_info['InnerCode'].tolist()
    w_list = [optimized_portfolio['optimized_ratio'].tolist(), comparison_portfolio['optimized_ratio'].tolist()]

    start = pd.to_datetime(selected_start)
    hist_start = start_date(start, period='120')
    hist_start = hist_start.strftime('%Y-%m-%d')

    end = pd.to_datetime(selected_end)
    end = end.strftime('%Y-%m-%d')
    backtesting_returns = backtest_portfolio(request_id, type, portfolios, index_code, start=hist_start, end=end)
    # portfolio_daily_return = backtesting_returns['portfolio_daily_return']
    #
    # portfolio_daily_log_return = portfolio_daily_return[['TradingDay', 'portfolio_0', 'portfolio_1', 'index_return']]
    # return_and_risk_indicators = calculate_indicators.get_return_and_risk_indicators(
    #     portfolio_daily_log_return, freq='daily')
    return_and_risk_indicators = get_portfolio_return_risk_indicators(request_id, type, fund_codes, w_list, index_code,
                                                                      hist_start, end)
    return_and_risk_indicators['item'] = ['optimized', 'comparison', 'index']

    portfolio_cum_return = backtesting_returns['portfolio_index_cum_return']
    portfolio_cum_return = portfolio_cum_return.rename(columns={'EndDate': 'TradingDay',
                                                                'portfolio_0': 'optimized_portfolio_return',
                                                                'portfolio_1': 'comparison_portfolio_return',
                                                                index_code: 'index_return'})

    result = {'optimized_portfolio': optimized_portfolio,
              'backtesting_returns': portfolio_cum_return,
              'return_and_risk_indicators': return_and_risk_indicators,
              'fund_codes': fund_codes,
              'w_list': w_list,
              'start_date': hist_start,
              'end_date': end
              }

    return result


#%%
# =============================================================================
#                           根据Black-Litterman计算最优组合
# =============================================================================

def get_black_litterman_equilibrium_return_and_volatility(request_id, type,
        asset_type, selected_start, selected_end, optimization_method,
        expected_return_method, user_defined_return, return_estimation_method,
        risk_estimation_method, robust_method, provided_portfolio, comparison_method,
        index_code, min_ret, max_vol, optimization_constraints, period):
    start = pd.to_datetime(selected_start)  # 将前端str格式的日期转换成datetime
    end = pd.to_datetime(selected_end)

    optimization_constraints = pd.DataFrame(optimization_constraints)  # 将前端list格式的约束条件转换成dataframe
    optimization_constraints = optimization_constraints.sort_values(by='SecuCode')
    start = QT_TradingDayNew.get_last_tradingday(start)
    codes = sorted(optimization_constraints.SecuCode.tolist())
    chinames = fund_information.get_fund_chinames_by_codes(codes)

    listed_dates = fund_information.get_listed_date(codes)
    listed_dates['StartDate'] = listed_dates['StartDate'].apply(lambda x: x + relativedelta(months=6))
    list_threshold_date = start_date(start, period)
    change_codes = listed_dates[listed_dates['StartDate'] > list_threshold_date]['SecuCode'].tolist()
    if len(change_codes) > 0:
        change_chinames = chinames[chinames['SecuCode'].isin(change_codes)]['SecuAbbr'].tolist()
        if len(change_chinames) == 1:
            error_message = change_chinames[0] + ' 的上市时间较短，请重新选择上市时间不晚于' + \
                            list_threshold_date.strftime('%Y-%m-%d') + '日的资产进行优化'
        elif len(change_chinames) > 1:
            removal = ','
            reverse_removal = removal[::-1]
            replacement = ' 和'
            reverse_replacement = replacement[::-1]
            fund_names = ", ".join(change_chinames)[::-1].replace(reverse_removal, reverse_replacement, 1)[::-1].\
                            replace(",", "、")
            error_message = fund_names + ' 的上市时间较短，请重新选择上市时间不晚于' + \
                            list_threshold_date.strftime('%Y-%m-%d') + '日的资产进行优化'
        results = {'error_message': error_message}
        return results

    asset_returns = get_asset_historical_return(asset_type, codes, start, period)
    return_length = len(asset_returns)
    nan_list = []
    for code in codes:
        if code in asset_returns.columns:
            if len(asset_returns[asset_returns[code].isnull()]) / return_length > 0.05:
                nan_list = nan_list + [code]
        else:
            nan_list = nan_list + [code]
    if len(nan_list) > 0:
        nan_chinames = chinames[chinames['SecuCode'].isin(nan_list)]['SecuAbbr'].tolist()
        if len(nan_chinames) == 1:
            error_message = nan_chinames + ' 的收益率数据缺失较多，请重新选择资产进行优化'
        elif len(nan_chinames) > 1:
            removal = ','
            reverse_removal = removal[::-1]
            replacement = ' 和'
            reverse_replacement = replacement[::-1]
            fund_names = ", ".join(nan_chinames)[::-1].replace(reverse_removal, reverse_replacement, 1)[::-1].\
                        replace(",", "、")
            error_message = fund_names + ' 的收益率数据缺失较多，请重新选择资产进行优化'
        results = {'error_message': error_message}
        return results
    asset_returns = asset_returns.drop('IfTradingDay', axis=1)
    asset_returns = pd.melt(asset_returns, var_name='SecuCode', value_name='log_return', id_vars='TradingDay')
    asset_returns = preprocess_fund_return(asset_returns)
    asset_returns = asset_returns.pivot_table(
        columns='SecuCode', index='TradingDay',
        values='log_return')

    asset_volatility, asset_cov = optimization_covariance_prep(
        asset_returns, risk_estimation_method)
    cov_matrix = np.array(asset_cov)

    if expected_return_method != 'user_defined':
        asset_mean_returns = optimization_mean_prep(
            expected_return_method, asset_returns,
            optimization_constraints, asset_volatility,
            return_estimation_method)
    else:
        user_defined_return = pd.DataFrame(user_defined_return)
        user_defined_return = user_defined_return.sort_values(by='SecuCode')

    equilibrium_return_and_vols = pd.merge(asset_mean_returns,
                                           asset_volatility,
                                           on='SecuCode', how='left')

    equilibrium_return_and_vols['asset_volatility'] = equilibrium_return_and_vols['asset_volatility']

    equilibrium_return_and_vols = pd.merge(equilibrium_return_and_vols, chinames, on='SecuCode', how='left')

    result = {'equilibrium_return_and_vols': equilibrium_return_and_vols,
              'asset_cov': asset_cov}

    return result


def prep_user_views(views, codes):

    view_num = len(views)
    asset_num = len(codes)
    P = np.zeros((view_num, asset_num))
    for i in np.arange(view_num):
        asset1 = views['Asset1'].iloc[i]
        asset1_index = codes.index(asset1)
        P[i, asset1_index] = 1
        asset2 = views['Asset2'].iloc[i]
        if asset2 != '':
            asset2_index = codes.index(asset2)
            P[i, asset2_index] = -1
    Q = np.array(views['Value'])
    confidence_level = np.array(views['confidence_level'])
    return P, Q, confidence_level


def get_posterior_returns(confidence_level, codes, cov_matrix, Q, P, pi):
    tau = 0.05
    n_assets = len(codes)
    omega = omega_confident(confidence_level, tau, cov_matrix, P)
    BL = BlackLittermanModel(cov_matrix, n_assets=n_assets,
                             tickers=codes, Q=Q, P=P, pi=pi, omega=omega, tau=tau)
    posterior_rets = BL.bl_returns().values

    return posterior_rets


def get_black_litterman_optimization_results(request_id, type,
        asset_type, selected_start, selected_end, optimization_method,
        expected_return_method, user_defined_return, return_estimation_method,
        risk_estimation_method, robust_method, provided_portfolio, comparison_method,
        index_code, min_ret, max_vol, optimization_constraints, investor_views, period):

    result = get_black_litterman_equilibrium_return_and_volatility(request_id, type,
        asset_type, selected_start, selected_end, optimization_method,
        expected_return_method, user_defined_return, return_estimation_method,
        risk_estimation_method, robust_method, provided_portfolio, comparison_method,
        index_code, min_ret, max_vol, optimization_constraints, period)

    if len(result) == 1:
        return result

    equilibrium_return_and_vols = result['equilibrium_return_and_vols']

    codes = equilibrium_return_and_vols['SecuCode'].tolist()
    views = pd.DataFrame(investor_views)
    if not views.empty:
        P, Q, confidence_level = prep_user_views(views, codes)
        pi = equilibrium_return_and_vols['expected_return']
        cov_matrix = np.array(result['asset_cov'])
        posterior_rets = get_posterior_returns(confidence_level, codes, cov_matrix, Q, P, pi)
    else:
        posterior_rets = np.array(equilibrium_return_and_vols['expected_return'])
        cov_matrix = np.array(result['asset_cov'])

    optimization_constraints = pd.DataFrame(optimization_constraints)  # 将前端list格式的约束条件转换成dataframe
    optimization_constraints = optimization_constraints.sort_values(by='SecuCode')
    provided_portfolio = pd.DataFrame(provided_portfolio)  # 将前端list格式的当前组合转换成dataframe
    constraints = optimization_constraints_prep_cvx(optimization_constraints)

    ret_min, ret_max = return_bounds_cvx(posterior_rets, constraints)
    if min_ret >= ret_max or min_ret <= ret_min:
        # error type 1: return target is out of mean return bounds
        results = {
            'error_message': '目标年化收益率的范围需要在' + str(round(100 * ret_min.ravel()[0] + 0.005, 2))
                             + '%' + ' 和 ' + str(round(100 * ret_max.ravel()[0] - 0.005, 2)) + '%之间'}
        return results

    n_scenarios = 1000
    n_rv = len(codes) * 5
    resample_settings = {'n_scenarios': n_scenarios, 'n_rv': n_rv, 'method': robust_method}

    optimized_portfolio = choose_optimized_portfolio_cvx(
        codes, posterior_rets, cov_matrix, constraints,
        resample_settings, optimization_method,
        max_vol, min_ret, risk_free_rate=0.03)
    optimized_portfolio['adjusted_return'] = posterior_rets
    chinames = fund_information.get_fund_chinames_by_codes(codes)
    optimized_portfolio = pd.merge(optimized_portfolio, chinames, on='SecuCode', how='left')

    if comparison_method != 'user_defined':
        comparison_portfolio = choose_optimized_portfolio_cvx(
            codes, posterior_rets, cov_matrix, constraints,
            resample_settings, comparison_method,
            max_vol, min_ret, risk_free_rate=0.03)
    else:
        comparison_portfolio = provided_portfolio
        comparison_portfolio = comparison_portfolio.rename(columns={'weight': 'optimized_ratio'})
        comparison_portfolio = comparison_portfolio.sort_values(by='SecuCode')
    comparison_portfolio = pd.merge(comparison_portfolio, chinames, on='SecuCode', how='left')

    portfolios = {'optimized_portfolio': optimized_portfolio,
                  'comparison_portfolio': comparison_portfolio}
    fund_info = fund_information.get_fund_innercodes(codes)
    fund_info = fund_info.sort_values(by='SecuCode')
    fund_codes = fund_info['InnerCode'].tolist()
    w_list = [optimized_portfolio['optimized_ratio'].tolist(), comparison_portfolio['optimized_ratio'].tolist()]

    start = pd.to_datetime(selected_start)
    hist_start = start_date(start, period='120')
    hist_start = hist_start.strftime('%Y-%m-%d')

    end = pd.to_datetime(selected_end)
    end = end.strftime('%Y-%m-%d')
    backtesting_returns = backtest_portfolio(request_id, type, portfolios, index_code, start=hist_start, end=end)
#    portfolio_daily_return = backtesting_returns['portfolio_daily_return']

#    portfolio_daily_log_return = portfolio_daily_return[['TradingDay', 'portfolio_0', 'portfolio_1', 'index_return']]

 #   return_and_risk_indicators = calculate_indicators.get_return_and_risk_indicators(
 #       portfolio_daily_log_return, freq='daily')

    return_and_risk_indicators = get_portfolio_return_risk_indicators(request_id, type, fund_codes, w_list, index_code,
                                                      hist_start, end)
    return_and_risk_indicators['item'] = ['optimized', 'comparison', 'index']

    portfolio_cum_return = backtesting_returns['portfolio_index_cum_return']
    portfolio_cum_return = portfolio_cum_return.rename(columns={'EndDate': 'TradingDay',
                                                                'portfolio_0': 'optimized_portfolio_return',
                                                                'portfolio_1': 'comparison_portfolio_return',
                                                                index_code: 'index_return'})
    result = {'optimized_portfolio': optimized_portfolio,
              'backtesting_returns': portfolio_cum_return,
              'return_and_risk_indicators': return_and_risk_indicators,
              'fund_codes': fund_codes,
              'w_list': w_list,
              'start_date': hist_start,
              'end_date': end}
    return result


#%%
# =============================================================================
#                                 优化结果回测
# =============================================================================
def get_fund_codes_together(fund_codes):

    fund_innercodes = fund_information.get_fund_innercodes(fund_codes)
    fund_innercode_list = fund_innercodes.InnerCode.tolist()
    innercodes_all = pd.DataFrame()
    for fund_innercode in fund_innercode_list:
        innercodes = get_hist_innercodes(fund_innercode)
        innercodes['Current_InnerCode'] = fund_innercode
        innercodes_all = innercodes_all.append(innercodes)
    innercode_list = innercodes_all['InnerCode'].tolist()
    secucodes = fund_information.get_fund_secucodes(innercode_list)
    secucodes = secucodes.rename(columns={'SecuCode': 'LastSecuCode'})
    innercodes_all = pd.merge(secucodes[['LastSecuCode', 'InnerCode']], innercodes_all[['InnerCode', 'Current_InnerCode']],
                              on='InnerCode', how='left')
    secucodes_all = pd.merge(innercodes_all[['LastSecuCode', 'Current_InnerCode']],
                              fund_innercodes[['SecuCode', 'InnerCode']], left_on='Current_InnerCode',
                              right_on='InnerCode', how='left')
    secucodes_all = secucodes_all[['LastSecuCode', 'SecuCode']]

    return secucodes_all


def get_fund_returns(fund_codes, start, end):
#    fund_nvs = optimization_repository.get_fund_historical_nvs(fund_codes, start, end)
#    secucodes_all = get_fund_codes_together(fund_codes)
#    secucodes_list = secucodes_all.LastSecuCode.tolist()
    fund_returns = mf_return.get_funds_returns(fund_codes, start, end)
#    fund_returns = fund_returns.rename(columns={'SecuCode': 'LastSecuCode'})
#    fund_returns = pd.merge(fund_returns, secucodes_all, on='LastSecuCode', how='left')
#     fund_returns = fund_returns.drop(['InnerCode'], axis=1)
    non_monetary_codes = fund_returns.SecuCode.unique().tolist()
    monetary_codes = np.setdiff1d(fund_codes, non_monetary_codes)
    if len(monetary_codes) > 0:
        monetary_returns = mf_mfreturn.get_monetary_fund_historical_return(fund_codes=monetary_codes, start=start, end=end)
        fund_returns = fund_returns.append(monetary_returns)
    fund_returns = fund_returns.sort_values(by=['SecuCode', 'TradingDay'])
#    fund_returns.loc[fund_returns['TradingDay'] == start, 'log_return'] = 0
    fund_returns = fund_returns.dropna()
    if not fund_returns.empty:
        fund_returns = fund_returns.pivot_table(index='TradingDay',
                                values='log_return', columns='SecuCode').reset_index().rename_axis(None, axis=1)
        return_codes = list(set(fund_returns.columns.tolist()) - set(['TradingDay']))
        code_diff = np.setdiff1d(fund_codes, return_codes)
        if len(code_diff) > 0:
            fund_returns[code_diff] = pd.DataFrame([[np.nan] * len(code_diff)], index=fund_returns.index)
    else:
        fund_returns = pd.DataFrame(columns=['TradingDay'] + fund_codes)

    return fund_returns

'''
def backtest_portfolio(portfolios, index_code, start, end):
    optimized_portfolio = portfolios['optimized_portfolio']
    comparison_portfolio = portfolios['comparison_portfolio']

    fund_codes = sorted(optimized_portfolio.SecuCode.tolist())

    index_price = optimization_repository.get_index_price_from_daily_quote(index_code,
                                                                           start, end)
    index_price['index_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
    index_price = index_price.fillna(0)
    index_return = index_price[['TradingDay', 'index_return']]

    fund_returns_origin = get_fund_returns(fund_codes, start=start, end=end)
    fund_returns = pd.merge(index_return, fund_returns_origin, on='TradingDay', how='left')
    fund_returns = fund_returns.fillna(0)
    fund_returns[fund_codes] = np.exp(fund_returns[fund_codes]) - 1

    fund_cov = get_fund_covariance(fund_returns_origin)

    optimized_ratio = np.array(optimized_portfolio['optimized_ratio'])
    comparison_ratio = np.array(comparison_portfolio['optimized_ratio'])
    optimized_pcr = get_risk_decomposition(fund_cov, optimized_ratio)
    comparison_pcr = get_risk_decomposition(fund_cov, comparison_ratio)
    optimized_pcr = pd.DataFrame({'SecuCode': fund_codes,
                       'optimized_pcr': np.array(optimized_pcr).ravel()})
    comparison_pcr = pd.DataFrame({'SecuCode': fund_codes,
                       'comparison_pcr': np.array(comparison_pcr).ravel()})
    risk_decomposition = pd.merge(optimized_pcr, comparison_pcr, on='SecuCode', how='left')

    optimized_portfolio_return = np.log(np.dot(fund_returns[fund_codes], optimized_ratio) + 1)
    comparison_portfolio_return = np.log(np.dot(fund_returns[fund_codes], comparison_ratio) + 1)
    optimized_portfolio_return_decomp = np.multiply(fund_returns[fund_codes], optimized_ratio)
    comparison_portfolio_return_decomp = np.multiply(fund_returns[fund_codes], comparison_ratio)

    backtesting_returns = fund_returns[['TradingDay', 'index_return']]
    backtesting_returns['optimized_portfolio_return'] = optimized_portfolio_return
    backtesting_returns['comparison_portfolio_return'] = comparison_portfolio_return

    return backtesting_returns, fund_returns_origin, risk_decomposition, \
                optimized_portfolio_return_decomp, comparison_portfolio_return_decomp
'''

def backtest_portfolio(request_id, type, portfolios, index_code, start, end):
    optimized_portfolio = list(portfolios['optimized_portfolio']['optimized_ratio'])
    comparison_portfolio = list(portfolios['comparison_portfolio']['optimized_ratio'])
    w_list = [optimized_portfolio, comparison_portfolio]

    fund_codes = portfolios['optimized_portfolio'].SecuCode.tolist()
    fund_info = fund_information.get_fund_innercodes(fund_codes)
    fund_info = fund_info.sort_values(by='SecuCode')
    fund_innercodes = fund_info['InnerCode'].tolist()
    portfolio_performance = get_portfolio_performance(request_id, type, fund_innercodes, w_list, index_code, start, end)

    return portfolio_performance


#%%
if __name__ == '__main__':
    selected_start = '2020-07-13'
    selected_end = '2020-08-04'
    asset_type = 'fund'
    optimization_method = 'min_risk'
    comparison_method = 'equal_weight'
    #    comparison_method = 'provided_portfolio'
    max_vol = 0.02
    min_ret = 0.5
    expected_return_method = 'historical_mean'
    period = '400'
    index_code = '000300'
    #    provided_portfolio = []
    robust_method = 'classic'
    #    robust_method = ''
    return_estimation_method = 'classic'
    risk_estimation_method = 'classic'
    user_defined_return = []
    request_id = 111
    type = 'get_opimization_results'

    # user_defined_return = [{'SecuCode': '161716', 'expected_return': 0.1},
    #                        {'SecuCode': '213001', 'expected_return': 0},
    #                        {'SecuCode': '270002', 'expected_return': 0.1},
    #                        {'SecuCode': '485111', 'expected_return': 0},
    #                        {'SecuCode': '519732', 'expected_return': 0}]

    # optimization_constraints = [{'SecuCode': '161716', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '213001', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '270002', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '485111', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '519732', 'lower_bound': 0, 'upper_bound': 1}]

    # optimization_constraints = [{'SecuCode': '000011', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '050004', 'lower_bound': 0, 'upper_bound': 1}]

    # optimization_constraints = [{'SecuCode': '000810', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '050004', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '160603', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '233001', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '470059', 'lower_bound': 0, 'upper_bound': 1}]

    # optimization_constraints = [{'SecuCode': '202801', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '070012', 'lower_bound': 0, 'upper_bound': 1},
    #                            ]
    provided_portfolio = [{'SecuCode': '000751', 'weight': 0.2},
                          {'SecuCode': '121006', 'weight': 0.3},
                          {'SecuCode': '519655', 'weight': 0.2},
                          {'SecuCode': '519732', 'weight': 0.3}]
    provided_portfolio = []

    optimization_constraints = [{'SecuCode': '000751', 'lower_bound': 0.2, 'upper_bound': 0.2},
                                {'SecuCode': '121006', 'lower_bound': 0.19, 'upper_bound': 0.3},
                                {'SecuCode': '519655', 'lower_bound': 0.12, 'upper_bound': 1},
                                {'SecuCode': '519732', 'lower_bound': 0, 'upper_bound': 1}]

    optimization_constraints = [{'SecuCode': '150008', 'lower_bound': 0, 'upper_bound': 1},
                                {'SecuCode': '150344', 'lower_bound': 0, 'upper_bound': 1}
                                ]



    investor_views = list()

    # optimization_constraints = [{'SecuCode': '161716', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '213001', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '270002', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '485111', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '519732', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '166002', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '519700', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '519697', 'lower_bound': 0, 'upper_bound': 1}
    # ]

    # investor_views = [
    #     {'Asset1': '003349', 'View': '=', 'Asset2': '', 'Value': 0.02, 'confidence_level': 0.75},
    #     {'Asset1': '260108', 'View': '=', 'Asset2': '', 'Value': 0.03, 'confidence_level': 0.75},
    #     {'Asset1': '000083', 'View': '=', 'Asset2': '', 'Value': 0.08, 'confidence_level': 0.75},
    #     {'Asset1': '000083', 'View': '>', 'Asset2': '161903', 'Value': 0.04, 'confidence_level': 0.75}
    #     ]
    # investor_views = [{'Asset1': '161716', 'View': '>', 'Asset2': '003096', 'Value': 0.02, 'confidence_level': 0.75},
    #                   {'Asset1': '003096', 'View': '=', 'Asset2': '161716', 'Value': 0.03, 'confidence_level': 0.75}]
    #
    # # 例2：预期收益选择了历史收益，只勾选了资产约束
    # optimization_constraints = [{'SecuCode': '000083', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '161903', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '003349', 'lower_bound': 0, 'upper_bound': 1},
    #                             {'SecuCode': '260108', 'lower_bound': 0.3, 'upper_bound': 1}
    #                             ]
    #

    result = get_black_litterman_optimization_results(request_id, type,
                                                      asset_type, selected_start, selected_end, optimization_method,
                                                      expected_return_method, user_defined_return,
                                                      return_estimation_method,
                                                      risk_estimation_method, robust_method, provided_portfolio,
                                                      comparison_method,
                                                      index_code, min_ret, max_vol, optimization_constraints,
                                                      investor_views, period)