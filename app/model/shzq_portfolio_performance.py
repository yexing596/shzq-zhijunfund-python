#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import math
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from dateutil.relativedelta import relativedelta


# 20231205 计算组合策略的业绩表现：区间的收益率、最大回撤、夏普比率和波动率
# 定时任务：每日运行 (截止日为交易日)

# 范围： 特定账号(user_id)下的组合
# 20240122 增加机构理财组合策略账户 1053
# 20240520 SP9-取消用户的限制
# user_id = (979, 1053)   # 979：生产 jjpjzhcl账户对应的id

tn_input = 'zhijunfund.client_nv'
tn_output = 'SHZQ_FundPortfolio_Performance'


# 获取上一个交易日
def get_trading_day_last(engine):
    today = datetime.date.today().strftime('%Y-%m-%d')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取指定日期之前的第n个交易日(因为执行日期是凌晨，所以不包括当天)
def get_trading_day_last_n(date, engine, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{date}' 
              order by TradingDate desc limit {n}
    '''

    df = pd.read_sql(sql, engine)
    df['TradingDate'] = df['TradingDate'].astype(str).str[:10]
    result = df['TradingDate'].tolist()

    return result


# 读取建仓日期
def get_start_date(engine):
    tn = 'zhijunfund.client_indicators'
    # where user_id in {user_id}
    sql = f'''select client_id, start_date 
              from {tn}
    '''
    df = pd.read_sql(sql, engine)
    logger.info(f'[start_date] df：{len(df)}')
    df = df.drop_duplicates()
    logger.info(f'[start_date] drop_duplicates：{len(df)}')
    df['start_date'] = df['start_date'].astype(str).str[:10]
    return df


# 获取日收益率数据
def get_return_daily(engine):
    # where user_id in {user_id} and daily_return is not null
    sql = f'''select client_id, end_date, daily_return, dividend_reinvest
              from {tn_input}
              where daily_return is not null
    '''
    df = pd.read_sql(sql, engine)
    df['end_date'] = df['end_date'].astype(str).str[:10]
    # logger.info(f'return_daily：{len(df)}')

    return df


# 获取日收益率数据
def get_return_daily_by_client(engine, client_id, dividend_reinvest):
    sql = f'''select client_id, end_date, daily_return
              from {tn_input}
              where client_id={client_id} and dividend_reinvest={dividend_reinvest} and daily_return is not null
    '''
    df = pd.read_sql(sql, engine)
    df['end_date'] = df['end_date'].astype(str).str[:10]
    logger.info(f'return_daily：{len(df)}')

    return df


# 获取统计区间的开始日期
def get_firstday_period_dict(end_date):
    # key: 1W、1M、3M、6M、1Y、3Y、5Y
    firstday_dict = dict()
    end_date = datetime.datetime.strptime(end_date, '%Y-%m-%d')

    for i in [1, 3, 5]:  # 近N年
        firstday_dict[str(i)+'Y'] = (end_date - relativedelta(years=i) + relativedelta(days=1)).strftime('%Y-%m-%d')
    for i in [1, 3, 6]:  # 近N月
        firstday_dict[str(i)+'M'] = (end_date - relativedelta(months=i) + relativedelta(days=1)).strftime('%Y-%m-%d')
    # 近一周
    firstday_dict['1W'] = (end_date - relativedelta(days=end_date.weekday())).strftime('%Y-%m-%d')

    return firstday_dict


# 计算区间收益率
def calc_return(s_return):
    s_sum = s_return.apply(lambda x: math.log(1 + x)).sum()
    r = math.exp(s_sum) - 1
    return r


# 计算最大回撤
def calc_max_drawdown(s_return):
    s0 = pd.concat([pd.Series(0), s_return], ignore_index=True)
    s_log = s0.apply(lambda x: math.log(1 + x))
    s_cumsum = s_log.cumsum()  # 累加
    running_max = np.maximum.accumulate(s_cumsum)  # 累计最大值
    underwater = s_cumsum - running_max
    underwater = np.exp(underwater) - 1
    mdd = underwater.min()

    return mdd


# 计算波动率（即收益率的标准差）
def calc_volatility(s_return):
    volatility = s_return.std(ddof=1)  # 自由度为1，无偏估计，除以n-1
    return volatility


# 计算夏普比率
def calc_sharpe(s_return, df_dret_bond):
    sharpe = (s_return.mean() - df_dret_bond['Yield'].mean()) / s_return.std(ddof=1)
    return sharpe


# 计算夏普比率-成立以来
def calc_sharpe_from_start(s_return, df_dret_bond):
    bond = df_dret_bond.sort_values(by='end_date', ascending=False).iloc[:len(s_return)]
    sharpe = (s_return.mean() - bond['Yield'].mean()) / s_return.std(ddof=1)
    return sharpe


# 获取一年期国债收益率
def get_bond_return_1y(engine):
    sql = f'''select EndDate as end_date, Yield
              from jydb.Bond_CBYieldCurveOpen 
              where CurveCode=10 and YieldTypeCode=1 and YearsToMaturity=1 
    '''
    df = pd.read_sql(sql, engine)
    df['end_date'] = df['end_date'].astype(str).str[:10]
    logger.info(f'bond_return_1y：{len(df)}')
    return df


# 年化收益率转换为 日收益率
def get_dret_bond(df):
    df['Yield'] = df['Yield'].apply(lambda x: pow(1 + x, 1/250) - 1)
    return df


# 填充: 如果缺失则填充
def fill_data(df_dret_bond_interval, df_dret_interval):
    df = df_dret_interval[['end_date']].drop_duplicates()
    df = df.join(df_dret_bond_interval.set_index('end_date'), on='end_date')\
        .sort_values(by='end_date', ascending=False)
    df = df.fillna(method="ffill")
    return df

    # min_bond = df_dret_bond_interval['end_date'].min()
    # min_client = df_dret_interval['end_date'].min()
    # if min_bond <= min_client:
    #     return df_dret_bond_interval
    # else:
    #     value_fill = df_dret_bond_interval[df_dret_bond_interval['end_date'] == min_bond]['Yield'].iloc[0]
    #     df = df_dret_interval[df_dret_interval['end_date'] < min_bond][['end_date']].drop_duplicates()
    #     df['Yield'] = value_fill
    #     df = pd.concat([df_dret_bond_interval, df], ignore_index=True)
    #     return df


# 获取区间数据
def get_interval_data(df_dret, df_start_date, start, end_date):
    df_dret_interval = df_dret[(df_dret['end_date'] >= start) & (df_dret['end_date'] <= end_date)]  # 区间数据
    logger.info(f'df_dret_interval: {len(df_dret_interval)}')

    df_client_target = df_start_date[df_start_date['start_date'] < start]  # 建仓早于区间的组合
    df_dret_interval = df_dret_interval[df_dret_interval['client_id'].isin(df_client_target['client_id'])]
    logger.info(f'[target_client] df_dret_interval: {len(df_dret_interval)}')
    logger.info(f'days: {len(df_dret_interval["end_date"].drop_duplicates())}')

    return df_dret_interval


# 计算收益风险指标
def calc_indicator(df_dret_interval, df_dret_bond, start, end_date):
    # 收益率
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_return)
    s.name = 'Return'
    df_interval = s.reset_index()  # client_id, Return

    # 最大回撤
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_max_drawdown)
    s.name = 'MaxDrawdown'
    df_mdd = s.to_frame()
    df_interval = df_interval.join(df_mdd, on='client_id')  # client_id, Return, MaxDrawdown

    # 波动率
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_volatility)
    s.name = 'Volatility'
    df_vol = s.to_frame()
    df_interval = df_interval.join(df_vol, on='client_id')  # client_id, Return, MaxDrawdown, Volatility

    # 夏普比率 -------------------------------------------
    df_dret_bond_interval = df_dret_bond[(df_dret_bond['end_date'] >= start) &
                                         (df_dret_bond['end_date'] <= end_date)]  # 区间数据
    logger.info(f'df_dret_bond_interval: {len(df_dret_bond_interval)}')
    df_dret_bond_interval = fill_data(df_dret_bond_interval, df_dret_interval)  # 填充区间缺失的数据
    logger.info(f'[fill] df_dret_bond_interval: {len(df_dret_bond_interval)}')

    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_sharpe, df_dret_bond_interval)
    s.name = 'Sharpe'
    df_sharpe = s.to_frame()
    df_interval = df_interval.join(df_sharpe, on='client_id')  # client_id, Return, MaxDrawdown, Volatility, Sharpe
    logger.info(f'df_interval: {len(df_interval)}')

    return df_interval


# 计算收益风险指标-成立以来
def calc_indicator_from_start(df_dret_interval, df_dret_bond, end_date):
    # 收益率
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_return)
    s.name = 'Return'
    df_interval = s.reset_index()  # client_id, Return

    # 最大回撤
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_max_drawdown)
    s.name = 'MaxDrawdown'
    df_mdd = s.to_frame()
    df_interval = df_interval.join(df_mdd, on='client_id')  # client_id, Return, MaxDrawdown

    # 波动率
    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_volatility)
    s.name = 'Volatility'
    df_vol = s.to_frame()
    df_interval = df_interval.join(df_vol, on='client_id')  # client_id, Return, MaxDrawdown, Volatility

    logger.info(f'days: {len(df_dret_interval["end_date"].drop_duplicates())}')
    # 夏普比率 -------------------------------------------
    df_dret_bond_interval = df_dret_bond[df_dret_bond['end_date'] <= end_date]  # 区间数据
    logger.info(f'df_dret_bond_interval: {len(df_dret_bond_interval)}')
    df_dret_bond_interval = fill_data(df_dret_bond_interval, df_dret_interval)  # 填充区间缺失的数据
    logger.info(f'[fill] df_dret_bond_interval: {len(df_dret_bond_interval)}')

    s = df_dret_interval.groupby('client_id')['daily_return'].apply(calc_sharpe_from_start, df_dret_bond_interval)
    s.name = 'Sharpe'
    df_sharpe = s.to_frame()
    df_interval = df_interval.join(df_sharpe, on='client_id')  # client_id, Return, MaxDrawdown, Volatility, Sharpe
    logger.info(f'df_interval: {len(df_interval)}')

    return df_interval


# 今年以来
def calc_from_year(df_dret, df_start_date, df_dret_bond, end_date):
    start = end_date[:4] + '-01-01'
    logger.info(f'period: from_this_year  start: {start} ---------------')

    df_dret_interval = get_interval_data(df_dret, df_start_date, start, end_date)
    logger.info(f'df_dret_interval: {len(df_dret_interval)}')
    if len(df_dret_interval) == 0:
        return None

    df_interval = calc_indicator(df_dret_interval, df_dret_bond, start, end_date)
    logger.info(f'df_interval: {len(df_interval)}')
    return df_interval


# 成立以来
def calc_from_start(df_dret, df_dret_bond, end_date):
    # 获取各个组合成立以来的收益率
    # df_start_date： client_id, start_date
    # df_dret： client_id, end_date, daily_return

    df_dret_interval = df_dret[df_dret['end_date'] <= end_date]  # 区间数据
    logger.info(f'df_dret_interval: {len(df_dret_interval)}')

    df_interval = calc_indicator_from_start(df_dret_interval, df_dret_bond, end_date)
    logger.info(f'df_interval: {len(df_interval)}')
    return df_interval


# 组合策略的业绩表现-接口
def calc_portfolio_performance():
    logger.info(f'start calc_portfolio_performance')
    engine = DbUtil.get_engine('jywinnet')

    # 因为组合净值每日全量更新，且QDII和FOF延迟披露的原因，该接口每日重跑前7个交易日的数据
    today = str(datetime.date.today())
    end_date_lst = get_trading_day_last_n(today, engine, 7)
    logger.info(f'end_date_lst: {end_date_lst}')

    # 组合建仓日期
    df_start_date = get_start_date(engine)

    # 20240426 当前没有持仓的，不计算
    sql = f'''select distinct client_id
              from zhijunfund.client_holding_summary
              where status='active' 
    '''
    df_active = pd.read_sql(sql, engine)
    logger.info(f'df_active: {len(df_active)}')

    # 20240515 查询组合分红再投方式
    sql = f'''select client_id, dividend_reinvest as dr
              from zhijunfund.t_sys_client
              where dividend_reinvest is not null
    '''
    df_dividend_reinvest = pd.read_sql(sql, engine)
    df_dividend_reinvest = df_dividend_reinvest.drop_duplicates()
    logger.info(f'df_dividend_reinvest: {len(df_dividend_reinvest)}')

    # 20240520 过滤无效用户
    sql = f'''select distinct a.client_id
              from zhijunfund.t_sys_client a
              inner join zhijunfund.t_sys_user b on a.create_user = b.id
              where b.valid_end_time >= NOW()
    '''
    df_client_valid = pd.read_sql(sql, engine)
    logger.info(f'df_client_valid: {len(df_client_valid)}')

    # 该用户下所有组合的日收益率
    df_dret = get_return_daily(engine)
    logger.info(f'df_dret：{len(df_dret)}')
    df_dret = df_dret[df_dret['client_id'].isin(df_active['client_id'])]
    logger.info(f'[active_client] df_dret：{len(df_dret)}')

    df_dret = df_dret[df_dret['client_id'].isin(df_client_valid['client_id'])]
    logger.info(f'[valid_client] df_dret：{len(df_dret)}')

    # 过滤数据：只取对应的分红再投方式
    df_dret = df_dret.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_dret = df_dret[df_dret['dr'] == df_dret['dividend_reinvest']]
    logger.info(f'[target_dividend_reinvest] df_dret: {len(df_dret)}')

    # 夏普比率中的国债收益率
    df_bond_return = get_bond_return_1y(engine)
    df_dret_bond = get_dret_bond(df_bond_return)  # 如果数据不足以覆盖给定区间，使用最早日期对应数据进行填充

    interval_db_dict = {'1W': 2, '1M': 3, '3M': 4, '6M': 5, '1Y': 6, '3Y': 7, '5Y': 8}

    for end_date in end_date_lst:
        # end_date = get_trading_day_last(engine)
        logger.info(f'end_date: {str(end_date)}')

        # 获取区间起始日期
        firstday_dict = get_firstday_period_dict(end_date)
        logger.info(f'firstday_dict: {firstday_dict}')

        df_list = []
        # 统计各区间的指标
        for period, start in firstday_dict.items():
            logger.info(f'period: {period}  start: {start} ---------------')

            df_dret_interval = get_interval_data(df_dret, df_start_date, start, end_date)
            if len(df_dret_interval) == 0:
                continue

            df_interval = calc_indicator(df_dret_interval, df_dret_bond, start, end_date)

            # client_id, Period, Return, MaxDrawdown, Volatility, Sharpe
            df_interval['Period'] = interval_db_dict.get(period)
            df_list.append(df_interval)

        # 今年以来
        logger.info(f'calc_from_year --------------------')
        df_year = calc_from_year(df_dret, df_start_date, df_dret_bond, end_date)
        if df_year is not None:
            df_year['Period'] = 1
            df_list.append(df_year)

        # 成立以来
        logger.info(f'calc_from_start -------------------')
        df_start = calc_from_start(df_dret, df_dret_bond, end_date)
        df_start['Period'] = 0
        df_list.append(df_start)

        # 合并 -------------------------------------------------
        df_result = pd.concat(df_list, ignore_index=True)
        df_result['EndDate'] = end_date
        df_result = df_result.join(df_dividend_reinvest.set_index('client_id'), on='client_id')
        df_result = df_result.rename(columns={'client_id': 'PortfolioID', 'dr': 'IfReinvest'})
        logger.info(f'df_result: {len(df_result)}')

        # 入库
        write_db(df_result)

    logger.info(f'calc_portfolio_performance finish')


def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')

    if n > 0:
        engine = DbUtil.get_engine('jywinnet')
        # 删除旧数据
        end_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {tn_output} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df['Sharpe'] = df['Sharpe'].where(abs(df['Sharpe']) <= 100000, np.Infinity)  # 绝对值大于某值，视为无穷大
        df = df.replace([np.Infinity, np.NINF], [None, None])
        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'write_db done')
    else:
        logger.info(f'no new_data')


def write_db_by_client(df):
    n = len(df)
    logger.info(f'df_db: {n}')

    if n > 0:
        engine = DbUtil.get_engine('jywinnet')
        # 删除旧数据
        end_date = df['EndDate'].iloc[0]
        client_id = df['PortfolioID'].iloc[0]
        sql_del = f'''delete from {tn_output} where PortfolioID={client_id} and EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df = df.replace([np.Infinity, np.NINF], [None, None])
        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'write_db done')
    else:
        logger.info(f'no new_data')


# 计算单个组合策略的业绩表现
def calc_one_portfolio_performance(user_id, client_id, dividend_reinvest, establish_date, end_date):
    logger.info(f'start calc_one_portfolio_performance')
    engine = DbUtil.get_engine('jywinnet')

    end_date = str(end_date)[:10]
    logger.info(f'end_date: {str(end_date)}')

    # 获取区间起始日期
    firstday_dict = get_firstday_period_dict(end_date)
    logger.info(f'firstday_dict: {firstday_dict}')

    # 组合建仓日期
    establish_date = str(establish_date)[:10]

    # 该组合的日收益率
    df_dret = get_return_daily_by_client(engine, client_id, dividend_reinvest)

    # 夏普比率中的国债收益率
    df_bond_return = get_bond_return_1y(engine)
    df_dret_bond = get_dret_bond(df_bond_return)  # 如果数据不足以覆盖给定区间，使用最早日期对应数据进行填充

    interval_db_dict = {'1W': 2, '1M': 3, '3M': 4, '6M': 5, '1Y': 6, '3Y': 7, '5Y': 8}
    df_list = []
    # 统计各区间的指标
    for period, start in firstday_dict.items():
        logger.info(f'period: {period}  start: {start} ---------------')
        if establish_date >= start:
            continue

        df_dret_interval = df_dret[(df_dret['end_date'] >= start) & (df_dret['end_date'] <= end_date)]  # 区间数据
        logger.info(f'df_dret_interval: {len(df_dret_interval)}')
        logger.info(f'days: {len(df_dret_interval["end_date"].drop_duplicates())}')

        if len(df_dret_interval) > 0:
            df_interval = calc_indicator(df_dret_interval, df_dret_bond, start, end_date)
            # client_id, Period, Return, MaxDrawdown, Volatility, Sharpe
            df_interval['Period'] = interval_db_dict.get(period)
            df_list.append(df_interval)

    # 今年以来 ----------------------------------
    start = end_date[:4] + '-01-01'
    logger.info(f'period: from_this_year  start: {start}')
    if establish_date < start:
        df_dret_interval = df_dret[(df_dret['end_date'] >= start) & (df_dret['end_date'] <= end_date)]  # 区间数据
        logger.info(f'df_dret_interval: {len(df_dret_interval)}')
        logger.info(f'days: {len(df_dret_interval["end_date"].drop_duplicates())}')

        if len(df_dret_interval) > 0:
            df_interval = calc_indicator(df_dret_interval, df_dret_bond, start, end_date)
            logger.info(f'df_interval: {len(df_interval)}')
            df_interval['Period'] = 1
            df_list.append(df_interval)

    # 成立以来
    logger.info(f'calc_from_start -------------------')
    df_start = calc_from_start(df_dret, df_dret_bond, end_date)
    df_start['Period'] = 0
    df_list.append(df_start)

    # 合并 -------------------------------------------------
    df_result = pd.concat(df_list, ignore_index=True)
    df_result = df_result.rename(columns={'client_id': 'PortfolioID'})
    df_result['EndDate'] = end_date
    df_result['IfReinvest'] = dividend_reinvest
    logger.info(f'df_result: {len(df_result)}')

    # 入库
    write_db_by_client(df_result)
    logger.info(f'process done')


if __name__ == '__main__':
    calc_portfolio_performance()
