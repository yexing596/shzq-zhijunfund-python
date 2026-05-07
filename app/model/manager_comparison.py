import pandas as pd
import numpy as np
from app.repository import fund_manager_index as fmi
from app.repository.mfm_interval_return_1 import get_manager_interval_return
from app.repository.mfm_maximum_drawdown_1 import get_manager_maximum_drawdown
from app.model.product_summary import *
from app.model.fund_return_risk import *
from app.repository.MF_FundManagerNew import get_management_period
from app.common.log import logger


def get_manager_comparison_period(request_id, type, manager_codes, manager_types):
    start = pd.to_datetime('1900-01-01')
    end = pd.to_datetime('2200-01-01')
    i = 0
    for j in np.arange(len(manager_codes)):
        manager_code = manager_codes[j]
        manager_type = int(manager_types[j])
        manager_data = fmi.get_index_date_range(manager_code, manager_type)
        manager_data = manager_data.dropna()
        if manager_data.empty:
            continue
        min_date = manager_data['min_date'].min()
        max_date = manager_data['max_date'].max()
        start = max(min_date, start)
        end = min(max_date, end)
        i = i + 1
    if i == 0 or start > end:
        return pd.DataFrame()
    # pre_tradingday = get_pre_tradingday(start, day_num=1)
    # tradingdays = get_trading_days(pre_tradingday, end)
    all_period = ['common_period', start, end]
    # year_start = tradingdays[tradingdays['TradingDay'] <=
    #                          pd.to_datetime(dt.datetime(end.year, 1, 1, 0, 0))]['TradingDay']
    year_start = pd.to_datetime(dt.datetime(end.year, 1, 1, 0, 0))
    # if len(year_start) != 0:
    #     year_start = max(max(year_start), start)
    # else:
    #     year_start = start
    year_start = max(year_start, start)
    this_year = ['year_start', year_start, end]
    # three_month_start = tradingdays[tradingdays['TradingDay'] <=
    #                                 end + relativedelta(months=-3)]['TradingDay']
    # if len(three_month_start) != 0:
    #     three_month_start = max(max(three_month_start), start)
    # else:
    #     three_month_start = start
    three_month_start = max(end + relativedelta(months=-3) + relativedelta(days=1), start)
    three_month = ['three_months', three_month_start, end]
    # six_month_start = tradingdays[tradingdays['TradingDay'] <=
    #                               end + relativedelta(months=-6)]['TradingDay']
    # if len(six_month_start) != 0:
    #     six_month_start = max(max(six_month_start), start)
    # else:
    #     six_month_start = start
    six_month_start = max(end + relativedelta(months=-6) + relativedelta(days=1), start)
    six_month = ['six_months', six_month_start, end]
    # one_year_start = tradingdays[tradingdays['TradingDay'] <=
    #                              end + relativedelta(years=-1)]['TradingDay']
    # if len(one_year_start) != 0:
    #     one_year_start = max(max(one_year_start), start)
    # else:
    #     one_year_start = start
    one_year_start = max(end + relativedelta(years=-1) + relativedelta(days=1), start)
    one_year = ['one_year', one_year_start, end]
    # three_year_start = tradingdays[tradingdays['TradingDay'] <=
    #                                end + relativedelta(years=-3)]['TradingDay']
    # if len(three_year_start) != 0:
    #     three_year_start = max(max(three_year_start), start)
    # else:
    #     three_year_start = start
    three_year_start = max(end + relativedelta(years=-3) + relativedelta(days=1), start)
    three_year = ['three_years', three_year_start, end]
    # five_year_start = tradingdays[tradingdays['TradingDay'] <=
    #                               end + relativedelta(years=-5)]['TradingDay']
    # if len(five_year_start) != 0:
    #     five_year_start = max(max(five_year_start), start)
    # else:
    #     five_year_start = start
    five_year_start = max(end + relativedelta(years=-5) + relativedelta(days=1), start)
    five_year = ['five_years', five_year_start, end]
    comparison_period = pd.DataFrame([all_period, this_year, three_month, six_month, one_year, three_year, five_year],
                               columns=['period_name', 'start_date', 'end_date'])
    comparison_period['start_date'] = comparison_period['start_date'].apply(lambda x: max(x, start))
    comparison_period['start_date'] = comparison_period['start_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    comparison_period['end_date'] = comparison_period['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))

    return comparison_period


def manager_index_comparison(request_id, type, manager_codes, manager_types, index_code, start_date, end_date):
    manager_indexes = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = int(manager_types[i])
        manager_index = fmi.get_manager_index_by_date(manager_code, manager_type, start_date, end_date)
        manager_indexes.append(manager_index)
    if len(manager_indexes) == 0:
        return pd.DataFrame()
    manager_indexes = pd.concat(manager_indexes, ignore_index=True, sort=False)
    # manager_indexes = fmi.get_managers_index(manager_codes, manager_type, start_date, end_date)
    # manager_indexes = manager_indexes.rename(columns={'PersonalCode': 'code',
    #                                                   'manager_index_r': 'index_return',
    #                                                   'TradingDay': 'EndDate'})
    last_tradingday = get_last_tradingday_before_date(start_date)
    index_price = get_index_price_from_daily_quote(index_code, last_tradingday, end_date)
    index_price['code'] = index_code
    index_price['index_return'] = index_price['close'] / index_price['close'].shift(1) - 1
    index_price = index_price.drop('close', axis=1)
    date_list = index_price['EndDate'].tolist()
    manager_indexes = manager_indexes[manager_indexes['EndDate'].isin(date_list)]

    indexes_return = manager_indexes.append(index_price)
    min_date = indexes_return.groupby('code')['EndDate'].min().max()
    indexes_return = indexes_return[indexes_return['EndDate'] >= min_date]

    funds_return_pivot = indexes_return.pivot_table(values='index_return', index='EndDate', columns='code')
    funds_return_pivot = funds_return_pivot.sort_index()

    funds_return_pivot_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[last_tradingday])
    funds_return_pivot = funds_return_pivot_start.append(funds_return_pivot)
    # funds_return_pivot = funds_return_pivot.fillna(0)
    funds_return_pivot = np.log(funds_return_pivot + 1)

    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    funds_cum_return = funds_cum_return_pivot.reset_index().rename(columns={'index': 'EndDate'})
    funds_drawdown = pd.DataFrame(funds_cum_return['EndDate'])
    for i in funds_cum_return_pivot.columns:
        fund_cum_return = funds_cum_return[['EndDate', i]].dropna(subset=[i])
        funds_cum_return = funds_cum_return.rename(columns={i: str(i)})
        funds_drawdown = funds_drawdown.merge(get_dynamic_drawdown(fund_cum_return, 'portfolio'),
                                              on='EndDate', how='left')
        funds_drawdown = funds_drawdown.rename(columns={i: str(i)})

    return {'managers_cum_return': funds_cum_return, 'managers_drawdown': funds_drawdown}


def manager_interval_return_comparison(request_id, type, manager_codes, manager_types):
    managers_interval_returns = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = int(manager_types[i])
        manager_interval_return = get_manager_interval_return(manager_code, manager_type)
        managers_interval_returns.append(manager_interval_return)
    if len(managers_interval_returns) == 0:
        return pd.DataFrame()
    managers_interval_returns = pd.concat(managers_interval_returns, ignore_index=True, sort=False)
    managers_interval_returns = managers_interval_returns.set_index('manager_code').T.\
        reset_index().rename_axis(None, axis=1)
    comparison_period = get_manager_comparison_period(request_id, type, manager_codes, manager_types)
    if comparison_period.empty:
        return pd.DataFrame()
    common_start = comparison_period[comparison_period['period_name']=='common_period']['start_date'].iloc[0]
    common_end = comparison_period[comparison_period['period_name']=='common_period']['end_date'].iloc[0]
    manager_indexes = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = manager_types[i]
        manager_index = fmi.get_manager_index_by_date(manager_code, manager_type, common_start, common_end)
        manager_indexes.append(manager_index)
    manager_indexes = pd.concat(manager_indexes, ignore_index=True, sort=False)
    # manager_indexes = fmi.get_managers_index(manager_codes, common_start, common_end)
    # manager_indexes = manager_indexes.rename(columns={'PersonalCode': 'code',
    #                                                   'manager_index_r': 'index_return',
    #                                                   'TradingDay': 'EndDate'})
    min_date = manager_indexes.groupby('code')['EndDate'].min().min()
    manager_indexes = manager_indexes[manager_indexes['EndDate'] >= min_date]
    if manager_indexes.empty:
        return pd.DataFrame()
    funds_return_pivot = manager_indexes.pivot_table(values='index_return', index='EndDate', columns='code')
    funds_return_pivot = funds_return_pivot.sort_index()

    # funds_return_pivot_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[min_date])
    # funds_return_pivot = funds_return_pivot_start.append(funds_return_pivot)
    funds_return_pivot = funds_return_pivot.fillna(0)
    funds_return_pivot = np.log(funds_return_pivot + 1)

    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    common_period_return = funds_cum_return_pivot.iloc[[-1]].reset_index(level=0, drop=True)
    common_period_return['index'] = 'interval_return_common'

    managers_interval_returns = managers_interval_returns.append(common_period_return)
    managers_interval_returns = managers_interval_returns.reset_index(level=0, drop=True)
    if not managers_interval_returns.empty:
        columns = set(managers_interval_returns.columns) - set(['index'])
        for i in columns:
            managers_interval_returns = managers_interval_returns.rename(columns={i: str(i)})

    return managers_interval_returns


def manager_maximum_drawdown_comparison(request_id, type, manager_codes, manager_types):
    managers_maximum_drawdown = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = int(manager_types[i])
        manager_maximum_drawdown = get_manager_maximum_drawdown(manager_code, manager_type)
        managers_maximum_drawdown.append(manager_maximum_drawdown)
    if len(managers_maximum_drawdown) == 0:
        return pd.DataFrame()
    managers_maximum_drawdown = pd.concat(managers_maximum_drawdown, ignore_index=True, sort=False)
    # managers_maximum_drawdown = get_managers_maximum_drawdown(manager_codes)
    managers_maximum_drawdown = managers_maximum_drawdown.set_index('manager_code').T. \
        reset_index().rename_axis(None, axis=1)
    comparison_period = get_manager_comparison_period(request_id, type, manager_codes, manager_types)
    if comparison_period.empty:
        return pd.DataFrame()
    common_start = comparison_period[comparison_period['period_name'] == 'common_period']['start_date'].iloc[0]
    common_end = comparison_period[comparison_period['period_name'] == 'common_period']['end_date'].iloc[0]
    manager_indexes = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = manager_types[i]
        manager_index = fmi.get_manager_index_by_date(manager_code, manager_type, common_start, common_end)
        manager_indexes.append(manager_index)
    manager_indexes = pd.concat(manager_indexes, ignore_index=True, sort=False)
    # manager_indexes = fmi.get_managers_index(manager_codes, common_start, common_end)
    # manager_indexes = manager_indexes.rename(columns={'PersonalCode': 'code',
    #                                                   'manager_index_r': 'index_return',
    #                                                   'TradingDay': 'EndDate'})
    min_date = manager_indexes.groupby('code')['EndDate'].min().min()
    manager_indexes = manager_indexes[manager_indexes['EndDate'] >= min_date]
    last_tradingday = get_last_tradingday_before_date(min_date)
    funds_return_pivot = manager_indexes.pivot_table(values='index_return', index='EndDate', columns='code')
    funds_return_pivot = funds_return_pivot.sort_index()

    funds_return_pivot_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[last_tradingday])
    funds_return_pivot = funds_return_pivot_start.append(funds_return_pivot)
    funds_return_pivot = funds_return_pivot.fillna(0)
    funds_return_pivot = np.log(funds_return_pivot + 1)
    funds_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    # funds_return_pivot = np.log(funds_return_pivot + 1)
    funds_return_pivot = funds_return_pivot.reset_index()
    funds_return_pivot = funds_return_pivot.rename(columns={'index': 'EndDate'})
    funds_interval_drawdown = get_dynamic_drawdown(funds_return_pivot, asset_type='portfolio')
    funds_interval_mdd = pd.DataFrame(funds_interval_drawdown.set_index('EndDate').min()).T
    funds_interval_mdd['index'] = ['maximum_drawdown_common']
    managers_maximum_drawdown = managers_maximum_drawdown.append(funds_interval_mdd)
    managers_maximum_drawdown = managers_maximum_drawdown.reset_index(level=0, drop=True)
    if not managers_maximum_drawdown.empty:
        columns = set(managers_maximum_drawdown.columns) - set(['index'])
        for i in columns:
            managers_maximum_drawdown = managers_maximum_drawdown.rename(columns={i: str(i)})

    return managers_maximum_drawdown


def get_manager_vol(personal_code, manager_type, start, end):
    try:
        manager_type = int(manager_type)
        query = """select manager_code code, end_date EndDate, volatility_12/SQRT(250) volatility_12 
        from mfm_volatility 
        where manager_code = %s 
        and manager_type = %s 
        and end_date >= '%s' 
        and end_date <= '%s'
        order by end_date
        """ % (personal_code, manager_type, start, end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


#20240807 改收益波动走势为近1年波动率走势
def get_manager_var_comparison(request_id, type, manager_codes, manager_types, start_date, end_date):

    j = 0
    con_vols = pd.DataFrame()
    manager_indexes = list()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_type = int(manager_types[i])
        manager_index = get_manager_vol(manager_code, manager_type, '1990-01-01', end_date)
        manager_indexes.append(manager_index)
    if len(manager_indexes) == 0:
        return pd.DataFrame()
    manager_indexes = pd.concat(manager_indexes, ignore_index=True, sort=False)
    manager_codes = manager_indexes['code'].unique().tolist()
    manager_indexes = manager_indexes.pivot_table(values='volatility_12', index='EndDate', columns='code').\
        reset_index().rename_axis(None, axis=1)

    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        manager_vol = manager_indexes[['EndDate', manager_code]]
        manager_vol = manager_vol[manager_vol['EndDate'] <= end_date].dropna()

        if len(manager_vol) >= 20:

            # fund_con_vol = fit_ewma(x=np.log(manager_vol[manager_code]+1), decay_factor=0.94)
            fund_con_vol = pd.DataFrame({'EndDate': manager_vol['EndDate'],
                                         manager_code: manager_vol[manager_code]})
            fund_con_vol = fund_con_vol.reset_index(level=0, drop=True)
            if j == 0:
                con_vols = fund_con_vol
            else:
                con_vols = pd.merge(con_vols, fund_con_vol, on='EndDate', how='outer')
            j += 1

            min_date = con_vols['EndDate'].min()
            con_vols = con_vols[(con_vols['EndDate'] >= max(min_date, pd.to_datetime(start_date)))
                                & (con_vols['EndDate'] <= end_date)]
            con_vols = con_vols.sort_values(by='EndDate')
    if not con_vols.empty:
        columns = set(con_vols.columns) - set(['EndDate'])
        for i in columns:
            con_vols = con_vols.rename(columns={i: str(i)})

    return con_vols


if __name__ == '__main__':
    request_id = '11111111111111'
    type = 'get_manager_comparison_period'
    manager_codes = [101001096, 101001185]
    manager_types = [104, 101]
    start_date = '2016-11-03'
    end_date = '2023-09-28'
    index_code = '000300'
    # manager_codes = [101001185, 101016124]
    # manager_types = [101, 100]
    # df = manager_index_comparison(request_id, type, manager_codes, manager_types, index_code, start_date, end_date)
    # df = manager_maximum_drawdown_comparison(request_id, type, manager_codes, manager_types)
    # df = manager_index_comparison(request_id, type, manager_codes, manager_types, index_code, start_date, end_date)
    # df = manager_maximum_drawdown_comparison(request_id, type, manager_codes, manager_types)
    # df = manager_index_comparison(request_id, type, manager_codes, manager_types, index_code, start_date, end_date)
    # df = get_manager_comparison_period(request_id, type, manager_codes, manager_types)
    df = get_manager_var_comparison(request_id, type, manager_codes, manager_types, start_date, end_date)
    logger.info(df)
    # period = manager_index_comparison(request_id, type, manager_codes, manager_types, index_code, start_date, end_date)
    # comparison_period = manager_index_comparison(request_id, type, manager_codes, index_code, start_date, end_date)