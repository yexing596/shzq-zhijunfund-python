# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
计算基金精选池-各类基金收益指数-旧版本
只计算最近一期基金池近一年的净值
@author: Administrator
"""

import datetime as dt
from dateutil.relativedelta import relativedelta
import pandas as pd
import numpy as np

from app.repository.good_fund_pools import get_pub_dates
from app.repository.good_fund_pools_rev import get_good_fund_rev, get_benchmark_name, get_benchmark_rev
from app.repository.index_daily_quote import get_index_close_lfp
from app.repository.QT_TradingDayNew import get_last_tradingday, get_last_tradingday_before_date
from app.utils import *


def cal_index_cumchg(code):
    index_s = get_index_close_lfp(code)
    index_s['index_chg'] = index_s.close.diff() / index_s.close.shift(1)
    index_s = index_s.fillna(0)
    tmp = index_s[['TradingDay', 'index_chg']]
    tmp = tmp.set_index('TradingDay')
    return tmp.reset_index()


def get_latest_good_fund_nv(fund_type):
    try:
        query = """
        select TradingDay
        from good_fund_pools_rev
        where type = '%s'
        order by TradingDay desc 
        limit 1
        """ % (fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            date = data['TradingDay'].iloc[0]
        else:
            date = np.nan
        return date
    finally:
        pass


def get_good_funds_period(request_id, type, fund_type):
    end_date = get_latest_good_fund_nv(fund_type)
    if pd.isnull(end_date):
        return pd.DataFrame()
    if fund_type in ['综合', '主动投资股票基金', '主动投资混合基金', '主动投资债券基金']:
        start_date = pd.to_datetime('2010-10-08')
    elif fund_type in ['长期纯债基金', '中短期纯债基金', '短期纯债基金']:
        start_date = pd.to_datetime('2023-07-01')
    else:
        start_date = pd.to_datetime('2021-07-01')
    year_start = max(pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    periods = pd.DataFrame({
        'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                        'one_year', 'three_years', 'five_years'],
        'start_date': [start_date, year_start, one_month, three_month, six_month,
                       one_year, three_years, five_years],
        'end_date': [end_date] * 8})
    return periods



def cal_good_funds_rev(request_id, type, fund_type, start_date, end_date, benchmark_code):
    # fund_type = '股票型'
    # 计算时间起止点
    last_date = get_last_tradingday_before_date(start_date)
    end_date = pd.to_datetime(end_date)
    if end_date <= pd.to_datetime('2016-01-04'):
        return pd.DataFrame()
    # period = 12
    # today = dt.datetime.today()
    # e_day = str(today)[:10]
    # s_day = str(today - relativedelta(months=period))[:10]
    pub_dates = get_pub_dates(start_date, end_date)
    pub_dates = sorted(pub_dates['Pub_day'].tolist())

    if benchmark_code == '':
        if fund_type in ['偏债混合基金']:
            index_code = ''
            benchmark = ''
            legend = ['优选基金指数']
            types = [fund_type, index_code, benchmark]
        elif fund_type in ['普通债券基金']:
            index_code = '930897'
            benchmark = ''
            legend = ['优选基金指数', '非纯债基']
            types = [fund_type, index_code, benchmark]
        elif fund_type in ['可转债基金']:
            index_code = '930898'
            benchmark = ''
            legend = ['优选基金指数', '转债债基']
            types = [fund_type, index_code, benchmark]
        all_rev_data = get_good_fund_rev(start_date, end_date, types)
    else:
        benchmark_name = get_benchmark_name(benchmark_code)
        if fund_type in ['普通股票基金',  '主动投资股票基金']:
            index_code = 'CN6070'
            benchmark = benchmark_code
            legend = ['优选基金指数', '中国股基指数', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['主动投资混合基金']:
            index_code = 'CN6071'
            benchmark = benchmark_code
            legend = ['优选基金指数', '中国混基指数', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['主动投资债券基金']:
            index_code = 'CN6072'
            benchmark = benchmark_code
            legend = ['优选基金指数', '中国债基指数', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['偏股混合基金']:
            index_code = '932055'
            benchmark = benchmark_code
            legend = ['优选基金指数', '主动偏股', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['灵活配置混合基金']:
            index_code = '930893'
            benchmark = benchmark_code
            legend = ['优选基金指数', '灵活混基', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['偏债混合基金']:
            index_code = ''
            benchmark = benchmark_code
            legend = ['优选基金指数', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['普通债券基金']:
            index_code = '930897'
            benchmark = benchmark_code
            legend = ['优选基金指数', '非纯债基', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['可转债基金']:
            index_code = '930898'
            benchmark = benchmark_code
            legend = ['优选基金指数', '转债债基', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['纯债基金', '长期纯债基金']:
            index_code = '930609'
            benchmark = benchmark_code
            legend = ['优选基金指数', '纯债债基', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['中短期纯债基金']:
            index_code = ''
            benchmark = benchmark_code
            legend = ['优选基金指数', benchmark_name]
            types = [fund_type, index_code]
        elif fund_type in ['短期纯债基金']:
            index_code = ''
            benchmark = benchmark_code
            legend = ['优选基金指数', benchmark_name]
            types = [fund_type, index_code]
        all_rev_data = get_good_fund_rev(start_date, end_date, types)
        benchmark_rev = get_benchmark_rev(start_date, end_date, benchmark_code)
        all_rev_data = all_rev_data.merge(benchmark_rev, how='outer')

    # 计算基金组合的收益指数
    nv_df = all_rev_data[all_rev_data['type'] == fund_type]
    del nv_df['type']
    nv_df.columns = ['TradingDay', 'portfolio_chg']
    nv_begin = pd.DataFrame({'TradingDay': [last_date], 'portfolio_chg': [0]})
    nv_df = nv_df.append(nv_begin)
    nv_df = nv_df.sort_values(by='TradingDay').reset_index(level=0, drop=True)
    nv_df['portfolio_chg'] = (1 + nv_df['portfolio_chg']).cumprod() - 1

    # 提取基金指数和基准指数的收益情况
    if index_code != '':
        fund_index = all_rev_data[all_rev_data['type'] == index_code]
        del fund_index['type']
        fund_index.columns = ['TradingDay', 'fund_index_chg']
        fund_index_begin = pd.DataFrame({'TradingDay': [last_date], 'fund_index_chg': [0]})
        fund_index = fund_index.append(fund_index_begin)
        fund_index = fund_index.sort_values(by='TradingDay').reset_index(level=0, drop=True)
        fund_index['fund_index_chg'] = (1 + fund_index['fund_index_chg']).cumprod() - 1
        chg_all = nv_df.merge(fund_index, how='outer')
    else:
        chg_all = nv_df.copy()

    if benchmark != '':
        hs300 = all_rev_data[all_rev_data['type'] == benchmark]
        del hs300['type']
        hs300.columns = ['TradingDay', 'hs300_chg']
        hs300_begin = pd.DataFrame({'TradingDay': [last_date], 'hs300_chg': [0]})
        hs300 = hs300.append(hs300_begin)
        hs300 = hs300.sort_values(by='TradingDay').reset_index(level=0, drop=True)
        hs300['hs300_chg'] = (1 + hs300['hs300_chg']).cumprod() - 1
        chg_all = chg_all.merge(hs300, how='outer')
    else:
        chg_all = chg_all.copy()

    chg_all = chg_all.sort_values(by='TradingDay')

    # 获取调整优选基金调整日期
    tradingdays = chg_all['TradingDay']
    pub_dates = [date for date in pub_dates if date <= tradingdays.max()]
    adjust_dates = list()
    for date in pub_dates:
        adjust_date = [i for i in tradingdays if i >= date][0]
        adjust_dates.append(adjust_date)
    adjust_dates = [i.strftime('%Y-%m-%d') for i in adjust_dates]

    return [chg_all, legend, adjust_dates]


if __name__ == '__main__':
    request_id = '1111'
    type = '11111'
    start_date = '2025-01-01'
    end_date = '2025-11-28'
    fund_type = '普通股票基金'
    benchmark_code = ''
    df = cal_good_funds_rev(request_id, type, fund_type, start_date, end_date, benchmark_code)
    print(df)
