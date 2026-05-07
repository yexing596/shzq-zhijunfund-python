#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import traceback
import pdb
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger

# 202506 私募基金-收益率同类均值-新版(去掉样本库 pf_sample 策略分类由朝阳永续改为PPW)
# 定时任务：每日运行 (因为私募底层数据确定为周六运行，所以改为每周日7点运行)
# 运行逻辑：
# 1 初次运行，会根据输入表（即各个频率的收益率表）的日期，全量生成对应日期的同类均值
# 2 非初次运行，增量检查输入表
# 2.1 如果有新日期的数据，增量生成对应日期的同类均值
# 2.2 如果无新日期的数据，运行更新程序（即更新最新日期的同类均值数据，如果没有最新日期的数据并且运行日期在新周期的前10天，则更新上一期的数据）

# 输出表
pf_ret_mean_monthly = 'pf_ret_mean_monthly'  # 私募基金月收益-同类均值
pf_ret_mean_quarterly = 'pf_ret_mean_quarterly'  # 私募基金季收益-同类均值
pf_ret_mean_yearly = 'pf_ret_mean_yearly'  # 私募基金年收益-同类均值

# priv_fund 私募数据库
pf_monthly_ret = 'pf_monthly_ret'  # 私募基金月收益
pf_quarterly_ret = 'pf_quarterly_ret'  # 私募基金季收益
pf_yearly_ret = 'pf_yearly_ret'  # 私募基金年收益
pf_type = 'pf_type'  # 基金分类常量表
pf_strategy_type_change = 'pf_strategy_type_change'  # 基金策略分类
pf_vol_type_change = 'pf_vol_type_change'  # 基金波动率分类


def get_type_data(engine):
    # 查询分类常量  type_code, type_name
    df_type = get_type_info(engine)
    logger.info(f'df_type: {len(df_type)}')

    # innercode, fund_type, start_date, end_date
    df_fund_type = get_fund_type_strategy(engine, df_type)
    logger.info(f'[strategy] df_fund_type: {len(df_fund_type)}')
    return df_type, df_fund_type


def shzq_pf_return_mean_monthly():
    logger.info(f'start shzq_pf_return_mean_monthly ---------')
    engine = DbUtil.get_engine('zhijunfund')

    df_monthly_ret = get_ret_by_freq(engine, 'monthly')
    logger.info(f'df_monthly_ret: {len(df_monthly_ret)}')

    if df_monthly_ret.empty:
        logger.info(f'no new data')
        # 更新最新月度的数据
        mean_monthly_update()
        return

    date_lst = df_monthly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_lst = []
    for d in date_lst:
        logger.info(f'month_date: {d}')
        # innercode, date, year, month, monthly_return
        df_monthly_ret_d = df_monthly_ret[df_monthly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_monthly_ret_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1
        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_mean_monthly, engine, if_exists='append', index=False)
        logger.info(f'[category=1] write_db: {len(df)}')
    else:
        logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_lst = []
    for d in date_lst:
        logger.info(f'month_date: {d}')
        # innercode, date, year, month, monthly_return
        df_monthly_ret_d = df_monthly_ret[df_monthly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_monthly_ret_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2
        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_mean_monthly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_mean_monthly finish')


# 查询分类常量
def get_type_info(engine):
    sql = f'''select type_code, type_name 
              from priv_fund.{pf_type} 
              where category in (2, 3)
    '''
    df_type = pd.read_sql(sql, engine)
    df_type = df_type.drop_duplicates()
    # logger.info(f'df_type: {len(df_type)}')
    return df_type


def get_fund_type_strategy(engine, df_type):
    sql = f'''select innercode, type_code_level1, type_code_level2, start_date, end_date 
              from priv_fund.{pf_strategy_type_change} 
    '''
    df_fund_type = pd.read_sql(sql, engine)
    df_fund_type = df_fund_type.drop_duplicates()
    logger.info(f'df_fund_type: {len(df_fund_type)}')

    # fund_type 为一级分类名称
    df_fund_type = pd.merge(df_fund_type, df_type, how='inner', left_on='type_code_level1', right_on='type_code')
    df_fund_type = df_fund_type[['innercode', 'type_name', 'start_date', 'end_date']]
    df_fund_type = df_fund_type.rename(columns={'type_name': 'fund_type'})

    return df_fund_type


def get_fund_type_vol(engine, df_type):
    sql = f'''select innercode, type_code, start_date, end_date 
              from priv_fund.{pf_vol_type_change} 
    '''
    df_fund_type = pd.read_sql(sql, engine)
    df_fund_type = df_fund_type.drop_duplicates()
    logger.info(f'df_fund_type: {len(df_fund_type)}')

    df_fund_type = pd.merge(df_fund_type, df_type, how='inner', on='type_code')
    df_fund_type = df_fund_type[['innercode', 'type_name', 'start_date', 'end_date']]
    df_fund_type = df_fund_type.rename(columns={'type_name': 'fund_type'})
    return df_fund_type


def calc_mean(df_ret, df_fund_type, freq):
    if freq == 'monthly':
        freq_name = 'month'
        return_name = 'monthly_return'
        columns = ['year', freq_name, 'fund_type', return_name]
        group_columns = ['year', freq_name, 'fund_type']
    elif freq == 'quarterly':
        freq_name = 'quarter'
        return_name = 'quarterly_return'
        columns = ['year', freq_name, 'fund_type', return_name]
        group_columns = ['year', freq_name, 'fund_type']
    else:
        return_name = 'yearly_return'
        columns = ['year', 'fund_type', return_name]
        group_columns = ['year', 'fund_type']

    # 基金的均值计算
    df_result = df_ret.join(df_fund_type.set_index('innercode'), on='innercode', how='inner')
    df_result = df_result[columns]
    df_result = df_result.groupby(group_columns)[return_name].mean()
    df_result.name = 'mean_return'
    df_result = df_result.reset_index()

    return df_result


def get_ret_by_freq(engine, freq):
    if freq == 'monthly':
        table_target = f'{pf_ret_mean_monthly}'
        table_source = f'{pf_monthly_ret}'
    elif freq == 'quarterly':
        table_target = f'{pf_ret_mean_quarterly}'
        table_source = f'{pf_quarterly_ret}'
    else:
        table_target = f'{pf_ret_mean_yearly}'
        table_source = f'{pf_yearly_ret}'

    # 查询排名表中最新年份
    sql = f'''select max(year) as max_year from priv_fund.{table_target} '''
    df = pd.read_sql(sql, engine)
    if df.empty:
        mean_max_year = None
    else:
        mean_max_year = df['max_year'].iloc[0]

    # 全量或增量-查询收益表
    if mean_max_year is None:  # 全量计算
        if freq == 'monthly':
            sql = f'''select innercode, date, year, month, monthly_return from priv_fund.{table_source} 
                      where source=3'''
        elif freq == 'quarterly':
            sql = f'''select innercode, date, year, quarter, quarterly_return from priv_fund.{table_source} 
                      where source=3'''
        else:
            sql = f'''select innercode, date, year, yearly_return from priv_fund.{table_source} 
                      where source=3'''

        df_ret = pd.read_sql(sql, engine)
    else:  # 增量计算
        if freq == 'yearly':
            start_date = str(mean_max_year + 1) + '-01-01'
            sql = f'''select innercode, date, year, yearly_return from priv_fund.{table_source} 
                      where date > '{start_date}' and source=3
            '''
            df_ret = pd.read_sql(sql, engine)
        else:
            if freq == 'monthly':
                sql = f'''select max(month) as max_month from priv_fund.{table_target} where year = {mean_max_year} '''
                df = pd.read_sql(sql, engine)
                mean_max_month = df['max_month'].iloc[0]
                logger.info(f'mean_max_year: {mean_max_year}  mean_max_month: {mean_max_month}')
                start_month = mean_max_month + 1 if mean_max_month < 12 else 1
                if start_month < 10:
                    if start_month == 1:
                        start_date = str(mean_max_year + 1) + '-01-01'
                    else:
                        start_date = str(mean_max_year) + '-0' + str(start_month) + '-01'
                else:
                    start_date = str(mean_max_year) + '-' + str(start_month) + '-01'
                logger.info(f'start_date: {start_date}')

                sql = f'''select innercode, date, year, month, monthly_return from priv_fund.{table_source} 
                          where date > '{start_date}' and source=3
                '''
                df_ret = pd.read_sql(sql, engine)
            else:
                sql = f'''select max(quarter) as max_quarter from priv_fund.{table_target} where year = {mean_max_year} 
                '''
                df = pd.read_sql(sql, engine)
                mean_max_quarter = df['max_quarter'].iloc[0]
                logger.info(f'mean_max_year: {mean_max_year}  mean_max_quarter: {mean_max_quarter}')
                start_quarter = mean_max_quarter + 1 if mean_max_quarter < 4 else 1

                if start_quarter == 1:
                    start_date = str(mean_max_year + 1) + '-01-01'
                elif start_quarter == 2:
                    start_date = str(mean_max_year) + '-04-01'
                elif start_quarter == 3:
                    start_date = str(mean_max_year) + '-07-01'
                else:
                    start_date = str(mean_max_year) + '-10-01'
                logger.info(f'start_date: {start_date}')

                sql = f'''select innercode, date, year, quarter, quarterly_return from priv_fund.{table_source} 
                          where date > '{start_date}' and source=3
                '''
                df_ret = pd.read_sql(sql, engine)

    df_ret = df_ret.drop_duplicates()

    return df_ret


def shzq_pf_return_mean_quarterly():
    logger.info(f'start shzq_pf_return_mean_quarterly ---------')
    engine = DbUtil.get_engine('zhijunfund')

    df_quarterly_ret = get_ret_by_freq(engine, 'quarterly')
    logger.info(f'df_quarterly_ret: {len(df_quarterly_ret)}')

    if df_quarterly_ret.empty:
        logger.info(f'no new data')

        # 更新最新季度的数据
        mean_quarterly_update()
        return

    date_lst = df_quarterly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_lst = []
    for d in date_lst:
        logger.info(f'quarter_date: {d}')
        # innercode, date, year, quarter, quarterly_return
        df_quarterly_ret_d = df_quarterly_ret[df_quarterly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_quarterly_ret_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1
        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_mean_quarterly, engine, if_exists='append', index=False)
        logger.info(f'[category=1] write_db: {len(df)}')
    else:
        logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_lst = []
    for d in date_lst:
        logger.info(f'quarter_date: {d}')
        # innercode, date, year, quarter, quarterly_return
        df_quarterly_ret_d = df_quarterly_ret[df_quarterly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_quarterly_ret_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2
        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_mean_quarterly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_mean_quarterly finish')


def shzq_pf_return_mean_yearly():
    logger.info(f'start shzq_pf_return_mean_yearly ---------')
    engine = DbUtil.get_engine('zhijunfund')

    df_yearly_ret = get_ret_by_freq(engine, 'yearly')
    logger.info(f'df_yearly_ret: {len(df_yearly_ret)}')

    if df_yearly_ret.empty:
        logger.info(f'no new data')
        # 更新最新年度的数据
        mean_yearly_update()
        return

    date_lst = df_yearly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_lst = []
    for d in date_lst:
        logger.info(f'year_date: {d}')
        # innercode, date, year, yearly_return
        df_yearly_ret_d = df_yearly_ret[df_yearly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_yearly_ret_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1
        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_mean_yearly, engine, if_exists='append', index=False)
        logger.info(f'[category=1] write_db: {len(df)}')
    else:
        logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_lst = []
    for d in date_lst:
        logger.info(f'year_date: {d}')
        # innercode, date, year, yearly_return
        df_yearly_ret_d = df_yearly_ret[df_yearly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_mean(df_yearly_ret_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2
        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_mean_yearly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_mean_yearly finish')


# 日频更新最新月度的数据
def mean_monthly_update():
    logger.info(f'start mean_monthly_update')

    today_str = str(datetime.date.today())
    logger.info(f'today_str: {today_str}')

    today = pd.to_datetime(today_str)
    end_date_month = today if today.is_month_end else today + pd.offsets.MonthEnd()
    logger.info(f'end_date_month: {end_date_month}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, month, monthly_return 
              from priv_fund.{pf_monthly_ret} 
              where date = '{end_date_month}' and source=3
    '''
    df_monthly_ret = pd.read_sql(sql, engine)
    logger.info(f'df_monthly_ret: {len(df_monthly_ret)}')
    if df_monthly_ret.empty:
        logger.info(f'[end_date_month={end_date_month}] df_monthly_ret empty')

        # 如果today日期在月初前10天的范围，并且当月无数据，则更新前一月的数据
        if not today.is_month_end:
            month_date = pd.date_range(end=today, periods=1, freq='M')  # 前一月
            start = month_date.tolist()[0] + relativedelta(days=1)
            end = month_date.tolist()[0] + relativedelta(days=10)
            if (today >= start) and (today <= end):
                logger.info(f'start update_last_month')
                end_date_month = month_date.tolist()[0]
                today_str = str(end_date_month)[:10]
                logger.info(f'end_date_month: {end_date_month}  today_str: {today_str}')

                sql = f'''select innercode, date, year, month, monthly_return 
                          from priv_fund.{pf_monthly_ret} 
                          where date = '{end_date_month}' and source=3
                '''
                df_monthly_ret = pd.read_sql(sql, engine)
                logger.info(f'[end_date_month={end_date_month}] df_monthly_ret: {len(df_monthly_ret)}')
                if df_monthly_ret.empty:
                    logger.info(f'[end_date_month={end_date_month}] df_monthly_ret empty')
                    return
            else:
                return
        else:
            return

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_monthly_ret, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                month = df_result['month'].iloc[0]
                sql = f''' delete from {pf_ret_mean_monthly} where year={year} and month={month} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/month={month}/category=1] delete finish: {pf_ret_mean_monthly}')

            df_result.to_sql(pf_ret_mean_monthly, engine, if_exists='append', index=False)
            logger.info(f'[category=1] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[vol_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_monthly_ret, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                month = df_result['month'].iloc[0]
                sql = f''' delete from {pf_ret_mean_monthly} where year={year} and month={month} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/month={month}/category=2] delete finish: {pf_ret_mean_monthly}')

            df_result.to_sql(pf_ret_mean_monthly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'mean_monthly_update finish')


# 日频更新最新季度的数据
def mean_quarterly_update():
    logger.info(f'start mean_quarterly_update')

    today_str = str(datetime.date.today())
    logger.info(f'today_str: {today_str}')

    today = pd.to_datetime(today_str)
    end_date_quarter = today if today.is_quarter_end else today + pd.offsets.QuarterEnd(startingMonth=3)
    logger.info(f'end_date_quarter: {end_date_quarter}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, quarter, quarterly_return 
              from priv_fund.{pf_quarterly_ret} 
              where date = '{end_date_quarter}' and source=3
    '''
    df_quarterly_ret = pd.read_sql(sql, engine)
    logger.info(f'df_quarterly_ret: {len(df_quarterly_ret)}')
    if df_quarterly_ret.empty:
        logger.info(f'[end_date_quarter={end_date_quarter}] df_quarterly_ret empty')

        # 如果today日期在季初前10天的范围，并且当季无数据，则更新前一季的数据
        if not today.is_quarter_end:
            quarter_date = pd.date_range(end=today, periods=1, freq='Q')  # 前一季
            start = quarter_date.tolist()[0] + relativedelta(days=1)
            end = quarter_date.tolist()[0] + relativedelta(days=10)
            if (today >= start) and (today <= end):
                logger.info(f'start update_last_quarter')
                # end_date_quarter = today - pd.offsets.QuarterEnd(startingMonth=3)
                end_date_quarter = quarter_date.tolist()[0]
                today_str = str(end_date_quarter)[:10]
                logger.info(f'end_date_quarter: {end_date_quarter}  today_str: {today_str}')

                sql = f'''select innercode, date, year, quarter, quarterly_return 
                          from priv_fund.{pf_quarterly_ret} 
                          where date = '{end_date_quarter}' and source=3
                '''
                df_quarterly_ret = pd.read_sql(sql, engine)
                logger.info(f'[end_date_quarter={end_date_quarter}] df_quarterly_ret: {len(df_quarterly_ret)}')
                if df_quarterly_ret.empty:
                    logger.info(f'[end_date_quarter={end_date_quarter}] df_quarterly_ret empty')
                    return
            else:
                return
        else:
            return

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_quarterly_ret, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                quarter = df_result['quarter'].iloc[0]
                sql = f''' delete from {pf_ret_mean_quarterly} where year={year} and quarter={quarter} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/quarter={quarter}/category=1] delete finish: {pf_ret_mean_quarterly}')

            df_result.to_sql(pf_ret_mean_quarterly, engine, if_exists='append', index=False)
            logger.info(f'[category=1] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[vol_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_quarterly_ret, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                quarter = df_result['quarter'].iloc[0]
                sql = f''' delete from {pf_ret_mean_quarterly} where year={year} and quarter={quarter} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/quarter={quarter}/category=2] delete finish: {pf_ret_mean_quarterly}')

            df_result.to_sql(pf_ret_mean_quarterly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'mean_quarterly_update finish')


# 日频更新最新年度的数据
def mean_yearly_update():
    logger.info(f'start mean_yearly_update')

    today = datetime.date.today()
    year = today.year
    today_str = str(today)
    logger.info(f'year: {year}  today_str: {today_str}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, yearly_return 
              from priv_fund.{pf_yearly_ret} 
              where year = {year} and source=3
    '''
    df_yearly_ret = pd.read_sql(sql, engine)
    logger.info(f'df_yearly_ret: {len(df_yearly_ret)}')
    if df_yearly_ret.empty:
        logger.info(f'[year={year}] df_yearly_ret empty')

        # 如果today日期在年初前10天的范围，并且当年无数据，则更新前一年的数据
        if (today_str >= f'{year}-01-01') and (today_str <= f'{year}-01-10'):
            logger.info(f'start update_last_year')
            year = year - 1
            today_str = f'{year}-12-31'
            logger.info(f'year: {year}  today_str: {today_str}')

            sql = f'''select innercode, date, year, yearly_return 
                      from priv_fund.{pf_yearly_ret} 
                      where year = {year} and source=3
            '''
            df_yearly_ret = pd.read_sql(sql, engine)
            logger.info(f'[year={year}] df_yearly_ret: {len(df_yearly_ret)}')
            if df_yearly_ret.empty:
                logger.info(f'[year={year}] df_yearly_ret empty')
                return
        else:
            return

    # 策略分类的计算 ----------------------------------------------------------
    df_type, df_fund_type = get_type_data(engine)

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_yearly_ret, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                sql = f''' delete from {pf_ret_mean_yearly} where year={year} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/category=1] delete finish: {pf_ret_mean_yearly}')

            df_result.to_sql(pf_ret_mean_yearly, engine, if_exists='append', index=False)
            logger.info(f'[category=1] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=1] no data')

    # 波动率分类的计算 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[vol_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_mean(df_yearly_ret, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                sql = f''' delete from {pf_ret_mean_yearly} where year={year} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/category=2] delete finish: {pf_ret_mean_yearly}')

            df_result.to_sql(pf_ret_mean_yearly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'mean_yearly_update finish')


def shzq_pf_return_mean():
    try:
        shzq_pf_return_mean_monthly()
        shzq_pf_return_mean_quarterly()
        shzq_pf_return_mean_yearly()
    except Exception as e:
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_pf_return_mean()

