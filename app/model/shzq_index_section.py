#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb

from dateutil.relativedelta import relativedelta
import math
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger

# 20250528 指数专区-算法开发
# 接口： get_index_return_period 指数专区-指数分析-业绩分析-区间收益率
# 接口： get_index_return_rolling 指数专区-指数分析-业绩分析-时序收益率
# 接口： get_index_return_rolling_distribute 指数专区-指数分析-业绩分析-滚动持有收益率分布

# 20250610
# 接口： get_index_stock_erp 指数专区-指数分析-股票特征-股债性价比(ERP)
# 接口： get_index_stock_pepb 指数专区-指数分析-股票特征-估值水平(PE/PB)
# 接口： get_index_stock_turnoverrate 指数专区-指数分析-股票特征-换手率
# 接口： get_index_stock_dividendratio 指数专区-指数分析-股票特征-股息率

# zhijunfund 数据库
index_daily_quote = 'index_daily_quote'
index_interval_return = 'index_interval_return'
index_monthly_ret = 'index_monthly_ret'
index_quarterly_ret = 'index_quarterly_ret'
index_yearly_ret = 'index_yearly_ret'
index_invest_cost_effect = 'index_invest_cost_effect'  # 指数专区-指数分析-股票特征

# jydb
QT_IndexPerformance = 'QT_IndexPerformance'
LC_IndexDerivative = 'LC_IndexDerivative'
Bond_CBYieldCurveOpen = 'Bond_CBYieldCurveOpen'
QT_TradingDayNew = 'QT_TradingDayNew'

# jywinnet
SHZQ_Index_DividendGR = 'SHZQ_Index_DividendGR'
SHZQ_CustomIndex_NV = 'SHZQ_CustomIndex_NV'


# 接口： get_index_return_period 指数专区-指数分析-业绩分析-区间收益率
# 参考自自定义指数接口 get_ci_return_period  [end_date截止日期: 暂时在前端页面隐藏，因为自定义指数区间收益率的数据目前只有最新的]
def get_index_return_period(index_code, benchmark_code, start_date):
    logger.info(f'start get_index_return_period')
    logger.info(f'index_code:{index_code} benchmark_code:{benchmark_code} start_date:{start_date}')
    # logger.info(f'end_date:{end_date}')
    # end_date = pd.to_datetime(end_date)
    start_date = pd.to_datetime(start_date)

    engine = DbUtil.get_engine('zhijunfund')
    td_last = get_trading_day_last(engine, datetime.date.today())

    # index_code, end_date, growth_rate
    df_index_return = get_index_daily_return(engine, index_code, start_date, td_last)
    logger.info(f'df_index_return: {len(df_index_return)}')
    if df_index_return.empty:
        logger.info(f'df_index_return empty: {index_code}')
        return pd.DataFrame()

    nv_start_date = df_index_return['end_date'].iloc[0]
    start = max(start_date, nv_start_date)
    end = df_index_return['end_date'].iloc[-1]
    logger.info(f'start: {start}  end: {end}')

    # 该指数区间收益
    df_index_interval_return = get_index_interval_return_by_date(engine, index_code)
    logger.info(f'df_index_interval_return: {len(df_index_interval_return)}')
    if df_index_interval_return.empty:
        return pd.DataFrame()

    # 该指数最新净值日期
    date = df_index_interval_return['end_date'].iloc[0]
    logger.info(f'date: {date}')

    indicator_columns = ['interval_return_1', 'interval_return_3', 'interval_return_6', 'interval_return_12',
                         'interval_return_36', 'interval_return_60', 'interval_return_84', 'interval_return_120',
                         'interval_return_thisyear', 'interval_return_week']

    df_index_interval_return = df_index_interval_return[indicator_columns]
    df_index_interval_return['index_type'] = '该指数'

    # 基准区间收益
    df_bench_interval_return = get_index_interval_return_by_date(engine, benchmark_code)
    logger.info(f'df_bench_interval_return: {len(df_bench_interval_return)}')
    df_bench_interval_return = df_bench_interval_return[indicator_columns]
    df_bench_interval_return['index_type'] = benchmark_code

    # 合并指数和基准
    df = pd.concat([df_index_interval_return, df_bench_interval_return])

    df = df.reset_index(drop=True)
    df = df.set_index('index_type').T
    df.loc[df['该指数'].isnull(), benchmark_code] = None
    df = df.T.reset_index().drop_duplicates()
    logger.info(f'df: {len(df)}')
    logger.info(f'get_index_return_period finish: {index_code}')

    return df


# 接口：指数专区-指数分析-业绩分析-时序收益率 （参考自定义指数接口 get_ci_return_rolling 根据所选频率往前展示8个时间周期）
# 20250711 展示基日以来的年/季/月的收益率
def get_index_return_rolling(index_code, benchmark_code, end_date, freq):
    # freq: monthly/quarter/year
    logger.info(f'start get_index_return_rolling')
    logger.info(f'index_code:{index_code} benchmark_code:{benchmark_code}')
    logger.info(f'end_date:{end_date} freq:{freq}')

    engine = DbUtil.get_engine('zhijunfund')

    if freq == 'monthly':
        rolling_returns = get_monthly_rolling_returns(engine, index_code, benchmark_code, end_date)
    elif freq == 'quarter':
        rolling_returns = get_quarterly_rolling_returns(engine, index_code, benchmark_code, end_date)
    else:
        rolling_returns = get_yearly_rolling_returns(engine, index_code, benchmark_code, end_date)

    logger.info(f'rolling_returns: {len(rolling_returns)}')
    logger.info(f'get_index_return_rolling finish')
    return rolling_returns


# 指数专区-指数分析-业绩分析-滚动持有收益率分布  参考自：fund_return_risk.get_return_forecast
def get_index_return_rolling_distribute(index_code, start_date, end_date):
    logger.info(f'start get_index_return_rolling_distribute')
    logger.info(f'index_code:{index_code} start_date:{start_date} end_date:{end_date}')
    end_date = pd.to_datetime(end_date)

    asset_return = get_index_historical_return(index_code, start_date, end_date)
    if len(asset_return) < 22:
        return {}
    asset_return = asset_return.iloc[1:]
    logger.info(f'asset_return: {len(asset_return)}')
    bin_lims, holding_return, holding_return_table = get_rolling_return(asset_return)

    holding_return = {'fund_dist': holding_return, 'bin_lims': bin_lims, 'fund_table': holding_return_table}
    logger.info(f'get_index_return_rolling_distribute finish')
    return holding_return


def get_rolling_return(asset_return):
    asset_return = asset_return[['EndDate', 'complex_log_return']]
    # 识别周频数据，并进行相应处理
    start_date = asset_return['EndDate'].iloc[0]
    end_date = asset_return['EndDate'].iloc[-1]
    logger.info(f'start_date:{start_date} end_date:{end_date}')

    tradingdays = get_period_tradingdays(start_date, end_date, if_hk=0)
    logger.info(f'tradingdays: {len(tradingdays)}')

    tradingdays_gap = tradingdays['EndDate'] - tradingdays['EndDate'].shift(1)
    large_gap_benchmark = tradingdays_gap[tradingdays_gap >= pd.Timedelta(days=4)]
    asset_EndDate_gap = asset_return['EndDate'] - asset_return['EndDate'].shift(1)
    large_gap_fund = asset_EndDate_gap[asset_EndDate_gap >= pd.Timedelta(days=4)]
    if len(large_gap_fund) - len(large_gap_benchmark) >= 0.1 * len(tradingdays):
        asset_return = asset_return.resample('W', on='EndDate')[['complex_log_return']].sum()
    else:
        asset_return = asset_return.set_index('EndDate')
    logger.info(f'asset_return: {len(asset_return)}')

    # rolling
    periods_name = ['90_d', '180_d', '360_d', '1080_d']
    periods_time = [66, 126, 252, 756]
    num_bin = 10

    # 处理4个列表 --------------------------------------------------
    max_list = []
    min_list = []
    mean_return = []
    rolling_returns = []
    for i in range(4):
        period_time = periods_time[i]
        rolling_return = np.exp(asset_return.rolling(int(period_time)).sum()) - 1
        rolling_return = rolling_return.dropna().reset_index(drop=True)
        logger.info(f'rolling_return: {len(rolling_return)}')

        if rolling_return.empty:
            max_list.append(np.nan)
            min_list.append(np.nan)
            mean_return.append(np.nan)
            rolling_returns.append(rolling_return)
            continue

        upper_sep = 100 * rolling_return['complex_log_return'].max()
        max_list.append(upper_sep)
        lower_sep = 100 * rolling_return['complex_log_return'].min()
        min_list.append(lower_sep)
        mean_return.append(rolling_return['complex_log_return'].mean())
        rolling_returns.append(rolling_return)

    # 生成返回结果 ----------------------------------------------------------
    holding_return = {}

    # if len([item for item in max_list if not (pd.isnull(item)) == True]) == 0:
    if len([item for item in max_list if pd.notnull(item)]) == 0:
        holding_return_table = pd.DataFrame()  # 前端页面柱状图右侧的数据表格
        holding_return = pd.DataFrame()
        bin_lims = pd.DataFrame()
    else:
        upper = max(max_list)
        lower = min(min_list)
        bin_range = np.int((np.int(np.abs(lower) + np.abs(upper)) + 1) / num_bin) + 1
        bin_lims = np.array([np.int(lower) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
        holding_return_table = pd.DataFrame({'holding_period': periods_name, 'return_mean': mean_return})
        earning_probs = []

        for i in range(4):
            period = periods_name[i]
            rolling_return = rolling_returns[i]
            total = len(rolling_return)
            earning_prob = rolling_return.query("complex_log_return > 0").count().iloc[0] / total
            earning_probs.append(earning_prob)

            holding_return[period] = {}
            if len(rolling_return) > 0:
                fund_probs = []
                for j in range(len(bin_lims) - 1):
                    lower_bound = bin_lims[j]
                    upper_bound = bin_lims[j + 1]
                    cond = f'complex_log_return < {upper_bound / 100} and complex_log_return >= {lower_bound / 100}'
                    count_num = rolling_return.query(cond).count().iloc[0]
                    fund_prob = count_num / total
                    fund_probs.append(fund_prob)
                holding_return[period] = fund_probs

        holding_return_table['earning_probability'] = earning_probs

    return bin_lims, holding_return, holding_return_table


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


# 获取 EndDate, complex_log_return
def get_index_historical_return(index_code, start_date, end_date):

    if str(index_code).startswith('CI9'):  # 自定义指数
        sql = f'''
                select end_date as EndDate, growth_rate
                from jywinnet.{SHZQ_CustomIndex_NV}
                where index_id='{index_code}' and end_date between '{start_date}' and '{end_date}'
                order by end_date
        '''
    else:
        sql = f'''
                select end_date as EndDate, growth_rate
                from {index_daily_quote}
                where index_code='{index_code}' and end_date between '{start_date}' and '{end_date}'
                order by end_date
        '''

    index_return = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    index_return = index_return.drop_duplicates(subset='EndDate')
    logger.info(f'index_return: {len(index_return)}')
    if index_return.empty:
        return pd.DataFrame()

    q = """select min(TradingDate) d from QT_TradingDayNew where TradingDate >= '{s}'""".format(s=start_date)
    start0 = pd.read_sql(q, DbUtil.get_conn('jydb'))
    if start0.empty:
        start = index_return['EndDate'].min()
    else:
        start = start0.iloc[0]['d']
    logger.info(f'start: {start}')

    index_return['complex_log_return'] = np.log(1 + index_return['growth_rate'])
    index_return.loc[index_return['EndDate'] == start, 'complex_log_return'] = 0
    index_return = index_return.dropna(subset=['complex_log_return'])
    index_return = index_return[['EndDate', 'complex_log_return']]
    return index_return


# 获取上一个交易日
def get_trading_day_last(engine, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].iloc[0]

    return result


def get_index_daily_return(engine, index_code, start_date, end_date):
    sql = f'''
        select index_code, end_date, growth_rate
        from {index_daily_quote}
        where index_code='{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date
    '''

    df_daily_return = pd.read_sql(sql, engine)
    df_daily_return['end_date'] = pd.to_datetime(df_daily_return['end_date'])
    return df_daily_return


def get_index_interval_return_by_date(engine, index_code):
    query = f"""
        SELECT secucode, end_date, interval_return_week, interval_return_thisyear, 
            interval_return_1, interval_return_3, interval_return_6, interval_return_12, interval_return_36, 
            interval_return_60, interval_return_84, interval_return_120
        FROM {index_interval_return}
        where secucode = '{index_code}' 
        order by end_date desc 
        limit 1
    """
    data = pd.read_sql(query, engine)
    return data


def get_monthly_rolling_returns(engine, index_code, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    # td_last = get_trading_day_last(engine, datetime.date.today())
    # start_date = (end_date - relativedelta(months=7)).replace(day=1)  # 8个月之前的首日
    # logger.info(f'start_date: {start_date}')
    start_date = pd.to_datetime('1990-01-01')

    # 根据日频收益率计算指数的时序收益率
    # index_code, end_date, growth_rate
    df_index_return = get_index_daily_return(engine, index_code, start_date, end_date)
    logger.info(f'df_index_return: {len(df_index_return)}')
    if df_index_return.empty:
        logger.info(f'df_index_return empty: {index_code}')
        return {}

    df_index_return['year'] = df_index_return['end_date'].dt.year
    df_index_return['month'] = df_index_return['end_date'].dt.month

    df_index_mreturn = df_index_return.groupby(['year', 'month'])['growth_rate'].apply(calc_interval_return)
    df_index_mreturn = df_index_mreturn.reset_index()
    df_index_mreturn = df_index_mreturn.rename(columns={'growth_rate': 'monthly_return'})
    logger.info(f'df_index_mreturn: {len(df_index_mreturn)}')

    start_date = max(start_date, df_index_return['end_date'].min())
    logger.info(f'start_date: {start_date}')
    max_date = df_index_return['end_date'].max()

    bench_mreturn = get_index_mreturn(engine, benchmark_code, start_date, max_date)
    logger.info(f'bench_mreturn: {len(bench_mreturn)}')

    df_mreturn = df_index_mreturn.merge(bench_mreturn, on=['year', 'month'], how='left')
    df_mreturn['date'] = df_mreturn['year'].apply(lambda x: str(int(x))) \
                         + '-' \
                         + df_mreturn['month'].apply(lambda x: str(int(x)))

    df_mreturn = df_mreturn.drop(['year', 'month'], axis=1)
    df_mreturn = df_mreturn.rename(columns={'monthly_return': '阶段涨幅'})
    df_mreturn = df_mreturn.set_index('date')
    rolling_returns = df_mreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())

    return rolling_returns


def get_quarterly_rolling_returns(engine, index_code, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    # if end_date.is_quarter_end:
    #     quarter_dates = pd.date_range(end=end_date, periods=9, freq='Q')
    # else:
    #     quarter_dates = pd.date_range(end=end_date, periods=8, freq='Q')
    # start_date = quarter_dates[0] + relativedelta(days=1)  # 8个季度前的首日
    # logger.info(f'start_date: {start_date}')
    start_date = pd.to_datetime('1990-01-01')

    # 根据日频收益率计算自定义指数的时序收益率
    # index_id, end_date, growth_rate
    df_index_return = get_index_daily_return(engine, index_code, start_date, end_date)
    logger.info(f'df_index_return: {len(df_index_return)}')
    if df_index_return.empty:
        logger.info(f'df_ci_return empty: {index_code}')
        return {}

    df_index_return['year'] = df_index_return['end_date'].dt.year
    df_index_return['quarter'] = df_index_return['end_date'].dt.quarter

    df_index_qreturn = df_index_return.groupby(['year', 'quarter'])['growth_rate'].apply(calc_interval_return)
    df_index_qreturn = df_index_qreturn.reset_index()
    df_index_qreturn = df_index_qreturn.rename(columns={'growth_rate': 'quarterly_return'})
    logger.info(f'df_index_qreturn: {len(df_index_qreturn)}')

    start_date = max(start_date, df_index_return['end_date'].min())
    logger.info(f'start_date: {start_date}')

    bench_qreturn = get_index_qreturn(engine, benchmark_code, start_date, end_date)
    logger.info(f'bench_qreturn: {len(bench_qreturn)}')

    df_qreturn = df_index_qreturn.merge(bench_qreturn, on=['year', 'quarter'], how='left')
    df_qreturn['date'] = df_qreturn['year'].apply(lambda x: str(int(x))) \
                         + '-' \
                         + df_qreturn['quarter'].apply(lambda x: str(int(x)))

    df_qreturn = df_qreturn.drop(['year', 'quarter'], axis=1)
    df_qreturn = df_qreturn.rename(columns={'quarterly_return': '阶段涨幅'})
    df_qreturn = df_qreturn.set_index('date')
    rolling_returns = df_qreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())

    return rolling_returns


def get_yearly_rolling_returns(engine, index_code, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    # if end_date.is_year_end:
    #     year_dates = pd.date_range(end=end_date, periods=9, freq='Y')
    # else:
    #     year_dates = pd.date_range(end=end_date, periods=8, freq='Y')
    # start_date = year_dates[0] + relativedelta(days=1)  # 8个年度前的首日
    # logger.info(f'start_date: {start_date}')
    start_date = pd.to_datetime('1990-01-01')

    # 根据日频收益率计算指数的时序收益率
    # index_id, end_date, growth_rate
    df_index_return = get_index_daily_return(engine, index_code, start_date, end_date)
    logger.info(f'df_index_return: {len(df_index_return)}')
    if df_index_return.empty:
        logger.info(f'df_index_return empty: {index_code}')
        return {}

    df_index_return['year'] = df_index_return['end_date'].dt.year

    df_index_yreturn = df_index_return.groupby('year')['growth_rate'].apply(calc_interval_return)
    df_index_yreturn = df_index_yreturn.reset_index()
    df_index_yreturn = df_index_yreturn.rename(columns={'growth_rate': 'yearly_return'})
    logger.info(f'df_index_yreturn: {len(df_index_yreturn)}')

    start_date = max(start_date, df_index_return['end_date'].min())
    logger.info(f'start_date: {start_date}')

    bench_yreturn = get_index_yreturn(engine, benchmark_code, start_date, end_date)
    logger.info(f'bench_yreturn: {len(bench_yreturn)}')

    df_yreturn = df_index_yreturn.merge(bench_yreturn, on=['year'], how='left')

    df_yreturn['year'] = df_yreturn['year'].astype('str')
    df_yreturn = df_yreturn.rename(columns={'yearly_return': '阶段涨幅'})
    df_yreturn = df_yreturn.set_index('year')
    rolling_returns = df_yreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


# 计算区间收益率
def calc_interval_return(s_return):
    s_sum = s_return.apply(lambda x: math.log(1+x)).sum()
    r = math.exp(s_sum) - 1
    return r


def get_index_mreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, month, monthly_return as '{index_code}'
        from {index_monthly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_mreturn = pd.read_sql(sql, engine)
    return df_mreturn


def get_index_qreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, quarter, quarterly_return as '{index_code}'
        from {index_quarterly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_qreturn = pd.read_sql(sql, engine)
    return df_qreturn


def get_index_yreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, yearly_return as '{index_code}'
        from {index_yearly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_yreturn = pd.read_sql(sql, engine)
    return df_yreturn


# # --------------------------------------------------------------------------------------------------------
# 接口： 指数专区-指数分析-股票特征-股债性价比(ERP)
def get_index_stock_erp(inner_code, end_date, period='all', period2='all'):
    # inner_code 指数内码
    # period: 曲线展示的时段 '12','36','60','120','all'
    # period2: ERP分位数的时段 '12','36','60','120','all'
    logger.info(f'start get_index_stock_erp')
    logger.info(f'inner_code:{inner_code}|end_date:{end_date}|period:{period}|period2:{period2}')

    firstday_dict = get_firstday_period_dict(end_date)
    start_date = firstday_dict.get(period) if period != 'all' else None
    logger.info(f'start_date: {start_date}')

    engine = DbUtil.get_engine('zhijunfund')

    # 20250709 ERP 取值源由表 index_invest_cost_effect 改为 LC_IndexDerivative
    if start_date:
        sql = f'''select end_date, period, ERP_p
                  from {index_invest_cost_effect}
                  where InnerCode={inner_code} and end_date between '{start_date}' and '{end_date}'
                  order by end_date
        '''

        sql_erp = f'''SELECT a.TradingDay as end_date, 1/a.PE_TTM-b.yield as ERP 
        FROM 
        (
          SELECT TradingDay, PE_TTM FROM jydb.{LC_IndexDerivative} 
          WHERE IndexCode = {inner_code} AND TradingDay >='{start_date}' AND TradingDay <='{end_date}'
        ) a 
        LEFT JOIN
        (
          SELECT EndDate, yield FROM jydb.{Bond_CBYieldCurveOpen} 
          WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 
                AND EndDate >='{start_date}' AND EndDate <='{end_date}'
        ) b
        ON a.TradingDay = b.EndDate
        '''

        sql_days = f'''select TradingDate 
              from jydb.{QT_TradingDayNew} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate between '{start_date}' and '{end_date}'
        '''
    else:
        sql = f'''select end_date, period, ERP_p
                  from {index_invest_cost_effect}
                  where InnerCode={inner_code} and end_date <= '{end_date}'
                  order by end_date
        '''

        sql_erp = f'''SELECT a.TradingDay as end_date, 1/a.PE_TTM-b.yield as ERP 
        FROM 
        (
          SELECT TradingDay, PE_TTM FROM jydb.{LC_IndexDerivative} 
          WHERE IndexCode = {inner_code} AND TradingDay <='{end_date}'
        ) a 
        LEFT JOIN
        (
          SELECT EndDate, yield FROM jydb.{Bond_CBYieldCurveOpen} 
          WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 
                AND EndDate <='{end_date}'
        ) b
        ON a.TradingDay = b.EndDate
        '''

        sql_days = f'''select TradingDate 
              from jydb.{QT_TradingDayNew} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{end_date}'
        '''

    df = pd.read_sql(sql, engine)
    logger.info(f'df: {len(df)}')

    # df_erp = df[['end_date', 'ERP']].drop_duplicates()
    df_erp = pd.read_sql(sql_erp, engine).drop_duplicates()
    logger.info(f'df_erp: {len(df_erp)}')
    # 20250715 去除非交易日
    df_days = pd.read_sql(sql_days, engine).drop_duplicates()
    logger.info(f'df_days: {len(df_days)}')
    df_erp = df_erp[df_erp['end_date'].isin(df_days['TradingDate'])]
    logger.info(f'df_erp: {len(df_erp)}')

    df_erp_p = df[df['period'] == period2]
    df_erp_p = df_erp_p[['end_date', 'ERP_p']].drop_duplicates()
    logger.info(f'df_erp_p: {len(df_erp_p)}')

    date_latest = df['end_date'].max()
    logger.info(f'date_latest: {date_latest}')

    df_latest = df[df['end_date'] == date_latest]
    logger.info(f'df_latest: {len(df_latest)}')

    result = {'ERP': df_erp, 'ERP_p': df_erp_p, 'df_latest': df_latest}
    logger.info(f'get_index_stock_erp finish')
    return result


# 接口： 指数专区-指数分析-股票特征-估值水平(PE/PB)
def get_index_stock_pepb(inner_code, category, end_date, period='all', period2='all'):
    # inner_code 指数内码
    # category 估值水平类型：1：PE, 2：PB  (后端约定该参数需为数值型)
    # period: 曲线展示的时段 '12','36','60','120','all'
    # period2: ERP分位数的时段 '12','36','60','120','all'
    logger.info(f'start get_index_stock_pepb')
    category = 'PE' if category == 1 else 'PB'
    logger.info(f'inner_code:{inner_code}|category:{category}|end_date:{end_date}|period:{period}|period2:{period2}')

    firstday_dict = get_firstday_period_dict(end_date)
    start_date = firstday_dict.get(period) if period != 'all' else None
    logger.info(f'start_date: {start_date}')

    engine = DbUtil.get_engine('zhijunfund')

    indicator = 'PE_TTM' if category == 'PE' else 'PB_MRQ'
    logger.info(f'indicator: {indicator}')

    # 20250709 indicator：PE_TTM/PB_MRQ 取值源由表 index_invest_cost_effect 改为 LC_IndexDerivative
    base_sql = f'''select end_date, period, {category}_p
                   from {index_invest_cost_effect}
                   where InnerCode={inner_code}
    '''
    if start_date:
        sql = base_sql + f" and end_date between '{start_date}' and '{end_date}' order by end_date"
    else:
        sql = base_sql + f" and end_date <= '{end_date}' order by end_date"
    df = pd.read_sql(sql, engine)
    logger.info(f'df: {len(df)}')

    # df_indicator = df[['end_date', indicator]].drop_duplicates()
    base_sql = f'''select TradingDay as end_date, {indicator}
                   from jydb.{LC_IndexDerivative}
                   where IndexCode={inner_code}
    '''
    if start_date:
        sql = base_sql + f" and TradingDay between '{start_date}' and '{end_date}' order by TradingDay"
    else:
        sql = base_sql + f" and TradingDay <= '{end_date}' order by TradingDay"
    df_indicator = pd.read_sql(sql, engine).drop_duplicates()
    logger.info(f'df_indicator: {len(df_indicator)}')

    df_indicator_p = df[df['period'] == period2]
    df_indicator_p = df_indicator_p[['end_date', f'{category}_p']].drop_duplicates()
    logger.info(f'df_indicator_p: {len(df_indicator_p)}')

    date_latest = df['end_date'].max()
    logger.info(f'date_latest: {date_latest}')

    df_latest = df[df['end_date'] == date_latest]
    logger.info(f'df_latest: {len(df_latest)}')

    result = {category: df_indicator, f'{category}_p': df_indicator_p, 'df_latest': df_latest}
    logger.info(f'get_index_stock_pepb finish')

    return result


# 接口： 指数专区-指数分析-股票特征-换手率
def get_index_stock_turnoverrate(inner_code, end_date, period):
    # inner_code 指数内码
    # period 时段: '12','36','60','120','all'

    logger.info(f'start get_index_stock_turnoverrate')
    logger.info(f'inner_code:{inner_code}|end_date:{end_date}|period:{period}')

    firstday_dict = get_firstday_period_dict(end_date)
    start_date = firstday_dict.get(period) if period != 'all' else None
    start = pd.to_datetime(str(int(end_date[:4]) - 10) + '-01-01')  # 十年前的元旦日期
    logger.info(f'start_date: {start_date} start:{start}')

    engine = DbUtil.get_engine('zhijunfund')

    # jydb.QT_IndexPerformance.TurnoverRateFreeFloat 换手率_自由流通股本(%)
    #                          TurnoverRateFFRY      近一年换手率_自由流通股本(%)
    #                          TurnoverRateFFYTD 	 今年以来换手率_自由流通股本(%)

    base_sql = f'''select TradingDay, TurnoverRateFreeFloat, TurnoverRateFFRY, TurnoverRateFFYTD
                   from jydb.{QT_IndexPerformance}
                   where IndexCode={inner_code}
    '''
    if start_date:
        start_db = min(start_date, start)
        logger.info(f'start_db:{start_db}')
        sql = base_sql + f" and TradingDay between '{start_db}' and '{end_date}' order by TradingDay"
    else:
        sql = base_sql + f" and TradingDay <= '{end_date}' order by TradingDay"
    df = pd.read_sql(sql, engine)
    logger.info(f'df: {len(df)}')

    cols = ['TradingDay', 'TurnoverRateFreeFloat', 'TurnoverRateFFRY']
    if start_date:
        df_tor = df[df['TradingDay'] >= start_date][cols]
    else:
        df_tor = df[cols]
    logger.info(f'df_tor: {len(df_tor)}')

    # 计算每个自然年的换手率
    df = df[df['TradingDay'] >= start]
    df['year'] = df['TradingDay'].dt.year
    df_tor_year = df.groupby('year')['TurnoverRateFreeFloat'].sum().reset_index()
    logger.info(f'df_tor_year: {len(df_tor_year)}')

    result = {'df': df_tor, 'df_year': df_tor_year}
    logger.info(f'get_index_stock_turnoverrate finish')
    return result


# 接口：指数专区-指数分析-股票特征-股息率
def get_index_stock_dividendratio(inner_code, end_date, period):
    # inner_code 指数内码
    # period 时段: '12','36','60','120','all'
    logger.info(f'start get_index_stock_dividendratio')
    logger.info(f'inner_code:{inner_code}|end_date:{end_date}|period:{period}')

    firstday_dict = get_firstday_period_dict(end_date)
    start_date = firstday_dict.get(period) if period != 'all' else None
    logger.info(f'start_date: {start_date}')

    engine = DbUtil.get_engine('zhijunfund')
    base_sql = f'''select EndDate, DividendRatio, DividendGR
                   from jywinnet.{SHZQ_Index_DividendGR}
                   where IndexInnerCode={inner_code}
    '''
    if start_date:
        sql = base_sql + f" and EndDate between '{start_date}' and '{end_date}' "
    else:
        sql = base_sql + f" and EndDate <= '{end_date}' "
    df = pd.read_sql(sql, engine)
    logger.info(f'df: {len(df)}')

    result = {'df': df}
    logger.info(f'get_index_stock_dividendratio finish')
    return result


def get_firstday_period_dict(end_date):
    end = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    firstday_dict = dict()
    for i in ['12', '36', '60', '120']:
        firstday_dict[i] = end - relativedelta(years=int(int(i)/12)) + relativedelta(days=1)

    return firstday_dict


if __name__ == '__main__':
    index_code = 'CI900000565'  # CI900000565  000300
    benchmark_code = '000300'
    start_date = '2020-01-01'
    end_date = '2025-07-14'
    freq = 'monthly'
    # df = get_index_return_period(index_code, benchmark_code, start_date)
    # df = get_index_return_rolling(index_code, benchmark_code, end_date, freq)
    # df = get_index_return_rolling_distribute(index_code, start_date, end_date)

    inner_code = 1417676
    period = 'all'  # all  36
    period2 = 'all'
    category = 1  # 1：PE, 2：PB
    df = get_index_stock_erp(inner_code, end_date, period, period2)
    # df = get_index_stock_pepb(inner_code, category, end_date, period, period2)
    # df = get_index_stock_turnoverrate(inner_code, end_date, period)
    # df = get_index_stock_dividendratio(inner_code, end_date, period)

    pd.set_option('display.max_columns', None)  # 设置显示最大列数
    # pd.set_option('max_colwidth', None)  # 列长度
    pd.set_option('display.width', None)  # 横向最多显示多少个字符
    logger.info(df)

