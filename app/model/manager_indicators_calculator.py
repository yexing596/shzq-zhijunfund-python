import pandas as pd
import numpy as np
import datetime as dt
from functools import reduce
from dateutil.relativedelta import relativedelta
from app.model.indicator_calculator import *
from app.model.basic_func import get_index_return
from app.model.fund_indicators_calculator import no_extreme
from app.repository.index_daily_quote import get_index_price_from_daily_quote
from app.repository.mfm_interval_return import *
from app.repository.fund_manager_information import *
from app.repository.SHZQ_FundSpliceNetValue_D import get_manager_sub_index
from app.repository.QT_TradingDayNew import *
from app.repository.fund_manager_type_topsis import get_all_listed_managers
from app.repository.fund_manager_index import get_manager_index
from app.common.log import logger
from app.utils import *


def cal_indicators_by_manager(manager_data):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    date_today = manager_data['end_date'].max()
    year_start = pd.to_datetime(dt.datetime(date_today.year, 1, 1, 0, 0))
    week_start = date_today - relativedelta(weeks=1) + relativedelta(days=1)
    data_use = manager_data.reset_index(drop=True)
    result = list()
    end_date = data_use['end_date'].max()
    start_date = data_use['end_date'].min()
    for i in periods:
        if i == 'thisyear':
            s_time = year_start
        elif i == 'week':
            s_time = week_start
        elif i == 'all':
            s_time = start_date
        else:
            s_time = date_today - relativedelta(months=i) + relativedelta(days=1)
        temp = data_use[data_use['end_date'] >= s_time]
        ret = list()
        if len(temp) == 0:
            ret.append(end_date)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(i)
            result.append(ret)
            continue
        manager_return = np.log(temp['manager_return'] + 1)
        if start_date <= s_time:
            interval_return = calculate_interval_return(manager_return)
            maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), manager_return]))
            day_count = (date_today - temp['end_date'].min()).days + 1
            annual_return = calculate_annual_return(manager_return, day_count)
            volatility = calculate_annualized_volatility(manager_return, freq='daily')
            sharpe = (annual_return - 0.03) / volatility
            down_std = calculate_downside_volatility(manager_return, freq='daily')
            return_to_drawdown = annual_return/maximum_drawdown
            calmar = annual_return / abs(maximum_drawdown)
        else:
            interval_return = np.nan
            maximum_drawdown = np.nan
            annual_return = np.nan
            sharpe = np.nan
            volatility = np.nan
            down_std = np.nan
            return_to_drawdown = np.nan
            calmar = np.nan
        ret.append(end_date)
        ret.append(interval_return)
        ret.append(maximum_drawdown)
        ret.append(annual_return)
        ret.append(sharpe)
        ret.append(volatility)
        ret.append(down_std)
        ret.append(return_to_drawdown)
        ret.append(calmar)
        ret.append(i)
        result.append(ret)
    result = pd.DataFrame(result)
    result.columns = ['end_date', 'interval_return', 'maximum_drawdown', 'annual_return',
                  'sharpe', 'volatility', 'down_std', 'return_to_drawdown', 'calmar', 'period']
    return result


def cal_manager_missing_rate(manager_data, tradingdays):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    date_today = manager_data['end_date'].max()
    year_start = pd.to_datetime(dt.datetime(date_today.year, 1, 1, 0, 0))
    week_start = date_today - relativedelta(weeks=1) + relativedelta(days=1)
    data_use = manager_data.reset_index(drop=True)
    mr_result = list()
    end_date = data_use['end_date'].max()
    start_date = data_use['end_date'].min()
    for i in periods:
        if i == 'thisyear':
            temp = data_use[data_use['end_date'] >= year_start]
            mr_start = year_start
        elif i == 'week':
            temp = data_use[data_use['end_date'] >= week_start]
            mr_start = week_start
        elif i == 'all':
            temp = data_use.copy()
            mr_start = data_use['end_date'].min()
        else:
            temp = data_use[data_use['end_date'] >= date_today - relativedelta(months=i) + relativedelta(days=1)]
            mr_start = date_today - relativedelta(months=i) + relativedelta(days=1)
        mr = list()
        if len(temp) == 0:
            mr.append(end_date)
            mr.append(np.nan)
            mr_result.append(mr)
            continue
        if start_date <= mr_start:
            temp_tradingdays = tradingdays[(tradingdays['TradingDay'] >= mr_start) &
                                           (tradingdays['TradingDay'] <= temp['end_date'].max())]
            temp_missing = temp.merge(temp_tradingdays, left_on='end_date', right_on='TradingDay', how='right')
            missing_rate = len(temp_missing[temp_missing['end_date'].isnull()]) / len(temp_missing)
        else:
            missing_rate = np.nan
        mr.append(end_date)
        mr.append(missing_rate)
        mr.append(i)
        mr_result.append(mr)
    mr_result = pd.DataFrame(mr_result)
    mr_result.columns = ['end_date', 'missing_rate', 'period']
    return mr_result


def calculate_manager_indicator_ranking(indicator, managers_indicators, mr_rank):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    col = ['manager_code', 'manager_name', 'manager_type', 'end_date', 'period']
    col.append(indicator)
    tmp = managers_indicators[col]
    tmp = tmp.merge(mr_rank, on=['manager_type', 'manager_code', 'end_date', 'period', 'manager_name'],
                    how='left')
    tmp[indicator + '_rank'] = tmp[indicator]
    tmp.loc[tmp['missing_rate'] != 0, indicator + '_rank'] = np.nan
    tmp = tmp.drop('missing_rate', axis=1)
    ret = list()
    ind_mean = list()
    for idx, group_ in tmp.groupby(['manager_type', 'period']):
        logger.info(idx[1])
        temp = group_.copy()
        ind = pd.DataFrame({'manager_type': [idx[0]], 'period': [idx[1]],
                      indicator: [temp[indicator + '_rank'].mean()]})
        if indicator not in ['volatility', 'maximum_drawdown', 'down_std']:
            temp['rank'] = temp.loc[:, indicator + '_rank'].rank(method='first', ascending=False)
        else:
            temp['rank'] = temp.loc[:, indicator + '_rank'].rank(method='first', ascending=True)
        temp['count'] = len(temp.dropna())
        temp = temp.drop(indicator + '_rank', axis=1)
        ret.append(temp)
        ind_mean.append(ind)
    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result.loc[result['rank'].isnull(), 'count'] = np.nan
    ind_means = pd.concat(ind_mean)
    ret = list()
    for p in ranking_periods:
        p_tmp = result[result['period'] == p]
        p_tmp = p_tmp.rename(
            columns={indicator: indicator + '_' + str(p), 'rank': 'rank_' + str(p), 'count': 'rank_all_num_' + str(p)})
        del p_tmp['period']
        ret.append(p_tmp)

    return ret, ind_means


def get_latest_shzq_manager_index_date():
    try:
        query = """
        select max(TradingDay) end_date
        from SHZQ_FundSpliceNetValue_D
        where ComputeType = 0
        and SpliceClass in (1, 2, 3, 10103100, 10103102, 10103101, 10103103,
                10103104, 10103105, 10103106, 10103107, 10103108)
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def cal_manager_indicators(request_id, type):
    all_managers = get_all_managers()
    all_managers = all_managers[all_managers['listed_state'] == 1].reset_index(level=0, drop=True)
    # manager_types = get_all_listed_managers()
    indicators_list = ['annual_return', 'interval_return',
                      'maximum_drawdown', 'sharpe', 'volatility', 'down_std', 'return_to_drawdown', 'calmar']
    # equity_benchmark = '000300'
    # fi_benchmark = 'H11001'
    sdate = pd.to_datetime('2000-01-01')
    edate = dt.datetime.today()
    tradingdays = get_trading_days(sdate, edate)

    # threshold_date = tradingdays['TradingDay'].iloc[-6]
    # threshold_date = pd.to_datetime('2022-03-09')
    # benchmark = '000300'
    # index_price = get_index_price_from_daily_quote(benchmark, sdate, edate)
    # benchmark = get_index_return(index_price)
    # benchmark = benchmark.rename(columns={'log_return': 'index_return'})
    out = list()
    mr = list()
    last_date = get_latest_shzq_manager_index_date()
    last_date = last_date['end_date'].iloc[0]
    if len(all_managers['manager_code'].tolist())== 0:
        return {'if_success': 'no manager code'}
    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_data = get_manager_sub_index(manager_code)
        # manager_data = pd.merge(manager_index, benchmark[['end_date', 'index_return']], on='end_date', how='inner')
        manager_data = manager_data.sort_values(['manager_type', 'end_date'])
        if manager_data.empty:
            continue
        max_date = manager_data.groupby('manager_type')['end_date'].max().reset_index()
        #max_date = max_date[max_date['end_date'] == last_date]
        manager_types = max_date['manager_type'].tolist()
        manager_data = manager_data[manager_data['manager_type'].isin(manager_types)]
        if manager_data.empty:
            continue
        manager_indicators = manager_data.groupby('manager_type').apply(
                lambda x: cal_indicators_by_manager(x))
        manager_indicators.reset_index(level=0, inplace=True)
        # manager_indicators = cal_indicators_by_manager(manager_type, manager_data)
        manager_indicators['manager_code'] = manager_code
        manager_indicators['manager_name'] = manager_name
        manager_indicators.loc[manager_indicators['manager_type'].isin([1, 10103100]), 'manager_type'] = 101
        manager_indicators.loc[manager_indicators['manager_type'].isin([2, 10103102]), 'manager_type'] = 102
        manager_indicators.loc[manager_indicators['manager_type'].isin([3, 10103101]), 'manager_type'] = 103
        manager_indicators.loc[manager_indicators['manager_type'] == 10103103, 'manager_type'] = 104
        manager_indicators.loc[manager_indicators['manager_type'] == 10103104, 'manager_type'] = 105
        manager_indicators.loc[manager_indicators['manager_type'] == 10103105, 'manager_type'] = 106
        manager_indicators.loc[manager_indicators['manager_type'] == 10103106, 'manager_type'] = 107
        manager_indicators.loc[manager_indicators['manager_type'] == 10103107, 'manager_type'] = 108
        manager_indicators.loc[manager_indicators['manager_type'] == 10103108, 'manager_type'] = 109
        # manager_indicators['manager_type'] = manager_type
        out.append(manager_indicators)
        missing_rate = manager_data.groupby('manager_type').apply(
                lambda x: cal_manager_missing_rate(x, tradingdays))
        missing_rate.reset_index(level=0, inplace=True)
        missing_rate['manager_code'] = manager_code
        missing_rate['manager_name'] = manager_name
        missing_rate.loc[missing_rate['manager_type'].isin([1, 10103100]), 'manager_type'] = 101
        missing_rate.loc[missing_rate['manager_type'].isin([2, 10103102]), 'manager_type'] = 102
        missing_rate.loc[missing_rate['manager_type'].isin([3, 10103101]), 'manager_type'] = 103
        missing_rate.loc[missing_rate['manager_type'] == 10103103, 'manager_type'] = 104
        missing_rate.loc[missing_rate['manager_type'] == 10103104, 'manager_type'] = 105
        missing_rate.loc[missing_rate['manager_type'] == 10103105, 'manager_type'] = 106
        missing_rate.loc[missing_rate['manager_type'] == 10103106, 'manager_type'] = 107
        missing_rate.loc[missing_rate['manager_type'] == 10103107, 'manager_type'] = 108
        missing_rate.loc[missing_rate['manager_type'] == 10103108, 'manager_type'] = 109
        mr.append(missing_rate)
    if len(out) == 0:
        return {'if_success': 'no data'}
    out = pd.concat(out)
    out = out.drop_duplicates(subset=['manager_code', 'manager_type', 'end_date', 'period'])
    mr = pd.concat(mr)

    managers_indicators = no_extreme(out, col=indicators_list)
    end_date = managers_indicators['end_date'].max()
    mr_rank = mr.copy()
    manager_means = list()
    for i in indicators_list:
        ret, ind_means = calculate_manager_indicator_ranking(i, managers_indicators, mr_rank)  # 计算指标排名
        manager_means.append(ind_means)
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 2, 4, 5, 6]].copy(),
                                on=['manager_code', 'manager_type'], how='left')
                # 第0列：manager_code；第1列：manager_name；第2列：manager_type；第3列：end_date；
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        out_o = out.astype('object')
        DbHandleUtil.save('mfm_' + i, out_o)

    indicator_means = reduce(lambda left, right: pd.merge(left, right,
                                            on=['manager_type', 'period'], how='outer'), manager_means)
    indicator_means['end_date'] = end_date
    DbHandleUtil.save('mfm_indicator_mean', indicator_means, 'zhijunfund')
    columns_dict = {'week': 'period_week', 1: 'period_1', 3: 'period_3', 6: 'period_6',
                    'thisyear': 'period_thisyear', 12: 'period_12', 24: 'period_24', 36: 'period_36',
                    60: 'period_60', 84: 'period_84', 120: 'period_120', 'all': 'period_all'}
    mr['period'] = mr.period.map(columns_dict)
    out_1 = mr.pivot_table(columns='period', values='missing_rate',
                   index=['manager_code', 'manager_name', 'manager_type', 'end_date'])
    out_1 = out_1.reset_index()
    DbHandleUtil.save('manager_missingrate', out_1, 'zhijunfund')
    return {'if_success': 'success'}


def calculate_manager_indicator_mean(request_id, type):
    indicator_list = ['interval_return', 'annual_return', 'maximum_drawdown',
                       'sharpe', 'volatility', 'down_std', 'return_to_drawdown']

    dfs = list()
    nan_list = list()
    for indicator in indicator_list:
        logger.info(indicator)
        df = get_manager_indicator(indicator)
        if df.empty:
            nan_list.append(indicator)
            continue
        column_list = list(set(df.columns) - set(['end_date', 'manager_type']))
        end_date = df['end_date'].iloc[0]
        indicator_value = df.groupby('manager_type')[column_list].mean().reset_index()
        indicator_value = pd.melt(indicator_value, id_vars='manager_type',
                                  value_name=indicator, var_name='period')
        indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator+'_')[1])
        indicator_value['end_date'] = end_date
        dfs.append(indicator_value)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                            on=['manager_type', 'period', 'end_date'], how='outer'), dfs)

    if len(nan_list) > 0:
        indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
    DbHandleUtil.save('mfm_indicator_mean', indicator_mean, 'zhijunfund')

    return {'if_success': 'success'}


def cal_zj_manager_indicators():
    all_managers = get_all_managers()
    all_managers = all_managers[all_managers['listed_state'] == 1].reset_index(level=0, drop=True)
    manager_types = get_all_listed_managers()
    manager_types = manager_types.rename(columns={'PersonalCode': 'manager_code', 'Name': 'manager_name'})
    indicators_list = ['annual_return', 'interval_return', 'maximum_drawdown', 'sharpe', 'volatility', 'calmar']

    equity_benchmark = '000300'
    fi_benchmark = 'H11001'
    sdate = pd.to_datetime('2000-01-01')
    edate = dt.datetime.today()
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})
    out = list()
    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_type = manager_types[manager_types['manager_code'] == manager_code]
        if manager_type.empty:
            continue
        manager_type = manager_type['manager_type'].iloc[0]
        if manager_type in [2, 4, 8]:
            benchmark = fi_b_mark
        else:
            benchmark = equity_b_mark
        manager_index = get_manager_index(manager_code, manager_type)
        manager_index = manager_index.rename(columns={'TradingDay': 'end_date', 'manager_index_r': 'manager_return'})
        manager_data = pd.merge(manager_index, benchmark[['end_date', 'index_return']], on='end_date', how='inner')
        manager_data = manager_data.sort_values('end_date')
        if manager_data.empty:
            continue
        manager_indicators = cal_indicators_by_manager(manager_data)
        manager_indicators['manager_code'] = manager_code
        manager_indicators['manager_name'] = manager_name
        manager_indicators['manager_type'] = manager_type
        out.append(manager_indicators)
    out = pd.concat(out)
    out = out.drop_duplicates(subset=['manager_code', 'period'])
    managers_indicators = no_extreme(out, col=indicators_list)

    mr_rank = pd.DataFrame(columns=[
        'manager_type',
        'manager_code',
        'end_date',
        'period',
        'manager_name',
        'missing_rate'
    ], dtype=object)

    for i in indicators_list:
        ret, ind_means = calculate_manager_indicator_ranking(i, managers_indicators,mr_rank)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 2, 4, 5, 6]].copy(),
                                on=['manager_code', 'manager_type'], how='left')
                # 第0列：manager_code；第1列：manager_name；第2列：manager_type；第3列：end_date；
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        out = out.rename(columns={'manager_code': 'PersonalCode', 'manager_name': 'ChineseName',
                        'end_date': 'EndDate', i+'_week': i+'_7', i+'_thisyear': i+'_0', i+'_all': i+'_100',
                        'rank_week': 'rank_7', 'rank_thisyear': 'rank_0',
                        'rank_all_num_week': 'rank_all_num_7', 'rank_all_num_thisyear': 'rank_all_num_0'})
        out = out.drop([i+'_84', 'rank_84', 'rank_all_num_84', i+'_120', 'rank_120', 'rank_all_num_120'],
                           axis=1)
        out_o = out.astype('object')
        DbHandleUtil.save('mfm_' + i + '_1', out_o)
    return {'if_success': 'success'}


def calculate_hist_manager_indicators_by_code(manager_code, manager_name):
    sdate = '2010-01-01'
    #edate = dt.datetime.today()
    edate = pd.to_datetime('2022-07-20')
    tradingdays = get_trading_days(sdate, edate)
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    indicators_list = ['annual_return', 'interval_return',
                      'maximum_drawdown', 'sharpe', 'volatility', 'down_std', 'return_to_drawdown']
    manager_data = get_manager_sub_index(manager_code)
    manager_data = manager_data[~manager_data['manager_type'].isin([10103100, 10103102, 10103101])]
    manager_ret_time = manager_data[manager_data['end_date'] >= '2019-01-01']
    dates = sorted(pd.to_datetime(manager_ret_time.end_date.unique().tolist()))
    #dates = pd.to_datetime(['2021-03-31', '2021-06-30', '2021-09-30', '2021-12-31', '2022-03-31', '2022-06-30'])
    if len(dates) >= 1:
        date_list = list()
        mr = list()
        for date in dates:
            # threshold_date = date + relativedelta(days=-6)
            manager_data_by_date = manager_data[manager_data['end_date'] <= date]
            manager_data_by_date = manager_data_by_date.sort_values(['manager_type', 'end_date'])
            if manager_data_by_date.empty:
                continue
            max_date = manager_data_by_date.groupby('manager_type')['end_date'].max().reset_index()
            max_date = max_date[max_date['end_date'] == date]
            manager_types = max_date['manager_type'].tolist()
            manager_data_by_date = manager_data_by_date[manager_data_by_date['manager_type'].isin(manager_types)]
            if manager_data_by_date.empty:
                continue
            manager_indicators = manager_data_by_date.groupby('manager_type').apply(
                lambda x: cal_indicators_by_manager(x))
            manager_indicators.reset_index(level=0, inplace=True)
            missing_rate = manager_data_by_date.groupby('manager_type').apply(
                lambda x: cal_manager_missing_rate(x, tradingdays))
            missing_rate.reset_index(level=0, inplace=True)
            tmp = manager_indicators[['end_date'] + indicators_list + ['period', 'manager_type']]
            date_list.append(tmp)
            mr.append(missing_rate)
        if len(date_list) == 0:
            return pd.DataFrame()
        date_list = pd.concat(date_list)
        mr = pd.concat(mr)
        date_list = no_extreme(date_list, col=indicators_list)
        date_list.loc[date_list['manager_type'] == 10103100, 'manager_type'] = 101
        date_list.loc[date_list['manager_type'] == 10103102, 'manager_type'] = 102
        date_list.loc[date_list['manager_type'] == 10103101, 'manager_type'] = 103
        date_list.loc[date_list['manager_type'] == 10103103, 'manager_type'] = 104
        date_list.loc[date_list['manager_type'] == 10103104, 'manager_type'] = 105
        date_list.loc[date_list['manager_type'] == 10103105, 'manager_type'] = 106
        date_list.loc[date_list['manager_type'] == 10103106, 'manager_type'] = 107
        date_list.loc[date_list['manager_type'] == 10103107, 'manager_type'] = 108
        date_list.loc[date_list['manager_type'] == 10103108, 'manager_type'] = 109
        date_list['manager_code'] = manager_code
        date_list['manager_name'] = manager_name
        mr.loc[mr['manager_type'] == 10103100, 'manager_type'] = 101
        mr.loc[mr['manager_type'] == 10103102, 'manager_type'] = 102
        mr.loc[mr['manager_type'] == 10103101, 'manager_type'] = 103
        mr.loc[mr['manager_type'] == 10103103, 'manager_type'] = 104
        mr.loc[mr['manager_type'] == 10103104, 'manager_type'] = 105
        mr.loc[mr['manager_type'] == 10103105, 'manager_type'] = 106
        mr.loc[mr['manager_type'] == 10103106, 'manager_type'] = 107
        mr.loc[mr['manager_type'] == 10103107, 'manager_type'] = 108
        mr.loc[mr['manager_type'] == 10103108, 'manager_type'] = 109
        mr['manager_code'] = manager_code
        mr['manager_name'] = manager_name
        for indicator in indicators_list:
            col = ['manager_code', 'manager_name', 'end_date', 'period', 'manager_type']
            col.append(indicator)
            ret = list()
            data = date_list[col]
            for p in periods:
                p_tmp = data[data['period'] == p]
                p_tmp = p_tmp.rename(
                    columns={indicator: indicator + '_' + str(p)})
                del p_tmp['period']
                ret.append(p_tmp)
            out = reduce(lambda left, right: pd.merge(left, right,
                                                on=['manager_code',  'manager_name', 'end_date', 'manager_type'],
                                                how='outer'), ret)
            out_o = out.astype('object')
            DbHandleUtil.save('mfm_' + indicator, out_o)

        columns_dict = {'week': 'period_week', 1: 'period_1', 3: 'period_3', 6: 'period_6',
                        'thisyear': 'period_thisyear', 12: 'period_12', 24: 'period_24', 36: 'period_36',
                        60: 'period_60', 84: 'period_84', 120: 'period_120', 'all': 'period_all'}
        mr['period'] = mr.period.map(columns_dict)
        out_2 = mr.pivot_table(columns='period', values='missing_rate',
                               index=['manager_code', 'manager_name', 'manager_type', 'end_date'], dropna=False)
        out_2 = out_2.reset_index()
        DbHandleUtil.save('manager_missingrate', out_2, 'zhijunfund')

    data_secucode = pd.DataFrame()
    data_secucode['manager_code'] = [manager_code]
    DbHandleUtil.save('manager_hist_code', df=data_secucode, bind='zhijunfund', has_jsid=False)
    logger.info('{}:完成'.format(manager_code))


def get_manager_indicator_by_period(indicator, begin, end):
    try:
        query = """
        select manager_code, manager_name, end_date, {indicator}_week, {indicator}_1, {indicator}_3,{indicator}_6, 
        {indicator}_thisyear, {indicator}_12, {indicator}_24, {indicator}_36, {indicator}_60, {indicator}_84, {indicator}_120, {indicator}_all, manager_type
        from mfm_{indicator}
        where end_date >= '{begin}'
        and end_date <= '{end}'
        """.format(indicator=indicator, begin=begin, end=end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_mr_by_period(begin, end):
    try:
        query = """
        select manager_code, end_date, period_week, period_1, period_3, period_6, 
        period_thisyear, period_12, period_24, period_36, period_60, period_84, period_120, period_all, manager_type
        from manager_missingrate
        where end_date >= '{begin}'
        and end_date <= '{end}'
        """.format(begin=begin, end=end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


# def calculate_manager_hist_indicator_mean():
#     indicator_list = ['interval_return',  'annual_return', 'down_std', 'volatility',
#                        'maximum_drawdown', 'return_to_drawdown', 'sharpe']
#     # fund_types = get_third_class_type_category()
#
#     end = pd.to_datetime('2022-06-30')
#     begin = pd.to_datetime('2019-01-01')
#     dates = pd.to_datetime(['2021-03-31', '2021-06-30', '2021-09-30', '2021-12-31', '2022-03-31'])
#     # end_dates = list(pd.date_range(begin, end + pd.offsets.MonthBegin(1), freq='M'))
#     # begin_dates = list(pd.date_range(begin, end + pd.offsets.MonthEnd(1), freq='MS'))
#     # for i in np.arange(len(begin_dates)):
#     #     end_date = end_dates[i]
#     #     begin_date = begin_dates[i]
#     for date in dates:
#         begin_date = date
#         end_date = date
#         logger.info(begin_date)
#         dfs = list()
#         for indicator in indicator_list:
#             logger.info(indicator)
#             df = get_manager_indicator_by_period(indicator, begin_date, end_date)
#             if df.empty:
#                 continue
#             column_list = list(set(df.columns) - set(['manager_code', 'end_date', 'manager_type']))
#             indicator_value = df.groupby(['manager_type', 'end_date'])[column_list].mean().reset_index()
#             indicator_value = pd.melt(indicator_value, id_vars=['manager_type', 'end_date'],
#                                   value_name=indicator, var_name='period')
#             indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator + '_')[1])
#             dfs.append(indicator_value)
#         indicator_mean = reduce(lambda left, right: pd.merge(left, right,
#                                  on=['manager_type', 'period', 'end_date'], how='outer'), dfs)
#         DbHandleUtil.save('mfm_indicator_mean', indicator_mean, 'zhijunfund')
#
#     return {'if_success': 'success'}


def calculate_manager_indicator_hist_ranking(indicator, df, mr):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    ranking = list()
    ind_means = list()
    for period in ranking_periods:
        logger.info('period: %s' % (period))
        col = ['manager_code', 'end_date', '{indicator}_{period}'.format(indicator=indicator, period=period), 'manager_type']
        mr_col = ['manager_code', 'end_date', 'period_{period}'.format(indicator=indicator, period=period), 'manager_type']
        tmp = df[col]
        tmp = tmp.merge(mr[mr_col], on=['manager_code', 'end_date', 'manager_type'], how='left')
        tmp['{indicator}_{period}_rank'.format(indicator=indicator, period=period)] = \
            tmp['{indicator}_{period}'.format(indicator=indicator, period=period)]
        tmp.loc[tmp['period_{period}'.format(period=period)] != 0,
                '{indicator}_{period}_rank'.format(indicator=indicator, period=period)] = np.nan
        tmp = tmp.drop('period_{period}'.format(indicator=indicator, period=period), axis=1)
        ret = list()
        inds = list()
        for idx, group_ in tmp.groupby(['end_date', 'manager_type']):
            temp = group_.copy()
            ind = pd.DataFrame({'end_date': [idx[0]], 'manager_type': [idx[1]], 'period': [period],
                    indicator: [temp['{indicator}_{period}_rank'.format(indicator=indicator, period=period)].mean()]})
            if indicator not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                                 'down_std', 'ex_down_std', 'tracking_error']:
                temp['rank_{period}'.format(period=period)] = temp.loc[:,
                    '{indicator}_{period}_rank'.format(indicator=indicator, period=period)].rank(method='min', ascending=False)
            else:
                temp['rank_{period}'.format(period=period)] = temp.loc[:,
                    '{indicator}_{period}_rank'.format(indicator=indicator, period=period)].rank(method='min', ascending=True)
            temp['rank_all_num_{period}'.format(period=period)] = len(temp.dropna())
            temp['rank_{period}'.format(period=period)] = temp['rank_{period}'.format(period=period)].round().astype('Int64')
            temp.loc[temp['rank_{period}'.format(period=period)].isnull(), 'rank_all_num_{period}'.format(period=period)] = np.nan
            temp = temp.drop('{indicator}_{period}_rank'.format(indicator=indicator, period=period), axis=1)
            ret.append(temp)
            inds.append(ind)
        result = pd.concat(ret)
        ind_mean = pd.concat(inds)
        ind_means.append(ind_mean)
        ranking.append(result)
    ind_means = pd.concat(ind_means)
    ranking_all = reduce(lambda left, right: pd.merge(left, right,
                                        on=['manager_code', 'end_date', 'manager_type'], how='outer'), ranking)
    ranking_all = pd.merge(ranking_all, df[['manager_code', 'manager_name', 'end_date', 'manager_type',
                                            '{indicator}_all'.format(indicator=indicator)]],
                                           on=['manager_code', 'end_date', 'manager_type'], how='left')
    return ranking_all, ind_means


def calculate_manager_indicator_hist_rankings():
    indicators_list = ['interval_return', 'annual_return', 'down_std', 'volatility',
                      'maximum_drawdown', 'return_to_drawdown', 'sharpe']
    end = pd.to_datetime('2022-06-30')
    begin = pd.to_datetime('2019-01-01')
    end_dates = list(pd.date_range(begin, end + pd.offsets.MonthBegin(1), freq='M'))
    begin_dates = list(pd.date_range(begin, end + pd.offsets.MonthEnd(1), freq='MS'))
    end_dates = end_dates + [pd.to_datetime('2022-07-20')]
    # dates = pd.to_datetime(['2021-03-31', '2021-06-30', '2021-09-30', '2021-12-31', '2022-03-31'])
    for i in np.arange(len(begin_dates)):
    # for date in dates:
        end_date = end_dates[i]
        begin_date = begin_dates[i]
        # begin_date = date
        # end_date = date
        mr = get_manager_mr_by_period(begin_date, end_date)
        logger.info(begin_date)
        inds_means_all = list()
        for indicator in indicators_list:
            logger.info(indicator)
            df = get_manager_indicator_by_period(indicator, begin_date, end_date)
            ranking, ind_means = calculate_manager_indicator_hist_ranking(indicator, df, mr)
            DbHandleUtil.save('mfm_{indicator}'.format(indicator=indicator), ranking, 'zhijunfund')
            inds_means_all.append(ind_means)
        # inds_means_all = pd.concat(inds_means_all)
        ind_means_by_period = reduce(lambda left, right: pd.merge(left, right,
                    on=['end_date', 'manager_type', 'period'], how='outer'),  inds_means_all)
        DbHandleUtil.save('mfm_indicator_mean', ind_means_by_period, 'zhijunfund')

    return {'if success': 'calculate_manager_indicator_hist_ranking success'}


def cal_manager_indicators_by_dates(request_id, type):
    all_managers = get_all_managers()
    all_managers = all_managers[all_managers['listed_state'] == 1].reset_index(level=0, drop=True)
    # manager_types = get_all_listed_managers()
    indicators_list = ['annual_return', 'interval_return',
                      'maximum_drawdown', 'sharpe', 'volatility', 'down_std', 'return_to_drawdown']
    # equity_benchmark = '000300'
    # fi_benchmark = 'H11001'
    sdate = pd.to_datetime('2000-01-01')
    edate = dt.datetime.today()
    tradingdays = get_trading_days(sdate, edate)

    # threshold_date = tradingdays['TradingDay'].iloc[-6]
    # threshold_date = pd.to_datetime('2022-03-09')
    # benchmark = '000300'
    # index_price = get_index_price_from_daily_quote(benchmark, sdate, edate)
    # benchmark = get_index_return(index_price)
    # benchmark = benchmark.rename(columns={'log_return': 'index_return'})

    dates = pd.to_datetime(['2022-07-08', '2022-07-11', '2022-07-12'])
    for date in dates:
        out = list()
        mr = list()
        for i in np.arange(len(all_managers)):
            manager_code = all_managers['manager_code'].iloc[i]
            manager_name = all_managers['manager_name'].iloc[i]
            logger.info(manager_name)
            manager_data = get_manager_sub_index(manager_code)
            manager_data = manager_data[manager_data['end_date'] <= date]
            # manager_data = pd.merge(manager_index, benchmark[['end_date', 'index_return']], on='end_date', how='inner')
            manager_data = manager_data.sort_values(['manager_type', 'end_date'])
            if manager_data.empty:
                continue
            max_date = manager_data.groupby('manager_type')['end_date'].max().reset_index()
            max_date = max_date[max_date['end_date'] == date]
            manager_types = max_date['manager_type'].tolist()
            manager_data = manager_data[manager_data['manager_type'].isin(manager_types)]
            if manager_data.empty:
                continue
            manager_indicators = manager_data.groupby('manager_type').apply(
                    lambda x: cal_indicators_by_manager(x))
            manager_indicators.reset_index(level=0, inplace=True)
            # manager_indicators = cal_indicators_by_manager(manager_type, manager_data)
            manager_indicators['manager_code'] = manager_code
            manager_indicators['manager_name'] = manager_name
            manager_indicators.loc[manager_indicators['manager_type'] == 10103100, 'manager_type'] = 101
            manager_indicators.loc[manager_indicators['manager_type'] == 10103102, 'manager_type'] = 102
            manager_indicators.loc[manager_indicators['manager_type'] == 10103101, 'manager_type'] = 103
            manager_indicators.loc[manager_indicators['manager_type'] == 10103103, 'manager_type'] = 104
            manager_indicators.loc[manager_indicators['manager_type'] == 10103104, 'manager_type'] = 105
            manager_indicators.loc[manager_indicators['manager_type'] == 10103105, 'manager_type'] = 106
            manager_indicators.loc[manager_indicators['manager_type'] == 10103106, 'manager_type'] = 107
            manager_indicators.loc[manager_indicators['manager_type'] == 10103107, 'manager_type'] = 108
            manager_indicators.loc[manager_indicators['manager_type'] == 10103108, 'manager_type'] = 109
            # manager_indicators['manager_type'] = manager_type
            out.append(manager_indicators)
            missing_rate = manager_data.groupby('manager_type').apply(
                    lambda x: cal_manager_missing_rate(x, tradingdays))
            missing_rate.reset_index(level=0, inplace=True)
            missing_rate['manager_code'] = manager_code
            missing_rate['manager_name'] = manager_name
            missing_rate.loc[missing_rate['manager_type'] == 10103100, 'manager_type'] = 101
            missing_rate.loc[missing_rate['manager_type'] == 10103102, 'manager_type'] = 102
            missing_rate.loc[missing_rate['manager_type'] == 10103101, 'manager_type'] = 103
            missing_rate.loc[missing_rate['manager_type'] == 10103103, 'manager_type'] = 104
            missing_rate.loc[missing_rate['manager_type'] == 10103104, 'manager_type'] = 105
            missing_rate.loc[missing_rate['manager_type'] == 10103105, 'manager_type'] = 106
            missing_rate.loc[missing_rate['manager_type'] == 10103106, 'manager_type'] = 107
            missing_rate.loc[missing_rate['manager_type'] == 10103107, 'manager_type'] = 108
            missing_rate.loc[missing_rate['manager_type'] == 10103108, 'manager_type'] = 109
            mr.append(missing_rate)
        out = pd.concat(out)
        out = out.drop_duplicates(subset=['manager_code', 'manager_type', 'end_date', 'period'])
        mr = pd.concat(mr)

        managers_indicators = no_extreme(out, col=indicators_list)
        end_date = managers_indicators['end_date'].max()
        mr_rank = mr.copy()
        manager_means = list()
        for i in indicators_list:
            ret, ind_means = calculate_manager_indicator_ranking(i, managers_indicators, mr_rank)  # 计算指标排名
            manager_means.append(ind_means)
            for num in range(len(ret)):
                if num == 0:
                    out = ret[num].copy()
                else:
                    out = out.merge(ret[num].iloc[:, [0, 2, 4, 5, 6]].copy(),
                                    on=['manager_code', 'manager_type'], how='left')
                    # 第0列：manager_code；第1列：manager_name；第2列：manager_type；第3列：end_date；
                    # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
            out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
            out_o = out.astype('object')
            DbHandleUtil.save('mfm_' + i, out_o)

        indicator_means = reduce(lambda left, right: pd.merge(left, right,
                                                on=['manager_type', 'period'], how='outer'), manager_means)
        indicator_means['end_date'] = end_date
        DbHandleUtil.save('mfm_indicator_mean', indicator_means, 'zhijunfund')
        columns_dict = {'week': 'period_week', 1: 'period_1', 3: 'period_3', 6: 'period_6',
                        'thisyear': 'period_thisyear', 12: 'period_12', 24: 'period_24', 36: 'period_36',
                        60: 'period_60', 84: 'period_84', 120: 'period_120', 'all': 'period_all'}
        mr['period'] = mr.period.map(columns_dict)
        out_1 = mr.pivot_table(columns='period', values='missing_rate',
                       index=['manager_code', 'manager_name', 'manager_type', 'end_date'])
        out_1 = out_1.reset_index()
        DbHandleUtil.save('manager_missingrate', out_1, 'zhijunfund')
    return {'if_success': 'success'}


if __name__ == '__main__':
    cal_zj_manager_indicators()
    #cal_manager_indicators('1','2')
    # cal_indicators()
    # all_managers = all_managers[all_managers['manager_name'].isin(['张清华', '张翼飞', '张坤', '葛兰'])]
    # all_managers = all_managers.reset_index(level=0, drop=True)
    # mic = cal_indicators_subclass()
    #manager_code = 101002064
    # df = calculate_manager_hist_indicator_mean()
    #pass
    # data = pd.read_excel('/Users/yunongwu/Downloads/18657108599.xlsx',
    #                      dtype={'基金持有份额(份)': float, '持仓金额(元)': float,
    #                             '持仓成本(元)': float, '持仓收益(元)': float, 'SecuCode': str})
    # data = data.sort_values(by='持仓收益(元)', ascending=False)
    # data['截止日期'] = pd.to_datetime(data['截止日期'])
    # data.loc[data['SecuCode'] == '005313', 'SecuCode'] = '万家中证1000指数增强A'
    # data.loc[data['SecuCode'] == '005314', 'SecuCode'] = '万家中证1000指数增强C'
    # data.loc[data['SecuCode'] == '007832', 'SecuCode'] = '博道伍佰智航股票C'
    # data.loc[data['SecuCode'] == '007831', 'SecuCode'] = '博道伍佰智航股票A'
    # data.loc[data['SecuCode'] == '014838', 'SecuCode'] = '兴银碳中和主题混合A'
    # data.loc[data['SecuCode'] == '014839', 'SecuCode'] = '兴银碳中和主题混合C'
    # data.loc[data['SecuCode'] == '007431', 'SecuCode'] = '浙商汇金中证浙江凤凰行动50ETF联接'
    # data.to_excel('/Users/yunongwu/Desktop/18657108599.xlsx')
