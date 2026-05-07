#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    sql = f'''
    select TradingDate 
    from jydb.QT_TradingDayNew 
    where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
    order by TradingDate limit {n}
    '''  # 升序，取最后一个日期
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month < 3:
        report_date = str(year-1) + '-12-31'
        report_date_last = str(year-1) + '-09-30'
    elif month < 6:
        report_date = str(year) + '-03-31'
        report_date_last = str(year-1) + '-12-31'
    elif month < 9:
        report_date = str(year) + '-06-30'
        report_date_last = str(year) + '-03-31'
    else:
        report_date = str(year) + '-09-30'
        report_date_last = str(year) + '-06-30'

    # 运行日期要求：季度结束后的第2个工作日
    date_target = get_trading_day_nth(report_date, 2)  # %Y-%m-%d
    logger.info(f'pf_sample date_target: {date_target}')

    if run_day_str == date_target:
        flag = True

    return flag, run_day_str, report_date, report_date_last


def write_db(df_new, df_update, report_date):
    report_date = report_date + ' 00:00:00'
    table_name = 'pf_sample'
    n = len(df_new)
    logger.info(f'{table_name} df_new: {n}')

    m = len(df_update)
    logger.info(f'{table_name} df_update: {m}')

    if m > 0:
        for i in range(len(df_update)):
            innercode = df_update['innercode'][i]
            # 更新数据
            engine = DbUtil.get_engine('priv_fund')
            sql_del = f'''
                update {table_name} set if_effected = 0, end_date = '{report_date}'
                where innercode = {innercode} and if_effected = 1
                '''
            with engine.connect() as conn:
                conn.execute(sql_del)
        logger.info(f'{table_name} data update done')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('priv_fund')
        df_new.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'{table_name} new_data write done')

    if n == 0 and m == 0:
        logger.info(f'{table_name} no data')


def calculate_funds_nv_miss_rate_new(report_date):
    query = f"""
        SELECT 
        a.innercode
        ,GREATEST(1-WEEK/week_total,0) AS week_miss_rate
        FROM
        (
            SELECT a.* FROM	
                (
                SELECT innercode
                ,MIN(DATE) start_date
                ,MAX(DATE) end_date
                ,COUNT(weekly_return) WEEK 
                ,YEARWEEK(MIN(DATE),1) start_year_week
                ,YEAR(MIN(DATE)) start_year
                ,MONTH(MIN(DATE)) start_month
                -- ,WEEK(MIN(DATE),6) start_week 
                FROM pf_weekly_ret  
                WHERE -- innerCode =65
                date <= '{report_date}'
                GROUP BY innercode
                )a
            left join  zyyx.t_fund_info b
            on a.innercode = b.fund_id
            where b.end_date>'{report_date}' or b.end_date is null
        )a
        INNER JOIN
        (
            SELECT innercode,MIN(DATE) start_date,MAX(DATE) end_date,COUNT(monthly_return) MONTH FROM pf_monthly_ret  
            WHERE -- innerCode =65
            date <= '{report_date}'
            GROUP BY innercode
        )b
        ON a.innercode =b.innercode
        LEFT JOIN
        (
            SELECT 
            YEARWEEK(TradingDate,1) year_week
            ,row_number() OVER ( ORDER BY YEARWEEK(TradingDate,1) DESC) week_total  
            FROM jydb.QT_TradingDayNew
            WHERE TradingDate >= '1990-01-01'
            AND TradingDate <= '{report_date}'
            AND IfTradingDay = 1
            AND SecuMarket = 83
            GROUP BY YEARWEEK(TradingDate,1)

        )c
        ON a.start_year_week=c.year_week 
        LEFT JOIN
        (
              SELECT year_t,month_t,row_number() OVER ( ORDER BY year_t DESC,month_t DESC) month_total  
              FROM
              (  
                 SELECT TradingDate,YEAR(TradingDate) year_t,MONTH(TradingDate) month_t
                 FROM jydb.QT_TradingDayNew
                 WHERE TradingDate >= '1990-01-01'
                 AND TradingDate <= '{report_date}'
                 AND IfTradingDay = 1
                 AND SecuMarket = 83
                 ORDER BY TradingDate 
              )a 
              GROUP BY year_t,month_t
        )d
        ON a.start_year=d.year_t AND a.start_month=d.month_t


    """
    stat = pd.read_sql(query, DbUtil.get_conn('priv_fund'))

    return stat


def priv_funds_sample():
    logger.info(f'pf_sample ------------------------------------------------')

    flag, run_day, report_date, report_date_last = check_date()
    logger.info(f'pf_sample flag: {flag} run_day: {run_day} report_date: {report_date} report_date_last: {report_date_last}')

    engine = DbUtil.get_engine('priv_fund')

    df_old = pd.read_sql(f"""
    select innercode from priv_fund.pf_sample where if_effected = 1
    """, engine)

    df = pd.read_sql(f"""
        SELECT fund_id as innercode
    FROM (select DISTINCT a.fund_id,a.reg_code,a.is_reg from zyyx.t_fund_info a
    join priv_fund.pf_strategy_type_change b
    on a.fund_id = b.innercode
    join (select innercode,min(date) as min_date from priv_fund.pf_weekly_ret group by innercode) c
    on a.fund_id = c.innercode and c.min_date <= DATE_SUB('{report_date}',INTERVAL 1 year)
    join priv_fund.pf_weekly_ret d
    on a.fund_id = d.innercode and ((d.date = (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}') 
    and d.weekly_return is not null) or 
    (d.date = (select max(date) from priv_fund.pf_weekly_ret where date < (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}')) 
    and d.weekly_return is not null))
    join priv_fund.pf_week_miss_rate e
    on a.fund_id = e.innercode and e.week_miss_rate_all < 0.05 and e.end_date = (select max(end_date) from priv_fund.pf_week_miss_rate where end_date <= '{report_date}')
    where a.reg_code is not null and a.fund_status <> '已终止') f1
    WHERE (is_reg = 1
           AND EXISTS (
               SELECT 1
               FROM (select DISTINCT a.fund_id,a.reg_code from zyyx.t_fund_info a
    join priv_fund.pf_strategy_type_change b
    on a.fund_id = b.innercode
    join (select innercode,min(date) as min_date from priv_fund.pf_weekly_ret group by innercode) c
    on a.fund_id = c.innercode and c.min_date <= DATE_SUB('{report_date}',INTERVAL 1 year)
    join priv_fund.pf_weekly_ret d
    on a.fund_id = d.innercode and ((d.date = (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}') 
    and d.weekly_return is not null) or 
    (d.date = (select max(date) from priv_fund.pf_weekly_ret where date < (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}')) 
    and d.weekly_return is not null))    
    join priv_fund.pf_week_miss_rate e
    on a.fund_id = e.innercode and e.week_miss_rate_all < 0.05 and e.end_date = (select max(end_date) from priv_fund.pf_week_miss_rate where end_date <= '{report_date}')
    where a.reg_code is not null and a.fund_status <> '已终止') f2
               WHERE f1.reg_code = f2.reg_code
               GROUP BY reg_code
               HAVING COUNT(fund_id) > 1
           ))
       OR NOT EXISTS (
           SELECT 1
           FROM (select DISTINCT a.fund_id,a.reg_code from zyyx.t_fund_info a
    join priv_fund.pf_strategy_type_change b
    on a.fund_id = b.innercode
    join (select innercode,min(date) as min_date from priv_fund.pf_weekly_ret group by innercode) c
    on a.fund_id = c.innercode and c.min_date <= DATE_SUB('{report_date}',INTERVAL 1 year)
    join priv_fund.pf_weekly_ret d
    on a.fund_id = d.innercode and ((d.date = (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}') 
    and d.weekly_return is not null) or 
    (d.date = (select max(date) from priv_fund.pf_weekly_ret where date < (select max(date) from priv_fund.pf_weekly_ret where date <= '{report_date}')) 
    and d.weekly_return is not null))
    join priv_fund.pf_week_miss_rate e
    on a.fund_id = e.innercode and e.week_miss_rate_all < 0.05 and e.end_date = (select max(end_date) from priv_fund.pf_week_miss_rate where end_date <= '{report_date}')
    where a.reg_code is not null and a.fund_status <> '已终止') f2
           WHERE f1.reg_code = f2.reg_code
           GROUP BY reg_code
           HAVING COUNT(fund_id) > 1
       ) order by fund_id;
    """, engine)

    df_new = df[~df['innercode'].isin(df_old['innercode'])].reset_index(drop=True)
    df_new['if_effected'] = 1
    df_new['start_date'] = report_date + ' 00:00:00'

    max_date_ret = pd.read_sql(f"""
    select max(date) date from priv_fund.pf_weekly_ret where date <= '{report_date}'
    """, engine)['date'].iloc[0]
    second_max_date_ret = pd.read_sql(f"""
    select max(date) date from priv_fund.pf_weekly_ret where date < (select max(date) 
    from priv_fund.pf_weekly_ret where date <= '{report_date}')
    """, engine)['date'].iloc[0]

    logger.info(f'max_date_ret: {max_date_ret} second_max_date_ret: {second_max_date_ret}')

    df1 = pd.read_sql(f"""
        select fund_id as innercode,reg_code,fund_status from zyyx.t_fund_info 
        where fund_id in (select innercode from priv_fund.pf_sample where if_effected = 1);
        """, engine)
    df2 = pd.read_sql(f"""
        select innercode,type_code_level1 from priv_fund.pf_strategy_type_change 
        where if_effected = 1 and innercode in (select innercode from priv_fund.pf_sample where if_effected = 1);
        """, engine)
    df3 = pd.read_sql(f"""
        select innercode,weekly_return as weekly_return_now from priv_fund.pf_weekly_ret 
        where date = '{max_date_ret}' and innercode in (select innercode from priv_fund.pf_sample where if_effected = 1);
        """, engine)
    df4 = pd.read_sql(f"""
        select innercode,weekly_return as weekly_return_last from priv_fund.pf_weekly_ret 
        where date = '{second_max_date_ret}' and innercode in (select innercode from priv_fund.pf_sample where if_effected = 1);
        """, engine)
    df5 = calculate_funds_nv_miss_rate_new(report_date).rename(columns={'week_miss_rate': 'week_miss_rate_now'})
    df6 = calculate_funds_nv_miss_rate_new(report_date_last).rename(columns={'week_miss_rate': 'week_miss_rate_last'})
    df_update = df1.merge(df2, on='innercode', how='left') \
                   .merge(df3, on='innercode', how='left') \
                   .merge(df4, on='innercode', how='left') \
                   .merge(df5, on='innercode', how='left') \
                   .merge(df6, on='innercode', how='left')
    logger.info(f'df_update: {df_update}')

    df_update = df_update[(df_update['reg_code'].isna()) |
                          (df_update['fund_status'] == '已终止') |
                          (df_update['type_code_level1'].isna()) |
                          (df_update['weekly_return_now'].isna() & df_update['weekly_return_last'].isna()) |
                          ((df_update['week_miss_rate_now'] >= 0.1) |
                           ((df_update['week_miss_rate_now'] >= 0.05) & (df_update['week_miss_rate_last'] >= 0.05))
                           )][['innercode']].reset_index(drop=True)

    if flag:
        try:
            write_db(df_new, df_update, report_date)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    priv_funds_sample()
