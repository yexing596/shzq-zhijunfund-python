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
    get_index_return, get_fund_historical_nv_and_return, get_dynamic_drawdown, get_fund_period
from app.model.return_attribution import get_period_tradingdays
from app.repository.fund_type import get_first_class_fund_type, get_first_class_fund_type_by_secucodes
from arch.univariate import ZeroMean, EWMAVariance
from app.repository import fund_information as fi
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.repository.fund_information import get_fund_secucodes, get_non_monetary_funds

# %%
# 月度收益及分布
def get_all_InnerCodes(fund_innercode):
    query = """
    select LastInnerCode InnerCode from fund_change_new where InnerCode = {InnerCode} and IfJoin = 2
    union (select InnerCode from fund_information where InnerCode = {InnerCode})
    """.format(InnerCode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn())
    fund_innercodes = fund_innercodes['InnerCode'].to_list()
    return fund_innercodes


def get_fund_return_and_distribution(request_id, type, fund_innercode, index_code, start_date, end_date):
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    monthly_list = ['fund_monthly_return', 'index_monthly_return']
    quarter_list = ['fund_quarter_return', 'index_quarter_return']
    annual_list = ['fund_annual_return', 'index_annual_return']
    fund_index_monthly_return = get_fund_and_index_monthly_return(
        fund_innercode, index_code, start_date, end_date)
    if not fund_index_monthly_return.empty:
        fund_index_quarter_return = fund_index_monthly_return
        fund_index_quarter_return['quarter'] = fund_index_quarter_return['month'].apply(lambda x: int((x + 2) / 3))
        fund_index_quarter_return = fund_index_quarter_return[
            ['year', 'quarter', 'EndDate', 'fund_monthly_return', 'index_monthly_return']]
        fund_index_quarter_return = fund_index_quarter_return.groupby(['year', 'quarter']).agg(
            {'EndDate': 'max', 'fund_monthly_return': 'sum', 'index_monthly_return': 'sum'})
        fund_index_quarter_return = fund_index_quarter_return.rename(
            columns={'fund_monthly_return': 'fund_quarter_return',
                     'index_monthly_return': 'index_quarter_return'}).reset_index()

        fund_index_annual_return = fund_index_monthly_return
        fund_index_annual_return = fund_index_annual_return[
            ['year', 'quarter', 'EndDate', 'fund_monthly_return', 'index_monthly_return']]
        fund_index_annual_return = fund_index_annual_return.groupby('year').agg(
            {'EndDate': 'max', 'fund_monthly_return': 'sum', 'index_monthly_return': 'sum'})
        fund_index_annual_return = fund_index_annual_return.rename(
            columns={'fund_monthly_return': 'fund_annual_return',
                     'index_monthly_return': 'index_annual_return'}).reset_index()
        fund_index_monthly_return[monthly_list] = np.exp(fund_index_monthly_return[monthly_list]) - 1
        fund_index_quarter_return[quarter_list] = np.exp(fund_index_quarter_return[quarter_list]) - 1
        fund_index_annual_return[annual_list] = np.exp(fund_index_annual_return[annual_list]) - 1
        return_distribution = get_monthly_return_distribution(
            fund_index_monthly_return, fund_index_quarter_return, fund_index_annual_return)
        return_distribution_by_zero = get_monthly_return_distribution_by_zero(
            [fund_index_monthly_return, fund_index_quarter_return, fund_index_annual_return])
        result = {'fund_index_monthly_return': fund_index_monthly_return,
                  'fund_index_quarter_return': fund_index_quarter_return,
                  'fund_index_annual_return': fund_index_annual_return,
                  'return_distribution': return_distribution,
                  'return_distribution_by_zero': return_distribution_by_zero}
    else:
        result = pd.DataFrame()
    return result


def get_fund_return_distribution_new(request_id, type, fund_innercode, index_code, start_date, end_date):
    # 对收益率分布图进行文字说明
    remark1 = ""
    remark2 = ""
    remark3 = ""
    ret_data = get_fund_return_and_distribution(request_id, type, fund_innercode, index_code, start_date, end_date)
    if len(ret_data) > 0:
        # 收益率序列
        m_ret = ret_data['fund_index_monthly_return'][['year', 'month', 'fund_monthly_return', 'index_monthly_return']]
        q_ret = ret_data['fund_index_quarter_return'][['year', 'quarter', 'fund_quarter_return', 'index_quarter_return']]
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
            remark1 = "%s至%s期间，该基金月收益率分布的均值为%s%%。" % (start_date, end_date, round(m_mean['fund_monthly_return'] * 100, 2))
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
                remark1 = remark1 + "月收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(v=round(fm_lower_p20 * 100, 2))
            elif fm_lower_p20 == 0:
                remark1 = remark1 + "月收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark1 = remark1 + "月收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(v=round(fm_lower_p20 * 100, 2))
            # 季收益率
            remark2 = "%s至%s期间，该基金季收益率分布的均值为%s%%。" % (start_date, end_date, round(q_mean['fund_quarter_return'] * 100, 2))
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
                remark2 = remark2 + "季收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(v=round(fq_lower_p20 * 100, 2))
            elif fq_lower_p20 == 0:
                remark2 = remark2 + "季收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark2 = remark2 + "季收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(v=round(fq_lower_p20 * 100, 2))
            # 年收益率
            remark3 = "%s至%s期间，该基金年收益率分布的均值为%s%%。" % (start_date, end_date, round(a_mean['fund_annual_return'] * 100, 2))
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
                remark3 = remark3 + "年收益率小于-20%的占比为{v}%，尾部风险控制较弱。".format(v=round(fa_lower_p20 * 100, 2))
            elif fa_lower_p20 == 0:
                remark3 = remark3 + "年收益率均大于-20%，几乎没有崩盘的情况。"
            else:
                remark3 = remark3 + "年收益率小于-20%的占比为{v}%，尾部风险控制一般。".format(v=round(fa_lower_p20 * 100, 2))
        return [remark1, remark2, remark3]
    else:
        return []


# def get_fund_and_index_monthly_return(fund_innercode, index_code, start_date, end_date):
#     fund_monthly_return = get_fund_monthly_return(fund_innercode, start_date, end_date)
#     if not fund_monthly_return.empty:
#         start_date = fund_monthly_return['EndDate'].min().strftime('%Y-%m-%d')
#         fund_monthly_return = fund_monthly_return[['year', 'month', 'EndDate', 'fund_monthly_return']]
#         index_monthly_return = get_index_monthly_return(index_code, start_date, end_date).rename(
#             columns={'EndDate': 'TradingDay'})
#         fund_and_index_monthly_return = pd.merge(fund_monthly_return, index_monthly_return,
#                                                  on=['year', 'month'], how='left')
#         fund_and_index_monthly_return = fund_and_index_monthly_return.drop('TradingDay', axis=1)
#         fund_and_index_monthly_return = fund_and_index_monthly_return.fillna(0)
#         return fund_and_index_monthly_return
#     else:
#         return pd.DataFrame()


# def get_month_start_date(date):
#     date = pd.to_datetime(date)
#     month_start_date = date if date.is_month_start else date - pd.offsets.MonthBegin()
#     return month_start_date
#
#
# def get_month_end_date(date):
#     date = pd.to_datetime(date)
#     month_end_date = date if date.is_month_end else date + pd.offsets.MonthEnd()
#     return month_end_date
#
#
# def get_fund_monthly_return(fund_innercode, start_date, end_date):
#     month_start_date = get_month_start_date(start_date)
#     month_end_date = get_month_end_date(end_date)
#     fund_codes = get_fund_secucodes([fund_innercode])
#     # fund_codes = fund_codes[['InnerCode', 'SecuCode']]
#     # fund_innercodes = get_all_InnerCodes(fund_innercode)
#     if len(fund_codes) == 0:
#         return pd.DataFrame()
#     funds = fund_codes['SecuCode'].to_list()
#     query = """
#     SELECT end_date EndDate, year, month, monthly_return as fund_monthly_return
#     FROM mf_monthly_ret WHERE secucode in ({SecuCodes})
#     AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
#     """.format(SecuCodes=str(tuple(funds)).replace(',)', ')'),
#                start_date=month_start_date, end_date=month_end_date)
#     fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return fund_monthly_return
#
#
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


def get_monthly_return_distribution_by_zero(fund_index_return):
    period_list = ['monthly', 'quarter', 'annual']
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


# def get_rolling_returns(request_id, type, fund_innercode, index_code, freq):
#     fund_types = get_first_class_fund_type([fund_innercode])
#     first_class_type = fund_types['first_class_type'].iloc[0]
#     fund_type = fund_types['third_class_type'].iloc[0]
#     if first_class_type == '债券基金':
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
    query = """select third_class_type first_class_type from fund_type_orig where innercode = {fund}""".format(fund=fund)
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


# %%
def get_fund_and_index_interval_maximum_drawdown(request_id, type, fund_innercode, index_code):
    end_date = pd.datetime.today()
    fund_return = get_fund_complex_return(fund_innercode)
    if fund_return.empty:
        return pd.DataFrame()
    start_date = fund_return['EndDate'].iloc[0]
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    index_return = get_index_return(index_price)
    all_returns = fund_return.merge(
        index_return[['EndDate', 'log_return']], on='EndDate', how='outer')
    all_returns = all_returns.fillna(0).sort_values('EndDate').reset_index(drop=True)

    end_date = pd.to_datetime(end_date)
    fund_end_date = fund_return.iloc[-1]['EndDate']
    end_date = min(end_date, fund_end_date)
    all_returns = all_returns[all_returns['EndDate'] <= end_date]
    year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
    one_month_before = end_date + relativedelta(months=-1)
    three_months_before = end_date + relativedelta(months=-3)
    six_months_before = end_date + relativedelta(months=-6)
    one_year_before = end_date + relativedelta(years=-1)
    three_years_before = end_date + relativedelta(years=-3)
    five_years_before = end_date + relativedelta(years=-5)

    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years']
    start_list = [year_start, one_month_before, three_months_before,
                  six_months_before, one_year_before, three_years_before,
                  five_years_before, start_date]
    all_interval_mdds = list()
    for start_name, start in zip(start_names, start_list):
        all_interval_daily_return = all_returns[all_returns['EndDate'] >= start]
        all_interval_daily_return.loc[all_interval_daily_return['EndDate'] == start,
                                      ['complex_log_return', 'log_return']] = 0
        if all_interval_daily_return.empty:
            all_interval_mdds.append([start_name] + [np.nan, np.nan])
            continue
        all_interval_drawdown = get_dynamic_drawdown(all_interval_daily_return, asset_type='fund_index')
        all_interval_mdd = all_interval_drawdown[['fund', 'index']].min().to_list()
        all_interval_mdds.append([start_name] + all_interval_mdd)
    interval_mdds = pd.DataFrame(all_interval_mdds, columns=['intervals', 'fund_interval_mdds',
                                                             'index_interval_mdds'])
    start_index_list = {'year_start': 'maximum_drawdown_0', 'one_month': 'maximum_drawdown_1',
                        'three_months': 'maximum_drawdown_3', 'six_months': 'maximum_drawdown_6',
                        'one_year': 'maximum_drawdown_12', 'three_years': 'maximum_drawdown_36',
                        'five_years': 'maximum_drawdown_60'}
    class_drawdowns = pd.DataFrame()
    for start_name, start_index in start_index_list.items():
        query = """SELECT AVG({start_index}) class_interval_mdds from mf_maximum_drawdown_1 where EndDate = (
        select max(EndDate) from mf_maximum_drawdown_1) and {start_index} is not null and fund_type = (
        select distinct third_class_type from fund_type where innercode = {code})""".format(
            code=fund_innercode, start_index=start_index)
        class_drawdown = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        class_drawdown = class_drawdown[~class_drawdown['class_interval_mdds'].isnull()]
        if class_drawdown.empty:
            continue
        class_drawdown.index = [start_name]
        class_drawdowns = class_drawdowns.append(class_drawdown)
    if not class_drawdowns.empty:
        interval_mdds = interval_mdds.merge((- class_drawdowns).reset_index().rename(columns={'index': 'intervals'}),
                                        on='intervals', how='left')
    return {'interval_mdds': interval_mdds, 'start': start_date.strftime('%Y-%m-%d')}


def get_rolling_mdds(request_id, type, fund_innercode, index_code, freq):
    end_date = pd.datetime.today()
    if freq == 'annual':
        start_date = pd.date_range(end_date - pd.DateOffset(months=97), end_date, freq='YS')[-8:][0]
    elif freq == 'quarter':
        start_date = pd.date_range(end_date - pd.DateOffset(months=25), end_date, freq='QS')[-8:][0]
    else:  # freq == 'monthly'
        start_date = pd.date_range(end_date - pd.DateOffset(months=9), end_date, freq='MS')[-8:][0]
    fund_return = get_period_complex_return(fund_innercode, start_date, end_date)
    if fund_return.empty:
        return pd.DataFrame()
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    index_return = get_index_return(index_price)
    query = """select TradingDay EndDate, LOG(complex_return + 1) class from fund_class_index
    where class_type = (select distinct third_class_type from fund_type_orig where innercode = {code})
    and TradingDay >= '{start}'""".format(code=fund_innercode, start=start_date)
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
    if asset_return['fund'].isna().all():
        interval_mdd = pd.Series({'fund': np.nan})
        asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
        all_interval_drawdown = get_dynamic_drawdown_new(asset_return)
        all_interval_mdd = all_interval_drawdown[['index', 'class']].min()
        all_interval_mdd = interval_mdd.append(all_interval_mdd)
    else:
        asset_return.loc[asset_return['EndDate'] == start, ['fund', 'index', 'class']] = 0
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
def get_return_and_risk_indicators(request_id, type, fund_innercode, index_code, start_date, end_date, freq):
    if freq == 'monthly':
        fund_func = get_fund_monthly_return
        index_func = get_index_monthly_return
        fund_return_columns = ['year', 'month', 'fund_monthly_return']
        index_return_columns = ['year', 'month', 'index_monthly_return']
    elif freq == 'weekly':
        fund_func = get_fund_weekly_return
        index_func = get_index_weekly_return
        fund_return_columns = ['year', 'week', 'fund_weekly_return']
        index_return_columns = ['year', 'week', 'index_weekly_return']
    else:  # freq == 'daily'
        fund_func = get_period_complex_return
        index_func = get_index_price_from_daily_quote
        fund_return_columns = ['EndDate', 'fund_daily_return']
        index_return_columns = ['EndDate', 'index_daily_return']

    asset_return = fund_func(fund_innercode, start_date, end_date)
    if len(asset_return) == 0:
        return pd.DataFrame()
    start = asset_return['EndDate'].min()
    last_tradingday = get_last_tradingday(start)
    start_date_last = last_tradingday['EndDate'].iloc[0].strftime('%Y-%m-%d')
    index_return = index_func(index_code, start_date_last, end_date)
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
    asset_daily_return.iloc[0], index_daily_return.iloc[0] = 0, 0
    asset_interval_return = np.exp(asset_daily_return['fund_daily_return'].sum()) - 1
    index_interval_return = np.exp(index_daily_return['index_daily_return'].sum()) - 1
    if len(asset_daily_return) > 2:
        start_date = asset_daily_return.index.sort_values()[1]
        end_date = asset_daily_return.index.sort_values()[-1]
        day_num = (end_date - start_date).days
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
        asset_drawdown = get_dynamic_drawdown(asset_daily_return, asset_type='fund_daily')
        asset_maximum_drawdown = - asset_drawdown['fund_daily_drawdown'].min()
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
    asset_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(asset_return)
    index_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(asset_return)
    index_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    asset_mdd_recovery_months_num = calculate_maximum_drawdown_recovery_months_number(asset_return)
    index_mdd_recovery_months_num = calculate_maximum_drawdown_recovery_months_number(
        index_return[['EndDate', 'index_{freq}_return'.format(freq=freq)]])

    asset_annualized_volatility = calculate_annualized_volatility(asset_return_array, freq)
    index_annualized_volatility = calculate_annualized_volatility(index_return_array, freq)

    asset_downside_volatility = calculate_downside_volatility(asset_return_array, freq)
    index_downside_volatility = calculate_downside_volatility(index_return_array, freq)

    asset_tracking_error = calculate_tracking_error(asset_return_merged_array, index_return_merged_array, freq)
    index_tracking_error = 0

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
    return return_and_risk_indicators


def get_fund_weekly_return(fund_innercode, start_date, end_date):
    week_start_date = get_week_start_date(start_date)
    week_end_date = get_week_end_date(end_date)
    fund_codes = get_fund_secucodes([fund_innercode])
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    if len(fund_codes) == 0:
        return pd.DataFrame()
    fund_secucode = fund_codes['SecuCode'].iloc[0]
    query = """
    SELECT end_date EndDate, year, week, weekly_return as fund_weekly_return
    FROM mf_weekly_ret
    WHERE secucode = '{SecuCode}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(SecuCode=fund_secucode,
               start_date=week_start_date, end_date=week_end_date)
    fund_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_weekly_return


def get_index_weekly_return(index_code, start_date, end_date):
    week_start_date = get_week_start_date(start_date)
    week_end_date = get_week_end_date(end_date)
    index_price = get_index_price_from_daily_quote(
        index_code, week_start_date, week_end_date)
    index_return = get_index_return(index_price)
    if not index_return.empty:
        index_return['calendar'] = index_return['EndDate'].apply(
            lambda x: x.isocalendar())
        index_return['year'] = index_return['calendar'].apply(lambda x: x[0])
        index_return['week'] = index_return['calendar'].apply(lambda x: x[1])
        index_weekly_return = index_return.groupby(['year', 'week'])['log_return'].apply(
            lambda x: x.cumsum().iloc[-1])
        week_end_dates = index_return.groupby(['year', 'week'])['EndDate'].apply(
            lambda x: x.iloc[-1])
        week_end_dates = week_end_dates.reset_index()
        index_weekly_return = index_weekly_return.reset_index()
        index_weekly_return = index_weekly_return.rename(
            columns={'log_return': 'index_weekly_return'})
        index_weekly_return = index_weekly_return.merge(
            week_end_dates, on=['year', 'week'], how='left')
    else:
        index_weekly_return = pd.DataFrame()
    return index_weekly_return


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


def calculate_alpha_and_beta(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 252
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        alpha = model.params[0]
        alpha = np.exp(multiplier * alpha) - 1
        if len(y) > 1:
            beta = model.params[1]
        else:
            beta = np.nan
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta


def calculate_sharpe_ratio(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 252
        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        sharpe_ratio = (annualized_return - 0.03) / annualized_vol
    else:
        sharpe_ratio = np.nan
    return sharpe_ratio


def calculate_information_ratio(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 252
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        information_ratio = (asset_annualized_return
                             - index_annualized_return) / tracking_error
    else:
        information_ratio = np.nan
    return information_ratio


def calculate_sortino_ratio(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 252
        target_return = 0.03 / multiplier
        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility
    else:
        sortino_ratio = np.nan
    return sortino_ratio


def calculate_treynor_ratio(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 252
        rf = 0.03 / multiplier
        if len(asset_return[asset_return.values != 0]) == 0:
            return np.nan
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        beta = model.params[1]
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
            multiplier = 252
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        beta = model.params[1]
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
            multiplier = 252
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
        asset_return = asset_return.set_index('EndDate')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min().values[0]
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


def calculate_downside_volatility(asset_return, freq):
    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 252
    target_return = 0.03 / multiplier
    if not asset_return.empty:
        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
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
            multiplier = 252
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
            multiplier = 252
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


# %%
def get_rolling_return(asset_return):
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
    else:
        asset_return = asset_return.set_index('EndDate')
    # rolling
    periods_name = ['30_d', '90_d', '180_d', '270_d', '360_d']
    periods_time = [22, 66, 126, 189, 252]
    holding_return = {}
    for i in range(5):
        period = periods_name[i]
        period_time = periods_time[i]
        rolling_return = asset_return.rolling(int(period_time)).sum()
        rolling_return = rolling_return.dropna().reset_index(drop=True)
        if not rolling_return.empty:
            holding_return[period] = {}
            total = len(rolling_return)
            holding_return[period]['n10'] = rolling_return.query(
                "complex_log_return < {upper}".format(upper=-0.1)).count().iloc[0] / total
            holding_return[period]['n10_n5'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=-0.1, upper=-0.05)).count().iloc[0] / total
            holding_return[period]['n5_n2'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=-0.05, upper=-0.02)).count().iloc[0] / total
            holding_return[period]['n2_0'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=-0.02, upper=0)).count().iloc[0] / total
            holding_return[period]['0_p2'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0, upper=0.02)).count().iloc[0] / total
            holding_return[period]['p2_p5'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0.02, upper=0.05)).count().iloc[0] / total
            holding_return[period]['p5_p10'] = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0.05, upper=0.1)).count().iloc[0] / total
            holding_return[period]['p10'] = rolling_return.query(
                "complex_log_return >= {lower}".format(lower=0.1)).count().iloc[0] / total
        else:
            holding_return[period] = {}
    return holding_return


def get_return_forecast(request_id, type, fund_innercode, start_date, end_date):
    fund_type = get_first_class_fund_type([fund_innercode])['first_class_type'].iloc[0]
    if fund_type == '债券基金':
        index_code = 'H11001'
    else:
        index_code = '000300'
    asset_return = get_fund_historical_nv_and_return(
        fund_innercode, start_date, end_date)
    if len(asset_return) < 22:
        return {}
    asset_return = asset_return.iloc[1:]
    holding_return_fund = get_rolling_return(asset_return)
    start, end = asset_return['EndDate'].iloc[1], asset_return['EndDate'].iloc[-1]
    query = """select end_date EndDate, LOG(growth_rate + 1) complex_log_return from index_daily_quote
    where index_code = '{code}' and end_date >= '{start}' and end_date <= '{end}'""".format(code=index_code, start=start, end=end)
    index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    holding_return_index = get_rolling_return(index_return)
    holding_return = {'fund': holding_return_fund, 'index': holding_return_index}
    cum_freq_fund = pd.DataFrame(holding_return_fund).iloc[::-1].cumsum()
    cum_freq_index = pd.DataFrame(holding_return_index).iloc[::-1].cumsum()
    if cum_freq_fund.empty:
        return {}
    return_freq = {'fund': cum_freq_fund.loc[['p10', 'p5_p10', '0_p2']].reset_index(),
                   'index': cum_freq_index.loc[['p10', 'p5_p10', '0_p2']].reset_index()}
    cum_freq = cum_freq_fund.merge(cum_freq_index, left_index=True, right_index=True, how='outer')
    return_freq_new = {}
    for i in cum_freq_fund.columns:
        c_old = ['{i}_x'.format(i=i), '{i}_y'.format(i=i)]
        c_new = ['该基金', '沪深300' if index_code == '000300' else '中证全债']
        return_freq0 = cum_freq[c_old].rename(columns=dict(zip(c_old, c_new)))
        return_freq0 = return_freq0.loc[['p10', 'p5_p10', '0_p2']].reset_index()
        return_freq0['index'] = return_freq0['index'].apply(lambda x: '收益 > 10%' if x == 'p10' else (
            '收益 > 5%' if x == 'p5_p10' else '收益 > 0'))
        return_freq_new[i] = return_freq0
    holding_return['return_freq'] = return_freq
    holding_return['return_freq_new'] = return_freq_new
    return holding_return


def get_return_forecast_new(request_id, type, fund_innercode, start_date, end_date):
    remark1 = ""
    remark2 = ""
    remark3 = ""
    remark4 = ""
    remark5 = ""
    fund_return = get_return_forecast(request_id, type, fund_innercode, start_date, end_date)
    if len(fund_return) > 0:
        fund_return = fund_return['return_freq']['fund']
        p0 = fund_return[['30_d', '90_d', '180_d', '270_d', '360_d']]
        p0_30, p0_90, p0_180, p0_270, p0_360 = p0.loc[2].to_list()
        if ~np.isnan(p0_30):
            if p0_30 > 0.7:
                remark1 = "该基金%s至%s期间，买入并持有1个月，获利概率为%s%%，获利概率偏高，适合长期关注逢低买入。" % (
                start_date, end_date, round(p0_30 * 100, 2))
            elif p0_30 < 0.4:
                remark1 = "该基金%s至%s期间，买入并持有1个月，获利概率为%s%%，获利概率偏低，获利概率低，可以考虑其他基金。" % (
                    start_date, end_date, round(p0_30 * 100, 2))
            else:
                remark1 = "该基金%s至%s期间，买入并持有1个月，获利概率为%s%%，获利概率适中，中规中矩。" % (start_date, end_date, round(p0_30 * 100, 2))
        if ~np.isnan(p0_90):
            if p0_90 > 0.7:
                remark2 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率偏高，适合长期关注逢低买入。" % (
                start_date, end_date, round(p0_90 * 100, 2))
            elif p0_90 < 0.4:
                remark2 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率偏低，获利概率低，可以考虑其他基金。" % (
                    start_date, end_date, round(p0_90 * 100, 2))
            else:
                remark2 = "该基金%s至%s期间，买入并持有3个月，获利概率为%s%%，获利概率适中，中规中矩。" % (start_date, end_date, round(p0_90 * 100, 2))
        if ~np.isnan(p0_180):
            if p0_180 > 0.7:
                remark3 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率偏高，适合长期关注逢低买入。" % (
                    start_date, end_date, round(p0_180 * 100, 2))
            elif p0_180 < 0.4:
                remark3 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率偏低，获利概率低，可以考虑其他基金。" % (
                    start_date, end_date, round(p0_180 * 100, 2))
            else:
                remark3 = "该基金%s至%s期间，买入并持有6个月，获利概率为%s%%，获利概率适中，中规中矩。" % (start_date, end_date, round(p0_180 * 100, 2))
        if ~np.isnan(p0_270):
            if p0_270 > 0.7:
                remark4 = "该基金%s至%s期间，买入并持有9个月，获利概率为%s%%，获利概率偏高，适合长期关注逢低买入。" % (
                    start_date, end_date, round(p0_270 * 100, 2))
            elif p0_270 < 0.4:
                remark4 = "该基金%s至%s期间，买入并持有9个月，获利概率为%s%%，获利概率偏低，获利概率低，可以考虑其他基金。" % (
                    start_date, end_date, round(p0_270 * 100, 2))
            else:
                remark4 = "该基金%s至%s期间，买入并持有9个月，获利概率为%s%%，获利概率适中，中规中矩。" % (start_date, end_date, round(p0_270 * 100, 2))
        if ~np.isnan(p0_360):
            if p0_360 > 0.7:
                remark5 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率偏高，适合长期关注逢低买入。" % (
                start_date, end_date, round(p0_360 * 100, 2))
            elif p0_360 < 0.4:
                remark5 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率偏低，获利概率低，可以考虑其他基金。" % (
                    start_date, end_date, round(p0_360 * 100, 2))
            else:
                remark5 = "该基金%s至%s期间，买入并持有1年，获利概率为%s%%，获利概率适中，中规中矩。" % (start_date, end_date, round(p0_360 * 100, 2))
        return [remark1, remark2, remark3, remark4, remark5]
    else:
        return []


def get_return_forecast_new_2(fund_innercode):
    request_id, type = 111, 111
    fund_periods = get_fund_period(request_id, type, fund_innercode)
    if len(fund_periods) == 0:
        return ''
    start_date, end_date = fund_periods.iloc[6]['start_date'], fund_periods.iloc[6]['end_date']
    holding_return = get_return_forecast(request_id, type, fund_innercode, start_date, end_date)
    if len(holding_return) == 0:
        return ''
    else:
        holding_return_freq = holding_return['return_freq']['fund'].iloc[2]['360_d']
        return holding_return_freq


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


def get_index_con_vol(index_code, end_date):
    index_start_date = '2002-01-01'
    index_price = get_index_price_from_daily_quote(index_code, index_start_date, end_date)
    index_return = get_index_return(index_price)
    if index_return.empty:
        index_con_vol = pd.DataFrame(columns=['TradingDay', 'index_con_vol'])
    else:
        index_con_vol = fit_ewma(x=index_return['log_return'], decay_factor=0.94)
        index_con_vol = pd.DataFrame({'TradingDay': index_return['EndDate'],
                                      'index_con_vol': index_con_vol})
        index_con_vol = index_con_vol.reset_index(level=0, drop=True)
    return index_con_vol


def get_ewma_var_forcast(request_id, type, fund_innercode, start_date, end_date, index_code):
    fund_return = get_fund_complex_return(fund_innercode)
    fund_type = get_first_class_fund_type([fund_innercode])
    if not fund_type.empty:
        fund_type = fund_type['first_class_type'].iloc[0]
    else:
        fund_type = None
    fund_return = fund_return[fund_return['EndDate'] <= end_date].dropna(subset=['complex_log_return'])
    if fund_return.empty:
        return pd.DataFrame()
    index_con_vol = get_index_con_vol(index_code, end_date)
    if fund_type == '股票基金':
        fund_index_code = 'H11021'
        index_name = '中证股票型基金指数'
        high = 0.015561    # 高的占25%
        low = 0.008887     # 低的占25%
        threshold = pd.DataFrame({'high': [high],
                                  'low': [low]})
    elif fund_type == '混合基金':
        fund_index_code = 'H11022'
        index_name = '中证混合型基金指数'
        high = 0.012431
        low = 0.006583
        threshold = pd.DataFrame({'high': [high],
                                  'low': [low]})
    elif fund_type == '债券基金':
        fund_index_code = 'H11023'
        index_name = '中证债券型基金指数'
        high = 0.001930
        low = 0.001126
        threshold = pd.DataFrame({'high': [high],
                                  'low': [low]})
    else:
        fund_index_code = None
        threshold = pd.DataFrame()
    if fund_index_code is not None:
        fund_index_con_vol = get_index_con_vol(fund_index_code, end_date)
        fund_index_con_vol = fund_index_con_vol.rename(columns={'index_con_vol': 'fund_index_con_vol'})

    if len(fund_return) >= 20:
        fund_con_vol = fit_ewma(x=fund_return['complex_log_return'], decay_factor=0.94)
        fund_con_vol = pd.DataFrame({'TradingDay': fund_return['EndDate'],
                                     'fund_con_vol': fund_con_vol})
        fund_con_vol = fund_con_vol.reset_index(level=0, drop=True)
        min_date = fund_con_vol['TradingDay'].min()
        con_vols = pd.merge(index_con_vol, fund_con_vol, on='TradingDay', how='outer')
        if fund_index_code is not None:
            con_vols = pd.merge(con_vols, fund_index_con_vol, on='TradingDay', how='outer')
        con_vols = con_vols[(con_vols['TradingDay'] >= max(min_date, pd.to_datetime(start_date)))
                            & (con_vols['TradingDay'] <= end_date)]
        con_vols = con_vols.sort_values(by='TradingDay')
        result = {'con_vols': con_vols,
                  'threshold': threshold}
    else:
        result = pd.DataFrame()

    #    con_vols = {'fund_vars': fund_con_vol,
    #                'index_vars': index_con_vol}

    return result


# %%
def get_period_complex_return(fund_innercode, start_date, end_date):
    # fund_innercodes = get_all_InnerCodes(fund_innercode)
    # if len(fund_innercodes) == 0:
    #     return pd.DataFrame()
    # query = """
    # SELECT innercode InnerCode, end_date EndDate, UnitNV, complex_log_return FROM mf_return WHERE innercode in ({InnerCodes})
    # and end_date >= '{start}' and end_date <= '{end}' order by end_date asc
    # """.format(InnerCodes=','.join(str(i) for i in fund_innercodes), start=start_date, end=end_date)
    # fund_return = pd.read_sql(query, DbUtil.get_conn())
    # fund_return = fund_return.drop_duplicates(subset=['InnerCode', 'EndDate'], keep='first')
    # InnerCodes = fund_return[['InnerCode']].drop_duplicates()['InnerCode'].to_list()
    # fund_return_all = pd.DataFrame()
    # for i in range(len(InnerCodes)):
    #     code = InnerCodes[i]
    #     if i > 1:
    #         fund_i = fund_return[fund_return['InnerCode'] == code]
    #         fund_i['complex_log_return'].iloc[0] = np.log(fund_i['UnitNV'].iloc[0] / fund_j['UnitNV'].iloc[-1])
    #         fund_j = fund_i
    #     else:
    #         fund_j = fund_return[fund_return['InnerCode'] == code]
    #     fund_return_all = fund_return_all.append(fund_j)
    # if fund_return_all.empty:
    #     return pd.DataFrame()
    # query = """select min(EndDate) minEndDate from mutual_fund_ret where InnerCode in ({InnerCodes})""".format(
    #     InnerCodes=','.join(str(i) for i in fund_innercodes))
    # start_date0 = pd.read_sql(query, DbUtil.get_conn())['minEndDate'].iloc[0]
    # if pd.to_datetime(start_date) <= start_date0:
    #     start = fund_return_all['EndDate'].min()
    #     fund_return_all.loc[fund_return_all['EndDate'] == start, 'complex_log_return'] = 0
    # fund_return_all = fund_return_all.dropna(subset=['complex_log_return'])
    # fund_return_all = fund_return_all[['EndDate', 'complex_log_return']]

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
        elif duration < 365*3:
            periods = [1]
        elif duration < 365*5:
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


# def get_fund_monthly_return(secucode, start_date, end_date):
#     month_start_date = get_month_start_date(start_date)
#     month_end_date = get_month_end_date(end_date)
#     query = """
#     SELECT end_date EndDate, year, month, monthly_return fund_monthly_return
#     FROM mf_monthly_ret WHERE secucode = '{fund_code}'
#     AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
#     """.format(fund_code=secucode, start_date=month_start_date, end_date=month_end_date)
#     fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return fund_monthly_return
#
#
# def get_fund_quarterly_return(secucode, start_date, end_date):
#     quarter_start_date = get_quarter_start_date(start_date)
#     quarter_end_date = get_quarter_end_date(end_date)
#     query = """
#     SELECT end_date EndDate, year, quarter, quarterly_return fund_quarter_return
#     FROM mf_quarterly_ret WHERE secucode = '{fund_code}'
#     AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
#     """.format(fund_code=secucode, start_date=quarter_start_date, end_date=quarter_end_date)
#     fund_quarterly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return fund_quarterly_return
#
#
# def get_fund_yearly_return(secucode, start_date, end_date):
#     year_start_date = get_year_start_date(start_date)
#     year_end_date = get_year_end_date(end_date)
#     query = """
#     SELECT end_date EndDate, year, yearly_return fund_annual_return
#     FROM mf_yearly_ret WHERE secucode = '{fund_code}'
#     AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
#     """.format(fund_code=secucode, start_date=year_start_date, end_date=year_end_date)
#     fund_yearly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return fund_yearly_return
#
#
# def get_index_monthly_return(index_code, start_date, end_date):
#     month_start_date = get_month_start_date(start_date)
#     month_end_date = get_month_end_date(end_date)
#     query = """
#     select end_date EndDate, year, month, monthly_return as index_monthly_return
#     from index_monthly_ret
#     where index_code = '{index_code}'
#     and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
#     """.format(index_code=index_code, start_date=month_start_date, end_date=month_end_date)
#     index_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return index_monthly_return
#
#
# def get_index_quarterly_return(index_code, start_date, end_date):
#     quarter_start_date = get_quarter_start_date(start_date)
#     quarter_end_date = get_quarter_end_date(end_date)
#     query = """
#     select end_date EndDate, year, quarter, quarterly_return as index_quarter_return
#     from index_quarterly_ret
#     where index_code = '{index_code}'
#     and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
#     """.format(index_code=index_code, start_date=quarter_start_date, end_date=quarter_end_date)
#     index_quarterly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return index_quarterly_return
#
#
# def get_index_yearly_return(index_code, start_date, end_date):
#     year_start_date = get_year_start_date(start_date)
#     year_end_date = get_year_end_date(end_date)
#     query = """
#     select end_date EndDate, year, yearly_return as index_annual_return
#     from index_yearly_ret
#     where index_code = '{index_code}'
#     and end_date >= '{start_date}' and end_date <= '{end_date}' order by end_date asc
#     """.format(index_code=index_code, start_date=year_start_date, end_date=year_end_date)
#     index_yearly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     return index_yearly_return
#
#
# def get_fund_and_index_monthly_return(fund_secucode, index_code, start_date, end_date):
#     fund_monthly_return = get_fund_monthly_return(fund_secucode, start_date, end_date)
#     if not fund_monthly_return.empty:
#         fund_monthly_return = fund_monthly_return[['EndDate', 'year', 'month', 'fund_monthly_return']]
#         index_monthly_return = get_index_monthly_return(index_code, start_date, end_date)
#         index_monthly_return = index_monthly_return.drop('EndDate', axis=1)
#         fund_and_index_monthly_return = pd.merge(fund_monthly_return, index_monthly_return,
#                                                  on=['year', 'month'], how='left')
#         fund_and_index_monthly_return = fund_and_index_monthly_return.fillna(0)
#         return fund_and_index_monthly_return
#     else:
#         return pd.DataFrame()
#
#
# def get_fund_and_index_quarterly_return(fund_secucode, index_code, start_date, end_date):
#     fund_quarterly_return = get_fund_quarterly_return(fund_secucode, start_date, end_date)
#     if not fund_quarterly_return.empty:
#         fund_quarterly_return = fund_quarterly_return[['EndDate', 'year', 'quarter', 'fund_quarter_return']]
#         index_quarterly_return = get_index_quarterly_return(index_code, start_date, end_date)
#         index_quarterly_return = index_quarterly_return.drop('EndDate', axis=1)
#         fund_and_index_quarterly_return = pd.merge(fund_quarterly_return, index_quarterly_return,
#                                                  on=['year', 'quarter'], how='left')
#         fund_and_index_quarterly_return = fund_and_index_quarterly_return.fillna(0)
#         return fund_and_index_quarterly_return
#     else:
#         return pd.DataFrame()
#
#
# def get_fund_and_index_yearly_return(fund_secucode, index_code, start_date, end_date):
#     fund_yearly_return = get_fund_yearly_return(fund_secucode, start_date, end_date)
#     if not fund_yearly_return.empty:
#         fund_yearly_return = fund_yearly_return[['EndDate', 'year', 'fund_annual_return']]
#         index_yearly_return = get_index_yearly_return(index_code, start_date, end_date)
#         index_yearly_return = index_yearly_return.drop('EndDate', axis=1)
#         fund_and_index_yearly_return = pd.merge(fund_yearly_return, index_yearly_return, on='year', how='left')
#         fund_and_index_yearly_return = fund_and_index_yearly_return.fillna(0)
#         return fund_and_index_yearly_return
#     else:
#         return pd.DataFrame()
#
#
# def get_month_start_date(date):
#     date = pd.to_datetime(date)
#     month_start_date = date if date.is_month_start else date - pd.offsets.MonthBegin()
#     return month_start_date
#
#
# def get_month_end_date(date):
#     date = pd.to_datetime(date)
#     month_end_date = date if date.is_month_end else date + pd.offsets.MonthEnd()
#     return month_end_date
#
#
# def get_quarter_start_date(date):
#     date = pd.to_datetime(date)
#     quarter_start_date = date if date.is_quarter_start else date - pd.tseries.offsets.QuarterBegin(startingMonth=1)
#     return quarter_start_date
#
#
# def get_quarter_end_date(date):
#     date = pd.to_datetime(date)
#     quarter_end_date = date if date.is_quarter_end else date + pd.tseries.offsets.QuarterEnd(startingMonth=3)
#     return quarter_end_date
#
#
# def get_year_start_date(date):
#     date = pd.to_datetime(date)
#     year_start_date = date if date.is_year_start else date - pd.offsets.YearBegin()
#     return year_start_date
#
#
# def get_year_end_date(date):
#     date = pd.to_datetime(date)
#     year_end_date = date if date.is_year_end else date + pd.offsets.YearEnd()
#     return year_end_date
#
#
# def get_monthly_rolling_returns(fund_secucode, fund_type, index_code):
#     query = """
#         select mm.*, mk.rank_num, rank_all_num from (
#         select mr.secucode, mr.end_date, mr.year, mr.month, mr.monthly_return
#         from mf_monthly_ret mr join fund_type ft
#         on mr.secucode = ft.secucode
#         join (select end_date, year, month from mf_monthly_ret where secucode = '%s' order by end_date desc limit 8) dt
#         on mr.year = dt.year
#         and mr.month = dt.month
#         and ft.first_class_type = '%s') mm
#         join mf_monthly_ret_ranking mk
#         on mm.secucode = mk.secucode
#         and mm.year = mk.year
#         and mm.month = mk.month
#         """ % (fund_secucode, fund_type)
#     monthly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     monthly_ret_avg = monthly_ret.groupby(['year', 'month'])['monthly_return'].mean().reset_index()
#     monthly_ret_avg = monthly_ret_avg.rename(
#         columns={'monthly_return': '同类平均({fund_type})'.format(fund_type=fund_type)})
#     fund_monthly_ret = monthly_ret[monthly_ret['secucode'] == fund_secucode].reset_index(level=0, drop=True)
#     max_date = fund_monthly_ret['end_date'].max()
#     max_date = get_month_end_date(max_date)
#     query = """
#         select year, month, monthly_return as '%s'
#         from index_monthly_ret
#         where index_code = '%s'
#         and end_date <= '%s'
#         order by end_date desc
#         limit 8
#         """ % (index_code, index_code, max_date)
#     index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     fund_monthly_ret = fund_monthly_ret.merge(monthly_ret_avg, on=['year', 'month'], how='left')
#     fund_monthly_ret = fund_monthly_ret.merge(index_return, on=['year', 'month'], how='left')
#     fund_monthly_ret['同类排名'] = fund_monthly_ret['rank_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) + \
#                                '|' + fund_monthly_ret['rank_all_num'].apply(
#         lambda x: '--' if np.isnan(x) else str(int(x)))
#     fund_monthly_ret['date'] = fund_monthly_ret['year'].apply(lambda x: str(int(x))) + '-' + \
#                                fund_monthly_ret['month'].apply(lambda x: str(int(x)))
#     fund_monthly_ret.loc[fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
#     fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.25)
#                          & (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
#     fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.5)
#                          & (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
#     fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
#     fund_monthly_ret = fund_monthly_ret.drop(['secucode', 'end_date', 'year', 'month', 'rank_num', 'rank_all_num'],
#                                              axis=1)
#     fund_monthly_ret = fund_monthly_ret.rename(columns={'monthly_return': '阶段涨幅', '000300': '沪深300',
#                                                         'H11001': '中证全债', 'quartile': '四分位排名'})
#     fund_monthly_ret = fund_monthly_ret.set_index('date')
#     rolling_returns = fund_monthly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
#     rolling_returns = dict(rolling_returns)
#     rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
#     rolling_returns['sort'] = list(rolling_returns.keys())
#     return rolling_returns
#
#
# def get_quarterly_rolling_returns(fund_secucode, fund_type, index_code):
#     query = """
#         select mm.*, mk.rank_num, rank_all_num from (
#         select mr.secucode, mr.end_date, mr.year, mr.quarter, mr.quarterly_return
#         from mf_quarterly_ret mr join fund_type ft
#         on mr.secucode = ft.secucode
#         join (select end_date, year, quarter from mf_quarterly_ret where secucode = '%s' order by end_date desc limit 8) dt
#         on mr.year = dt.year
#         and mr.quarter = dt.quarter
#         and ft.first_class_type = '%s') mm
#         join mf_quarterly_ret_ranking mk
#         on mm.secucode = mk.secucode
#         and mm.year = mk.year
#         and mm.quarter = mk.quarter
#         """ % (fund_secucode, fund_type)
#     quarterly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     quarterly_ret_avg = quarterly_ret.groupby(['year', 'quarter'])['quarterly_return'].mean().reset_index()
#     quarterly_ret_avg = quarterly_ret_avg.rename(
#         columns={'quarterly_return': '同类平均({fund_type})'.format(fund_type=fund_type)})
#     fund_quarterly_ret = quarterly_ret[quarterly_ret['secucode'] == fund_secucode].reset_index(level=0, drop=True)
#     max_date = fund_quarterly_ret['end_date'].max()
#     max_date = get_quarter_end_date(max_date)
#     query = """
#         select year, quarter, quarterly_return as '%s'
#         from index_quarterly_ret
#         where index_code = '%s'
#         and end_date <= '%s'
#         order by end_date desc
#         limit 8
#         """ % (index_code, index_code, max_date)
#     index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     fund_quarterly_ret = fund_quarterly_ret.merge(quarterly_ret_avg, on=['year', 'quarter'], how='left')
#     fund_quarterly_ret = fund_quarterly_ret.merge(index_return, on=['year', 'quarter'], how='left')
#     fund_quarterly_ret['同类排名'] = fund_quarterly_ret['rank_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) + \
#                                '|' + fund_quarterly_ret['rank_all_num'].apply(
#         lambda x: '--' if np.isnan(x) else str(int(x)))
#     fund_quarterly_ret['date'] = fund_quarterly_ret['year'].apply(lambda x: str(int(x))) + '-' + \
#                                fund_quarterly_ret['quarter'].apply(lambda x: str(int(x)))
#     fund_quarterly_ret.loc[fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
#     fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.25)
#                          & (fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
#     fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.5)
#                          & (fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
#     fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
#     fund_quarterly_ret = fund_quarterly_ret.drop(['secucode', 'end_date', 'year', 'quarter', 'rank_num', 'rank_all_num'],
#                                              axis=1)
#     fund_quarterly_ret = fund_quarterly_ret.rename(columns={'quarterly_return': '阶段涨幅', '000300': '沪深300',
#                                                         'H11001': '中证全债', 'quartile': '四分位排名'})
#     fund_quarterly_ret = fund_quarterly_ret.set_index('date')
#     rolling_returns = fund_quarterly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
#     rolling_returns = dict(rolling_returns)
#     rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
#     rolling_returns['sort'] = list(rolling_returns.keys())
#     return rolling_returns
#
#
# def get_yearly_rolling_returns(fund_secucode, fund_type, index_code):
#     query = """
#         select mm.*, mk.rank_num, rank_all_num from (
#         select mr.secucode, mr.end_date, mr.year, mr.yearly_return
#         from mf_yearly_ret mr join fund_type ft
#         on mr.secucode = ft.secucode
#         join (select end_date, year from mf_yearly_ret where secucode = '%s' order by end_date desc limit 8) dt
#         on mr.year = dt.year
#         and ft.first_class_type = '%s') mm
#         join mf_yearly_ret_ranking mk
#         on mm.secucode = mk.secucode
#         and mm.year = mk.year
#         """ % (fund_secucode, fund_type)
#     yearly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     yearly_ret_avg = yearly_ret.groupby('year')['yearly_return'].mean().reset_index()
#     yearly_ret_avg = yearly_ret_avg.rename(
#         columns={'yearly_return': '同类平均({fund_type})'.format(fund_type=fund_type)})
#     fund_yearly_ret = yearly_ret[yearly_ret['secucode'] == fund_secucode].reset_index(level=0, drop=True)
#     max_date = fund_yearly_ret['end_date'].max()
#     max_date = get_year_end_date(max_date)
#     query = """
#         select year, yearly_return as '%s'
#         from index_yearly_ret
#         where index_code = '%s'
#         and end_date <= '%s'
#         order by end_date desc
#         limit 8
#         """ % (index_code, index_code, max_date)
#     index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     fund_yearly_ret = fund_yearly_ret.merge(yearly_ret_avg, on='year', how='left')
#     fund_yearly_ret = fund_yearly_ret.merge(index_return, on='year', how='left')
#     fund_yearly_ret['同类排名'] = fund_yearly_ret['rank_num'].apply(lambda x: '--' if np.isnan(x) else str(int(x))) + \
#                                '|' + fund_yearly_ret['rank_all_num'].apply(
#         lambda x: '--' if np.isnan(x) else str(int(x)))
#     fund_yearly_ret.loc[fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
#     fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.25)
#                          & (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
#     fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.5)
#                          & (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
#     fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
#     fund_yearly_ret = fund_yearly_ret.drop(['secucode', 'end_date', 'rank_num', 'rank_all_num'], axis=1)
#     fund_yearly_ret = fund_yearly_ret.rename(columns={'yearly_return': '阶段涨幅', '000300': '沪深300',
#                                                         'H11001': '中证全债', 'quartile': '四分位排名'})
#     fund_yearly_ret = fund_yearly_ret.set_index('year')
#     rolling_returns = fund_yearly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
#     rolling_returns = dict(rolling_returns)
#     rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
#     rolling_returns['sort'] = list(rolling_returns.keys())
#     return rolling_returns
#
#
# def get_rolling_returns(request_id, type, fund_innercode, index_code, freq):
#     fund_type = get_first_class_fund_type([fund_innercode])['first_class_type'].iloc[0]
#     fund_secucode = get_fund_secucodes([fund_innercode])
#     fund_secucode = fund_secucode['SecuCode'].iloc[0]
#     if fund_type == '债券型':
#         index_code = 'H11001'
#     else:
#         index_code = '000300'
#     if freq == 'monthly':
#         rolling_returns = get_monthly_rolling_returns(fund_secucode, fund_type, index_code)
#     elif freq == 'quarter':
#         rolling_returns = get_quarterly_rolling_returns(fund_secucode, fund_type, index_code)
#     else:
#         rolling_returns = get_yearly_rolling_returns(fund_secucode, fund_type, index_code)
#     return rolling_returns

"""
save fund indicators - END
"""

if __name__ == '__main__':
    fund_innercode = 2998
    start_date = '2005-01-17'
    end_date = '2022-02-14'
    index_code = '000300'
    request_id = '1111'
    type = 'get_ewma_var_forcast'
    freq = 'daily'
    code_dura=[6999, 4844]
    # n = get_return_forecast_new(request_id, type, fund_innercode, start_date, end_date)
    # mic = get_return_and_risk_indicators(1, 1, fund_innercode, index_code, start_date, end_date, freq)
    # df = get_fund_and_index_interval_maximum_drawdown(request_id, type, fund_innercode, index_code)
    df = get_fund_return_and_distribution(request_id, type, fund_innercode, index_code, start_date, end_date)
    # df = get_return_and_risk_indicators(request_id, type, fund_innercode, index_code, start_date, end_date, freq)
#    con_vols = get_ewma_var_forcast(request_id, type, fund_innercode, start_date, end_date, index_code)
#     index_codes = ['000300', 'H11001']
#     fund_index_vars = calculate_fund_index_realized_vols(index_codes)
#     index_vol = fund_index_vars[fund_index_vars['index_code']=='H11001']
#     res = sts.chi2.fit(index_vol['realized_vol'])
#
#     sts.chi2.ppf(0.25, df=res[0], loc=res[1], scale=res[2])
#     plt.plot(index_vol['realized_vol'])
#     plt.show()

