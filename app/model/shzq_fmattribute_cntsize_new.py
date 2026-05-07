#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb
import pandas as pd
import traceback
from app.utils import DbUtil
from app.common.log import logger


# 20251202 对于没有规模的基金，也要纳入统计数量范围; 规模直接从fund_information表中获取，不用份额*单位净值来计算了
# 20230627 基金经理属性标签下的基金数量和规模统计
# 每日更新：每日凌晨1点跑前一交易日的数据（节假日重复跑-覆盖老数据）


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


# 获取交易日：start之前的第n个交易日
def get_trading_day_nth_before(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{start}' 
              order by TradingDate desc limit {n}
            '''  # 降序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 20230628 获取主代码基金
def get_main_fund(df_fund_target):
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    # logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    # logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    return s


def fm_label_cnt_size():
    logger.info(f'fm_label_cnt_size -----------------------------')

    try:
        engine = DbUtil.get_engine('jywinnet')
        end_date = get_last_tradingday(engine)
        # # debug
        # end_date = '2023-06-30'
        logger.info(f'end_date: {end_date}')

        # 读取基金和基金经理的对应关系
        tn = 'jydb.MF_FundManagerNew'
        sql = f'''select distinct InnerCode, PersonalCode from {tn} 
                  where AccessionDate<='{end_date}' and (DimissionDate is null or DimissionDate>'{end_date}') 
                    and PostName=1        
        '''
        df_fm = pd.read_sql(sql, engine)
        logger.info(f'df_fm: {len(df_fm)}')

        # 剔除未成立的基金
        # 20240722 统计口径取已成立未终止的基金
        # 20251126 修改sql
        tn = 'jydb.MF_FundArchives'
        sql = f'''select distinct InnerCode, EstablishmentDate, MainCode, SecuCode from {tn} 
                  where ExpireDate > '{end_date}' or ExpireDate is null'''
        df_info = pd.read_sql(sql, engine)
        logger.info(f'df_info: {len(df_info)}')

        s_main = get_main_fund(df_info)
        logger.info(f's_main: {len(s_main)}')

        df_not_founded = df_info[df_info['EstablishmentDate'].isna()]
        logger.info(f'df_not_founded: {len(df_not_founded)}')

        df_fm = df_fm[~df_fm['InnerCode'].isin(df_not_founded['InnerCode'])]
        logger.info(f'[founded] df_fm: {len(df_fm)}')

        # 20230713 数量仅统计主代码基金
        df_fund_target = df_info[df_info['InnerCode'].isin(df_fm['InnerCode'])]
        logger.info(f'df_fund_target: {len(df_fund_target)}')

        # 读取基金产品属性标签
        tn = 'SHZQ_FundTagChange'
        sql = f'''select InnerCode, FundTag from {tn} 
                  where FundTag in (101810,101811,101812,101813,101814,101815,101816,101817,101818) 
                    and StartDate<='{end_date}' and (EndDate is null or EndDate>'{end_date}')      
        '''
        df_tag = pd.read_sql(sql, engine)
        logger.info(f'df_tag: {len(df_tag)}')

        # df_target: PersonalCode, InnerCode, FundTag ---------------------------
        df_target = df_fm.join(df_tag.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df_target: {len(df_target)}')

        df_target = df_target[df_target['FundTag'].notna()]
        logger.info(f'[tag_not_null] df_target: {len(df_target)}')

        # 20251202 获取规模数据 InnerCode, size
        df_size = get_size(engine)
        logger.info(f'df_size: {len(df_size)}')

        df_all = df_target.join(df_size.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df_all: {len(df_all)}')
        logger.info(df_all.sample(3))

        # 基金数量和规模统计
        df = fund_stat(df_all, s_main)
        df['EndDate'] = end_date
        logger.info(df.sample(3))
        write_db(df)

    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


def fund_stat(df_all, s_main):

    rep_dict = {101810: 10103100, 101811: 10103101, 101812: 10103102, 101813: 10103103, 101814: 10103104,
                101815: 10103105, 101816: 10103106, 101817: 10103107, 101818: 10103108}
    df_all_mc = df_all[df_all['InnerCode'].isin(s_main)]
    logger.info(f'[main_code] df_all_mc: {len(df_all_mc)}')
    s_cnt = df_all_mc.groupby(['PersonalCode', 'FundTag'])['InnerCode'].count()
    s_cnt.name = 'FundCnt'
    logger.info(f's_cnt: {len(s_cnt)}')

    s_size = df_all.groupby(['PersonalCode', 'FundTag'])['size'].sum(min_count=1)
    s_size.name = 'FundSize'
    logger.info(f's_size: {len(s_size)}')
    df = s_cnt.reset_index().join(s_size, on=['PersonalCode', 'FundTag'])
    df = df.replace({'FundTag': rep_dict})
    df = df.rename(columns={'FundTag': 'Attribute'})

    return df


def get_size(engine):
    sql = f'''select distinct InnerCode, size from zhijunfund.fund_information
        '''
    df_size = pd.read_sql(sql, engine)
    # logger.info(f'df_size: {len(df_size)}')
    return df_size


def write_db(df):
    # EndDate, PersonalCode, Attribute, FundCnt, FundSize
    table_name = 'SHZQ_FMAttribute_FundCntSize'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


if __name__ == '__main__':
    fm_label_cnt_size()
