#%%
# !/usr/bin/env python3
# -*- coding: utf-8 -*-

# import pandas as pd
# import numpy as np
# from app.utils import *
# import datetime as dt
# from dateutil.relativedelta import relativedelta
# from app.common.log import logger
from app.model.fund_return_risk import *
from app.model.scenarios_return import get_funds_period_complex_return
from app.repository import fund_information
from app.repository.fund_type import get_first_class_fund_type
from app.repository.MF_FundManagerNew import get_fund_managers
from app.repository.fund_manager_index_topsis import get_manager_index_types, get_manager_index_topsis
from app.repository.fund_manager_index import get_manager_index_by_date
from app.model import assets_analysis
from app.model import optimization
from app.model.product_summary import get_last_tradingday
from app.repository.QT_TradingDayNew import get_trading_days



def is_portfolio_data(request_id, type, fund_codes, start_date, end_date):
    query = """
    select distinct InnerCode from MF_FundNetValueRe where InnerCode in ({InnerCodes})
    and TradingDay >= '{start_date}' and TradingDay <= '{end_date}'
    """.format(InnerCodes=','.join(str(i) for i in fund_codes), start_date=start_date, end_date=end_date)
    codes = pd.read_sql(query, DbUtil.get_conn('jydb'))['InnerCode']
    fund_missing_data = set(fund_codes) - set(codes)
    return {'missing_data_funds': list(fund_missing_data)}

'''
def get_portfolio_performance(request_id, type, fund_codes, w_list, index_code, start_date, end_date):
    fund_info = fund_information.get_fund_secucodes(fund_codes)
    funds_return = get_funds_period_complex_return(fund_codes, start_date, end_date)

    if len(funds_return) == 0:
        return {}
    start = funds_return.groupby('InnerCode')['EndDate'].min().max()
    end = funds_return.groupby('InnerCode')['EndDate'].max().min()
    if start >= end:
        return {}
    if index_code in ['benchmark1', 'benchmark2']:
        index_return_list = []
        for index in ['000300', 'H11001']:
            index_price = get_index_price_from_daily_quote(index, start, end)
            index_return = get_index_return(index_price)
            index_return_list.append(index_return[index_return['EndDate'] >= start_date])
        index_return = pd.merge(index_return_list[0], index_return_list[1], on='EndDate', how='outer')
        index_return = index_return.fillna(0)
        if index_code == 'benchmark1':
            index_return['log_return'] = 0.8 * index_return['log_return_x'] + 0.2 * index_return['log_return_y']
        else:
            index_return['log_return'] = 0.6 * index_return['log_return_x'] + 0.4 * index_return['log_return_y']
    else:
        index_price = get_index_price_from_daily_quote(index_code, start, end)
        index_return = get_index_return(index_price)
    index_return[index_code] = np.exp(index_return['log_return'].cumsum()) - 1
    index_cum_return = index_return[['EndDate', index_code]]
    funds_return_pivot_origin = funds_return.pivot_table(values='log_return', index='EndDate', columns='InnerCode')
    funds_return_pivot_origin = funds_return_pivot_origin[fund_codes]
    funds_return_pivot_origin = funds_return_pivot_origin.sort_index()
    funds_return_pivot_origin = funds_return_pivot_origin[(funds_return_pivot_origin.index > start)
                                                          & (funds_return_pivot_origin.index <= end)]
    funds_return_pivot_start = pd.DataFrame(data=0, columns=funds_return_pivot_origin.columns, index=[start])
    funds_return_pivot = funds_return_pivot_start.append(funds_return_pivot_origin)
    funds_return_pivot_origin = funds_return_pivot_origin.reset_index().rename_axis(None, axis=1)
    funds_return_pivot_origin = funds_return_pivot_origin.rename(columns={'EndDate': 'TradingDay'})
    funds_return_pivot_origin = pd.melt(funds_return_pivot_origin, id_vars='TradingDay',
                                        value_name='log_return', var_name='InnerCode')

    funds_return_pivot_origin = pd.merge(funds_return_pivot_origin, fund_info, on='InnerCode', how='left')
    funds_return_pivot_origin = funds_return_pivot_origin.pivot_table(index='TradingDay', columns='SecuCode',
                                                    values='log_return').reset_index().rename_axis(None, axis=1)

    fund_cov = get_fund_covariance(funds_return_pivot_origin)


    funds_return_pivot = funds_return_pivot.fillna(0)
    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    portfolio_cum_return = pd.DataFrame(index=funds_cum_return_pivot.index)
    portfolio_return = pd.DataFrame(index=funds_cum_return_pivot.index)
    risk_decomposition = pd.DataFrame(index=funds_cum_return_pivot.columns.tolist())

    for i in range(len(w_list)):
        portfolio_cum_return['portfolio_{i}'.format(i=i)] = (funds_cum_return_pivot * w_list[i]).sum(axis=1)
        portfolio_return['portfolio_{i}'.format(i=i)] = ((np.exp(funds_return_pivot) - 1) * w_list[i]).sum(axis=1)
        risk_decomposition['portfolio_{i}'.format(i=i)] = get_risk_decomposition(fund_cov, w_list[i])

    risk_decomposition = risk_decomposition.reset_index()
    risk_decomposition = risk_decomposition.rename(columns={'index': 'InnerCode'})
    risk_decomposition = pd.merge(risk_decomposition, fund_info, on='InnerCode', how='left')
    risk_decomposition = risk_decomposition.drop('InnerCode', axis=1)
    portfolio_return = portfolio_return.reset_index()
    portfolio_return = portfolio_return.rename(columns={'index': 'TradingDay'})
    portfolio_index_cum_return = portfolio_cum_return.merge(
        index_cum_return, left_index=True, right_on='EndDate', how='outer')
    portfolio_index_cum_return = portfolio_index_cum_return.sort_values(by='EndDate').ffill().fillna(0).reset_index(drop=True)
    portfolio_index_drawdown = get_dynamic_drawdown(portfolio_index_cum_return, 'portfolio')
#    assets_analysis = get_assets_analysis(fund_codes, funds_return_pivot_origin, portfolio_return,
#                                          start, end, index_code='000300')
#    assets_analysis['risk_decomposition'] = risk_decomposition
    return {'portfolio_index_cum_return': portfolio_index_cum_return,
            'portfolio_index_drawdown': portfolio_index_drawdown
           }
'''

#%%
def get_portfolio_return_risk_indicators(request_id, type, fund_codes, w_list, index_code,
                                         start_date, end_date, new_fund=False):
    portfolio_performance = get_portfolio_performance(request_id, type, fund_codes, w_list,
                                                          index_code, start_date, end_date, new_fund)

    if 'portfolio_daily_return' not in portfolio_performance.keys():
        return {}
    portfolio_daily_return = portfolio_performance['portfolio_daily_return']
    portfolio_daily_return = portfolio_daily_return.rename(columns={'TradingDay': 'EndDate'})
    # 区间收益率
    if portfolio_daily_return.empty:
        return {}
    return_and_risk_indicators = calculate_indicators_by_portfolio_return(portfolio_daily_return)
    return return_and_risk_indicators


def calculate_indicators_by_portfolio_return(portfolio_daily_return):
    asset_names = list(portfolio_daily_return.columns[~np.isin(portfolio_daily_return.columns,
                                                               ['EndDate', 'index_return'])])

    portfolio_daily_return = portfolio_daily_return.set_index('EndDate')
    portfolio_daily_return = np.log(portfolio_daily_return + 1)
    portfolio_daily_return = portfolio_daily_return.reset_index()

    asset_interval_returns = (np.exp(portfolio_daily_return[asset_names + ['index_return']]
                                     .cumsum()) - 1).iloc[-1]
    # 年化收益率
    start = portfolio_daily_return['EndDate'].iloc[0]
    end = portfolio_daily_return['EndDate'].iloc[-1]

    interest = float(get_risk_earnings('一年期定存', start, end)['risk'])

    tradingday = get_trading_days(start, end)
    tradingdays = tradingday['TradingDay'].tolist()
    # start = dt.datetime.strptime(start_date, '%Y-%m-%d')
    # end = dt.datetime.strptime(end_date, '%Y-%m-%d')
    day_num = (end - start).days + 1
    if day_num != 0:
        asset_annualized_returns = (1 + asset_interval_returns) ** (1 / (day_num / 365)) - 1
    else:
        asset_annualized_returns = np.nan

    asset_interval_returns = []
    asset_annualized_returns = []
    asset_ex_interval_returns = []
    asset_alphas, asset_betas = [], []
    asset_sharpe_ratios = []
    asset_information_ratios = []
    asset_sortino_ratios = []
    asset_treynor_ratios = []
    asset_jensens_alphas = []
    asset_m2s = []
    asset_winning_rates = []
    asset_maximum_drawdown_months_numbers = []
    asset_maximum_drawdown_recovery_dates = []
    asset_maximum_drawdown_recovery_months_numbers = []
    asset_annualized_volatilitys = []
    asset_volatilitys = []
    asset_downside_volatilitys = []
    asset_tracking_errors = []
    asset_historical_vars = []
    asset_cvars = []
    benchmark_correlations = []
    asset_maximum_drawdowns = []

    asset_calmars =[]

    asset_capture_rate_upsides = []

    asset_capture_rate_downsides = []

    portfolio_return_for_risk = portfolio_daily_return[portfolio_daily_return['EndDate'].isin(tradingdays)]

    for asset_name in asset_names + ['index_return']:
        asset_interval_return = (np.exp(portfolio_daily_return[asset_name].cumsum()) - 1).iloc[-1]
        asset_interval_returns.append(asset_interval_return)
        index_interval_return = (np.exp(portfolio_daily_return['index_return'].cumsum()) - 1).iloc[-1]
        asset_annual_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
        asset_annualized_returns.append(asset_annual_return)
        index_annual_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
        asset_annualized_volatility = calculate_annualized_volatility(portfolio_return_for_risk[asset_name], 'daily')
        index_annualized_volatility = calculate_annualized_volatility(portfolio_return_for_risk['index_return'], 'daily')
        asset_downside_volatility = calculate_downside_volatility(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_tracking_error = calculate_tracking_error(portfolio_return_for_risk[asset_name],
                                                        portfolio_return_for_risk['index_return'], 'daily')
        # 超额收益
        if asset_name != 'index_return':
            asset_ex_interval_returns.append(asset_interval_return-index_interval_return)
        else:
            asset_ex_interval_returns.append(np.nan)

        # alpha, beta
        asset_alpha, asset_beta = calculate_alpha_and_beta(portfolio_return_for_risk[asset_name],
                                                           portfolio_return_for_risk['index_return'], 'daily')
        asset_alphas.append(asset_alpha)
        asset_betas.append(asset_beta)
        # 夏普比率
        #asset_sharpe_ratio = calculate_sharpe_ratio(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_sharpe_ratio = calculate_shape(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_sharpe_ratios.append(asset_sharpe_ratio)
        # 信息比率
        # asset_information_ratio = calculate_information_ratio(portfolio_return_for_risk[asset_name],
        #                                                       portfolio_return_for_risk['index_return'], 'daily')
        asset_information_ratio = (asset_annual_return - index_annual_return)/asset_tracking_error
        asset_information_ratios.append(asset_information_ratio)
        # 索提诺比率
        asset_sortino_ratio = calculate_sortino_ratio(portfolio_return_for_risk[asset_name], 'daily', interest)
        #asset_sortino_ratio = (asset_annual_return - interest_annual)/asset_downside_volatility
        asset_sortino_ratios.append(asset_sortino_ratio)
        # 特雷诺比率
        if asset_name == 'index_return' and day_num != 0:
            asset_treynor_ratio = index_annual_return - interest
        elif asset_name == 'index_return' and day_num == 0:
            asset_treynor_ratio = np.nan
        else:
            asset_treynor_ratio = (asset_annual_return - interest)/asset_beta
        asset_treynor_ratios.append(asset_treynor_ratio)
        # 詹森指数
        asset_jensens_alpha = calculate_jensens_alpha(portfolio_return_for_risk[asset_name],
                                                      portfolio_return_for_risk['index_return'], 'daily')
        asset_jensens_alphas.append(asset_jensens_alpha)
        # m2
        if asset_name == 'index_return' and day_num != 0:
            asset_m2 = index_annual_return
        elif asset_name == 'index_return' and day_num == 0:
            asset_m2 = np.nan
        else:
            asset_m2 = interest + (asset_annual_return - interest) * index_annualized_volatility/asset_annualized_volatility
        asset_m2s.append(asset_m2)
        # 胜率
        if asset_name != 'index_return':
            asset_winning_rate = calculate_winning_rate(portfolio_return_for_risk[asset_name],
                                                    portfolio_return_for_risk['index_return'])
            asset_winning_rates.append(asset_winning_rate)
        else:
            asset_winning_rates.append(np.nan)
        # a股相关性
        benchmark_correlation = get_benchmark_correlation(portfolio_return_for_risk[asset_name],
                                                          portfolio_return_for_risk['index_return'])
        benchmark_correlations.append(benchmark_correlation)

        asset_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_months_numbers.append(asset_maximum_drawdown_months_number)

        asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_dates.append(asset_maximum_drawdown_recovery_date)

        asset_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_months_numbers.append(asset_maximum_drawdown_recovery_months_number)


        asset_annualized_volatilitys.append(asset_annualized_volatility)

        asset_volatilitys.append(asset_annualized_volatility / np.sqrt(250))

        asset_downside_volatilitys.append(asset_downside_volatility / np.sqrt(250))

        if asset_name != 'index_return':
            asset_tracking_errors.append(asset_tracking_error)
        else:
            asset_tracking_errors.append(np.nan)

        asset_historical_var = calculate_historical_var(portfolio_return_for_risk[asset_name], cutoff=0.05)
        asset_historical_vars.append(asset_historical_var)

        asset_cvar = calculate_conditional_var(portfolio_return_for_risk[asset_name], cutoff=0.05)
        asset_cvars.append(asset_cvar)

        asset_maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_daily_return[asset_name]]))
        asset_maximum_drawdowns.append(asset_maximum_drawdown)

        asset_calmar = asset_interval_return/abs(asset_maximum_drawdown)
        asset_calmars.append(asset_calmar)


        if asset_name != 'index_return':
            asset_capture_rate_upside = get_capture_rate(portfolio_return_for_risk, upside=True)
            asset_capture_rate_upsides.append(asset_capture_rate_upside)
            asset_capture_rate_downside = get_capture_rate(portfolio_return_for_risk, upside=False)
            asset_capture_rate_downsides.append(asset_capture_rate_downside)
        else:
            asset_capture_rate_upsides.append(np.nan)
            asset_capture_rate_downsides.append(np.nan)
    return_and_risk_indicators = pd.DataFrame(
        {'interval_return': asset_interval_returns,
         'annualized_return': asset_annualized_returns,
         'ex_interval_return': asset_ex_interval_returns,
         'alpha': asset_alphas,
         'sharpe_ratio': asset_sharpe_ratios,
         'information_ratio': asset_information_ratios,
         'sortino_ratio': asset_sortino_ratios,
         'treynor_ratio': asset_treynor_ratios,
         'jensens_alpha': asset_jensens_alphas,
         'm2': asset_m2s,
         'winning_rate': asset_winning_rates,
         'maximum_drawdown': asset_maximum_drawdowns,
         'maximum_drawdown_months_number': asset_maximum_drawdown_months_numbers,
         'maximum_drawdown_recovery_date': asset_maximum_drawdown_recovery_dates,
         'maximum_drawdown_recovery_months_number': asset_maximum_drawdown_recovery_months_numbers,
         'annualized_volatility': asset_annualized_volatilitys,
         'volatility': asset_volatilitys,
         'beta': asset_betas,
         'downside_volatility': asset_downside_volatilitys,
         'calmar':asset_calmars,
         'tracking_error': asset_tracking_errors,
         'historical_var': asset_historical_vars,
         'historical_cvar': asset_cvars,
         'benchmark_correlation': benchmark_correlations,
         'capture_rate_upside': asset_capture_rate_upsides,
         'capture_rate_downside': asset_capture_rate_downsides})
    return_and_risk_indicators['maximum_drawdown_recovery_date'] = \
        return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(pd.to_datetime('1900-01-01'))
    return return_and_risk_indicators


def get_index_manager_type(first_fund_type, second_fund_type):

    mapping_table = pd.DataFrame({
                  'first_class_type': ['股票型', '混合型', '混合型', '混合型', '债券型', '债券型', '债券型',
                                       '货币市场基金', 'QDII', 'QDII', 'QDII', 'QDII', 'QDII', '指数型', '指数型', '指数型',
                                       '指数型', '指数型', 'ETF联接', 'FOF'],
                  'second_class_type': [np.nan, '偏股混合型', '标准混合型', '偏债混合型', '可转债型', '纯债型',
                                        '进取债型', np.nan, '股票型', '混合型', '债券型', '商品型', '其他型',
                                        '股指复制型', '股指增强型', '商品型', '债券型', '可转债型', np.nan, np.nan],
                  'second_manager_type': [101, 201, 202, 203, 204, 205, 206, 104, 207, 208, 209, 210, 211, 212,
                                   213, 214, 217, 218, 107, 109],
                  'first_manager_type': [101, 102, 102, 102, 103, 103, 103, 104, 105, 105, 105, 105, 105, 106,
                                         106, 106, 106, 106, 107, 109]})

    second_manager_type = mapping_table[mapping_table['second_class_type']==second_fund_type]
    if not second_manager_type.empty:
        manager_type = second_manager_type['second_manager_type'].iloc[0]
    else:
        first_manager_type = mapping_table[mapping_table['first_class_type']==first_fund_type]
        if not first_manager_type.empty:
            manager_type = first_manager_type['first_manager_type'].iloc[0]
        else:
            manager_type = 0

    return manager_type


def get_new_funds_return_by_manager_type(fund_innercodes, start_date, end_date):
    new_funds = get_first_class_fund_type(fund_innercodes)
    managers = get_fund_managers(fund_innercodes)
    manager_returns = list()
    for fund in fund_innercodes:
        manager_codes = managers[managers['InnerCode']==fund]['PersonalCode'].tolist()
        for i in np.arange(len(manager_codes)):
            manager_code = manager_codes[i]
            manager_types = get_manager_index_types(manager_code)
            fund_type = new_funds[new_funds['InnerCode']==fund]
            if fund_type.empty:
                manager_type = 0
            else:
                first_fund_type = fund_type['first_class_type'].iloc[0]
            second_fund_type = fund_type['second_class_type'].iloc[0]
            manager_type = get_index_manager_type(first_fund_type, second_fund_type)
            if manager_type in manager_types['manager_type'].tolist():

                manager_index = get_manager_index_topsis(manager_code, manager_type,
                                                         start_date, end_date)
                manager_index['PersonalCode'] = fund
            else:
                manager_index = get_manager_index_by_date(manager_code, manager_type, start_date, end_date)
                manager_index['PersonalCode'] = fund
            min_date = manager_index['EndDate'].min()
            if i == 0:
                min = min_date
                manager_index_selected = manager_index.copy()
            else:
                if min_date < min:
                    manager_index_selected = manager_index.copy()
        manager_returns.append(manager_index_selected)
    manager_returns = pd.concat(manager_returns, ignore_index=True, sort=False)
    manager_returns['index_return'] = np.log(manager_returns['index_return'] + 1)
    manager_returns = manager_returns.rename(columns={'PersonalCode': 'InnerCode',
                                                      'index_return': 'log_return',
                                                      'EndDate': 'TradingDay'})
    return manager_returns


def get_new_funds_return(fund_info, start_date, end_date):
    new_funds = fund_info[(fund_info['Duration'] < 365) | (fund_info['Duration'].isnull())]
    fund_innercodes = new_funds['InnerCode'].tolist()
    old_funds = fund_info[fund_info['Duration'] >= 365]['SecuCode'].tolist()
    if new_funds.empty:
        new_funds_return = pd.DataFrame()
    else:
        new_funds_return = get_new_funds_return_by_manager_type(fund_innercodes, start_date, end_date)
        new_funds_return = pd.merge(new_funds_return, new_funds[['InnerCode', 'SecuCode']], on='InnerCode', how='left')
        new_funds_return = new_funds_return.sort_values(by=['SecuCode', 'TradingDay'])
        new_funds_return = new_funds_return.dropna()
        if not new_funds_return.empty:
            new_funds_return = new_funds_return.pivot_table(index='TradingDay',
                                                    values='log_return', columns='SecuCode').reset_index().rename_axis(
                None, axis=1)
            return_codes = list(set(new_funds_return.columns.tolist()) - set(['TradingDay']))
            code_diff = np.setdiff1d(new_funds['SecuCode'].tolist(), return_codes)
            if len(code_diff) > 0:
                new_funds_return[code_diff] = pd.DataFrame([[np.nan] * len(code_diff)], index=new_funds_return.index)
        else:
            new_funds_return = pd.DataFrame(columns=['TradingDay'] + new_funds['SecuCode'].tolist())

    if len(old_funds) > 0:
        old_funds_return = optimization.get_fund_returns(old_funds, start_date, end_date)
    else:
        old_funds_return = pd.DataFrame()
    if new_funds_return.empty and old_funds_return.empty:
        funds_return = pd.DataFrame()
    elif new_funds_return.empty and not old_funds_return.empty:
        funds_return = old_funds_return
    elif not new_funds_return.empty and old_funds_return.empty:
        funds_return = new_funds_return
    else:
        funds_return = pd.merge(old_funds_return, new_funds_return, on='TradingDay', how='inner')
    return funds_return


def get_fund_return_by_fund_duration(fund_info, start_date, end_date, new_fund):
    if new_fund:
        funds_return = get_new_funds_return(fund_info, start_date, end_date)
    else:
        fund_secucodes = fund_info.SecuCode.tolist()
        funds_return = optimization.get_fund_returns(fund_secucodes, start_date, end_date)
    return funds_return


def calculate_hybrid_index(index_code, start_date_last, start_date, end):
    index_return_list = []
    for index in ['000300', 'H11001']:
        index_price = get_index_price_from_daily_quote(index, start_date_last, end)
        index_return = get_index_return(index_price)
        index_return_list.append(index_return[index_return['EndDate'] >= start_date])
    index_return = pd.merge(index_return_list[0], index_return_list[1], on='EndDate', how='outer')
    index_return = index_return.fillna(0)
    if index_code == 'hybrid1':
        index_return['log_return'] = 0.1 * index_return['log_return_x'] + 0.9 * index_return['log_return_y']
    elif index_code == 'hybrid2':
        index_return['log_return'] = 0.2 * index_return['log_return_x'] + 0.8 * index_return['log_return_y']
    elif index_code == 'hybrid3':
        index_return['log_return'] = 0.3 * index_return['log_return_x'] + 0.7 * index_return['log_return_y']
    elif index_code == 'hybrid4':
        index_return['log_return'] = 0.4 * index_return['log_return_x'] + 0.6 * index_return['log_return_y']
    elif index_code == 'hybrid5':
        index_return['log_return'] = 0.5 * index_return['log_return_x'] + 0.5 * index_return['log_return_y']
    elif index_code == 'hybrid6':
        index_return['log_return'] = 0.6 * index_return['log_return_x'] + 0.4 * index_return['log_return_y']
    elif index_code == 'hybrid7':
        index_return['log_return'] = 0.7 * index_return['log_return_x'] + 0.3 * index_return['log_return_y']
    elif index_code == 'hybrid8':
        index_return['log_return'] = 0.8 * index_return['log_return_x'] + 0.2 * index_return['log_return_y']
    else:
        index_return['log_return'] = 0.9 * index_return['log_return_x'] + 0.1 * index_return['log_return_y']

    return index_return


def get_portfolio_performance(request_id, type, fund_codes, w_list, index_code, start_date, end_date, new_fund=False):
    fund_info = fund_information.get_fund_secucodes(fund_codes)
    fund_secucodes_by_order = []
    for code in fund_codes:
        fund_secucode = fund_info[fund_info['InnerCode'] == code]['SecuCode'].iloc[0]
        fund_secucodes_by_order.append(fund_secucode)
    funds_return = get_fund_return_by_fund_duration(fund_info, start_date, end_date, new_fund)
    if len(funds_return) == 0:
        return {}

    funds_return_melt = pd.melt(funds_return, id_vars='TradingDay', value_name='log_return', var_name='SecuCode')
    funds_return_melt = funds_return_melt.dropna()
    start = funds_return_melt.groupby('SecuCode')['TradingDay'].min().max()
    end = funds_return_melt.groupby('SecuCode')['TradingDay'].max().min()
    if start > end:
        return {}
    last_tradingday = get_last_tradingday(start)
    start_date_last = last_tradingday['EndDate'].iloc[0]
    if index_code in ['hybrid1', 'hybrid2', 'hybrid3', 'hybrid4', 'hybrid5', 'hybrid6', 'hybrid7', 'hybrid8', 'hybrid9']:
        index_return = calculate_hybrid_index(index_code, start_date_last, start_date, end)
    else:
        index_price = get_index_price_from_daily_quote(index_code, start_date_last, end)
        index_return = get_index_return(index_price)

    index_daily_return = index_return.copy()
    index_daily_return = index_daily_return.rename(columns={'EndDate': 'TradingDay',
                                                                    'log_return': 'index_return'})
    index_daily_return['index_return'] = np.exp(index_daily_return['index_return']) - 1
    index_return[index_code] = np.exp(index_return['log_return'].cumsum()) - 1
    index_cum_return = index_return[['EndDate', index_code]]
    index_cum_return = index_cum_return.rename(columns={'EndDate': 'TradingDay'})
    funds_return_pivot = funds_return[['TradingDay'] + fund_secucodes_by_order]

    funds_return_pivot = funds_return_pivot[(funds_return_pivot.TradingDay >= start)
                                                          & (funds_return_pivot.TradingDay <= end)]

    funds_return_pivot = funds_return_pivot.fillna(0)
    funds_return_pivot = funds_return_pivot.set_index('TradingDay')

    portfolio_return = assets_analysis.get_portfolio_return(funds_return_pivot, w_list)
    portfolio_return_decomp = assets_analysis.get_portfolio_return_decomp(funds_return_pivot, w_list)

    portfolio_cum_return = portfolio_return.copy()
    portfolio_cum_return = np.exp(np.log(portfolio_cum_return + 1).cumsum()) - 1
    portfolio_cum_return = portfolio_cum_return.reset_index()

    portfolio_return = portfolio_return.reset_index()
    portfolio_return = portfolio_return.rename(columns={'index': 'TradingDay'})

    portfolio_return = pd.merge(portfolio_return, index_daily_return[['TradingDay', 'index_return']],
                                on='TradingDay', how='left')
    portfolio_return = portfolio_return.fillna(0)
    portfolio_index_cum_return = portfolio_cum_return.merge(
        index_cum_return, on='TradingDay', how='outer')
    portfolio_index_cum_return = portfolio_index_cum_return.sort_values(by='TradingDay').\
                    ffill().fillna(0).reset_index(drop=True)

    portfolio_index_cum_return = portfolio_index_cum_return.rename(columns={'TradingDay': 'EndDate'})
    portfolio_index_cum_return_start = pd.DataFrame({'EndDate': [start_date_last]})
    portfolio_index_cum_return = pd.merge(portfolio_index_cum_return, portfolio_index_cum_return_start,
                                          on='EndDate', how='outer')
    portfolio_index_cum_return = portfolio_index_cum_return.fillna(0)
    portfolio_index_cum_return = portfolio_index_cum_return.sort_values(by='EndDate')
    portfolio_index_cum_return = portfolio_index_cum_return.reset_index(level=0, drop=True)
    portfolio_index_drawdown = get_dynamic_drawdown(portfolio_index_cum_return, 'portfolio')


    return {'portfolio_index_cum_return': portfolio_index_cum_return,
            'portfolio_index_drawdown': portfolio_index_drawdown,
            'portfolio_daily_return': portfolio_return,
            'portfolio_return_decomp': portfolio_return_decomp
            }


if __name__ == '__main__':
# #     request_id, type, fund_codes, W_list, index_code, start_date, end_date = \
# #         1, 1, [38118, 66555, 90614], [[0.3, 0.3, 0.4], [0.65, 0.2, 0.15], [0.25, 0.5, 0.25]],\
# #         '000300', '2013-09-04', '2020-06-16'
# #     return_and_risk_indicators = get_portfolio_return_risk_indicators(
# #         request_id, type, fund_codes, W_list, index_code, start_date, end_date)
    request_id = '1'
    type = 'get_portfolio_performance'
    fund_codes = [35962, 321483, 339663, 338336, 338339, 339407, 339408]
    w_list = [[0.1318, 0.1318, 0.1318, 0.1317, 0.1317, 0.1706, 0.1706]]
    fund_codes = [2939, 2944, 2407, 18702]
    fund_codes = [29579, 398278]
    new_fund = True
    # fund_codes = [60020, 2403]
    # w_list = [[0.2, 0.8]]
    #
    # fund_codes = [307321, 308173]
    # w_list = [[0.2, 0.8]]
    index_code = 'hybrid5'
    start_date = pd.to_datetime('2021-03-31')
    end_date = pd.to_datetime('2022-03-31')
    w_list = [[0.35, 0.57, 0.05, 0.03], [0.2, 0.78, 0, 0.02], [0.5, 0, 0.5, 0]]
    w_list = [[0.9999, 0.0001]]
    # results = get_portfolio_performance(request_id, type, fund_codes, w_list, index_code,
    #                                     start_date, end_date, new_fund=False)
    # n = get_portfolio_performance(request_id, type, fund_codes, w_list, index_code, start_date, end_date, new_fund=False)
    n = get_portfolio_return_risk_indicators(request_id, type, fund_codes, w_list, index_code,
                                     start_date, end_date, new_fund=False)
# #    portfolios_return = results['portfolio_returns']
#
#     start_date = pd.to_datetime(start_date)
#     end_date = pd.to_datetime(end_date)
# #    assets_analysis = get_assets_analysis(request_id, type, fund_codes, portfolios_return,
# #                                          start_date, end_date, index_code='000300')
#
