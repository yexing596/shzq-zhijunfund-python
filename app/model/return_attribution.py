# %%
# !/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np

from app.repository.fund_hist_type import get_all_funds_hist_type, \
    get_all_funds_hist_type_historical_industry_contribution_ranking
from app.utils import *
from app.common.log import logger
from app.model.shares_industry import *
from app.model.product_summary import get_all_InnerCodes
from app.repository import LC_ExgIndustry as LC_exg
import datetime
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.repository import fund_information as fi
from app.model.product_summary import get_index_price_from_daily_quote, \
    get_index_return, get_benchmark_return
import statsmodels.api as sm


# %%
# stock_industry_allocation_vachange
def get_stock_portfolio_details(fund_innercode, start_date, end_date):
    fund_innercodes = get_all_InnerCodes(fund_innercode)
    spd = []
    for i in fund_innercodes:
        query = """
        select ReportDate, YEAR(ReportDate) as Year, FLOOR((QUARTER(ReportDate) + 1) / 2) as Half,
          StockInnerCode as InnerCode, RatioInNV as Weight
        from MF_StockPortfolioDetail
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select main_secucode from zhijunfund.fund_information
            where InnerCode = {InnerCode}))
        and ReportDate >= '{start_date}'
        and ReportDate <= '{end_date}'
        order by ReportDate asc
        """.format(InnerCode=i, start_date=start_date, end_date=end_date)
        stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
        stock_portfolio_details['calendar'] = stock_portfolio_details['Year'].apply(lambda x: str(x)) + '-' \
                                              + stock_portfolio_details['Half'].apply(lambda x: str(x))
        spd.append(stock_portfolio_details)
    stock_portfolio_details = pd.concat(spd).sort_values(['ReportDate', 'Weight']).reset_index(drop=True)
    return stock_portfolio_details


def get_is_half_end(date):
    if date.is_year_end | ((date.month == 6) & (date.day == 30)):
        return 0
    else:
        return 1


def get_month_start_date(date):
    date = pd.to_datetime(date)
    month_start_date = date if date.is_month_start else date - pd.offsets.MonthBegin()
    return month_start_date


def get_fund_industry_allocation_vachange(request_id, type, fund_innercode, start_date,
                                          end_date, industry_standard, port_type):
    if port_type == 'top10':
        industry_allocation_vachange = get_top10_industry_allocation_vachange(
            request_id, type, fund_innercode, start_date, end_date, industry_standard)
    else:
        industry_allocation_vachange = get_all_industry_allocation_vachange(
            request_id, type, fund_innercode, start_date, end_date, industry_standard)
    return industry_allocation_vachange


def get_all_industry_allocation_vachange(request_id, type, fund_innercode, start_date, end_date, industry_standard):
    logger.info('1')
    # 取开始日期的上个季度末开始的持仓数据
    start_date = pd.Timestamp(start_date)
    last_half_start_date = start_date - 2 * pd.offsets.QuarterEnd() * get_is_half_end(start_date)
    stock_portfolio_details = get_stock_portfolio_details(fund_innercode, last_half_start_date, end_date)
    if stock_portfolio_details.empty:
        return {}
    stock_portfolio_details = stock_portfolio_details.rename(columns={'ReportDate': 'EndDate', 'Weight': 'RatioInNV'})
    logger.info('2')
    # 取tradingdays，并merge获得完整持仓，注：不显示第一次公布季报之前的数据
    fund_start_date = stock_portfolio_details['EndDate'].min()
    start_date = max(start_date, fund_start_date).strftime('%Y-%m-%d')
    # 透视表
    stock_portfolio_pivot = stock_portfolio_details.pivot_table(
        values='RatioInNV', index='EndDate', columns='InnerCode')
    codes = stock_portfolio_pivot.columns
    # merge tradingdays
    tradingdays = get_period_tradingdays(start_date, end_date)
    stock_portfolio_pivot = tradingdays.merge(
        stock_portfolio_pivot, left_on='EndDate', right_index=True, how='outer')
    stock_portfolio_pivot = stock_portfolio_pivot.sort_values('EndDate').reset_index(drop=True)
    # 获取half year，注：half year 表示前半年还是后半年， shift(-1)了一下
    stock_portfolio_pivot['calendar'] = stock_portfolio_pivot['EndDate'].apply(
        lambda EndDate: '{year}-{half}'.format(year=EndDate.year, half=int((EndDate.quarter + 1) / 2))).shift(-1)
    last_half_date = stock_portfolio_pivot.iloc[-1]['EndDate'] + pd.Timedelta(days=1)
    stock_portfolio_pivot.loc[stock_portfolio_pivot['calendar'].isna(), 'calendar'] = '{year}-{half}'.format(
        year=last_half_date.year, half=int((last_half_date.quarter + 1) / 2))
    # 填充数据
    stock_portfolio_pivot = stock_portfolio_pivot.groupby('calendar').ffill()
    stock_portfolio_pivot[codes] = stock_portfolio_pivot[codes].shift(1)
    stock_portfolio_pivot = tradingdays.merge(stock_portfolio_pivot, on='EndDate', how='left')
    # 若最后日期在新一个半年报公布之前，仍需要计算净值走势
    last_quarter_end = stock_portfolio_pivot.EndDate.max() - pd.offsets.QuarterEnd()
    stock_portfolio_pivot_new = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] >= last_quarter_end]
    stock_portfolio_pivot_new1 = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] > last_quarter_end][codes]
    if stock_portfolio_pivot_new1.isna().all().all():
        stock_portfolio_pivot_new = stock_portfolio_pivot_new.ffill()
        stock_portfolio_pivot = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] < last_quarter_end].append(
            stock_portfolio_pivot_new)
    stock_portfolio_tradingdays = pd.melt(stock_portfolio_pivot, id_vars='EndDate',
                                          var_name='InnerCode', value_name='RatioInNV')
    stock_portfolio_tradingdays = stock_portfolio_tradingdays.dropna(subset=['RatioInNV']).reset_index(drop=True)
    logger.info('3')
    stock_portfolio = stock_portfolio_tradingdays.copy()
    # 取行业
    astock_industry = get_astock_industry(codes, industry_standard)
    logger.info('4')
    #astock_return = get_astock_return(codes, start_date, end_date)
    astock_return, kcstock_return = get_astock_and_kcstock_return(codes, start_date, end_date)
    logger.info('5')
    stock_portfolio = stock_portfolio.merge(astock_industry, on='InnerCode', how='left')
    stock_portfolio = stock_portfolio.merge(astock_return, on=['InnerCode', 'EndDate'], how='left')
    logger.info('5.1')
    kcstock_industry = get_kcshares_industry(codes, industry_standard)
    logger.info('5.2')
    hstock_industry = get_hshares_industry(codes, industry_standard)
    logger.info('6')
    if not kcstock_industry.empty:
        #kcstock_return = get_kcstock_return(codes, start_date, end_date)
        logger.info('6.1')
        stock_portfolio = stock_portfolio.merge(kcstock_industry, on='InnerCode', how='left')
        stock_portfolio = stock_portfolio.merge(kcstock_return, on=['InnerCode', 'EndDate'], how='left')
        logger.info('6.2')
        stock_portfolio.loc[stock_portfolio['Industry'].isna(), 'Industry'] = stock_portfolio['kc_Industry']
        stock_portfolio.loc[stock_portfolio['a_return'].isna(), 'a_return'] = stock_portfolio['kc_return']
        logger.info('6.3')
    if not hstock_industry.empty:
        hstock_return = get_hstock_return(codes, start_date, end_date)
        logger.info('6.4')
        stock_portfolio = stock_portfolio.merge(hstock_industry, on='InnerCode', how='left')
        stock_portfolio = stock_portfolio.merge(hstock_return, on=['InnerCode', 'EndDate'], how='left')
        logger.info('6.5')
        stock_portfolio.loc[stock_portfolio['Industry'].isna(), 'Industry'] = stock_portfolio['h_Industry']
        stock_portfolio.loc[stock_portfolio['a_return'].isna(), 'a_return'] = stock_portfolio['h_return']
    stock_portfolio = stock_portfolio.rename(columns={'a_return': 'simple_return'})
    logger.info('7')
    # 港股和A股交易日期的差别，以及数据库中没有相关数据
    stock_portfolio['Industry'] = stock_portfolio['Industry'].fillna('其他')
    stock_portfolio['simple_return'] = stock_portfolio['simple_return'].fillna(1)

    # 股票行业分布
    industry_allocation = stock_portfolio.groupby(['EndDate', 'Industry'])['RatioInNV'].sum()
    industry_allocation = industry_allocation.reset_index()
    # 股票行业收益占比
    stock_portfolio = stock_portfolio.sort_values(['InnerCode', 'EndDate']).reset_index(drop=True)
    stock_portfolio['va'] = stock_portfolio['RatioInNV'] * (stock_portfolio['simple_return'] - 1)
    stock_portfolio = stock_portfolio.dropna(subset=['RatioInNV'])
    va_all = stock_portfolio[['EndDate', 'va']].groupby('EndDate').sum().reset_index().rename(columns={'va': 'va_all'})
    stock_portfolio = stock_portfolio.merge(va_all, on='EndDate', how='left')
    stock_portfolio['va_cum'] = stock_portfolio.groupby('InnerCode').apply(
        lambda x: (1 + x['va_all']).cumprod() * x['va']).reset_index(level=0)[0]
    industry_vachange = stock_portfolio.groupby(['EndDate', 'Industry'])['va_cum'].sum()
    industry_vachange = industry_vachange.reset_index()
    industry_allocation = industry_allocation.pivot_table(
        values='RatioInNV', index='EndDate', columns='Industry')
    industry_allocation = industry_allocation.reset_index().fillna(0)
    industry_vachange = industry_vachange.pivot_table(
        values='va_cum', index='EndDate', columns='Industry')
    industry_vachange = industry_vachange.fillna(0).cumsum().reset_index()
    # industry_vachange = industry_vachange.reset_index().fillna(0)
    if industry_standard in ['zz', 'zx']:
        for other in ['其他-港股', '其他-科创板']:
            industry_change0 = industry_allocation.columns
            if other in industry_change0:
                industry_change0 = list(industry_change0[~np.isin(industry_change0, [other])]) + [other]
            industry_allocation = industry_allocation[industry_change0]
            industry_change1 = industry_vachange.columns
            if other in industry_change1:
                industry_change1 = list(industry_change1[~np.isin(industry_change1, [other])]) + [other]
            industry_vachange = industry_vachange[industry_change1]
    industry_allocation_vachange = {
        'industry_allocation': industry_allocation,
        'industry_vachange': industry_vachange}
    logger.info('8')
    return industry_allocation_vachange


def get_period_tradingdays(start_date, end_date, if_hk=1):
    if if_hk:
        SecuMarket = [83, 72]
    else:
        SecuMarket = [83]
    query = """
    SELECT distinct TradingDate as EndDate
    FROM QT_TradingDayNew
    WHERE IfTradingDay = 1
    AND SecuMarket in ({SecuMarket})
    AND TradingDate >= '{start_date}'
    AND TradingDate <= '{end_date}'
    order by TradingDate asc
    """.format(SecuMarket=','.join(str(m) for m in SecuMarket),
               start_date=start_date, end_date=end_date)
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return tradingdays


def get_fund_stock_portfolio(fund_innercode, start_date, end_date):
    # 取开始日期的上个季度末开始的持仓数据
    start_date = pd.Timestamp(start_date)
    last_half_start_date = start_date - 2 * pd.offsets.QuarterEnd() * get_is_half_end(start_date)
    stock_portfolio_details = get_stock_portfolio_details(fund_innercode, last_half_start_date, end_date)
    # 取tradingdays，并merge获得完整持仓，注：不显示第一次公布季报之前的数据
    fund_start_date = stock_portfolio_details['EndDate'].min()
    start_date = max(start_date, fund_start_date).strftime('%Y-%m-%d')
    # 透视表
    stock_portfolio_pivot = stock_portfolio_details.pivot_table(
        values='RatioInNV', index='EndDate', columns='InnerCode')
    # merge tradingdays
    tradingdays = get_period_tradingdays(start_date, end_date)
    stock_portfolio_pivot = tradingdays.merge(
        stock_portfolio_pivot, left_on='EndDate', right_index=True, how='outer')
    stock_portfolio_pivot = stock_portfolio_pivot.sort_values('EndDate').reset_index(drop=True)
    # 获取half year，注：half year 表示前半年还是后半年， shift(-1)了一下
    stock_portfolio_pivot['calendar'] = stock_portfolio_pivot['EndDate'].apply(
        lambda EndDate: '{year}-{half}'.format(year=EndDate.year, half=int((EndDate.quarter + 1) / 2))).shift(-1)
    last_half_date = stock_portfolio_pivot.iloc[-1]['EndDate'] + pd.Timedelta(days=1)
    stock_portfolio_pivot.loc[stock_portfolio_pivot['calendar'].isna(), 'calendar'] = '{year}-{half}'.format(
        year=last_half_date.year, half=int((last_half_date.quarter + 1) / 2))
    # 填充数据
    stock_portfolio_pivot = stock_portfolio_pivot.groupby('calendar').ffill()
    stock_portfolio_pivot = tradingdays.merge(stock_portfolio_pivot, on='EndDate', how='left')
    stock_portfolio_tradingdays = pd.melt(stock_portfolio_pivot, id_vars='EndDate',
                                          var_name='InnerCode', value_name='RatioInNV')
    stock_portfolio_tradingdays = stock_portfolio_tradingdays.dropna(subset=['RatioInNV']).reset_index(drop=True)
    return stock_portfolio_tradingdays


# %%
# brinson分析
def fund_multi_brinson(request_id, type, fund_innercode, start_date,
                       end_date, index_code, industry_standard, port_type):
    if port_type == 'top10':
        industry_returns = fund_top10_multi_brinson(request_id, type, fund_innercode, start_date,
                                                    end_date, index_code, industry_standard)
    else:
        industry_returns = fund_all_multi_brinson(request_id, type, fund_innercode, start_date,
                                                  end_date, index_code, industry_standard)
    return industry_returns


# 全部持仓
def fund_all_multi_brinson(request_id, type, fund_innercode, start_date, end_date, index_code, industry_standard):
    logger.info('start')
    industry_data = LC_exg.get_astock_industry_all(industry_standard)
    fund_p_r = fund_brinson(fund_innercode, industry_data, start_date, end_date)
    if len(fund_p_r) == 0:
        return pd.DataFrame()
    calendars = fund_p_r['calendar'].unique()
    base_p_r = base_brinson(index_code, industry_data, start_date, end_date)
    fund_p_r = pd.merge(base_p_r, fund_p_r, on=['Industry', 'calendar'], how='outer')
    fund_p_r = fund_p_r[fund_p_r['calendar'].isin(calendars)]
    fund_p_r = fund_p_r.fillna(0)
    fund_p_r.sort_values('calendar', inplace=True)
    fund_w_all = fund_p_r.groupby('calendar')['w_b_y'].sum().reset_index().rename(columns={'w_b_y': 'fund_w_all'})
    fund_p_r = fund_p_r.merge(fund_w_all, on='calendar', how='left')
    fund_p_r['w_b_x'] = fund_p_r['w_b_x'] * fund_p_r['fund_w_all']
    fund_p_r['r_b'] = fund_p_r['w_b_x'] * fund_p_r['r_b_x']
    fund_p_r['r_p'] = fund_p_r['w_b_y'] * fund_p_r['r_b_y']
    fund_p_r['r_a'] = fund_p_r['w_b_y'] * fund_p_r['r_b_x']
    fund_p_r['r_s'] = fund_p_r['w_b_x'] * fund_p_r['r_b_y']
    total_return = fund_p_r[['calendar', 'r_b', 'r_p', 'r_a', 'r_s']].groupby('calendar').sum()
    total_return = (total_return + 1).cumprod()
    industry_returns = fund_p_r.groupby('Industry')[['calendar', 'r_b', 'r_p', 'r_a', 'r_s']].apply(
        lambda industry_return: industry_return.set_index('calendar') * total_return.shift(1).fillna(1))
    industry_returns = industry_returns.dropna(subset=['r_b']).reset_index()
    industry_returns = industry_returns.groupby('Industry')[['r_b', 'r_p', 'r_a', 'r_s']].sum()
    industry_returns['excess_effect'] = industry_returns['r_p'] - industry_returns['r_b']  # 超额收益
    industry_returns['allocation_effect'] = industry_returns['r_a'] - industry_returns['r_b']  # 配置效应
    industry_returns['selection_effect'] = industry_returns['r_p'] - industry_returns['r_a']  # 选股效应
    industry_returns = industry_returns[['excess_effect', 'allocation_effect', 'selection_effect']].reset_index()
    industry_returns = industry_returns.sort_values('excess_effect', ascending=False)
    industry_returns_total = pd.DataFrame(industry_returns.sum()).T
    industry_returns_total.loc[0]['Industry'] = '合计'
    industry_returns = pd.concat([industry_returns_total, industry_returns]).reset_index(drop=True)
    return industry_returns


def get_stock_HalfEnd_return(InnerCodes, start, end, if_a=1):
    query = """select InnerCode, SecuCode from SecuMain where InnerCode in ({InnerCodes})""".format(
        InnerCodes=','.join(str(i) for i in InnerCodes))
    codes = pd.read_sql(query, DbUtil.get_conn('jydb'))
    SecuCodes = codes['SecuCode'].to_list()
    return_columns = ['InnerCode', 'EndDate', 'Year', 'Half', 'simple_return']
    query = """
    select stock_price.code as SecuCode, stock_price.date as EndDate, YEAR(stock_price.date) as Year,
    FLOOR((QUARTER(stock_price.date) + 1) / 2) as Half, stock_price.close
    from stock_daily_quote stock_price right join ((
      select code, max(date) as maxEndDate from stock_daily_quote
      where date <= '{start}' and code in ('{codes}') group by code) union (
      select code, max(date) as maxEndDate from stock_daily_quote
      where date > '{start}' and date <= '{end}' and code in ('{codes}')
      group by code, YEAR(date), FLOOR((QUARTER(date) + 1) / 2))) maxEndDate
    on stock_price.code = maxEndDate.code and stock_price.date = maxEndDate.maxEndDate
    -- where stock_price.code in ('{codes}') 
    order by stock_price.code, stock_price.date asc
    """.format(codes="','".join(str(code) for code in SecuCodes), start=start, end=end)
    astock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if astock_HalfEnd_price.empty:
        astock_HalfEnd_return = pd.DataFrame()
    else:
        astock_HalfEnd_price['simple_return'] = astock_HalfEnd_price.groupby('SecuCode')['close'].apply(
            lambda close: close / close.shift(1) - 1)
        astock_HalfEnd_return = astock_HalfEnd_price.merge(codes, on='SecuCode', how='inner')[return_columns]
    if if_a:
        hstock_HalfEnd_return = pd.DataFrame(columns=return_columns, dtype=object)
        # kcstock_HalfEnd_return = pd.DataFrame(columns=return_columns)
    else:
        query = """
        select QT_HK.InnerCode, QT_HK.TradingDay as EndDate, YEAR(QT_HK.TradingDay) as Year,
        FLOOR((QUARTER(QT_HK.TradingDay) + 1) / 2) as Half, QT_HK.ClosePrice as close
        from QT_HKBefRehDQuote QT_HK right join ((
        select InnerCode, max(TradingDay) as maxEndDate from QT_HKBefRehDQuote
        where InnerCode in ({InnerCodes}) and TradingDay <= '{start}' group by InnerCode) union (
        select InnerCode, max(TradingDay) as maxEndDate from QT_HKBefRehDQuote
        where InnerCode in ({InnerCodes}) and TradingDay > '{start}' and TradingDay <= '{end}'
        group by InnerCode, YEAR(TradingDay), FLOOR((QUARTER(TradingDay) + 1) / 2))) maxEndDate
        on QT_HK.InnerCode = maxEndDate.InnerCode and QT_HK.TradingDay = maxEndDate.maxEndDate
        where QT_HK.InnerCode in ({InnerCodes}) order by QT_HK.InnerCode, QT_HK.TradingDay asc
        """.format(InnerCodes=','.join(str(InnerCode) for InnerCode in InnerCodes), start=start, end=end)
        hstock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if hstock_HalfEnd_price.empty:
            hstock_HalfEnd_return = pd.DataFrame()
        else:
            hstock_HalfEnd_price['simple_return'] = hstock_HalfEnd_price.groupby('InnerCode')['ClosePrice'].apply(
                lambda close: close / close.shift(1) - 1)
            hstock_HalfEnd_return = hstock_HalfEnd_price[return_columns]
        # query = """
        # select LC_STIB.InnerCode, LC_STIB.TradingDay as EndDate, YEAR(LC_STIB.TradingDay) as Year,
        # FLOOR((QUARTER(LC_STIB.TradingDay) + 1) / 2) as Half, LC_STIB.ClosePrice as close
        # from JYDB.LC_STIBDailyQuote LC_STIB right join ((
        # select InnerCode, max(TradingDay) as maxEndDate from JYDB.LC_STIBDailyQuote
        # where InnerCode in ({InnerCodes}) and TradingDay <= '{start}' group by InnerCode) union (
        # select InnerCode, max(TradingDay) as maxEndDate from JYDB.LC_STIBDailyQuote
        # where InnerCode in ({InnerCodes}) and TradingDay > '{start}' and TradingDay <= '{end}'
        # group by InnerCode, YEAR(TradingDay), FLOOR((QUARTER(TradingDay) + 1) / 2))) maxEndDate
        # on LC_STIB.InnerCode = maxEndDate.InnerCode and LC_STIB.TradingDay = maxEndDate.maxEndDate
        # where LC_STIB.InnerCode in ({InnerCodes}) order by LC_STIB.InnerCode, LC_STIB.TradingDay asc
        # """.format(InnerCodes=','.join(str(InnerCode) for InnerCode in InnerCodes), start=start, end=end)
        # kcstock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn())
        # if kcstock_HalfEnd_price.empty:
        #     kcstock_HalfEnd_return = pd.DataFrame()
        # else:
        #     kcstock_HalfEnd_price['simple_return'] = kcstock_HalfEnd_price.groupby('InnerCode')['ClosePrice'].apply(
        #         lambda close: close / close.shift(1) - 1)
        #     kcstock_HalfEnd_return = kcstock_HalfEnd_price[return_columns]
    stock_HalfEnd_return = pd.concat([astock_HalfEnd_return, hstock_HalfEnd_return])
    stock_HalfEnd_return['calendar'] = stock_HalfEnd_return['Year'].apply(lambda x: str(x)) + '-' \
                                       + stock_HalfEnd_return['Half'].apply(lambda x: str(x))
    return stock_HalfEnd_return


def fund_brinson(fund_innercode, industry_data, start, end):
    start = pd.Timestamp(start)
    last_half_start = start - 2 * pd.offsets.QuarterEnd() * get_is_half_end(start)
    logger.info('start_fund_brinson')
    portfolio_detail = get_stock_portfolio_details(fund_innercode, last_half_start, end)
    portfolio_detail = portfolio_detail[portfolio_detail['Weight'] != 0]  # 数据库中存在权重为0的股票（买了几百块钱）
    if portfolio_detail.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    logger.info('finish_portfolio_detail')
    InnerCodes = portfolio_detail['InnerCode'].unique()
    stock_HalfEnd_return = get_stock_HalfEnd_return(InnerCodes, start, end)
    stock_HalfEnd_return = stock_HalfEnd_return[~stock_HalfEnd_return['simple_return'].isna()]
    logger.info('finish_stock_HalfEnd_return')
    # 透视表处理
    if stock_HalfEnd_return.empty:
        return pd.DataFrame()
    portfolio_return_pivot = stock_HalfEnd_return.pivot_table(
        values='simple_return', columns='InnerCode', index='calendar')
    portfolio_weight_pivot = portfolio_detail.pivot_table(values='Weight', columns='InnerCode', index='calendar')
    portfolio_weight_pivot = pd.DataFrame(portfolio_return_pivot.index).merge(
        portfolio_weight_pivot, on='calendar', how='outer').set_index('calendar').sort_index()
    portfolio_weight_pivot = portfolio_weight_pivot.shift(1)
    portfolio_va_pivot = (portfolio_return_pivot * portfolio_weight_pivot).reset_index()
    portfolio_weight_pivot = portfolio_weight_pivot.reset_index()
    logger.info('finish_pivot')
    # 恢复到原来的形式
    portfolio_weight = pd.melt(portfolio_weight_pivot, id_vars='calendar', var_name='InnerCode', value_name='Weight')
    portfolio_weight = portfolio_weight.sort_values('calendar').dropna(subset=['Weight'])
    portfolio_va = pd.melt(portfolio_va_pivot, id_vars='calendar', var_name='InnerCode', value_name='va')
    portfolio_va = portfolio_va.sort_values('calendar').dropna(subset=['va'])
    stock_portfolio_detail = portfolio_va.merge(portfolio_weight, on=['calendar', 'InnerCode'], how='right')
    stock_portfolio_detail = stock_portfolio_detail.merge(industry_data, on='InnerCode', how='left')
    stock_portfolio_detail = stock_portfolio_detail[~stock_portfolio_detail['Industry'].isna()]
    if stock_portfolio_detail.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    stock_portfolio_detail['va'] = stock_portfolio_detail['va'].fillna(0)
    logger.info('finish_detail')
    # 按行业分类
    industry_portfolio = stock_portfolio_detail.groupby(['calendar', 'Industry']).apply(brison_use)
    if industry_portfolio.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    industry_portfolio = industry_portfolio.reset_index().drop(['level_2'], axis=1)
    logger.info('finish_industry')
    return industry_portfolio


def base_brinson(index_code, industry_data, start, end):
    start = pd.Timestamp(start)
    last_half_start = start - 2 * pd.offsets.QuarterEnd() * get_is_half_end(start) - pd.offsets.MonthBegin()
    logger.info('start_base_brinson')
    base_components = get_HalfEnd_IndexComponents(index_code, last_half_start, end)
    if base_components.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    logger.info('finish_base_components')
    InnerCodes = base_components['InnerCode'].unique()
    stock_HalfEnd_return = get_stock_HalfEnd_return(InnerCodes, start, end)
    stock_HalfEnd_return = stock_HalfEnd_return[~stock_HalfEnd_return['simple_return'].isna()]
    logger.info('finish_stock_HalfEnd_return')
    # 透视表处理
    if stock_HalfEnd_return.empty:
        return pd.DataFrame()
    components_return_pivot = stock_HalfEnd_return.pivot_table(
        values='simple_return', columns='InnerCode', index='calendar')
    components_weight_pivot = base_components.pivot_table(values='Weight', columns='InnerCode', index='calendar')
    components_weight_pivot = pd.DataFrame(components_return_pivot.index).merge(
        components_weight_pivot, on='calendar', how='outer').set_index('calendar').sort_index()
    components_weight_pivot = components_weight_pivot.shift(1)
    components_va_pivot = (components_return_pivot * components_weight_pivot).reset_index()
    components_weight_pivot = components_weight_pivot.reset_index()
    logger.info('finish_pivot')
    # 恢复到原来的形式
    components_weight = pd.melt(components_weight_pivot, id_vars='calendar', var_name='InnerCode', value_name='Weight')
    components_weight = components_weight.sort_values('calendar').dropna(subset=['Weight'])
    components_va = pd.melt(components_va_pivot, id_vars='calendar', var_name='InnerCode', value_name='va')
    components_va = components_va.sort_values('calendar').dropna(subset=['va'])
    components_detail = components_va.merge(components_weight, on=['calendar', 'InnerCode'], how='right')
    components_detail = components_detail.merge(industry_data, on='InnerCode', how='left')
    components_detail['va'] = components_detail['va'].fillna(0)  # 打新、
    logger.info('finish_detail')
    # 按行业分类
    industry_portfolio = components_detail.groupby(['calendar', 'Industry']).apply(brison_use)
    industry_portfolio = industry_portfolio.reset_index().drop(['level_2'], axis=1)
    logger.info('finish_industry')
    return industry_portfolio


def get_HalfEnd_IndexComponents(index_code, start, end):
    query = """
    select LCICW.InnerCode, LCICW.EndDate, YEAR(LCICW.EndDate) as Year,
    FLOOR((QUARTER(LCICW.EndDate) + 1) / 2) as Half, LCICW.Weight / 100 as Weight
    from LC_IndexComponentsWeight LCICW
    right join (
      select IndexCode, max(EndDate) as maxEndDate from LC_IndexComponentsWeight
      where IndexCode = (
        select InnerCode from SecuMain
        where SecuCode = '{index_code}'
        and SecuMarket in (83, 84, 90) and SecuCategory = 4)
      and EndDate >= '{start}' and EndDate <= '{end}'
      group by IndexCode, YEAR(EndDate), FLOOR((QUARTER(EndDate) + 1) / 2)
      ) maxEndDate
    on LCICW.IndexCode = maxEndDate.IndexCode
    and LCICW.EndDate = maxEndDate.maxEndDate
    """.format(index_code=index_code, start=start, end=end)
    HalfEnd_IndexComponents = pd.read_sql(query, DbUtil.get_conn('jydb'))
    HalfEnd_IndexComponents = HalfEnd_IndexComponents.sort_values(by=['EndDate', 'InnerCode'])
    HalfEnd_IndexComponents['calendar'] = HalfEnd_IndexComponents['Year'].apply(lambda x: str(x)) + '-' \
                                          + HalfEnd_IndexComponents['Half'].apply(lambda x: str(x))
    return HalfEnd_IndexComponents


def brison_use(data_day):
    result = [{'w_b': sum(data_day['Weight']), 'r_b': sum(data_day['va']) / sum(data_day['Weight'])}]
    return pd.DataFrame(result)


# %%
# TM_HM模型


# %%
# def get_fund_monthly_return(fund_innercode):
#     query = """
#     select InnerCode, EndDate, Year, Month, Complex_monthly_return as MonthlyReturn
#     from mutual_fund_monthly_ret
#     where InnerCode = {InnerCode}
#     """.format(InnerCode=fund_innercode)
#     fund_monthly_return = pd.read_sql(query, DbUtil.get_conn())
#     return fund_monthly_return


def get_fund_monthly_return(fund_secucode, end_date):
    query = """
    select secucode, end_date EndDate, year Year, month Month, log(monthly_return+1) as MonthlyReturn
    from mf_monthly_ret
    where secucode = '{SecuCode}'
    and end_date <= '{date}'
    """.format(SecuCode=fund_secucode, date=end_date)
    fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_monthly_return


def get_fund_index_monthly_return(fund_innercode, index_code, end_date):
    secucode = fi.get_fund_secucodes([fund_innercode])
    fund_secucode = secucode['SecuCode'].iloc[0]
    fund_monthly_return = get_fund_monthly_return(fund_secucode, end_date)
    # logger.info(fund_monthly_return)
    if len(fund_monthly_return) == 0:
        return pd.DataFrame()
    start_date, end_date = fund_monthly_return['EndDate'].iloc[0], fund_monthly_return['EndDate'].iloc[-1]
    start_date = get_month_start_date(start_date)
    # logger.info(start_date)
    if index_code == 'benchmark':
        index_return = get_benchmark_return(fund_innercode, start_date, end_date)
    else:
        start_date_last = start_date - pd.offsets.DateOffset(months=1)
        if index_code in ['benchmark1', 'benchmark2']:
            index_return_list = []
            for index in ['000300', 'H11001']:
                index_price = get_index_price_from_daily_quote(index, start_date_last, end_date)
                index_return = get_index_return(index_price)
                index_return_list.append(index_return[index_return['EndDate'] >= start_date])
            index_return = pd.merge(index_return_list[0], index_return_list[1], on='EndDate', how='outer')
            index_return = index_return.fillna(0)
            if index_code == 'benchmark1':
                index_return['log_return'] = 0.8 * index_return['log_return_x'] + 0.2 * index_return['log_return_y']
            else:
                index_return['log_return'] = 0.6 * index_return['log_return_x'] + 0.4 * index_return['log_return_y']
            # logger.info(index_return)
        else:
            index_price = get_index_price_from_daily_quote(index_code, start_date_last, end_date)
            index_return = get_index_return(index_price)
            index_return = index_return[index_return['EndDate'] >= start_date]
    if index_return.empty:
        return pd.DataFrame()
    index_monthly_return = index_return.resample('M', on='EndDate')['log_return'].sum().reset_index()
    index_monthly_return['Year'] = index_monthly_return['EndDate'].apply(lambda x: x.year)
    index_monthly_return['Month'] = index_monthly_return['EndDate'].apply(lambda x: x.month)
    fund_index_monthly_return = fund_monthly_return.merge(
        index_monthly_return.drop('EndDate', axis=1), on=['Year', 'Month'], how='inner')
    return fund_index_monthly_return


def get_fund_index_model(request_id, type, fund_innercode, index_code, end_date):
    fund_index_monthly_return = get_fund_index_monthly_return(fund_innercode, index_code, end_date)
    if len(fund_index_monthly_return) == 0:
        return {}
    else:
        tm_hm_params = model_rolling(tm_hm_model, fund_index_monthly_return)
        if tm_hm_params.empty:
            return {}
        params_list = ['alpha', 'p1', 'beta2', 'p3', 'r2']
        tm_params = tm_hm_params[['calendar', 'alpha_tm', 'p1_tm', 'beta2_tm', 'p3_tm', 'r2_tm']]
        hm_params = tm_hm_params[['calendar', 'alpha_hm', 'p1_hm', 'beta2_hm', 'p3_hm', 'r2_hm']]
        tm_params = tm_params.rename(columns=dict(zip(tm_params.columns[1:], params_list)))
        hm_params = hm_params.rename(columns=dict(zip(hm_params.columns[1:], params_list)))

    if len(fund_index_monthly_return) < 24:
        return {}
    else:
        params_dict = {}
        interval_list = ['since_founded', 'two_years', 'three_years', 'five_years']
        month_list = [1000, 24, 36, 60]
        for interval, month in zip(interval_list, month_list):
            fund_index_monthly_return_interval = fund_index_monthly_return.iloc[-month:]
            params_tm_hm = tm_hm_model(fund_index_monthly_return_interval)
            params_tm = params_tm_hm[:10]
            params_hm = params_tm_hm[10:]
            params_page_tm = get_page_params(params_tm)
            params_page_hm = get_page_params(params_hm)
            params_dict[interval] = {'params_page_tm': params_page_tm, 'params_page_hm': params_page_hm}
    return {'tm_params': tm_params, 'hm_params': hm_params, 'params_dict': params_dict}


def tm_hm_model(fund_and_index_return_by_window, rf=0.03 / 12):
    y = fund_and_index_return_by_window['MonthlyReturn'] - rf
    fund_and_index_return_by_window['bench_rf'] = fund_and_index_return_by_window['log_return'] - rf
    fund_and_index_return_by_window['bench_rf_2'] = fund_and_index_return_by_window['bench_rf'] ** 2
    fund_and_index_return_by_window['bench_rf_3'] = fund_and_index_return_by_window['bench_rf'].apply(
        lambda bench_rf: max(bench_rf, 0))

    x_tm = fund_and_index_return_by_window[['bench_rf', 'bench_rf_2']]
    x_tm = sm.add_constant(x_tm)
    model_tm = sm.OLS(y, x_tm).fit()
    [alpha_tm, beta1_tm, beta2_tm] = model_tm.params
    [p1_tm, p2_tm, p3_tm] = model_tm.pvalues
    [t1_tm, t2_tm, t3_tm] = model_tm.tvalues
    r2_tm = model_tm.rsquared
    params1 = [alpha_tm, p1_tm, t1_tm, beta1_tm, p2_tm, t2_tm, beta2_tm, p3_tm, t3_tm, r2_tm]

    x_hm = fund_and_index_return_by_window[['bench_rf', 'bench_rf_3']]
    x_hm = sm.add_constant(x_hm)
    model_hm = sm.OLS(y, x_hm).fit()
    [alpha_hm, beta1_hm, beta2_hm] = model_hm.params
    [p1_hm, p2_hm, p3_hm] = model_hm.pvalues
    [t1_hm, t2_hm, t3_hm] = model_hm.tvalues
    r2_hm = model_hm.rsquared
    params2 = [alpha_hm, p1_hm, t1_hm, beta1_hm, p2_hm, t2_hm, beta2_hm, p3_hm, t3_hm, r2_hm]
    params = params1 + params2
    return params


# 滚动计算模型，给定模型函数func和待计算DataFrame fund_and_index_return，滚动窗口期；
# 该函数、进程函数、队列数据获取、更新数据库函数适用所有模型，后续计算Fama-Macbeth也可用该函数
def model_rolling(func, fund_and_index_return, window=24):
    params_all = list()
    for i in np.arange(len(fund_and_index_return) - window + 1):
        fund_and_index_return_by_window = fund_and_index_return.iloc[i: i + window]
        year = fund_and_index_return_by_window.iloc[-1].Year
        month = fund_and_index_return_by_window.iloc[-1].Month
        params = func(fund_and_index_return_by_window)
        params = [year, month] + params
        params_all.append(params)
    column_name = ['year', 'month',
                   'alpha_tm', 'p1_tm', 't1_tm',
                   'beta1_tm', 'p2_tm', 't2_tm',
                   'beta2_tm', 'p3_tm', 't3_tm', 'r2_tm',
                   'alpha_hm', 'p1_hm', 't1_hm',
                   'beta1_hm', 'p2_hm', 't2_hm',
                   'beta2_hm', 'p3_hm', 't3_hm', 'r2_hm']
    params_all = pd.DataFrame(params_all, columns=column_name)
    params_all['calendar'] = params_all['year'].apply(lambda x: str(x)) + '-' + \
                             params_all['month'].apply(lambda x: str(x))
    return params_all


def get_page_params(params):
    params_page = {'alpha': params[0]}
    if params[1] <= 0.05:
        params_page['alpha T检验'] = '显著'
        if params[0] > 0.01:
            params_page['选股能力'] = '强'
        elif params[0] > 0.005:
            params_page['选股能力'] = '比较强'
        else:
            params_page['选股能力'] = '不明显'
    else:
        params_page['alpha T检验'] = '不显著'
        params_page['选股能力'] = ''

    params_page['beta2'] = params[6]
    if params[7] <= 0.05:
        params_page['beta2 T检验'] = '显著'
        if params[6] > 2:
            params_page['择时能力'] = '强'
        elif params[6] > 1:
            params_page['择时能力'] = '比较强'
        else:
            params_page['择时能力'] = '不明显'
    else:
        params_page['beta2 T检验'] = '不显著'
        params_page['择时能力'] = ''

    return params_page


# %%
# 1.5版本
# top10_return_attribution
# top10_industry_allocation_vachange
def get_top10_industry_allocation_vachange(request_id, type, fund_innercode, start_date, end_date, industry_standard):
    logger.info('1')
    # 取开始日期的上个季度末开始的持仓数据
    start_date = pd.Timestamp(start_date)
    last_half_start_date = start_date - pd.offsets.QuarterEnd() * (1 - int(start_date.is_quarter_end))
    stock_portfolio_details = get_key_stock_portfolio(fund_innercode, last_half_start_date, end_date)
    if stock_portfolio_details.empty:
        return {}
    stock_portfolio_details = stock_portfolio_details.rename(
        columns={'ReportDate': 'EndDate', 'Weight': 'RatioInNV'})
    logger.info('2')
    # 取tradingdays，并merge获得完整持仓，注：不显示第一次公布季报之前的数据
    fund_start_date = stock_portfolio_details['EndDate'].min()
    start_date = max(start_date, fund_start_date).strftime('%Y-%m-%d')
    # 透视表
    stock_portfolio_pivot = stock_portfolio_details.pivot_table(
        values='RatioInNV', index='EndDate', columns='InnerCode')
    codes = stock_portfolio_pivot.columns
    # merge tradingdays
    tradingdays = get_period_tradingdays(start_date, end_date)
    stock_portfolio_pivot = tradingdays.merge(
        stock_portfolio_pivot, left_on='EndDate', right_index=True, how='outer')
    stock_portfolio_pivot = stock_portfolio_pivot.sort_values('EndDate').reset_index(drop=True)
    # 获取half year，注：half year 表示前半年还是后半年， shift(-1)了一下
    stock_portfolio_pivot['calendar'] = stock_portfolio_pivot['EndDate'].apply(
        lambda EndDate: '{year}-{quarter}'.format(year=EndDate.year, quarter=EndDate.quarter)).shift(-1)
    last_half_date = stock_portfolio_pivot.iloc[-1]['EndDate'] + pd.Timedelta(days=1)
    stock_portfolio_pivot.loc[stock_portfolio_pivot['calendar'].isna(), 'calendar'] = '{year}-{quarter}'.format(
        year=last_half_date.year, quarter=last_half_date.quarter)
    # 填充数据
    stock_portfolio_pivot = stock_portfolio_pivot.groupby('calendar').ffill()
    stock_portfolio_pivot[codes] = stock_portfolio_pivot[codes].shift(1)
    stock_portfolio_pivot = tradingdays.merge(stock_portfolio_pivot, on='EndDate', how='left')
    # 若最后日期在新一个半年报公布之前，仍需要计算净值走势
    last_quarter_end = stock_portfolio_pivot.EndDate.max() - pd.offsets.QuarterEnd()
    stock_portfolio_pivot_new = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] >= last_quarter_end]
    stock_portfolio_pivot_new1 = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] > last_quarter_end][codes]
    if stock_portfolio_pivot_new1.isna().all().all():
        stock_portfolio_pivot_new = stock_portfolio_pivot_new.ffill()
        stock_portfolio_pivot = stock_portfolio_pivot[stock_portfolio_pivot['EndDate'] < last_quarter_end].append(
            stock_portfolio_pivot_new)
    stock_portfolio_tradingdays = pd.melt(stock_portfolio_pivot, id_vars='EndDate',
                                          var_name='InnerCode', value_name='RatioInNV')
    stock_portfolio_tradingdays = stock_portfolio_tradingdays.dropna(subset=['RatioInNV']).reset_index(drop=True)
    logger.info('3')
    stock_portfolio = stock_portfolio_tradingdays.copy()
    # 取行业
    astock_industry = get_astock_industry(codes, industry_standard)
    logger.info('4')
    #astock_return = get_astock_return(codes, start_date, end_date)
    astock_return, kcstock_return = get_astock_and_kcstock_return(codes, start_date, end_date)
    logger.info('5')
    stock_portfolio = stock_portfolio.merge(astock_industry, on='InnerCode', how='left')
    stock_portfolio = stock_portfolio.merge(astock_return, on=['InnerCode', 'EndDate'], how='left')
    kcstock_industry = get_kcshares_industry(codes, industry_standard)
    hstock_industry = get_hshares_industry(codes, industry_standard)
    logger.info('6')
    if not kcstock_industry.empty:
        #kcstock_return = get_kcstock_return(codes, start_date, end_date)
        stock_portfolio = stock_portfolio.merge(kcstock_industry, on='InnerCode', how='left')
        stock_portfolio = stock_portfolio.merge(kcstock_return, on=['InnerCode', 'EndDate'], how='left')
        stock_portfolio.loc[stock_portfolio['Industry'].isna(), 'Industry'] = stock_portfolio['kc_Industry']
        stock_portfolio.loc[stock_portfolio['a_return'].isna(), 'a_return'] = stock_portfolio['kc_return']
    if not hstock_industry.empty:
        hstock_return = get_hstock_return(codes, start_date, end_date)
        stock_portfolio = stock_portfolio.merge(hstock_industry, on='InnerCode', how='left')
        stock_portfolio = stock_portfolio.merge(hstock_return, on=['InnerCode', 'EndDate'], how='left')
        stock_portfolio.loc[stock_portfolio['Industry'].isna(), 'Industry'] = stock_portfolio['h_Industry']
        stock_portfolio.loc[stock_portfolio['a_return'].isna(), 'a_return'] = stock_portfolio['h_return']
    stock_portfolio = stock_portfolio.rename(columns={'a_return': 'simple_return'})
    logger.info('7')
    # 港股和A股交易日期的差别，以及数据库中没有相关数据
    stock_portfolio['Industry'] = stock_portfolio['Industry'].fillna('其他')
    stock_portfolio['simple_return'] = stock_portfolio['simple_return'].fillna(1)

    # 股票行业分布
    industry_allocation = stock_portfolio.groupby(['EndDate', 'Industry'])['RatioInNV'].sum()
    industry_allocation = industry_allocation.reset_index()
    # 股票行业收益占比
    stock_portfolio = stock_portfolio.groupby('InnerCode').apply(lambda x: x.sort_values('EndDate'))
    stock_portfolio = stock_portfolio.reset_index(drop=True)
    stock_portfolio['va'] = stock_portfolio['RatioInNV'] * (stock_portfolio['simple_return'] - 1)
    stock_portfolio = stock_portfolio.dropna(subset=['RatioInNV'])
    va_all = stock_portfolio[['EndDate', 'va']].groupby('EndDate').sum().reset_index().rename(
        columns={'va': 'va_all'})
    stock_portfolio = stock_portfolio.merge(va_all, on='EndDate', how='left')
    if len(stock_portfolio['InnerCode'].unique()) < 2:
        stock_portfolio['va_cum'] = stock_portfolio.groupby('InnerCode').apply(
            lambda x: (1 + x['va_all']).cumprod() * x['va']).iloc[0]
    else:
        stock_portfolio['va_cum'] = stock_portfolio.groupby('InnerCode').apply(
            lambda x: (1 + x['va_all']).cumprod() * x['va']).reset_index(level=0)[0]
    industry_vachange = stock_portfolio.groupby(['EndDate', 'Industry'])['va_cum'].sum()
    industry_vachange = industry_vachange.reset_index()
    industry_allocation = industry_allocation.pivot_table(
        values='RatioInNV', index='EndDate', columns='Industry')
    industry_allocation = industry_allocation.reset_index().fillna(0)
    industry_vachange = industry_vachange.pivot_table(
        values='va_cum', index='EndDate', columns='Industry')
    industry_vachange = industry_vachange.fillna(0).cumsum().reset_index()
    if industry_standard in ['zz', 'zx']:
        for other in ['其他-港股', '其他-科创板']:
            industry_change0 = industry_allocation.columns
            if other in industry_change0:
                industry_change0 = list(industry_change0[~np.isin(industry_change0, [other])]) + [other]
            industry_allocation = industry_allocation[industry_change0]
            industry_change1 = industry_vachange.columns
            if other in industry_change1:
                industry_change1 = list(industry_change1[~np.isin(industry_change1, [other])]) + [other]
            industry_vachange = industry_vachange[industry_change1]
    industry_allocation_vachange = {
        'industry_allocation': industry_allocation,
        'industry_vachange': industry_vachange}
    logger.info('8')
    return industry_allocation_vachange


def get_key_stock_portfolio(fund_innercode, start_date, end_date):
    fund_innercodes = get_all_InnerCodes(fund_innercode)
    spd = []
    for i in fund_innercodes:
        query = """
        select ReportDate, YEAR(ReportDate) as Year, QUARTER(ReportDate) as Quarter,
          StockInnerCode as InnerCode, RatioInNV as Weight
        from MF_KeyStockPortfolio
        where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select main_secucode from zhijunfund.fund_information
            where InnerCode = {InnerCode}))
        and ReportDate >= '{start_date}'
        and ReportDate <= '{end_date}'
        order by ReportDate asc
        """.format(InnerCode=i, start_date=start_date, end_date=end_date)
        stock_portfolio_details = pd.read_sql(query, DbUtil.get_conn('jydb'))
        stock_portfolio_details['calendar'] = stock_portfolio_details['Year'].apply(
            lambda x: str(x)) + '-' + stock_portfolio_details['Quarter'].apply(lambda x: str(x))
        spd.append(stock_portfolio_details)
    stock_portfolio_details = pd.concat(spd).sort_values(['ReportDate', 'Weight']).reset_index(drop=True)
    return stock_portfolio_details


# brinson
def fund_top10_multi_brinson(request_id, type, fund_innercode, start_date, end_date, index_code, industry_standard):
    logger.info('start')
    industry_data = LC_exg.get_astock_industry_all(industry_standard)
    fund_p_r = fund_brinson_top10(fund_innercode, industry_data, start_date, end_date)
    if len(fund_p_r) == 0:
        return pd.DataFrame()
    calendars = fund_p_r['calendar'].unique()
    base_p_r = base_brinson_top10(index_code, industry_data, start_date, end_date)
    fund_p_r = pd.merge(base_p_r, fund_p_r, on=['Industry', 'calendar'], how='outer')
    fund_p_r = fund_p_r[fund_p_r['calendar'].isin(calendars)]
    fund_p_r = fund_p_r.fillna(0)
    fund_p_r.sort_values('calendar', inplace=True)
    fund_w_all = fund_p_r.groupby('calendar')['w_b_y'].sum().reset_index().rename(columns={'w_b_y': 'fund_w_all'})
    fund_p_r = fund_p_r.merge(fund_w_all, on='calendar', how='left')
    fund_p_r['w_b_x'] = fund_p_r['w_b_x'] * fund_p_r['fund_w_all']
    fund_p_r['r_b'] = fund_p_r['w_b_x'] * fund_p_r['r_b_x']
    fund_p_r['r_p'] = fund_p_r['w_b_y'] * fund_p_r['r_b_y']
    fund_p_r['r_a'] = fund_p_r['w_b_y'] * fund_p_r['r_b_x']
    fund_p_r['r_s'] = fund_p_r['w_b_x'] * fund_p_r['r_b_y']
    total_return = fund_p_r[['calendar', 'r_b', 'r_p', 'r_a', 'r_s']].groupby('calendar').sum()
    total_return = (total_return + 1).cumprod()
    industry_returns = fund_p_r.groupby('Industry')[['calendar', 'r_b', 'r_p', 'r_a', 'r_s']].apply(
        lambda industry_return: industry_return.set_index('calendar') * total_return.shift(1).fillna(1))
    industry_returns = industry_returns.dropna(subset=['r_b']).reset_index()
    industry_returns = industry_returns.groupby('Industry')[['r_b', 'r_p', 'r_a', 'r_s']].sum()
    industry_returns['excess_effect'] = industry_returns['r_p'] - industry_returns['r_b']  # 超额收益
    industry_returns['allocation_effect'] = industry_returns['r_a'] - industry_returns['r_b']  # 配置效应
    industry_returns['selection_effect'] = industry_returns['r_p'] - industry_returns['r_a']  # 选股效应
    industry_returns = industry_returns[['excess_effect', 'allocation_effect', 'selection_effect']].reset_index()
    industry_returns = industry_returns.sort_values('excess_effect', ascending=False)
    industry_returns_total = pd.DataFrame(industry_returns.sum()).T
    industry_returns_total.loc[0]['Industry'] = '合计'
    industry_returns = pd.concat([industry_returns_total, industry_returns]).reset_index(drop=True)
    return industry_returns


def fund_brinson_top10(fund_innercode, industry_data, start, end):
    start = pd.Timestamp(start)
    last_half_start = start - pd.offsets.QuarterEnd() * (1 - int(start.is_quarter_end))
    logger.info('start_fund_brinson')
    portfolio_detail = get_key_stock_portfolio(fund_innercode, last_half_start, end)
    portfolio_detail = portfolio_detail[portfolio_detail['Weight'] != 0]  # 数据库中存在权重为0的股票（买了几百块钱）
    if portfolio_detail.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    logger.info('finish_portfolio_detail')
    InnerCodes = portfolio_detail['InnerCode'].unique()
    stock_HalfEnd_return = get_stock_QuarterEnd_return(InnerCodes, start, end)
    stock_HalfEnd_return = stock_HalfEnd_return[~stock_HalfEnd_return['simple_return'].isna()]
    logger.info('finish_stock_HalfEnd_return')
    # 透视表处理
    if stock_HalfEnd_return.empty:
        return pd.DataFrame()
    portfolio_return_pivot = stock_HalfEnd_return.pivot_table(
        values='simple_return', columns='InnerCode', index='calendar')
    portfolio_weight_pivot = portfolio_detail.pivot_table(values='Weight', columns='InnerCode', index='calendar')
    portfolio_weight_pivot = pd.DataFrame(portfolio_return_pivot.index).merge(
        portfolio_weight_pivot, on='calendar', how='outer').set_index('calendar').sort_index()
    portfolio_weight_pivot = portfolio_weight_pivot.shift(1)
    portfolio_va_pivot = (portfolio_return_pivot * portfolio_weight_pivot).reset_index()
    portfolio_weight_pivot = portfolio_weight_pivot.reset_index()
    logger.info('finish_pivot')
    # 恢复到原来的形式
    portfolio_weight = pd.melt(portfolio_weight_pivot, id_vars='calendar', var_name='InnerCode', value_name='Weight')
    portfolio_weight = portfolio_weight.sort_values('calendar').dropna(subset=['Weight'])
    portfolio_va = pd.melt(portfolio_va_pivot, id_vars='calendar', var_name='InnerCode', value_name='va')
    portfolio_va = portfolio_va.sort_values('calendar').dropna(subset=['va'])
    stock_portfolio_detail = portfolio_va.merge(portfolio_weight, on=['calendar', 'InnerCode'], how='right')
    stock_portfolio_detail = stock_portfolio_detail.merge(industry_data, on='InnerCode', how='left')
    stock_portfolio_detail = stock_portfolio_detail[~stock_portfolio_detail['Industry'].isna()]
    if stock_portfolio_detail.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    stock_portfolio_detail['va'] = stock_portfolio_detail['va'].fillna(0)
    logger.info('finish_detail')
    # 按行业分类
    industry_portfolio = stock_portfolio_detail.groupby(['calendar', 'Industry']).apply(brison_use)
    if industry_portfolio.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    industry_portfolio = industry_portfolio.reset_index().drop(['level_2'], axis=1)
    logger.info('finish_industry')
    return industry_portfolio


def base_brinson_top10(index_code, industry_data, start, end):
    start = pd.Timestamp(start)
    last_half_start = start - pd.offsets.QuarterEnd() * (1 - int(start.is_quarter_end)) - pd.offsets.MonthBegin()
    logger.info('start_base_brinson')
    base_components = get_QuarterEnd_IndexComponents(index_code, last_half_start, end)
    if base_components.empty:
        return pd.DataFrame(columns=['calendar', 'Industry', 'w_b', 'r_b'])
    logger.info('finish_base_components')
    InnerCodes = base_components['InnerCode'].unique()
    stock_HalfEnd_return = get_stock_QuarterEnd_return(InnerCodes, start, end)
    stock_HalfEnd_return = stock_HalfEnd_return[~stock_HalfEnd_return['simple_return'].isna()]
    logger.info('finish_stock_HalfEnd_return')
    # 透视表处理
    if stock_HalfEnd_return.empty:
        return pd.DataFrame()
    components_return_pivot = stock_HalfEnd_return.pivot_table(
        values='simple_return', columns='InnerCode', index='calendar')
    components_weight_pivot = base_components.pivot_table(values='Weight', columns='InnerCode', index='calendar')
    components_weight_pivot = pd.DataFrame(components_return_pivot.index).merge(
        components_weight_pivot, on='calendar', how='outer').set_index('calendar').sort_index()
    components_weight_pivot = components_weight_pivot.shift(1)
    components_va_pivot = (components_return_pivot * components_weight_pivot).reset_index()
    components_weight_pivot = components_weight_pivot.reset_index()
    logger.info('finish_pivot')
    # 恢复到原来的形式
    components_weight = pd.melt(components_weight_pivot, id_vars='calendar', var_name='InnerCode', value_name='Weight')
    components_weight = components_weight.sort_values('calendar').dropna(subset=['Weight'])
    components_va = pd.melt(components_va_pivot, id_vars='calendar', var_name='InnerCode', value_name='va')
    components_va = components_va.sort_values('calendar').dropna(subset=['va'])
    components_detail = components_va.merge(components_weight, on=['calendar', 'InnerCode'], how='right')
    components_detail = components_detail.merge(industry_data, on='InnerCode', how='left')
    components_detail['va'] = components_detail['va'].fillna(0)  # 打新、
    logger.info('finish_detail')
    # 按行业分类
    industry_portfolio = components_detail.groupby(['calendar', 'Industry']).apply(brison_use)
    industry_portfolio = industry_portfolio.reset_index().drop(['level_2'], axis=1)
    logger.info('finish_industry')
    return industry_portfolio


def get_stock_QuarterEnd_return(InnerCodes, start, end, if_a=1):
    query = """select InnerCode, SecuCode from SecuMain where InnerCode in ({InnerCodes})""".format(
        InnerCodes=','.join(str(i) for i in InnerCodes))
    codes = pd.read_sql(query, DbUtil.get_conn('jydb'))
    SecuCodes = codes['SecuCode'].to_list()
    return_columns = ['InnerCode', 'EndDate', 'Year', 'Half', 'simple_return']
    query = """
    select stock_price.code as SecuCode, stock_price.date as EndDate, YEAR(stock_price.date) as Year,
    QUARTER(stock_price.date) as Half, stock_price.close
    from stock_daily_quote stock_price right join ((
      select code, max(date) as maxEndDate from stock_daily_quote
      where date <= '{start}' and code in ('{codes}') group by code) union (
      select code, max(date) as maxEndDate from stock_daily_quote
      where date > '{start}' and date <= '{end}' and code in ('{codes}')
      group by code, YEAR(date), QUARTER(date))) maxEndDate
    on stock_price.code = maxEndDate.code and stock_price.date = maxEndDate.maxEndDate
    where stock_price.code in ('{codes}') order by stock_price.code, stock_price.date asc
    """.format(codes="','".join(str(code) for code in SecuCodes), start=start, end=end)
    astock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if astock_HalfEnd_price.empty:
        astock_HalfEnd_return = pd.DataFrame()
    else:
        astock_HalfEnd_price['simple_return'] = astock_HalfEnd_price.groupby('SecuCode')['close'].apply(
            lambda close: close / close.shift(1) - 1)
        astock_HalfEnd_return = astock_HalfEnd_price.merge(codes, on='SecuCode', how='inner')[return_columns]
    if if_a:
        hstock_HalfEnd_return = pd.DataFrame(columns=return_columns)
        # kcstock_HalfEnd_return = pd.DataFrame(columns=return_columns)
    else:
        query = """
        select QT_HK.InnerCode, QT_HK.TradingDay as EndDate, YEAR(QT_HK.TradingDay) as Year,
        QUARTER(QT_HK.TradingDay) as Half, QT_HK.ClosePrice as close
        from QT_HKBefRehDQuote QT_HK right join ((
        select InnerCode, max(TradingDay) as maxEndDate from QT_HKBefRehDQuote
        where InnerCode in ({InnerCodes}) and TradingDay <= '{start}' group by InnerCode) union (
        select InnerCode, max(TradingDay) as maxEndDate from QT_HKBefRehDQuote
        where InnerCode in ({InnerCodes}) and TradingDay > '{start}' and TradingDay <= '{end}'
        group by InnerCode, YEAR(TradingDay), QUARTER(TradingDay))) maxEndDate
        on QT_HK.InnerCode = maxEndDate.InnerCode and QT_HK.TradingDay = maxEndDate.maxEndDate
        where QT_HK.InnerCode in ({InnerCodes}) order by QT_HK.InnerCode, QT_HK.TradingDay asc
        """.format(InnerCodes=','.join(str(InnerCode) for InnerCode in InnerCodes), start=start, end=end)
        hstock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if hstock_HalfEnd_price.empty:
            hstock_HalfEnd_return = pd.DataFrame()
        else:
            hstock_HalfEnd_price['simple_return'] = hstock_HalfEnd_price.groupby('InnerCode')['ClosePrice'].apply(
                lambda close: close / close.shift(1) - 1)
            hstock_HalfEnd_return = hstock_HalfEnd_price[return_columns]
        # query = """
        # select LC_STIB.InnerCode, LC_STIB.TradingDay as EndDate, YEAR(LC_STIB.TradingDay) as Year,
        # QUARTER(LC_STIB.TradingDay) as Half, LC_STIB.ClosePrice as close
        # from JYDB.LC_STIBDailyQuote LC_STIB right join ((
        # select InnerCode, max(TradingDay) as maxEndDate from JYDB.LC_STIBDailyQuote
        # where InnerCode in ({InnerCodes}) and TradingDay <= '{start}' group by InnerCode) union (
        # select InnerCode, max(TradingDay) as maxEndDate from JYDB.LC_STIBDailyQuote
        # where InnerCode in ({InnerCodes}) and TradingDay > '{start}' and TradingDay <= '{end}'
        # group by InnerCode, YEAR(TradingDay), QUARTER(TradingDay))) maxEndDate
        # on LC_STIB.InnerCode = maxEndDate.InnerCode and LC_STIB.TradingDay = maxEndDate.maxEndDate
        # where LC_STIB.InnerCode in ({InnerCodes}) order by LC_STIB.InnerCode, LC_STIB.TradingDay asc
        # """.format(InnerCodes=','.join(str(InnerCode) for InnerCode in InnerCodes), start=start, end=end)
        # kcstock_HalfEnd_price = pd.read_sql(query, DbUtil.get_conn())
        # if kcstock_HalfEnd_price.empty:
        #     kcstock_HalfEnd_return = pd.DataFrame()
        # else:
        #     kcstock_HalfEnd_price['simple_return'] = kcstock_HalfEnd_price.groupby('InnerCode')['ClosePrice'].apply(
        #         lambda close: close / close.shift(1) - 1)
        #     kcstock_HalfEnd_return = kcstock_HalfEnd_price[return_columns]
    stock_HalfEnd_return = pd.concat([astock_HalfEnd_return, hstock_HalfEnd_return])
    stock_HalfEnd_return['calendar'] = stock_HalfEnd_return['Year'].apply(lambda x: str(x)) + '-' \
                                       + stock_HalfEnd_return['Half'].apply(lambda x: str(x))
    return stock_HalfEnd_return


def get_QuarterEnd_IndexComponents(index_code, start, end):
    query = """
    select LCICW.InnerCode, LCICW.EndDate, YEAR(LCICW.EndDate) as Year,
    QUARTER(LCICW.EndDate) as Half, LCICW.Weight / 100 as Weight
    from LC_IndexComponentsWeight LCICW
    right join (
      select IndexCode, max(EndDate) as maxEndDate from LC_IndexComponentsWeight
      where IndexCode = (
        select InnerCode from SecuMain
        where SecuCode = '{index_code}'
        and SecuMarket in (83, 84, 90) and SecuCategory = 4)
      and EndDate >= '{start}' and EndDate <= '{end}'
      group by IndexCode, YEAR(EndDate), QUARTER(EndDate)
      ) maxEndDate
    on LCICW.IndexCode = maxEndDate.IndexCode
    and LCICW.EndDate = maxEndDate.maxEndDate
    """.format(index_code=index_code, start=start, end=end)
    HalfEnd_IndexComponents = pd.read_sql(query, DbUtil.get_conn('jydb'))
    HalfEnd_IndexComponents = HalfEnd_IndexComponents.sort_values(by=['EndDate', 'InnerCode'])
    HalfEnd_IndexComponents['calendar'] = HalfEnd_IndexComponents['Year'].apply(lambda x: str(x)) + '-' \
                                          + HalfEnd_IndexComponents['Half'].apply(lambda x: str(x))
    return HalfEnd_IndexComponents


"""
save fund brinson info - BEGIN
"""


# run at the beginning of each month for the last month end
def save_fund_multi_brinson(code_dura):
    """
    code_dura is a list of two int:
    [innercode, duration]
    """
    fund_innercode = code_dura[0]
    logger.info(fund_innercode)
    duration = code_dura[1]
    port_type = 'all'
    res = pd.DataFrame()
    for n in range(1, 2):  # change here to make init_run
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(n)).strftime("%Y-%m-%d")
        if duration < 365:
            # return
            periods = [0]
        elif duration < 365 * 3:
            periods = [1]
        elif duration < 365 * 5:
            periods = [1, 3]
        else:
            periods = [1, 3, 5]
        for i in periods:
            start_date = (pd.to_datetime(end_date) - pd.offsets.DateOffset(years=i)).strftime("%Y-%m-%d")
            for index_code in ['000300']:  # if needed, add more
                for industry_standard in ['zz', 'sw', 'zjh']:
                    tmp = fund_multi_brinson(1, 1, fund_innercode, start_date,
                                             end_date, index_code, industry_standard, port_type)
                    if not tmp.empty:
                        repl = {('zz', '28'), ('sw', '24'), ('zjh', '22')}
                        for rep in repl:
                            industry_standard = industry_standard.replace(*rep)
                        tmp['industry_standard'] = industry_standard
                        tmp['period'] = i
                        tmp['innercode'] = fund_innercode
                        tmp['end_date'] = end_date
                        tmp = tmp.rename(columns={'Industry': 'industry'})
                        res = res.append(tmp)

    DbHandleUtil.save('presave_fund_brinson', res)

    pass


def save_fund_multi_brinson_multithreading():
    def _add_rankings():
        # read raw data (w/o rankings) from presave_*, append fund types, add rankings and update to db
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
        query = """
                select fb.innercode, fb.end_date, fb.industry, fb.industry_standard, fb.excess_effect,
                       fb.allocation_effect, fb.selection_effect, fb.period, 
                       ft.third_class_code
                from presave_fund_brinson fb
                inner join
                fund_type_orig ft
                on fb.innercode = ft.innercode
                where fb.end_date = '%s'
                """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        # add first-class types
        data['fund_type'] = data['third_class_code']
        data = data.drop(columns={'third_class_code'})
        target_list = data['fund_type'].unique().tolist()
        cols = ['excess_effect', 'allocation_effect', 'selection_effect']
        industries = data['industry'].unique().tolist()
        res = pd.DataFrame()

        for f_type in target_list:
            for period in [1, 3, 5]:
                for ind in industries:
                    tmp = data[(data['industry'] == ind)
                               & (data['period'] == period)
                               & (data['fund_type'] == f_type)].copy()
                    for col in cols:
                        tmp = tmp.sort_values(col, ascending=False)
                        tmp[col + '_rank'] = [str(i) + '/' + str(tmp.shape[0]) \
                                              for i in (tmp.reset_index(drop=True).index.values + 1)]
                    # res = res.append(tmp)
                    DbHandleUtil.save('presave_fund_brinson', tmp)
        # DbHandleUtil.save('presave_fund_brinson', res)

        pass

    code_dura = fi.get_listed_funds()  # innercode and duration
    code_dura = code_dura[['InnerCode', 'Duration']].fillna(0)
    code_dura = code_dura.values.tolist()
    with ThreadPoolExecutor(max_workers=min(cpu_count(), 10)) as executor:
        list(executor.map(save_fund_multi_brinson, code_dura))

    _add_rankings()  # this shall only take several minutes

    pass


"""
save fund brinson info - END
"""

"""
save fund industry contribution info - BEGIN
"""


# run at the beginning of each month for the last month end
def save_fund_industry_contribution(code_dura):
    """
    code_dura is a list of two int:
    [innercode, duration]
    """
    fund_innercode = code_dura[0]
    logger.info(fund_innercode)
    duration = code_dura[1]
    port_type = 'all'
    res = pd.DataFrame()
    for n in range(1, 2):  # change here to make init_run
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
            for industry_standard in ['zz', 'sw', 'zjh']:
                tmp = get_fund_industry_allocation_vachange(1, 1, fund_innercode, start_date,
                                                            end_date, industry_standard, port_type)
                if 'industry_vachange' in tmp:
                    tmp = tmp['industry_vachange']
                else:
                    continue
                if not tmp.empty:
                    repl = {('zz', '28'), ('sw', '38'), ('zjh', '22')}
                    for rep in repl:
                        industry_standard = industry_standard.replace(*rep)
                    tmp = tmp.set_index('EndDate').stack().rename('interval_return').reset_index()
                    tmp = tmp[tmp['EndDate'] == tmp['EndDate'].max()]
                    tmp = tmp.drop(columns=['EndDate'])  # note: EndDate is from original data retrieved
                    tmp['industry_standard'] = industry_standard
                    tmp['period'] = i
                    tmp['innercode'] = fund_innercode
                    tmp['end_date'] = end_date
                    tmp = tmp.rename(columns={'Industry': 'industry'})
                    res = res.append(tmp)
    if not res.empty:
        DbHandleUtil.save('presave_fund_industry_contribution', res)

    pass


def save_fund_industry_contribution_multithreading():
    def _add_rankings():
        # read raw data (w/o rankings) from presave_*, append fund types, add rankings and update to db
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
        query = """
                select fic.innercode, fic.end_date, fic.industry, fic.industry_standard, fic.interval_return, fic.period,
                       ft.third_class_code
                from presave_fund_industry_contribution fic
                inner join
                fund_type_orig ft
                on fic.innercode = ft.innercode
                where fic.end_date = '%s'
                """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        # add first-class types
        data['fund_type'] = data['third_class_code']
        data = data.drop(columns={'third_class_code'})

        res = pd.DataFrame()

        target_list = data['fund_type'].unique().tolist()
        for f_type in target_list:
            for period in [1, 3, 5]:
                for indstd in [22, 24, 28]:
                    tmp = data[(data['period'] == period)
                               & (data['industry_standard'] == indstd)
                               & (data['fund_type'] == f_type)].copy()
                    ind_list = tmp['industry'].unique().tolist()
                    for ind in ind_list:
                        tmptmp = tmp[tmp['industry'] == ind].copy()
                        tmptmp = tmptmp.sort_values('interval_return', ascending=False)
                        tmptmp['interval_return_rank'] = [str(i) + '/' + str(tmptmp.shape[0]) \
                                                          for i in (tmptmp.reset_index(drop=True).index.values + 1)]
                        # res = res.append(tmptmp)
                        DbHandleUtil.save('presave_fund_industry_contribution', tmptmp)

        # DbHandleUtil.save('presave_fund_industry_contribution', res)

        pass

    code_dura = fi.get_listed_funds()  # innercode and duration
    code_dura = code_dura[['InnerCode', 'Duration']].fillna(0)
    code_dura = code_dura[code_dura['InnerCode'] >= 222710]
    code_dura = code_dura.values.tolist()
    with ThreadPoolExecutor(max_workers=min(cpu_count(), 10)) as executor:
        list(executor.map(save_fund_industry_contribution, code_dura))
    _add_rankings()

    pass


"""
save fund industry contribution info - END
"""


def save_fund_historical_industry_contribution_ranking():
    query = """
            select distinct end_date
            from presave_fund_industry_contribution 
            """
    data_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # data_time = data_time[data_time['end_date'] >= '2022-01-01']['end_date'].tolist()
    data_time = data_time['end_date'].tolist()
    logger.info(data_time)
    query = """
            select innercode, end_date, industry, industry_standard, interval_return,period                           
            from presave_fund_industry_contribution
            """
    fund_industry_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_types = get_all_funds_hist_type_historical_industry_contribution_ranking()
    fund_types = fund_types[['innercode', 'start_date', 'third_class_code']]
    fund_types['last_date'] = fund_types.groupby('innercode')['start_date'].shift(-1)
    fund_types_data = fund_types[
        ['start_date', 'last_date', 'innercode', 'third_class_code']].drop_duplicates()
    merged_df = pd.merge(fund_industry_data, fund_types_data, on='innercode', how='inner')
    result = merged_df[
        (merged_df['end_date'] >= merged_df['start_date']) & (merged_df['end_date'] < merged_df['last_date']) | (
                merged_df['end_date'] >= merged_df['start_date']) & (merged_df['last_date'].isnull())]
    result = result[[
        'innercode', 'end_date', 'industry', 'industry_standard', 'interval_return', 'period', 'third_class_code']]

    for end_date in data_time:

        logger.info(end_date)
        data = result[result['end_date'] == end_date]
        # add first-class types
        data['fund_type'] = data['third_class_code']
        data = data.drop(columns={'third_class_code'})

        target_list = data['fund_type'].unique().tolist()
        logger.info(target_list)
        for f_type in target_list:
            logger.info(f_type)
            for period in [1, 3, 5]:
                for indstd in [22, 24, 28]:
                    tmp = data[(data['period'] == period)
                               & (data['industry_standard'] == indstd)
                               & (data['fund_type'] == f_type)].copy()
                    ind_list = tmp['industry'].unique().tolist()
                    for ind in ind_list:
                        tmptmp = tmp[tmp['industry'] == ind].copy()
                        tmptmp = tmptmp.sort_values('interval_return', ascending=False)
                        tmptmp['interval_return_rank'] = [str(i) + '/' + str(tmptmp.shape[0]) \
                                                          for i in (tmptmp.reset_index(drop=True).index.values + 1)]
                        DbHandleUtil.save('presave_fund_industry_contribution', tmptmp, 'zhijunfund')
    pass


if __name__ == '__main__':
    request_id = 1
    type = 1
    fund_innercode = 2434
    start_date = '2021-10-29'
    end_date = '2024-10-28'
    industry_standard = 'sw'
    port_type = 'all'
    port_type2 = 'top10'
    index_code = '000300'
    #n = save_fund_historical_industry_contribution_ranking()
    #print(n)
    #mic = fund_multi_brinson(1, 1, fund_innercode, start_date, end_date, index_code, industry_standard, port_type)
    # mic = save_fund_multi_brinson(fund_innercode)
    mic = get_fund_industry_allocation_vachange(1, 1, fund_innercode, start_date,end_date, industry_standard, port_type)
    print(mic)
    # mic = save_fund_industry_contribution([6999, 10000])
    # mic = horizontal_rank(1)
    pass
