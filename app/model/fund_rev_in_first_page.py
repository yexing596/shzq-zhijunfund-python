# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金首页收益统计的页面
@author: Administrator
"""
from __future__ import division
import math
import pdb

import pandas as pd
import numpy as np
from dateutil import parser
from datetime import datetime
from app.model.product_summary import get_fund_period
from dateutil.relativedelta import relativedelta
from app.repository.fund_information import get_fund_secucodes
from app.repository.fund_type import get_first_class_fund_type
from app.repository.index_daily_quote import get_index_close_lfp, calculate_index_return_by_period
from app.repository.mf_interval_return import get_fund_interval_return_by_date
from app.repository.mf_interval_return_1 import get_fund_interval_return
from app.repository.index_indicators import get_index_indicator_by_date
from app.repository.mf_indicator_mean import get_indicator_mean_by_date
from app.utils import DbUtil


def find_first_day(day):
    return day[:4] + '-' + '01-01'


def find_week_first_day(day):
    tmp = parser.parse(day)
    res = tmp - relativedelta(weeks=1)
    return str(res)[:10]


# 累计收益率
def cumror(netlist):
    '''
    :param netlist:净值曲线
    :return: 累计收益
    '''
    return math.pow(netlist[-1] / netlist[0], 1) - 1


def get_benchmark_interval_return(df, end_date):
    # df: EndDate, DailyBenchGR
    # 返回字段： interval_return, period
    df_result = pd.DataFrame({'period': ['0', '0p25', '1', '3', '6', '12', '36', '60', '84', '120']})

    year_start_date = end_date if end_date.is_year_start else end_date - pd.offsets.YearBegin()
    week_start_date = end_date - relativedelta(days=end_date.weekday())
    start_dates = [year_start_date, week_start_date]
    for i in [1, 3, 6, 12, 36, 60, 84, 120]:
        start_dates.append(end_date - relativedelta(months=i) + relativedelta(days=1))

    interval_return = []
    end_min = df['EndDate'].min()
    for start_date in start_dates:
        if start_date < end_min:
            interval_return.append(None)
            continue
        df_tmp = df[df['EndDate'] >= start_date]
        interval_return.append(np.exp(np.log(df_tmp['DailyBenchGR'] + 1).sum()) - 1)

    df_result['interval_return'] = interval_return
    return df_result


# 计算收益率接口
def cal_first_page_rev_stat(request_id, type, fund_innercode, index_code, end_date):
    fund_periods = get_fund_period(request_id, type, fund_innercode, end_date)
    if len(fund_periods) == 0:
        return pd.DataFrame()
    fund_periods = fund_periods['fund_period']
    start = fund_periods[fund_periods['period_name'] == 'since_founded']['start_date'].iloc[0]
    end = fund_periods[fund_periods['period_name'] == 'since_founded']['end_date'].iloc[0]

    periods = [0, 1, 3, 6, 12, 36, 60, 84, 120, '0p25']
    indicator_columns = ['interval_return_1', 'interval_return_3', 'interval_return_6', 'interval_return_12',
        'interval_return_36', 'interval_return_60', 'interval_return_0', 'interval_return_0p25', 'interval_return_84',
                         'interval_return_120']
    index_column_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                    '12': 'interval_return_12', '36': 'interval_return_36',
                    '60': 'interval_return_60', '0': 'interval_return_0', '0p25': 'interval_return_0p25',
                         '84': 'interval_return_84', '120': 'interval_return_120'}
    column_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                    '12': 'interval_return_12', '36': 'interval_return_36',
                    '60': 'interval_return_60', 'thisyear': 'interval_return_0', 'week': 'interval_return_0p25',
                   '84': 'interval_return_84', '120': 'interval_return_120'}

    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]

    # fund_return = get_fund_interval_return(fund_secucode)
    fund_return = get_fund_interval_return_by_date(fund_secucode, end_date)
    if fund_return.empty:
        return []
    fund_type = fund_return['fund_type'].iloc[0]
    date = fund_return['EndDate'].iloc[0]

    if index_code == 'benchmark':  # 业绩比较基准
        sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate between '{start}' and '{end}'
        '''
        df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        index_return_all = np.exp(np.log(df['DailyBenchGR'] + 1).sum()) - 1
        index_returns = get_benchmark_interval_return(df, date)

    else:  # 指数收益
        index_return_all = calculate_index_return_by_period(index_code, start, end)
        index_returns = get_index_indicator_by_date(index_code=index_code, indicator='interval_return', end_date=date)

    index_returns = index_returns[~index_returns['period'].isin(['24'])]
    index_returns['interval_type'] = index_returns.period.map(index_column_dict)
    index_returns = index_returns.rename(columns={'interval_return': index_code})
    index_returns = index_returns.set_index('interval_type')[[index_code]].T.reset_index()
    index_returns = index_returns.rename(columns={'index': 'fund_type'})
    index_returns['interval_return_all'] = index_return_all

    # 同类平均
    fund_ret_avg = get_indicator_mean_by_date(fund_type=fund_type, indicator='interval_return', end_date=date)
    fund_ret_avg = fund_ret_avg[~fund_ret_avg['period'].isin(['24'])]
    fund_ret_avg['interval_type'] = fund_ret_avg.period.map(column_dict)
    fund_ret_avg = fund_ret_avg.rename(columns={'interval_return': '同类平均({fund_type})'.format(fund_type=fund_type)})
    fund_ret_avg = fund_ret_avg.set_index('interval_type')[['同类平均({fund_type})'.format(fund_type=fund_type)]].T.reset_index()
    fund_ret_avg = fund_ret_avg.rename(columns={'index': 'fund_type'})

    # 同类排名
    fund_ranking = fund_return[np.setdiff1d(fund_return.columns.tolist(), indicator_columns)]
    fund_ranking = fund_ranking.replace({None: np.nan})
    ranking = pd.DataFrame()
    for period in periods:
        ranking['interval_return_{p}'.format(p=period)] = fund_ranking['rank_{p}'.format(p=period)]. \
                                                apply(lambda x: '--' if np.isnan(x) else str(int(x))) + '|' + \
                                                          fund_ranking['rank_all_num_{p}'.format(p=period)]. \
                                                apply(lambda x: '--' if np.isnan(x) else str(int(x)))
        ranking.loc[ranking['interval_return_{p}'.format(p=period)] == '--|--',
                    'interval_return_{p}'.format(p=period)] = np.nan
    ranking['fund_type'] = '同类排名'
    # 四分位排名
    quartile = pd.DataFrame()
    for period in periods:
        quartile['quartile_{p}'.format(p=period)] = fund_ranking['rank_{p}'.format(p=period)] / \
                                                           fund_ranking['rank_all_num_{p}'.format(p=period)]
        quartile.loc[quartile['quartile_{p}'.format(p=period)] <= 0.25, 'interval_return_{p}'.format(p=period)] = 4
        quartile.loc[(quartile['quartile_{p}'.format(p=period)] > 0.25) & (
                    quartile['quartile_{p}'.format(p=period)] <= 0.5), 'interval_return_{p}'.format(p=period)] = 3
        quartile.loc[(quartile['quartile_{p}'.format(p=period)] > 0.5) & (
                    quartile['quartile_{p}'.format(p=period)] <= 0.75), 'interval_return_{p}'.format(p=period)] = 2
        quartile.loc[quartile['quartile_{p}'.format(p=period)] > 0.75, 'interval_return_{p}'.format(p=period)] = 1
    quartile = quartile[indicator_columns]
    quartile['fund_type'] = '四分位排名'
    # 该基金
    fund_return = fund_return[indicator_columns + ['interval_return_all']]
    fund_return['fund_type'] = '该基金'
    ss = pd.concat([fund_return, fund_ret_avg])
    ss = pd.concat([ss, index_returns])
    ss = pd.concat([ss, ranking])
    ss = pd.concat([ss, quartile])
    ss = ss.reset_index(level=0, drop=True)
    out = ss[['fund_type', 'interval_return_0p25', 'interval_return_1', 'interval_return_3', 'interval_return_6',
              'interval_return_0', 'interval_return_12', 'interval_return_36', 'interval_return_60',
              'interval_return_84', 'interval_return_120', 'interval_return_all']]
    out = out.set_index('fund_type').T
    out.loc[out['该基金'].isnull(), '同类平均({fund_type})'.format(fund_type=fund_type)] = None
    out.loc[out['该基金'].isnull(), index_code] = None
    out = out.T.reset_index()
    return out


if __name__ == '__main__':
    fund_innercode = 2941
    end_date = '2022-07-05'
    index_code = '000300'
    request_id = '111'
    type = '222'
    # ss = cal_first_page_rev_stat("11111" , "cal_first_page_rev_stat", fund_innercode=2941, index_code='000300', end_date='2025-07-05')
    ss = cal_first_page_rev_stat("11111", "cal_first_page_rev_stat", fund_innercode=2516, index_code='benchmark', end_date='2025-08-22')
    print(ss)
    print("V")
