#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import scipy.stats as sts
from arch.univariate import ZeroMean, EWMAVariance

from app.model.basic_func import get_index_return
from app.model.fund_ret_calculator_priv import get_index_weekly_returns, calculate_funds_nv_miss_rate
from app.model.indicator_calculator import calculate_annualized_volatility, calculate_volatility
from app.repository.fund_information_priv import get_funds_priv_info, get_priv_funds_weekly_return, \
    get_fund_class_index_return
from app.utils import *
from app.common.log import logger
import datetime as dt
from dateutil.relativedelta import relativedelta
import statsmodels.api as sm
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from functools import reduce
import datetime
from datetime import datetime
from app.repository.QT_TradingDayNew import get_trading_days, get_last_tradingday_before_date
from app.repository.index_indicators import get_index_indicator_by_date
from app.repository.index_daily_quote import get_index_close_price, get_index_price_from_daily_quote


#from app.model.product_summary import get_index_price_from_daily_quote, get_index_return,get_benchmark_return


def get_fund_period_risk_priv(request_id, type, fund_innercode, end_date, source):
    end_date = pd.to_datetime(end_date)

    #if fund_type.empty:
    #    return pd.DataFrame()
    fund_info=get_funds_priv_info(fund_innercode, source)
    fund_start_date = fund_info['foundation_date'].iloc[0]
    df = get_priv_funds_weekly_return([fund_innercode],None, end_date)
    df = df[(df['date'] >= fund_start_date) & (df['date'] <= end_date)]
    if df.empty:
        return {}
    nv_start_date = df['date'].iloc[0]

    start_date = max(nv_start_date, fund_start_date) + relativedelta(days=1)
    end_date = df['date'].iloc[-1]


    year_start = max(pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
    ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
    fund_periods = pd.DataFrame({
            'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                            'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
            'start_date': [start_date, year_start, one_month, three_month, six_month,
                           one_year, three_years, five_years, seven_years, ten_years],
            'end_date': [end_date] * 10})
    periods = {'fund_period': fund_periods,
               'change_dates': []}

    return periods
def get_fund_maximum_drawdown_by_date(innercode, end_date, category=1):
    query = """
    SELECT innercode , end_date EndDate, 
    maximum_drawdown_thisyear, maximum_drawdown_1, maximum_drawdown_3,    
    maximum_drawdown_6, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60, maximum_drawdown_all,
    maximum_drawdown_week, maximum_drawdown_120,  maximum_drawdown_84,rank_week, rank_120, rank_84, 
    rank_thisyear, rank_1, rank_3, rank_6, rank_12, rank_36, rank_all_num_week,
    rank_60, rank_all_num_thisyear, rank_all_num_1, rank_all_num_120, rank_all_num_84,
    rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_36, rank_all_num_60, fund_type
    FROM pf_maximum_drawdown
    where innercode = {innercode}
    and category = {category}
    and end_date <= '{end_date}'
    order by end_date desc 
    limit 1
    """ .format(innercode=innercode, end_date=end_date, category=category)
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data

def get_index_max_down_period_all(index_code, start_date, end_date):
    indx_data = get_index_close_price(index_code, start_date, end_date).dropna(axis=0, how='any')
    indx_data['log_return'] = np.log(indx_data['close'] / indx_data['close'].shift(1))
    index_price = indx_data['log_return']
    index_return = index_price.dropna()
    indx_maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), index_return]))
    return indx_maximum_drawdown

def calculate_maximum_drawdown(asset_return):
    if not asset_return.empty:
        # asset_return = asset_return.set_index('EndDate')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = underwater.min()
    else:
        mdd = np.nan
    return mdd
def get_indicator_mean_by_date(fund_type, indicator, end_date ,category=1, source=3):
    try:
        query = """
        select fund_type, %s, period
        from pf_indicator_mean
        where fund_type = '%s'
        and end_date = '%s'
        and category = '%s'
        and source = %s
        """ % (indicator, fund_type, end_date,category,source)
        df = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return df
    finally:
        pass

def get_last_nv_date_by_date(innercode, end_date):
    try:
        query = """
        select date
        from pf_weekly_ret
        where innercode = '%s'
        and date <= '%s'
        order by date desc 
        limit 1
        """ % (innercode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_first_nv_date_by_date(innercode, end_date):
    try:
        query = """
        select date
        from pf_weekly_ret 
        where innercode = '%s'
        and date <= '%s'
        order by date  
        limit 1
        """ % (innercode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass

def get_period_complex_return(fund_innercode, start_date, end_date):

    query = """
            SELECT date EndDate, weekly_return_log as complex_log_return
            FROM pf_weekly_ret
            WHERE innercode = '%s'
            and date >= '%s' and date <= '%s'
            and complexnv is not null
            order by date asc
            """ % (fund_innercode, start_date, end_date)
    fund_return_all = pd.read_sql(query, DbUtil.get_conn('priv_fund'))

    return fund_return_all

def get_week_miss_rate(innercode,start_date,end_date):

    query = """
            SELECT innercode , end_date, week_miss_rate_12 as week_miss_rate
            FROM pf_week_miss_rate
            WHERE innercode = '%s' and category =1
            and end_date <= '%s'
            order by end_date desc
            limit 1
            """ % (innercode, end_date)
    res = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    if len(res)>0:
        week_miss_rate = res['week_miss_rate'].iloc[0]
        week_miss_rate_end_date = res['end_date'].iloc[0].strftime('%Y-%m-%d %H:%M:%S')
    else:
        week_miss_rate_res = calculate_funds_nv_miss_rate("request_id", "type", [innercode], endIsNow=False, end=end_date, start=start_date,period=1)
        if len(week_miss_rate_res)>0:
            week_miss_rate = week_miss_rate_res['week_miss_rate'].iloc[0]
            week_miss_rate_end_date = week_miss_rate_res['end_date'].iloc[0].strftime('%Y-%m-%d %H:%M:%S')
        else:
            week_miss_rate = None
            week_miss_rate_end_date = None
    return week_miss_rate,week_miss_rate_end_date


def get_dynamic_drawdown_new(assets_return):
    asset_return = assets_return.copy()
    return_list = list(asset_return.columns[~np.isin(asset_return.columns, ['EndDate'])])
    drawdown_list = return_list
    gr = asset_return[['EndDate'] + return_list]
    gr = gr.set_index('EndDate')
    gr = gr.fillna(0)
    running_max = np.maximum.accumulate(gr.cumsum())
    underwater = gr.cumsum() - running_max
    underwater = np.exp(underwater) - 1
    underwater = underwater.reset_index()
    underwater = underwater.rename(columns=dict(zip(return_list, drawdown_list)))
    return underwater

def get_rolling_mdd(asset_return):
    start = asset_return['EndDate'].min()
    start = start + relativedelta(days=-1)
    if asset_return['fund'].isna().all():
        interval_mdd = pd.Series({'fund': np.nan})
        # asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
        all_interval_drawdown = get_dynamic_drawdown_new(asset_return)
        all_interval_mdd = all_interval_drawdown[['index', 'class', 'class_v']].min()
        all_interval_mdd = interval_mdd.append(all_interval_mdd)
    else:
        start_df = pd.DataFrame({'EndDate': [start], 'index': [0], 'class': [0], 'class_v': [0], 'fund': [0]})
        asset_return = asset_return.append(start_df)
        asset_return = asset_return.sort_values(by='EndDate')
        # asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
        all_interval_drawdown = get_dynamic_drawdown_new(asset_return)
        all_interval_mdd = all_interval_drawdown[['fund', 'index', 'class', 'class_v']].min()
    return all_interval_mdd

def get_fund_and_index_interval_maximum_drawdown_priv(request_id, type, fund_innercode, index_code, end_date, source=3):
    fund_periods = get_fund_period_risk_priv(request_id, type, fund_innercode, end_date, source)
    if len(fund_periods) == 0:
        return pd.DataFrame()
    fund_periods = fund_periods['fund_period']
    start = fund_periods[fund_periods['period_name'] == 'since_founded']['start_date'].iloc[0]
    end = fund_periods[fund_periods['period_name'] == 'since_founded']['end_date'].iloc[0]
    start = get_last_tradingday_before_date(start)

    column_dict = {'thisyear': 'year_start', '1': 'one_month', '3': 'three_months', '6': 'six_months',
                   '12': 'one_year', '36': 'three_years', '84': 'seven_years', '120': 'ten_years', 'week': 'week',
                   'all': 'since_founded', '60': 'five_years'}
    index_dict = {'0': 'year_start', '1': 'one_month', '3': 'three_months', '6': 'six_months',
                  '12': 'one_year', '36': 'three_years', '84': 'seven_years', '120': 'ten_years', '0p25': 'week',
                  'all': 'since_founded',
                  '60': 'five_years'}
    column_dict2 = {'maximum_drawdown_thisyear': 'year_start',
                    'maximum_drawdown_1': 'one_month', 'maximum_drawdown_3': 'three_months',
                    'maximum_drawdown_6': 'six_months', 'maximum_drawdown_12': 'one_year',
                    'maximum_drawdown_36': 'three_years', 'maximum_drawdown_60': 'five_years',
                    'maximum_drawdown_week': 'week', 'maximum_drawdown_84': 'seven_years',
                    'maximum_drawdown_120': 'ten_years',
                    'maximum_drawdown_all': 'since_founded'}
    indicator_columns = ['maximum_drawdown_thisyear', 'maximum_drawdown_1', 'maximum_drawdown_3', 'maximum_drawdown_6',
                         'maximum_drawdown_12', 'maximum_drawdown_week', 'maximum_drawdown_84', 'maximum_drawdown_120',
                         'maximum_drawdown_36', 'maximum_drawdown_60', 'maximum_drawdown_all']
    fund_rev_all = get_fund_maximum_drawdown_by_date(fund_innercode, end_date)
    fund_rev_all['innercode'] = fund_rev_all['innercode'].astype('int')
    if fund_rev_all.empty:
        return pd.DataFrame()
    fund_type = fund_rev_all['fund_type'].iloc[0]
    date = fund_rev_all['EndDate'].iloc[0]
    # 指数回撤
    index_drawdowns = get_index_indicator_by_date(index_code=index_code, indicator='maximum_drawdown', end_date=date)
    index_drawdowns = index_drawdowns[~index_drawdowns['period'].isin(['24'])]
    index_drawdowns['intervals'] = index_drawdowns.period.map(index_dict)
    index_drawdowns = index_drawdowns.rename(columns={'maximum_drawdown': 'index_interval_mdds'})
    index_drawdowns = index_drawdowns[['intervals', 'index_interval_mdds']]
    index_drawdowns['since_founded'] = get_index_max_down_period_all(index_code, '2000-01-01', end_date)
    index_drawdowns['index_interval_mdds'] = index_drawdowns['index_interval_mdds']
    # index_price = get_index_price_from_daily_quote(index_code, start, end)
    # index_return = get_index_return(index_price)
    # index_return = index_return.rename(columns={'log_return': 'index_return'})
    # maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), index_return['index_return']]))
    # index_mdd_all = pd.DataFrame({'intervals': ['since_founded'], 'index_interval_mdds': [maximum_drawdown]})
    # index_drawdowns = index_drawdowns.append(index_mdd_all)
    index_drawdowns = index_drawdowns.reset_index(level=0, drop=True)
    # 同类平均，基于策略分类，默认
    if source == 2:
        source = 3
    fund_drawdown_avg = get_indicator_mean_by_date(fund_type=fund_type, indicator='maximum_drawdown', end_date=date,source=source)
    fund_drawdown_avg = fund_drawdown_avg[~fund_drawdown_avg['period'].isin(['24'])]
    fund_drawdown_avg['intervals'] = fund_drawdown_avg.period.map(column_dict)
    fund_drawdown_avg = fund_drawdown_avg.rename(columns={'maximum_drawdown': 'class_interval_mdds'})
    fund_drawdown_avg = fund_drawdown_avg[['intervals', 'class_interval_mdds']]
    fund_drawdown_avg['class_interval_mdds'] = -fund_drawdown_avg['class_interval_mdds']
    # 同类平均,基于波动率
    fund_type_v = get_fund_type_by_date([fund_innercode], end_date,2,source)
    if len(fund_type_v) > 0:
        fund_type_v = fund_type_v['class_type'].iloc[0]
        if source == 2:
            source = 3
        fund_drawdown_avg_v = get_indicator_mean_by_date(fund_type=fund_type_v, indicator='maximum_drawdown', end_date=date, category = 2,source=source)
        fund_drawdown_avg_v = fund_drawdown_avg_v[~fund_drawdown_avg_v['period'].isin(['24'])]
        fund_drawdown_avg_v['intervals'] = fund_drawdown_avg_v.period.map(column_dict)
        fund_drawdown_avg_v = fund_drawdown_avg_v.rename(columns={'maximum_drawdown': 'class_interval_mdds_v'})
        fund_drawdown_avg_v = fund_drawdown_avg_v[['intervals', 'class_interval_mdds_v']]
        fund_drawdown_avg_v['class_interval_mdds_v'] = -fund_drawdown_avg_v['class_interval_mdds_v']
    else:
        fund_drawdown_avg_v = None
    # 该基金
    fund_drawdown = fund_rev_all[fund_rev_all['innercode'] == fund_innercode].reset_index(level=0, drop=True)
    fund_drawdown = fund_drawdown[indicator_columns].T.reset_index()
    fund_drawdown = fund_drawdown.rename(columns={0: 'fund_interval_mdds', 'index': 'period'})
    fund_drawdown['intervals'] = fund_drawdown.period.map(column_dict2)
    fund_drawdown = fund_drawdown[['intervals', 'fund_interval_mdds']]
    fund_drawdown['fund_interval_mdds'] = fund_drawdown['fund_interval_mdds'].replace({None: np.nan})
    fund_drawdown['fund_interval_mdds'] = -fund_drawdown['fund_interval_mdds']
    df_colunms = pd.DataFrame(
        {'intervals': ['year_start', 'week', 'one_month', 'three_months', 'six_months', 'one_year',
                       'three_years', 'five_years', 'seven_years', 'ten_years', 'since_founded']})
    dfs = [df_colunms, fund_drawdown, fund_drawdown_avg, index_drawdowns]
    if fund_drawdown_avg_v is not None:
        dfs.append(fund_drawdown_avg_v)
    # dfs = [fund_drawdown, fund_drawdown_avg, index_drawdowns]
    drawdowns = reduce(lambda left, right: pd.merge(left, right, on=['intervals'], how='outer'), dfs)
    return {'interval_mdds': drawdowns, 'start': date.strftime('%Y-%m-%d')}

def get_rolling_mdds_priv(request_id, type, fund_innercode, index_code, freq, end_date, source=3):

    date = get_last_nv_date_by_date(fund_innercode, end_date)
    start = get_first_nv_date_by_date(fund_innercode, end_date)
    if date.empty:
        return pd.DataFrame()
    end_date = date['date'].iloc[0]
    start_date = start['date'].iloc[0]
    # if freq == 'annual':
    #     start_date = pd.date_range(start, end_date, freq='YS')[0]
    # elif freq == 'quarter':
    #     start_date = pd.date_range(start, end_date, freq='QS')[0]
    # else:  # freq == 'monthly'
    #     start_date = pd.date_range(start, end_date, freq='MS')[0]
    fund_return = get_period_complex_return(fund_innercode, start_date, end_date)
    if fund_return.empty:
        return pd.DataFrame()
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    index_return = get_index_return(index_price)
    index_return = index_return.rename(columns={"end_date":"EndDate"})

    fund_type_c = get_fund_type_by_date([fund_innercode], end_date, 1, source=3)
    if len(fund_type_c) > 0:
        fund_type_c = fund_type_c['class_type'].iloc[0]
        if source == 2:
            source = 3
        query = """select date EndDate, LOG(complex_return + 1) class from pf_class_index
            where category = 1 and class_type = '{type}'  and source = {source}
            and date >= '{start}' and date <= '{end}'""".format(type=fund_type_c, start=start_date,
                                                                            end=end_date, source=source)

        class_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    else:
        class_return = pd.DataFrame()

    fund_type_v = get_fund_type_by_date([fund_innercode], end_date, 2, source=3)
    if len(fund_type_v)>0:
        if source == 2:
            source = 3
        fund_type_v = fund_type_v['class_type'].iloc[0]
        query = """select date EndDate, LOG(complex_return + 1) class_v from pf_class_index
                where category = 2 and class_type = '{type}'  and source = {source}
                and date >= '{start}' and date <= '{end}'""".format(type=fund_type_v, start=start_date,
                                                                                end=end_date,source=source)

        class_return_v = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    else:
        class_return_v = pd.DataFrame()

    index_class_return = index_return[['EndDate', 'log_return']]
    if len(class_return) > 0:
        index_class_return = index_class_return[['EndDate', 'log_return']].merge(class_return, on='EndDate', how='outer')
    if len(class_return_v) > 0:
        index_class_return = index_class_return.merge(class_return_v, on='EndDate', how='outer')


    index_class_return = index_class_return.sort_values('EndDate').reset_index(drop=True)
    index_class_return = index_class_return.fillna(0)
    all_returns = index_class_return.merge(fund_return, on='EndDate', how='outer')
    all_returns = all_returns.sort_values('EndDate').reset_index(drop=True)
    if freq == 'monthly':
        all_returns['calendar'] = all_returns['EndDate'].apply(lambda x: x.strftime('%Y-%m'))
    elif freq == 'quarter':
        all_returns['calendar'] = all_returns['EndDate'].apply(lambda x: '{y}-{q}'.format(y=x.year, q=x.quarter))
    else:  # freq == 'annual'
        all_returns['calendar'] = all_returns['EndDate'].apply(lambda x: x.year)
    all_returns = all_returns.rename(columns={'log_return': 'index', 'complex_log_return': 'fund'})
    if len(class_return) == 0:
        all_returns['class'] = np.nan
    if len(class_return_v) == 0:
        all_returns['class_v'] = np.nan
    all_returns = all_returns.groupby('calendar')[['EndDate', 'fund', 'index','class','class_v']].apply(get_rolling_mdd)
    return all_returns.sort_index(ascending=False).reset_index()

# 收益率波动走势
def fit_ewma(x, decay_factor):
    """
    利用ewma法对收益率序列进行新息估计、波动率预测。使用了arch包的函数。
    Parameters
    ----------
    x : numpy array
        收益率序列
    decay_factor : float
        衰减因子，默认值是0.94
    Returns
    -------
    ewma_result : dict
        包含了ewma法估计的实现波动率、新息序列、波动率预测
    """
    sample = x[~np.isnan(x)]
    ar = ZeroMean(sample)
    ar.volatility = EWMAVariance(decay_factor)
    res = ar.fit(update_freq=0, disp='off')
    con_vol = np.sqrt(res.conditional_volatility)
    return con_vol

#同类平均
def get_mean_con_vol(category,class_type,start_date, end_date, source):
    start_date_orig = '1990-01-01'

    #index_price = get_index_price_from_daily_quote(index_code, index_start_date, end_date)
    #index_return = get_index_return(index_price)
    index_return = get_fund_class_index_return(category,class_type,start_date_orig, end_date,source)
    index_return['weekly_return_log'] = np.log(index_return['complex_return']+1)
    index_return = index_return.rename(columns={'date': 'end_date'})
    if index_return.empty:
        index_con_vol = pd.DataFrame(columns=['TradingDay', 'index_con_vol'])
    else:
        #index_con_vol = fit_ewma(x=index_return['complex_return'], decay_factor=0.94)
        #index_con_vol = pd.DataFrame({'TradingDay': index_return['date'],
        #                              'index_con_vol': index_con_vol})
        date_list, fund_con_vol = get_batch_vol(index_return, start_date, end_date)
        index_con_vol = pd.DataFrame({'TradingDay': date_list,
                                      'index_con_vol': fund_con_vol})

        index_con_vol = index_con_vol.reset_index(level=0, drop=True)
    return index_con_vol
def get_index_con_vol(index_code, start_date, end_date):
    index_start_date = '1990-01-01'

    index_price = get_index_price_from_daily_quote(index_code, index_start_date, end_date)
    index_price = get_index_return(index_price)
    index_return = get_index_weekly_returns(index_price)
    #index_return = index_return.rename(columns={'end_date': 'EndDate','weekly_return_log':'weekly_return_log'})
    if index_return.empty:
        index_con_vol = pd.DataFrame(columns=['TradingDay', 'index_con_vol'])
    else:
        #index_con_vol = fit_ewma(x=index_return['log_return'], decay_factor=0.94)
        date_list,fund_con_vol = get_batch_vol(index_return, start_date, end_date)
        index_con_vol = pd.DataFrame({'TradingDay': date_list,
                                      'index_con_vol': fund_con_vol})
        index_con_vol = index_con_vol.reset_index(level=0, drop=True)
    return index_con_vol

def get_batch_vol(fund_ret,start_date,end_date):
    fund_return = fund_ret[(fund_ret['end_date'] >= start_date) & (fund_ret['end_date'] <= end_date)]
    date_list = fund_return['end_date'].tolist()
    vol_list = []
    for e_date in date_list:
        s_time = pd.to_datetime(e_date) - relativedelta(months=12) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= e_date)]

        #tmp_net = tmp_net.fillna(0)
        asset_return = tmp_net['weekly_return_log']
        try:
            volatility = calculate_volatility(asset_return)
        except Exception as e:
            volatility = np.nan
        vol_list.append(volatility)

    return date_list,vol_list


def get_ewma_var_forcast_priv(request_id, type, fund_innercode, start_date, end_date, index_code, source=3):
    fund_return = get_priv_funds_weekly_return([fund_innercode],None, end_date)
    fund_return = fund_return.rename(columns={'date': 'end_date','end_date': 'end_date_orig'})
    fund_return = fund_return[fund_return['end_date'] <= end_date].dropna(subset=['weekly_return_log'])
    if fund_return.empty:
        return pd.DataFrame()

    fund_type_strategy = get_fund_type_by_date([fund_innercode], end_date ,1, source)
    fund_type_vol = get_fund_type_by_date([fund_innercode], end_date, 2, source)
    # 策略分类同类平均
    if not fund_type_strategy.empty:
        fund_type_strategy = fund_type_strategy['class_type'].iloc[0]
        try:
            fund_index_con_vol = get_mean_con_vol(1, fund_type_strategy, start_date, end_date, source)
            fund_index_con_vol_s = fund_index_con_vol.rename(columns={'index_con_vol': 'fund_index_con_vol_s'})
        except Exception as e:
            print(e)
            fund_index_con_vol_s = None
    else:
        fund_index_con_vol_s = None

    # 波动率分类同类平均
    if not fund_type_vol.empty:
        fund_type_vol = fund_type_vol['class_type'].iloc[0]
        try:
            fund_index_con_vol = get_mean_con_vol(2, fund_type_vol, start_date, end_date, source)
            fund_index_con_vol_v = fund_index_con_vol.rename(columns={'index_con_vol': 'fund_index_con_vol_v'})
        except:
            fund_index_con_vol_v = None
    else:
        fund_index_con_vol_v = None

    index_con_vol = get_index_con_vol(index_code, start_date, end_date)
    #index_con_vol = pd.DataFrame(columns=['TradingDay', 'index_con_vol'], dtype=object)
    threshold = pd.DataFrame()

    if len(fund_return) >= 2:
        #fund_con_vol = fit_ewma(x=fund_return['weekly_return_log'], decay_factor=0.94)
        #改成一年期滚动波动率
        date_list,fund_con_vol = get_batch_vol(fund_return, start_date, end_date)
        fund_con_vol = pd.DataFrame({'TradingDay': date_list,
                                     'fund_con_vol': fund_con_vol})
        fund_con_vol = fund_con_vol.reset_index(level=0, drop=True)
        min_date = fund_con_vol['TradingDay'].min()
        if pd.isna(min_date):
            min_date = pd.to_datetime(start_date)
        con_vols = pd.merge(index_con_vol, fund_con_vol, on='TradingDay', how='outer')
        if fund_index_con_vol_s is not None:
            con_vols = pd.merge(con_vols, fund_index_con_vol_s, on='TradingDay', how='outer')
        if fund_index_con_vol_v is not None:
            con_vols = pd.merge(con_vols, fund_index_con_vol_v, on='TradingDay', how='outer')
        con_vols = con_vols[(con_vols['TradingDay'] >= max(min_date, pd.to_datetime(start_date)))
                            & (con_vols['TradingDay'] <= end_date)]
        con_vols = con_vols.sort_values(by='TradingDay')

        week_miss_rate,week_miss_rate_end_date = get_week_miss_rate(fund_innercode,start_date, end_date)
        result = {'con_vols': con_vols,
                  'threshold': threshold,
                  'week_miss_rate': week_miss_rate,
                  'week_miss_rate_end_date': week_miss_rate_end_date}
    else:
        result = pd.DataFrame()

    #    con_vols = {'fund_vars': fund_con_vol,
    #                'index_vars': index_con_vol}

    return result

def get_pair_indicators_by_date(fund_innercode, x, y, interval, end_date,category,source):
    try:
        if source == 1:#fund_innercode < 100000000:
            query = """
            select innercode,t2.fund_name, {x}_{i} as x
            from pf_{x} t1
            left join zyyx.t_fund_info t2
            on t1.innercode = t2.fund_id
            where t1.end_date = (select max(end_date) from pf_{x} where innercode = '{code}' and end_date <= '{date}')
            and rank_{i} is not null and category = {category} and source = {source}
            """.format(x=x, i=interval, code=fund_innercode, date=end_date, category=category, source=source)
        elif source == 2:
            query = """
            select innercode,t2.fund_name, {x}_{i} as x
            from pf_{x} t1
            left join
            (
            SELECT a.*,b.innercode as fund_id,a.prod_shrtname as fund_name  FROM zyyx.t_fund_info_dx a
            INNER JOIN zyyx.t_fund_code_dx b
            ON a.prod_code= b.prod_code
            )t2
            on t1.innercode = t2.fund_id
            where t1.end_date = (select max(end_date) from pf_{x} where innercode = '{code}' and end_date <= '{date}')
            and rank_{i} is not null and category = {category} and source = {source}
            """.format(x=x, i=interval, code=fund_innercode, date=end_date, category=category, source=source)
        elif source == 3:
            query = """
            select innercode,t2.fund_name, {x}_{i} as x
            from pf_{x} t1
            left join priv_fund.pf_fund_info t2
            on t1.innercode = t2.inner_code
            where t1.end_date = (select max(end_date) from pf_{x} where innercode = '{code}' and end_date <= '{date}')
            and rank_{i} is not null and category = {category} and t1.source = {source}
            """.format(x=x, i=interval, code=fund_innercode, date=end_date, category=category, source=source)

        data1 = pd.read_sql(query, DbUtil.get_conn('priv_fund'))

        query = """
        select innercode, {y}_{i} as y
        from pf_{y}
        where end_date = (select max(end_date) from pf_{y} where innercode = '{code}' and end_date <= '{date}')
        and rank_{i} is not null and category = {category} and source = {source}
        """.format(y=y, i=interval, code=fund_innercode, date=end_date, category=category, source=source)
        data2 = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        data = pd.merge(data1, data2, on='innercode', how='left')
        return data
    finally:
        pass

def get_index_pair_indicators_by_date(index_code, x, y, interval, end_date):
    try:
        query = """
        select {x} as x, {y} as y
        from index_indicators
        where EndDate = (select max(EndDate) from index_indicators where code = '{code}'
        and EndDate <= '{date}')
        and code = '{code}'
        and period = '{i}'
        """.format(x=x, y=y, code=index_code, i=interval, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_type_by_date(innercodes, end_date, category, source=3):
    try:
        #根据基金来源，调整category
        #if category == 1 and len(innercodes)>1 and innercodes[0] > 800000000:
        #    category = 3
        if category == 1 and source in [1, 2]:
            query = """
            SELECT c.innercode, c.type_code_level1 first_class_code, c.type_code_level2 second_class_code, 
            c.type_code_level3 third_class_code, c.type_code_level1_name first_class_type, c.type_code_level2_name second_class_type, '' third_class_type
            ,CASE WHEN c.type_code_level2 IN (102100,102101,102102) THEN c.type_code_level2_name ELSE c.type_code_level1_name END class_type
            FROM
            (
                SELECT * FROM pf_strategy_type_change a WHERE 
                 (end_date > '{date}' OR end_date IS NULL)
                AND start_date <= '{date}' and innercode in ({innercodes}) 
                AND NOT EXISTS 
                    (
                        SELECT * FROM pf_strategy_type_change b WHERE 
                        a.innercode = b.innercode 
                        AND b.start_date > a.start_date 
                        AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                        AND b.start_date <= '{date}'
                    )
            )c
            -- LEFT JOIN
            -- (
            --     SELECT type_code, type_name FROM pf_type WHERE category = 1 AND LEVEL = 1 
            -- )d
            -- ON c.type_code_level1 = d.type_code
            -- LEFT JOIN
            -- (
            --     SELECT type_code, type_name FROM pf_type WHERE category = 1 AND LEVEL = 2 
            -- )e
            -- ON c.type_code_level2 = e.type_code
            """.format(innercodes=','.join(str(innercode) for innercode in innercodes), date=end_date)
        elif category == 2:
            query = """
            SELECT c.innercode, c.type_code class_code,d.type_name class_type
            FROM
            (
                SELECT * FROM pf_vol_type_change a WHERE 
                 (end_date > '{date}' OR end_date IS NULL)
                AND start_date <= '{date}' and innercode in ({innercodes}) 
                AND NOT EXISTS 
                    (
                        SELECT * FROM pf_vol_type_change b WHERE 
                        a.innercode = b.innercode 
                        AND b.start_date > a.start_date 
                        AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                        AND b.start_date <= '{date}'
                    )
            )c
            LEFT JOIN
            (
                SELECT type_code, type_name FROM pf_type WHERE category = 2 AND LEVEL = 1 
            )d
            ON c.type_code = d.type_code
            """.format(innercodes=','.join(str(innercode) for innercode in innercodes), date=end_date)
        elif category == 1 and source == 3:
            query = """
            SELECT 
            c.innercode
            ,c.type_code_level1 first_class_code
            ,c.type_code_level2 second_class_code
            ,c.type_code_level3 third_class_code
            ,c.type_code_level1_name first_class_type
            ,c.type_code_level2_name second_class_type
            ,c.type_code_level3_name third_class_type
            ,CASE WHEN c.type_code_level3 IN (10101310,10101311,10101312) THEN c.type_code_level3_name ELSE c.type_code_level2_name END class_type
            FROM
            (
                SELECT * FROM pf_strategy_type_change a WHERE 
                 (end_date > '{date}' OR end_date IS NULL)
                AND start_date <= '{date}' and innercode in ({innercodes}) 
                AND NOT EXISTS 
                    (
                        SELECT * FROM pf_strategy_type_change b WHERE 
                        a.innercode = b.innercode 
                        AND b.start_date > a.start_date 
                        AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                        AND b.start_date <= '{date}'
                    )
            )c
            """.format(innercodes=','.join(str(innercode) for innercode in innercodes), date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass

def get_return_risk_data_priv(request_id, type, fund_innercode, index_code, interval, x, y, end_date,category,source=3):

    if interval == 'thisyear':
        index_interval = '0'
    else:
        index_interval = interval

    fund_type = get_fund_type_by_date([fund_innercode], end_date,category,source)
    if fund_type.empty:
        return pd.DataFrame()
    fund_type = fund_type['class_type'].iloc[0]

    funds_data = get_pair_indicators_by_date(fund_innercode, x, y, interval, end_date,category,source)
    funds_data['innercode'] = funds_data['innercode'].astype('int')
    if x == 'maximum_drawdown':
        funds_data['x'] = -funds_data['x']
    if y == 'maximum_drawdown':
        funds_data['y'] = -funds_data['y']
    funds_data = funds_data.dropna()
    fund_data = funds_data[funds_data['innercode']==fund_innercode]
    index_data = get_index_pair_indicators_by_date(index_code, x, y, index_interval, end_date)
    if x == 'maximum_drawdown':
        index_data['x'] = -index_data['x']
    if y == 'maximum_drawdown':
        index_data['y'] = -index_data['y']
    index_data = index_data.fillna(0)
    if not fund_data.empty:
        codes = funds_data['innercode'].tolist()
        fund_types = get_fund_type_by_date(codes, end_date, category,source)
        funds_data = pd.merge(funds_data, fund_types[['innercode', 'class_type']],
                                    on='innercode', how='left')
        funds_data = funds_data[funds_data['class_type'] == fund_type]
        same_type_mean = pd.DataFrame(funds_data[['x', 'y']].mean()).T
        funds_datas = funds_data[funds_data['innercode'] != fund_innercode][['innercode', 'fund_name', 'x', 'y']]
        if not funds_datas.empty:
            funds_data = funds_datas
        x_max = max(index_data['x'].iloc[0] + 0.1, max(funds_data['x']) * 1.1)
        x_min = min(index_data['x'].iloc[0] - 0.1, min(funds_data['x']) * 0.9)
        y_max = max(index_data['y'].iloc[0] + 0.2, max(funds_data['y']) * 1.1)
        y_min = min(index_data['y'].iloc[0] - 0.2, min(funds_data['y']) * (
            0.9 if min(funds_data['y']) > 0 else 1.1))

        x_max = max(x_max,fund_data['x'].iloc[0])
        x_min = max(x_min, fund_data['x'].iloc[0])
        y_max = max(y_max,fund_data['y'].iloc[0])
        y_min = min(y_min,fund_data['y'].iloc[0])

        result = {'fund': fund_data,
                  'funds': funds_data,
                  'class': same_type_mean,
                  'index': index_data,
                  'x': [max(x_max, 2 * index_data['x'].iloc[0] - x_min), min(x_min, 2 * index_data['x'].iloc[0] - x_max)],
                  'y': [max(y_max, 2 * index_data['y'].iloc[0] - y_min),
                             min(y_min, 2 * index_data['y'].iloc[0] - y_max)]}
    else:
        result = {}
    return result

def get_risk_indicator_innercodes_priv(request_id, type, innercode, start_date, end_date, category, source=3):
    start_time = pd.to_datetime(start_date)
    end_time = pd.to_datetime(end_date)

    # 获取最大的收益时间
    max_date = get_last_nv_date_by_date(innercode,end_date)['date'].iloc[0]
    min_date = get_first_nv_date_by_date(innercode, end_date)['date'].iloc[0]
    if max_date:
        logger.info(max_date)

        if str(end_time) > str(max_date):
            end_time = max_date

        if str(start_time) < str(min_date):
            start_time = min_date

        # 根据基金来源，调整category
        #if category == 1 and innercode > 800000000:
        #    category = 3
        fund_type_df = get_fund_type_by_date([innercode], end_date, category, source)
        if fund_type_df is not None and len(fund_type_df)> 0 :
            fund_type = fund_type_df['class_type'].iloc[0]

            # query = """
            #     SELECT a.innercode ,a.fund_type
            #     FROM
            #     (
            #         SELECT innercode, fund_type FROM pf_interval_return
            #         WHERE category = {category}
            #         AND is_sample = 1
            #         AND fund_type = (SELECT fund_type FROM pf_interval_return WHERE innercode = {innercode} AND end_date = '{end_time}' AND category = {category})
            #     )a
            #     INNER JOIN
            #     (
            #     SELECT DISTINCT innercode FROM priv_fund.pf_weekly_ret WHERE DATE >= '{start_time}' AND DATE <= '{end_time}'
            #     )b
            #     ON a.innercode  = b.innercode
            #     """.format(category=category, innercode=innercode, start_time=start_time, end_time=end_time)
            if category == 1 and source in [1, 2]:
                query = """
                    SELECT a.innercode FROM
                    (
                        SELECT t1.* FROM
                        (
                        SELECT innercode, MIN(DATE) start_date,MAX(DATE) end_date  FROM priv_fund.pf_weekly_ret where source = 1 GROUP BY innercode
                        )t1
                        INNER JOIN 
                        (
                        SELECT innercode FROM priv_fund.pf_weekly_ret WHERE DATE = '{end_time}' and source = 1
                        )t2
                        ON t1.innercode = t2.innercode 
                        WHERE t1.start_date <= '{start_time}' AND t1.end_date >= '{end_time}' 
                    )a
                    INNER JOIN 
                    (
                     SELECT * FROM pf_sample WHERE if_effected = 1
                    )b
                    ON a.innercode = b.innercode 
                    INNER JOIN
                    (
                        SELECT * FROM 
                        (
                            SELECT c.innercode
                            ,CASE WHEN c.type_code_level2 IN (102100,102101,102102) THEN c.type_code_level2_name ELSE c.type_code_level1_name END class_type
                            FROM
                            (
                                SELECT * FROM pf_strategy_type_change a 
                                WHERE (end_date > '{end_time}' OR end_date IS NULL)
                                AND start_date <= '{end_time}'
                                AND NOT EXISTS 
                                (
                                    SELECT * FROM pf_strategy_type_change b WHERE 
                                    a.innercode = b.innercode 
                                    AND b.start_date > a.start_date 
                                    AND (b.end_date > '{end_time}' OR b.end_date IS NULL) 
                                    AND b.start_date <= '{end_time}'
                                )
                            )c
                            -- LEFT JOIN
                            -- (
                            -- SELECT type_code, type_name FROM pf_type WHERE category = 1 AND LEVEL = 1 
                            -- )d
                            -- ON c.type_code_level1 = d.type_code
                            -- LEFT JOIN
                            -- (
                            -- SELECT type_code, type_name FROM pf_type WHERE category = 1 AND LEVEL = 2 
                            -- )e
                            -- ON c.type_code_level2 = e.type_code
                        )c
                        WHERE c.class_type = "{fund_type}"
                    )c
                    ON a.innercode = c.innercode
                    """.format(fund_type=fund_type, start_time=start_time, end_time=end_time)
            elif category == 2:
                query = """
                    SELECT a.innercode FROM
                    (
                        SELECT t1.* FROM
                        (
                        SELECT innercode, MIN(DATE) start_date,MAX(DATE) end_date  FROM priv_fund.pf_weekly_ret where source = {source} GROUP BY innercode
                        )t1
                        INNER JOIN 
                        (
                        SELECT innercode FROM priv_fund.pf_weekly_ret WHERE DATE = '{end_time}'
                        )t2
                        ON t1.innercode = t2.innercode 
                        WHERE t1.start_date <= '{start_time}' AND t1.end_date >= '{end_time}' 
                    )a
                    INNER JOIN 
                    (
                     SELECT * FROM pf_sample WHERE if_effected = 1
                    )b
                    ON a.innercode = b.innercode 
                    INNER JOIN
                    (
                        SELECT * FROM 
                        (
                            SELECT c.innercode, c.type_code class_code,d.type_name class_type
                            FROM
                            (
                            SELECT * FROM pf_vol_type_change a WHERE 
                             (end_date > '{end_time}' OR end_date IS NULL)
                            AND start_date <= '{end_time}' 
                            AND NOT EXISTS 
                                (
                                SELECT * FROM pf_vol_type_change b WHERE 
                                a.innercode = b.innercode 
                                AND b.start_date > a.start_date 
                                AND (b.end_date > '{end_time}' OR b.end_date IS NULL) 
                                AND b.start_date <= '{end_time}'
                                )
                            )c
                            LEFT JOIN
                            (
                            SELECT type_code, type_name FROM pf_type WHERE category = 2 AND LEVEL = 1 
                            )d
                            ON c.type_code = d.type_code
                        )c
                        WHERE c.class_type = "{fund_type}"
                    )c
                    ON a.innercode = c.innercode
                    """.format(fund_type=fund_type, start_time=start_time, end_time=end_time, source=source)
            elif category == 1 and source == 3:
                query = """
                    SELECT a.innercode FROM
                    (
                        SELECT t1.* FROM
                        (
                        SELECT innercode, MIN(DATE) start_date,MAX(DATE) end_date  FROM priv_fund.pf_weekly_ret where source =3 GROUP BY innercode
                        )t1
                        INNER JOIN 
                        (
                        SELECT innercode FROM priv_fund.pf_weekly_ret WHERE DATE = '{end_time}' and source =3
                        )t2
                        ON t1.innercode = t2.innercode 
                        WHERE t1.start_date <= '{start_time}' AND t1.end_date >= '{end_time}' 
                    )a
                    INNER JOIN pf_fund_info b
                    ON a.innercode = b.inner_code 
                    INNER JOIN
                    (
                        SELECT * FROM 
                        (
                            SELECT 
                            t.innercode
                            ,CASE WHEN t.type_code_level3 IN (10101310,10101311,10101312) THEN t.type_code_level3_name ELSE t.type_code_level3_name END class_type
                            FROM
                            (
                                SELECT * FROM pf_strategy_type_change a 
                                WHERE (end_date > '{end_time}' OR end_date IS NULL)
                                AND start_date <= '{end_time}'
                                AND NOT EXISTS 
                                (
                                    SELECT * FROM pf_strategy_type_change b WHERE 
                                    a.innercode = b.innercode 
                                    AND b.start_date > a.start_date 
                                    AND (b.end_date > '{end_time}' OR b.end_date IS NULL) 
                                    AND b.start_date <= '{end_time}'
                                )
                            )t
                        )aa
                        WHERE aa.class_type = "{fund_type}"
                    )c
                    ON a.innercode = c.innercode
                    """.format(fund_type=fund_type, start_time=start_time, end_time=end_time)

            datas = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
            if datas is not None and len(datas)> 0:
                data = datas['innercode'].tolist()
                fund_type = fund_type
                logger.info(len(datas))
            else:
                data = []
                fund_type = ""
            if innercode not in data:
                data.append(innercode)
            return {'innercodes': data, 'fund_type': fund_type, 'start_time': start_time, 'end_time': end_time,
                    'innercode': innercode,'category': category,'source': source}
        else :
            return {'innercodes': [innercode], 'fund_type': np.nan, 'start_time': start_time, 'end_time': end_time,
                    'innercode': innercode, 'category': category,'source': source}
    return None

def get_fund_indicator_by_date_innercode_priv(innercode,period, date,category):

    try:
        if period == 'all':
            query = """
                        SELECT innercode,end_date,'interval_return' AS indicator,interval_return_{period} AS indicator_value FROM `pf_interval_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'annual_return' AS indicator,annual_return_{period} AS indicator_value FROM `pf_annual_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_interval_return' AS indicator,ex_interval_return_{period} AS indicator_value FROM `pf_ex_interval_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_annual_return' AS indicator,ex_annual_return_{period} AS indicator_value FROM `pf_ex_annual_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'volatility' AS indicator,volatility_{period} AS indicator_value FROM `pf_volatility` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_volatility' AS indicator,non_volatility_{period} AS indicator_value FROM `pf_non_volatility` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'sharpe' AS indicator,sharpe_{period} AS indicator_value FROM `pf_sharpe` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_sharpe' AS indicator,non_sharpe_{period} AS indicator_value FROM `pf_non_sharpe` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'down_std' AS indicator,down_std_{period} AS indicator_value FROM `pf_down_std` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_down_std' AS indicator,non_down_std_{period} AS indicator_value FROM `pf_non_down_std` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown' AS indicator,maximum_drawdown_{period} AS indicator_value FROM `pf_maximum_drawdown` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_days_number' AS indicator,maximum_drawdown_recovery_days_number_{period} AS indicator_value FROM `pf_maximum_drawdown_recovery_days_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_weeks_number' AS indicator,maximum_drawdown_recovery_weeks_number_{period} AS indicator_value FROM `pf_maximum_drawdown_recovery_weeks_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_months_number' AS indicator,maximum_drawdown_recovery_months_number_{period} AS indicator_value FROM `pf_maximum_drawdown_recovery_months_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'sortino' AS indicator,sortino_{period} AS indicator_value FROM `pf_sortino` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_sortino' AS indicator,non_sortino_{period} AS indicator_value FROM `pf_non_sortino` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'jensens' AS indicator,jensens_{period} AS indicator_value FROM `pf_jensens` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_jensens' AS indicator,non_jensens_{period} AS indicator_value FROM `pf_non_jensens` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'beta' AS indicator,beta_{period} AS indicator_value FROM `pf_beta` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'treynor' AS indicator,treynor_{period} AS indicator_value FROM `pf_treynor` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_treynor' AS indicator,non_treynor_{period} AS indicator_value FROM `pf_non_treynor` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'calmar' AS indicator,calmar_{period} AS indicator_value FROM `pf_calmar` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_calmar' AS indicator,non_calmar_{period} AS indicator_value FROM `pf_non_calmar` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'tracking_error' AS indicator,tracking_error_{period} AS indicator_value FROM `pf_tracking_error` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_tracking_error' AS indicator,non_tracking_error_{period} AS indicator_value FROM `pf_non_tracking_error` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'information_ratio' AS indicator,information_ratio_{period} AS indicator_value FROM `pf_information_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_information_ratio' AS indicator,non_information_ratio_{period} AS indicator_value FROM `pf_non_information_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'m2' AS indicator,m2_{period} AS indicator_value FROM `pf_m2` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'capture_rate_upside' AS indicator,capture_rate_upside_{period} AS indicator_value FROM `pf_capture_rate_upside` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'capture_rate_downside' AS indicator,capture_rate_downside_{period} AS indicator_value FROM `pf_capture_rate_downside` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'positive_ratio' AS indicator,positive_ratio_{period} AS indicator_value FROM `pf_positive_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'positive_level' AS indicator,positive_level_{period} AS indicator_value FROM `pf_positive_level` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_positive_ratio' AS indicator,ex_positive_ratio_{period} AS indicator_value FROM `pf_ex_positive_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_positive_level' AS indicator,ex_positive_level_{period} AS indicator_value FROM `pf_ex_positive_level` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'new_high_num' AS indicator,new_high_num_{period} AS indicator_value FROM `pf_new_high_num` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'new_high_probability' AS indicator,new_high_probability_{period} AS indicator_value FROM `pf_new_high_probability` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            """.format(period=period,innercode=innercode, date=date, category=category)
        else:
            query = """
            SELECT innercode,end_date,'interval_return' AS indicator,interval_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_interval_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'annual_return' AS indicator,annual_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_annual_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_interval_return' AS indicator,ex_interval_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_ex_interval_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_annual_return' AS indicator,ex_annual_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_ex_annual_return` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'volatility' AS indicator,volatility_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_volatility` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_volatility' AS indicator,non_volatility_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_volatility` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'sharpe' AS indicator,sharpe_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_sharpe` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_sharpe' AS indicator,non_sharpe_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_sharpe` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'down_std' AS indicator,down_std_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_down_std` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_down_std' AS indicator,non_down_std_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_down_std` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown' AS indicator,maximum_drawdown_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_maximum_drawdown` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_days_number' AS indicator,maximum_drawdown_recovery_days_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_maximum_drawdown_recovery_days_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_weeks_number' AS indicator,maximum_drawdown_recovery_weeks_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_maximum_drawdown_recovery_weeks_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'maximum_drawdown_recovery_months_number' AS indicator,maximum_drawdown_recovery_months_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_maximum_drawdown_recovery_months_number` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'sortino' AS indicator,sortino_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_sortino` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_sortino' AS indicator,non_sortino_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_sortino` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'jensens' AS indicator,jensens_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_jensens` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_jensens' AS indicator,non_jensens_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_jensens` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'beta' AS indicator,beta_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_beta` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'treynor' AS indicator,treynor_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_treynor` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_treynor' AS indicator,non_treynor_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_treynor` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'calmar' AS indicator,calmar_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_calmar` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_calmar' AS indicator,non_calmar_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_calmar` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'tracking_error' AS indicator,tracking_error_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_tracking_error` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_tracking_error' AS indicator,non_tracking_error_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_tracking_error` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'information_ratio' AS indicator,information_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_information_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'non_information_ratio' AS indicator,non_information_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_non_information_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'m2' AS indicator,m2_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_m2` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'capture_rate_upside' AS indicator,capture_rate_upside_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_capture_rate_upside` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'capture_rate_downside' AS indicator,capture_rate_downside_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_capture_rate_downside` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'positive_ratio' AS indicator,positive_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_positive_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'positive_level' AS indicator,positive_level_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_positive_level` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_positive_ratio' AS indicator,ex_positive_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_ex_positive_ratio` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'ex_positive_level' AS indicator,ex_positive_level_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_ex_positive_level` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'new_high_num' AS indicator,new_high_num_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_new_high_num` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
            UNION SELECT innercode,end_date,'new_high_probability' AS indicator,new_high_probability_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `pf_new_high_probability` WHERE end_date = '{date}' AND innercode = {innercode} and category = {category}
    
            """.format(period=period,innercode=innercode, date=date, category=category)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass

def get_fund_indicator_mean_by_date_innercode_priv(innercode,period, date, category, source):
    try:
        query = """
            SELECT a.* FROM 
            (
            SELECT * FROM pf_indicator_mean WHERE end_date = '{date}' AND period = '{period}' AND category = {category} AND source = {source}
            )a 
            INNER JOIN
            (
            SELECT * FROM pf_interval_return WHERE innercode = {innercode} and end_date = '{date}' AND category = {category} 
            )b
            ON a.fund_type=b.fund_type
        """.format(period=period,innercode=innercode, date=date, category=category, source=source)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass
def calculate_fund_indicator_realtime_priv(request_id, type, innercode, period, end_date, category, source):
    #34个指标
    indicators_dict = {
        'get_interval_return':'interval_return', 'get_annualized_return':'annual_return',
        'get_excess_annualised_return_1':'ex_annual_return','get_excess_annualised_return':'ex_interval_return',
        'get_annualized_volatility_1':'volatility', 'get_annualized_volatility':'non_volatility',
        'get_shap_1':'sharpe','get_shap':'non_sharpe',
        'get_downside_volatility_1':'down_std', 'get_downside_volatility':'non_down_std',
        'get_max_drawdown':'maximum_drawdown',
        'get_mdd_recovery_days':'maximum_drawdown_recovery_days_number',
        'get_mdd_recovery_weeks':'maximum_drawdown_recovery_weeks_number',
        'get_mdd_recovery_months':'maximum_drawdown_recovery_months_number',
        'get_sortino_1':'sortino', 'get_sortino':'non_sortino',
        'get_jensens_1':'jensens', 'get_jensens':'non_jensens',
        'get_beta':'beta',
        'get_treynor_ratio_1':'treynor', 'get_treynor_ratio':'non_treynor',
        'get_calmar_1':'calmar', 'get_calmar':'non_calmar',
        'get_tracking_error_1':'tracking_error', 'get_tracking_error':'non_tracking_error',
        'get_information_ratio_1':'information_ratio','get_information_ratio':'non_information_ratio',
        'get_m2':'m2',
        'get_capture_rate_1':'capture_rate_upside','get_capture_rate':'capture_rate_downside',
        'get_winning_rate':'positive_ratio', 'get_winning_level':'positive_level',
        'get_winning_rate_ex':'ex_positive_ratio','get_winning_level_ex':'ex_positive_level',
        'get_new_num':'new_high_num', 'get_high_num':'new_high_probability'}

    result = {"code": 200, "data": {}}
    indicators_df = get_fund_indicator_by_date_innercode_priv(innercode, period, end_date, category)
    mean_df = get_fund_indicator_mean_by_date_innercode_priv(innercode, period, end_date, category, source)
    indicators_df = indicators_df.replace({None: np.nan})
    mean_df = mean_df.replace({None: np.nan})
    res = dict()
    for key, indicator in indicators_dict.items():
        flag = 1
        if key == 'get_max_drawdown':
            flag = -1
        try:

            try:
                avg = mean_df[indicator][0] * flag
            except Exception as e:
                avg = np.nan

            single_df = indicators_df[indicators_df["indicator"] == indicator]
            try:
                rank = single_df["rank"].tolist()[0]
            except Exception as e:
                rank = np.nan

            try:
                all_nm = single_df["rank_all"].tolist()[0]
            except Exception as e:
                all_nm = np.nan

            try:
                result = single_df["indicator_value"].tolist()[0] * flag
            except Exception as e:
                result = np.nan


            res[key] = {'secucode': innercode, 'avg': avg, 'rank': rank, 'all_nm': all_nm,
               'result': result}

        except Exception as e:
            continue

    result = {"code": 200, "data": res}

    return result

def get_index_indicator_by_date_code_priv(code,period, date):

    try:
        query = """
        SELECT * FROM `index_indicators_week` where period = '{period}' and code ='{code}' and EndDate = '{date}'
        """.format(period=period,code=code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
def calculate_index_indicator_realtime_priv(request_id, type, index_code, period, end_date):
    #36个指标
    indicators_dict = {
        'get_interval_return':'interval_return', 'get_annualized_return':'annual_return',
        'get_excess_annualised_return_1':'ex_annual_return','get_excess_annualised_return':'ex_interval_return',
        'get_annualized_volatility_1':'volatility', 'get_annualized_volatility':'non_volatility',
        'get_shap_1':'sharpe','get_shap':'non_sharpe',
        'get_downside_volatility_1':'down_std', 'get_downside_volatility':'non_down_std',
        'get_max_drawdown':'maximum_drawdown',
        'get_mdd_recovery_days':'maximum_drawdown_recovery_days_number',
        'get_mdd_recovery_weeks':'maximum_drawdown_recovery_weeks_number',
        'get_mdd_recovery_months':'maximum_drawdown_recovery_months_number',
        'get_sortino_1':'sortino', 'get_sortino':'non_sortino',
        'get_jensens_1':'jensens', 'get_jensens':'non_jensens',
        'get_beta':'beta',
        'get_treynor_ratio_1':'treynor', 'get_treynor_ratio':'non_treynor',
        'get_calmar_1':'calmar', 'get_calmar':'non_calmar',
        'get_tracking_error_1':'tracking_error', 'get_tracking_error':'non_tracking_error',
        'get_information_ratio_1':'information_ratio','get_information_ratio':'non_information_ratio',
        'get_m2':'m2',
        'get_capture_rate_1':'capture_rate_upside','get_capture_rate':'capture_rate_downside',
        'get_winning_rate':'positive_ratio', 'get_winning_level':'positive_level',
        'get_winning_rate_ex':'ex_positive_ratio','get_winning_level_ex':'ex_positive_level',
        'get_new_num':'new_high_num', 'get_high_num':'new_high_probability'}

    result = {"code": 200, "data": {}}
    if period == 'thisyear':
        period = '0'
    indicators_df = get_index_indicator_by_date_code_priv(index_code,period, end_date)
    indicators_df = indicators_df.replace({None: np.nan})
    res = dict()
    for key, indicator in indicators_dict.items():
        flag = 1
        if key == 'get_max_drawdown':
            flag = -1
        try:
            res[key] = {'secucode': index_code, 'result': indicators_df[indicator].tolist()[0] * flag}

        except Exception as e:
            continue

    result = {"code": 200, "data": res}

    return result




if __name__ == '__main__':
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    request_id="123"
    type="123"
    fund_innercode = 100000130#800374897#606040 #100000104# 551497#452633 #707797#792119#17298 #707797 #548894#62# 548894 #548894 #291529 #727244 # 728656 #161087 #99559
    index_code = "000300" #"H11001"#"NHCI" #"000300"
    start_date = "2021-08-03" #"1990-01-01"#"2024-01-01" #"1990-01-01"
    end_date = '2025-03-14'#"2024-08-02"#"2024-07-22"#"2024-04-12" #"2015-04-03"#"2024-04-12"
    x = "volatility"
    y = "annual_return"
    interval =  'thisyear'#"3"
    category = 2#1
    source = 2#3
    freq = 'monthly'
    innercode = 800118935#100000110#800118935 #800374897
    period='36'
    ret=get_fund_and_index_interval_maximum_drawdown_priv(request_id,type, fund_innercode, index_code, end_date,source)
    #ret=get_rolling_mdds_priv(request_id, type, fund_innercode, index_code, freq, end_date, source)
    #ret=get_ewma_var_forcast_priv(request_id, type, fund_innercode, start_date, end_date, index_code, source)
    #ret=get_return_risk_data_priv(request_id, type, fund_innercode, index_code, interval, x, y, end_date,category,source)
    #ret=get_risk_indicator_innercodes_priv(request_id, type, fund_innercode, start_date, end_date, category, source)
    #ret=get_risk_indicator_innercodes_priv("request_id", "type", 100000114, "2024-07-01", "2024-07-14", 2, 3)

    #ret=calculate_fund_indicator_realtime_priv(request_id, type, innercode, period, end_date, category, source)
    #ret=calculate_index_indicator_realtime_priv(request_id, type, index_code, period, end_date)

    print(ret)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")