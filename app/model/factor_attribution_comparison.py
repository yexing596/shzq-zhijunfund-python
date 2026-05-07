import pandas as pd
from dateutil.relativedelta import relativedelta
import numpy as np
import datetime as dt
from app.model.factor_attribution import *
from app.utils import *
from app.common.log import logger
from app.repository.SecuMain import get_secucodes
from app.repository.QT_TradingDayNew import get_trading_days
from app.repository.QT_TradingDayNew import get_last_tradingday_before_date
from app.repository.index_risk_forecast import get_last_factor_model_date
from app.repository.MF_StockPortfolioDetail import get_stock_portfolio_details

from app.repository.FM_index_factor_exposure import get_index_factor_exposure_and_residual
# from app.repository.FM_WLS_Beta import get_factor_returns
from app.repository.FM_FactorExposure import get_factor_exposures
# from app.repository.FM_WLS_Resid_Var import get_stock_residual


def get_codes_and_weights_all_funds(stock_portfolios, start_date):
    min_dates = []
    weights_all_funds = {}
    codes_all_funds = {}
    index_lists = {}

    for j in np.arange(len(stock_portfolios)):
        stock_portfolio = stock_portfolios[j]
        if not stock_portfolio.empty:
            if (start_date - stock_portfolio['TradingDay'].min()).days > 365:
                stock_portfolio = stock_portfolio[stock_portfolio['TradingDay'] >= start_date]
            if stock_portfolio.empty:
                weights_all = pd.DataFrame()
                codes_all = pd.DataFrame()
                index_list = pd.DataFrame()
            else:
                stock_portfolio.loc[stock_portfolio['TradingDay'] < start_date, 'TradingDay'] = start_date
                max_code_number = stock_portfolio.groupby('TradingDay').size().max()
                index_list = pd.to_datetime(sorted(stock_portfolio['TradingDay'].unique().tolist()))
                weights_all = pd.DataFrame(columns=list(range(max_code_number)), index=index_list, data=np.nan)
                codes_all = pd.DataFrame(columns=list(range(max_code_number)), index=index_list, data=np.nan)
                for date in index_list:
                    weights_all.loc[date] = stock_portfolio[stock_portfolio['TradingDay'] == date]. \
                        reset_index(drop=True)['Weight'].T
                    codes_all.loc[date] = stock_portfolio[stock_portfolio['TradingDay'] == date]. \
                        reset_index(drop=True)['SecuCode'].T

                weights_all = weights_all.reset_index().rename(columns={'index': 'date'})
                codes_all = codes_all.reset_index().rename(columns={'index': 'date'})
                min_dates = min_dates + [stock_portfolio['TradingDay'].min()]
        else:
            weights_all = pd.DataFrame()
            codes_all = pd.DataFrame()
            index_list = pd.DataFrame()

        weights_all_funds[j] = weights_all
        codes_all_funds[j] = codes_all
        index_lists[j] = index_list

    return weights_all_funds, codes_all_funds, min_dates, index_lists

def get_portfolio_exposures_and_residuals(codes_all, weights_all, factor_list, tradingdays, index_list,
                                          last_date, index_factor_exposure):
    return pd.DataFrame()
    # portfolio_exposures_all = pd.DataFrame(columns=factor_list + ['TradingDay'], index=range(len(tradingdays)),
    #                                        data=np.nan)
    # portfolio_exposures_all['TradingDay'] = pd.to_datetime(portfolio_exposures_all['TradingDay'])
    # portfolio_residuals_all = pd.DataFrame(columns=['TradingDay', 'residual'], index=range(len(tradingdays)),
    #                                        data=np.nan)
    # portfolio_residuals_all['TradingDay'] = pd.to_datetime(portfolio_residuals_all['TradingDay'])
    # e = 0
    # #        periods_end = index_list[1:].tolist() + [tradingdays.iloc[-1]]
    # periods_end = index_list[1:].tolist() + [last_date]
    # for i in np.arange(len(index_list)):
    #     interval_start = index_list[i]
    #     if i != len(index_list) - 1:
    #         interval_end = periods_end[i] + relativedelta(days=-1)
    #     else:
    #         interval_end = periods_end[i]
    #     tradingday = get_trading_days(interval_start, interval_end)
    #     if not tradingday.empty:
    #         tradingday = tradingday['TradingDay']
    #         codes = codes_all[codes_all['date'] == interval_start].iloc[:, 1:].T.iloc[:, 0].dropna().tolist()
    #         w = weights_all[weights_all['date'] == interval_start].iloc[:, 1:].T.iloc[:, 0].dropna().tolist()
    #         port_stock = pd.DataFrame({'SecuCode': codes, 'weight': w})
    #         port_stock = port_stock.sort_values(by='SecuCode')
    #         codes = port_stock.SecuCode.tolist()
    #         w = port_stock.weight.tolist()
    #         portfolio_stock_expo = get_all_factor_exposure(tradingday, codes, factor_list)
    #         portfolio_stock_resid = get_all_residual(tradingday, codes)
    #         portfolio_stock_expo = pd.merge(portfolio_stock_expo, portfolio_stock_resid,
    #                                         on=['SecuCode', 'TradingDay'],
    #                                         how='left')
    #         dates_list = pd.DataFrame(
    #             {'TradingDay': np.repeat(tradingday, len(codes)), 'SecuCode': codes * len(tradingday)})
    #         portfolio_stock_expo = pd.merge(dates_list, portfolio_stock_expo, on=['SecuCode', 'TradingDay'],
    #                                         how='left')
    #         #            portfolio_stock_expo.loc[portfolio_stock_expo['resid'].isnull(), factor_list + ['resid']] = 0
    #         portfolio_stock_expo = portfolio_stock_expo.fillna(0)
    #         portfolio_exposure_per_period = calculate_factor_exposure(tradingday, portfolio_stock_expo, w,
    #                                                                   factor_list)
    #
    #         portfolio_stock_resid = portfolio_stock_expo[['SecuCode', 'TradingDay', 'residual']]
    #         portfolio_stock_resid = portfolio_stock_resid.sort_values(by=['TradingDay', 'SecuCode'])
    #         portfolio_resid_per_period = calculate_portfolio_residual(portfolio_stock_resid, w)
    #
    #         new_e = e + len(portfolio_exposure_per_period)
    #         portfolio_exposure_per_period.index = range(e, new_e)
    #         portfolio_resid_per_period.index = range(e, new_e)
    #
    #         portfolio_exposures_all.iloc[e: new_e] = portfolio_exposure_per_period
    #         portfolio_residuals_all.iloc[e: new_e] = portfolio_resid_per_period
    #         e = new_e
    #
    #         w_sum = np.array(w).sum()
    #         index_factor_exposure_by_fund = index_factor_exposure.copy()
    #         index_factor_exposure_by_fund.loc[(index_factor_exposure_by_fund['TradingDay'] >= interval_start)
    #                                           & (index_factor_exposure_by_fund[
    #                                                  'TradingDay'] <= interval_end), factor_list + [
    #                                               'residual']] = \
    #         index_factor_exposure_by_fund[factor_list + ['residual']] * w_sum
    #     else:
    #         index_factor_exposure_by_fund = index_factor_exposure.copy()
    #
    # return portfolio_exposures_all, portfolio_residuals_all, index_factor_exposure_by_fund



def calculate_fund_return_decomposition_by_factor(index_code, start_date, end_date, stock_portfolios,
                                             factor_list, factor_ind, style_list, style_chinames, ind_chinames):
    return pd.DataFrame()
#     weights_all_funds, codes_all_funds, min_dates, index_lists = get_codes_and_weights_all_funds(
#                                                                             stock_portfolios, start_date)
#     if len(min_dates) == 0:
#         return pd.DataFrame()
#     min_date = min(min_dates)
#     tradingdays = get_trading_days(start=min_date, end=end_date)
#     if tradingdays.empty:
#         return pd.DataFrame()
#     tradingdays = tradingdays['TradingDay']
#     if tradingdays.iloc[-1] == pd.to_datetime(dt.date.today()):
#         last_factor_model_date = get_last_factor_model_date()
#
#         if last_factor_model_date != tradingdays.iloc[-1]:
#             tradingdays = tradingdays.iloc[:-1]
#
#     if len(tradingdays) > 0:
#         index_factor_exposure = get_index_factor_exposure_and_residual(index_code,
#                                                                        start=tradingdays.iloc[0],
#                                                                        end=tradingdays.iloc[-1],
#                                                                        factor_list=factor_list)
#         if index_factor_exposure.empty:
#             return pd.DataFrame()
#         last_date = index_factor_exposure['TradingDay'].iloc[-1]
#         first_date = index_factor_exposure['TradingDay'].iloc[0]
# #        last_tradingday = get_last_tradingday_before_date(tradingdays.iloc[0])
#         factor_returns = get_factor_returns(start=tradingdays.iloc[0], end=tradingdays.iloc[-1],
#                                             factor_list=factor_list)
#         factor_returns = factor_returns[factor_returns['TradingDay'] >= first_date]
#         factor_returns = factor_returns.reset_index(level=0, drop=True)
#
#         total_return_decompositions = {}
#         active_return_decompositions = {}
#         total_return_decomposition_level2s = {}
#         style_return_decompositions = {}
#         style_total_return_decompositions = {}
#         industry_return_decompositions = {}
#         industry_total_return_decompositions = {}
#
#         for k in np.arange(len(stock_portfolios)):
#             logger.info(k)
#             codes_all = codes_all_funds[k]
#             weights_all = weights_all_funds[k]
#             index_list = index_lists[k]
#             if not codes_all.empty:
#
#                 portfolio_exposures_all, portfolio_residuals_all, \
#                 index_factor_exposure_by_fund = get_portfolio_exposures_and_residuals(codes_all, weights_all,
#                                                     factor_list, tradingdays, index_list,
#                                                     last_date, index_factor_exposure)
#                 portfolio_exposures_all[factor_list] = portfolio_exposures_all[factor_list].astype('float')
#                 portfolio_exposures_all = portfolio_exposures_all.dropna()
#                 portfolio_residuals_all['residual'] = portfolio_residuals_all['residual'].astype('float')
#                 portfolio_factor_exposure = pd.merge(portfolio_exposures_all, portfolio_residuals_all, on='TradingDay',
#                                                      how='left')
#                 portfolio_factor_exposure = portfolio_factor_exposure[portfolio_factor_exposure['TradingDay'] >= first_date]
#
#                 portfolio_factor_exposure = portfolio_factor_exposure.fillna(0)
#                 portfolio_dates = portfolio_factor_exposure['TradingDay'].tolist()
#                 factor_dates = factor_returns['TradingDay'].tolist()
#                 intersection_dates = sorted(list(set(portfolio_dates) & set(factor_dates)))
#                 portfolio_factor_exposure = portfolio_factor_exposure[
#                     portfolio_factor_exposure['TradingDay'].isin(intersection_dates)]
#                 portfolio_factor_exposure = portfolio_factor_exposure.sort_values(by='TradingDay')
#                 portfolio_factor_exposure = portfolio_factor_exposure.reset_index(level=0, drop=True)
#                 factor_returns = factor_returns[factor_returns['TradingDay'].isin(intersection_dates)]
#                 factor_returns = factor_returns.sort_values(by='TradingDay')
#                 factor_returns = factor_returns.reset_index(level=0, drop=True)
#                 index_factor_exposure_by_fund = index_factor_exposure_by_fund[
#                     index_factor_exposure_by_fund['TradingDay'].isin(intersection_dates)]
#                 index_factor_exposure_by_fund = index_factor_exposure_by_fund.sort_values(by='TradingDay')
#                 index_factor_exposure_by_fund = index_factor_exposure_by_fund.reset_index(level=0, drop=True)
#                 portfolio_return_factor_contribution = np.multiply(portfolio_factor_exposure[factor_list],
#                                                                    factor_returns[factor_list])
#
#                 index_return_factor_contribution = np.multiply(index_factor_exposure_by_fund[factor_list], factor_returns[factor_list])
#                 active_return_factor_contribution = portfolio_return_factor_contribution - index_return_factor_contribution
#                 portfolio_return = portfolio_return_factor_contribution.sum(axis=1) + portfolio_factor_exposure['residual']
#                 portfolio_return = pd.DataFrame(portfolio_return)
#                 portfolio_return['EndDate'] = portfolio_factor_exposure['TradingDay']
#                 portfolio_return = portfolio_return.rename(columns={0: 'portfolio_return'})
#                 index_return = index_return_factor_contribution.sum(axis=1) + index_factor_exposure['residual']
#                 index_return = pd.DataFrame(index_return)
#                 index_return['EndDate'] = index_factor_exposure['TradingDay']
#                 index_return = index_return.rename(columns={0: 'index_return'})
#                 return_comparison = pd.merge(portfolio_return, index_return, on='EndDate', how='inner')
#
#                 # total return decomposition
#                 daily_cum_return = return_comparison.copy()
#                 daily_cum_return = daily_cum_return.set_index('EndDate')
#                 daily_cum_return = np.exp(daily_cum_return.cumsum()) - 1
#                 daily_cum_return = daily_cum_return.reset_index()
#                 daily_cum_return['active_return'] = daily_cum_return['portfolio_return'] - daily_cum_return['index_return']
#                 total_return_decomposition = daily_cum_return[['portfolio_return', 'active_return']].iloc[[-1]]
#
#
#                 K = (daily_cum_return['portfolio_return'] - daily_cum_return['index_return']) / \
#                     (np.log(daily_cum_return['portfolio_return'] + 1) - np.log(daily_cum_return['index_return'] + 1))
#                 K2 = daily_cum_return['portfolio_return'] / np.log(daily_cum_return['portfolio_return'] + 1)
#
#                 # active_return_decomposition
#                 active_residual = (K * (portfolio_factor_exposure['residual'] -
#                                        index_factor_exposure_by_fund['residual']).cumsum()).iloc[-1]
#                 country = (K * active_return_factor_contribution['country'].cumsum()).iloc[-1]
#
#                 style = (K * active_return_factor_contribution[style_list].sum(axis=1).cumsum()).iloc[-1]
#                 industry = (K * active_return_factor_contribution[factor_ind].sum(axis=1).cumsum()).iloc[-1]
#                 active_return_decomposition = pd.DataFrame({'style_factor': [style],
#                                                             'industry_factor': [industry],
#                                                             'stock_selection': [active_residual],
#                                                             'country': [country]})
#
#
#                 # total_return_decomposition_level2
#                 total_residual = (K2 * portfolio_factor_exposure['residual'].cumsum()).iloc[-1]
#                 total_country = (K2 * portfolio_return_factor_contribution['country'].cumsum()).iloc[-1]
#                 total_style = (K2 * portfolio_return_factor_contribution[style_list].sum(axis=1).cumsum()).iloc[-1]
#                 total_industry = (K2 * portfolio_return_factor_contribution[factor_ind].sum(axis=1).cumsum()).iloc[-1]
#                 total_return_decomposition_level2 = pd.DataFrame({'style_factor': [total_style],
#                                                                 'industry_factor': [total_industry],
#                                                                 'stock_selection': [total_residual],
#                                                                 'country': [total_country]})
#
#
#                 # style return decomposition
#                 style_return_decomposition = np.multiply(np.matrix(K).T,
#                                                          active_return_factor_contribution[style_list].cumsum())
#                 style_return_decomposition['EndDate'] = daily_cum_return['EndDate']
#                 style_return_decomposition.columns = style_chinames + ['EndDate']
#
#                 # style total return decomposition
#                 style_total_return_decomposition = np.multiply(np.matrix(K2).T,
#                                                                portfolio_return_factor_contribution[style_list].cumsum())
#                 style_total_return_decomposition['EndDate'] = daily_cum_return['EndDate']
#                 style_total_return_decomposition.columns = style_chinames + ['EndDate']
#
#                 # industry return decomposition
#                 industry_return_decomposition = np.multiply(np.matrix(K).T,
#                                                             active_return_factor_contribution[factor_ind].cumsum())
#                 industry_return_decomposition['EndDate'] = daily_cum_return['EndDate']
#                 industry_return_decomposition.columns = ind_chinames + ['EndDate']
#
#                 # industry total return decomposition
#                 industry_total_return_decomposition = np.multiply(np.matrix(K2).T,
#                                                                   portfolio_return_factor_contribution[factor_ind].cumsum())
#                 industry_total_return_decomposition['EndDate'] = daily_cum_return['EndDate']
#                 industry_total_return_decomposition.columns = ind_chinames + ['EndDate']
#
#                 style_return_decomposition = style_return_decomposition.iloc[[-1]]
#                 style_total_return_decomposition = style_total_return_decomposition.iloc[[-1]]
#                 industry_return_decomposition = industry_return_decomposition.iloc[[-1]]
#                 industry_total_return_decomposition = industry_total_return_decomposition.iloc[[-1]]
#
#             else:
#                 total_return_decomposition = pd.DataFrame()
#                 active_return_decomposition = pd.DataFrame()
#                 total_return_decomposition_level2 = pd.DataFrame()
#                 style_return_decomposition = pd.DataFrame()
#                 style_total_return_decomposition = pd.DataFrame()
#                 industry_return_decomposition = pd.DataFrame()
#                 industry_total_return_decomposition = pd.DataFrame()
#
#             total_return_decompositions[int(k)] = total_return_decomposition
#             active_return_decompositions[int(k)] = active_return_decomposition
#             total_return_decomposition_level2s[int(k)] = total_return_decomposition_level2
#             style_return_decompositions[int(k)] = style_return_decomposition
#             style_total_return_decompositions[int(k)] = style_total_return_decomposition
#             industry_return_decompositions[int(k)] = industry_return_decomposition
#             industry_total_return_decompositions[int(k)] = industry_total_return_decomposition
#
#         results = {'total_return_decompositions': total_return_decompositions,
#                    'active_return_decompositions': active_return_decompositions,
#                    'total_return_decomposition_level2s': total_return_decomposition_level2s,
#                    'style_return_decompositions': style_return_decompositions,
#                    'style_total_return_decompositions': style_total_return_decompositions,
#                    'industry_return_decompositions': industry_return_decompositions,
#                    'industry_total_return_decompositions': industry_total_return_decompositions}
#
#         return results


# def stock_funds_return_decomposition_comparison(request_id, type, fund_codes,
#                                          index_code, start_date, end_date):
#     start_date = pd.to_datetime(start_date)
#     end_date = pd.to_datetime(end_date)
#
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                   'residual_vol', 'growth', 'book_to_price', 'leverage',
#                   'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 28)]
#     factor_list = ['country'] + style_list + factor_ind
#
#     style_chinames = ['贝塔', '动量', '规模', '盈利', '波动', '成长', '价值', '杠杆', '流动性', '中盘']
#     ind_chinames = ['银行', '房地产', '医药生物', '公用事业', '综合', '机械设备',
#                     '建筑装饰', '建筑材料', '家用电器', '汽车', '食品饮料', '电子',
#                     '计算机', '交通运输', '轻工制造', '通信', '休闲服务', '传媒',
#                     '农林牧渔', '商业贸易', '化工', '有色金属', '非银金融', '电气设备',
#                     '国防军工', '采掘', '纺织服装', '钢铁']
#
#     stock_portfolios = {}
#     for i in np.arange(len(fund_codes)):
#         fund_code = fund_codes[i]
#         stock_portfolio = get_stock_portfolio_details(fund_code,
#                                                     start_date, end_date)
#         if not stock_portfolio.empty:
#             innercodes_all = stock_portfolio.InnerCode.unique().tolist()
#             secucodes = get_secucodes(innercodes_all)
#             stock_portfolio = pd.merge(stock_portfolio, secucodes, on='InnerCode', how='inner')
#             if not stock_portfolio.empty:
#                 report_dates = pd.to_datetime(stock_portfolio.TradingDay.unique().tolist())
#                 next_dates = get_next_date(report_dates)
#                 stock_portfolio = pd.merge(stock_portfolio, next_dates, on='TradingDay', how='left')
#                 stock_portfolio = stock_portfolio.drop('TradingDay', axis=1)
#                 stock_portfolio = stock_portfolio.rename(columns={'next_date': 'TradingDay'})
#                 stock_portfolios[int(i)] = stock_portfolio
#             else:
#                 stock_portfolios[int(i)] = pd.DataFrame(columns=['InnerCode', 'Weight', 'SecuCode', 'TradingDay'])
#         else:
#             stock_portfolios[int(i)] = pd.DataFrame(columns=['InnerCode', 'Weight', 'SecuCode', 'TradingDay'])
#
#     results = calculate_fund_return_decomposition_by_factor(index_code, start_date, end_date, stock_portfolios,
#                                              factor_list, factor_ind, style_list, style_chinames, ind_chinames)
#
#     return results


def stock_funds_return_decomposition_comparison(request_id, type, fund_codes,
                                         index_code, start_date, end_date, port_type='all'):
    return pd.DataFrame()
    style_list = ['beta', 'momentum', 'size', 'earnings_yield', 'residual_vol',
                  'growth', 'book_to_price', 'leverage', 'liquidity', 'non_linear_size']

    factor_ind = ['ind_' + str(x) for x in range(0, 28)]
    factor_list = ['country'] + style_list + factor_ind

    style_chinames = ['贝塔', '动量', '规模', '盈利', '波动', '成长', '价值', '杠杆', '流动性', '中盘']
    ind_chinames = ['银行', '房地产', '医药生物', '公用事业', '综合', '机械设备',
                    '建筑装饰', '建筑材料', '家用电器', '汽车', '食品饮料', '电子',
                    '计算机', '交通运输', '轻工制造', '通信', '休闲服务', '传媒',
                    '农林牧渔', '商业贸易', '化工', '有色金属', '非银金融', '电气设备',
                    '国防军工', '采掘', '纺织服装', '钢铁']
    funds_factor_exposures = {}
    min_dates = []

    fund_secucodes = get_fund_secucodes(fund_codes)
    if port_type == 'top10':
        for i in np.arange(len(fund_codes)):
            fund_innercode = fund_codes[i]
            fund_secucode = fund_secucodes[fund_secucodes['InnerCode'] == fund_innercode]['SecuCode'].iloc[0]
            fund_factor_exposure = get_fund_key_factor_exposures_by_period(fund_secucode,
                                                                           start_date, end_date)
            if not fund_factor_exposure.empty:
                min_date = fund_factor_exposure['TradingDay'].min()
                min_dates.append(min_date)
            funds_factor_exposures[int(i)] = fund_factor_exposure
    else:
        for i in np.arange(len(fund_codes)):
            fund_innercode = fund_codes[i]
            fund_secucode = fund_secucodes[fund_secucodes['InnerCode'] == fund_innercode]['SecuCode'].iloc[0]
            fund_factor_exposure = get_fund_factor_exposures_by_period(fund_secucode,
                                                                   start_date, end_date)
            if not fund_factor_exposure.empty:
                min_date = fund_factor_exposure['TradingDay'].min()
                min_dates.append(min_date)
            funds_factor_exposures[int(i)] = fund_factor_exposure
    if len(min_dates) == 0:
        return pd.DataFrame()
    min_date = min(min_dates)
    tradingdays = get_trading_days(start=min_date, end=end_date)
    if tradingdays.empty:
        return pd.DataFrame()
    tradingdays = tradingdays['TradingDay']
    if tradingdays.iloc[-1] == pd.to_datetime(dt.date.today()):
        last_factor_model_date = get_last_factor_model_date()

        if last_factor_model_date != tradingdays.iloc[-1]:
            tradingdays = tradingdays.iloc[:-1]

    if len(tradingdays) > 0:
        index_factor_exposures = get_index_factor_exposure_and_residual(index_code,
                                                                       start=tradingdays.iloc[0],
                                                                       end=tradingdays.iloc[-1],
                                                                       factor_list=factor_list)
        if index_factor_exposures.empty:
            return pd.DataFrame()

        last_date = index_factor_exposures['TradingDay'].iloc[-1]
        first_date = index_factor_exposures['TradingDay'].iloc[0]
        #        last_tradingday = get_last_tradingday_before_date(tradingdays.iloc[0])
        factor_returns = get_factor_returns(start=tradingdays.iloc[0], end=tradingdays.iloc[-1],
                                            factor_list=factor_list)
        factor_returns = factor_returns[factor_returns['TradingDay'] >= first_date]
        factor_returns = factor_returns.reset_index(level=0, drop=True)

        total_return_decompositions = {}
        active_return_decompositions = {}
        total_return_decomposition_level2s = {}
        style_return_decompositions = {}
        style_total_return_decompositions = {}
        industry_return_decompositions = {}
        industry_total_return_decompositions = {}

        for k in np.arange(len(funds_factor_exposures)):
            fund_factor_exposure = funds_factor_exposures[int(k)]
            index_factor_exposure = index_factor_exposures.copy()
            if not fund_factor_exposure.empty:

                portfolio_dates = fund_factor_exposure['TradingDay'].tolist()
                factor_dates = factor_returns['TradingDay'].tolist()
                intersection_dates = sorted(list(set(portfolio_dates) & set(factor_dates)))
                fund_factor_exposure = fund_factor_exposure[
                    fund_factor_exposure['TradingDay'].isin(intersection_dates)]
                fund_factor_exposure = fund_factor_exposure.sort_values(by='TradingDay')
                fund_factor_exposure = fund_factor_exposure.reset_index(level=0, drop=True)
                factor_returns = factor_returns[factor_returns['TradingDay'].isin(intersection_dates)]
                factor_returns = factor_returns.sort_values(by='TradingDay')
                factor_returns = factor_returns.reset_index(level=0, drop=True)
                fund_return_factor_contribution = np.multiply(fund_factor_exposure[factor_list],
                                                              factor_returns[factor_list])
                index_factor_exposure = index_factor_exposure[
                    index_factor_exposure['TradingDay'].isin(intersection_dates)]
                index_factor_exposure = index_factor_exposure.sort_values(by='TradingDay')
                index_factor_exposure = index_factor_exposure.reset_index(level=0, drop=True)

                index_factor_exposure[factor_list + ['residual']] = \
                    index_factor_exposure[factor_list + ['residual']].multiply(fund_factor_exposure['country'],
                                                                               axis='index')

                index_return_factor_contribution = np.multiply(index_factor_exposure[factor_list],
                                                               factor_returns[factor_list])
                active_return_factor_contribution = fund_return_factor_contribution - index_return_factor_contribution
                portfolio_return = fund_return_factor_contribution.sum(axis=1) + fund_factor_exposure['residual']
                portfolio_return = pd.DataFrame(portfolio_return)
                portfolio_return['EndDate'] = fund_factor_exposure['TradingDay']
                portfolio_return = portfolio_return.rename(columns={0: 'portfolio_return'})
                index_return = index_return_factor_contribution.sum(axis=1) + index_factor_exposure['residual']
                index_return = pd.DataFrame(index_return)
                index_return['EndDate'] = index_factor_exposure['TradingDay']
                index_return = index_return.rename(columns={0: 'index_return'})

                return_comparison = pd.merge(portfolio_return, index_return, on='EndDate', how='inner')

                # total return decomposition
                daily_cum_return = return_comparison.copy()
                daily_cum_return = daily_cum_return.set_index('EndDate')
                daily_cum_return = np.exp(daily_cum_return.cumsum()) - 1
                daily_cum_return = daily_cum_return.reset_index()
                daily_cum_return['active_return'] = daily_cum_return['portfolio_return'] - daily_cum_return['index_return']
                total_return_decomposition = daily_cum_return[['portfolio_return', 'active_return']].iloc[[-1]]

                K = (daily_cum_return['portfolio_return'] - daily_cum_return['index_return']) / \
                    (np.log(daily_cum_return['portfolio_return'] + 1) - np.log(daily_cum_return['index_return'] + 1))
                K2 = daily_cum_return['portfolio_return'] / np.log(daily_cum_return['portfolio_return'] + 1)

                active_residual = (K * (fund_factor_exposure['residual'] - index_factor_exposure['residual']).cumsum()).iloc[-1]
                country = (K * active_return_factor_contribution['country'].cumsum()).iloc[-1]
                style = (K * active_return_factor_contribution[style_list].sum(axis=1).cumsum()).iloc[-1]
                industry = (K * active_return_factor_contribution[factor_ind].sum(axis=1).cumsum()).iloc[-1]
                active_return_decomposition = pd.DataFrame({'style_factor': [style],
                                                            'industry_factor': [industry],
                                                            'stock_selection': [active_residual],
                                                            'country': [country]})

                total_residual = (K2 * fund_factor_exposure['residual'].cumsum()).iloc[-1]
                total_country = (K2 * fund_return_factor_contribution['country'].cumsum()).iloc[-1]
                total_style = (K2 * fund_return_factor_contribution[style_list].sum(axis=1).cumsum()).iloc[-1]
                total_industry = (K2 * fund_return_factor_contribution[factor_ind].sum(axis=1).cumsum()).iloc[-1]
                total_return_decomposition_level2 = pd.DataFrame({'style_factor': [total_style],
                                                                  'industry_factor': [total_industry],
                                                                  'stock_selection': [total_residual],
                                                                  'country': [total_country]})


                # style return decomposition
                style_return_decomposition = np.multiply(np.matrix(K).T,
                                                         active_return_factor_contribution[style_list].cumsum())
                style_return_decomposition['EndDate'] = daily_cum_return['EndDate']
                style_return_decomposition.columns = style_chinames + ['EndDate']

                # style total return decomposition
                style_total_return_decomposition = np.multiply(np.matrix(K2).T,
                                                               fund_return_factor_contribution[style_list].cumsum())
                style_total_return_decomposition['EndDate'] = daily_cum_return['EndDate']
                style_total_return_decomposition.columns = style_chinames + ['EndDate']

                # industry return decomposition
                industry_return_decomposition = np.multiply(np.matrix(K).T,
                                                            active_return_factor_contribution[factor_ind].cumsum())
                industry_return_decomposition['EndDate'] = daily_cum_return['EndDate']
                industry_return_decomposition.columns = ind_chinames + ['EndDate']

                # industry total return decomposition
                industry_total_return_decomposition = np.multiply(np.matrix(K2).T,
                                                                  fund_return_factor_contribution[factor_ind].cumsum())
                industry_total_return_decomposition['EndDate'] = daily_cum_return['EndDate']
                industry_total_return_decomposition.columns = ind_chinames + ['EndDate']

                style_return_decomposition = style_return_decomposition.iloc[[-1]]
                style_total_return_decomposition = style_total_return_decomposition.iloc[[-1]]
                industry_return_decomposition = industry_return_decomposition.iloc[[-1]]
                industry_total_return_decomposition = industry_total_return_decomposition.iloc[[-1]]
            else:
                total_return_decomposition = pd.DataFrame()
                active_return_decomposition = pd.DataFrame()
                total_return_decomposition_level2 = pd.DataFrame()
                style_return_decomposition = pd.DataFrame()
                style_total_return_decomposition = pd.DataFrame()
                industry_return_decomposition = pd.DataFrame()
                industry_total_return_decomposition = pd.DataFrame()

            total_return_decompositions[int(k)] = total_return_decomposition
            active_return_decompositions[int(k)] = active_return_decomposition
            total_return_decomposition_level2s[int(k)] = total_return_decomposition_level2
            style_return_decompositions[int(k)] = style_return_decomposition
            style_total_return_decompositions[int(k)] = style_total_return_decomposition
            industry_return_decompositions[int(k)] = industry_return_decomposition
            industry_total_return_decompositions[int(k)] = industry_total_return_decomposition

    results = {'total_return_decompositions': total_return_decompositions,
               'active_return_decompositions': active_return_decompositions,
               'total_return_decomposition_level2s': total_return_decomposition_level2s,
               'style_return_decompositions': style_return_decompositions,
               'style_total_return_decompositions': style_total_return_decompositions,
               'industry_return_decompositions': industry_return_decompositions,
               'industry_total_return_decompositions': industry_total_return_decompositions}

    return results



#%%
if __name__ == '__main__':
#    fund_codes = [12415, 113409, 46643, 46146]
#    fund_codes = [6177, 6236]
    fund_codes = [341662, 29579]
    start_date = '2020-01-01'
    end_date = '2020-07-27'
    index_code = '000300'
    request_id = '11111111'
    type = 'stock_funds_return_decomposition_comparison'

    result = stock_funds_return_decomposition_comparison(request_id, type, fund_codes,
                                          index_code, start_date, end_date, port_type='top10')