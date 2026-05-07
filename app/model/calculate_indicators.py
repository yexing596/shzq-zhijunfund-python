#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Apr 10 19:22:03 2020

@author: yunongwu
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm

#%%
# 区间收益
def calculate_interval_return(asset_return):
    
    interval_return = np.exp(asset_return.sum()) - 1
    
    return interval_return


# 年化收益率
def calculate_annualized_return(asset_return, day_num):
    interval_return = calculate_interval_return(asset_return)
    annualized_return = (1 + interval_return) ** (1/(day_num/365)) - 1
    return annualized_return


# 基准区间收益
def calculate_benchmark_interval_return(index_return):
    
    index_interval_return = np.exp(index_return.sum()) - 1
    
    return index_interval_return


# 最大回撤
def get_maximum_drawdown(asset_return):
    if len(asset_return) > 1:    
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min()
    else:
        mdd = np.nan

    return mdd


# Beta
def calculate_alpha_and_beta(asset_return, index_return, freq):
    asset_return = asset_return.dropna()

    if len(asset_return) > 0:
        
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252
                                                                                        
        rf = 0.03/multiplier                                                                
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        alpha = model.params[0]
        alpha = multiplier * alpha
        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = np.nan
    else:
        alpha = np.nan
        beta = np.nan

    return alpha, beta


# 夏普系数
def calculate_sharpe_ratio(asset_return, freq):

    if len(asset_return) > 0:

        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252

        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof = 1) * np.sqrt(multiplier)
        sharpe_ratio = (annualized_return - 0.03) / annualized_vol
    else:
        sharpe_ratio = np.nan

    return sharpe_ratio


# Sortino Ratio
def calculate_sortino_ratio(asset_return, freq):

    if len(asset_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252

        target_return = 0.03/multiplier
        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof = 1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility

    else:
        sortino_ratio = np.nan

    return sortino_ratio


# 信息比率
def calculate_information_ratio(asset_return, index_return, freq):

    asset_return = asset_return.dropna()
    if len(asset_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252    
                                                                                                                                                       
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof = 1))* np.sqrt(multiplier)

        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()

        information_ratio = (asset_annualized_return - index_annualized_return)/tracking_error

    else:
        information_ratio = np.nan

    return information_ratio


# 特雷诺比率
def calculate_treynor_ratio(asset_return, index_return, freq):
    asset_return = asset_return.dropna()
    if len(asset_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252  
        
        rf = 0.03/multiplier                                                                
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()

        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = np.nan

        annualized_return = multiplier * asset_return.mean()

        treynor_ratio = (annualized_return - 0.03) / beta

    else:
        treynor_ratio = np.nan

    return treynor_ratio


# 下行波动率
def calculate_downside_volatility(asset_return, freq):

    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    elif freq == 'daily':
        multiplier = 252

    target_return = 0.03/multiplier

    if len(asset_return) > 0:

        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof = 1) * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan

    return downside_volatility  


# m2
def calculate_m2(asset_return, index_return, freq):

    if len(asset_return) > 0:

        if freq == 'weekly':      
            multiplier = 52
        elif freq == 'monthly':          
            multiplier = 12
        elif freq == 'daily':         
            multiplier = 252
            
        asset_annualized_return = multiplier * asset_return.mean()
        asset_annualized_vol = asset_return.std(ddof = 1) * np.sqrt(multiplier)
        index_annualized_vol = index_return.std(ddof = 1) * np.sqrt(multiplier)

        m2 = 0.03 + (asset_annualized_return - 0.03) * index_annualized_vol/asset_annualized_vol

    else:
        m2 = np.nan

    return m2


# 年化波动率
def calculate_annualized_volatility(asset_return, freq):

    if len(asset_return) > 0:

        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252

        annualized_vol = asset_return.std(ddof = 1) * np.sqrt(multiplier)

    else:
        annualized_vol = np.nan

    return annualized_vol


# 詹森系数
def calculate_jensens_alpha(asset_return, index_return, freq):

    asset_return = asset_return.dropna()
    if len(asset_return) > 0:
        
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252
                                                                       
        rf = 0.03/multiplier                                                                
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        
        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = np.nan

        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()

        jensens_alpha = asset_annualized_return - (0.03 + beta * (index_annualized_return - 0.03))

    else:
        jensens_alpha = np.nan

    return jensens_alpha


# 跟踪误差
def calculate_tracking_error(asset_return, index_return, freq):

    if len(asset_return) > 0:

        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12           
        elif freq == 'daily':
            multiplier = 252

        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof = 1))* np.sqrt(multiplier)

    else:
        tracking_error = np.nan

    return tracking_error


def calculate_maximum_drawdown_month_number(asset_return):

    if len(asset_return) > 0:
        if len(asset_return) > 1:
            asset_return = asset_return.set_index('TradingDay')
            asset_return = asset_return.dropna(axis=0, how='any')
            running_max = np.maximum.accumulate(asset_return.cumsum())
            underwater = asset_return.cumsum() - running_max
            underwater = np.exp(underwater) - 1
            valley = underwater.idxmin().iloc[0]
            peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
            month_diff = valley.month - peak.month
            year_diff = valley.year - peak.year
            period_diff = max(12 * year_diff + month_diff - 1, 0)
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan

    return period_diff


def calculate_maximum_drawdown_recovery_date(asset_return):

    if len(asset_return) > 0:
        if len(asset_return) > 1:
            asset_return = asset_return.set_index('TradingDay')
            asset_return = asset_return.dropna(axis=0, how='any')
            running_max = np.maximum.accumulate(asset_return.cumsum())
            underwater = asset_return.cumsum() - running_max
            underwater = np.exp(underwater) - 1
            valley = underwater.idxmin().iloc[0]
            try:
                recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
            except IndexError:
                recovery_date = np.nan
        else:
            recovery_date = np.nan
    else:
        recovery_date = np.nan

    return recovery_date


def calculate_maximum_drawdown_recovery_months_number(asset_return):

    if len(asset_return) > 0:
        if len(asset_return) > 1:
            asset_return = asset_return.set_index('TradingDay')
            asset_return = asset_return.dropna(axis=0, how='any')
            running_max = np.maximum.accumulate(asset_return.cumsum())
            underwater = asset_return.cumsum() - running_max
            underwater = np.exp(underwater) - 1
            valley = underwater.idxmin().iloc[0]
            try:
                recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
            except IndexError:
                recovery_date = None
            if recovery_date is not None:
                month_diff = recovery_date.month - valley.month
                year_diff = recovery_date.year - valley.year
                period_diff = max(12*year_diff + month_diff - 1, 0)
            else:
                period_diff = np.nan
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan

    return period_diff


def calculate_winning_rate(asset_return, index_return):

    if len(asset_return) > 0:
        return_diff = asset_return - index_return
        winning_rate = len(return_diff[return_diff > 0])/len(return_diff)
    else:
        winning_rate = np.nan

    return winning_rate


def calculate_historical_var(asset_return, cutoff = 0.05):

    if len(asset_return) > 0:
        if len(asset_return) > 24:
            hist_var = np.quantile(asset_return, cutoff, interpolation='lower')
        else:
            hist_var = np.nan
    else:
        hist_var = np.nan

    return -hist_var


def calculate_conditional_var(asset_return, cutoff = 0.05):

    if len(asset_return) > 0:
        if len(asset_return) > 24:
            var = np.quantile(asset_return, cutoff, interpolation='lower')
            conditional_var = asset_return[asset_return <= var].mean()
        else:
            conditional_var = np.nan
    else:
        conditional_var = np.nan

    return -conditional_var


def get_return_and_risk_indicators(
            backtesting_returns, freq):
    if len(backtesting_returns) > 0:
        end = backtesting_returns['TradingDay'].iloc[-1]
        start = backtesting_returns['TradingDay'].iloc[0]
        day_num = (end - start).days + 1
        optimized_return = backtesting_returns['portfolio_0'].iloc[1:]
        comparison_return = backtesting_returns['portfolio_1'].iloc[1:]
        index_return = backtesting_returns['index_return'].iloc[1:]
    else:
        day_num = 0
        optimized_return = backtesting_returns['portfolio_0']
        comparison_return = backtesting_returns['portfolio_1']
        index_return = backtesting_returns['index_return']

    optimized_interval_return = calculate_interval_return(optimized_return)
    comparison_interval_return = calculate_interval_return(comparison_return)
    index_interval_return = calculate_interval_return(index_return)
        
    if day_num != 0:
        optimized_annualized_return = (1 + optimized_interval_return) ** (1/(day_num/365)) - 1
        comparison_annualized_return = (1 + comparison_interval_return) ** (1/(day_num/365)) - 1
        index_annualized_return = (1 + index_interval_return) ** (1/(day_num/365)) - 1
    else:
        optimized_annualized_return = np.nan
        comparison_annualized_return = np.nan
        index_annualized_return = np.nan
        
    optimized_alpha, optimized_beta = calculate_alpha_and_beta(optimized_return,
                                                       index_return, freq)
    comparison_alpha, comparison_beta = calculate_alpha_and_beta(comparison_return,
                                                       index_return, freq)
    index_alpha = 0
    index_beta = 1

    optimized_sharpe_ratio = calculate_sharpe_ratio(optimized_return, freq)
    comparison_sharpe_ratio = calculate_sharpe_ratio(comparison_return, freq)
    index_sharpe_ratio = calculate_sharpe_ratio(index_return, freq)

    optimized_information_ratio = calculate_information_ratio(optimized_return, 
                                                          index_return, freq)
    comparison_information_ratio = calculate_information_ratio(comparison_return, 
                                                          index_return, freq)
    index_information_ratio = np.nan

    optimized_sortino_ratio = calculate_sortino_ratio(optimized_return, freq)
    comparison_sortino_ratio = calculate_sortino_ratio(comparison_return, freq)
    index_sortino_ratio = calculate_sortino_ratio(index_return, freq)

    optimized_treynor_ratio = calculate_treynor_ratio(optimized_return, index_return, freq)                                                 
    comparison_treynor_ratio = calculate_treynor_ratio(comparison_return, index_return, freq)                                                
    index_treynor_ratio = index_annualized_return - 0.03

    optimized_jensens_alpha = calculate_jensens_alpha(optimized_return, 
                                                  index_return, freq)
    comparison_jensens_alpha = calculate_jensens_alpha(comparison_return, 
                                                  index_return, freq)
    index_jensens_alpha = 0

    optimized_m2 = calculate_m2(optimized_return, index_return, freq)
    comparison_m2 = calculate_m2(comparison_return, index_return, freq)
    index_m2 = index_annualized_return

    optimized_winning_rate = calculate_winning_rate(optimized_return, 
                                                index_return)
    comparison_winning_rate = calculate_winning_rate(comparison_return, 
                                                index_return)
    index_winning_rate = 0

    optimized_maximum_drawdown = get_maximum_drawdown(optimized_return)
    comparison_maximum_drawdown = get_maximum_drawdown(comparison_return)
    index_maximum_drawdown = get_maximum_drawdown(index_return)

    optimized_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        backtesting_returns[['TradingDay', 'portfolio_0']])
    comparison_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        backtesting_returns[['TradingDay', 'portfolio_1']])
    index_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        backtesting_returns[['TradingDay', 'index_return']])

    optimized_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        backtesting_returns[['TradingDay', 'portfolio_0']])
    comparison_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        backtesting_returns[['TradingDay', 'portfolio_1']])
    index_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        backtesting_returns[['TradingDay', 'index_return']])

    optimized_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
        backtesting_returns[['TradingDay', 'portfolio_0']])
    comparison_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
        backtesting_returns[['TradingDay', 'portfolio_1']])
    index_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
        backtesting_returns[['TradingDay', 'index_return']])

    optimized_annualized_volatility = calculate_annualized_volatility(optimized_return, freq)
    comparison_annualized_volatility = calculate_annualized_volatility(comparison_return, freq)
    index_annualized_volatility = calculate_annualized_volatility(index_return, freq)

    optimized_downside_volatility = calculate_downside_volatility(optimized_return, freq)
    comparison_downside_volatility = calculate_downside_volatility(comparison_return, freq)
    index_downside_volatility = calculate_downside_volatility(index_return, freq)

    optimized_tracking_error = calculate_tracking_error(optimized_return, index_return, freq)
    comparison_tracking_error = calculate_tracking_error(comparison_return, index_return, freq)
    index_tracking_error = 0

    optimized_historical_var = calculate_historical_var(optimized_return, cutoff=0.05)
    comparison_historical_var = calculate_historical_var(comparison_return, cutoff=0.05)
    index_historical_var = calculate_historical_var(index_return, cutoff=0.05)

    optimized_cvar = calculate_conditional_var(optimized_return, cutoff=0.05)
    comparison_cvar = calculate_conditional_var(comparison_return, cutoff=0.05)
    index_cvar = calculate_conditional_var(index_return, cutoff=0.05)

    return_and_risk_indicators = pd.DataFrame({'item': ['optimized', 'comparison', 'index'],
                                               'interval_return': [optimized_interval_return,
                                                                   comparison_interval_return,
                                                                   index_interval_return],
                                               'annualized_return': [optimized_annualized_return, 
                                                                     comparison_annualized_return,
                                                                     index_annualized_return],
                                               'alpha': [optimized_alpha, comparison_alpha, index_alpha],
                                               'sharpe_ratio': [optimized_sharpe_ratio, 
                                                                comparison_sharpe_ratio, 
                                                                index_sharpe_ratio],
                                               'information_ratio': [optimized_information_ratio, 
                                                                     comparison_information_ratio,
                                                                     index_information_ratio],
                                               'sortino_ratio': [optimized_sortino_ratio, 
                                                                 comparison_sortino_ratio,
                                                                 index_sortino_ratio],
                                               'treynor_ratio': [optimized_treynor_ratio,
                                                                 comparison_treynor_ratio,
                                                                 index_treynor_ratio],
                                               'jensens_alpha': [optimized_jensens_alpha, 
                                                                 comparison_jensens_alpha,
                                                                 index_jensens_alpha],
                                               'm2': [optimized_m2, comparison_m2, index_m2],
                                               'winning_rate': [optimized_winning_rate, 
                                                                comparison_winning_rate,
                                                                index_winning_rate],
                                               'maximum_drawdown': [optimized_maximum_drawdown, 
                                                                    comparison_maximum_drawdown,
                                                                    index_maximum_drawdown],
                                               'maximum_drawdown_months_number': [optimized_maximum_drawdown_months_number,
                                                                                  comparison_maximum_drawdown_months_number,
                                                                                  index_maximum_drawdown_months_number],
                                               'maximum_drawdown_recovery_date': [optimized_maximum_drawdown_recovery_date, 
                                                                                  comparison_maximum_drawdown_recovery_date,
                                                                                  index_maximum_drawdown_recovery_date],
                                               'maximum_drawdown_recovery_months_number': [optimized_maximum_drawdown_recovery_months_number, 
                                                                                           comparison_maximum_drawdown_recovery_months_number,
                                                                                           index_maximum_drawdown_recovery_months_number],
                                               'annualized_volatility': [optimized_annualized_volatility, 
                                                                         comparison_annualized_volatility,
                                                                         index_annualized_volatility],
                                               'beta': [optimized_beta, comparison_beta, index_beta],
                                               'downside_volatility': [optimized_downside_volatility, 
                                                                       comparison_downside_volatility,
                                                                       index_downside_volatility],
                                               'tracking_error': [optimized_tracking_error, 
                                                                  comparison_tracking_error,
                                                                  index_tracking_error],
                                               'historical_var': [optimized_historical_var, 
                                                                  comparison_historical_var,
                                                                  index_historical_var],
                                               'historical_cvar': [optimized_cvar, comparison_cvar, index_cvar]})

    return_and_risk_indicators['maximum_drawdown_recovery_date'] = return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(
                                                                                    pd.to_datetime('1900-01-01'))

    return return_and_risk_indicators

