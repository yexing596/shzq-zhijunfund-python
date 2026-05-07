import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
import datetime as dt

from app.model.optimization import get_fund_returns
from app.model.assets_analysis import get_portfolio_return
from app.model.fund_return_risk import *
from app.repository.QT_TradingDayNew import *
from app.repository.fund_group import *
from app.repository.fund_group_item import *

from app.utils import *
from app.common.log import logger

def user_portfolio_indicators_calculator(request_id, type):

    portfolios_all = get_all_portfolios()
    if portfolios_all.empty:
        return {'if_success': 'no portfolio found'}
    port_id_all = portfolios_all['sub_id'].tolist()
    port_weights = get_portfolio_weight(port_id_all)
    codes_all = port_weights['secuCode'].unique().tolist()
    end = dt.date.today()
    start_36 = end + relativedelta(years=-3)
    fund_returns = get_fund_returns(codes_all, start_36, end)

    # periods = get_period_intervals()
    start_list = ['_day', '_week', '_1', '_3', '_6', '_thisyear',
                  '_12', '_24', '_36']
    indicator_list = ['interval_return', 'annual_return', 'annual_volatility', 'maximum_drawdown', 'sharpe']
    column_list = ['end_date', 'interval_return_day', 'interval_return_week', 'interval_return_1',
                   'interval_return_3', 'interval_return_6', 'interval_return_thisyear', 'interval_return_12',
                   'interval_return_24', 'interval_return_36', 'annual_return_12', 'annual_return_24',
                   'annual_return_36', 'annual_volatility_12', 'annual_volatility_24', 'annual_volatility_36',
                   'maximum_drawdown_12', 'maximum_drawdown_24', 'maximum_drawdown_36',
                   'sharpe_12', 'sharpe_24', 'sharpe_36']
    portfolio_indicators = list()
    # 循环每个子组合的id进行指标计算
    for i in np.arange(len(port_id_all)):
        port_id = port_id_all[i]
        codes = port_weights[port_weights['group_id'] == port_id]['secuCode'].tolist()
        w_list = [port_weights[port_weights['group_id'] == port_id]['weight'].tolist()]
        fund_return_by_id = fund_returns[['TradingDay'] + codes]

        funds_return_melt = pd.melt(fund_return_by_id, id_vars='TradingDay',
                                    value_name='log_return', var_name='SecuCode')
        funds_return_melt = funds_return_melt.dropna()
        fund_return_by_id = fund_return_by_id.dropna(subset=codes, how='all')
        # 循环每个时间区间进行指标计算
        for j in np.arange(len(start_list)):
            start_name = start_list[j]
            start = funds_return_melt.groupby('SecuCode')['TradingDay'].min().max()  # 获取基金收益的最大起始日期
            end = funds_return_melt.groupby('SecuCode')['TradingDay'].max().min()
            periods = get_period_intervals(end)
            start_date = periods[start_name]  # 获取时间区间的起始日期
            if j == 0:
                indicator_by_date = pd.DataFrame({'end_date': [end]})
            if start in [np.nan]:
                continue
            start = max(start, start_date)  # 得到实际指标计算的起始日期

            funds_return_pivot = fund_return_by_id[(fund_return_by_id.TradingDay >= start)
                                                    & (fund_return_by_id.TradingDay <= end)]  # 时间区间内的基金收益

            funds_return_pivot = funds_return_pivot.fillna(0)
            funds_return_pivot = funds_return_pivot.set_index('TradingDay')

            portfolio_return = get_portfolio_return(funds_return_pivot, w_list)
            portfolio_return = np.log(portfolio_return + 1)
            portfolio_return = portfolio_return.reset_index()
            portfolio_return = portfolio_return.rename(columns={'TradingDay': 'EndDate'})  # 计算得到区间内的组合日收益
            if portfolio_return.empty:
                continue
            # 循环每个指标计算指标数值
            for indicator in indicator_list:
                if indicator == 'interval_return':  # 区间收益率
                    interval_return = np.exp(np.cumsum(portfolio_return['portfolio_0'])) - 1
                    if len(interval_return) > 0:
                        indicator_value = interval_return.iloc[-1]
                    else:
                        indicator_value = np.nan
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'annual_return' and start_name in ['_12', '_24', '_36']:  # 年化收益率
                    interval_return = np.exp(np.cumsum(portfolio_return['portfolio_0'])) - 1
                    if len(interval_return) > 0:
                        interval_return = interval_return.iloc[-1]
                        day_num = (portfolio_return['EndDate'].iloc[-1] - portfolio_return['EndDate'].iloc[0]).days
                        if day_num != 0:
                            indicator_value = (1 + interval_return) ** (1 / (day_num / 365)) - 1
                        else:
                            indicator_value = np.nan
                    else:
                        indicator_value = np.nan
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'annual_volatility' and start_name in ['_12', '_24', '_36']:  # 年化波动率
                    indicator_value = calculate_annualized_volatility(portfolio_return['portfolio_0'], 'daily')
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'maximum_drawdown' and start_name in ['_12', '_24', '_36']:   # 最大回撤
                    indicator_value = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_return['portfolio_0']]))
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'sharpe' and start_name in ['_12', '_24', '_36']:  # 夏普比率
                    indicator_value = calculate_sharpe_ratio(portfolio_return['portfolio_0'], 'daily')
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value

        # 补全无数据的列，值填为nan
        df_column_list = indicator_by_date.columns.tolist()
        columns_diff = np.setdiff1d(column_list, df_column_list)
        if len(columns_diff) > 0:
            for ind in columns_diff:
                indicator_by_date[ind] = np.nan
        indicator_by_date['sub_id'] = port_id
        portfolio_indicators.append(indicator_by_date)

    portfolio_indicators = pd.concat(portfolio_indicators, ignore_index=True, sort=False)
    portfolio_indicators = pd.merge(portfolio_indicators, portfolios_all, on='sub_id', how='left')

    DbHandleUtil.save('user_portfolio_indicators', portfolio_indicators, 'zhijunfund')

    return {'if_success': 'success'}


def get_period_intervals(end):
    # end = dt.date.today()
    # start_day = get_second_last_tradingday(end)
    start_week = pd.to_datetime(end + relativedelta(weeks=-1) + relativedelta(days=1))
    start_1 = pd.to_datetime(end + relativedelta(months=-1) + relativedelta(days=1))
    start_3 = pd.to_datetime(end + relativedelta(months=-3) + relativedelta(days=1))
    start_6 = pd.to_datetime(end + relativedelta(months=-6) + relativedelta(days=1))
    start_thisyear = pd.to_datetime(dt.datetime(end.year, 1, 1, 0, 0))
    start_12 = pd.to_datetime(end + relativedelta(years=-1) + relativedelta(days=1))
    start_24 = pd.to_datetime(end + relativedelta(years=-2) + relativedelta(days=1))
    start_36 = pd.to_datetime(end + relativedelta(years=-3) + relativedelta(days=1))

    periods = {'_day': end,
               '_week': start_week,
               '_1': start_1,
               '_3': start_3,
               '_6': start_6,
               '_thisyear': start_thisyear,
               '_12': start_12,
               '_24': start_24,
               '_36': start_36}

    return periods


def specific_portfolio_indicators_calculator(request_id, type, port_id):
    # portfolios_all = get_all_portfolios()
    portfolios = get_portfolio_id(port_id)
    if portfolios.empty:
        return {'if_success': 'no portfolio found'}

    port_id_all = portfolios['sub_id'].tolist()
    port_weights = get_portfolio_weight(port_id_all)
    codes_all = port_weights['secuCode'].unique().tolist()
    end = dt.date.today()
    start_36 = end + relativedelta(months=-37)
    fund_returns = get_fund_returns(codes_all, start_36, end)


    start_list = ['_day', '_week', '_1', '_3', '_6', '_thisyear',
                  '_12', '_24', '_36']
    indicator_list = ['interval_return', 'annual_return', 'annual_volatility', 'maximum_drawdown', 'sharpe']
    column_list = ['end_date', 'interval_return_day', 'interval_return_week', 'interval_return_1',
                   'interval_return_3', 'interval_return_6', 'interval_return_thisyear', 'interval_return_12',
                   'interval_return_24', 'interval_return_36', 'annual_return_12', 'annual_return_24',
                   'annual_return_36', 'annual_volatility_12', 'annual_volatility_24', 'annual_volatility_36',
                   'maximum_drawdown_12', 'maximum_drawdown_24', 'maximum_drawdown_36',
                   'sharpe_12', 'sharpe_24', 'sharpe_36']
    portfolio_indicators = list()
    # 循环每个子组合的id进行指标计算
    for i in np.arange(len(port_id_all)):
        port_id = port_id_all[i]
        codes = port_weights[port_weights['group_id'] == port_id]['secuCode'].tolist()
        w_list = [port_weights[port_weights['group_id'] == port_id]['weight'].tolist()]
        fund_return_by_id = fund_returns[['TradingDay'] + codes]

        funds_return_melt = pd.melt(fund_return_by_id, id_vars='TradingDay',
                                    value_name='log_return', var_name='SecuCode')
        funds_return_melt = funds_return_melt.dropna()
        fund_return_by_id = fund_return_by_id.dropna(subset=codes, how='all')
        # 循环每个时间区间进行指标计算
        for j in np.arange(len(start_list)):
            start_name = start_list[j]
            start = funds_return_melt.groupby('SecuCode')['TradingDay'].min().max()  # 获取基金收益的最大起始日期
            end = funds_return_melt.groupby('SecuCode')['TradingDay'].max().min()
            periods = get_period_intervals(end)
            start_date = periods[start_name]  # 获取时间区间的起始日期
            if j == 0:
                indicator_by_date = pd.DataFrame({'end_date': [end]})
            if start in [np.nan]:
                continue
            start = max(start, start_date)  # 得到实际指标计算的起始日期

            funds_return_pivot = fund_return_by_id[(fund_return_by_id.TradingDay >= start)
                                                   & (fund_return_by_id.TradingDay <= end)]  # 时间区间内的基金收益

            funds_return_pivot = funds_return_pivot.fillna(0)
            funds_return_pivot = funds_return_pivot.set_index('TradingDay')

            portfolio_return = get_portfolio_return(funds_return_pivot, w_list)
            portfolio_return = np.log(portfolio_return + 1)
            portfolio_return = portfolio_return.reset_index()
            portfolio_return = portfolio_return.rename(columns={'TradingDay': 'EndDate'})  # 计算得到区间内的组合日收益
            if portfolio_return.empty:
                continue
            # 循环每个指标计算指标数值
            for indicator in indicator_list:
                if indicator == 'interval_return':  # 区间收益率
                    interval_return = np.exp(np.cumsum(portfolio_return['portfolio_0'])) - 1
                    if len(interval_return) > 0:
                        indicator_value = interval_return.iloc[-1]
                    else:
                        indicator_value = np.nan
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'annual_return' and start_name in ['_12', '_24', '_36']:  # 年化收益率
                    interval_return = np.exp(np.cumsum(portfolio_return['portfolio_0'])) - 1
                    if len(interval_return) > 0:
                        interval_return = interval_return.iloc[-1]
                        day_num = (portfolio_return['EndDate'].iloc[-1] - portfolio_return['EndDate'].iloc[0]).days
                        if day_num != 0:
                            indicator_value = (1 + interval_return) ** (1 / (day_num / 365)) - 1
                        else:
                            indicator_value = np.nan
                    else:
                        indicator_value = np.nan
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'annual_volatility' and start_name in ['_12', '_24', '_36']:  # 年化波动率
                    indicator_value = calculate_annualized_volatility(portfolio_return['portfolio_0'], 'daily')
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'maximum_drawdown' and start_name in ['_12', '_24', '_36']:  # 最大回撤
                    indicator_value = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_return['portfolio_0']]))
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value
                elif indicator == 'sharpe' and start_name in ['_12', '_24', '_36']:  # 夏普比率
                    indicator_value = (calculate_annualized_volatility(portfolio_return['portfolio_0'], 'daily') - 0.03)/ \
                                    calculate_annualized_volatility(portfolio_return['portfolio_0'], 'daily')
                    column = indicator + start_name
                    indicator_by_date[column] = indicator_value

        # 补全无数据的列，值填为nan
        df_column_list = indicator_by_date.columns.tolist()
        columns_diff = np.setdiff1d(column_list, df_column_list)
        if len(columns_diff) > 0:
            for ind in columns_diff:
                indicator_by_date[ind] = np.nan
        indicator_by_date['sub_id'] = port_id
        portfolio_indicators.append(indicator_by_date)

    portfolio_indicators = pd.concat(portfolio_indicators, ignore_index=True, sort=False)
    portfolio_indicators = pd.merge(portfolio_indicators, portfolios, on='sub_id', how='left')

    DbHandleUtil.save('user_portfolio_indicators', portfolio_indicators, 'zhijunfund')
    return {'if_success': 'success'}



if __name__ == '__main__':
    request_id = '11111111'
    type = 'user_portfolio_indicators_calculator'
    a = specific_portfolio_indicators_calculator(request_id, type, port_id=626)


