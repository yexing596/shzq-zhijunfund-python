#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb

import pandas as pd
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.common.log import logger

pd.set_option('display.max_rows', None)  # 设置所有行
pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 定时任务部分 (186上耗时大概1分钟)
# 20240109 区间统计: 每个交易日（包括月度截止日）统计一次
# 基金公司业绩指数，拼接分类为产品属性（不含：其他 101818）
# T+1更新（其中QDII T+2更新， FOF T+3更新）

# 20250718 增加SP15需求, 即组装SHZQ_InvestAdvisor_PerformanceST字段到一个新表，供后端使用，字段包括：
# 近N年收益率，近N年排名，综合评级jywinnet.SHZQ_PubCompRating.CompositeRank
SHZQ_InvestAdvisor_PerformanceST_T = 'SHZQ_InvestAdvisor_PerformanceST_T'  # 输出表
SHZQ_PubCompRating = 'SHZQ_PubCompRating'  # 输入表

SHZQ_InvestAdvisor_Performance = 'SHZQ_InvestAdvisor_Performance'  # 输入表：基金公司业绩指数
SHZQ_InvestAdvisor_PerformanceST = 'SHZQ_InvestAdvisor_PerformanceST'  # 输出表

fof_code = 101816
qdii_code = 101817

# 数据库Period: 1-近1年、2-近2年、3-近3年、4-近5年、5-近7年、6-近10年
period_year = [1, 2, 3, 5, 7, 10]
period_db = [1, 2, 3, 4, 5, 6]
period_mapping = dict(zip(period_year, period_db))


def get_performance(engine, performance_start):
    sql = f'''select InvestAdvisorCode, EndDate, SpliceClass, GrowthRate
              from {SHZQ_InvestAdvisor_Performance} 
              where EndDate >= '{performance_start}' and ComputeType=0 and GrowthRate is not null
    '''

    df_performance = pd.read_sql(sql, engine)
    df_performance['EndDate'] = df_performance['EndDate'].astype(str).str[:10]
    logger.info(f'df_performance: {len(df_performance)}')
    return df_performance


# 获取公募牌照数据
def get_company_qual(engine):
    tn = 'jydb.LC_InstiQualCoRe'
    sql = f'''select CompanyCode as InvestAdvisorCode, QualStartDate, QualEndDate
              from {tn}
              where QualCode=4006
    '''

    df_qual = pd.read_sql(sql, engine)
    df_qual = df_qual.drop_duplicates()
    df_qual['QualStartDate'] = df_qual['QualStartDate'].astype(str).str[:10]
    df_qual['QualEndDate'] = df_qual['QualEndDate'].astype(str).str[:10]
    logger.info(f'df_qual: {len(df_qual)}')
    return df_qual


# 获取交易日数据： T-1, T-2, T-3
def get_trading_day(engine, today):

    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}'
              order by TradingDate desc limit 3
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]
    logger.info(f'df_day: {len(df_day)}')

    day_list = df_day['TradingDate'].tolist()
    day_t_1 = day_list[0]
    day_t_2 = day_list[1]
    day_t_3 = day_list[2]

    return day_t_1, day_t_2, day_t_3


# 获取上一个交易日
def get_last_trading_day(engine, date):
    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{date}'
              order by TradingDate desc limit 1
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]

    last_trading_day = df_day['TradingDate'].tolist()[0]
    logger.info(f'[{date}] last_trading_day: {last_trading_day}')
    return last_trading_day


# 判断是否补充月度末非交易日数据
def get_monthly_flag(engine, day_t_1, day_t_2, day_t_3):
    flag = False
    add = None  # 需要补充数据的类别
    m = None  # 月度日
    if day_t_1[:7] == day_t_2[:7] == day_t_3[:7]:  # 月份相同
        # 如果月末位于 T-3日及其前一个交易日之间，则需要补充FOF月末的数据
        m = pd.date_range(end=day_t_3, periods=1, freq='M')
        m = str(m.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_3)
        if day_t_3 > m > last_trading_day:
            flag = True
            add = 'FOF'
    elif day_t_2[:7] == day_t_3[:7]:  # T-2、T-3在前一月、T-1在当月
        m = pd.date_range(end=day_t_1, periods=1, freq='M')
        m = str(m.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_1)
        if day_t_1 > m > last_trading_day:
            flag = True
            add = 'REST'
    elif day_t_2[:7] == day_t_1[:7]:  # T-3在前一月、T-1、T-2在当月
        m = pd.date_range(end=day_t_2, periods=1, freq='M')
        m = str(m.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_2)
        if day_t_2 > m > last_trading_day:
            flag = True
            add = 'QDII'

    return flag, add, m


# 获取近N年区间的开始日期
def get_firstday_period_dict(date):
    end = datetime.datetime.strptime(date, '%Y-%m-%d')
    # end_next = end + datetime.timedelta(days=1)
    # year = end_next.year
    # month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()

    for i in period_year:  # 近N年
        # firstday_dict[i] = str(year - i) + month_day
        firstday_dict[i] = (end - relativedelta(years=i) + relativedelta(days=1)).strftime('%Y-%m-%d')
    return firstday_dict


# 满足区间要求的基金公司和拼接类型
def get_period_target(df_performance, key_fields, performance_date, start_date, date):
    logger.info(f'get_period_target: {start_date} - {date}')
    df_result = df_performance[(df_performance['EndDate'] >= start_date) & (df_performance['EndDate'] <= date)]
    logger.info(f'df_result: {len(df_result)}')

    # 使用全部类型对应的最小日期
    date_min = performance_date[performance_date >= start_date].min()
    # date_min = df_result['EndDate'].min()
    df1 = df_result[df_result['EndDate'] == date_min][key_fields].drop_duplicates()
    if df1.empty:
        return None

    date_max = df_result['EndDate'].max()
    df2 = df_result[df_result['EndDate'] == date_max][key_fields].drop_duplicates()
    df_intersection = pd.merge(df1, df2, how='inner')  # 取交集

    df_result = df_intersection.join(df_result.set_index(key_fields), on=key_fields)
    logger.info(f'[period] df_result: {len(df_result)}')

    return df_result


# 计算增长率 -----------------
def calc_return(s):
    r = 1
    for i in s:
        r = r * (1 + i)
    r = r - 1
    return r


# 计算同类排名 ------------------------------------------------
def calc_rank(df, df_qual, group_name, indicator_name, rank_name):
    df = df[df['InvestAdvisorCode'].isin(df_qual['InvestAdvisorCode'])]

    df['rank'] = df.groupby(group_name)[indicator_name].rank(ascending=False, method='min')
    df['cnt'] = df.groupby(group_name)[indicator_name].transform('count')
    df[rank_name] = df.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)

    # 四分位排名 QuantileRank 1-低、2-较低、3-较高、4-高
    s_quantile = df.groupby(group_name)[indicator_name].quantile([0.25,0.5,0.75])

    def get_quantile(s, s_quantile):
        c = s['SpliceClass']
        v = s['GrowthRate']
        if v >= s_quantile[c, 0.75]:
            r = 4
        elif v >= s_quantile[c, 0.5]:
            r = 3
        elif v >= s_quantile[c, 0.25]:
            r = 2
        else:
            r = 1
        return r

    df['QuantileRank'] = df.apply(get_quantile, args=(s_quantile,), axis=1)
    df = df[['InvestAdvisorCode', group_name, rank_name, 'QuantileRank']]

    return df


# 主处理流程 ------------------------------------------------
def process(df_performance, df_qual, performance_date, date):
    logger.info(f'date: {date} ----------------------')

    firstday_dict = get_firstday_period_dict(date)
    logger.info(f'firstday_dict: {firstday_dict}')

    df_all = []
    for period in period_year:
        start_date = firstday_dict.get(period)

        key_fields = ['InvestAdvisorCode', 'SpliceClass']

        # 要求起始时点到截止时点都有业绩数据，且历史有过牌照的才排名
        df_result = get_period_target(df_performance, key_fields, performance_date, start_date, date)
        if df_result is None:
            logger.info(f'[period={period}] no_data')
            continue

        df_result = df_result.groupby(key_fields)['GrowthRate'].apply(calc_return)
        df_result = df_result.reset_index()
        df_result['EndDate'] = date
        df_result['ComputeType'] = 0
        df_result['Period'] = period_mapping.get(period)

        df_result['GrowthRateMean'] = df_result.groupby('SpliceClass')['GrowthRate'].transform('mean')

        # 历史有过牌照的公司： 起始日期<=数据截止日期
        df_qual_sub = df_qual[df_qual['QualStartDate'] <= date]

        # 计算同类排名、四分位排名
        df_rank = calc_rank(df_result, df_qual_sub, 'SpliceClass', 'GrowthRate', 'GrowthRateRank')

        df_result = df_result.join(df_rank.set_index(key_fields), on=key_fields)
        db_fields = ['InvestAdvisorCode', 'SpliceClass', 'EndDate', 'ComputeType', 'Period',
                     'GrowthRate', 'GrowthRateMean', 'GrowthRateRank', 'QuantileRank']
        df_result = df_result[db_fields]
        logger.info(f'df_result: {len(df_result)}')

        if len(df_result) > 0:
            df_all.append(df_result)

    return df_all


# 入库
def write_db_fof(df, end_date):
    logger.info(f'write_db_fof ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    with engine.connect() as conn:
        sql = f'delete from {SHZQ_InvestAdvisor_PerformanceST} where EndDate="{end_date}" and SpliceClass={fof_code} '
        conn.execute(sql)
        logger.info(f'delete_old_finish')

    df.to_sql(SHZQ_InvestAdvisor_PerformanceST, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish: {len(df)}')


def write_db_qdii(df, end_date):
    logger.info(f'write_db_qdii ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    with engine.connect() as conn:
        sql = f'delete from {SHZQ_InvestAdvisor_PerformanceST} where EndDate="{end_date}" and SpliceClass={qdii_code} '
        conn.execute(sql)
        logger.info(f'delete_old_finish')

    df.to_sql(SHZQ_InvestAdvisor_PerformanceST, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish: {len(df)}')


def write_db(df, end_date):
    logger.info(f'write_db ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    with engine.connect() as conn:
        sql = f'delete from {SHZQ_InvestAdvisor_PerformanceST} where EndDate="{end_date}" '
        conn.execute(sql)
        logger.info(f'delete_old_finish')

    df.to_sql(SHZQ_InvestAdvisor_PerformanceST, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish: {len(df)}')


# 20250718 插入新表
def write_db_st_t(df):
    # df：'InvestAdvisorCode', 'SpliceClass', 'EndDate', 'ComputeType', 'Period',
    # 'GrowthRate', 'GrowthRateMean', 'GrowthRateRank', 'QuantileRank'
    logger.info(f'write_db_st_t ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    if len(df) > 0:
        # period 行转列
        df = df.pivot_table(
            index=['InvestAdvisorCode', 'SpliceClass', 'EndDate', 'ComputeType'],  # 保留的非转换字段
            columns='Period',  # 要转置的字段
            values=['GrowthRate', 'GrowthRateRank'],  # 需要展开的数值列
            aggfunc='first'  # 处理重复值取首次出现
        ).reset_index()

        # logger.info(df.head())
        # pdb.set_trace()

        # 扁平化多级列名
        # map_dict = {'1': 12, '2': 24, '3': 36, '4': 60, '5': 84, '6': 120}
        map_dict = {1: 12, 2: 24, 3: 36, 4: 60, 5: 84, 6: 120}
        df.columns = [f"{col[0]}_{map_dict.get(col[1])}" if col[1] else col[0] for col in df.columns]

        # 增加字段：综合评级 CompositeRank
        sql = f'''select InvestAdvisorCode, EndDate, CompositeRank
                  from {SHZQ_PubCompRating} where IfEffected=1
        '''
        df_cr = pd.read_sql(sql, engine)
        df_max = df_cr.groupby('InvestAdvisorCode')['EndDate'].max().reset_index()
        df_cr = df_max.join(df_cr.set_index(['InvestAdvisorCode', 'EndDate']), on=['InvestAdvisorCode', 'EndDate'])
        logger.info(f'df_cr: {len(df_cr)}')

        df = df.join(df_cr[['InvestAdvisorCode', 'CompositeRank']].set_index('InvestAdvisorCode'), on='InvestAdvisorCode')
        logger.info(f'df_db: {len(df)}')

        # 只保留最新日期的，所以先删除
        with engine.connect() as conn:
            sql = f'delete from {SHZQ_InvestAdvisor_PerformanceST_T}'
            conn.execute(sql)
            logger.info(f'delete_old_finish')

        # logger.info(df.head())
        df.to_sql(SHZQ_InvestAdvisor_PerformanceST_T, engine, if_exists='append', index=False)
    logger.info(f'write_db_st_t finish')


# 处理 FOF: T+3更新
def process_fof(df_performance, df_qual, performance_date, date):
    logger.info(f'process_fof ------------------------------------------')
    df_sub = df_performance[df_performance['SpliceClass'] == fof_code]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, df_qual, performance_date, date)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        write_db_fof(df_all, date)
        logger.info(f'process_fof finish')
        return df_all
    else:
        logger.info(f'no_data')
        return None


# 处理 QDII: T+2更新
def process_qdii(df_performance, df_qual, performance_date, date):
    logger.info(f'process_qdii ----------------------------------------')
    df_sub = df_performance[df_performance['SpliceClass'] == qdii_code]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, df_qual, performance_date, date)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        write_db_qdii(df_all, date)
        logger.info(f'process_qdii finish')
        return df_all
    else:
        logger.info(f'no_data')
        return None


# 处理 除FOF、QDII之外的产品属性
def process_rest(df_performance, df_qual, performance_date, date):
    logger.info(f'process_rest ------------------------------------------')
    df_sub = df_performance[~df_performance['SpliceClass'].isin([qdii_code, fof_code])]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, df_qual, performance_date, date)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        write_db(df_all, date)
        logger.info(f'process_rest finish')
        return df_all
    else:
        logger.info(f'no_data')
        return None


# 接口 ---------------------------------------------------
def shzq_investadvisor_performance_st():
    logger.info(f'shzq_investadvisor_performance_st --------')
    engine = DbUtil.get_engine('jywinnet')

    today = str(datetime.date.today())
    # today = '2024-01-06'  # debug

    day_t_1, day_t_2, day_t_3 = get_trading_day(engine, today)
    logger.info(f't-1: {day_t_1}')
    logger.info(f't-2: {day_t_2}')
    logger.info(f't-3: {day_t_3}')

    flag, add, m = get_monthly_flag(engine, day_t_1, day_t_2, day_t_3)
    logger.info(f'flag: {flag}  add: {add}  m: {m}')

    # 获取：读取业绩指数的起始日期
    firstday_dict_3 = get_firstday_period_dict(day_t_3)
    performance_start = firstday_dict_3.get(10)
    logger.info(f'performance_start: {performance_start}')

    # InvestAdvisorCode, EndDate, SpliceClass, GrowthRate
    df_performance = get_performance(engine, performance_start)  # 读取业绩指数
    performance_date= df_performance['EndDate'].drop_duplicates()

    # InvestAdvisorCode, QualStartDate, QualEndDate
    df_qual = get_company_qual(engine)  # 获取公募牌照数据

    # 处理 FOF --------------------------------------------
    if flag and add == 'FOF':
        process_fof(df_performance, df_qual, performance_date, m)
    df1 = process_fof(df_performance, df_qual, performance_date, day_t_3)

    # 处理 QDII --------------------------------------------
    if flag and add == 'QDII':
        process_qdii(df_performance, df_qual, performance_date, m)
    df2 = process_qdii(df_performance, df_qual, performance_date, day_t_2)

    # 处理剩下的产品属性 --------------------------------------
    if flag and add == 'REST':
        process_rest(df_performance, df_qual, performance_date, m)
    df3 = process_rest(df_performance, df_qual, performance_date, day_t_1)

    # 20250718 行转列存储 ---------------------------------
    if df1 is not None or df2 is not None or df3 is not None:
        df = pd.concat([df1, df2, df3], ignore_index=True)
        logger.info(f'df: {len(df)}')
        write_db_st_t(df)

    logger.info(f'shzq_investadvisor_performance_st finish')


if __name__ == '__main__':
    shzq_investadvisor_performance_st()

