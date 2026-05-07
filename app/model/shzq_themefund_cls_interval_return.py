#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230808
@author: lsy
"""
import pandas as pd
import datetime
from dateutil.relativedelta import relativedelta
import traceback
from app.utils import DbUtil
from app.common.log import logger

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 财联社板块-区间收益率
# 执行时间：每日更新截至上一个交易日的数据   定时任务 crontab： 0 8 * * *

# --------------------------------------------------------------------------------------
# mysql结果表
tn_result = 'SHZQ_ThemeFund_CLS_IntervalReturn'


# 获取上一个交易日
def get_last_tradingday(engine):
    run_day = datetime.date.today().strftime('%Y-%m-%d')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate<'{run_day}'
              order by TradingDate desc limit 1
    '''
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取近十年区间的开始日期
def get_firstday_period_dict(end_date):
    end = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    end_next = end + datetime.timedelta(days=1)
    year = end_next.year
    month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()
    for i in [1, 3, 5, 7, 10]:  # 近N年
        firstday_dict[i] = (end - relativedelta(years=i) + relativedelta(days=1)).strftime('%Y-%m-%d')

    # firstday_dict[10] = str(year - 10) + month_day
    # firstday_dict[7] = str(year - 7) + month_day
    # firstday_dict[5] = str(year - 5) + month_day
    # firstday_dict[3] = str(year - 3) + month_day
    # firstday_dict[1] = str(year - 1) + month_day

    month = end_next.month
    # 近6月
    if month > 6:
        firstday_dict['6M'] = str(year) + '-0' + str(month - 6) + month_day[-3:]
    else:
        firstday_dict['6M'] = str(year - 1) + '-' + str(month + 6) + month_day[-3:]
    # 近3月
    if month > 3:
        firstday_dict['3M'] = str(year) + '-0' + str(month - 3) + month_day[-3:]
    else:
        firstday_dict['3M'] = str(year - 1) + '-' + str(month + 9) + month_day[-3:]
    # 近1月
    if month > 1:
        firstday_dict['1M'] = str(year) + ('-0' if month < 11 else '-') + str(month - 1) + month_day[-3:]
    else:
        firstday_dict['1M'] = str(year - 1) + '-' + str(month + 11) + month_day[-3:]
    # 近1周
    firstday_dict['1W'] = (end - datetime.timedelta(days=6)).strftime('%Y-%m-%d')

    return firstday_dict


# 过滤区间不满的基金
def fund_period_filter(df_dret):
    day_max = df_dret['TradingDay'].max()
    day_min = df_dret['TradingDay'].min()
    # day_min = df_dret['TradingDay'].drop_duplicates().nsmallest(2)
    logger.info(f'day_max: {day_max}  day_min: {day_min}')

    theme_max = df_dret[df_dret['TradingDay'] == day_max]['ThemeId']
    theme_min = df_dret[df_dret['TradingDay'] == day_min]['ThemeId']
    # theme_min = df_dret[df_dret['TradingDay'].isin(day_min)]['ThemeId']

    theme_target = list(set(theme_max) & set(theme_min))
    logger.info(f'theme_target: {len(theme_target)}')
    df = df_dret[df_dret['ThemeId'].isin(theme_target)]
    return df


def read_data(engine, end_date, firstday_dict):
    tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表
    tn_plate = 'SHZQ_ThemeFund_Cls_PlateQuote'

    sql = f'''select b.ThemeId, a.Date as TradingDay, a.ChangePx as DailyGrowthRate
              from {tn_plate} a
              left join {tn_basic_info} b on b.PlateCode = a.PlateCode
              where a.Date<='{end_date}' and a.Date>='{firstday_dict.get(10)}'
    '''
    df_dret = pd.read_sql(sql, engine)
    df_dret['TradingDay'] = df_dret['TradingDay'].astype('str')
    logger.info(f'df_dret: {len(df_dret)}')

    # 计算区间收益率
    field_dict = {10: 'Return10Y', 7: 'Return7Y', 5: 'Return5Y', 3: 'Return3Y', 1: 'Return1Y',
                  '6M': 'Return6M', '3M': 'Return3M', '1M': 'Return1M', '1W': 'Return1W'}

    def calc_return(s):
        res = 1
        for r in s:
            if not pd.isna(r):
                res = res * (1 + r)
        res = res - 1
        return res

    df = None
    # for period in field_dict.keys():
    for period in ['1W', '1M', '3M', '6M', 1, 3, 5, 7, 10]:
        logger.info(f'period: {period} --------------')
        df_sub = df_dret[df_dret['TradingDay'] >= firstday_dict.get(period)]
        logger.info(f'df_sub: {len(df_sub)}')

        df_sub = fund_period_filter(df_sub)  # 满足区间条件
        logger.info(f'[period_full] df_sub: {len(df_sub)}')

        df_result = df_sub.groupby('ThemeId')['DailyGrowthRate'].apply(calc_return).reset_index()
        df_result = df_result.rename(columns={'DailyGrowthRate': field_dict.get(period)})
        logger.info(f'df_result: {len(df_result)}')
        if df is None:
            df = df_result
        else:
            df = df.join(df_result.set_index('ThemeId'), on='ThemeId')

    df['EndDate'] = end_date
    logger.info(f'df: {len(df)}')
    logger.info(df.sample(3))

    return df


def write_db(df):
    engine = DbUtil.get_engine('jywinnet')

    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        end_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {tn_result} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(tn_result, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 主方法
def cls_interval_return():
    logger.info(f'cls_interval_return ---------------------------------')

    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    end_date = get_last_tradingday(engine)
    logger.info(f'end_date: {end_date}')

    firstday_dict = get_firstday_period_dict(end_date)
    logger.info(f'firstday_dict: {firstday_dict}')

    try:
        df = read_data(engine, end_date, firstday_dict)
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_interval_return()
