#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import math
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil

# 20231204 计算组合策略的季度收益率和年度收益率
# 定时任务：每日运行，判断对应区间最后一个交易日的日收益率是否有值，有则计算（按组合粒度来判断--取消，先按简单判断，一个组合有即认为所有组合都有）
# 范围： 特定账号(user_id)下的组合

# 20240122 增加机构理财账户 1053
# 20240520 SP9-取消用户的限制
# user_id = (979, 1053)  # 979生产 jjpjzhcl账户对应的id


tn_input = 'zhijunfund.client_nv'
tn_output_q = 'SHZQ_FundPortfolio_Return_Q'
tn_output_y = 'SHZQ_FundPortfolio_Return_Y'


# 获取季度截止日
def get_quarter_date():
    today = datetime.date.today()
    # 季度截止日期
    quarter_date = pd.date_range(end=today, periods=1, freq='Q')
    quarter_date = str(quarter_date.tolist()[0])[:10]
    logger.info(f'quarter_date: {quarter_date}')
    return quarter_date


# 获取年度截止日
def get_year_date():
    today = datetime.date.today()
    # 年度截止日期
    year_date = pd.date_range(end=today, periods=1, freq='Y')
    year_date = str(year_date.tolist()[0])[:10]
    logger.info(f'year_date: {year_date}')
    return year_date


# 检查是否满足运行要求: 连续运行7个工作日（删除老数据）
def check_run(type, engine):
    flag = False
    if type == 'year':
        end_date = get_year_date()
        # tn = tn_output_y
    else:
        end_date = get_quarter_date()
        # tn = tn_output_q

    # # 检查对应表中是否已有对应区间的数据
    # sql = f'''select count(*) as cnt from {tn} where EndDate='{end_date}'
    # '''
    # df = pd.read_sql(sql, engine)
    # cnt_output = df.iloc[0]['cnt']
    # logger.info(f'cnt_output: {cnt_output}')

    # 获取运行当天前7个交易日
    today = str(datetime.date.today())
    td_7 = get_trading_day_last_n(today, engine, 7)
    logger.info(f'end_date: {end_date}  td_7: {td_7}')

    # 检查日收益率数据是否存在
    # 最后一个交易日
    trading_day = get_trading_day_last(end_date, engine)
    logger.info(f'last_trading_day: {trading_day}')
    sql = f'''select count(*) as cnt from {tn_input} where end_date = '{trading_day}'
    '''
    df = pd.read_sql(sql, engine)
    cnt_input = df.iloc[0]['cnt']
    logger.info(f'cnt_input: {cnt_input}')

    if end_date > td_7 and cnt_input > 0:
        flag = True

    logger.info(f'run_flag: {flag}')
    return flag, end_date


# 获取指定日期之前的最新一个交易日
def get_trading_day_last(date, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{date}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取指定日期之前的第n个交易日
def get_trading_day_last_n(date, engine, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{date}' 
              order by TradingDate desc limit {n}
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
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
def get_return_daily(engine, start_date, end_date, df_client_target):
    # where user_id in {user_id} and end_date >= '{start_date}' and end_date <= '{end_date}' and daily_return is not null
    sql = f'''select client_id, end_date, daily_return, dividend_reinvest
              from {tn_input}
              where end_date >= '{start_date}' and end_date <= '{end_date}' and daily_return is not null
    '''
    df = pd.read_sql(sql, engine)
    logger.info(f'return_daily：{len(df)}')
    df = df[df['client_id'].isin(df_client_target['client_id'])]
    logger.info(f'[target] return_daily：{len(df)}')
    return df


# 计算区间收益率
def run(engine, start_date, end_date):
    # 组合建仓日期
    df_start_date = get_start_date(engine)
    df_client_target = df_start_date[df_start_date['start_date'] < start_date]  # 满足区间要求的组合
    logger.info(f'df_client_target: {len(df_client_target)}')

    # 20240520 过滤无效用户
    sql = f'''select distinct a.client_id
              from zhijunfund.t_sys_client a
              inner join zhijunfund.t_sys_user b on a.create_user = b.id
              where b.valid_end_time >= NOW()
    '''
    df_client_valid = pd.read_sql(sql, engine)
    logger.info(f'df_client_valid: {len(df_client_valid)}')

    df_client_target = df_client_target[df_client_target['client_id'].isin(df_client_valid['client_id'])]
    logger.info(f'[valid] df_client_target: {len(df_client_target)}')

    # 日收益率
    df_return_daily = get_return_daily(engine, start_date, end_date, df_client_target)

    # 计算
    def calc_return(s):
        s_sum = s.apply(lambda x: math.log(1 + x)).sum()
        r = math.exp(s_sum) - 1
        return r

    df_list = []

    dividend_reinvests = [0, 1]
    for dividend_reinvest in dividend_reinvests:
        df_dret = df_return_daily[df_return_daily['dividend_reinvest'] == dividend_reinvest]
        s = df_dret.groupby('client_id')['daily_return'].apply(calc_return)
        df_return = s.reset_index()
        df_return['IfReinvest'] = dividend_reinvest
        df_list.append(df_return)

    if len(df_list) > 0:
        df_return = pd.concat(df_list, ignore_index=True)
        df_return = df_return.rename(columns={'client_id': 'PortfolioID', 'daily_return': 'Return'})
        df_return['EndDate'] = end_date
    else:
        df_return = None

    return df_return


def write_db(df, end_date, type):
    n = len(df)
    logger.info(f'df_db: {n}')

    if type == 'year':
        tn = tn_output_y
    else:
        tn = tn_output_q

    if n > 0:
        engine = DbUtil.get_engine('jywinnet')
        # 删除老数据
        with engine.connect() as conn:
            sql = f'''delete from {tn} where EndDate='{end_date}'
            '''
            conn.execute(sql)
            logger.info(f'[{tn}] delete_old finish: {end_date}')

        # 插入新数据
        df.to_sql(tn, engine, if_exists='append', index=False)
        logger.info(f'write_db done')
    else:
        logger.info(f'no new_data')


# 季度收益率接口
def calc_portfolio_return_q():
    logger.info(f'calc_portfolio_return_q .........')
    engine = DbUtil.get_engine('jywinnet')

    run_flag, end_date = check_run('quarter', engine)
    if run_flag:
        # 区间起始日期
        month_dict = {1: 1, 2: 4, 3: 7, 4: 10}
        month = month_dict.get(int(end_date[5:7])//3)  # 除以3取整
        start_date = datetime.date(int(end_date[:4]), month, 1).strftime('%Y-%m-%d')
        logger.info(f'start_date: {start_date}')

        # 计算区间收益率
        df_return = run(engine, start_date, end_date)
        if df_return is not None:
            write_db(df_return, end_date, 'quarter')  # 入库

    else:
        logger.info(f'run_skip')


# 年度收益率接口
def calc_portfolio_return_y():
    logger.info(f'calc_portfolio_return_y .........')
    engine = DbUtil.get_engine('jywinnet')

    run_flag, end_date = check_run('year', engine)
    if run_flag:
        # 区间起始日期
        start_date = end_date[:4] + '-01-01'
        logger.info(f'start_date: {start_date}')

        # 计算区间收益率
        df_return = run(engine, start_date, end_date)
        if df_return is not None:
            write_db(df_return, end_date, 'year')  # 入库
    else:
        logger.info(f'run_skip')


if __name__ == '__main__':
    calc_portfolio_return_q()  # 季度
    calc_portfolio_return_y()  # 年度
