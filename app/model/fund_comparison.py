#%%
# !/usr/bin/env python3
# -*- coding: utf-8 -*-
from datetime import timedelta

import pandas as pd
import numpy

from app.model.fund_indicators_calculator_custom import cal_all_indicators_custom
from app.model.fund_interval_return_monthly import get_mfund_return_by_period
from app.model.fund_ret_calculator_priv import get_index_weekly_returns,get_index_monthly_returns
from app.model.product_summary import *
from app.model.product_summary_priv import *
from app.model.fund_return_risk import *
from app.model.return_attribution import *
from app.model.portfolio_analysis import *
from app.model.scenarios_return import get_funds_period_complex_return_new
from app.repository import fund_information, mf_mfreturn, index_daily_quote
from app.repository.MF_FundManagerNew import get_management_period
from app.repository.QT_TradingDayNew import *
from app.repository.mf_return import get_funds_returns, get_funds_returns_priv
from app.model.optimization import get_fund_returns
from app.model.fund_return_risk import get_index_monthly_return, get_index_weekly_return, get_period_complex_return
from app.model.indicator_calculator import calculate_interval_return
#%%
# 公募基金时段
def get_funds_return_whole_period(fund_codes):
    query = """select InnerCode NewInnerCode, LastInnerCode InnerCode from fund_change_new
    where InnerCode in ({InnerCodes}) and IfJoin in (1, 2)""".format(InnerCodes=','.join(str(i) for i in fund_codes))
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds.append(pd.DataFrame([fund_codes] * 2, index=['NewInnerCode', 'InnerCode']).T)
    fund_codes = funds['InnerCode'].to_list()
    query = """select InnerCode, min(TradingDay) as start_date, max(TradingDay) as end_date
    from MF_FundNetValueRe where InnerCode in ({InnerCodes}) group by InnerCode
    """.format(InnerCodes=','.join(str(i) for i in fund_codes))
    funds_whole_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    funds_whole_period = funds.merge(funds_whole_period, on='InnerCode', how='left')
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if not funds_nan.empty:
        return funds_nan
    funds_whole_period = funds_whole_period.groupby('NewInnerCode')[['start_date', 'end_date']].agg(
        {'start_date': 'min', 'end_date': 'max'}).reset_index()
    return funds_whole_period


# 私募基金时段
def get_funds_return_whole_period_priv(fund_innercodes):
    query = """
    select innercode InnerCode, min(price_date) as start_date, max(price_date) as end_date
    from pf_nav_re where innercode in ({InnerCodes}) group by innercode
    union
    select innercode InnerCode, min(price_date) as start_date, max(price_date) as end_date
    from pf_nav_re_dx where innercode in ({InnerCodes}) group by innercode
    """.format(InnerCodes=','.join(str(i) for i in fund_innercodes))
    funds_whole_period = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if not funds_nan.empty:
        return funds_nan
    
    return funds_whole_period


# 公募判断数据
def is_funds_data(request_id, type, fund_codes):
    funds = get_funds_ChiNameAbbr(fund_codes)
    funds_whole_period = get_funds_return_whole_period(fund_codes)
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if len(funds_nan) > 0:
        fundsN = funds[funds['InnerCode'].isin(funds_nan['NewInnerCode'])]['ChiNameAbbr'].to_list()
        sentence0 = '{funds}没有净值数据，请重新选择'.format(funds=','.join(fundsN))
        return sentence0
    start = funds_whole_period['start_date'].max()
    end = funds_whole_period['end_date'].min()
    # 一般这种情况不会出现，前端只显示仍在运作的基金，end一般都是今天
    if start > end:
        fund1 = funds_whole_period[funds_whole_period['start_date'] == start]['NewInnerCode'].iloc[0]
        fund2 = funds_whole_period[funds_whole_period['end_date'] == end]['NewInnerCode'].iloc[0]
        ChiNameAbbr1 = funds[funds['InnerCode'] == fund1]['ChiNameAbbr'].iloc[0]
        ChiNameAbbr2 = funds[funds['InnerCode'] == fund2]['ChiNameAbbr'].iloc[0]
        sentence1 = '{f1}最早净值日期为{s}，{f2}最晚净值日期为{e}，两只基金无共同时段，请替换其中一只基金'.format(
            f1=ChiNameAbbr1, f2=ChiNameAbbr2, s=start, e=end)
        return sentence1
    else:
        return {}


# 私募判断数据
def is_funds_data_priv(request_id, type, fund_innercodes):
    funds = get_funds_ChiNameAbbr_priv(fund_innercodes)
    funds_whole_period = get_funds_return_whole_period_priv(fund_innercodes)
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if len(funds_nan) > 0:
        fundsN = funds[funds['InnerCode'].isin(funds_nan['InnerCode'])]['ChiNameAbbr'].to_list()
        sentence0 = '{funds}没有净值数据，请重新选择'.format(funds=','.join(fundsN))
        return sentence0
    start = funds_whole_period['start_date'].max()
    end = funds_whole_period['end_date'].min()
    start = pd.to_datetime(start)
    end = pd.to_datetime(end)
    # 一般这种情况不会出现，前端只显示仍在运作的基金，end一般都是今天
    if start > end:
        fund1 = funds_whole_period[funds_whole_period['start_date'] == start]['InnerCode'].iloc[0]
        fund2 = funds_whole_period[funds_whole_period['end_date'] == end]['InnerCode'].iloc[0]
        ChiNameAbbr1 = funds[funds['InnerCode'] == fund1]['ChiNameAbbr'].iloc[0]
        ChiNameAbbr2 = funds[funds['InnerCode'] == fund2]['ChiNameAbbr'].iloc[0]
        sentence1 = '{f1}最早净值日期为{s}，{f2}最晚净值日期为{e}，两只基金无共同时段，请替换其中一只基金'.format(
            f1=ChiNameAbbr1, f2=ChiNameAbbr2, s=start, e=end)
        return sentence1
    else:
        return {}


# 公募时段返回
def get_funds_period(request_id, type, fund_codes):
    funds_whole_period = get_funds_return_whole_period(fund_codes)
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if len(funds_nan) > 0:
        return {}
    start = funds_whole_period['start_date'].max()
    end = funds_whole_period['end_date'].min()
    # 一般这种情况不会出现，前端只显示仍在运作的基金，end一般都是今天
    if start > end:
        return {}
    else:
        # pre_tradingday = get_pre_tradingday(start, day_num=1)
        # tradingdays = get_trading_days(pre_tradingday, end)
        all_period = ['since_founded', start, end]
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
        #                           end + relativedelta(months=-3)]['TradingDay']
        # if len(three_month_start) != 0:
        #     three_month_start = max(max(three_month_start), start)
        # else:
        #     three_month_start = start
        three_month_start = max(end + relativedelta(months=-3) + relativedelta(days=1), start)
        three_month = ['three_months', three_month_start, end]
        # six_month_start = tradingdays[tradingdays['TradingDay'] <=
        #                                 end + relativedelta(months=-6)]['TradingDay']
        # if len(six_month_start) != 0:
        #     six_month_start = max(max(six_month_start), start)
        # else:
        #     six_month_start = start
        six_month_start = max(end + relativedelta(months=-6) + relativedelta(days=1), start)
        six_month = ['six_months', six_month_start, end]
        # one_year_start = tradingdays[tradingdays['TradingDay'] <=
        #                               end + relativedelta(years=-1)]['TradingDay']
        # if len(one_year_start) != 0:
        #     one_year_start = max(max(one_year_start), start)
        # else:
        #     one_year_start = start
        one_year_start = max(end + relativedelta(years=-1) + relativedelta(days=1), start)
        one_year = ['one_year', one_year_start, end]
        # three_year_start = tradingdays[tradingdays['TradingDay'] <=
        #                              end + relativedelta(years=-3)]['TradingDay']
        # if len(three_year_start) != 0:
        #     three_year_start = max(max(three_year_start), start)
        # else:
        #     three_year_start = start
        three_year_start = max(end + relativedelta(years=-3) + relativedelta(days=1), start)
        three_year = ['three_years', three_year_start, end]
        # five_year_start = tradingdays[tradingdays['TradingDay'] <=
        #                                end + relativedelta(years=-5)]['TradingDay']
        # if len(five_year_start) != 0:
        #     five_year_start = max(max(five_year_start), start)
        # else:
        #     five_year_start = start
        five_year_start = max(end + relativedelta(years=-5) + relativedelta(days=1), start)
        five_year = ['five_years', five_year_start, end]
        fund_period = pd.DataFrame([all_period, this_year, three_month, six_month, one_year, three_year, five_year],
                                   columns=['period_name', 'start_date', 'end_date'])
        fund_period['start_date'] = fund_period['start_date'].apply(lambda x: max(x, start))
        return fund_period


# 私募时段返回
def get_funds_period_priv(request_id, type, fund_innercodes):
    funds_whole_period = get_funds_return_whole_period_priv(fund_innercodes)
    funds_nan = funds_whole_period[funds_whole_period['start_date'].isna()]
    if len(funds_nan) > 0:
        return {}
    start = funds_whole_period['start_date'].max()
    end = funds_whole_period['end_date'].min()
    start = pd.to_datetime(start)
    end = pd.to_datetime(end)
    # 一般这种情况不会出现，前端只显示仍在运作的基金，end一般都是今天
    if start > end:
        return {}
    else:
        all_period = ['since_founded', start, end]

        year_start = pd.to_datetime(dt.datetime(end.year, 1, 1, 0, 0))

        year_start = max(year_start, start)
        this_year = ['year_start', year_start, end]

        three_month_start = max(end + relativedelta(months=-3) + relativedelta(days=1), start)
        three_month = ['three_months', three_month_start, end]

        six_month_start = max(end + relativedelta(months=-6) + relativedelta(days=1), start)
        six_month = ['six_months', six_month_start, end]

        one_year_start = max(end + relativedelta(years=-1) + relativedelta(days=1), start)
        one_year = ['one_year', one_year_start, end]

        three_year_start = max(end + relativedelta(years=-3) + relativedelta(days=1), start)
        three_year = ['three_years', three_year_start, end]

        five_year_start = max(end + relativedelta(years=-5) + relativedelta(days=1), start)
        five_year = ['five_years', five_year_start, end]
        fund_period = pd.DataFrame([all_period, this_year, three_month, six_month, one_year, three_year, five_year],
                                   columns=['period_name', 'start_date', 'end_date'])
        fund_period['start_date'] = fund_period['start_date'].apply(lambda x: max(x, start))
        return fund_period


def get_funds_ChiNameAbbr(fund_codes):
    query = """
    select InnerCode, ChiNameAbbr
    from fund_information
    where InnerCode in %s
    """ % (str(tuple(fund_codes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn())
    funds = funds.drop_duplicates(subset=['InnerCode'], keep='first')
    return funds


def get_funds_ChiNameAbbr_priv(fund_innercodes):
    query = """
    select inner_code InnerCode, fund_short_name ChiNameAbbr
    from priv_fund.pf_fund_info
    where inner_code in %s
    union
    select b.innercode InnerCode,a.prod_shrtname ChiNameAbbr from zyyx.t_fund_info_dx a 
    join zyyx.t_fund_code_dx b
    on a.prod_code = b.prod_code
    where b.innercode in %s
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), str(tuple(fund_innercodes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn())
    funds = funds.drop_duplicates(subset=['InnerCode'], keep='first')
    return funds


def get_multi_benchmark_return(fund_innercodes, start_date, end_date, freq='daily'):
    if freq == 'weekly':
        week_start_date = get_week_start_date(start_date)
        week_end_date = get_week_end_date(end_date)
        query = """
        SELECT a.EndDate, a.InnerCode, b.SecuCode, LOG(a.WeeklyBenchGR / 100 + 1) as log_return
        FROM MF_BenchmarkGrowthRate a
        join jydb.SecuMain b on a.InnerCode = b.InnerCode
        WHERE a.InnerCode in ({fund_innercodes})
        AND a.EndDate > '{start_date}'
        AND a.EndDate <= '{end_date}'
        order by a.EndDate asc
        """.format(fund_innercodes=','.join(str(i) for i in fund_innercodes),
                   start_date=week_start_date, end_date=week_end_date)
    elif freq == 'monthly':
        month_start_date = get_month_start_date(start_date)
        month_end_date = get_month_end_date(end_date)
        query = """
        SELECT a.EndDate, a.InnerCode, b.SecuCode, LOG(a.MonthlyBenchGR / 100 + 1) as log_return
        FROM MF_BenchmarkGrowthRate a
        join jydb.SecuMain b on a.InnerCode = b.InnerCode
        WHERE a.InnerCode in ({fund_innercodes})
        AND a.EndDate > '{start_date}'
        AND a.EndDate <= '{end_date}'
        order by a.EndDate asc
        """.format(fund_innercodes=','.join(str(i) for i in fund_innercodes),
                   start_date=month_start_date, end_date=month_end_date)
    else:
        query = """
        SELECT a.EndDate, a.InnerCode, b.SecuCode, LOG(a.DailyBenchGR / 100 + 1) as log_return
        FROM MF_BenchmarkGrowthRate a
        join jydb.SecuMain b on a.InnerCode = b.InnerCode
        WHERE a.InnerCode in ({fund_innercodes})
        AND a.EndDate > '{start_date}'
        AND a.EndDate <= '{end_date}'
        order by a.EndDate asc
        """.format(fund_innercodes=','.join(str(i) for i in fund_innercodes),
                   start_date=start_date, end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)

    return index_price_period


def get_fund_return_aligned_benchmark_return(fund_innercodes, start_date, end_date):
    index_return = get_multi_benchmark_return(fund_innercodes, start_date, end_date)
    index_return['InnerCode'] = index_return['InnerCode'].apply(lambda x: f"{x}_benchmark")

    index_return_pivot = index_return.pivot_table(values='log_return', index='EndDate', columns='InnerCode')
    df_start = pd.DataFrame(data=0, columns=index_return_pivot.columns, index=[start_date])
    index_return_pivot = index_return_pivot.append(df_start)
    index_return_pivot = index_return_pivot.sort_index()
    index_cum_return_pivot = np.exp(index_return_pivot.cumsum()) - 1
    index_cum_return = index_cum_return_pivot.reset_index().rename(columns={'index': 'EndDate'})

    index_drawdown = get_dynamic_drawdown(index_cum_return, 'portfolio')

    return index_cum_return, index_drawdown


# 公募业绩走势比较
def get_funds_performance(request_id, type, fund_codes, index_code, start_date, end_date):
    fund_secucode = get_fund_secucodes(fund_codes)
    fund_secucodes = fund_secucode['SecuCode'].tolist()
    fund_innercodes = fund_secucode['InnerCode'].tolist()
    last_tradingday = get_last_tradingday_before_date(start_date)
    fund_types = get_first_class_fund_type(fund_codes)
    fund_type = fund_types['first_class_type'].tolist()
    if fund_type[0] in ['货币市场基金', '短期理财债券基金']:
        funds_return = mf_mfreturn.get_monetary_fund_historical_return(fund_secucodes, start_date, end_date)
        funds_return = funds_return.rename(columns={'TradingDay': 'EndDate'})
    else:
        funds_return = get_funds_returns(fund_secucodes, start_date, end_date)
        funds_return = funds_return.rename(columns={'TradingDay': 'EndDate'})
    if len(funds_return) == 0:
        return {}
    start = funds_return.groupby('SecuCode')['EndDate'].min().max()
    end = funds_return.groupby('SecuCode')['EndDate'].max().min()
    if start >= end:
        return {}
    funds_return_pivot = funds_return.pivot_table(values='log_return', index='EndDate', columns='SecuCode')
    df_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[last_tradingday])
    funds_return_pivot = funds_return_pivot.append(df_start)
    funds_return_pivot = funds_return_pivot.sort_index()
    # funds_return_pivot = funds_return_pivot[(funds_return_pivot.index > start) & (funds_return_pivot.index <= end)]
    # funds_return_pivot_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[start])
    # funds_return_pivot = funds_return_pivot_start.append(funds_return_pivot)
    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    funds_cum_return = funds_cum_return_pivot.reset_index().rename(columns={'index': 'EndDate'})
    funds_drawdown = pd.DataFrame(funds_cum_return['EndDate'])
    for i in funds_cum_return_pivot.columns:
        fund_innercode = fund_secucode[fund_secucode['SecuCode']==i]['InnerCode'].iloc[0]
        fund_cum_return = funds_cum_return[['EndDate', i]].dropna(subset=[i])
        funds_cum_return = funds_cum_return.rename(columns={i:int(fund_innercode)})
        funds_drawdown = funds_drawdown.merge(get_dynamic_drawdown(fund_cum_return, 'portfolio'),
                                              on='EndDate', how='left')
        funds_drawdown = funds_drawdown.rename(columns={i:int(fund_innercode)})
    # 原算法，不考虑没有净值日的情况
    # funds_drawdown = get_dynamic_drawdown(funds_cum_return, 'portfolio')
    if index_code == 'benchmark':
        index_cum_return, index_drawdown = get_fund_return_aligned_benchmark_return(
        fund_innercodes, last_tradingday, end_date)
    else:
        index_cum_return, index_drawdown = get_fund_return_aligned_index_return(
            fund_innercode, fund_innercodes, index_code, last_tradingday, end_date, funds_cum_return)
    funds_cum_return = pd.merge(funds_cum_return, index_cum_return, on='EndDate', how='left')
    funds_drawdown = pd.merge(funds_drawdown, index_drawdown, on='EndDate', how='left')

    return {'funds_cum_return': funds_cum_return, 'funds_drawdown': funds_drawdown}


# 私募业绩走势比较
def get_funds_performance_priv(request_id, type, fund_innercodes, index_code, start_date, end_date):
    last_tradingday = get_last_tradingday_before_date(start_date)
    funds_return = get_funds_returns_priv(fund_innercodes, start_date, end_date)
    if len(funds_return) == 0:
        return {}
    start = funds_return.groupby('innercode')['EndDate'].min().max()
    end = funds_return.groupby('innercode')['EndDate'].max().min()
    if start >= end:
        return {}
    funds_return_pivot = funds_return.pivot_table(values='log_return', index='EndDate', columns='innercode')
    df_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[last_tradingday])
    funds_return_pivot = funds_return_pivot.append(df_start)
    funds_return_pivot = funds_return_pivot.sort_index()

    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    funds_cum_return = funds_cum_return_pivot.reset_index().rename(columns={'index': 'EndDate'})
    funds_drawdown = pd.DataFrame(funds_cum_return['EndDate'])
    for i in funds_cum_return_pivot.columns:
        fund_cum_return = funds_cum_return[['EndDate', i]].dropna(subset=[i])
        funds_drawdown = funds_drawdown.merge(get_dynamic_drawdown_priv(fund_cum_return, 'portfolio'),
                                              on='EndDate', how='left')
    # 原算法，不考虑没有净值日的情况
    # funds_drawdown = get_dynamic_drawdown(funds_cum_return, 'portfolio')
    index_cum_return, index_drawdown = get_fund_return_aligned_index_return_priv(
        fund_innercodes, index_code, last_tradingday, end_date, funds_cum_return)
    funds_cum_return = pd.merge(funds_cum_return, index_cum_return, on='EndDate', how='left')
    funds_drawdown = pd.merge(funds_drawdown, index_drawdown, on='EndDate', how='left')

    return {'funds_cum_return': funds_cum_return, 'funds_drawdown': funds_drawdown}


# 私募滚动收益比较 (参考自私募基金接口 get_pf_return_rolling)
def get_funds_return_rolling_priv(fund_innercodes, freq, end_date, category):
    logger.info(f'start get_pf_return_rolling')
    logger.info(f'fund_innercodes:{fund_innercodes} end_date:{end_date}')
    logger.info(f'freq:{freq} category:{category}')

    engine = DbUtil.get_engine('zhijunfund')

    # 获取基金分类
    funds_type = get_funds_type(engine, fund_innercodes, end_date, category)
    logger.info(f'fund_type: {funds_type}')
    if funds_type is None:
        logger.info(f'[category={category}] fund_type not found: {fund_innercodes}')
        return pd.DataFrame()

    # 20250625 评价库改为与公开库保持一致：增加了同类相关数据
    if freq == 'monthly':
        rolling_returns = get_monthly_rolling_returns(engine, funds_type, end_date)
    elif freq == 'quarterly':
        rolling_returns = get_quarterly_rolling_returns(engine, funds_type, end_date)
    else:
        rolling_returns = get_yearly_rolling_returns(engine, funds_type, end_date)

    logger.info(f'rolling_returns: {len(rolling_returns)}')
    logger.info(f'get_pf_return_rolling finish')
    return rolling_returns


def get_funds_type(engine, innercodes, end_date, category):
    if category == 1:
        sql = f'''
               select a.innercode, a.type_code_level1_name as fund_type
               from priv_fund.pf_strategy_type_change a
               left join priv_fund.pf_type b on b.type_code = a.type_code_level1
               where a.innercode in %s and 
                 a.start_date<='{end_date}' and (a.end_date is null or a.end_date>'{end_date}')
                 and b.category=3
        '''% (str(tuple(innercodes)).replace(',)', ')'))
        df = pd.read_sql(sql, engine)
        if df.empty:
            fund_type = pd.DataFrame()
        else:
            fund_type = df
    else:  # 波动率分类
        sql = f'''
            select b.innercode, a.type_name fund_type 
            from priv_fund.pf_type a
            join priv_fund.pf_vol_type_change b
            on a.type_code = b.type_code
            where a.category={category} and b.innercode in %s and 
            b.start_date<='{end_date}' and (b.end_date is null or b.end_date>'{end_date}')
        '''% (str(tuple(innercodes)).replace(',)', ')'))
        df = pd.read_sql(sql, engine)
        if df.empty:
            fund_type = pd.DataFrame()
        else:
            fund_type = df

    return fund_type


def get_monthly_rolling_returns(engine, funds_type, end_date):
    query = f"""
        SELECT mr.innercode, mr.date as end_date, mr.year, mr.month, mr.monthly_return, 
           mr.week_miss_rate, mk.rank_num, mk.rank_all_num
    FROM priv_fund.pf_monthly_ret mr
    LEFT JOIN priv_fund.pf_ret_rank_monthly mk
        ON mr.innercode = mk.innercode
        AND mr.year = mk.year
        AND mr.month = mk.month
        AND mk.fund_type IN ({','.join([f"'{ft}'" for ft in funds_type['fund_type'].unique()])})
    WHERE mr.innercode IN ({','.join([str(code) for code in funds_type['innercode']])})
        AND mr.date <= '{end_date}'
    ORDER BY mr.innercode, mr.date DESC
    """
    monthly_ret = pd.read_sql(query, engine)
    logger.info(f'monthly_ret: {len(monthly_ret)}')

    monthly_ret = monthly_ret.sort_values(by='end_date', ascending=False)

    if monthly_ret.empty:
        return {}

    # 数据处理 - 确保使用Python原生类型
    monthly_ret['date_str'] = monthly_ret['year'].astype(int).astype(str) + '-' + monthly_ret['month'].astype(
        int).astype(str)

    # 创建同类排名，确保使用Python字符串
    monthly_ret['同类排名'] = monthly_ret.apply(
        lambda row: f"{int(row['rank_num'])}|{int(row['rank_all_num'])}"
        if not pd.isna(row['rank_num']) and not pd.isna(row['rank_all_num'])
        else '--|--',
        axis=1
    )

    # 按innercode分组处理
    result_dict = {}

    for innercode in funds_type['innercode']:
        fund_data = monthly_ret[monthly_ret['innercode'] == innercode]

        if fund_data.empty:
            continue

        # 创建数据结构 - 使用Python原生类型
        fund_dict = {}

        # 添加fund_type部分
        fund_dict['fund_type'] = {
            0: '阶段涨幅',
            1: '数据缺失率',
            2: '同类排名'
        }

        # 为每个月添加数据 - 确保使用Python原生类型
        for _, row in fund_data.iterrows():
            date_key = str(row['date_str'])
            monthly_return = float(row['monthly_return']) if not pd.isna(row['monthly_return']) else 0.0
            week_miss_rate = float(row['week_miss_rate']) if not pd.isna(row['week_miss_rate']) else 0.0

            fund_dict[date_key] = {
                0: monthly_return,
                1: week_miss_rate,
                2: str(row['同类排名'])
            }

        # 使用字符串作为key
        result_dict[str(innercode)] = fund_dict

    return result_dict


def get_quarterly_rolling_returns(engine, funds_type, end_date):
    query = f"""
            SELECT mr.innercode, mr.date as end_date, mr.year, mr.quarter, mr.quarterly_return, 
           mr.week_miss_rate, mk.rank_num, mk.rank_all_num
    FROM priv_fund.pf_quarterly_ret mr
    LEFT JOIN priv_fund.pf_ret_rank_quarterly mk
        ON mr.innercode = mk.innercode
        AND mr.year = mk.year
        AND mr.quarter = mk.quarter
        AND mk.fund_type IN ({','.join([f"'{ft}'" for ft in funds_type['fund_type'].unique()])})
    WHERE mr.innercode IN ({','.join([str(code) for code in funds_type['innercode']])})
        AND mr.date <= '{end_date}'
    ORDER BY mr.innercode, mr.date DESC
    """
    quarterly_ret = pd.read_sql(query, engine)
    logger.info(f'quarterly_ret: {len(quarterly_ret)}')

    quarterly_ret = quarterly_ret.sort_values(by='end_date', ascending=False)

    if quarterly_ret.empty:
        return {}

    # 数据处理 - 确保使用Python原生类型
    quarterly_ret['date_str'] = quarterly_ret['year'].astype(int).astype(str) + '-' + quarterly_ret['quarter'].astype(
        int).astype(str)

    # 创建同类排名，确保使用Python字符串
    quarterly_ret['同类排名'] = quarterly_ret.apply(
        lambda row: f"{int(row['rank_num'])}|{int(row['rank_all_num'])}"
        if not pd.isna(row['rank_num']) and not pd.isna(row['rank_all_num'])
        else '--|--',
        axis=1
    )

    # 按innercode分组处理
    result_dict = {}

    for innercode in funds_type['innercode']:
        fund_data = quarterly_ret[quarterly_ret['innercode'] == innercode]

        if fund_data.empty:
            continue

        # 创建数据结构 - 使用Python原生类型
        fund_dict = {}

        # 添加fund_type部分
        fund_dict['fund_type'] = {
            0: '阶段涨幅',
            1: '数据缺失率',
            2: '同类排名'
        }

        # 为每个月添加数据 - 确保使用Python原生类型
        for _, row in fund_data.iterrows():
            date_key = str(row['date_str'])
            quarterly_return = float(row['quarterly_return']) if not pd.isna(row['quarterly_return']) else 0.0
            week_miss_rate = float(row['week_miss_rate']) if not pd.isna(row['week_miss_rate']) else 0.0

            fund_dict[date_key] = {
                0: quarterly_return,
                1: week_miss_rate,
                2: str(row['同类排名'])
            }

        # 使用字符串作为key
        result_dict[str(innercode)] = fund_dict

    return result_dict


def get_yearly_rolling_returns(engine, funds_type, end_date):
    query = f"""
            SELECT mr.innercode, mr.date as end_date, mr.year, mr.yearly_return, 
           mr.week_miss_rate, mk.rank_num, mk.rank_all_num
    FROM priv_fund.pf_yearly_ret mr
    LEFT JOIN priv_fund.pf_ret_rank_yearly mk
        ON mr.innercode = mk.innercode
        AND mr.year = mk.year
        AND mk.fund_type IN ({','.join([f"'{ft}'" for ft in funds_type['fund_type'].unique()])})
    WHERE mr.innercode IN ({','.join([str(code) for code in funds_type['innercode']])})
        AND mr.date <= '{end_date}'
    ORDER BY mr.innercode, mr.date DESC
    """
    yearly_ret = pd.read_sql(query, engine)
    logger.info(f'yearly_ret: {len(yearly_ret)}')

    yearly_ret = yearly_ret.sort_values(by='end_date', ascending=False)

    if yearly_ret.empty:
        return {}

    # 数据处理 - 确保使用Python原生类型
    yearly_ret['date_str'] = yearly_ret['year'].astype(int).astype(str)

    # 创建同类排名，确保使用Python字符串
    yearly_ret['同类排名'] = yearly_ret.apply(
        lambda row: f"{int(row['rank_num'])}|{int(row['rank_all_num'])}"
        if not pd.isna(row['rank_num']) and not pd.isna(row['rank_all_num'])
        else '--|--',
        axis=1
    )

    # 按innercode分组处理
    result_dict = {}

    for innercode in funds_type['innercode']:
        fund_data = yearly_ret[yearly_ret['innercode'] == innercode]

        if fund_data.empty:
            continue

        # 创建数据结构 - 使用Python原生类型
        fund_dict = {}

        # 添加fund_type部分
        fund_dict['fund_type'] = {
            0: '阶段涨幅',
            1: '数据缺失率',
            2: '同类排名'
        }

        # 为每个月添加数据 - 确保使用Python原生类型
        for _, row in fund_data.iterrows():
            date_key = str(row['date_str'])
            yearly_return = float(row['yearly_return']) if not pd.isna(row['yearly_return']) else 0.0
            week_miss_rate = float(row['week_miss_rate']) if not pd.isna(row['week_miss_rate']) else 0.0

            fund_dict[date_key] = {
                0: yearly_return,
                1: week_miss_rate,
                2: str(row['同类排名'])
            }

        # 使用字符串作为key
        result_dict[str(innercode)] = fund_dict

    return result_dict


def get_fund_return_by_period_all(fund_code, start, end):
    try:
        query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_return
        WHERE secucode = '{fund_code}'
        and end_date >= '{start}'
        and end_date <= '{end}'
        UNION 
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_mfreturn
        WHERE secucode = '{fund_code}'
        and end_date >= '{start}'
        and end_date <= '{end}'
        
        """ .format(fund_code=fund_code, start=start, end=end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def get_fund_return_by_period_all_weekly(fund_code, start, end):
    try:
        query = """
        SELECT secucode, end_date, weekly_return
        FROM mf_weekly_ret
        WHERE secucode = '{fund_code}'
        and end_date >= '{start}'
        and end_date <= '{end}'
        """.format(fund_code=fund_code, start=start, end=end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if len(complexnv) == 0:
            return pd.DataFrame()
        complexnv['fund_return'] = np.log(1 + complexnv['weekly_return'])
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass

def get_fund_return_by_period_all_monthly(fund_code, start, end):
    try:
        query = """
        SELECT secucode, end_date, monthly_return
        FROM mf_monthly_ret
        WHERE secucode = '{fund_code}'
        and end_date >= '{start}'
        and end_date <= '{end}'
        """.format(fund_code=fund_code, start=start, end=end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if len(complexnv) == 0:
            return pd.DataFrame()
        complexnv['fund_return'] = np.log(1 + complexnv['monthly_return'])
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def get_funds_return_risk_indicators(request_id, type, fund_codes, index_code, start_date, end_date, freq, benchmark_code=''):

    #get_client_indicators_custom(request_id, type, custom_code, benchmark_code, start_date, end_date, index_type="自定义指数", other_code_list=None,cum_income=None)
    # 所有指数放在里面
    fund_ret_all = dict()
    start_date_xz = (pd.to_datetime(start_date) - timedelta(days=90)).strftime("%Y-%m-%d")
    fund_secucode = get_fund_secucodes(fund_codes)
    fund_innercodes = fund_secucode['InnerCode'].tolist()
    fund_secucodes = []
    for innercode in fund_codes:
        fund_secucodes.append(fund_secucode[fund_secucode['InnerCode']==innercode]['SecuCode'].iloc[0])
    #fund_secucodes = fund_secucode['SecuCode'].tolist()

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    if index_code == 'benchmark':
        if freq == 'weekly' or freq == '周':
            b_mark = get_multi_benchmark_return(fund_innercodes, start_date_xz, end_date, freq)
            # b_mark['index_return'] = np.log(1+b_mark['index_weekly_return'])
            b_mark = b_mark.rename(columns={'EndDate': 'end_date', 'log_return': 'index_return'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
        elif freq == 'monthly' or freq == '月':
            b_mark = get_multi_benchmark_return(fund_innercodes, start_date_xz, end_date, freq)
            # b_mark['index_return'] = np.log(1+b_mark['index_monthly_return'])
            b_mark = b_mark.rename(columns={'EndDate': 'end_date', 'log_return': 'index_return'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
        else:
            benchmark_index_price = get_multi_benchmark_return(fund_innercodes, start_date_xz, end_date, freq)
            # b_mark = get_index_return(benchmark_index_price)
            b_mark = benchmark_index_price.rename(columns={'EndDate': 'end_date', 'log_return': 'index_return'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
    else:
        if freq == 'weekly' or freq == '周':
            b_mark = get_index_weekly_return(index_code, start_date_xz, end_date)
            b_mark['index_return'] = np.log(1+b_mark['index_weekly_return'])
            b_mark = b_mark.rename(columns={'EndDate': 'end_date'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
        elif freq == 'monthly' or freq == '月':
            b_mark = get_index_monthly_return(index_code, start_date_xz, end_date)
            b_mark['index_return'] = np.log(1+b_mark['index_monthly_return'])
            b_mark = b_mark.rename(columns={'EndDate': 'end_date'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))
        else:
            benchmark_index_price = index_daily_quote.get_index_price_from_daily_quote(index_code, start_date_xz, end_date)
            b_mark = get_index_return(benchmark_index_price)
            b_mark = b_mark.rename(columns={'log_return': 'index_return'})
            b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))


    if_detail = True

    if len(fund_secucodes) > 0:
        for code in fund_secucodes:

            if freq == 'weekly' or freq == '周':
                fund_ret = get_fund_return_by_period_all_weekly(code, start_date_xz, end_date)
                if_detail = False
            elif freq == 'monthly' or freq == '月':
                fund_ret = get_fund_return_by_period_all_monthly(code, start_date_xz, end_date)
                if_detail = False
            else:
                fund_ret = get_fund_return_by_period_all(code, start_date_xz, end_date)  # 获取基金在起始日期和截止日期之间的日收益率
            if len(fund_ret) == 0:
                continue
            fund_ret['end_date'] = fund_ret['end_date'].apply(lambda x: pd.to_datetime(x))
            fund_ret_all[code] = fund_ret
    else:
        return {}
    ##20240920新增无风险收益计算
    risk_rate = get_risk_earnings_new('一年期定存', start_date_xz, end_date)

    res = list()
    ## 指标计算
    try:
        for custom_code, fund_ret in fund_ret_all.items():
            if index_code == 'benchmark' and len(benchmark_code) > 0:
                b_mark_code = b_mark[b_mark['SecuCode'] == benchmark_code]
            elif index_code == 'benchmark' and len(benchmark_code) == 0:
                b_mark_code = b_mark[b_mark['SecuCode'] == custom_code]
            else:
                b_mark_code = b_mark
            indicators = cal_all_indicators_custom(fund_ret, b_mark_code, risk_rate, start_date, end_date, freq, if_detail)
            indicators.append(custom_code)
            res.append(indicators)

        result = pd.DataFrame(res)

        result.columns = ['end_date',
                          'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility',
                          'non_volatility',
                          'sharpe',
                          'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                          'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                          'maximum_drawdown_recovery_months_number',
                          'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor',
                          'calmar',
                          'non_calmar',
                          'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                          'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level',
                          'ex_positive_ratio',
                          'ex_positive_level', 'new_high_num', 'new_high_probability',
                          'period_start', 'code']
        res = dict()
        for item in result.columns:
            res[item] = []
        for code in fund_secucodes:
            fund_result = result[result['code']==code]
            for item in result.columns:
                res[item].append(fund_result[item].iloc[0])
        #res1 = pd.DataFrame(res)
        # out.append(tmp)
    except Exception as e:
        print(e)
        return {}

    return res


#%%
# 收益与风险
# 收益风险指标
def get_funds_return_risk_indicators_old(request_id, type, fund_codes, index_code, start_date, end_date, freq):
    # 初始化设定
    fund_secucode = get_fund_secucodes(fund_codes)
    fund_secucode.InnerCode = fund_secucode.InnerCode.astype("category")
    fund_secucode.InnerCode.cat.set_categories(fund_codes, inplace=True)
    fund_secucode = fund_secucode.sort_values(['InnerCode'])
    fund_secucodes = fund_secucode['SecuCode'].tolist()
    start_date, end_date = pd.Timestamp(start_date), pd.Timestamp(end_date)
    if freq == 'monthly':
        fund_func = get_funds_monthly_return
        index_func = get_index_monthly_return
        return_columns = ['year', 'month', 'monthly_return']
    elif freq == 'weekly':
        fund_func = get_funds_weekly_return
        index_func = get_index_weekly_return
        return_columns = ['year', 'week', 'weekly_return']
    else:                             # freq == 'daily'
        fund_func = get_funds_daily_return
        index_func = get_index_daily_return
        return_columns = ['EndDate', 'daily_return']
    # 计算收益率数据
    asset_return = fund_func(fund_secucodes, start_date, end_date)
    if len(asset_return) == 0:
        return pd.DataFrame()
    start_date_last = get_last_tradingday_before_date(start_date)
    index_return = index_func(index_code, start_date_last, end_date)
    index_return = index_return.rename(columns={'index_weekly_return': 'weekly_return',
                                                'index_monthly_return': 'monthly_return',
                                                'index_quarterly_return': 'quarterly_return'})
    index_return['secucode'] = index_code
    return_all = pd.concat([asset_return, index_return])
    if freq == 'monthly':
        return_all['EndDate'] = return_all['EndDate'].apply(lambda x: x + pd.offsets.MonthEnd())
    elif freq == 'weekly':
        return_all['EndDate'] = return_all['EndDate'].apply(lambda x: x + pd.DateOffset(days=7-x.isocalendar()[2]))
    else:
        pass
    # start = return_all.groupby('secucode')['EndDate'].min().max()
    end = return_all.groupby('secucode')['EndDate'].max().min()
    return_all = return_all.groupby('secucode').apply(
        lambda x: x[(x['EndDate'] >= start_date) & (x['EndDate'] <= end)]).reset_index(drop=True)
    # 计算累计收益和动态回撤

    return_pivot = return_all.pivot_table(values=return_columns[-1], index='EndDate', columns='secucode')
    return_pivot = return_pivot.sort_index().fillna(0)
    if freq != 'daily':
        asset_daily_return = get_funds_daily_return(fund_secucodes, start_date, end_date)
        index_daily_return = get_index_daily_return(index_code, start_date_last, end_date)
        index_daily_return['secucode'] = index_code
        return_daily_all = pd.concat([asset_daily_return, index_daily_return])
        return_daily_pivot = return_daily_all.pivot(values='daily_return', index='EndDate', columns='secucode')
        return_daily_pivot = return_daily_pivot.sort_index().fillna(0)
    else:
        return_daily_pivot = return_pivot.copy()
    if return_daily_pivot.empty:
        return {}
    start_df = pd.DataFrame(columns=return_daily_pivot.columns)
    start_df.index.name = 'EndDate'
    start_df.loc[start_date_last] = 0
    return_daily_pivot_temp = return_daily_pivot.append(start_df)
    return_daily_pivot_temp = return_daily_pivot_temp.sort_index()
    return_daily_pivot_temp = return_daily_pivot_temp.astype('float')
    # return_daily_pivot.iloc[0] = 0
    cum_return = (np.exp(return_daily_pivot_temp.cumsum()) - 1).reset_index()
    drawdown = get_dynamic_drawdown(cum_return, 'portfolio')
    funds = np.array(fund_secucodes)[np.isin(fund_secucodes, cum_return.columns)]
    funds_cum_return = cum_return[funds]
    # 区间收益率，最大回撤
    fund_interval_returns = funds_cum_return.iloc[-1]
    asset_maximum_drawdowns = drawdown[funds].min()
    # 年化收益率
    if len(return_daily_pivot) > 2:
        day_num = (end_date - return_daily_pivot.index.sort_values()[0]).days + 1
        fund_annualized_returns = (1 + fund_interval_returns) ** (1 / (day_num / 365)) - 1
    else:
        day_num = 0
        fund_annualized_returns = pd.Series([np.nan] * len(fund_secucodes), index=fund_secucodes)
    left_c = set(fund_secucodes) - set(funds_cum_return.columns)
    if len(left_c) > 0:
        fund_interval_returns = fund_interval_returns.append(pd.Series([np.nan] * len(left_c), index=left_c))
        # fund_annualized_returns = fund_annualized_returns.append(pd.Series([np.nan] * len(left_c), index=left_c))
        asset_maximum_drawdowns = asset_maximum_drawdowns.append(pd.Series([np.nan] * len(left_c), index=left_c))
        fund_interval_returns = fund_interval_returns[fund_secucodes]
        # fund_annualized_returns = fund_annualized_returns[fund_codes]
        asset_maximum_drawdowns = asset_maximum_drawdowns[fund_secucodes]
    funds_index_return = return_pivot.reset_index()
    asset_interval_returns = []
    asset_annual_returns = []
    asset_alphas, asset_betas = [], []
    asset_sharpe_ratios = []
    asset_information_ratios = []
    asset_sortino_ratios = []
    asset_treynor_ratios = []
    asset_jensens_alphas = []
    asset_m2s = []
    asset_winning_rates = []
    asset_maximum_drawdown_months_numbers = []
    asset_maximum_drawdown_recovery_dates = []
    asset_maximum_drawdown_recovery_months_numbers = []
    asset_annualized_volatilitys = []
    asset_downside_volatilitys = []
    asset_tracking_errors = []
    asset_historical_vars = []
    asset_cvars = []
    benchmark_correlations = []
    asset_return_to_drawdowns = []
    asset_new_highs = []
    asset_new_high_probs = []
    for i in range(len(fund_codes)):
        innercode = fund_codes[i]
        asset_name = fund_secucode[fund_secucode['InnerCode']==innercode]['SecuCode'].iloc[0]
        if asset_name not in funds:
            asset_return_to_drawdowns.append(np.nan)
            asset_new_highs.append(np.nan)
            asset_new_high_probs.append(np.nan)
            asset_interval_returns.append(np.nan)
            asset_annual_returns.append(np.nan)
            asset_alphas.append(np.nan)
            asset_betas.append(np.nan)
            asset_sharpe_ratios.append(np.nan)
            asset_information_ratios.append(np.nan)
            asset_sortino_ratios.append(np.nan)
            asset_treynor_ratios.append(np.nan)
            asset_jensens_alphas.append(np.nan)
            asset_m2s.append(np.nan)
            asset_winning_rates.append(np.nan)
            benchmark_correlations.append(np.nan)
            asset_maximum_drawdown_months_numbers.append(np.nan)
            asset_maximum_drawdown_recovery_dates.append(np.nan)
            asset_maximum_drawdown_recovery_months_numbers.append(np.nan)
            asset_annualized_volatilitys.append(np.nan)
            asset_downside_volatilitys.append(np.nan)
            asset_tracking_errors.append(np.nan)
            asset_historical_vars.append(np.nan)
            asset_cvars.append(np.nan)
            continue
        asset_interval_return = calculate_interval_return(funds_index_return[asset_name])
        asset_interval_returns.append(asset_interval_return)
        index_interval_return = calculate_interval_return(funds_index_return[index_code])
        if day_num != 0:
            asset_annual_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
            index_annual_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
        else:
            asset_annual_return = np.nan
            index_annual_return = np.nan
        asset_annual_returns.append(asset_annual_return)
        asset_annualized_volatility = calculate_annualized_volatility(funds_index_return[asset_name], 'daily')
        index_annualized_volatility = calculate_annualized_volatility(funds_index_return[index_code], 'daily')
        asset_downside_volatility = calculate_downside_volatility(funds_index_return[asset_name], 'daily')
        asset_tracking_error = calculate_tracking_error(funds_index_return[asset_name],
                                                        funds_index_return[index_code], 'daily')
        # alpha, beta
        asset_alpha, asset_beta = calculate_alpha_and_beta(funds_index_return[asset_name],
                                                           funds_index_return[index_code], 'daily')
        asset_alphas.append(asset_alpha)
        asset_betas.append(asset_beta)
        # 夏普比率
        asset_sharpe_ratio = (asset_annual_return - 0.03)/asset_annualized_volatility
        # asset_sharpe_ratio = calculate_sharpe_ratio(funds_index_return[asset_name], 'daily')
        asset_sharpe_ratios.append(asset_sharpe_ratio)
        # 信息比率
        # asset_information_ratio = calculate_information_ratio(funds_index_return[asset_name],
        #                                                       funds_index_return[index_code], 'daily')
        asset_information_ratio = (asset_annual_return - index_annual_return)/asset_tracking_error
        asset_information_ratios.append(asset_information_ratio)
        # 索提诺比率
        asset_sortino_ratio = (asset_annual_return - 0.03)/asset_downside_volatility
        # asset_sortino_ratio = calculate_sortino_ratio(funds_index_return[asset_name], 'daily')
        asset_sortino_ratios.append(asset_sortino_ratio)
        # 特雷诺比率
        # asset_treynor_ratio = calculate_treynor_ratio(funds_index_return[asset_name],
        #                                               funds_index_return[index_code], 'daily')
        asset_treynor_ratio = (asset_annual_return - 0.03)/asset_beta
        asset_treynor_ratios.append(asset_treynor_ratio)
        # 詹森指数
        asset_jensens_alpha = calculate_jensens_alpha(funds_index_return[asset_name],
                                                      funds_index_return[index_code], 'daily')
        asset_jensens_alphas.append(asset_jensens_alpha)
        # m2
        # asset_m2 = calculate_m2(funds_index_return[asset_name], funds_index_return[index_code], 'daily')
        asset_m2 = 0.03 + (asset_annual_return - 0.03) * index_annualized_volatility/asset_annualized_volatility
        asset_m2s.append(asset_m2)
        # 胜率
        asset_winning_rate = calculate_winning_rate(funds_index_return[asset_name],
                                                    funds_index_return[index_code])
        asset_winning_rates.append(asset_winning_rate)
        # a股相关性
        benchmark_correlation = get_benchmark_correlation(funds_index_return[asset_name],
                                                          funds_index_return[index_code])
        benchmark_correlations.append(benchmark_correlation)

        asset_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
            funds_index_return[['EndDate', asset_name]])
        asset_maximum_drawdown_months_numbers.append(asset_maximum_drawdown_months_number)

        asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
            funds_index_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_dates.append(asset_maximum_drawdown_recovery_date)

        asset_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
            funds_index_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_months_numbers.append(asset_maximum_drawdown_recovery_months_number)

        asset_annualized_volatilitys.append(asset_annualized_volatility)

        asset_downside_volatilitys.append(asset_downside_volatility)

        asset_tracking_errors.append(asset_tracking_error)

        asset_historical_var = calculate_historical_var(funds_index_return[asset_name], cutoff=0.05)
        asset_historical_vars.append(asset_historical_var)

        asset_cvar = calculate_conditional_var(funds_index_return[asset_name], cutoff=0.05)
        asset_cvars.append(asset_cvar)

        asset_return_to_drawdown = asset_annual_return / -asset_maximum_drawdowns[i]
        asset_return_to_drawdowns.append(asset_return_to_drawdown)

        funds_index_returns = funds_index_return.set_index('EndDate')
        asset_new_high = calculate_new_high_num(funds_index_returns[asset_name], start_date)
        asset_new_highs.append(asset_new_high)
        if len(funds_index_returns[asset_name]) != 0:
            asset_new_high_prob = asset_new_high / len(funds_index_returns[asset_name])
        else:
            asset_new_high_prob = np.nan
        asset_new_high_probs.append(asset_new_high_prob)

    return_and_risk_indicators = pd.DataFrame(
        {'interval_return': asset_interval_returns,
         'annualized_return': asset_annual_returns,
         'alpha': asset_alphas,
         'sharpe_ratio': asset_sharpe_ratios,
         'information_ratio': asset_information_ratios,
         'sortino_ratio': asset_sortino_ratios,
         'treynor_ratio': asset_treynor_ratios,
         'jensens_alpha': asset_jensens_alphas,
         'm2': asset_m2s,
         'winning_rate': asset_winning_rates,
         'asset_return_to_drawdown': asset_return_to_drawdowns,
         'asset_new_high': asset_new_highs,
         'asset_new_high_prob': asset_new_high_probs,
         'maximum_drawdown': asset_maximum_drawdowns.values,
         'maximum_drawdown_months_number': asset_maximum_drawdown_months_numbers,
         'maximum_drawdown_recovery_date': asset_maximum_drawdown_recovery_dates,
         'maximum_drawdown_recovery_months_number': asset_maximum_drawdown_recovery_months_numbers,
         'annualized_volatility': asset_annualized_volatilitys,
         'beta': asset_betas,
         'downside_volatility': asset_downside_volatilitys,
         'tracking_error': asset_tracking_errors,
         'historical_var': asset_historical_vars,
         'historical_cvar': asset_cvars,
         'benchmark_correlation': benchmark_correlations})
    return_and_risk_indicators['maximum_drawdown_recovery_date'] = \
        return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(
            pd.to_datetime('1900-01-01'))
    return return_and_risk_indicators


# 指数累计收益
def get_index_cum_return(index_code, start, end):
    if index_code in ['benchmark1', 'benchmark2']:
        index_return_list = []
        for index in ['000300', 'H11001']:
            index_price = get_index_price_from_daily_quote(index, start, end)
            index_return_list.append(get_index_return(index_price))
        index_return = pd.merge(index_return_list[0], index_return_list[1], on='EndDate', how='outer')
        index_return = index_return.fillna(0)
        if index_code == 'benchmark1':
            index_return['log_return'] = 0.8 * index_return['log_return_x'] + 0.2 * index_return['log_return_y']
        else:
            index_return['log_return'] = 0.6 * index_return['log_return_x'] + 0.4 * index_return['log_return_y']
    else:
        index_price = get_index_price_from_daily_quote(index_code, start, end)
        index_return = get_index_return(index_price)
    index_return[index_code] = np.exp(index_return['log_return'].cumsum()) - 1
    index_cum_return = index_return[['EndDate', index_code]]
    index_cum_return_start = pd.DataFrame([start, 0], columns=['EndDate', index_code])
    index_cum_return = index_cum_return_start.append(index_cum_return)
    return index_cum_return


# 获取所有基金
def get_all_codes(fund_codes):
    query = """select InnerCode NewInnerCode, LastInnerCode InnerCode from fund_change_new
    where InnerCode in ({InnerCodes}) and IfJoin = 2""".format(InnerCodes=','.join(str(i) for i in fund_codes))
    funds = pd.read_sql(query, DbUtil.get_conn())
    funds = funds.append(pd.DataFrame([fund_codes] * 2, index=['NewInnerCode', 'InnerCode']).T)
    return funds


def get_funds_weekly_return(secucodes, start_date, end_date):
    week_start_date = get_week_start_date(start_date)
    week_end_date = get_week_end_date(end_date)
    query = """
    SELECT secucode, end_date EndDate, year, week, weekly_return 
    FROM mf_weekly_ret
    WHERE secucode in ({fund_codes})
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(fund_codes=','.join(secucode for secucode in secucodes),
               start_date=week_start_date, end_date=week_end_date)
    fund_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_weekly_return


def get_funds_monthly_return(secucodes, start_date, end_date):
    month_start_date = get_month_start_date(start_date)
    month_end_date = get_month_end_date(end_date)
    query = """
    SELECT secucode, end_date EndDate, year, month, monthly_return 
    FROM mf_monthly_ret WHERE secucode in ('{fund_codes}')
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_codes="','".join(str(secucode) for secucode in secucodes),
               start_date=month_start_date, end_date=month_end_date)
    fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_monthly_return


def get_funds_quarterly_return(secucodes, start_date, end_date):
    quarter_start_date = get_quarter_start_date(start_date)
    quarter_end_date = get_quarter_end_date(end_date)
    query = """
    SELECT secucode, end_date EndDate, year, quarter, quarterly_return
    FROM mf_quarterly_ret WHERE secucode in ('{fund_codes}')
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_codes="','".join(secucode for secucode in secucodes),
               start_date=quarter_start_date, end_date=quarter_end_date)
    fund_quarterly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_quarterly_return


def get_funds_yearly_return(secucodes, start_date, end_date):
    year_start_date = get_year_start_date(start_date)
    year_end_date = get_year_end_date(end_date)
    query = """
    SELECT secucode, end_date EndDate, year, yearly_return 
    FROM mf_yearly_ret WHERE secucode in ('{fund_codes}')
    AND end_date >= '{start_date}' AND end_date <= '{end_date}' order by end_date asc
    """.format(fund_codes="','".join(secucode for secucode in secucodes),
               start_date=year_start_date, end_date=year_end_date)
    fund_yearly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_yearly_return


# def get_funds_monthly_return(fund_codes, start_date, end_date):
#     month_start_date = get_month_start_date(start_date)
#     month_end_date = get_month_end_date(end_date)
#     fund_codes = get_all_codes(fund_codes)
#     if len(fund_codes) == 0:
#         return pd.DataFrame()
#     funds = fund_codes['InnerCode'].to_list()
#     query = """SELECT fi.InnerCode, mr.end_date EndDate, year, month, monthly_return
#     FROM mf_monthly_ret mr
#     join fund_information fi
#     on mr.secucode = fi.secucode
#     WHERE fi.InnerCode in ({InnerCodes}) AND mr.end_date >= '{start_date}'
#     AND mr.end_date <= '{end_date}' order by end_date asc""".format(
#         InnerCodes=','.join(str(i) for i in funds), start_date=month_start_date, end_date=month_end_date)
#     fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('funddata'))
#     fund_monthly_return = fund_codes.merge(fund_monthly_return, on='InnerCode', how='left').drop(['InnerCode'], axis=1)
#     fund_monthly_return = fund_monthly_return.dropna(subset=['EndDate']).sort_values('EndDate').reset_index(drop=True)
#     fund_monthly_return = fund_monthly_return.rename(columns={'NewInnerCode': 'InnerCode'})
#     return fund_monthly_return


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
#         index_price['monthly_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
#         index_price = index_price.dropna()
#         index_monthly_return = index_price[['EndDate', 'year', 'month', 'monthly_return']]
#     else:
#         index_monthly_return = pd.DataFrame(
#             columns=['EndDate', 'year', 'month', 'monthly_return'])
#     return index_monthly_return
#
#
# def get_funds_weekly_return(fund_codes, start_date, end_date):
#     week_start_date = get_week_start_date(start_date)
#     week_end_date = get_week_end_date(end_date)
#     fund_codes = get_fund_secucodes(fund_codes)
#     fund_codes = fund_codes[['InnerCode', 'SecuCode']]
#     if len(fund_codes) == 0:
#         return pd.DataFrame()
#     funds = fund_codes['SecuCode'].to_list()
#     query = """SELECT secucode SecuCode, end_date EndDate, year, week, weekly_return
#     FROM mf_weekly_ret WHERE secucode in ({SecuCodes}) AND end_date >= '{start_date}'
#     AND end_date <= '{end_date}' order by end_date asc""".format(
#         SecuCodes=','.join(str(i) for i in funds), start_date=week_start_date, end_date=week_end_date)
#     funds_weekly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     funds_weekly_return = fund_codes.merge(funds_weekly_return, on='SecuCode', how='left').drop('SecuCode', axis=1)
#     funds_weekly_return = funds_weekly_return.dropna(subset=['EndDate']).sort_values('EndDate').reset_index(drop=True)
#     # funds_weekly_return = funds_weekly_return.rename(columns={'NewInnerCode': 'InnerCode'})
#     return funds_weekly_return
#
#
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
#         index_weekly_return = index_return.groupby(['year', 'week'])['log_return'].apply(lambda x: x.cumsum().iloc[-1])
#         week_end_dates = index_return.groupby(['year', 'week'])['EndDate'].apply(lambda x: x.iloc[-1])
#         week_end_dates = week_end_dates.reset_index()
#         index_weekly_return = index_weekly_return.reset_index()
#         index_weekly_return = index_weekly_return.rename(columns={'log_return': 'weekly_return'})
#         index_weekly_return = index_weekly_return.merge(
#             week_end_dates, on=['year', 'week'], how='left')
#     else:
#         index_weekly_return = pd.DataFrame()
#     return index_weekly_return


def get_funds_daily_return(secucodes, start_date, end_date):
    funds_return = pd.DataFrame()
    fund_innercode = fund_information.get_fund_innercodes(secucodes)
    fund_innercodes = fund_innercode['InnerCode'].tolist()
    for innercode in fund_innercodes:
        fund_return = get_period_complex_return(innercode, start_date, end_date)
        fund_return['secucode'] = fund_innercode[fund_innercode['InnerCode']==innercode]['SecuCode'].iloc[0]
        funds_return = funds_return.append(fund_return.rename(columns={'complex_log_return': 'daily_return'}))
    return funds_return


def get_index_daily_return(index_code, start_date, end_date):
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    index_return = get_index_return(index_price)
    index_return = index_return.rename(columns={'log_return': 'daily_return'})[['EndDate', 'daily_return']]
    return index_return


# def get_period_complex_return(fund_innercode, start_date, end_date):
#     fund_innercodes = get_all_InnerCodes(fund_innercode)
#     if len(fund_innercodes) == 0:
#         return pd.DataFrame(columns=['EndDate', 'complex_log_return'])
#     query = """
#     SELECT innercode InnerCode, end_date EndDate, unitnv UnitNV, complex_log_return FROM mf_return WHERE innercode in ({InnerCodes})
#     and end_date >= '{start}' and end_date <= '{end}' order by end_date asc
#     """.format(InnerCodes=','.join(str(i) for i in fund_innercodes), start=start_date, end=end_date)
#     fund_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     InnerCodes = fund_return[['InnerCode']].drop_duplicates()['InnerCode'].to_list()
#     fund_return_all = pd.DataFrame(columns=['InnerCode', 'EndDate', 'UnitNV', 'complex_log_return'])
#     for i in range(len(InnerCodes)):
#         code = InnerCodes[i]
#         if i > 1:
#             fund_i = fund_return[fund_return['InnerCode'] == code]
#             fund_i['complex_log_return'].iloc[0] = np.log(fund_i['UnitNV'].iloc[0] / fund_j['UnitNV'].iloc[-1])
#             fund_j = fund_i
#         else:
#             fund_j = fund_return[fund_return['InnerCode'] == code]
#         fund_return_all = fund_return_all.append(fund_j)
#     fund_return_all = fund_return_all.dropna(subset=['complex_log_return'])
#     fund_return_all = fund_return_all[['EndDate', 'complex_log_return']]
#     return fund_return_all


# 收益分布
def get_funds_return_distribution(request_id, type, fund_codes, start_date, end_date):
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    fund_secucodes = get_fund_secucodes(fund_codes)
    secucodes = fund_secucodes['SecuCode'].tolist()
    logger.info(secucodes)
    funds_monthly_return = get_funds_monthly_return(secucodes, start_date, end_date)
    if funds_monthly_return.empty:
        return {}
    start_date = get_month_start_date(funds_monthly_return.groupby('secucode')['EndDate'].min().max())
    end_date = get_month_end_date(funds_monthly_return.groupby('secucode')['EndDate'].max().min())
    funds_monthly_return = funds_monthly_return[(funds_monthly_return['EndDate'] >= start_date)
                                                & (funds_monthly_return['EndDate'] <= end_date)]
    monthly = funds_monthly_return[['year', 'month']].drop_duplicates().reset_index(drop=True)

    funds_quarterly_return = get_funds_quarterly_return(secucodes, start_date, end_date)
    start_date = get_quarter_start_date(funds_quarterly_return.groupby('secucode')['EndDate'].min().max())
    end_date = get_quarter_end_date(funds_quarterly_return.groupby('secucode')['EndDate'].max().min())
    funds_quarterly_return = funds_quarterly_return[(funds_quarterly_return['EndDate'] >= start_date)
                                                    & (funds_quarterly_return['EndDate'] <= end_date)]
    quarter = funds_quarterly_return[['year', 'quarter']].drop_duplicates().reset_index(drop=True)

    funds_yearly_return = get_funds_yearly_return(secucodes, start_date, end_date)
    start_date = get_year_start_date(funds_yearly_return.groupby('secucode')['EndDate'].min().max())
    end_date = get_year_end_date(funds_yearly_return.groupby('secucode')['EndDate'].max().min())
    funds_yearly_return = funds_yearly_return[(funds_yearly_return['EndDate'] >= start_date)
                                              & (funds_yearly_return['EndDate'] <= end_date)]
    annual = funds_yearly_return[['year']].drop_duplicates().reset_index(drop=True)
    return_distribution_zeros = {}
    for secucode in secucodes:
        innercode = fund_secucodes[fund_secucodes['SecuCode']==secucode]['InnerCode'].iloc[0]
        fund_monthly_return = funds_monthly_return[funds_monthly_return['secucode'] == secucode].drop('secucode', axis=1)
        fund_monthly_return = fund_monthly_return.rename(columns={'monthly_return': int(innercode)})[['year', 'month', int(innercode)]]
        if fund_monthly_return.empty:
            continue
        fund_quarter_return = funds_quarterly_return[funds_quarterly_return['secucode'] == secucode].drop('secucode', axis=1)
        fund_quarter_return = fund_quarter_return.rename(columns={'quarterly_return': int(innercode)})[['year', 'quarter', int(innercode)]]
        if fund_quarter_return.empty:
            continue
        fund_annual_return = funds_yearly_return[funds_yearly_return['secucode'] == secucode].drop('secucode', axis=1)
        fund_annual_return = fund_annual_return.rename(columns={'yearly_return': int(innercode)})[['year', int(innercode)]]
        if fund_annual_return.empty:
            continue
        return_distribution_zeros[int(innercode)] = get_monthly_return_distribution_by_zero(
            [fund_monthly_return, fund_quarter_return, fund_annual_return])
        monthly = monthly.merge(fund_monthly_return, on=['year', 'month'], how='left')
        quarter = quarter.merge(fund_quarter_return, on=['year', 'quarter'], how='left')
        annual = annual.merge(fund_annual_return, on='year', how='left')
    return_distribution = get_monthly_return_distribution(monthly, quarter, annual)
    monthly['calendar'] = monthly['year'].apply(lambda x: str(int(x))) + '-' \
                          + monthly['month'].apply(lambda x: str(int(x)) if x >= 10 else '0' + str(int(x)))
    quarter['calendar'] = quarter['year'].apply(lambda x: str(int(x))) + '-' \
                          + quarter['quarter'].apply(lambda x: '0' + str(int(3 * x)) if x <= 3 else str(int(3 * x)))
    # 处理有基金没有数据的情况
    codes_left = set(fund_codes) - set(monthly.columns)
    monthly = {key: value.to_list() for key, value in dict(monthly).items()}
    quarter = {key: value.to_list() for key, value in dict(quarter).items()}
    annual = {key: value.to_list() for key, value in dict(annual).items()}
    return_distribution['monthly_return_distribution'] = {key: value.to_list() for key, value in dict(
        return_distribution['monthly_return_distribution']).items()}
    return_distribution['quarter_return_distribution'] = {key: value.to_list() for key, value in dict(
        return_distribution['quarter_return_distribution']).items()}
    return_distribution['annual_return_distribution'] = {key: value.to_list() for key, value in dict(
        return_distribution['annual_return_distribution']).items()}
    distribution_zeros = dict(pd.DataFrame(columns=['fund_lower_than_zero_num', 'fund_higher_than_zero_num',
                                                    'fund_lower_than_zero_ratio', 'fund_higher_than_zero_ratio']))
    distribution_zeros = {key: value.to_list() for key, value in distribution_zeros.items()}
    if len(codes_left) > 0:
        for code in codes_left:
            monthly[code], quarter[code], annual[code] = [], [], []
            return_distribution['monthly_return_distribution']['{code}_return_distribution'.format(code=code)], \
            return_distribution['quarter_return_distribution']['{code}_return_distribution'.format(code=code)], \
            return_distribution['annual_return_distribution']['{code}_return_distribution'.format(code=code)] \
                = [], [], []
            return_distribution['monthly_return_distribution']['{code}_return_num'.format(code=code)], \
            return_distribution['quarter_return_distribution']['{code}_return_num'.format(code=code)], \
            return_distribution['annual_return_distribution']['{code}_return_num'.format(code=code)] \
                = [], [], []
            return_distribution_zeros[str(code)] = {
                'monthly': distribution_zeros, 'quarter': distribution_zeros, 'annual': distribution_zeros}
    result = {'fund_monthly_return': monthly, 'fund_quarter_return': quarter, 'fund_annual_return': annual,
              'return_distribution': return_distribution, 'return_distribution_by_zero': return_distribution_zeros}
    return result


def get_monthly_return_distribution_by_zero(fund_return):
    period_list = ['monthly', 'quarter', 'annual']
    return_distribution_zero = {}
    fund = fund_return[0].columns[-1]
    for period, fund_period_return in zip(period_list, fund_return):
        fund_lower_than_zero_num = len(fund_period_return[fund_period_return[fund] <= 0])
        fund_higher_than_zero_num = len(fund_period_return[fund_period_return[fund] > 0])
        total_num = len(fund_period_return)
        fund_lower_than_zero_ratio = fund_lower_than_zero_num / total_num
        fund_higher_than_zero_ratio = fund_higher_than_zero_num / total_num
        return_distribution_by_zero = pd.DataFrame(
            {'fund_lower_than_zero_num': [fund_lower_than_zero_num],
             'fund_higher_than_zero_num': [fund_higher_than_zero_num],
             'fund_lower_than_zero_ratio': [fund_lower_than_zero_ratio],
             'fund_higher_than_zero_ratio': [fund_higher_than_zero_ratio]})
        return_distribution_zero[period] = return_distribution_by_zero
    return return_distribution_zero


def get_monthly_return_distribution(funds_monthly_return, funds_quarter_return, funds_annual_return):
    monthly_returns, quarterly_returns, annual_returns, fund_returns = [], [], [], []
    for fund in funds_monthly_return.columns[2:]:
        fund_monthly_return = np.array(100 * funds_monthly_return[fund])
        fund_quarter_return = np.array(100 * funds_quarter_return[fund])
        fund_annual_return = np.array(100 * funds_annual_return[fund])
        monthly_returns.append(fund_monthly_return)
        quarterly_returns.append(fund_quarter_return)
        annual_returns.append(fund_annual_return)
        fund_returns.append([fund_monthly_return, fund_quarter_return, fund_annual_return])
    total_returns = [monthly_returns, quarterly_returns, annual_returns]
    intervals = ['monthly', 'quarter', 'annual']
    return_distributions = {}
    for i in range(3):
        returns = total_returns[i]
        # fund_return = fund_returns[i]
        interval = intervals[i]
        num_bin = 8
        # 将returns中的所有ndarray连接为一个大的ndarray
        concatenated_returns = np.concatenate(returns)
        max_returns_value = np.nanmax(concatenated_returns)
        min_returns_value = np.nanmin(concatenated_returns)
        bin_range = np.int((np.int(np.abs(np.min(min_returns_value)) + np.abs(np.max(max_returns_value))) + 1)/num_bin) + 1
        bin_lims = np.array([np.int(np.min(min_returns_value)) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
        hist_num_all, hist_all = [], []
        for j in range(len(funds_monthly_return.columns) - 2):
            hist1_num, _ = np.histogram(returns[j], bins=bin_lims)
            hist1 = hist1_num / hist1_num.sum()
            hist_num_all.append(hist1_num)
            hist_all.append(hist1)
        for k in np.arange(num_bin) + 1:
            judge = []
            for j in range(len(funds_monthly_return.columns) - 2):
                judge.append(hist_all[j][num_bin - k] == 0)
            if False in judge:
                break
        if k != 1:
            for j in range(len(funds_monthly_return.columns) - 2):
                hist_all[j] = hist_all[j][: - k + 1]
                hist_num_all[j] = hist_num_all[j][: - k + 1]
            bin_lims = bin_lims[: - k + 1]
        return_distribution_keys = ['{j}_return_distribution'.format(j=j) for j in funds_monthly_return.columns[2:]]
        return_distribution_data = pd.DataFrame(dict(zip(return_distribution_keys, hist_all)))
        return_num_keys = ['{j}_return_num'.format(j=j) for j in funds_monthly_return.columns[2:]]
        return_num = pd.DataFrame(dict(zip(return_num_keys, hist_num_all)))
        return_distribution = pd.concat([return_distribution_data, return_num], axis=1)
        bin_lims = pd.DataFrame({'bin_lims': list(bin_lims/100)})
        return_distributions['{interval}_return_distribution'.format(interval=interval)] = return_distribution
        return_distributions['{interval}_bin_lims'.format(interval=interval)] = bin_lims
    return return_distributions


# 区间收益
def get_funds_interval_return(request_id, type, fund_codes, end_date):
    funds_return = pd.DataFrame()
    for fund in fund_codes:
        fund_return = get_fund_complex_return(fund)
        fund_return['InnerCode'] = fund
        funds_return = funds_return.append(fund_return)
    funds_return = funds_return[funds_return['EndDate'] <= end_date]
    if funds_return.empty:
        return pd.DataFrame()
    start_date = funds_return.groupby('InnerCode')['EndDate'].min().max()
    funds_return = funds_return.pivot_table(values='complex_log_return', columns='InnerCode', index='EndDate')
    funds_return = funds_return[fund_codes]
    end_date = min(pd.to_datetime(end_date), funds_return.index[-1])
    funds_return = funds_return[funds_return.index <= end_date]
    year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
    one_month_before = end_date + relativedelta(months=-1) + relativedelta(days=1)
    three_months_before = end_date + relativedelta(months=-3) + relativedelta(days=1)
    six_months_before = end_date + relativedelta(months=-6) + relativedelta(days=1)
    one_year_before = end_date + relativedelta(years=-1) + relativedelta(days=1)
    three_years_before = end_date + relativedelta(years=-3) + relativedelta(days=1)
    five_years_before = end_date + relativedelta(years=-5) + relativedelta(days=1)

    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years', 'since_founded']
    start_list = [year_start, one_month_before, three_months_before,
                  six_months_before, one_year_before, three_years_before,
                  five_years_before, start_date]
    funds_interval_returns = list()
    for start_name, start in zip(start_names, start_list):
        start_day = max(start, start_date)
        funds_interval_daily_return = funds_return[funds_return.index >= start_day].sort_index()
        # funds_interval_daily_return.iloc[0] = 0
        if funds_interval_daily_return.empty:
            funds_interval_returns.append([start_name] + [np.nan, np.nan])
            continue
        funds_interval_daily_return = funds_interval_daily_return.fillna(0)
        funds_interval_return = (np.exp(funds_interval_daily_return.sum()) - 1).to_list()
        funds_interval_returns.append([start_name] + funds_interval_return)
    interval_returns = pd.DataFrame(funds_interval_returns, columns=['intervals']+fund_codes)
    if interval_returns.dropna().empty:
        return pd.DataFrame()
    interval_returns = {key: list(value) for key, value in dict(interval_returns).items()}
    for code in set(fund_codes) - set(funds_return.columns):
        interval_returns[code] = []
    return {'interval_returns': interval_returns, 'start': start_date.strftime('%Y-%m-%d')}


# 区间最大回撤
def get_funds_interval_mdd(request_id, type, fund_codes, end_date):
    funds_return = pd.DataFrame()
    for fund in fund_codes:
        fund_return = get_fund_complex_return(fund)
        fund_return['InnerCode'] = fund
        funds_return = funds_return.append(fund_return)
    funds_return = funds_return[funds_return['EndDate'] <= end_date]
    if funds_return.empty:
        return pd.DataFrame()
    start_date = funds_return.groupby('InnerCode')['EndDate'].min().max()
    funds_return = funds_return.pivot_table(values='complex_log_return', columns='InnerCode', index='EndDate')
    end_date = min(pd.to_datetime(end_date), funds_return.index[-1])
    funds_return = funds_return[funds_return.index <= end_date]
    year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
    one_month_before = end_date + relativedelta(months=-1) + relativedelta(days=1)
    three_months_before = end_date + relativedelta(months=-3) + relativedelta(days=1)
    six_months_before = end_date + relativedelta(months=-6) + relativedelta(days=1)
    one_year_before = end_date + relativedelta(years=-1) + relativedelta(days=1)
    three_years_before = end_date + relativedelta(years=-3) + relativedelta(days=1)
    five_years_before = end_date + relativedelta(years=-5) + relativedelta(days=1)

    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years', 'since_founded']
    start_list = [year_start, one_month_before, three_months_before,
                  six_months_before, one_year_before, three_years_before,
                  five_years_before, start_date]
    funds_interval_mdds = list()
    for start_name, start in zip(start_names, start_list):
        start_day = max(start, start_date)
        funds_interval_daily_return = funds_return[funds_return.index >= start_day].sort_index()
        if funds_interval_daily_return.empty:
            funds_interval_mdds.append([start_name] + [np.nan, np.nan])
            continue
        funds_interval_daily_return = funds_interval_daily_return.fillna(0).reset_index()
        start_df = pd.DataFrame(columns=funds_interval_daily_return.columns)
        start_df = start_df.append(pd.DataFrame({'EndDate': [start_day + relativedelta(days=-1)]}))
        start_df = start_df.fillna(0)
        funds_interval_daily_return = funds_interval_daily_return.append(start_df)
        funds_interval_daily_return = funds_interval_daily_return. \
            sort_values(by='EndDate').reset_index(level=0, drop=True)
        funds_interval_drawdown = get_dynamic_drawdown(funds_interval_daily_return, asset_type='funds')
        funds_interval_mdd = (funds_interval_drawdown.set_index('EndDate').min()).to_list()
        funds_interval_mdds.append([start_name] + funds_interval_mdd)
    interval_mdds = pd.DataFrame(funds_interval_mdds, columns=['intervals']+fund_codes)
    if interval_mdds.dropna().empty:
        return pd.DataFrame()
    interval_mdds = {key: list(value) for key, value in dict(interval_mdds).items()}
    for code in set(fund_codes) - set(funds_return.columns):
        interval_mdds[code] = []
    return {'interval_mdds': interval_mdds, 'start': start_date.strftime('%Y-%m-%d')}


def get_funds_latest_nv_day(request_id, type, fund_codes):
    query = """SELECT innercode, max(end_date) as maxEndDate FROM mf_return WHERE innercode in ({InnerCode})
    group by innercode""".format(InnerCode=','.join(str(i) for i in fund_codes))
    funds_latest_nv_day = pd.read_sql(query, DbUtil.get_conn())
    if funds_latest_nv_day.empty:
        return ''
    funds_latest_nv_day = funds_latest_nv_day['maxEndDate'].min().strftime('%Y-%m-%d')
    return funds_latest_nv_day


# 收益预测
def get_rolling_return(asset_return):
    # 识别周频数据，并进行相应处理
    tradingdays = get_period_tradingdays(start_date=asset_return['EndDate'].iloc[0],
                                         end_date=asset_return['EndDate'].iloc[-1], if_hk=0)
    tradingdays_gap = tradingdays['end_date'] - tradingdays['end_date'].shift(1)
    large_gap_benchmark = tradingdays_gap[tradingdays_gap >= pd.Timedelta(days=4)]
    asset_EndDate_gap = asset_return['EndDate'] - asset_return['EndDate'].shift(1)
    large_gap_fund = asset_EndDate_gap[asset_EndDate_gap >= pd.Timedelta(days=4)]
    if len(large_gap_fund) - len(large_gap_benchmark) >= 0.1 * len(tradingdays):
        asset_return = asset_return.resample('W', on='EndDate')[['complex_log_return']].sum()
        periods_time = [4, 13, 52]
    else:
        asset_return = asset_return.set_index('EndDate')[['complex_log_return']]
        periods_time = [22, 66, 252]
    # rolling
    periods_name = ['30_d', '90_d', '360_d']
    holding_return = {}
    for i in range(3):
        period = periods_name[i]
        period_time = periods_time[i]
        rolling_return = asset_return.rolling(int(period_time)).sum()
        rolling_return = np.exp(rolling_return) - 1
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


def get_returns_forecast(request_id, type, fund_codes, start_date, end_date):
    funds_return = pd.DataFrame()
    for fund in fund_codes:
        fund_return = get_period_complex_return(fund, start_date, end_date)
        fund_return['InnerCode'] = fund
        funds_return = funds_return.append(fund_return)
    start_date = funds_return.groupby('InnerCode')['EndDate'].min().max()
    end_date = funds_return.groupby('InnerCode')['EndDate'].max().min()
    funds_return = funds_return.groupby('InnerCode').apply(
        lambda x: x[(x['EndDate'] >= start_date) & (x['EndDate'] <= end_date)]).reset_index(drop=True)
    if funds_return.empty:
        return {}
    holdings_return = {}
    count = []
    for fund in fund_codes:
        fund_return = funds_return[funds_return['InnerCode'] == fund].reset_index(drop=True)
        if len(fund_return) < 22:
            holdings_return[fund] = {}
            count.append(0)
            continue
        holdings_return[fund] = get_rolling_return(fund_return[['EndDate', 'complex_log_return']])
        count.append(1)
    if sum(count) == 0:
        return {}
    return holdings_return


#%%
# 收益归因
def get_stock_start(fund_codes, start_date, end_date):
    query = """select InnerCode, min(ReportDate) minEndDate, max(ReportDate) maxEndDate
    from MF_StockPortfolioDetail where InnerCode in (select InnerCode from zhijunfund.fund_information
    where SecuCode in (select MainCode from zhijunfund.fund_information where InnerCode in ({InnerCode})))
    and ReportDate >= '{start}' and ReportDate <= '{end}' group by InnerCode""".format(
        InnerCode=','.join(str(i) for i in fund_codes), start=start_date, end=end_date)
    stock_start = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return stock_start


# stock_industry_allocation_vachange
def get_funds_industry_allocation_vachange(request_id, type, fund_codes, start_date, end_date, industry_standard):
    start_date, end_date = pd.Timestamp(start_date), pd.Timestamp(end_date)
    last_half_start_date = start_date - 2 * pd.offsets.QuarterEnd() * get_is_half_end(start_date)
    stock_start = get_stock_start(fund_codes, last_half_start_date, end_date)
    if stock_start.empty:
        return pd.DataFrame()
    maxStart, minEnd = stock_start['minEndDate'].max(), stock_start['maxEndDate'].min()
    if maxStart > start_date:
        start_date = maxStart
    funds_allocation_vachange = pd.DataFrame()
    for i in range(len(fund_codes)):
        fund = fund_codes[i]
        industry_allocation_vachange = get_fund_industry_allocation_vachange(
            request_id, type, fund, start_date, end_date, industry_standard, port_type='all')
        if len(industry_allocation_vachange) == 0:
            allocation_vachange = pd.DataFrame(columns=['Industry', 'allocation_{i}'.format(i=i),
                                                        'vachange_{i}'.format(i=i)])
        else:
            mean_allocation = industry_allocation_vachange['industry_allocation'].set_index('EndDate').mean()
            vachange = industry_allocation_vachange['industry_vachange'].iloc[-1][1:]
            allocation_vachange = mean_allocation.rename('allocation_{i}'.format(i=i)).reset_index().merge(
                vachange.rename('vachange_{i}'.format(i=i)).reset_index(), on='Industry', how='outer')
        if i == 0:
            funds_allocation_vachange = allocation_vachange.copy()
        else:
            funds_allocation_vachange = funds_allocation_vachange.merge(allocation_vachange, on='Industry', how='outer')
    return funds_allocation_vachange


# brinson
def get_funds_multi_brinson(request_id, type, fund_codes, start_date, end_date, index_code, industry_standard):
    logger.info('start')
    industry_data = LC_exg.get_astock_industry_all(industry_standard)
    base_p_r = base_brinson(index_code, industry_data, start_date, end_date)
    if base_p_r.empty:
        return pd.DataFrame()
    funds_industry_returns = base_p_r[['Industry']].drop_duplicates(keep='first')
    funds_industry_returns = pd.concat([pd.DataFrame([['合计']], columns=['Industry']), funds_industry_returns])
    funds_industry_returns = funds_industry_returns.reset_index(drop=True)
    for i in range(len(fund_codes)):
        fund = fund_codes[i]
        fund_p_r = fund_brinson(fund, industry_data, start_date, end_date)
        calendars = fund_p_r['calendar'].unique()
        if len(fund_p_r) == 0:
            industry_returns = pd.DataFrame(columns=[
                'Industry', 'excess_effect_{i}'.format(i=i), 'allocation_effect_{i}'.format(i=i),
                'selection_effect_{i}'.format(i=i)])
            funds_industry_returns = funds_industry_returns.merge(industry_returns, on='Industry', how='outer')
            continue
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
        industry_returns['excess_effect_{i}'.format(i=i)] = industry_returns['r_p'] - industry_returns['r_b']
        industry_returns['allocation_effect_{i}'.format(i=i)] = industry_returns['r_a'] - industry_returns['r_b']
        industry_returns['selection_effect_{i}'.format(i=i)] = industry_returns['r_p'] - industry_returns['r_a']
        industry_returns = industry_returns[['excess_effect_{i}'.format(i=i), 'allocation_effect_{i}'.format(i=i),
                                             'selection_effect_{i}'.format(i=i)]].reset_index()
        industry_returns = industry_returns.sort_values('excess_effect_{i}'.format(i=i), ascending=False)
        industry_returns_total = pd.DataFrame(industry_returns.sum()).T
        industry_returns_total.loc[0]['Industry'] = '合计'
        industry_returns = pd.concat([industry_returns_total, industry_returns]).reset_index(drop=True)
        funds_industry_returns = funds_industry_returns.merge(industry_returns, on='Industry', how='outer')
    industry_returns_all = funds_industry_returns[funds_industry_returns['Industry'] == '合计']
    industry_returns_other = funds_industry_returns[funds_industry_returns['Industry'] != '合计']
    funds_industry_returns = pd.concat([industry_returns_all, industry_returns_other]).reset_index(drop=True)
    if funds_industry_returns.set_index('Industry').isna().all().all():
        return pd.DataFrame()
    return funds_industry_returns


def get_funds_vol_data(codes, start, end):
    try:
        query = """
        SELECT secucode SecuCode, end_date TradingDay, volatility_12/SQRT(250) volatility_12
        FROM mf_volatility
        WHERE secucode in %s
        AND end_date >= '%s'
        AND end_date <= '%s'
        """ % (str(tuple(codes)).replace(',)', ')'), start, end)
        funds_daily_vol = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_daily_vol = funds_daily_vol.sort_values(by=['SecuCode', 'TradingDay'])
        funds_daily_vol['volatility_12'] = funds_daily_vol['volatility_12'].astype('float')
        return funds_daily_vol
    finally:
        pass


def get_fund_vol(fund_codes, start, end):
    fund_vol = get_funds_vol_data(fund_codes, start, end)
    non_monetary_codes = fund_vol.SecuCode.unique().tolist()
    monetary_codes = np.setdiff1d(fund_codes, non_monetary_codes)
    if len(monetary_codes) > 0:
        monetary_vol = get_funds_vol_data(fund_codes=monetary_codes, start=start, end=end)
        fund_vol = fund_vol.append(monetary_vol)
    fund_vol = fund_vol.sort_values(by=['SecuCode', 'TradingDay'])
    fund_vol = fund_vol.dropna()
    if not fund_vol.empty:
        fund_vol = fund_vol.pivot_table(index='TradingDay',
                                values='volatility_12', columns='SecuCode').reset_index().rename_axis(None, axis=1)
        return_codes = list(set(fund_vol.columns.tolist()) - set(['TradingDay']))
        code_diff = np.setdiff1d(fund_codes, return_codes)
        if len(code_diff) > 0:
            fund_vol[code_diff] = pd.DataFrame([[np.nan] * len(code_diff)], index=fund_vol.index)
    else:
        fund_vol = pd.DataFrame(columns=['TradingDay'] + fund_codes)

    return fund_vol


#20240807 改收益波动走势为近1年波动率走势
def get_ewma_var_comparison(request_id, type, fund_codes, start_date, end_date):
    fund_info = fund_information.get_fund_secucodes(fund_codes)
    j = 0
    con_vols = pd.DataFrame()
    fund_secucodes = fund_info['SecuCode'].tolist()
    fund_innercodes = fund_info['InnerCode'].tolist()
    # fund_returns = get_fund_returns(fund_secucodes, start='1990-01-01', end=end_date)
    fund_vol_all = get_fund_vol(fund_secucodes, start='1990-01-01', end=end_date)
    for i in np.arange(len(fund_codes)):
        fund_secucode = fund_secucodes[i]
        fund_innercode = fund_innercodes[i]
        fund_chiname = fund_info[fund_info['SecuCode'] == fund_secucode]['SecuAbbr'].iloc[0]
        fund_vol = fund_vol_all[['TradingDay', fund_secucode]]
        fund_vol = fund_vol[fund_vol['TradingDay'] <= end_date].dropna()

        if len(fund_vol) >= 20:

            # fund_con_vol = fit_ewma(x=fund_vol[fund_secucode], decay_factor=0.94)
            fund_con_vol = pd.DataFrame({'TradingDay': fund_vol['TradingDay'],
                                         fund_innercode: fund_vol[fund_secucode]})
            fund_con_vol = fund_con_vol.reset_index(level=0, drop=True)
            if j == 0:
                con_vols = fund_con_vol
            else:
                con_vols = pd.merge(con_vols, fund_con_vol, on='TradingDay', how='outer')
            j += 1

            min_date = con_vols['TradingDay'].min()
            con_vols = con_vols[(con_vols['TradingDay'] >= max(min_date, pd.to_datetime(start_date)))
                                & (con_vols['TradingDay'] <= end_date)]
            con_vols = con_vols.sort_values(by='TradingDay')

    return con_vols


def get_represent_fund_comparison_period(request_id, type, fund_codes, manager_codes):

    funds_period = get_funds_period(request_id, type, fund_codes)
    if len(funds_period) == 0:
        return {}
    management_period = get_management_period(fund_codes)
    management_period = management_period[management_period['PersonalCode'].isin(manager_codes)]
    management_period['DimissionDate'] = management_period['DimissionDate'].fillna(funds_period['end_date'].iloc[0])
    funds_period = funds_period[funds_period['period_name']!='since_founded']
    start = management_period['AccessionDate'].max()
    end = management_period['DimissionDate'].min()
    if start <= end:
        funds_period = funds_period.append(pd.DataFrame({'period_name': ['common_period'],
                                                         'start_date': [start],
                                                         'end_date': [end]}))
    return funds_period


if __name__ == '__main__':
    request_id = '111111111111'
    type = 'get_ewma_var_comparison'
    manager_codes = [101001615, 101000630, 101001791]
    # fund_codes = [409534, 400605]
    # fund_codes = [402541, 142726]
    # fund_codes = [420402, 417812]
    # fund_codes = [463181, 472852]
    fund_innercodes = [100000110, 100000045]

    index_code = '000300'
    category = 2
    freq = 'yearly'
    start_date = pd.to_datetime('2025-01-01')
    end_date = pd.to_datetime('2025-11-11')
    industry_standard= 'zz'
    # df = get_funds_interval_mdd(request_id, type, fund_codes, end_date)
    #df = get_funds_return_distribution(request_id, type, fund_codes, start_date, end_date)
    # df = get_funds_return_risk_indicators(request_id, type, [2403, 2407, 2421], 'benchmark', '2021-11-29', '2024-11-28', 'daily','050004')
    #df = get_ewma_var_comparison(request_id, type, fund_codes, start_date, end_date)
    # print(df)

    # df = get_ewma_var_comparison(request_id, type, fund_codes, start_date, end_date)
    # df = get_funds_interval_return(request_id, type, fund_codes, end_date)
    # df = get_funds_performance_priv(request_id, type, fund_innercodes, index_code, start_date, end_date)
    # df = get_funds_return_rolling_priv(fund_innercodes, freq, end_date, category)
    # df = get_funds_period_priv(request_id, type, fund_innercodes)
    df = is_funds_data_priv(request_id, type, fund_innercodes)
    print(df)
    # df = get_funds_return_risk_indicators(request_id, type, fund_codes, index_code, start_date, end_date, freq)
    #funds_period = get_represent_fund_comparison_period(request_id, type, fund_codes, manager_codes)
    # performance = get_funds_multi_brinson(request_id, type, fund_codes, start_date, end_date, index_code, industry_standard='zz')
    # df = get_represent_fund_comparison_period(request_id, type, fund_codes, manager_codes)