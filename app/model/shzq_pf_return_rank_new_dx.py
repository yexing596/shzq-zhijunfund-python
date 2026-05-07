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

# 20250812 代销库以评价库为样本来计算同类排名-临时一次性补充历史数据
innercode_start = 100000000  # 代销基金innercode从100000000开始

# 输出表
pf_ret_rank_monthly = 'pf_ret_rank_monthly_dx'  # 私募基金月收益-同类排名
pf_ret_rank_quarterly = 'pf_ret_rank_quarterly_dx'  # 私募基金季收益-同类排名
pf_ret_rank_yearly = 'pf_ret_rank_yearly_dx'  # 私募基金年收益-同类排名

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


def shzq_pf_return_rank_monthly():
    logger.info(f'start shzq_pf_return_rank_monthly -----------')
    engine = DbUtil.get_engine('zhijunfund')

    df_monthly_ret = get_ret_by_freq(engine, 'monthly')
    logger.info(f'df_monthly_ret: {len(df_monthly_ret)}')

    if df_monthly_ret.empty:
        logger.info(f'no new data')
        # 更新最新月度的数据
        rank_monthly_update()
        return

    date_lst = df_monthly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    df_type, df_fund_type = get_type_data(engine)
    # 策略分类的计算：私排网 ----------------------------------------------------
    df_lst = []
    for d in date_lst:
        logger.info(f'month_date: {d}')
        # innercode, date, year, month, monthly_return, source
        df_monthly_ret_d = df_monthly_ret[df_monthly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_sample_d = df_monthly_ret_d[df_monthly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_monthly_ret_d, df_sample_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_rank_monthly, engine, if_exists='append', index=False)
        logger.info(f'[category=1] write_db: {len(df)}')
    else:
        logger.info(f'[category=1] no data')

    # 波动率分类的计算: 私排网 ----------------------------------------------------------
    df_fund_type = get_fund_type_vol(engine, df_type)
    logger.info(f'[vol] df_fund_type: {len(df_fund_type)}')

    df_lst = []
    for d in date_lst:
        logger.info(f'month_date: {d}')
        # innercode, date, year, month, monthly_return, source
        df_monthly_ret_d = df_monthly_ret[df_monthly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_sample_d = df_monthly_ret_d[df_monthly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_monthly_ret_d, df_sample_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_rank_monthly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_rank_monthly finish')


# 查询分类常量
def get_type_info(engine):
    # 分类类型：1朝阳永续策略分类 2波动率分类 3私排网策略分类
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


def calc_rank(df_ret, df_sample, df_fund_type, freq):
    if freq == 'monthly':
        freq_name = 'month'
        return_name = 'monthly_return'
        columns = ['innercode', 'year', freq_name, 'fund_type', return_name]
    elif freq == 'quarterly':
        freq_name = 'quarter'
        return_name = 'quarterly_return'
        columns = ['innercode', 'year', freq_name, 'fund_type', return_name]
    else:
        return_name = 'yearly_return'
        columns = ['innercode', 'year', 'fund_type', return_name]

    # 样本基金的排名计算
    df_result_1 = df_sample.join(df_fund_type.set_index('innercode'), on='innercode', how='inner')
    df_result_1 = df_result_1[columns]
    df_result_1['rank_num'] = df_result_1.groupby('fund_type')[return_name].rank(ascending=False, method='min')
    df_result_1['rank_all_num'] = df_result_1.groupby('fund_type')[return_name].transform('count')
    logger.info(f'df_sample: {len(df_result_1)}')

    # 样本外基金（代销库基金）的排名计算
    df_ret_other = df_ret[df_ret['source'] == 2]
    if df_ret_other.empty:
        logger.info(f'df_ret_other empty')
        df_result_2 = None
    else:
        df_result_2 = df_ret_other.join(df_fund_type.set_index('innercode'), on='innercode', how='inner')
        df_result_2 = df_result_2[columns]
        logger.info(f'df_ret_other: {len(df_result_2)}')
        df_result_2 = df_result_2[df_result_2['fund_type'].isin(df_result_1['fund_type'])]
        logger.info(f'[type_filter] df_ret_other: {len(df_result_2)}')

        if df_result_2.empty:
            df_result_2 = None
        else:
            df_result_2['rank_num'] = df_result_2 \
                .apply(lambda x: None if pd.isna(x[return_name]) else len(
                df_result_1[(df_result_1['fund_type'] == x['fund_type']) &
                            (df_result_1[return_name] > x[return_name])]) + 1, axis=1)
            df_result_2['rank_all_num'] = df_result_2['fund_type'] \
                .apply(lambda x: df_result_1[df_result_1['fund_type'] == x]['rank_all_num'].iloc[0])
            # 如果排名低于样本中最小排名，按样本最小排名处理
            df_result_2['rank_num'] = np.where(df_result_2['rank_num'] > df_result_2['rank_all_num'],
                                               df_result_2['rank_all_num'], df_result_2['rank_num'])

    df_result = df_result_1.append(df_result_2)
    df_result = df_result[columns + ['rank_num', 'rank_all_num']]
    del df_result[return_name]
    return df_result


def get_ret_by_freq(engine, freq):
    if freq == 'monthly':
        table_target = f'{pf_ret_rank_monthly}'
        table_source = f'{pf_monthly_ret}'
    elif freq == 'quarterly':
        table_target = f'{pf_ret_rank_quarterly}'
        table_source = f'{pf_quarterly_ret}'
    else:
        table_target = f'{pf_ret_rank_yearly}'
        table_source = f'{pf_yearly_ret}'

    # 查询排名表中最新年份
    sql = f'''select max(year) as max_year from priv_fund.{table_target} '''
    df = pd.read_sql(sql, engine)
    if df.empty:
        rank_max_year = None
    else:
        rank_max_year = df['max_year'].iloc[0]

    # 全量或增量-查询收益表
    if rank_max_year is None:  # 全量计算
        # 20250626 source 来源 1:朝阳永续 2:代销 3:私募排排网
        if freq == 'monthly':
            sql = f'''select innercode, date, year, month, monthly_return, source from priv_fund.{table_source} 
                      where source in (2, 3)'''
        elif freq == 'quarterly':
            sql = f'''select innercode, date, year, quarter, quarterly_return, source from priv_fund.{table_source} 
                      where source in (2, 3)'''
        else:
            sql = f'''select innercode, date, year, yearly_return, source from priv_fund.{table_source} 
                      where source in (2, 3)'''

        df_ret = pd.read_sql(sql, engine)
    else:  # 增量计算
        if freq == 'yearly':
            start_date = str(rank_max_year + 1) + '-01-01'
            sql = f'''select innercode, date, year, yearly_return, source from priv_fund.{table_source} 
                      where date > '{start_date}' and source in (2, 3)
            '''
            df_ret = pd.read_sql(sql, engine)
        else:
            if freq == 'monthly':
                sql = f'''select max(month) as max_month from priv_fund.{table_target} where year = {rank_max_year} '''
                df = pd.read_sql(sql, engine)
                rank_max_month = df['max_month'].iloc[0]
                logger.info(f'rank_max_year: {rank_max_year}  rank_max_month: {rank_max_month}')
                start_month = rank_max_month + 1 if rank_max_month < 12 else 1
                if start_month < 10:
                    if start_month == 1:
                        start_date = str(rank_max_year + 1) + '-01-01'
                    else:
                        start_date = str(rank_max_year) + '-0' + str(start_month) + '-01'
                else:
                    start_date = str(rank_max_year) + '-' + str(start_month) + '-01'
                logger.info(f'start_date: {start_date}')

                sql = f'''select innercode, date, year, month, monthly_return, source from priv_fund.{table_source} 
                          where date > '{start_date}' and source in (2, 3)
                '''
                df_ret = pd.read_sql(sql, engine)
            else:
                sql = f'''select max(quarter) as max_quarter from priv_fund.{table_target} where year = {rank_max_year} 
                '''
                df = pd.read_sql(sql, engine)
                rank_max_quarter = df['max_quarter'].iloc[0]
                logger.info(f'rank_max_year: {rank_max_year}  rank_max_quarter: {rank_max_quarter}')
                start_quarter = rank_max_quarter + 1 if rank_max_quarter < 4 else 1

                if start_quarter == 1:
                    start_date = str(rank_max_year + 1) + '-01-01'
                elif start_quarter == 2:
                    start_date = str(rank_max_year) + '-04-01'
                elif start_quarter == 3:
                    start_date = str(rank_max_year) + '-07-01'
                else:
                    start_date = str(rank_max_year) + '-10-01'
                logger.info(f'start_date: {start_date}')

                sql = f'''select innercode, date, year, quarter, quarterly_return, source from priv_fund.{table_source} 
                          where date > '{start_date}' and source in (2, 3)
                '''
                df_ret = pd.read_sql(sql, engine)

    df_ret = df_ret.drop_duplicates()

    return df_ret


def shzq_pf_return_rank_quarterly():
    logger.info(f'start shzq_pf_return_rank_quarterly -----------')
    engine = DbUtil.get_engine('zhijunfund')

    df_quarterly_ret = get_ret_by_freq(engine, 'quarterly')
    logger.info(f'df_quarterly_ret: {len(df_quarterly_ret)}')

    if df_quarterly_ret.empty:
        logger.info(f'no new data')

        # 更新最新季度的数据
        rank_quarterly_update()
        return

    date_lst = df_quarterly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    df_type, df_fund_type = get_type_data(engine)
    # 策略分类的计算 ----------------------------------------------------------
    df_lst = []
    for d in date_lst:
        logger.info(f'quarter_date: {d}')
        # innercode, date, year, quarter, quarterly_return, source
        df_quarterly_ret_d = df_quarterly_ret[df_quarterly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_sample_d = df_quarterly_ret_d[df_quarterly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_quarterly_ret_d, df_sample_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_rank_quarterly, engine, if_exists='append', index=False)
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

        df_sample_d = df_quarterly_ret_d[df_quarterly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_quarterly_ret_d, df_sample_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_rank_quarterly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_rank_quarterly finish')


def shzq_pf_return_rank_yearly():
    logger.info(f'start shzq_pf_return_rank_yearly -----------')
    engine = DbUtil.get_engine('zhijunfund')

    df_yearly_ret = get_ret_by_freq(engine, 'yearly')
    logger.info(f'df_yearly_ret: {len(df_yearly_ret)}')

    if df_yearly_ret.empty:
        logger.info(f'no new data')
        # 更新最新年度的数据
        rank_yearly_update()
        return

    date_lst = df_yearly_ret['date'].drop_duplicates().sort_values().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    df_type, df_fund_type = get_type_data(engine)
    # 策略分类的计算 ----------------------------------------------------------
    df_lst = []
    for d in date_lst:
        logger.info(f'year_date: {d}')
        # innercode, date, year, yearly_return, source
        df_yearly_ret_d = df_yearly_ret[df_yearly_ret['date'] == d]
        df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= d) &
                                      (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > d))]
        if df_fund_type_d.empty:
            logger.info(f'df_fund_type_d empty')
            continue

        df_sample_d = df_yearly_ret_d[df_yearly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_yearly_ret_d, df_sample_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 1

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(pf_ret_rank_yearly, engine, if_exists='append', index=False)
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

        df_sample_d = df_yearly_ret_d[df_yearly_ret_d['source'] == 3]
        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            continue

        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]
        df_result = calc_rank(df_yearly_ret_d, df_sample_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')
        df_lst.append(df_result)

    # 策略分类入库
    if len(df_lst) > 0:
        df = pd.concat(df_lst, ignore_index=True)
        df['category'] = 2

        logger.info(f'df: {len(df)}')
        df = df[(df['innercode'] >= innercode_start) & (df['innercode'] < innercode_start+10000)]
        logger.info(f'[dx] df: {len(df)}')

        engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
        df.to_sql(pf_ret_rank_yearly, engine, if_exists='append', index=False)
        logger.info(f'[category=2] write_db: {len(df)}')
    else:
        logger.info(f'[category=2] no data')

    logger.info(f'shzq_pf_return_rank_yearly finish')


# 日频更新最新月度的数据
def rank_monthly_update():
    logger.info(f'start rank_monthly_update')

    today_str = str(datetime.date.today())
    logger.info(f'today_str: {today_str}')

    today = pd.to_datetime(today_str)
    end_date_month = today if today.is_month_end else today + pd.offsets.MonthEnd()
    logger.info(f'end_date_month: {end_date_month}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, month, monthly_return, source 
              from priv_fund.{pf_monthly_ret} 
              where date = '{end_date_month}' and source in (2, 3)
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

                sql = f'''select innercode, date, year, month, monthly_return, source 
                          from priv_fund.{pf_monthly_ret} 
                          where date = '{end_date_month}' and source in (2, 3)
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

    df_type, df_fund_type = get_type_data(engine)
    df_sample_d = df_monthly_ret[df_monthly_ret['source'] == 3]

    # 策略分类的计算 ----------------------------------------------------------
    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        if df_sample_d.empty:
            logger.info(f'df_sample_d empty')
            return

        df_result = calc_rank(df_monthly_ret, df_sample_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')

        # 入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                month = df_result['month'].iloc[0]
                sql = f''' delete from {pf_ret_rank_monthly} where year={year} and month={month} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/month={month}/category=1] delete finish: {pf_ret_rank_monthly}')

            df_result.to_sql(pf_ret_rank_monthly, engine, if_exists='append', index=False)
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

        df_result = calc_rank(df_monthly_ret, df_sample_d, df_fund_type_d, 'monthly')
        logger.info(f'df_result: {len(df_result)}')

        # 入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                month = df_result['month'].iloc[0]
                sql = f''' delete from {pf_ret_rank_monthly} where year={year} and month={month} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/month={month}/category=2] delete finish: {pf_ret_rank_monthly}')

            df_result.to_sql(pf_ret_rank_monthly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'rank_monthly_update finish')


# 日频更新最新季度的数据
def rank_quarterly_update():
    logger.info(f'start rank_quarterly_update')

    today_str = str(datetime.date.today())
    logger.info(f'today_str: {today_str}')

    today = pd.to_datetime(today_str)
    end_date_quarter = today if today.is_quarter_end else today + pd.offsets.QuarterEnd(startingMonth=3)
    logger.info(f'end_date_quarter: {end_date_quarter}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, quarter, quarterly_return, source 
              from priv_fund.{pf_quarterly_ret} 
              where date = '{end_date_quarter}' and source in (2, 3)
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

                sql = f'''select innercode, date, year, quarter, quarterly_return, source 
                          from priv_fund.{pf_quarterly_ret} 
                          where date = '{end_date_quarter}' and source in (2, 3)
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

    df_type, df_fund_type = get_type_data(engine)
    df_sample_d = df_quarterly_ret[df_quarterly_ret['source'] == 3]
    # 策略分类的计算 ----------------------------------------------------------
    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_rank(df_quarterly_ret, df_sample_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')

        # 入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                quarter = df_result['quarter'].iloc[0]
                sql = f''' delete from {pf_ret_rank_quarterly} where year={year} and quarter={quarter} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/quarter={quarter}/category=1] delete finish: {pf_ret_rank_quarterly}')

            df_result.to_sql(pf_ret_rank_quarterly, engine, if_exists='append', index=False)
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

        df_result = calc_rank(df_quarterly_ret, df_sample_d, df_fund_type_d, 'quarterly')
        logger.info(f'df_result: {len(df_result)}')

        # 入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                year = df_result['year'].iloc[0]
                quarter = df_result['quarter'].iloc[0]
                sql = f''' delete from {pf_ret_rank_quarterly} where year={year} and quarter={quarter} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/quarter={quarter}/category=2] delete finish: {pf_ret_rank_quarterly}')

            df_result.to_sql(pf_ret_rank_quarterly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'rank_quarterly_update finish')


# 日频更新最新年度的数据
def rank_yearly_update():
    logger.info(f'start rank_yearly_update')

    today = datetime.date.today()
    year = today.year
    today_str = str(today)
    logger.info(f'year: {year}  today_str: {today_str}')

    engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select innercode, date, year, yearly_return, source 
              from priv_fund.{pf_yearly_ret} 
              where year = {year} and source in (2, 3)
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

            sql = f'''select innercode, date, year, yearly_return, source 
                      from priv_fund.{pf_yearly_ret} 
                      where year = {year} and source in (2, 3)
            '''
            df_yearly_ret = pd.read_sql(sql, engine)
            logger.info(f'[year={year}] df_yearly_ret: {len(df_yearly_ret)}')
            if df_yearly_ret.empty:
                logger.info(f'[year={year}] df_yearly_ret empty')
                return
        else:
            return

    df_type, df_fund_type = get_type_data(engine)
    df_sample_d = df_yearly_ret[df_yearly_ret['source'] == 3]
    # 策略分类的计算 ----------------------------------------------------------
    df_fund_type_d = df_fund_type[(df_fund_type['start_date'] <= today_str) &
                                  (pd.isna(df_fund_type['end_date']) | (df_fund_type['end_date'] > today_str))]
    if df_fund_type_d.empty:
        logger.info(f'[strategy_skip] df_fund_type_d empty')
    else:
        df_fund_type_d = df_fund_type_d[['innercode', 'fund_type']]

        df_result = calc_rank(df_yearly_ret, df_sample_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 1
            engine = DbUtil.get_engine('priv_fund')
            # 删除老数据
            with engine.connect() as conn:
                sql = f''' delete from {pf_ret_rank_yearly} where year={year} and category=1'''
                conn.execute(sql)
            logger.info(f'[year={year}/category=1] delete finish: {pf_ret_rank_yearly}')

            df_result.to_sql(pf_ret_rank_yearly, engine, if_exists='append', index=False)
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

        df_result = calc_rank(df_yearly_ret, df_sample_d, df_fund_type_d, 'yearly')
        logger.info(f'df_result: {len(df_result)}')

        # 策略分类入库
        if len(df_result) > 0:
            df_result['category'] = 2
            engine = DbUtil.get_engine('priv_fund')  # 需要在配置文件中增加新的数据库连接
            # 删除老数据
            with engine.connect() as conn:
                sql = f''' delete from {pf_ret_rank_yearly} where year={year} and category=2'''
                conn.execute(sql)
            logger.info(f'[year={year}/category=2] delete finish: {pf_ret_rank_yearly}')

            df_result.to_sql(pf_ret_rank_yearly, engine, if_exists='append', index=False)
            logger.info(f'[category=2] write_db: {len(df_result)}')
        else:
            logger.info(f'[category=2] no data')

    logger.info(f'rank_yearly_update finish')


def shzq_pf_return_rank():
    try:
        shzq_pf_return_rank_monthly()
        shzq_pf_return_rank_quarterly()
        shzq_pf_return_rank_yearly()
    except Exception as e:
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_pf_return_rank()

