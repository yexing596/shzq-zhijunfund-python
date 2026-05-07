import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.common.log import logger
from app.model.fund_return_risk import *
from app.model import optimization
from app.repository import fund_information
from app.model import optimization_repository
from app.model.portfolio_analysis import get_portfolio_performance, get_fund_return_by_fund_duration
from app.model.product_summary import get_last_tradingday, get_index_return, get_index_price_from_daily_quote


def get_assets_analysis(request_id, type, fund_codes, w_list, start_date, end_date,
                        index_code='000300', new_fund=False):
    last_tradingday = get_last_tradingday(start_date)
    start_date_last = last_tradingday['EndDate'].iloc[0]
    index_price = get_index_price_from_daily_quote(index_code, start_date_last, end_date)
    index_price = get_index_return(index_price)
    index_price = index_price.rename(columns={'EndDate': 'TradingDay',
                                     'log_return': 'index_return'})
    index_return = index_price[['TradingDay', 'index_return']]

    fund_info = fund_information.get_fund_secucodes(fund_codes)

    fund_secucodes = []
    for code in fund_codes:
        fund_secucode = fund_info[fund_info['InnerCode'] == code]['SecuCode'].iloc[0]
        fund_secucodes.append(fund_secucode)

    portfolio_performance = get_portfolio_performance(request_id, type, fund_codes, w_list,
                                                      index_code, start_date, end_date, new_fund)
    if len(portfolio_performance) == 0:
        return pd.DataFrame()

    portfolio_daily_returns = portfolio_performance['portfolio_daily_return']
    period_start = portfolio_daily_returns['TradingDay'].iloc[0]
    period_end = portfolio_daily_returns['TradingDay'].iloc[-1]
    period = pd.DataFrame({'start_date': [period_start],
                           'end_date': [period_end]})
    dates = portfolio_daily_returns[['TradingDay']]
    portfolio_daily_returns = portfolio_daily_returns.set_index('TradingDay')
    portfolio_daily_returns = portfolio_daily_returns.drop('index_return', axis=1)
    portfolio_daily_returns = np.log(portfolio_daily_returns + 1)

    portfolio_return_decomp = portfolio_performance['portfolio_return_decomp']

    return_decomposition = get_portfolio_return_decomposition(portfolio_daily_returns,
                                                              portfolio_return_decomp, fund_secucodes)
    port_columns = list(set(return_decomposition.columns.tolist()) - set(['SecuCode']))
    port_return_total = pd.DataFrame(return_decomposition[port_columns].sum()).T
    port_return_total['SecuCode'] = '组合总收益'
    return_decomposition = return_decomposition.append(port_return_total)
    return_decomposition = pd.merge(return_decomposition, fund_info[['SecuCode', 'SecuAbbr']],
                                    on='SecuCode', how='left')


    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    funds_return = get_fund_return_by_fund_duration(fund_info, start_date, end_date, new_fund)
    # funds_return = optimization.get_fund_returns(fund_secucodes, start_date, end_date)
    funds_return = funds_return[['TradingDay'] + fund_secucodes]
    funds_return = pd.merge(dates, funds_return, on='TradingDay', how='left')
    fund_cov = get_fund_covariance(funds_return)
    if not fund_cov.empty:
        risk_decomposition, port_risk = get_portfolio_risk_decomposition(fund_cov, fund_secucodes, w_list)
        port_columns = list(set(risk_decomposition.columns.tolist()) - set(['SecuCode']))
        port_risk_total = pd.DataFrame(risk_decomposition[port_columns].sum()).T
        port_risk_total['SecuCode'] = '风险占比合计'
        risk_decomposition = risk_decomposition.append(port_risk_total)
        risk_decomposition = risk_decomposition.append(port_risk)
        risk_decomposition = pd.merge(risk_decomposition, fund_info[['SecuCode', 'SecuAbbr']],
                                        on='SecuCode', how='left')
    else:
        risk_decomposition = pd.DataFrame()

    funds_correlation = get_fund_correlations(funds_return, portfolio_daily_returns)
    if not funds_correlation.empty:
        funds_correlation = pd.merge(funds_correlation, fund_info[['SecuCode', 'SecuAbbr']],
                                     on='SecuCode', how='left')
    else:
        funds_correlation = pd.DataFrame()

    indicators = get_return_and_risk_indicators(funds_return, index_return, fund_secucodes, fund_codes)

    indicators = pd.merge(indicators, fund_info[['SecuCode', 'SecuAbbr']],
                                     on='SecuCode', how='left')


    assets_analysis = {'return_and_risk_indicators': indicators,
                       'funds_correlation': funds_correlation,
                       'return_decomposition': return_decomposition,
                       'risk_decomposition': risk_decomposition,
                       'period': period
                        }

    return assets_analysis


def get_portfolio_return(funds_return, w_list):

    portfolio_return = pd.DataFrame(index=funds_return.index)
    for i in range(len(w_list)):
        portfolio_return['portfolio_{i}'.format(i=i)] = ((np.exp(funds_return) - 1) * w_list[i]).sum(axis=1)

    return portfolio_return


def get_portfolio_return_decomp(funds_return, w_list):
    portfolio_return_decomp = {}
    for i in range(len(w_list)):
        portfolio_return_decomp[int(i)] = np.multiply((np.exp(funds_return) - 1), w_list[i])

    return portfolio_return_decomp


def get_return_and_risk_indicators(funds_return, index_return, fund_secucodes, fund_innercodes):

    asset_interval_returns = []
    asset_annualized_returns = []
    asset_annualized_volatilities = []
    asset_maximum_drawdowns = []
    asset_sharpe_ratios = []
    asset_sortino_ratios = []
    benchmark_correlations = []

    for i in np.arange(len(fund_innercodes)):
        fund_secucode = fund_secucodes[i]
        fund_innercode = fund_innercodes[i]
        fund_return = funds_return[['TradingDay', fund_secucode]]
        fund_return = fund_return.dropna()
        if len(fund_return) >= 1:
            end_date = fund_return['TradingDay'].iloc[-1]
            start_date = fund_return['TradingDay'].iloc[0]
            day_num = (end_date - start_date).days + 1
        else:
            day_num = 0
        fund_return = fund_return.dropna()

        # interval return
        if len(fund_return) >= 1:
            asset_interval_return = (np.exp(fund_return[fund_secucode].cumsum()) - 1).iloc[-1]
        else:
            asset_interval_return = np.nan
        # annualized return

        if day_num != 0:
            asset_annualized_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
        else:
            asset_annualized_return = np.nan

        asset_annualized_volatility = calculate_annualized_volatility(fund_return[fund_secucode], 'daily')
        asset_maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), fund_return[fund_secucode]]))


        asset_sharpe_ratio = calculate_sharpe_ratio(fund_return[fund_secucode], freq='daily')
        asset_sortino_ratio = calculate_sortino_ratio(fund_return[fund_secucode], freq='daily')
        fund_and_index_return = pd.merge(fund_return, index_return, on='TradingDay', how='inner')
        benchmark_correlation = get_benchmark_correlation(fund_and_index_return[fund_secucode],
                                                          fund_and_index_return['index_return'])

        asset_interval_returns.append(asset_interval_return)
        asset_annualized_returns.append(asset_annualized_return)
        asset_annualized_volatilities.append(asset_annualized_volatility)
        asset_maximum_drawdowns.append(asset_maximum_drawdown)
        asset_sharpe_ratios.append(asset_sharpe_ratio)
        asset_sortino_ratios.append(asset_sortino_ratio)
        benchmark_correlations.append(benchmark_correlation)

    return_and_risk_indicators = pd.DataFrame({
                                     'SecuCode': fund_secucodes,
                                     'interval_return': asset_interval_returns,
                                     'annualized_return': asset_annualized_returns,
                                     'annualized_volatility': asset_annualized_volatilities,
                                     'maximum_drawdown': asset_maximum_drawdowns,
                                     'sharpe_ratio': asset_sharpe_ratios,
                                     'sortino_ratio': asset_sortino_ratios,
                                     'benchmark_correlation': benchmark_correlations})

    return return_and_risk_indicators


def get_fund_correlations(funds_return, portfolios_return):
    portfolio_num = len(portfolios_return.columns.tolist())
    funds_and_portfolios_return = pd.merge(funds_return, portfolios_return, on='TradingDay', how='inner')
    funds_and_portfolios_return = funds_and_portfolios_return.dropna()
    if not funds_and_portfolios_return.empty:
        funds_and_portfolios_return = funds_and_portfolios_return.set_index('TradingDay')
        fund_correlations = funds_and_portfolios_return.corr()
        fund_correlations = fund_correlations.iloc[:-portfolio_num]
        fund_correlations = fund_correlations.reset_index()
        fund_correlations = fund_correlations.rename(columns={'index': 'SecuCode'})
    else:
        fund_correlations = pd.DataFrame()
    return fund_correlations


def get_fund_covariance(funds_return):
    funds_return = funds_return.fillna(0)
    if not funds_return.empty:
        funds_return = funds_return.set_index('TradingDay')
        fund_covariance = funds_return.cov()
    else:
        fund_covariance = pd.DataFrame()

    return fund_covariance


def get_risk_decomposition(cov, w):

    var = np.dot(np.array(w), np.dot(np.array(w).T, np.array(cov)))
    mcr = np.dot(np.array(cov), np.array(w).T)
    pcr = np.multiply(mcr, np.array(w).T) / var
    var = np.sqrt(252) * np.sqrt(var)
    return pcr, var


def get_portfolio_risk_decomposition(fund_cov, fund_secucodes, w_list):

    risk_decomposition = pd.DataFrame({'SecuCode': fund_secucodes})
    port_risk = pd.DataFrame({'SecuCode': ['组合年化标准差']})

    for i in range(len(w_list)):
        risk_decomposition['portfolio_{i}'.format(i=i)], port_risk['portfolio_{i}'.format(i=i)] = \
            get_risk_decomposition(fund_cov, w_list[i])

    return risk_decomposition, port_risk


def get_portfolio_return_decomposition(daily_returns, portfolio_return_decomp, fund_secucodes):
#    fund_secucodes = portfolio_return_decomp.columns.tolist()
    return_decomp = pd.DataFrame({'SecuCode': fund_secucodes})

    for i in range(len(daily_returns.columns)):
        kt = daily_returns['portfolio_{i}'.format(i=i)] / \
                  (np.exp(daily_returns['portfolio_{i}'.format(i=i)]) - 1)
        kt = kt.fillna(0)
        total_return = (np.exp(daily_returns['portfolio_{i}'.format(i=i)].cumsum()) - 1).iloc[-1]
        kn = np.log(1 + total_return) / total_return
        decomp = np.multiply(np.array(portfolio_return_decomp[int(i)]).T, np.array(kt))
        decomp = decomp.sum(axis=1) / kn
        return_decomp['portfolio_{i}'.format(i=i)] = decomp

    return return_decomp






if __name__ == '__main__':
    request_id = '111111111111'
    type = 'get_assets_analysis'
    fund_codes = [29579, 38118]
    w_list = [[0.9999, 0.0001]]
    new_fund = True

    # fund_codes = [44626,52235,2941,11265,29579]
    # w_list = [[0.2,0.2,0.2,0.2,0.2],[0.3,0.1,0.2,0.3,0.1]]
    #
    # fund_codes = [90614, 38118, 307755]
    # w_list = [[0.3, 0.3, 0.4], [0.65, 0.2, 0.15], [0.25, 0.5, 0.25]]
    #
    # fund_codes = [8443, 2404, 11942, 6177, 2413, 2410, 9019, 17524, 145937, 9494]
    # w_list = [[0.15, 0.07, 0.09, 0.17, 0.16, 0.17, 0.02, 0.03, 0.05, 0.09]]
    # fund_codes = [29579, 2941]
    # w_list = [[0.3, 0.7]]
    # fund_codes = [2944, 2939]
    # w_list = [[0.2, 0.8]]
    start_date = pd.to_datetime('2022-03-15')
    end_date = pd.to_datetime('2022-03-16')

    # fund_codes = [60020, 2403]
    # w_list = [[0.2, 0.8], [0.3, 0.7]]
#    fund_codes = [310221, 293806]
#    w_list = [[0.78, 0.22]]
    index_code = '000300'
    # start_date = pd.to_datetime('2019-12-02')
    # end_date = pd.to_datetime('2020-08-04')
    # fund_codes = [8443, 2404, 11942, 6177, 2413, 2410, 9019, 17524, 145937, 9494]
    # w_list = [[0.15, 0.07, 0.09, 0.17, 0.16, 0.17, 0.02, 0.03, 0.05, 0.09]]
    # index_code = '000300'
    # start_date = pd.to_datetime('2014-08-01')
    # end_date = pd.to_datetime('2018-09-01')
    assets_analysis = get_assets_analysis(request_id, type, fund_codes, w_list, start_date, end_date,
                        index_code='000300', new_fund=False)








