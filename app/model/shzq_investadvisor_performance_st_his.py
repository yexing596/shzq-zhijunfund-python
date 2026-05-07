#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd
from app.utils import *
from app.common.log import logger

# 历史部分
# 20240109 区间统计: 每个交易日（包括月度截止日）统计一次，历史从2023-12-31日开始
# 基金公司业绩指数，拼接分类为产品属性（不含：其他 101818）
# T+1更新（其中QDII T+2更新， FOF T+3更新）

his_start = '2023-12-31'
his_end = '2024-01-04'
tn_output = 'SHZQ_InvestAdvisor_PerformanceST'  # 输出表

# 数据库Period: 1-近1年、2-近2年、3-近3年、4-近5年、5-近7年、6-近10年
period_year = [1, 2, 3, 5, 7, 10]
period_db = [1, 2, 3, 4, 5, 6]
period_mapping = dict(zip(period_year, period_db))


def get_performance(engine):
    tn = 'SHZQ_InvestAdvisor_Performance'  # 基金公司业绩指数

    sql = f'''select InvestAdvisorCode, EndDate, SpliceClass, GrowthRate
              from {tn} 
              where ComputeType=0 and GrowthRate is not null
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


# 获取交易日数据
def get_trading_day(engine):
    # today = str(datetime.date.today())

    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate>='{his_start}' and TradingDate<='{his_end}'
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]
    logger.info(f'df_day: {len(df_day)}')

    df_day.loc[len(df_day)] = ['2023-12-31']  # 增加历史月度日

    df_day = df_day.drop_duplicates().sort_values(by='TradingDate')
    logger.info(f'df_day: {len(df_day)}')
    return df_day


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

    # for i in range(10):  # 近1~10年
    #     j = i + 1
    #     firstday_dict[j] = str(year - j) + month_day

    return firstday_dict


# 满足区间要求的基金公司和拼接类型
def get_period_target(df_performance, key_fields, start_date, date):
    logger.info(f'get_period_target: {start_date} - {date}')
    df_result = df_performance[(df_performance['EndDate'] >= start_date) & (df_performance['EndDate'] <= date)]
    logger.info(f'df_result: {len(df_result)}')

    date_min = df_result['EndDate'].min()
    df1 = df_result[df_result['EndDate'] == date_min][key_fields].drop_duplicates()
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


# 入库 -------------------------------------------
def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        engine = DbUtil.get_engine('jywinnet')

        # 清空数据表
        sql_del = f'''delete from {tn_output} '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done')

        # 插入新数据
        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 接口 -------------------------------------------------------------------------------
def shzq_investadvisor_performance_st_his():
    logger.info(f'shzq_investadvisor_performance_st_his --------')
    engine = DbUtil.get_engine('jywinnet')

    # InvestAdvisorCode, EndDate, SpliceClass, GrowthRate
    df_performance = get_performance(engine)  # 读取业绩指数

    # InvestAdvisorCode, QualStartDate, QualEndDate
    df_qual = get_company_qual(engine)  # 获取公募牌照数据

    # 循环每个交易日和月度日
    df_day = get_trading_day(engine)
    df_all = []
    for date in df_day['TradingDate'].tolist():
        logger.info(f'date: {date} ----------------------')

        firstday_dict = get_firstday_period_dict(date)
        logger.info(f'firstday_dict: {firstday_dict}')
        for period in period_year:
            start_date = firstday_dict.get(period)

            key_fields = ['InvestAdvisorCode', 'SpliceClass']

            # 要求起始时点到截止时点都有业绩数据，且历史有过牌照的才排名
            df_result = get_period_target(df_performance, key_fields, start_date, date)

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

    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        write_db(df_all)  # 入库
    else:
        logger.info(f'no_data')


if __name__ == '__main__':
    shzq_investadvisor_performance_st_his()
