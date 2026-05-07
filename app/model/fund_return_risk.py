#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import scipy.stats as sts
from app.utils import *
from app.common.log import logger
import datetime as dt
from dateutil.relativedelta import relativedelta
import statsmodels.api as sm

from app.model.product_summary import get_last_tradingday, get_index_price_from_daily_quote, \
    get_index_return, get_fund_historical_nv_and_return, get_dynamic_drawdown, get_fund_period, get_benchmark_return
from app.model.return_attribution import get_period_tradingdays
from app.model.indicator_calculator import calculate_maximum_drawdown
from app.repository.fund_type import get_first_class_fund_type, get_first_class_fund_type_by_secucodes
from arch.univariate import ZeroMean, EWMAVariance
from app.repository import fund_information as fi, QT_TradingDayNew
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.repository.fund_information import get_fund_secucodes, get_non_monetary_funds
from app.repository.index_indicators import get_index_indicator_by_date
from app.repository.index_daily_quote import get_index_close_price
from app.repository.mf_indicator_mean import get_indicator_mean_by_date
from app.repository.mf_return import get_last_nv_date
from app.repository.fund_hist_type import get_fund_type_by_date, get_fund_hist_types, get_fund_types_by_data
from app.repository.fund_change import get_fund_change_by_code
from app.repository.fund_change_new import get_all_hist_innercodes
from app.repository.QT_TradingDayNew import get_trading_days, get_last_tradingday_before_date
from functools import reduce
import datetime


# %%
# 月度收益及分布
def get_all_InnerCodes(fund_innercode):
    query = """
    select LastInnerCode InnerCode from fund_change_new where InnerCode = {InnerCode} and IfJoin = 2
    union (select InnerCode from fund_information where InnerCode = {InnerCode})
    """.format(InnerCode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_innercodes = fund_innercodes['InnerCode'].to_list()
    return fund_innercodes


def get_fund_return_and_distribution(request_id, type, fund_innercode, index_code, start_date, end_date):
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    # monthly_list = ['fund_monthly_return', 'index_monthly_return']
    # quarter_list = ['fund_quarter_return', 'index_quarter_return']
    # annual_list = ['fund_annual_return', 'index_annual_return']
    fund_index_monthly_return = get_fund_and_index_monthly_return(fund_innercode,
        fund_secucode, index_code, start_date, end_date)
    fund_index_quarterly_return = get_fund_and_index_quarterly_return(fund_innercode,
        fund_secucode, index_code, start_date, end_date)
    fund_index_yearly_return = get_fund_and_index_yearly_return(fund_innercode,
        fund_secucode, index_code, start_date, end_date)
    if not fund_index_monthly_return.empty:
        return_distribution = get_monthly_return_distribution(
            fund_index_monthly_return, fund_index_quarterly_return, fund_index_yearly_return)
        return_distribution_by_zero = get_monthly_return_distribution_by_zero(
            [fund_index_monthly_return, fund_index_quarterly_return, fund_index_yearly_return])
        result = {'fund_index_monthly_return': fund_index_monthly_return,
                  'fund_index_quarter_return': fund_index_quarterly_return,
                  'fund_index_annual_return': fund_index_yearly_return,
                  'return_distribution': return_distribution,
                  'return_distribution_by_zero': return_distribution_by_zero}
    else:
        result = pd.DataFrame()
    return result

    # if not fund_index_monthly_return.empty:
    #     fund_index_quarter_return = fund_index_monthly_return
    #     fund_index_quarter_return['quarter'] = fund_index_quarter_return['month'].apply(lambda x: int((x + 2) / 3))
    #     fund_index_quarter_return = fund_index_quarter_return[
    #         ['year', 'quarter', 'EndDate', 'fund_monthly_return', 'index_monthly_return']]
    #     fund_index_quarter_return = fund_index_quarter_return.groupby(['year', 'quarter']).agg(
    #         {'EndDate': 'max', 'fund_monthly_return': 'sum', 'index_monthly_return': 'sum'})
    #     fund_index_quarter_return = fund_index_quarter_return.rename(
    #         columns={'fund_monthly_return': 'fund_quarter_return',
    #                  'index_monthly_return': 'index_quarter_return'}).reset_index()
    #
    #     fund_index_annual_return = fund_index_monthly_return
    #     fund_index_annual_return = fund_index_annual_return[
    #         ['year', 'quarter', 'EndDate', 'fund_monthly_return', 'index_monthly_return']]
    #     fund_index_annual_return = fund_index_annual_return.groupby('year').agg(
    #         {'EndDate': 'max', 'fund_monthly_return': 'sum', 'index_monthly_return': 'sum'})
    #     fund_index_annual_return = fund_index_annual_return.rename(
    #         columns={'fund_monthly_return': 'fund_annual_return',
    #                  'index_monthly_return': 'index_annual_return'}).reset_index()
    #     fund_index_monthly_return[monthly_list] = np.exp(fund_index_monthly_return[monthly_list]) - 1
    #     fund_index_quarter_return[quarter_list] = np.exp(fund_index_quarter_return[quarter_list]) - 1
    #     fund_index_annual_return[annual_list] = np.exp(fund_index_annual_return[annual_list]) - 1
    #     return_distribution = get_monthly_return_distribution(
    #         fund_index_monthly_return, fund_index_quarter_return, fund_index_annual_return)
    #     return_distribution_by_zero = get_monthly_return_distribution_by_zero(
    #         [fund_index_monthly_return, fund_index_quarter_return, fund_index_annual_return])
    #     result = {'fund_index_monthly_return': fund_index_monthly_return,
    #               'fund_index_quarter_return': fund_index_quarter_return,
    #               'fund_index_annual_return': fund_index_annual_return,
    #               'return_distribution': return_distribution,
    #               'return_distribution_by_zero': return_distribution_by_zero}
    # else:
    #     result = pd.DataFrame()
    # return result


def get_fund_return_distribution_new(request_id, type, fund_innercode, index_code, start_date, end_date):
    # 对收益率分布图进行文字说明
    remark1 = ""
    remark2 = ""
    remark3 = ""
    ret_data = get_fund_return_and_distribution(request_id, type, fund_innercode, index_code, start_date, end_date)
    if len(ret_data) > 0:
        # 收益率序列
        m_ret = ret_data['fund_index_monthly_return'][['year', 'month', 'fund_monthly_return', 'index_monthly_return']]
        q_ret = ret_data['fund_index_quarter_return'][
            ['year', 'quarter', 'fund_quarter_return', 'index_quarter_return']]
        a_ret = ret_data['fund_index_annual_return'][['year', 'fund_annual_return', 'index_annual_return']]
        # 均值，偏度
        m_mean = m_ret[['fund_monthly_return', 'index_monthly_return']].mean()
        m_skew = m_ret[['fund_monthly_return', 'index_monthly_return']].skew()
        q_mean = q_ret[['fund_quarter_return', 'index_quarter_return']].mean()
        q_skew = q_ret[['fund_quarter_return', 'index_quarter_return']].skew()
        a_mean = a_ret[['fund_annual_return', 'index_annual_return']].mean()
        a_skew = a_ret[['fund_annual_return', 'index_annual_return']].skew()
        # 大于0的概率（基金和指数,f代表基金，i代表指数；m, q, a代表月季年）
        fm_larger = ret_data['return_distribution_by_zero']['monthly']['fund_higher_than_zero_ratio'].iloc[0]
        im_larger = ret_data['return_distribution_by_zero']['monthly']['index_higher_than_zero_ratio'].iloc[0]
        fq_larger = ret_data['return_distribution_by_zero']['quarter']['fund_higher_than_zero_ratio'].iloc[0]
        iq_larger = ret_data['return_distribution_by_zero']['quarter']['index_higher_than_zero_ratio'].iloc[0]
        fa_larger = ret_data['return_distribution_by_zero']['annual']['fund_higher_than_zero_ratio'].iloc[0]
        ia_larger = ret_data['return_distribution_by_zero']['annual']['index_higher_than_zero_ratio'].iloc[0]
        # 大于20%的概率
        fm_larger_20 = len(m_ret[m_ret['fund_monthly_return'] > 0.2]) / len(m_ret)
        im_larger_20 = len(m_ret[m_ret['index_monthly_return'] > 0.2]) / len(m_ret)
        fq_larger_20 = len(q_ret[q_ret['fund_quarter_return'] > 0.2]) / len(q_ret)
        iq_larger_20 = len(q_ret[q_ret['fund_quarter_return'] > 0.2]) / len(q_ret)
        fa_larger_20 = len(a_ret[a_ret['fund_annual_return'] > 0.2]) / len(a_ret)
        ia_larger_20 = len(a_ret[a_ret['fund_annual_return'] > 0.2]) / len(a_ret)
        # 小于-20%的概率
        fm_lower_p20 = len(m_ret[m_ret['fund_monthly_return'] < -0.2]) / len(m_ret)
        im_lower_p20 = len(m_ret[m_ret['index_monthly_return'] < -0.2]) / len(m_ret)
        fq_lower_p20 = len(q_ret[q_ret['fund_quarter_return'] < -0.2]) / len(q_ret)
        iq_lower_p20 = len(q_ret[q_ret['fund_quarter_return'] < -0.2]) / len(q_ret)
        fa_lower_p20 = len(a_ret[a_ret['fund_annual_return'] < -0.2]) / len(a_ret)
        ia_lower_p20 = len(a_ret[a_ret['fund_annual_return'] < -0.2]) / len(a_ret)
        if len(ret_data) > 0:
            # 月收益率
            remark1 = "%s至%s期间，该基金月收益率分布的均值为%s%%。" % (
                start_date, end_date, round(m_mean['fund_monthly_return'] * 100, 2))
            if fm_larger > 0:
                remark1 = remark1 + "大部分收益率分布大于0区域。"
            elif fm_larger <= 0:
                remark1 = remark1 + "大部分收益率分布小于0区域。"
            if fm_larger_20 > 0.05:
                remark1 = remark1 + "月收益率大于20%的占比为{v}%，业绩爆发力强。".format(v=round(fm_larger_20 * 100, 2))
            elif fm_larger_20 == 0:
                remark1 = remark1 + "月收益率均小于20%，业绩爆发力弱。"
            else:
                remark1 = remark1 + "月收益率大于20%的占比为{v}%，业绩爆发力一般。".format(v=round(fm_larger_20 * 100, 2))

            if fm_lower_p20 > 0.05:
                remark1 = remark1 + "月收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(
                    v=round(fm_lower_p20 * 100, 2))
            elif fm_lower_p20 == 0:
                remark1 = remark1 + "月收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark1 = remark1 + "月收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(
                    v=round(fm_lower_p20 * 100, 2))
            # 季收益率
            remark2 = "%s至%s期间，该基金季收益率分布的均值为%s%%。" % (
                start_date, end_date, round(q_mean['fund_quarter_return'] * 100, 2))
            if fq_larger > 0:
                remark2 = remark2 + "大部分收益率分布大于0区域。"
            elif fq_larger <= 0:
                remark2 = remark2 + "大部分收益率分布小于0区域。"
            if fq_larger_20 > 0.10:
                remark2 = remark2 + "季收益率大于20%的占比为{v}%，业绩爆发力强。".format(v=round(fq_larger_20 * 100, 2))
            elif fm_larger_20 == 0:
                remark2 = remark2 + "季收益率均小于20%，业绩爆发力弱。"
            else:
                remark2 = remark2 + "季收益率大于20%的占比为{v}%，业绩爆发力一般。".format(v=round(fq_larger_20 * 100, 2))

            if fq_lower_p20 > 0.10:
                remark2 = remark2 + "季收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(
                    v=round(fq_lower_p20 * 100, 2))
            elif fq_lower_p20 == 0:
                remark2 = remark2 + "季收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark2 = remark2 + "季收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(
                    v=round(fq_lower_p20 * 100, 2))
            # 年收益率
            remark3 = "%s至%s期间，该基金年收益率分布的均值为%s%%。" % (
                start_date, end_date, round(a_mean['fund_annual_return'] * 100, 2))
            if fa_larger > 0:
                remark3 = remark3 + "大部分收益率分布大于0区域。"
            elif fa_larger <= 0:
                remark3 = remark3 + "大部分收益率分布小于0区域。"
            if fa_larger_20 > 0.5:
                remark3 = remark3 + "年收益率大于20%的占比为{v}%，业绩爆发力强。".format(v=round(fa_larger_20 * 100, 2))
            elif fa_larger_20 == 0:
                remark3 = remark3 + "年收益率均小于20%，业绩爆发力弱。"
            else:
                remark3 = remark3 + "年收益率大于20%的占比为{v}%，业绩爆发力一般。".format(v=round(fa_larger_20 * 100, 2))

            if fa_lower_p20 > 0.5:
                remark3 = remark3 + "年收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(
                    v=round(fa_lower_p20 * 100, 2))
            elif fa_lower_p20 == 0:
                remark3 = remark3 + "年收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark3 = remark3 + "年收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(
                    v=round(fa_lower_p20 * 100, 2))
        return [remark1, remark2, remark3]
    else:
        return []


def get_benchmark_return_monthly(fund_innercode, start_date, end_date):
    # 业绩比较基准的月度收益率
    sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
              from jydb.MF_BenchmarkGrowthRate 
              where InnerCode={fund_innercode} and EndDate between '{start_date}' and '{end_date}'
              order by EndDate
    '''
    df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    logger.info(f'[get_benchmark_return_monthly] df: {len(df)}')
    df['year'] = df['EndDate'].dt.year
    df['month'] = df['EndDate'].dt.month
    df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
    df = df.groupby(['year', 'month'])['DailyBenchGR'].sum().reset_index()
    df['index_monthly_return'] = np.exp(df['DailyBenchGR']) - 1
    df = df[['year', 'month', 'index_monthly_return']]
    return df


def get_benchmark_return_quarterly(fund_innercode, start_date, end_date):
    # 业绩比较基准的季度收益率
    sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
              from jydb.MF_BenchmarkGrowthRate 
              where InnerCode={fund_innercode} and EndDate between '{start_date}' and '{end_date}'
    '''
    df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    logger.info(f'[get_benchmark_return_quarterly] df: {len(df)}')
    df['year'] = df['EndDate'].dt.year
    df['quarter'] = df['EndDate'].dt.quarter
    df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
    df = df.groupby(['year', 'quarter'])['DailyBenchGR'].sum().reset_index()
    df['index_quarter_return'] = np.exp(df['DailyBenchGR']) - 1
    df = df[['year', 'quarter', 'index_quarter_return']]
    return df


def get_benchmark_return_yearly(fund_innercode, start_date, end_date):
    # 业绩比较基准的年度收益率
    sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
              from jydb.MF_BenchmarkGrowthRate 
              where InnerCode={fund_innercode} and EndDate between '{start_date}' and '{end_date}'
    '''
    df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    logger.info(f'[get_benchmark_return_yearly] df: {len(df)}')
    df['year'] = df['EndDate'].dt.year
    df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
    df = df.groupby('year')['DailyBenchGR'].sum().reset_index()
    df['index_annual_return'] = np.exp(df['DailyBenchGR']) - 1
    df = df[['year', 'index_annual_return']]
    return df


def get_fund_and_index_monthly_return(fund_innercode, fund_secucode, index_code, start_date, end_date):
    fund_monthly_return = get_fund_monthly_return(fund_secucode, start_date, end_date)
    if not fund_monthly_return.empty:
        # start_date = fund_monthly_return['EndDate'].min().strftime('%Y-%m-%d')
        fund_monthly_return = fund_monthly_return[['EndDate', 'year', 'month', 'fund_monthly_return']]
        if index_code == 'benchmark':
            index_monthly_return = get_benchmark_return_monthly(fund_innercode, start_date, end_date)
            logger.info(f'index_monthly_return: {len(index_monthly_return)}')
        else:
            index_monthly_return = get_index_monthly_return(index_code, start_date, end_date)
            index_monthly_return = index_monthly_return.drop('EndDate', axis=1)
        fund_and_index_monthly_return = pd.merge(fund_monthly_return, index_monthly_return,
                                                 on=['year', 'month'], how='left')
        # fund_and_index_monthly_return = fund_and_index_monthly_return.drop('TradingDay', axis=1)
        fund_and_index_monthly_return = fund_and_index_monthly_return.fillna(0)
        return fund_and_index_monthly_return
    else:
        return pd.DataFrame()


def get_fund_and_index_quarterly_return(fund_innercode, fund_secucode, index_code, start_date, end_date):
    fund_quarterly_return = get_fund_quarterly_return(fund_secucode, start_date, end_date)
    if not fund_quarterly_return.empty:
        # start_date = fund_monthly_return['EndDate'].min().strftime('%Y-%m-%d')
        fund_quarterly_return = fund_quarterly_return[['EndDate', 'year', 'quarter', 'fund_quarter_return']]

        if index_code == 'benchmark':
            index_quarterly_return = get_benchmark_return_quarterly(fund_innercode, start_date, end_date)
            logger.info(f'index_quarterly_return: {len(index_quarterly_return)}')
        else:
            index_quarterly_return = get_index_quarterly_return(index_code, start_date, end_date)
            index_quarterly_return = index_quarterly_return.drop('EndDate', axis=1)
        fund_and_index_quarterly_return = pd.merge(fund_quarterly_return, index_quarterly_return,
                                                   on=['year', 'quarter'], how='left')
        # fund_and_index_monthly_return = fund_and_index_monthly_return.drop('TradingDay', axis=1)
        fund_and_index_quarterly_return = fund_and_index_quarterly_return.fillna(0)
        return fund_and_index_quarterly_return
    else:
        return pd.DataFrame()


def get_fund_and_index_yearly_return(fund_innercode, fund_secucode, index_code, start_date, end_date):
    fund_yearly_return = get_fund_yearly_return(fund_secucode, start_date, end_date)
    if not fund_yearly_return.empty:
        # start_date = fund_monthly_return['EndDate'].min().strftime('%Y-%m-%d')
        fund_yearly_return = fund_yearly_return[['EndDate', 'year', 'fund_annual_return']]

        if index_code == 'benchmark':
            index_yearly_return = get_benchmark_return_yearly(fund_innercode, start_date, end_date)
            logger.info(f'index_yearly_return: {len(index_yearly_return)}')
        else:
            index_yearly_return = get_index_yearly_return(index_code, start_date, end_date)
            index_yearly_return = index_yearly_return.drop('EndDate', axis=1)
        fund_and_index_yearly_return = pd.merge(fund_yearly_return, index_yearly_return, on='year', how='left')
        # fund_and_index_monthly_return = fund_and_index_monthly_return.drop('TradingDay', axis=1)
        fund_and_index_yearly_return = fund_and_index_yearly_return.fillna(0)
        return fund_and_index_yearly_return
    else:
        return pd.DataFrame()


def get_month_start_date(date):
    date = pd.to_datetime(date)
    month_start_date = date if date.is_month_start else date - pd.offsets.MonthBegin()
    return month_start_date


def get_month_end_date(date):
    date = pd.to_datetime(date)
    month_end_date = date if date.is_month_end else date + pd.offsets.MonthEnd()
    return month_end_date


def get_quarter_start_date(date):
    date = pd.to_datetime(date)
    quarter_start_date = date if date.is_quarter_start else date - pd.tseries.offsets.QuarterBegin(startingMonth=1)
    return quarter_start_date


def get_quarter_end_date(date):
    date = pd.to_datetime(date)
    quarter_end_date = date if date.is_quarter_end else date + pd.tseries.offsets.QuarterEnd(startingMonth=3)
    return quarter_end_date


def get_year_start_date(date):
    date = pd.to_datetime(date)
    year_start_date = date if date.is_year_start else date - pd.offsets.YearBegin()
    return year_start_date


def get_year_end_date(date):
    date = pd.to_datetime(date)
    year_end_date = date if date.is_year_end else date + pd.offsets.YearEnd()
    return year_end_date


def get_fund_monthly_return(secucode, start_date, end_date):
    month_start_date = get_month_start_date(start_date)
    month_end_date = get_month_end_date(end_date)
    # fund_codes = get_fund_secucodes([fund_innercode])
    # fund_codes = fund_codes[['InnerCode', 'SecuCode']]
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_codes) == 0:
    #     return pd.DataFrame()
    # funds = fund_codes['SecuCode'].to_list()
    query = """
    SELECT end_date EndDate, year, month, monthly_return fund_monthly_return
    FROM mf_monthly_ret WHERE secucode = '{fund_code}'
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_code=secucode, start_date=month_start_date, end_date=month_end_date)
    fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_monthly_return


def get_fund_quarterly_return(secucode, start_date, end_date):
    quarter_start_date = get_quarter_start_date(start_date)
    quarter_end_date = get_quarter_end_date(end_date)
    # fund_codes = get_fund_secucodes([fund_innercode])
    # fund_codes = fund_codes[['InnerCode', 'SecuCode']]
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_codes) == 0:
    #     return pd.DataFrame()
    # funds = fund_codes['SecuCode'].to_list()
    query = """
    SELECT end_date EndDate, year, quarter, quarterly_return fund_quarter_return
    FROM mf_quarterly_ret WHERE secucode = '{fund_code}'
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_code=secucode, start_date=quarter_start_date, end_date=quarter_end_date)
    fund_quarterly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_quarterly_return


def get_fund_yearly_return(secucode, start_date, end_date):
    year_start_date = get_year_start_date(start_date)
    year_end_date = get_year_end_date(end_date)
    # fund_codes = get_fund_secucodes([fund_innercode])
    # fund_codes = fund_codes[['InnerCode', 'SecuCode']]
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_codes) == 0:
    #     return pd.DataFrame()
    # funds = fund_codes['SecuCode'].to_list()
    query = """
    SELECT end_date EndDate, year, yearly_return fund_annual_return
    FROM mf_yearly_ret WHERE secucode = '{fund_code}'
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_code=secucode, start_date=year_start_date, end_date=year_end_date)
    fund_yearly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_yearly_return


def get_index_monthly_return(index_code, start_date, end_date):
    month_start_date = get_month_start_date(start_date)
    month_end_date = get_month_end_date(end_date)
    query = """
    select end_date EndDate, year, month, monthly_return as index_monthly_return
    from index_monthly_ret
    where index_code = '{index_code}'
    and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
    """.format(index_code=index_code, start_date=month_start_date, end_date=month_end_date)
    index_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return index_monthly_return


def get_index_quarterly_return(index_code, start_date, end_date):
    quarter_start_date = get_quarter_start_date(start_date)
    quarter_end_date = get_quarter_end_date(end_date)
    query = """
    select end_date EndDate, year, quarter, quarterly_return as index_quarter_return
    from index_quarterly_ret
    where index_code = '{index_code}'
    and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
    """.format(index_code=index_code, start_date=quarter_start_date, end_date=quarter_end_date)
    index_quarterly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return index_quarterly_return


def get_index_yearly_return(index_code, start_date, end_date):
    year_start_date = get_year_start_date(start_date)
    year_end_date = get_year_end_date(end_date)
    query = """
    select end_date EndDate, year, yearly_return as index_annual_return
    from index_yearly_ret
    where index_code = '{index_code}'
    and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
    """.format(index_code=index_code, start_date=year_start_date, end_date=year_end_date)
    index_yearly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return index_yearly_return


# def get_index_monthly_return(index_code, start_date, end_date):
#     month_start_date = get_month_start_date(start_date)
#     month_end_date = get_month_end_date(end_date)
#     last_tradingday = get_last_tradingday(month_start_date)
#     month_start_date_last = last_tradingday['EndDate'].iloc[0].strftime('%Y-%m-%d')
#     index_price = get_index_price_from_daily_quote(
#         index_code, month_start_date_last, month_end_date)
#     if not index_price.empty:
#         index_price['year'] = index_price['EndDate'].dt.year
#         index_price['month'] = index_price['EndDate'].dt.month
#         index_price = index_price.drop_duplicates(subset=['year', 'month'], keep='last')
#         index_price['index_monthly_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
#         index_price = index_price.dropna()
#         index_monthly_return = index_price[['EndDate', 'year', 'month', 'index_monthly_return']]
#     else:
#         index_monthly_return = pd.DataFrame(
#             columns=['EndDate', 'year', 'month', 'index_monthly_return'])
#     #    index_monthly_return = index_monthly_return.rename(columns={'EndDate': 'TradingDay'})
#     return index_monthly_return
#

def get_monthly_return_distribution_by_zero(fund_index_return):
    period_list = ['monthly', 'quarter', 'annual']
    # name_list = ['monthly', 'quarter', 'annual']
    return_distribution_zero = {}
    for period, fund_index_period_return in zip(period_list, fund_index_return):
        fund_lower_than_zero_num = len(
            fund_index_period_return[fund_index_period_return['fund_{period}_return'.format(period=period)] <= 0])
        fund_higher_than_zero_num = len(
            fund_index_period_return[fund_index_period_return['fund_{period}_return'.format(period=period)] > 0])
        index_lower_than_zero_num = len(
            fund_index_period_return[fund_index_period_return['index_{period}_return'.format(period=period)] <= 0])
        index_higher_than_zero_num = len(
            fund_index_period_return[fund_index_period_return['index_{period}_return'.format(period=period)] > 0])
        total_num = len(fund_index_period_return)
        fund_lower_than_zero_ratio = fund_lower_than_zero_num / total_num
        fund_higher_than_zero_ratio = fund_higher_than_zero_num / total_num
        index_lower_than_zero_rato = index_lower_than_zero_num / total_num
        index_higher_than_zero_ratio = index_higher_than_zero_num / total_num
        return_distribution_by_zero = pd.DataFrame(
            {'fund_lower_than_zero_num': [fund_lower_than_zero_num],
             'fund_higher_than_zero_num': [fund_higher_than_zero_num],
             'index_lower_than_zero_num': [index_lower_than_zero_num],
             'index_higher_than_zero_num': [index_higher_than_zero_num],
             'fund_lower_than_zero_ratio': [fund_lower_than_zero_ratio],
             'fund_higher_than_zero_ratio': [fund_higher_than_zero_ratio],
             'index_lower_than_zero_ratio': [index_lower_than_zero_rato],
             'index_higher_than_zero_ratio': [index_higher_than_zero_ratio]})
        return_distribution_zero[period] = return_distribution_by_zero
    return return_distribution_zero


def get_monthly_return_distribution(fund_and_index_monthly_return,
                                    fund_index_quarter_return,
                                    fund_index_annual_return):
    fund_monthly_return = (100 * fund_and_index_monthly_return['fund_monthly_return']).tolist()
    index_monthly_return = (100 * fund_and_index_monthly_return['index_monthly_return']).tolist()
    fund_quarter_return = (100 * fund_index_quarter_return['fund_quarter_return']).tolist()
    index_quarter_return = (100 * fund_index_quarter_return['index_quarter_return']).tolist()
    fund_annual_return = (100 * fund_index_annual_return['fund_annual_return']).tolist()
    index_annual_return = (100 * fund_index_annual_return['index_annual_return']).tolist()
    monthly_returns = fund_monthly_return + index_monthly_return
    quarterly_returns = fund_quarter_return + index_quarter_return
    annual_return = fund_annual_return + index_annual_return
    fund_returns = [fund_monthly_return, fund_quarter_return, fund_annual_return]
    index_returns = [index_monthly_return, index_quarter_return, index_annual_return]
    total_returns = [monthly_returns, quarterly_returns, annual_return]
    intervals = ['monthly', 'quarter', 'annual']
    return_distributions = {}
    for j in range(3):
        returns = total_returns[j]
        fund_return = fund_returns[j]
        index_return = index_returns[j]
        interval = intervals[j]
        num_bin = 8
        bin_range = np.int((np.int(np.abs(np.min(returns)) + np.abs(np.max(returns))) + 1) / num_bin) + 1
        bin_lims = np.array([np.int(np.min(returns)) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
        hist1_num, _ = np.histogram(fund_return, bins=bin_lims)
        hist2_num, _ = np.histogram(index_return, bins=bin_lims)
        hist1 = hist1_num / hist1_num.sum()
        hist2 = hist2_num / hist2_num.sum()
        for i in np.arange(num_bin) + 1:
            if hist1[num_bin - i] != 0 or hist2[num_bin - i] != 0:
                break
        if i != 1:
            hist1 = hist1[: - i + 1]
            hist2 = hist2[: - i + 1]
            hist1_num = hist1_num[: - i + 1]
            hist2_num = hist2_num[: - i + 1]
            bin_lims = bin_lims[: - i + 1]
        return_distribution = pd.DataFrame({'fund_return_distribution': list(hist1),
                                            'index_return_distribution': list(hist2),
                                            'fund_return_num': list(hist1_num),
                                            'index_return_num': list(hist2_num)})
        bin_lims = pd.DataFrame({'bin_lims': list(bin_lims / 100)})
        return_distributions['{interval}_return_distribution'.format(interval=interval)] = return_distribution
        return_distributions['{interval}_bin_lims'.format(interval=interval)] = bin_lims
    return return_distributions


def calculate_rolling_returns_server(request_id, type):
    """第一步：确定新收益率起始时间；第二步：计算新收益率"""
    end_date = pd.datetime.today()
    query = """select max(EndDate) maxEndDate from mf_rolling_return"""
    maxEndDate = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['maxEndDate'].iloc[0]
    if maxEndDate:
        start = maxEndDate.strftime('%Y-%m')
    else:
        start = '2012-10'
    year_start = pd.date_range(end_date - pd.DateOffset(months=97), end_date, freq='YS')[-8:][0]
    quarter_start = pd.date_range(end_date - pd.DateOffset(months=25), end_date, freq='QS')[-8:][0]
    month_start = pd.date_range(end_date - pd.DateOffset(months=9), end_date, freq='MS')[-8:][0]
    funds = get_non_monetary_funds()
    fund_secucodes = funds['secucode'].to_list()
    Monthly, Quarter, Annual = [], [], []
    for i in range(int((len(fund_secucodes) - 1) / 1000) + 1):
        sub_funds = fund_secucodes[i * 1000: min((i + 1) * 1000, len(fund_secucodes))]
        query = """select secucode SecuCode, end_date EndDate, monthly_return freq_return
        from mf_monthly_ret where end_date >= '{year}-01-01'
        and secucode in ({funds}) order by secucode, year, month asc""".format(
            year=start[:4], funds=str(sub_funds)[1:-1])
        monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if monthly_return.empty:
            continue
        fund_type = get_first_class_fund_type_by_secucodes(sub_funds).rename(columns={'third_class_type': 'fund_type'})
        monthly_return = monthly_return.merge(fund_type[['SecuCode', 'fund_type']], on='SecuCode', how='left')

        monthly = monthly_return.copy()
        monthly = monthly[monthly['EndDate'] >= month_start]

        quarter = monthly_return.copy()
        quarter['calendar'] = quarter['EndDate'].apply(lambda x: '{y}-{q}'.format(y=x.year, q=x.quarter))
        quarter_origin = quarter.groupby(['SecuCode', 'calendar'])['freq_return'].sum().reset_index()
        quarter_origin2 = quarter.groupby(['SecuCode', 'calendar'])[['fund_type', 'EndDate']].last().reset_index()
        quarter = quarter_origin.merge(quarter_origin2, on=['SecuCode', 'calendar'], how='outer')
        quarter = quarter[quarter['EndDate'] >= quarter_start]

        annual = monthly_return.copy()
        annual['calendar'] = annual['EndDate'].apply(lambda x: x.strftime('%Y'))
        annual_origin = annual.groupby(['SecuCode', 'calendar'])['freq_return'].sum().reset_index()
        annual_origin2 = annual.groupby(['SecuCode', 'calendar'])[['fund_type', 'EndDate']].last().reset_index()
        annual = annual_origin.merge(annual_origin2, on=['SecuCode', 'calendar'], how='outer')
        annual = annual[annual['EndDate'] >= year_start]
        Monthly.append(monthly)
        Quarter.append(quarter)
        Annual.append(annual)
    Monthly = pd.concat(Monthly)
    Monthly['calendar'] = Monthly['EndDate'].apply(lambda x: x.strftime('%Y-%m'))
    Monthly['Freq'] = 30
    all_num = Monthly.groupby(['calendar', 'fund_type'])['SecuCode'].count().rename('all_num').reset_index()
    Monthly = Monthly.merge(all_num, on=['calendar', 'fund_type'], how='left')
    Monthly = Monthly.sort_values(['calendar', 'fund_type', 'freq_return'], ascending=False).reset_index(drop=True)
    Monthly['freq_rank'] = 1
    Monthly['freq_rank'] = Monthly.groupby(['calendar', 'fund_type'])['freq_rank'].apply(lambda x: x.cumsum())

    Quarter = pd.concat(Quarter)
    Quarter['Freq'] = 90
    all_num = Quarter.groupby(['calendar', 'fund_type'])['SecuCode'].count().rename('all_num').reset_index()
    Quarter = Quarter.merge(all_num, on=['calendar', 'fund_type'], how='left')
    Quarter = Quarter.sort_values(['calendar', 'fund_type', 'freq_return'], ascending=False).reset_index(drop=True)
    Quarter['freq_rank'] = 1
    Quarter['freq_rank'] = Quarter.groupby(['calendar', 'fund_type'])['freq_rank'].apply(lambda x: x.cumsum())

    Annual = pd.concat(Annual)
    Annual['Freq'] = 360
    all_num = Annual.groupby(['calendar', 'fund_type'])['SecuCode'].count().rename('all_num').reset_index()
    Annual = Annual.merge(all_num, on=['calendar', 'fund_type'], how='left')
    Annual = Annual.sort_values(['calendar', 'fund_type', 'freq_return'], ascending=False).reset_index(drop=True)
    Annual['freq_rank'] = 1
    Annual['freq_rank'] = Annual.groupby(['calendar', 'fund_type'])['freq_rank'].apply(lambda x: x.cumsum())

    alls = pd.concat([Monthly, Quarter, Annual])
    funds = funds.rename(columns={'secucode': 'SecuCode', 'innercode': 'InnerCode'})
    alls = alls.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    DbHandleUtil.save('mf_rolling_return', alls, 'zhijunfund')
    return 'success'


def get_monthly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date):
    query = """
        select mt.*, mm.mean_return
        from mf_monthly_ret_mean mm join
        (select mr.end_date, mr.year, mr.month, mr.monthly_return, mk.rank_num, mk.rank_all_num, mk.fund_type
        from mf_monthly_ret mr
        left join mf_monthly_ret_ranking mk
        on mr.secucode = mk.secucode
        and mr.year = mk.year
        and mr.month = mk.month
        where mr.secucode = '%s' and mr.end_date <= '%s'
        order by mr.end_date desc) mt 
        on mm.year = mt.year 
        and mm.month = mt.month
        and mm.fund_type = mt.fund_type
    """ % (fund_secucode, end_date)
    monthly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    monthly_ret = monthly_ret.sort_values(by='end_date')
    fund_types = get_fund_hist_types([fund_secucode])
    fund_types = fund_types.sort_values(by='start_date')
    monthly_ret = pd.merge_asof(monthly_ret, fund_types[['start_date', 'third_class_type']],
                                left_on='end_date', right_on='start_date', direction='backward')

    change_info = get_fund_change_by_code(fund_innercode)
    if not change_info.empty:
        change_info['year'] = change_info['StartDate'].dt.year
        change_info['month'] = change_info['StartDate'].dt.month
    else:
        change_info = pd.DataFrame(columns=['StartDate', 'year', 'month'])
    change_info = change_info[['StartDate', 'year', 'month']]
    monthly_ret = monthly_ret.merge(change_info, on=['year', 'month'], how='left')

    monthly_ret.loc[~monthly_ret['StartDate'].isnull(), 'mean_return'] = np.nan
    monthly_ret.loc[~monthly_ret['StartDate'].isnull(), 'rank_num'] = np.nan
    monthly_ret.loc[~monthly_ret['StartDate'].isnull(), 'rank_all_num'] = np.nan

    fund_monthly_ret = monthly_ret[
        ['end_date', 'year', 'month', 'monthly_return', 'rank_num', 'rank_all_num', 'mean_return']]
    fund_monthly_ret = fund_monthly_ret.sort_values(by='end_date', ascending=False)
    fund_monthly_ret = fund_monthly_ret.rename(
        columns={'mean_return': '同类平均({fund_type})'.format(fund_type=fund_type)})

    if fund_monthly_ret.empty:
        return pd.DataFrame()
    max_date = fund_monthly_ret['end_date'].max()
    max_date = get_month_end_date(max_date)

    if index_code == 'benchmark':
        # 业绩比较基准的月度收益率
        sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate <= '{max_date}'
        '''
        df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        logger.info(f'df: {len(df)}')
        df['year'] = df['EndDate'].dt.year
        df['month'] = df['EndDate'].dt.month
        df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
        df = df.groupby(['year', 'month'])['DailyBenchGR'].sum().reset_index()
        df[index_code] = np.exp(df['DailyBenchGR']) - 1
        index_return = df[['year', 'month', index_code]]
        logger.info(f'index_return: {len(index_return)}')
    else:
        query = """
            select year, month, monthly_return as '%s'
            from index_monthly_ret
            where index_code = '%s'
            and end_date <= '%s'
            order by end_date desc
            """ % (index_code, index_code, max_date)
        index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    fund_monthly_ret = fund_monthly_ret.merge(index_return, on=['year', 'month'], how='left')
    fund_monthly_ret['同类排名'] = fund_monthly_ret['rank_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) + \
                               '|' + fund_monthly_ret['rank_all_num'].apply(
        lambda x: '--' if np.isnan(x) else str(int(x)))
    fund_monthly_ret['date'] = fund_monthly_ret['year'].apply(lambda x: str(int(x))) + '-' + \
                               fund_monthly_ret['month'].apply(lambda x: str(int(x)))
    fund_monthly_ret.loc[fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.25)
                         & (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.5)
                         & (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_monthly_ret = fund_monthly_ret.drop(['end_date', 'year', 'month', 'rank_num', 'rank_all_num'],
                                             axis=1)
    fund_monthly_ret = fund_monthly_ret.rename(columns={'monthly_return': '阶段涨幅', '000300': '沪深300',
                                                        'H11001': '中证全债', 'quartile': '四分位排名'})
    fund_monthly_ret = fund_monthly_ret.set_index('date')
    rolling_returns = fund_monthly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


def get_quarterly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date):
    query = """
        select mt.*, mm.mean_return
        from mf_quarterly_ret_mean mm join
        (select mr.end_date, mr.year, mr.quarter, mr.quarterly_return, mk.rank_num, mk.rank_all_num, mk.fund_type
        from mf_quarterly_ret mr
        left join mf_quarterly_ret_ranking mk
        on mr.secucode = mk.secucode
        and mr.year = mk.year
        and mr.quarter = mk.quarter
        where mr.secucode = '%s' and mr.end_date <= '%s'
        order by mr.end_date desc) mt 
        on mm.year = mt.year 
        and mm.quarter = mt.quarter
        and mm.fund_type = mt.fund_type
    """ % (fund_secucode, end_date)
    quarterly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    quarterly_ret = quarterly_ret.sort_values(by='end_date')
    fund_types = get_fund_hist_types([fund_secucode])
    fund_types = fund_types.sort_values(by='start_date')
    quarterly_ret = pd.merge_asof(quarterly_ret, fund_types[['start_date', 'third_class_type']],
                                  left_on='end_date', right_on='start_date', direction='backward')

    change_info = get_fund_change_by_code(fund_innercode)
    if not change_info.empty:
        change_info['year'] = change_info['StartDate'].dt.year
        change_info['quarter'] = change_info['StartDate'].dt.quarter
    else:
        change_info = pd.DataFrame(columns=['StartDate', 'year', 'quarter'])
    change_info = change_info[['StartDate', 'year', 'quarter']]
    quarterly_ret = quarterly_ret.merge(change_info, on=['year', 'quarter'], how='left')

    quarterly_ret.loc[~quarterly_ret['StartDate'].isnull(), 'mean_return'] = np.nan
    quarterly_ret.loc[~quarterly_ret['StartDate'].isnull(), 'rank_num'] = np.nan
    quarterly_ret.loc[~quarterly_ret['StartDate'].isnull(), 'rank_all_num'] = np.nan

    fund_quarterly_ret = quarterly_ret[
        ['end_date', 'year', 'quarter', 'quarterly_return', 'rank_num', 'rank_all_num', 'mean_return']]
    fund_quarterly_ret = fund_quarterly_ret.sort_values(by='end_date', ascending=False)
    fund_quarterly_ret = fund_quarterly_ret.rename(
        columns={'mean_return': '同类平均({fund_type})'.format(fund_type=fund_type)})

    if fund_quarterly_ret.empty:
        return pd.DataFrame()
    max_date = fund_quarterly_ret['end_date'].max()
    max_date = get_quarter_end_date(max_date)

    if index_code == 'benchmark':
        # 业绩比较基准的季度收益率
        sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate <= '{max_date}'
        '''
        df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        logger.info(f'df: {len(df)}')
        df['year'] = df['EndDate'].dt.year
        df['quarter'] = df['EndDate'].dt.quarter
        df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
        df = df.groupby(['year', 'quarter'])['DailyBenchGR'].sum().reset_index()
        df[index_code] = np.exp(df['DailyBenchGR']) - 1
        index_return = df[['year', 'quarter', index_code]]
        logger.info(f'index_return: {len(index_return)}')
    else:
        query = """
            select year, quarter, quarterly_return as '%s'
            from index_quarterly_ret
            where index_code = '%s'
            and end_date <= '%s'
            order by end_date desc
            """ % (index_code, index_code, max_date)
        index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    fund_quarterly_ret = fund_quarterly_ret.merge(index_return, on=['year', 'quarter'], how='left')
    fund_quarterly_ret['同类排名'] = fund_quarterly_ret['rank_num'].apply(
        lambda x: '--' if np.isnan(x) else str(int(x))) + \
                                 '|' + fund_quarterly_ret['rank_all_num'].apply(
        lambda x: '--' if np.isnan(x) else str(int(x)))
    fund_quarterly_ret['date'] = fund_quarterly_ret['year'].apply(lambda x: str(int(x))) + '-' + \
                                 fund_quarterly_ret['quarter'].apply(lambda x: str(int(x)))
    fund_quarterly_ret.loc[fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.25)
                           & (fund_quarterly_ret['rank_num'] / fund_quarterly_ret[
        'rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.5)
                           & (fund_quarterly_ret['rank_num'] / fund_quarterly_ret[
        'rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_quarterly_ret = fund_quarterly_ret.drop(['end_date', 'year', 'quarter', 'rank_num', 'rank_all_num'],
                                                 axis=1)
    fund_quarterly_ret = fund_quarterly_ret.rename(columns={'quarterly_return': '阶段涨幅', '000300': '沪深300',
                                                            'H11001': '中证全债', 'quartile': '四分位排名'})
    fund_quarterly_ret = fund_quarterly_ret.set_index('date')
    rolling_returns = fund_quarterly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


def get_yearly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date):
    query = """
        select mt.*, mm.mean_return
        from mf_yearly_ret_mean mm join
        (select mr.end_date, mr.year, mr.yearly_return, mk.rank_num, mk.rank_all_num, mk.fund_type
        from mf_yearly_ret mr
        left join mf_yearly_ret_ranking mk
        on mr.secucode = mk.secucode
        and mr.year = mk.year
        where mr.secucode = '%s' and mr.end_date <= '%s'
        order by mr.end_date desc) mt 
        on mm.year = mt.year 
        and mm.fund_type = mt.fund_type
    """ % (fund_secucode, end_date)
    yearly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    yearly_ret = yearly_ret.sort_values(by='end_date')
    fund_types = get_fund_hist_types([fund_secucode])
    fund_types = fund_types.sort_values(by='start_date')
    yearly_ret = pd.merge_asof(yearly_ret, fund_types[['start_date', 'third_class_type']],
                               left_on='end_date', right_on='start_date', direction='backward')

    change_info = get_fund_change_by_code(fund_innercode)
    if not change_info.empty:
        change_info['year'] = change_info['StartDate'].dt.year
    else:
        change_info = pd.DataFrame(columns=['StartDate', 'year'])
    change_info = change_info[['StartDate', 'year']]
    yearly_ret = yearly_ret.merge(change_info, on=['year'], how='left')

    yearly_ret.loc[~yearly_ret['StartDate'].isnull(), 'mean_return'] = np.nan
    yearly_ret.loc[~yearly_ret['StartDate'].isnull(), 'rank_num'] = np.nan
    yearly_ret.loc[~yearly_ret['StartDate'].isnull(), 'rank_all_num'] = np.nan

    fund_yearly_ret = yearly_ret[
        ['end_date', 'year', 'yearly_return', 'rank_num', 'rank_all_num', 'mean_return']]
    fund_yearly_ret = fund_yearly_ret.sort_values(by='end_date', ascending=False)
    fund_yearly_ret = fund_yearly_ret.rename(
        columns={'mean_return': '同类平均({fund_type})'.format(fund_type=fund_type)})

    if fund_yearly_ret.empty:
        return pd.DataFrame()
    max_date = fund_yearly_ret['end_date'].max()
    max_date = get_year_end_date(max_date)

    if index_code == 'benchmark':
        # 业绩比较基准的年度收益率
        sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate <= '{max_date}'
        '''
        df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        logger.info(f'df: {len(df)}')
        df['year'] = df['EndDate'].dt.year
        df['DailyBenchGR'] = np.log(df['DailyBenchGR'] + 1)
        df = df.groupby('year')['DailyBenchGR'].sum().reset_index()
        df[index_code] = np.exp(df['DailyBenchGR']) - 1
        index_return = df[['year', index_code]]
        logger.info(f'index_return: {len(index_return)}')
    else:
        query = """
            select year, yearly_return as '%s'
            from index_yearly_ret
            where index_code = '%s'
            and end_date <= '%s'
            order by end_date desc
            """ % (index_code, index_code, max_date)
        index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    fund_yearly_ret = fund_yearly_ret.merge(index_return, on='year', how='left')
    fund_yearly_ret['同类排名'] = fund_yearly_ret['rank_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) + \
                              '|' + fund_yearly_ret['rank_all_num'].apply(
        lambda x: '--' if np.isnan(x) else str(int(x)))
    fund_yearly_ret.loc[fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.25)
                        & (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.5)
                        & (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_yearly_ret = fund_yearly_ret.drop(['end_date', 'rank_num', 'rank_all_num'], axis=1)
    fund_yearly_ret = fund_yearly_ret.rename(columns={'yearly_return': '阶段涨幅', '000300': '沪深300', 'H11001': '中证全债',
                                                      'quartile': '四分位排名'})
    fund_yearly_ret['year'] = fund_yearly_ret['year'].astype('str')
    fund_yearly_ret = fund_yearly_ret.set_index('year')
    rolling_returns = fund_yearly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


def get_fund_type_orig_by_date(secucode, end_date):
    try:
        query = """
        select ft.secucode, ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft join (
        select secucode, max(start_date) start_date
        from fund_hist_type
        where secucode = '%s'
        and start_date < '%s'
        and first_class_code != 18) m 
        on ft.secucode = m.secucode
        and ft.start_date = m.start_date
        """ % (secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_rolling_returns(request_id, type, fund_innercode, index_code, freq, end_date):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    fund_type = get_fund_type_orig_by_date(fund_secucode, end_date)
    if fund_type.empty:
        return pd.DataFrame()
    # fund_type = fund_type['third_class_type'].iloc[0]
    # first_class_type = fund_type['first_class_type'].iloc[0]
    fund_type = fund_type['third_class_type'].iloc[0]

    # 20250821 注释下面代码，根据传入index_code参数值确定是否为基金的业绩比较基准或其他指数
    # if first_class_type == '债券基金':
    #     index_code = 'H11001'
    # else:
    #     index_code = '000300'

    if freq == 'monthly':
        rolling_returns = get_monthly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date)
    elif freq == 'quarter':
        rolling_returns = get_quarterly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date)
    else:
        rolling_returns = get_yearly_rolling_returns(fund_secucode, fund_innercode, fund_type, index_code, end_date)
    return rolling_returns


# def get_rolling_returns(request_id, type, fund_innercode, index_code, freq):
#     fund_type = get_first_class_fund_type([fund_innercode])['first_class_type'].iloc[0]
#     if fund_type == '债券型':
#         index_code = 'H11001'
#     else:
#         index_code = '000300'
#     end_date = pd.offsets.date.today()
#     if freq == 'annual':
#         dates = pd.date_range(end_date - pd.DateOffset(months=97), end_date, freq='YS')
#         freq0 = 360
#     elif freq == 'quarter':
#         dates = pd.date_range(end_date - pd.DateOffset(months=25), end_date, freq='QS')
#         freq0 = 90
#     else:  # freq == 'monthly'
#         dates = pd.date_range(end_date - pd.DateOffset(months=9), end_date, freq='MS')
#         freq0 = 30
#     query = """select calendar, freq_return, freq_rank, all_num, fund_type from mf_rolling_return
#     where InnerCode = {code} and Freq = {freq} order by EndDate desc limit 8""".format(code=fund_innercode, freq=freq0)
#     rolling_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     if rolling_returns.empty:
#         return pd.DataFrame()
#
#     def date_calendar(d):
#         d = pd.to_datetime(d)
#         if freq == 'monthly':
#             c = d.strftime('%Y-%m')
#         elif freq == 'quarter':
#             c = '{y}-{q}'.format(y=d.year, q=d.quarter)
#         else:
#             c = d.strftime('%Y')
#         return c
#     # 每月第一个交易日，每个季度第一个交易日，每年第一个交易日，要特殊对待
#     if max(rolling_returns['calendar']) < date_calendar(end_date):
#         start = dates[-9]
#     else:
#         start = dates[-8]
#     rolling_returns['freq_return'] = np.exp(rolling_returns['freq_return']) - 1
#     rolling_returns.loc[rolling_returns['freq_rank'] / rolling_returns['all_num'] <= 0.25, 'Quartile'] = 4
#     rolling_returns.loc[(rolling_returns['freq_rank'] / rolling_returns['all_num'] > 0.25)
#                         & (rolling_returns['freq_rank'] / rolling_returns['all_num'] <= 0.5), 'Quartile'] = 3
#     rolling_returns.loc[(rolling_returns['freq_rank'] / rolling_returns['all_num'] > 0.5)
#                         & (rolling_returns['freq_rank'] / rolling_returns['all_num'] <= 0.75), 'Quartile'] = 2
#     rolling_returns.loc[(rolling_returns['freq_rank'] / rolling_returns['all_num'] > 0.75), 'Quartile'] = 1
#     query = """select end_date date, growth_rate '{column}' from index_daily_quote where index_code = '{code}'
#     and end_date >= '{start}'""".format(code=index_code, start=start, column=index_code)
#     index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     query = """select TradingDay, complex_return class_return from fund_class_index where class_type = '{ft}'
#     and TradingDay >= '{start}'""".format(ft=rolling_returns['fund_type'].iloc[0], start=start)
#     class_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     index_return['calendar'] = index_return['date'].apply(date_calendar)
#     class_return['calendar'] = class_return['TradingDay'].apply(date_calendar)
#     index_returns = index_return.groupby('calendar')[index_code].apply(lambda x: (x + 1).prod() - 1).reset_index()
#     rolling_returns = rolling_returns.merge(index_returns, on='calendar', how='outer')
#     class_returns = class_return.groupby('calendar')['class_return'].apply(lambda x: (x + 1).prod() - 1).reset_index()
#     rolling_returns = rolling_returns.merge(class_returns, on='calendar', how='outer')
#     rolling_returns['rank'] = rolling_returns['freq_rank'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) \
#         + '|' + rolling_returns['all_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x)))
#     rolling_returns['Quartile'] = rolling_returns['Quartile'].apply(lambda x: x if np.isnan(x) else int(x))
#     rolling_returns = rolling_returns[
#         ['calendar', 'freq_return', 'class_return', index_code, 'rank', 'Quartile']].rename(
#         columns={'freq_return': '阶段涨幅', 'class_return': '同类平均({class0})'.format(class0=fund_type),
#                  '000300': '沪深300', 'H11001': '中证全债', 'rank': '同类排名', 'Quartile': '四分位排名'}
#     ).set_index('calendar').sort_index(ascending=False)
#     rolling_returns = rolling_returns.dropna(subset=['阶段涨幅'])
#     rolling_returns = rolling_returns.T.reset_index().rename(columns={'index': 'fund_type'})
#     rolling_returns = dict(rolling_returns)
#     rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
#     rolling_returns['sort'] = list(rolling_returns.keys())
#     logger.info(rolling_returns)
#     return rolling_returns


# %%
def get_fund_index_interval_return(request_id, type, fund_innercode, index_code, end_date):
    fund_return = get_fund_complex_return(fund_innercode)
    if fund_return.empty:
        return pd.DataFrame()
    fund_return = fund_return[fund_return['EndDate'] <= end_date]
    if len(fund_return) == 0:
        return pd.DataFrame()
    start_date = fund_return['EndDate'].iloc[0]
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    index_return = get_index_return(index_price)
    class_return = get_class_complex_return(fund_innercode, start_date, end_date)
    fund_index_return = fund_return.merge(index_return[['EndDate', 'log_return']], on='EndDate', how='outer')
    fund_index_return = fund_index_return.merge(class_return, on='EndDate', how='outer')
    fund_index_return = fund_index_return.fillna(0).sort_values('EndDate').reset_index(drop=True)

    end_date = pd.to_datetime(end_date)
    fund_end_date = fund_return.iloc[-1]['EndDate']
    end_date = min(end_date, fund_end_date)
    fund_index_return = fund_index_return[fund_index_return['EndDate'] <= end_date]
    year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
    one_month_before = end_date + relativedelta(months=-1)
    three_months_before = end_date + relativedelta(months=-3)
    six_months_before = end_date + relativedelta(months=-6)
    one_year_before = end_date + relativedelta(years=-1)
    three_years_before = end_date + relativedelta(years=-3)
    five_years_before = end_date + relativedelta(years=-5)

    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years', 'since_founded']
    start_list = [year_start, one_month_before, three_months_before,
                  six_months_before, one_year_before, three_years_before,
                  five_years_before, start_date]
    fund_index_interval_returns = list()
    for start_name, start in zip(start_names, start_list):
        fund_index_interval_daily_return = fund_index_return[fund_index_return['EndDate'] >= start]
        time_start = fund_index_interval_daily_return['EndDate'].min()
        fund_index_interval_daily_return.loc[
            fund_index_interval_daily_return['EndDate'] == time_start,
            ['complex_log_return', 'log_return', 'class_complex_return']] = 0
        if fund_index_interval_daily_return.empty:
            fund_index_interval_returns.append([start_name] + [np.nan, np.nan])
            continue
        fund_index_interval_daily_return = fund_index_interval_daily_return.fillna(0)
        fund_index_interval_return = (np.exp(fund_index_interval_daily_return[
                                                 ['complex_log_return', 'log_return',
                                                  'class_complex_return']].sum()) - 1).to_list()
        fund_index_interval_returns.append([start_name] + fund_index_interval_return)
    interval_returns = pd.DataFrame(
        fund_index_interval_returns,
        columns=['intervals', 'fund_interval_returns', 'index_interval_returns', 'class_interval_returns'])
    return {'interval_returns': interval_returns, 'start': start_date.strftime('%Y-%m-%d')}


def get_class_complex_return(fund, start, end):
    query = """select third_class_type first_class_type from fund_type_orig where innercode = {fund}""".format(
        fund=fund)
    class_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).drop_duplicates()['first_class_type'].iloc[0]
    query = """select TradingDay EndDate, LOG(complex_return + 1) class_complex_return from fund_class_index
    where TradingDay >= '{start}' and TradingDay <= '{end}' and class_type = '{class_type}'""".format(
        start=start, end=end, class_type=class_type)
    class_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return class_return


def get_fund_latest_nv_day(request_id, type, fund_innercode):
    query = """
    SELECT max(end_date) as maxEndDate
    FROM mf_return
    WHERE innercode = {InnerCode}
    """.format(InnerCode=fund_innercode)
    fund_latest_nv_day = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_latest_nv_day = fund_latest_nv_day.iloc[0]['maxEndDate'].strftime('%Y-%m-%d')
    return fund_latest_nv_day


def get_fund_complex_return(fund_innercode):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]

    query = """
        SELECT end_date EndDate, complex_log_return
        FROM mf_return
        WHERE secucode = '%s'
        order by end_date asc
        """ % (fund_secucode)
    fund_return_all = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return fund_return_all


def get_maximum_drawdown_1(secucode):
    query = """SELECT mm.secucode SecuCode, mm.end_date EndDate,  
            maximum_drawdown_thisyear, maximum_drawdown_1, maximum_drawdown_3,    
            maximum_drawdown_6, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60, 
            mm.fund_type
    FROM mf_maximum_drawdown mm join 
    (select fund_type, end_date from mf_maximum_drawdown where secucode = '%s' order by end_date desc limit 1) ft 
    on mm.end_date = ft.end_date
    and mm.fund_type = ft.fund_type""" % (secucode)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# %%
def get_fund_maximum_drawdown_by_date(secucode, end_date):
    query = """
    SELECT secucode SecuCode, end_date EndDate, 
    maximum_drawdown_thisyear, maximum_drawdown_1, maximum_drawdown_3,    
    maximum_drawdown_6, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60, maximum_drawdown_all,
    maximum_drawdown_week, maximum_drawdown_120,  maximum_drawdown_84,rank_week, rank_120, rank_84, 
    rank_thisyear, rank_1, rank_3, rank_6, rank_12, rank_36, rank_all_num_week,
    rank_60, rank_all_num_thisyear, rank_all_num_1, rank_all_num_120, rank_all_num_84,
    rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_36, rank_all_num_60, fund_type
    FROM mf_maximum_drawdown
    where secucode = '%s'
    and end_date <= '%s'
    order by end_date desc 
    limit 1
    """ % (secucode, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 业绩比较基准-区间最大回撤
def get_benchmark_interval_drawdown(df, end_date):
    # df: EndDate, DailyBenchGR
    # 返回字段： maximum_drawdown, period
    df_result = pd.DataFrame({'period': ['0', '0p25', '1', '3', '6', '12', '36', '60', '84', '120', 'all']})

    year_start_date = end_date if end_date.is_year_start else end_date - pd.offsets.YearBegin()
    week_start_date = end_date - relativedelta(days=end_date.weekday())
    start_dates = [year_start_date, week_start_date]
    for i in [1, 3, 6, 12, 36, 60, 84, 120]:
        start_dates.append(end_date - relativedelta(months=i) + relativedelta(days=1))

    interval_mdd = []
    end_min = df['EndDate'].min()
    for start_date in start_dates:
        if start_date < end_min:
            interval_mdd.append(None)
            continue
        df_tmp = df[df['EndDate'] >= start_date]
        df_tmp = df_tmp.sort_values('EndDate')
        s = pd.concat([pd.Series(0), df_tmp['DailyBenchGR']], ignore_index=True)
        s = np.log(s + 1)
        s_cumsum = s.cumsum()
        mdd = (np.exp(s_cumsum - np.maximum.accumulate(s_cumsum)) - 1).min()
        interval_mdd.append(mdd)

    # 基金成立以来，基准的最大回撤
    df = df.sort_values('EndDate')
    s = pd.concat([pd.Series(0), df['DailyBenchGR']], ignore_index=True)
    s = np.log(s + 1)
    s_cumsum = s.cumsum()
    mdd_all = (np.exp(s_cumsum - np.maximum.accumulate(s_cumsum)) - 1).min()
    interval_mdd.append(mdd_all)

    df_result['maximum_drawdown'] = interval_mdd
    return df_result


def get_fund_and_index_interval_maximum_drawdown(request_id, type, fund_innercode, index_code, end_date):
    fund_periods = get_fund_period(request_id, type, fund_innercode, end_date)
    if len(fund_periods) == 0:
        return pd.DataFrame()
    fund_periods = fund_periods['fund_period']
    start = fund_periods[fund_periods['period_name'] == 'since_founded']['start_date'].iloc[0]
    end = fund_periods[fund_periods['period_name'] == 'since_founded']['end_date'].iloc[0]
    start = get_last_tradingday_before_date(start)
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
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
    fund_rev_all = get_fund_maximum_drawdown_by_date(fund_secucode, end_date)
    if fund_rev_all.empty:
        return pd.DataFrame()
    fund_type = fund_rev_all['fund_type'].iloc[0]
    date = fund_rev_all['EndDate'].iloc[0]

    # 20250822
    if index_code == 'benchmark':  # 业绩比较基准
        sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate between '{start}' and '{end}'
        '''
        df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        index_drawdowns = get_benchmark_interval_drawdown(df, date)
    else:
        # 指数回撤
        index_drawdowns = get_index_indicator_by_date(index_code=index_code, indicator='maximum_drawdown', end_date=date)
    index_drawdowns = index_drawdowns[~index_drawdowns['period'].isin(['24'])]
    index_drawdowns['intervals'] = index_drawdowns.period.map(index_dict)
    index_drawdowns = index_drawdowns.rename(columns={'maximum_drawdown': 'index_interval_mdds'})
    index_drawdowns = index_drawdowns[['intervals', 'index_interval_mdds']]

    if index_code != 'benchmark':
        index_drawdowns['since_founded'] = get_index_max_down_period_all(index_code, '2000-01-01', end_date)
    index_drawdowns['index_interval_mdds'] = index_drawdowns['index_interval_mdds']
    index_drawdowns = index_drawdowns.reset_index(level=0, drop=True)

    # 同类平均
    fund_drawdown_avg = get_indicator_mean_by_date(fund_type=fund_type, indicator='maximum_drawdown', end_date=date)
    fund_drawdown_avg = fund_drawdown_avg[~fund_drawdown_avg['period'].isin(['24'])]
    fund_drawdown_avg['intervals'] = fund_drawdown_avg.period.map(column_dict)
    fund_drawdown_avg = fund_drawdown_avg.rename(columns={'maximum_drawdown': 'class_interval_mdds'})
    fund_drawdown_avg = fund_drawdown_avg[['intervals', 'class_interval_mdds']]
    fund_drawdown_avg['class_interval_mdds'] = -fund_drawdown_avg['class_interval_mdds']
    # 该基金
    fund_drawdown = fund_rev_all[fund_rev_all['SecuCode'] == fund_secucode].reset_index(level=0, drop=True)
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
    # dfs = [fund_drawdown, fund_drawdown_avg, index_drawdowns]
    drawdowns = reduce(lambda left, right: pd.merge(left, right, on=['intervals'], how='outer'), dfs)
    return {'interval_mdds': drawdowns, 'start': date.strftime('%Y-%m-%d')}


def get_index_max_down_period_all(index_code, start_date, end_date):
    indx_data = get_index_close_price(index_code, start_date, end_date).dropna(axis=0, how='any')
    indx_data['log_return'] = np.log(indx_data['close'] / indx_data['close'].shift(1))
    indx_maximum_drawdown = calculate_maximum_drawdown(indx_data['log_return'])
    return indx_maximum_drawdown


# def get_fund_and_index_interval_maximum_drawdown(request_id, type, fund_innercode, index_code):
#     end_date = pd.datetime.today()
#     fund_return = get_fund_complex_return(fund_innercode)
#     if fund_return.empty:
#         return pd.DataFrame()
#     start_date = fund_return['EndDate'].iloc[0]
#     index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
#     index_return = get_index_return(index_price)
#     all_returns = fund_return.merge(
#         index_return[['EndDate', 'log_return']], on='EndDate', how='outer')
#     all_returns = all_returns.fillna(0).sort_values('EndDate').reset_index(drop=True)
#
#     end_date = pd.to_datetime(end_date)
#     fund_end_date = fund_return.iloc[-1]['EndDate']
#     end_date = min(end_date, fund_end_date)
#     all_returns = all_returns[all_returns['EndDate'] <= end_date]
#     year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
#     one_month_before = end_date + relativedelta(months=-1)
#     three_months_before = end_date + relativedelta(months=-3)
#     six_months_before = end_date + relativedelta(months=-6)
#     one_year_before = end_date + relativedelta(years=-1)
#     three_years_before = end_date + relativedelta(years=-3)
#     five_years_before = end_date + relativedelta(years=-5)
#
#     start_names = ['year_start', 'one_month', 'three_months', 'six_months',
#                    'one_year', 'three_years', 'five_years']
#     start_list = [year_start, one_month_before, three_months_before,
#                   six_months_before, one_year_before, three_years_before,
#                   five_years_before, start_date]
#     all_interval_mdds = list()
#     for start_name, start in zip(start_names, start_list):
#         all_interval_daily_return = all_returns[all_returns['EndDate'] >= start]
#         all_interval_daily_return.loc[all_interval_daily_return['EndDate'] == start,
#                                       ['complex_log_return', 'log_return']] = 0
#         if all_interval_daily_return.empty:
#             all_interval_mdds.append([start_name] + [np.nan, np.nan])
#             continue
#         all_interval_drawdown = get_dynamic_drawdown(all_interval_daily_return, asset_type='fund_index')
#         all_interval_mdd = all_interval_drawdown[['fund', 'index']].min().to_list()
#         all_interval_mdds.append([start_name] + all_interval_mdd)
#     interval_mdds = pd.DataFrame(all_interval_mdds, columns=['intervals', 'fund_interval_mdds',
#                                                              'index_interval_mdds'])
#     start_index_list = {'year_start': 'maximum_drawdown_thisyear', 'one_month': 'maximum_drawdown_1',
#                         'three_months': 'maximum_drawdown_3', 'six_months': 'maximum_drawdown_6',
#                         'one_year': 'maximum_drawdown_12', 'three_years': 'maximum_drawdown_36',
#                         'five_years': 'maximum_drawdown_60'}
#     class_drawdowns = pd.DataFrame()
#     for start_name, start_index in start_index_list.items():
#         query = """SELECT AVG({start_index}) class_interval_mdds from mf_maximum_drawdown where end_date = (
#         select max(end_date) from mf_maximum_drawdown) and {start_index} is not null and fund_type = (
#         select distinct ft.first_class_type from fund_type ft join fund_information fi
#         on ft.secucode = fi.secucode where fi.innercode = {code})""".format(
#             code=fund_innercode, start_index=start_index)
#         class_drawdown = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         class_drawdown = class_drawdown[~class_drawdown['class_interval_mdds'].isnull()]
#         if class_drawdown.empty:
#             continue
#         class_drawdown.index = [start_name]
#         class_drawdowns = class_drawdowns.append(class_drawdown)
#     if not class_drawdowns.empty:
#         interval_mdds = interval_mdds.merge((- class_drawdowns).reset_index().rename(columns={'index': 'intervals'}),
#                                         on='intervals', how='left')
#     return {'interval_mdds': interval_mdds, 'start': start_date.strftime('%Y-%m-%d')}


def get_last_nv_date_by_date(secucode, end_date):
    try:
        query = """
        select end_date
        from mf_return 
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_first_nv_date_by_date(secucode, end_date):
    try:
        query = """
        select end_date
        from mf_return 
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date  
        limit 1
        """ % (secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_rolling_mdds(request_id, type, fund_innercode, index_code, freq, end_date):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    date = get_last_nv_date_by_date(fund_secucode, end_date)
    start = get_first_nv_date_by_date(fund_secucode, end_date)
    if date.empty:
        return pd.DataFrame()
    end_date = date['end_date'].iloc[0]
    start_date = start['end_date'].iloc[0]
    # if freq == 'annual':
    #     start_date = pd.date_range(start, end_date, freq='YS')[0]
    # elif freq == 'quarter':
    #     start_date = pd.date_range(start, end_date, freq='QS')[0]
    # else:  # freq == 'monthly'
    #     start_date = pd.date_range(start, end_date, freq='MS')[0]
    fund_return = get_period_complex_return(fund_innercode, start_date, end_date)
    if fund_return.empty:
        return pd.DataFrame()

    if index_code == 'benchmark':  # 业绩比较基准
        sql = f'''select EndDate, LOG(DailyBenchGR/100 + 1) as log_return
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate between '{start_date}' and '{end_date}'
        '''
        index_return = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        logger.info(f'index_return: {len(index_return)}')
    else:
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        index_return = get_index_return(index_price)

    query = """select TradingDay EndDate, LOG(complex_return + 1) class from fund_class_index
    where class_type = (select distinct third_class_type from fund_type_orig where innercode = {code})
    and TradingDay >= '{start}' and TradingDay <= '{end}'""".format(code=fund_innercode, start=start_date, end=end_date)
    class_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_class_return = index_return[['EndDate', 'log_return']].merge(class_return, on='EndDate', how='outer')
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
    all_returns = all_returns.groupby('calendar')[['EndDate', 'fund', 'index', 'class']].apply(get_rolling_mdd)
    return all_returns.sort_index(ascending=False).reset_index()


def get_rolling_mdd(asset_return):
    start = asset_return['EndDate'].min()
    start = start + relativedelta(days=-1)
    if asset_return['fund'].isna().all():
        interval_mdd = pd.Series({'fund': np.nan})
        # asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
        all_interval_drawdown = get_dynamic_drawdown_new(asset_return)
        all_interval_mdd = all_interval_drawdown[['index', 'class']].min()
        all_interval_mdd = interval_mdd.append(all_interval_mdd)
    else:
        start_df = pd.DataFrame({'EndDate': [start], 'index': [0], 'class': [0], 'fund': [0]})
        asset_return = asset_return.append(start_df)
        asset_return = asset_return.sort_values(by='EndDate')
        # asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
        all_interval_drawdown = get_dynamic_drawdown_new(asset_return)
        all_interval_mdd = all_interval_drawdown[['fund', 'index', 'class']].min()
    return all_interval_mdd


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


# %%
def get_first_nv_date(secucode):
    try:
        query = """
        select end_date 
        from mf_return
        where secucode = '%s'
        order by end_date
        limit 1
        """ % (secucode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['end_date'].iloc[0]
        return data
    finally:
        pass


def get_return_and_risk_indicators(request_id, type, fund_innercode, index_code, start_date, end_date, freq):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    # fund_innercodes = get_all_hist_innercodes(fund_innercode)
    # fund_innercodes = fund_innercodes['innercode'].tolist()
    first_date = get_first_nv_date(fund_secucode)
    start_date = pd.to_datetime(start_date)
    if freq == 'monthly':
        code = fund_secucode
        fund_func = get_fund_monthly_return
        index_func = get_index_monthly_return
        fund_return_columns = ['year', 'month', 'fund_monthly_return']
        index_return_columns = ['year', 'month', 'index_monthly_return']
    elif freq == 'weekly':
        code = fund_secucode
        fund_func = get_fund_weekly_return
        index_func = get_index_weekly_return
        fund_return_columns = ['year', 'week', 'fund_weekly_return']
        index_return_columns = ['year', 'week', 'index_weekly_return']
    else:  # freq == 'daily'
        code = fund_innercode
        fund_func = get_period_complex_return
        index_func = get_index_price_from_daily_quote
        fund_return_columns = ['EndDate', 'fund_daily_return']
        index_return_columns = ['EndDate', 'index_daily_return']
    whole_asset_return = fund_func(code, first_date, end_date)
    begin = whole_asset_return['EndDate'].min()
    asset_return = whole_asset_return[whole_asset_return['EndDate'] >= start_date]
    whole_asset_return = whole_asset_return.set_index('EndDate')
    whole_asset_return = whole_asset_return.fillna(0)
    # asset_return = fund_func(code, start_date, end_date)
    if len(asset_return) == 0:
        return pd.DataFrame()
    start = asset_return['EndDate'].min()
    last_tradingday = get_last_tradingday(start)
    # last_first_tradingday = get_last_tradingday(first_date)
    start_date_last = last_tradingday['EndDate'].iloc[0]
    # begin_date_last = last_first_tradingday['EndDate'].iloc[0]

    whole_index_return = index_func(index_code, begin, end_date)
    if freq == 'daily':
        whole_index_return = get_index_return(whole_index_return)
        whole_index_return = whole_index_return.rename(columns={'log_return': 'index_daily_return'})
        whole_index_return = whole_index_return[['EndDate', 'index_daily_return']]
        whole_asset_return = whole_asset_return.rename(columns={'complex_log_return': 'fund_daily_return'})
    index_return = index_func(index_code, start_date_last, end_date)
    whole_index_return = whole_index_return[whole_index_return['EndDate'] > begin]
    whole_index_return = whole_index_return.set_index('EndDate')
    if freq == 'daily':
        asset_return = asset_return[['EndDate', 'complex_log_return']].rename(
            columns={'complex_log_return': 'fund_daily_return'})
        index_return = get_index_return(index_return)
        index_return = index_return.rename(columns={'log_return': 'index_daily_return'})

    if len(asset_return) > 0 and len(index_return) > 0:
        fund_and_index_monthly_return = pd.merge(
            asset_return[fund_return_columns],
            index_return[index_return_columns],
            on=fund_return_columns[: -1], how='inner')
        asset_return_merged_array = fund_and_index_monthly_return[fund_return_columns[-1]]
        index_return_merged_array = fund_and_index_monthly_return[index_return_columns[-1]]
    else:
        asset_return_merged_array = pd.Series()
        index_return_merged_array = pd.Series()

    if len(asset_return) > 0:
        asset_return_array = asset_return[fund_return_columns[-1]]
    else:
        asset_return_array = pd.DataFrame()
    if len(index_return) > 0:
        index_return_array = index_return[index_return_columns[-1]]
    else:
        index_return_array = pd.DataFrame()
    # 区间收益率
    if freq != 'daily':
        asset_daily_return = get_period_complex_return(fund_innercode, start_date, end_date)
        last_day = get_last_tradingday(asset_daily_return['EndDate'].min())
        index_price = get_index_price_from_daily_quote(index_code, last_day['EndDate'].iloc[0], end_date)
        asset_daily_return = asset_daily_return[['EndDate', 'complex_log_return']].rename(
            columns={'complex_log_return': 'fund_daily_return'}).set_index('EndDate')
        index_daily_return = get_index_return(index_price).rename(
            columns={'log_return': 'index_daily_return'}).set_index('EndDate')
    else:
        asset_daily_return, index_daily_return = asset_return.copy(), index_return.copy()
        asset_daily_return = asset_daily_return.set_index('EndDate')
        index_daily_return = index_daily_return.set_index('EndDate')
    asset_return_length = len(asset_daily_return)
    index_return_length = len(index_daily_return)
    asset_daily_return_start = pd.DataFrame(data=0, columns=['fund_daily_return'], index=[start_date_last])
    asset_daily_return = asset_daily_return.append(asset_daily_return_start)
    asset_daily_return.index.name = 'EndDate'
    asset_daily_return = asset_daily_return.sort_index()
    index_daily_return_start = pd.DataFrame(data=0, columns=['index_daily_return'], index=[start_date_last])
    index_daily_return = index_daily_return.append(index_daily_return_start)
    index_daily_return.index.name = 'EndDate'
    index_daily_return = index_daily_return.sort_index()

    # whole_asset_return_start = pd.DataFrame(data=0, columns=['complex_log_return'], index=[begin])
    # whole_asset_return = whole_asset_return.append(whole_asset_return_start)
    # whole_asset_return.index.name = 'EndDate'
    # whole_asset_return = whole_asset_return.sort_index()
    whole_index_return_start = pd.DataFrame(data=0, columns=['index_{freq}_return'.format(freq=freq)], index=[begin])
    whole_index_return = whole_index_return.append(whole_index_return_start)
    whole_index_return.index.name = 'EndDate'
    whole_index_return = whole_index_return.sort_index()

    asset_new_high = calculate_new_high_num(whole_asset_return['fund_{freq}_return'.format(freq=freq)], start_date)
    index_new_high = calculate_new_high_num(whole_index_return['index_{freq}_return'.format(freq=freq)], start_date)
    if asset_return_length != 0:
        asset_new_high_prob = asset_new_high / asset_return_length
    else:
        asset_new_high_prob = np.nan
    if index_return_length != 0:
        index_new_high_prob = index_new_high / index_return_length
    else:
        index_new_high_prob = np.nan
    # asset_daily_return.iloc[0], index_daily_return.iloc[0] = 0, 0
    asset_interval_return = np.exp(asset_daily_return['fund_daily_return'].sum()) - 1
    index_interval_return = np.exp(index_daily_return['index_daily_return'].sum()) - 1
    if len(asset_daily_return) > 1:
        start_date = asset_daily_return.index.sort_values()[1]
        end_date = asset_daily_return.index.sort_values()[-1]
        day_num = (end_date - start_date).days + 1
        # 年化收益率
        asset_annualized_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
        index_annualized_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
    else:
        asset_annualized_return = np.nan
        index_annualized_return = np.nan
    asset_daily_return, index_daily_return = asset_daily_return.reset_index(), index_daily_return.reset_index()
    # alpha, beta
    asset_alpha, asset_beta = calculate_alpha_and_beta(
        asset_return_merged_array, index_return_merged_array, freq)
    index_alpha = 0
    index_beta = 1
    asset_annualized_volatility = calculate_annualized_volatility(asset_return_array, freq)
    index_annualized_volatility = calculate_annualized_volatility(index_return_array, freq)

    asset_downside_volatility = calculate_downside_volatility(asset_return_array, freq)
    index_downside_volatility = calculate_downside_volatility(index_return_array, freq)

    asset_tracking_error = calculate_tracking_error(asset_return_merged_array, index_return_merged_array, freq)
    index_tracking_error = 0
    # 夏普比率
    asset_sharpe_ratio = (asset_annualized_return - 0.03) / asset_annualized_volatility
    index_sharpe_ratio = (index_annualized_return - 0.03) / index_annualized_volatility
    # 信息比率
    asset_information_ratio = (asset_annualized_return - index_annualized_return) / asset_tracking_error
    index_information_ratio = np.nan
    # 索提诺比率
    asset_sortino_ratio = (asset_annualized_return - 0.03) / asset_downside_volatility
    index_sortino_ratio = (index_annualized_return - 0.03) / index_downside_volatility
    # 特雷诺比率
    asset_treynor_ratio = (asset_annualized_return - 0.03) / asset_beta
    index_treynor_ratio = index_annualized_return - 0.03
    # 詹森指数
    asset_jensens_alpha = calculate_jensens_alpha(
        asset_return_merged_array, index_return_merged_array, freq)
    index_jensens_alpha = 0

    # 胜率
    asset_winning_rate = calculate_winning_rate(
        asset_return_merged_array, index_return_merged_array)
    index_winning_rate = 0

    # 最大回撤
    if not asset_daily_return.empty:
        asset_drawdown = get_dynamic_drawdown(asset_daily_return, asset_type='fund_daily')
        asset_maximum_drawdown = asset_drawdown['fund_daily_drawdown'].min()
    else:
        asset_maximum_drawdown = np.nan
    if not index_daily_return.empty:
        index_drawdown = get_dynamic_drawdown(index_daily_return[['EndDate', 'index_daily_return']],
                                              asset_type='index_daily')
        index_maximum_drawdown = index_drawdown['index_daily_drawdown'.format(freq=freq)].min()
    else:
        index_maximum_drawdown = np.nan
    # 卡玛比率
    asset_return_to_drawdown = asset_annualized_return / -asset_maximum_drawdown
    index_return_to_drawdown = index_annualized_return / -index_maximum_drawdown

    #  创新高次数

    # m2
    asset_m2 = 0.03 + (asset_annualized_return - 0.03) * index_annualized_volatility / asset_annualized_volatility
    index_m2 = index_annualized_return
    """
    try:
        asset_m2 = asset_annualized_return / asset_maximum_drawdown
    except:
        asset_m2 = np.nan
    try:
        index_m2 = index_annualized_return / index_maximum_drawdown
    except:
        index_m2 = np.nan
    """
    if freq == 'month':
        asset_maximum_drawdown_number = calculate_maximum_drawdown_month_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_maximum_drawdown_number = calculate_maximum_drawdown_month_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
        asset_mdd_recovery_num = calculate_maximum_drawdown_recovery_months_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_mdd_recovery_num = calculate_maximum_drawdown_recovery_months_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
    elif freq == 'weekly':
        asset_maximum_drawdown_number = calculate_maximum_drawdown_week_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_maximum_drawdown_number = calculate_maximum_drawdown_week_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
        asset_mdd_recovery_num = calculate_maximum_drawdown_recovery_weeks_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_mdd_recovery_num = calculate_maximum_drawdown_recovery_weeks_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
    else:
        asset_maximum_drawdown_number = calculate_maximum_drawdown_day_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_maximum_drawdown_number = calculate_maximum_drawdown_day_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
        asset_mdd_recovery_num = calculate_maximum_drawdown_recovery_days_number(
            asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
        index_mdd_recovery_num = calculate_maximum_drawdown_recovery_days_number(
            index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])
    asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
    index_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    asset_historical_var = calculate_historical_var(asset_return_array, cutoff=0.05)
    index_historical_var = calculate_historical_var(index_return_array, cutoff=0.05)

    asset_cvar = calculate_conditional_var(asset_return_array, cutoff=0.05)
    index_cvar = calculate_conditional_var(index_return_array, cutoff=0.05)

    return_and_risk_indicators = pd.DataFrame(
        {'item': ['asset', 'index'],
         'interval_return': [asset_interval_return, index_interval_return],
         'annualized_return': [asset_annualized_return, index_annualized_return],
         'alpha': [asset_alpha, index_alpha],
         'sharpe_ratio': [asset_sharpe_ratio, index_sharpe_ratio],
         'information_ratio': [asset_information_ratio, index_information_ratio],
         'sortino_ratio': [asset_sortino_ratio, index_sortino_ratio],
         'treynor_ratio': [asset_treynor_ratio, index_treynor_ratio],
         'jensens_alpha': [asset_jensens_alpha, index_jensens_alpha],
         'm2': [asset_m2, index_m2],
         'winning_rate': [asset_winning_rate, index_winning_rate],
         'return_to_drawdown': [asset_return_to_drawdown, index_return_to_drawdown],
         'new_high_num': [asset_new_high, index_new_high],
         'new_high_prob': [asset_new_high_prob, index_new_high_prob],
         'maximum_drawdown': [asset_maximum_drawdown, index_maximum_drawdown],
         'maximum_drawdown_months_number': [asset_maximum_drawdown_number, index_maximum_drawdown_number],
         'maximum_drawdown_recovery_date': [asset_maximum_drawdown_recovery_date, index_maximum_drawdown_recovery_date],
         'maximum_drawdown_recovery_months_number': [asset_mdd_recovery_num, index_mdd_recovery_num],
         'annualized_volatility': [asset_annualized_volatility, index_annualized_volatility],
         'beta': [asset_beta, index_beta],
         'downside_volatility': [asset_downside_volatility, index_downside_volatility],
         'tracking_error': [asset_tracking_error, index_tracking_error],
         'historical_var': [asset_historical_var, index_historical_var],
         'historical_cvar': [asset_cvar, index_cvar]})
    return_and_risk_indicators['maximum_drawdown_recovery_date'] = \
        return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(
            pd.to_datetime('1900-01-01'))
    return return_and_risk_indicators


def get_fund_weekly_return(secucode, start_date, end_date):
    week_start_date = get_week_start_date(start_date)
    week_end_date = get_week_end_date(end_date)
    # fund_codes = get_fund_secucodes([fund_innercode])
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_codes) == 0:
    #     return pd.DataFrame()
    # fund_secucode = fund_codes['SecuCode'].iloc[0]
    query = """
    SELECT end_date EndDate, year, week, weekly_return as fund_weekly_return
    FROM mf_weekly_ret
    WHERE secucode = '{SecuCode}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(SecuCode=secucode,
               start_date=week_start_date, end_date=week_end_date)
    fund_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_weekly_return


def get_index_weekly_return(index_code, start_date, end_date):
    week_start_date = get_week_start_date(start_date)
    week_end_date = get_week_end_date(end_date)
    # fund_codes = get_fund_secucodes([fund_innercode])
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_codes) == 0:
    #     return pd.DataFrame()
    # fund_secucode = fund_codes['SecuCode'].iloc[0]
    query = """
    SELECT end_date EndDate, year, week, weekly_return as index_weekly_return
    FROM index_weekly_ret
    WHERE index_code = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(index_code=index_code, start_date=week_start_date, end_date=week_end_date)
    fund_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_weekly_return


# def get_index_weekly_return(index_code, start_date, end_date):
#     week_start_date = get_week_start_date(start_date)
#     week_end_date = get_week_end_date(end_date)
#     index_price = get_index_price_from_daily_quote(
#         index_code, week_start_date, week_end_date)
#     index_return = get_index_return(index_price)
#     if not index_return.empty:
#         index_return['calendar'] = index_return['EndDate'].apply(
#             lambda x: x.isocalendar())
#         index_return['year'] = index_return['calendar'].apply(lambda x: x[0])
#         index_return['week'] = index_return['calendar'].apply(lambda x: x[1])
#         index_weekly_return = index_return.groupby(['year', 'week'])['log_return'].apply(
#             lambda x: x.cumsum().iloc[-1])
#         week_end_dates = index_return.groupby(['year', 'week'])['EndDate'].apply(
#             lambda x: x.iloc[-1])
#         week_end_dates = week_end_dates.reset_index()
#         index_weekly_return = index_weekly_return.reset_index()
#         index_weekly_return = index_weekly_return.rename(
#             columns={'log_return': 'index_weekly_return'})
#         index_weekly_return = index_weekly_return.merge(
#             week_end_dates, on=['year', 'week'], how='left')
#     else:
#         index_weekly_return = pd.DataFrame()
#     return index_weekly_return


def get_week_start_date(date):
    date = pd.to_datetime(date)
    calendar = dt.date(date.year, date.month, date.day).isocalendar()
    year = calendar[0]
    week = calendar[1]
    week_start_date = dt.datetime.strptime(f'{year}-{week}-1', "%G-%V-%u").date()
    week_start_date = pd.to_datetime(week_start_date)
    return week_start_date


def get_week_end_date(date):
    date = pd.to_datetime(date)
    calendar = dt.date(date.year, date.month, date.day).isocalendar()
    year = calendar[0]
    week = calendar[1]
    week_end_date = dt.datetime.strptime(f'{year}-{week}-7', "%G-%V-%u").date()
    week_end_date = pd.to_datetime(week_end_date)
    return week_end_date


def get_index_innercode(index_code):
    query = """
    select InnerCode 
    from SecuMain
    where SecuMarket = 83
    and SecuCode = '{index_code}'
    """.format(index_code=index_code)
    InnerCode = pd.read_sql(query, DbUtil.get_conn('jydb'))
    InnerCode = InnerCode['InnerCode'].iloc[0]
    return InnerCode


def calculate_new_high_num(asset_return, date):
    # num = len(asset_return)
    if not asset_return.empty:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        # mdd = -underwater
        mdd = underwater[underwater.index >= date]
        new_record_num = int(len(mdd[mdd.values == 0]))
    else:
        new_record_num = 0
    # new_record_probability = new_record_num/num
    return new_record_num


def calculate_alpha_and_beta(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()

        if len(model.params) > 1:
            alpha = model.params[0]
            alpha = np.exp(multiplier * alpha) - 1
            beta = model.params[1]
        else:
            alpha = 0
            beta = model.params[0]
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta


def calculate_sharpe_ratio(asset_return, freq, interest = 0.03):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        sharpe_ratio = (annualized_return - interest) / annualized_vol
    else:
        sharpe_ratio = np.nan
    return sharpe_ratio

def calculate_shape(asset_return, freq, interest = 0.03):

    if freq == '周':
        interest = (1 + interest) ** (1 / 52) - 1
        nmbs = np.sqrt(52)
    elif freq == '月':
        interest = (1 + interest) ** (1 / 12) - 1
        nmbs = np.sqrt(12)
    else:
        interest = (1 + interest) ** (1 / 250) - 1
        nmbs = np.sqrt(250)
    if not asset_return.empty:
        annualized_vol = (np.exp(asset_return) - 1).std(ddof=1)
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sharpe = ((annualized_mean-interest) / annualized_vol) #* nmbs
    else:
        sharpe = np.nan
    return sharpe

def calculate_information_ratio(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        information_ratio = (asset_annualized_return
                             - index_annualized_return) / tracking_error
    else:
        information_ratio = np.nan
    return information_ratio


def calculate_sortino_ratio(asset_return, freq , interest = 0.03):
    # if not asset_return.empty:
    #     if freq == 'weekly':
    #         multiplier = 52
    #     elif freq == 'monthly':
    #         multiplier = 12
    #     else:  # freq == 'daily'
    #         multiplier = 250
    #     target_return = interest / multiplier
    #     downside_return = asset_return - target_return
    #     downside_return[downside_return > 0] = 0
    #     downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
    #     annualized_return = multiplier * asset_return.mean()
    #     sortino_ratio = (annualized_return - interest) / downside_volatility
    # else:
    #     sortino_ratio = np.nan
    # return sortino_ratio
    if freq == '周':
        interest = (1 + interest) ** (1 / 52) - 1
        nmbs = np.sqrt(52)
    elif freq == '月':
        interest = (1 + interest) ** (1 / 12) - 1
        nmbs = np.sqrt(12)
    else:
        interest = (1 + interest) ** (1 / 250) - 1
        nmbs = np.sqrt(250)
    if not asset_return.empty and len(asset_return) > 1:
        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sortino = ((annualized_mean-interest) / downside_volatility) #* nmbs
    else:
        sortino = np.nan
    return sortino



def calculate_treynor_ratio(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        if len(asset_return[asset_return.values != 0]) == 0:
            return np.nan
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = model.params[0]
        annualized_return = multiplier * asset_return.mean()
        treynor_ratio = (annualized_return - 0.03) / beta
    else:
        treynor_ratio = np.nan
    return treynor_ratio


def calculate_jensens_alpha(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = model.params[0]
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        jensens_alpha = asset_annualized_return \
                        - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha


def calculate_m2(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        asset_annualized_return = multiplier * asset_return.mean()
        asset_annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        index_annualized_vol = index_return.std(ddof=1) * np.sqrt(multiplier)
        m2 = 0.03 + (asset_annualized_return - 0.03) * index_annualized_vol \
             / asset_annualized_vol
    else:
        m2 = np.nan
    return m2


def calculate_winning_rate(asset_return, index_return):
    if not asset_return.empty:
        return_diff = asset_return - index_return
        winning_rate = len(return_diff[return_diff > 0]) / len(return_diff)
    else:
        winning_rate = np.nan
    return winning_rate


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

def calculate_maximum_drawdown_month_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        month_diff = valley.month - peak.month
        year_diff = valley.year - peak.year
        period_diff = max(12 * year_diff + month_diff, 0)
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_date(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater[underwater.columns[-1]].idxmin()
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = np.nan
    else:
        recovery_date = np.nan
    return recovery_date


def calculate_maximum_drawdown_recovery_months_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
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
            period_diff = max(12 * year_diff + month_diff, 0)
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_days_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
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
            d1 = dt.datetime(valley.year, valley.month, valley.day)
            d2 = dt.datetime(recovery_date.year, recovery_date.month, recovery_date.day)
            # 两日期差距
            interval = d2 - d1
            period_diff = interval.days
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_weeks_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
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
            year_week_num = 52
            week_end_year = recovery_date.year
            week_start_year = valley.year
            week_end_num = int(dt.datetime.strftime(recovery_date, "%W"))
            week_start_num = int(dt.datetime.strftime(valley, "%W"))
            period_diff = (week_end_year - week_start_year) * year_week_num + week_end_num - week_start_num
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_day_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        d1 = dt.datetime(peak.year, peak.month, peak.day)
        d2 = dt.datetime(valley.year, valley.month, valley.day)
        interval = d2 - d1  # 两日期差距
        period_diff = interval.days
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_week_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        year_week_num = 52
        week_end_year = valley.year
        week_start_year = peak.year
        week_end_num = int(dt.datetime.strftime(valley, "%W"))
        week_start_num = int(dt.datetime.strftime(peak, "%W"))
        period_diff = (week_end_year - week_start_year) * year_week_num + week_end_num - week_start_num
    else:
        period_diff = np.nan
    return period_diff


def calculate_downside_volatility(asset_return, freq, interest=0.03):
    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 250
    target_return = interest / multiplier
    if not asset_return.empty:
        #downside_return = asset_return - target_return
        #downside_return[downside_return > 0] = 0
        #downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)

        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        downside_volatility = downside_volatility * np.sqrt(multiplier)

    else:
        downside_volatility = np.nan
    return downside_volatility


def calculate_historical_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        hist_var = np.quantile(asset_return, cutoff, interpolation='lower')
    else:
        hist_var = np.nan
    return -hist_var


def calculate_conditional_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        var = np.quantile(asset_return, cutoff, interpolation='lower')
        conditional_var = asset_return[asset_return <= var].mean()
    else:
        conditional_var = np.nan
    return -conditional_var


def calculate_annualized_volatility(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        #asset_return = asset_return.fillna(0)
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol


def calculate_tracking_error(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
    else:
        tracking_error = np.nan
    return tracking_error


def get_benchmark_correlation(asset_return, index_return):
    if len(asset_return) > 0 and len(index_return) > 0:
        benchmark_correlation = asset_return.corr(index_return)
    else:
        benchmark_correlation = np.nan
    return benchmark_correlation

def get_capture_rate(portfolio_daily_return, upside=None):

    if upside:
        df = portfolio_daily_return[portfolio_daily_return['index_return'] > 0]
    else:
        df = portfolio_daily_return[portfolio_daily_return['index_return'] < 0]
    try:
        capture_rate = (np.exp(df['client_return']) - 1).mean()/(np.exp(df['index_return']) - 1).mean()
    except:
        capture_rate = None
    return  capture_rate


# %%
def get_rolling_return(asset_return, index_return):
    asset_return = asset_return[['EndDate', 'complex_log_return']]
    # 识别周频数据，并进行相应处理
    tradingdays = get_period_tradingdays(start_date=asset_return['EndDate'].iloc[0],
                                         end_date=asset_return['EndDate'].iloc[-1], if_hk=0)
    tradingdays_gap = tradingdays['EndDate'] - tradingdays['EndDate'].shift(1)
    large_gap_benchmark = tradingdays_gap[tradingdays_gap >= pd.Timedelta(days=4)]
    asset_EndDate_gap = asset_return['EndDate'] - asset_return['EndDate'].shift(1)
    large_gap_fund = asset_EndDate_gap[asset_EndDate_gap >= pd.Timedelta(days=4)]
    if len(large_gap_fund) - len(large_gap_benchmark) >= 0.1 * len(tradingdays):
        asset_return = asset_return.resample('W', on='EndDate')[['complex_log_return']].sum()
        index_return = index_return.resample('W', on='EndDate')[['complex_log_return']].sum()
    else:
        asset_return = asset_return.set_index('EndDate')
        index_return = index_return.set_index('EndDate')
    # rolling
    periods_name = ['90_d', '180_d', '360_d', '1080_d']
    periods_time = [66, 126, 252, 756]
    num_bin = 10
    holding_return = {}
    holding_return_sep = {}
    index_holding_return = {}
    index_holding_return_sep = {}
    bin_lims_sep = {}
    max_list = []
    min_list = []
    mean_return = []
    index_mean_return = []
    rolling_returns = []
    index_rolling_returns = []
    earning_probs_sep = list()
    index_earning_probs_sep = list()
    for i in range(4):
        period = periods_name[i]
        period_time = periods_time[i]
        rolling_return = np.exp(asset_return.rolling(int(period_time)).sum()) - 1
        rolling_return = rolling_return.dropna().reset_index(drop=True)
        index_rolling_return = np.exp(index_return.rolling(int(period_time)).sum()) - 1
        index_rolling_return = index_rolling_return.dropna().reset_index(drop=True)
        if rolling_return.empty:
            holding_return_sep[period] = {}
            index_holding_return_sep[period] = {}
            bin_lims_sep[period] = {}
            max_list.append(np.nan)
            min_list.append(np.nan)
            mean_return.append(np.nan)
            index_mean_return.append(np.nan)
            rolling_returns.append(rolling_return)
            index_rolling_returns.append(index_rolling_return)
            continue
        upper_sep = 100 * rolling_return['complex_log_return'].max()
        max_list.append(upper_sep)
        lower_sep = 100 * rolling_return['complex_log_return'].min()
        min_list.append(lower_sep)
        mean_return.append(rolling_return['complex_log_return'].mean())
        index_mean_return.append(index_rolling_return['complex_log_return'].mean())
        rolling_returns.append(rolling_return)
        index_rolling_returns.append(index_rolling_return)
        bin_range_sub = np.int((np.int(np.abs(lower_sep) + np.abs(upper_sep)) + 1) / num_bin) + 1
        bin_lims_sub = np.array([np.int(lower_sep) - 1 + bin_range_sub * i for i in np.arange(num_bin + 1)])
        total = len(rolling_return)
        index_total = len(index_rolling_return)
        holding_return_sep[period] = {}
        index_holding_return_sep[period] = {}
        bin_lims_sep[period] = bin_lims_sub
        earning_prob = rolling_return.query(
            "complex_log_return > 0").count().iloc[0] / total
        earning_probs_sep.append(earning_prob)
        index_earning_prob = index_rolling_return.query(
            "complex_log_return > 0").count().iloc[0] / total
        index_earning_probs_sep.append(index_earning_prob)
        if len(rolling_return) > 0:
            fund_probs = []
            index_probs = []
            for j in range(len(bin_lims_sub) - 1):
                lower_bound = bin_lims_sub[j]
                # logger.info('lower_bound: %s' % lower_bound)
                upper_bound = bin_lims_sub[j + 1]
                # if j == 0:
                #     name = '< {bound}%'.format(bound=upper_bound)
                # elif j > 0 and j < len(bin_lims_sep) - 1:
                #     name = '{lower}% ~ {upper}%'.format(lower=lower_bound, upper=upper_bound)
                # else:
                #     name = '> {bound}%'.format(bound=lower_bound)
                count_num = rolling_return.query(
                    "complex_log_return < {upper} and complex_log_return >= {lower}".
                        format(lower=lower_bound / 100, upper=upper_bound / 100)).count().iloc[0]
                index_count_num = index_rolling_return.query(
                    "complex_log_return < {upper} and complex_log_return >= {lower}".
                        format(lower=lower_bound / 100, upper=upper_bound / 100)).count().iloc[0]
                fund_prob = count_num / total
                fund_probs.append(fund_prob)
                index_prob = index_count_num / index_total
                index_probs.append(index_prob)
            holding_return_sep[period] = fund_probs
            index_holding_return_sep[period] = index_probs

        else:
            holding_return_sep[period] = {}
            index_holding_return_sep[period] = {}
            bin_lims_sep[period] = {}
    if len([item for item in max_list if not (pd.isnull(item)) == True]) == 0:
        holding_return_table = pd.DataFrame()
        index_return_table = pd.DataFrame()
        holding_return = pd.DataFrame()
        index_holding_return = pd.DataFrame()
        bin_lims = pd.DataFrame()
    else:
        upper = max(max_list)
        lower = min(min_list)
        bin_range = np.int((np.int(np.abs(lower) + np.abs(upper)) + 1) / num_bin) + 1
        bin_lims = np.array([np.int(lower) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
        holding_return_table = pd.DataFrame({'holding_period': periods_name, 'return_mean': mean_return})
        index_return_table = pd.DataFrame({'holding_period': periods_name, 'return_mean': index_mean_return})
        earning_probs = list()
        index_earning_probs = list()
        for i in range(4):
            period = periods_name[i]
            # logger.info('period: %s' % (period))
            rolling_return = rolling_returns[i]
            index_rolling_return = index_rolling_returns[i]
            total = len(rolling_return)
            index_total = len(index_rolling_return)
            holding_return[period] = {}
            index_holding_return[period] = {}
            earning_prob = rolling_return.query(
                "complex_log_return > 0").count().iloc[0] / total
            earning_probs.append(earning_prob)
            index_earning_prob = index_rolling_return.query(
                "complex_log_return > 0").count().iloc[0] / total
            index_earning_probs.append(index_earning_prob)
            if len(rolling_return) > 0:
                fund_probs = []
                index_probs = []
                for j in range(len(bin_lims) - 1):
                    lower_bound = bin_lims[j]
                    upper_bound = bin_lims[j + 1]
                    # if j == 0:
                    #     name = '< {bound}%'.format(bound=upper_bound)
                    # elif j > 0 and j < len(bin_lims) - 1:
                    #     name = '{lower}% ~ {upper}%'.format(lower=lower_bound, upper=upper_bound)
                    # else:
                    #     name = '> {bound}%'.format(bound=lower_bound)
                    count_num = rolling_return.query(
                        "complex_log_return < {upper} and complex_log_return >= {lower}".
                            format(lower=lower_bound / 100, upper=upper_bound / 100)).count().iloc[0]
                    index_count_num = index_rolling_return.query(
                        "complex_log_return < {upper} and complex_log_return >= {lower}".
                            format(lower=lower_bound / 100, upper=upper_bound / 100)).count().iloc[0]
                    fund_prob = count_num / total
                    fund_probs.append(fund_prob)
                    index_prob = index_count_num / index_total
                    index_probs.append(index_prob)
                holding_return[period] = fund_probs
                index_holding_return[period] = index_probs

            else:
                holding_return[period] = {}
                index_holding_return[period] = {}

        holding_return_table['earning_probability'] = earning_probs
        index_return_table['earning_probability'] = index_earning_probs
    return bin_lims, holding_return, index_holding_return, holding_return_table, \
           index_return_table, holding_return_sep, index_holding_return_sep, bin_lims_sep


def get_return_forecast(request_id, type, fund_innercode, start_date, end_date, index_code=None):
    end_date = pd.to_datetime(end_date)

    asset_return = get_fund_historical_nv_and_return(fund_innercode, start_date, end_date)
    if len(asset_return) < 22:
        return {}
    asset_return = asset_return.iloc[1:]
    start, end = asset_return['EndDate'].iloc[1], asset_return['EndDate'].iloc[-1]

    if index_code is None:
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        fund_type = get_fund_type_by_date(fund_secucode, end_date)
        if not fund_type.empty:
            first_type = fund_type['first_class_type'].iloc[0]
            fund_type = fund_type['third_class_type'].iloc[0]
            if first_type == '债券基金' or fund_type == '封闭式债券基金':
                index_code = 'H11001'
                index_name = '中证全债'
            else:
                index_code = '000300'
                index_name = '沪深300'
        else:
            index_code = '000300'
            index_name = '沪深300'
    else:
        index_name = ''  # 与前端约定，如果传参了index_code, index_name设置为空

    if index_code == 'benchmark':
        sql = f'''select EndDate, LOG(DailyBenchGR/100 + 1) as complex_log_return
                  from jydb.MF_BenchmarkGrowthRate 
                  where InnerCode={fund_innercode} and EndDate between '{start}' and '{end}'
        '''
        index_return = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
        logger.info(f'index_return: {len(index_return)}')
    else:
        query = """select end_date EndDate, LOG(growth_rate + 1) complex_log_return from index_daily_quote
            where index_code = '{code}' and end_date >= '{start}' and end_date <= '{end}'""".format(code=index_code,
                                                                                                    start=start, end=end)
        index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    bin_lims, holding_return, index_holding_return, holding_return_table, index_return_table, \
    holding_return_sep, index_earning_probs_sep, bin_lims_sep = get_rolling_return(asset_return, index_return)

    holding_return = {'fund_dist': holding_return, 'index_dist': index_holding_return, 'bin_lims': bin_lims,
                      'fund_table': holding_return_table, 'index_table': index_return_table,
                      'fund_dist_sep': holding_return_sep, 'index_dist_sep': index_earning_probs_sep,
                      'bin_lims_sep': bin_lims_sep, 'index_name': index_name, 'index_code': index_code}

    return holding_return


def get_return_forecast_new(request_id, type, fund_innercode, start_date, end_date):
    remark1 = ""
    remark2 = ""
    remark3 = ""
    remark4 = ""
    # remark5 = ""
    fund_return = get_return_forecast(request_id, type, fund_innercode, start_date, end_date)
    if len(fund_return) > 0:
        if len(fund_return['fund_dist']) > 0:
            fund_table = fund_return['fund_table']
            p0_90, p0_180, p0_360, p0_1080 = fund_table['earning_probability'].to_list()
            if ~np.isnan(p0_90):
                if p0_90 > 0.7:
                    remark1 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率偏高，适合长期关注。" % (
                        start_date, end_date, round(p0_90 * 100, 2))
                elif p0_90 < 0.4:
                    remark1 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率偏低。" % (
                        start_date, end_date, round(p0_90 * 100, 2))
                else:
                    remark1 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率适中。" % (
                        start_date, end_date, round(p0_90 * 100, 2))
            if ~np.isnan(p0_180):
                if p0_180 > 0.7:
                    remark2 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率偏高，适合长期关注。" % (
                        start_date, end_date, round(p0_180 * 100, 2))
                elif p0_180 < 0.4:
                    remark2 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率偏低。" % (
                        start_date, end_date, round(p0_180 * 100, 2))
                else:
                    remark2 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率适中。" % (
                        start_date, end_date, round(p0_180 * 100, 2))
            if ~np.isnan(p0_360):
                if p0_360 > 0.7:
                    remark3 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率偏高，适合长期关注。" % (
                        start_date, end_date, round(p0_360 * 100, 2))
                elif p0_360 < 0.4:
                    remark3 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率偏低。" % (
                        start_date, end_date, round(p0_360 * 100, 2))
                else:
                    remark3 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率适中。" % (
                        start_date, end_date, round(p0_360 * 100, 2))
            if ~np.isnan(p0_1080):
                if p0_1080 > 0.7:
                    remark4 = "该基金%s至%s期间，买入并持有3年，获利概率为%s%%，获利概率偏高，适合长期关注。" % (
                        start_date, end_date, round(p0_1080 * 100, 2))
                elif p0_1080 < 0.4:
                    remark4 = "该基金%s至%s期间，买入并持有3年，获利概率为%s%%，获利概率偏低。" % (
                        start_date, end_date, round(p0_1080 * 100, 2))
                else:
                    remark4 = "该基金%s至%s期间，买入并持有3年，获利概率为%s%%，获利概率适中。" % (
                        start_date, end_date, round(p0_1080 * 100, 2))
            return [remark1, remark2, remark3, remark4]
        else:
            return []
    else:
        return []


# %%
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


def get_index_vol(index_code, start_date, end_date):
    query = """
    SELECT EndDate, volatility/SQRT(250) volatility_12
    FROM index_indicators
    WHERE code = '{index_code}'
    AND EndDate >= '{start_date}'
    AND EndDate <= '{end_date}'
    AND period = 12
    order by EndDate asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_vol = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_vol = index_vol.reset_index(level=0, drop=True)
    return index_vol


def get_benchmark_vol(fund_innercode, start_date, end_date):
    # 业绩比较基准的近一年波动率-日频
    sql = f'''select EndDate, DailyBenchGR/100 as DailyBenchGR
              from jydb.MF_BenchmarkGrowthRate 
              where InnerCode={fund_innercode} and EndDate between '{start_date}' and '{end_date}'
    '''
    df = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    logger.info(f'[get_benchmark_vol] df: {len(df)}')

    df = df.sort_values('EndDate').set_index('EndDate')
    df.index = pd.to_datetime(df.index)
    df['volatility_12'] = df['DailyBenchGR'].rolling(f'{1 * 365}D').std(ddof=1)  # 近一年窗口
    df = df.reset_index()
    df = df[['EndDate', 'volatility_12']]
    return df


def get_index_con_vol(fund_innercode, index_code, end_date):
    index_start_date = '2002-01-01'

    if index_code == 'benchmark':
        index_vol = get_benchmark_vol(fund_innercode, index_start_date, end_date)
    else:
        index_vol = get_index_vol(index_code, index_start_date, end_date)

    if index_vol.empty:
        index_con_vol = pd.DataFrame(columns=['TradingDay', 'index_con_vol'])
    else:
        # index_con_vol = fit_ewma(x=index_vol['log_return'], decay_factor=0.94)
        index_con_vol = pd.DataFrame({'TradingDay': index_vol['EndDate'],
                                      'index_con_vol': index_vol['volatility_12']})
        index_con_vol = index_con_vol.reset_index(level=0, drop=True)
    return index_con_vol


def get_fund_vol(fund_innercode):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]

    query = """
        SELECT end_date EndDate, volatility_12/SQRT(250) volatility_12
        FROM mf_volatility
        WHERE secucode = '%s'
        order by end_date asc
        """ % (fund_secucode)
    fund_vol_all = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return fund_vol_all


#20240807 改收益波动走势为近1年波动率走势
def get_ewma_var_forcast(request_id, type, fund_innercode, start_date, end_date, index_code):
    fund_vol = get_fund_vol(fund_innercode)
    fund_vol = fund_vol[fund_vol['EndDate'] <= end_date].dropna(subset=['volatility_12'])
    if fund_vol.empty:
        return pd.DataFrame()

    fund_type = get_first_class_fund_type([fund_innercode])
    if not fund_type.empty:
        fund_type = fund_type['first_class_type'].iloc[0]
    else:
        fund_type = None

    if fund_type == '股票基金':
        fund_index_code = 'H11021'
        index_name = '中证股票型基金指数'
        high = 0.015561  # 高的占25%
        low = 0.008887  # 低的占25%
        threshold = pd.DataFrame({'high': [high], 'low': [low]})
    elif fund_type == '混合基金':
        fund_index_code = 'H11022'
        index_name = '中证混合型基金指数'
        high = 0.012431
        low = 0.006583
        threshold = pd.DataFrame({'high': [high], 'low': [low]})
    elif fund_type == '债券基金':
        fund_index_code = 'H11023'
        index_name = '中证债券型基金指数'
        high = 0.001930
        low = 0.001126
        threshold = pd.DataFrame({'high': [high], 'low': [low]})
    else:
        fund_index_code = None
        threshold = pd.DataFrame()

    if len(fund_vol) >= 20:
        fund_con_vol = pd.DataFrame({'TradingDay': fund_vol['EndDate'], 'fund_con_vol': fund_vol['volatility_12']})
        fund_con_vol = fund_con_vol.reset_index(level=0, drop=True)
        min_date = fund_con_vol['TradingDay'].min()

        index_con_vol = get_index_con_vol(fund_innercode, index_code, end_date)
        con_vols = pd.merge(index_con_vol, fund_con_vol, on='TradingDay', how='outer')
        if fund_index_code is not None:
            fund_index_con_vol = get_index_con_vol(fund_innercode, fund_index_code, end_date)
            fund_index_con_vol = fund_index_con_vol.rename(columns={'index_con_vol': 'fund_index_con_vol'})
            con_vols = pd.merge(con_vols, fund_index_con_vol, on='TradingDay', how='outer')

        con_vols = con_vols[(con_vols['TradingDay'] >= max(min_date, pd.to_datetime(start_date))) &
                            (con_vols['TradingDay'] <= end_date)]
        con_vols = con_vols.sort_values(by='TradingDay')
        result = {'con_vols': con_vols, 'threshold': threshold}
    else:
        result = pd.DataFrame()

    return result


# %%
def get_period_complex_return(fund_innercode, start_date, end_date):
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]

    query = """
            SELECT end_date EndDate, complex_log_return
            FROM mf_return
            WHERE secucode = '%s'
            and end_date >= '%s' and end_date <= '%s'
            and complexnv is not null
            order by end_date asc
            """ % (fund_secucode, start_date, end_date)
    fund_return_all = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return fund_return_all


def calculate_index_realized_vol(dates, index_return, decay_factor):
    index_vars = np.zeros(len(dates), dtype=[('TradingDay', 'U10'), ('realized_vol', 'f8')])
    for i in np.arange(len(dates)):
        date = dates[i]
        #    logger.info(date)
        index_return_t = index_return[index_return['EndDate'] <= date]['log_return'].iloc[-1000:]
        ewma_result = fit_ewma(index_return_t, decay_factor)
        realized_vol = ewma_result.iloc[-1]
        index_vars[i] = (date, realized_vol)
    index_vars = pd.DataFrame(index_vars)

    return index_vars


def get_tradingdays_to_run(df):
    """获取指数1000个交易日后的交易日"""
    df1 = df.iloc[1000:]
    df1 = df1.sort_values(by='EndDate')
    dates = df1.EndDate.tolist()
    return dates


def calculate_fund_index_realized_vols(index_codes):
    decay_factor = 0.94
    fund_index_vars = []
    for index_code in index_codes:
        logger.info(index_code)
        index_start_date = '2006-01-01'
        end_date = '2020-10-15'
        index_price = get_index_price_from_daily_quote(index_code, index_start_date, end_date)
        index_return = get_index_return(index_price)
        dates = get_tradingdays_to_run(index_return)
        index_vars = calculate_index_realized_vol(dates, index_return, decay_factor)
        index_vars['index_code'] = index_code
        fund_index_vars.append(index_vars)

    fund_index_vars = pd.concat(fund_index_vars, ignore_index=True, sort=False)

    return fund_index_vars


"""
save fund indicators - BEGIN
"""


# run at the beginning of each month for the last month end
def save_fund_indicators(code_dura):
    """
    code_dura is a list of two int:
    [innercode, duration]
    """
    fund_innercode = code_dura[0]
    logger.info(fund_innercode)
    freq = 'daily'
    duration = code_dura[1]
    res = pd.DataFrame()
    for n in range(1, 2):  # change here to make init_run. note: _add_rankings() shall be modified accordingly
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(n)).strftime("%Y-%m-%d")
        if duration < 365:
            return
        elif duration < 365 * 3:
            periods = [1]
        elif duration < 365 * 5:
            periods = [1, 3]
        else:
            periods = [1, 3, 5]
        for i in periods:
            start_date = (pd.to_datetime(end_date) - pd.offsets.DateOffset(years=i)).strftime("%Y-%m-%d")
            # only CSI300 is chosen as benchmark.
            for index_code in ['000300']:
                try:
                    tmp = get_return_and_risk_indicators(1, 1, fund_innercode, index_code, start_date, end_date, freq)
                except:
                    continue
                if not tmp.empty:
                    tmp = tmp.loc[tmp['item'] == 'asset']
                    tmp['period'] = i
                    tmp['innercode'] = fund_innercode
                    tmp['end_date'] = end_date
                    tmp = tmp.drop(columns={'item'})
                    res = res.append(tmp)
    res.replace([np.inf, -np.inf], np.nan, inplace=True)
    cols = res.columns.tolist()
    to_be_removed = ['maximum_drawdown_recovery_date', 'innercode', 'end_date', 'period']
    cols = [i for i in cols if i not in to_be_removed]
    res[cols] = res[cols].mask(abs(res[cols]) > 99999999)  # corresponding to decimal(18,10)
    DbHandleUtil.save('presave_fund_indicators', res, 'zhijunfund')

    pass


def save_fund_indicators_multithreading():
    # sub-function for ranking
    def _add_rankings():
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
        query = """
                select fi.*, ft.third_class_code
                from presave_fund_indicators fi
                inner join
                fund_type_orig ft 
                on fi.innercode = ft.innercode
                where fi.end_date = '%s'
                """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.drop(columns=['id', 'update_time', 'jsid'])

        # add first-class types
        data['fund_type'] = data['third_class_code']
        target_list = data['fund_type'].unique().tolist()

        data = data.drop(columns={'third_class_code'})

        cols = ['interval_return', 'annualized_return',
                'alpha', 'sharpe_ratio',
                'information_ratio', 'sortino_ratio',
                'treynor_ratio', 'jensens_alpha',
                'm2', 'winning_rate',
                'maximum_drawdown', 'annualized_volatility',
                'beta', 'downside_volatility',
                'tracking_error', 'historical_var',
                'historical_cvar']
        res = pd.DataFrame()

        for f_type in target_list:
            for period in [1, 3, 5]:
                tmp = data[(data['period'] == period)
                           & (data['fund_type'] == f_type)].copy()
                for col in cols:
                    tmp = tmp.sort_values(col, ascending=False)
                    tmp[col + '_rank'] = [str(i) + '/' + str(tmp.shape[0]) \
                                          for i in (tmp.reset_index(drop=True).index.values + 1)]
                res = res.append(tmp)
        DbHandleUtil.save('presave_fund_indicators', res)

        pass

    code_dura = fi.get_listed_funds()  # innercode and duration
    code_dura = code_dura[['InnerCode', 'Duration']].fillna(0)
    code_dura = code_dura.values.tolist()
    with ThreadPoolExecutor(max_workers=min(cpu_count(), 10)) as executor:
        list(executor.map(save_fund_indicators, code_dura))

    _add_rankings()

    pass


"""
save fund indicators - END
"""


def get_index_return_and_risk_indicators(request_id, type, select_index, index_code, start_date, end_date, freq):
    if freq == 'monthly':
        fund_func = get_index_monthly_return
        index_func = get_index_monthly_return
        fund_return_columns = ['year', 'month', 'fund_monthly_return']
        index_return_columns = ['year', 'month', 'index_monthly_return']
    elif freq == 'weekly':
        fund_func = get_index_weekly_return
        index_func = get_index_weekly_return
        fund_return_columns = ['year', 'week', 'fund_weekly_return']
        index_return_columns = ['year', 'week', 'index_weekly_return']
    else:  # freq == 'daily'
        fund_func = get_index_price_from_daily_quote
        index_func = get_index_price_from_daily_quote
        fund_return_columns = ['EndDate', 'fund_daily_return']
        index_return_columns = ['EndDate', 'index_daily_return']

    asset_return = fund_func(select_index, start_date, end_date)
    if len(asset_return) <= 1:
        return pd.DataFrame()
    index_return = index_func(index_code, start_date, end_date)
    if freq == 'daily':
        asset_return = get_index_return(asset_return)
        asset_return = asset_return.rename(columns={'log_return': 'fund_daily_return'})

        index_return = get_index_return(index_return)
        index_return = index_return.rename(columns={'log_return': 'index_daily_return'})
    if len(asset_return) > 0 and len(index_return) > 0:
        fund_and_index_monthly_return = pd.merge(
            asset_return[fund_return_columns],
            index_return[index_return_columns],
            on=fund_return_columns[: -1], how='inner')
        asset_return_merged_array = fund_and_index_monthly_return[fund_return_columns[-1]]
        index_return_merged_array = fund_and_index_monthly_return[index_return_columns[-1]]
    else:
        asset_return_merged_array = pd.Series()
        index_return_merged_array = pd.Series()

    if len(asset_return) > 0:
        asset_return_array = asset_return[fund_return_columns[-1]]
    else:
        asset_return_array = pd.DataFrame()
    if len(index_return) > 0:
        index_return_array = index_return[index_return_columns[-1]]
    else:
        index_return_array = pd.DataFrame()

    # 区间收益率
    if freq != 'daily':
        asset_price = get_index_price_from_daily_quote(select_index, start_date, end_date)
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        asset_daily_return = get_index_return(asset_price).rename(
            columns={'log_return': 'fund_daily_return'}).set_index('EndDate')
        index_daily_return = get_index_return(index_price).rename(
            columns={'log_return': 'index_daily_return'}).set_index('EndDate')
    else:
        asset_daily_return, index_daily_return = asset_return.copy(), index_return.copy()
        asset_daily_return = asset_daily_return.set_index('EndDate')
        index_daily_return = index_daily_return.set_index('EndDate')

    asset_daily_return.iloc[0], index_daily_return.iloc[0] = 0, 0
    asset_interval_return = np.exp(asset_daily_return['fund_daily_return'].sum()) - 1
    index_interval_return = np.exp(index_daily_return['index_daily_return'].sum()) - 1
    if len(asset_daily_return) > 1:
        start_date = asset_daily_return.index.sort_values()[1]
        end_date = asset_daily_return.index.sort_values()[-1]
        day_num = (end_date - start_date).days + 1
        # 年化收益率
        asset_annualized_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
        index_annualized_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
    else:
        asset_annualized_return = np.nan
        index_annualized_return = np.nan
    asset_daily_return, index_daily_return = asset_daily_return.reset_index(), index_daily_return.reset_index()
    # alpha, beta
    asset_alpha, asset_beta = calculate_alpha_and_beta(
        asset_return_merged_array, index_return_merged_array, freq)

    index_alpha = 0
    index_beta = 1
    # 夏普比率
    asset_sharpe_ratio = calculate_sharpe_ratio(asset_return_array, freq)
    index_sharpe_ratio = calculate_sharpe_ratio(index_return_array, freq)
    # 信息比率
    asset_information_ratio = calculate_information_ratio(
        asset_return_merged_array, index_return_merged_array, freq)

    index_information_ratio = np.nan
    # 索提诺比率
    asset_sortino_ratio = calculate_sortino_ratio(asset_return_array, freq)
    index_sortino_ratio = calculate_sortino_ratio(index_return_array, freq)
    # 特雷诺比率
    asset_treynor_ratio = calculate_treynor_ratio(
        asset_return_merged_array, index_return_merged_array, freq)
    index_treynor_ratio = index_annualized_return - 0.03
    # 詹森指数
    asset_jensens_alpha = calculate_jensens_alpha(
        asset_return_merged_array, index_return_merged_array, freq)
    index_jensens_alpha = 0
    # 胜率
    asset_winning_rate = calculate_winning_rate(
        asset_return_merged_array, index_return_merged_array)
    index_winning_rate = 0
    # 最大回撤
    if not asset_daily_return.empty:
        asset_drawdown = get_dynamic_drawdown(asset_daily_return[['EndDate', 'fund_daily_return']],
                                              asset_type='fund_daily')
        asset_maximum_drawdown = - asset_drawdown['fund_daily_drawdown'.format(freq=freq)].min()
    else:
        asset_maximum_drawdown = np.nan

    if not index_daily_return.empty:
        index_drawdown = get_dynamic_drawdown(index_daily_return[['EndDate', 'index_daily_return']],
                                              asset_type='index_daily')
        index_maximum_drawdown = - index_drawdown['index_daily_drawdown'.format(freq=freq)].min()
    else:
        index_maximum_drawdown = np.nan
    # m2
    asset_m2 = calculate_m2(asset_return_array, index_return_array, freq)
    index_m2 = index_annualized_return
    """
    try:
        asset_m2 = asset_annualized_return / asset_maximum_drawdown
    except:
        asset_m2 = np.nan
    try:
        index_m2 = index_annualized_return / index_maximum_drawdown
    except:
        index_m2 = np.nan
    """
    # 最大回撤区间月份数
    asset_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
    index_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    # 最大回撤修复日期
    asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
    index_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    # 最大回撤修复月份数
    asset_mdd_recovery_months_num = calculate_maximum_drawdown_recovery_months_number(
        asset_return[['EndDate', 'fund_{freq}_return'.format(freq=freq)]])
    index_mdd_recovery_months_num = calculate_maximum_drawdown_recovery_months_number(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    # 年化标准差(%)
    asset_annualized_volatility = calculate_annualized_volatility(asset_return_array, freq)
    index_annualized_volatility = calculate_annualized_volatility(index_return_array, freq)

    # 下行风险(%)
    asset_downside_volatility = calculate_downside_volatility(asset_return_array, freq)
    index_downside_volatility = calculate_downside_volatility(index_return_array, freq)

    # 跟踪误差
    asset_tracking_error = calculate_tracking_error(asset_return_merged_array, index_return_merged_array, freq)
    index_tracking_error = 0

    # 历史var
    asset_historical_var = calculate_historical_var(asset_return_array, cutoff=0.05)
    index_historical_var = calculate_historical_var(index_return_array, cutoff=0.05)

    # 历史cvar
    asset_cvar = calculate_conditional_var(asset_return_array, cutoff=0.05)
    index_cvar = calculate_conditional_var(index_return_array, cutoff=0.05)

    return_and_risk_indicators = pd.DataFrame(
        {'item': ['asset', 'index'],
         'interval_return': [asset_interval_return, index_interval_return],
         'annualized_return': [asset_annualized_return, index_annualized_return],
         'alpha': [asset_alpha, index_alpha],
         'sharpe_ratio': [asset_sharpe_ratio, index_sharpe_ratio],
         'information_ratio': [asset_information_ratio, index_information_ratio],
         'sortino_ratio': [asset_sortino_ratio, index_sortino_ratio],
         'treynor_ratio': [asset_treynor_ratio, index_treynor_ratio],
         'jensens_alpha': [asset_jensens_alpha, index_jensens_alpha],
         'm2': [asset_m2, index_m2],
         'winning_rate': [asset_winning_rate, index_winning_rate],
         'maximum_drawdown': [asset_maximum_drawdown, index_maximum_drawdown],
         'maximum_drawdown_months_number': [asset_maximum_drawdown_months_number, index_maximum_drawdown_months_number],
         'maximum_drawdown_recovery_date': [asset_maximum_drawdown_recovery_date, index_maximum_drawdown_recovery_date],
         'maximum_drawdown_recovery_months_number': [asset_mdd_recovery_months_num, index_mdd_recovery_months_num],
         'annualized_volatility': [asset_annualized_volatility, index_annualized_volatility],
         'beta': [asset_beta, index_beta],
         'downside_volatility': [asset_downside_volatility, index_downside_volatility],
         'tracking_error': [asset_tracking_error, index_tracking_error],
         'historical_var': [asset_historical_var, index_historical_var],
         'historical_cvar': [asset_cvar, index_cvar]})
    return_and_risk_indicators['maximum_drawdown_recovery_date'] = \
        return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(
            pd.to_datetime('1900-01-01'))

    # pd.set_option('max_columns',100)
    return return_and_risk_indicators


def get_max_trade(end_date):
    query = f"""select max(date_format(TradingDate,'%Y-%m-%d')) as code_date from jydb.QT_TradingDayNew
            where SecuMarket = 83
            and TradingDate <now()
            and TradingDate <='{end_date}'
            and IfTradingDay =1
            order by TradingDate desc"""
    datas = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return datas['code_date'][0]


def get_min_trade(start_date):
    query = f"""select date_format(TradingDate,'%Y-%m-%d') as code_date from jydb.QT_TradingDayNew
                where SecuMarket = 83
                and TradingDate <now()
                and TradingDate <'{start_date}'
                and IfTradingDay =1
                order by TradingDate desc
                limit 5"""
    datas = pd.read_sql(query, DbUtil.get_conn('jydb'))

    if not datas.empty:
        return datas['code_date'].tolist()[-1]
    else:
        return start_date


def get_risk_indicator_secucodes(request_id, type, secuCode, start_date, end_date, if_main=0):
    start_time = pd.to_datetime(start_date)
    end_time = pd.to_datetime(end_date)

    # 获取最大的收益时间
    max_date = get_last_nv_date(secuCode)['end_date'].iloc[0]
    logger.info(max_date)

    if str(end_time) > str(max_date):
        end_time = max_date

    df1 = get_fund_types_by_data(secuCode, end_time)
    max_start_time = df1['start_date'].max()
    if max_start_time > start_time and len(df1) == 1:
        start_time = max_start_time
        fund_type = df1['third_class_type'].iloc[0]
    elif max_start_time > start_time and len(df1) > 1 and len(df1["third_class_type"].drop_duplicates()) == 1:
        fund_type = df1['third_class_type'].iloc[0]
    elif max_start_time > start_time and len(df1[df1['start_date'] > start_time]) >= 1:
        return {'secucodes': [secuCode], 'start_time': start_time, 'end_time': end_time, 'maincode': secuCode}
    elif max_start_time == start_time and len(df1[df1['start_date'] >= start_time]) >= 1:
        fund_type = df1['third_class_type'].iloc[0]
    elif max_start_time < start_time and df1['first_class_type'].iloc[0] == '已终止':
        return None
    elif max_start_time < start_time and df1['first_class_type'].iloc[0] != '已终止':
        fund_type = df1['third_class_type'].iloc[0]
    else:
        return None

    if fund_type:
        # query = """select distinct secucode,maincode
        # from fund_hist_type
        # where start_date <= '{}' and  third_class_type ='{}'
        #   and secucode not in (select secucode
        # from fund_hist_type  where start_date >= '{}'
        #                                  and start_date < '{}' and secucode not in ('{}') group by secucode having count(1) >= 1)
        # and secucode  in ( select distinct secucode from mf_return where
        #                  end_date >= '{}' and end_date < '{}')
        # and secucode  in ( select distinct secucode
        #                     from zhijunfund.fund_information
        #                     where (StartDate <= '{}'
        #                     and expire_date >= '{}') or (StartDate <= '{}' and expire_date is null
        #                     ))
        #             """.format(end_time, fund_type, start_time, end_time, secuCode, get_min_trade(end_time),
        #                        get_max_trade(end_time), start_time, end_time, start_time)

        tradingDay_1 = end_time
        tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
        tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)
        if "FOF" in fund_type:
            end_date_f = tradingDay_3
        elif "QDII" in fund_type:
            end_date_f = tradingDay_2
        else:
            end_date_f = tradingDay_1

        #get_min_trade(end_time),get_max_trade(end_time)

        query = """select distinct secucode,maincode
        from fund_type_orig 
        where third_class_type ='{}'
          and innercode not in (select InnerCode
        from fund_change_new  where StartDate >= '{}' and StartDate < '{}')
        and secucode  in ( select distinct secucode from mf_return where
                         end_date = '{}' )
        and secucode  in ( select distinct secucode
                            from zhijunfund.fund_information
                            where (StartDate < '{}'
                            and expire_date >= '{}') or (StartDate < '{}' and expire_date is null
                            ))
                    """.format(fund_type, start_time, end_time, end_date_f
                               , start_time, end_time, start_time)
        datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # if if_main == 1:
        #     data = datas[datas['secucode'] == datas['maincode']]['secucode'].tolist()
        #     secuCode = datas[datas['secucode'] == secuCode]['maincode'].tolist()
        #     if secuCode:
        #         secuCode = secuCode[0]
        #     else:
        #         secuCode = secuCode
        # else:
        #     data = datas['secucode'].tolist()
        data = datas['secucode'].tolist()
        if secuCode not in data:
            data.append(secuCode)
        return {'secucodes': data, 'fund_type': fund_type, 'start_time': start_time, 'end_time': end_time,
                'maincode': secuCode}


def get_risk_earnings(value_type, begin, end):
    risk_default = 0.015
    if pd.to_datetime(begin) > pd.to_datetime(end):
        return {"risk": risk_default}
    if value_type == '一年期定存':
        query = """select growth_rate*250  growth_rate
                from index_daily_quote
                where index_code ='100000011' and end_date >= '{}' and end_date <= '{}'
                order by end_date desc limit 1
                            """.format(begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if datas.empty:
            return {"risk": risk_default}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    elif value_type in ['10年期国债利率', '1年期国债利率']:
        dcit_year = {'10年期国债利率': 10, '1年期国债利率': 1}
        YearsToMaturity = dcit_year[value_type]
        query = """select Yield  growth_rate
                from Bond_CBYieldCurveOpen
                where CurveCode = 10 and YieldTypeCode = 1 and YearsToMaturity={}
                and EndDate >= '{}' and EndDate <= '{}'
                order by EndDate desc limit 1
                            """.format(YearsToMaturity, begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return {"risk": risk_default}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    elif value_type in ['上交所七天回购利率', '银行间七天回购利率']:
        dcit_7 = {'上交所七天回购利率': "GC007", '银行间七天回购利率': "FR007"}
        code = dcit_7[value_type]
        query = """select {code}*0.01  growth_rate
                    from Bond_BaseRateReference where {code} is not null
                    and EndDate >= '{begin}' and EndDate <= '{end}'
                     order by EndDate desc limit 1
                                """.format(code=code, begin=begin, end=end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return {"risk": risk_default}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    else:
        risk_earning = risk_default
    data = {"risk": risk_earning}
    return data

def get_risk_earnings_new(value_type, begin, end):
    begin = pd.to_datetime('1990-01-01')
    if pd.to_datetime(begin) > pd.to_datetime(end):
        return None
    if value_type == '一年期定存':
        query = """    SELECT InfoPublDate as end_date,TimeDeposit1Y as rate
                        FROM jydb.Bond_RMBInterestRate
                        where InfoPublDate >= '{}' and InfoPublDate <= '{}'
                        ORDER BY InfoPublDate
                """.format(begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return None
    elif value_type in ['10年期国债利率', '1年期国债利率']:
        dcit_year = {'10年期国债利率': 10, '1年期国债利率': 1}
        YearsToMaturity = dcit_year[value_type]
        query = """select EndDate as end_date,Yield as rate
                from Bond_CBYieldCurveOpen
                where CurveCode = 10 and YieldTypeCode = 1 and YearsToMaturity={}
                and EndDate >= '{}' and EndDate <= '{}'
                order by EndDate 
                            """.format(YearsToMaturity, begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return None
    elif value_type in ['上交所七天回购利率', '银行间七天回购利率']:
        dcit_7 = {'上交所七天回购利率': "GC007", '银行间七天回购利率': "FR007"}
        code = dcit_7[value_type]
        query = """select EndDate as end_date, {code}*0.01 as rate
                    from Bond_BaseRateReference where {code} is not null
                    and EndDate >= '{begin}' and EndDate <= '{end}'
                     order by EndDate 
                                """.format(code=code, begin=begin, end=end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return None
    else:
        datas = None
    datas['rate_daily'] = pow((1 + datas['rate']), 1 / 250) - 1
    datas['rate_weekly'] = pow((1 + datas['rate']), 1 / 52) - 1
    datas['rate_monthly'] = pow((1 + datas['rate']), 1 / 12) - 1

    return datas

def get_fund_analysis_secucodes(request_id, type, end_date):
    end_time = pd.to_datetime(end_date)
    # 1,3,5,7,10年
    six_time = end_time - relativedelta(months=6)
    query = """SELECT  t.SecuCode secucode, t.StartDate start_date, t.MainCode maincode,ft.third_class_type third_class_type
          FROM fund_information t join fund_type ft on t.SecuCode = ft.secucode
          and  t.ListedState not in (5,9)  and  t.StartDate <='{}'
                               """.format(six_time)

    datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = list()
    for x in [12, 36, 60, 72, 120]:
        start_time = end_time - relativedelta(months=x)
        logger.info(start_time)
        # 所有数据
        data_1 = datas[datas['start_date'] <= start_time]
        dta_code_1 = data_1['secucode'].tolist()
        logger.info(dta_code_1)
        # 获取进行排名的code
        dta_maincode_1 = list(set(data_1['maincode'].tolist()))
        # 获取 基金所有类型
        dats_type_1 = list(set(data_1['third_class_type'].tolist()))

        dats_1_type_code = [{x: data_1[(data_1['third_class_type'] == x) & (data_1['secucode'].isin(dta_maincode_1))][
            'secucode'].tolist()}
                            for x in dats_type_1]
        data_1 = {'secucodes': dta_code_1, 'calculation': dats_1_type_code,
                  'start_time': str(start_time), 'end_time': str(end_time), 'data_type': str(x),
                  'maincodes': dta_maincode_1}
        data.append(data_1)

    return data


if __name__ == '__main__':

    # dd = get_risk_earnings('10年期国债利率', '2020-06-06', '2023-06-05')
    #pd.set_option('display.max_columns', None)  # 展示所有列
    # dd = get_return_forecast('request_id', 'type', 2516, '2001-12-18', '2025-08-22')
    # dd = get_return_forecast('request_id', 'type', 2516, '2001-12-18', '2025-08-22', index_code='000300')
    dd = get_return_forecast('request_id', 'type', 2517, '2003-09-06', '2025-08-25', index_code='benchmark')
    # dd = get_risk_indicator_secucodes('request_id', 'type', '000001', '2023-04-08', '2024-04-09', 1)
    # cc = get_risk_indicator_secucodes('request_id', 'type', '450008', '2009-09-04', '2023-06-05', 0)
    # dd = get_risk_indicator_secucodes('request_id', 'type', '260112', '2020-05-30', '2023-05-29', 1)
    print(dd)
    #dd = get_risk_earnings('一年期定存', '2022-09-23', '2022-09-22')
    #
    #
    # asset_return = asset_return.iloc[1:]
    # das = get_class_type_return('450008', '增强指数股票基金', '2009-09-04',  '2023-06-05')
    #dd = get_ewma_var_forcast("request_id", "type", "2516", "2021-08-07", "2024-08-06", "000300")
    #logger.info(dd)
    # 10年期国债利率, 1年期国债利率 上交所七天回购利率, 银行间七天回购利率
    # get_risk_earnings_new('银行间七天回购利率', '1990-01-01', '2024-09-20')
