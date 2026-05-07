#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb
import traceback, sys

from dateutil.relativedelta import relativedelta
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger

# 20251017 增加一级分类类型：FOF、股票基金、债券基金、QDII基金、封闭式基金
# 20250711 基金单一指标排名-基金及基准的周收益率表
# 更新：每日运行更新上周日的数据
# 基金范围：主动投资股票基金-1010、混合基金-11、主动投资债券基金-1210、普通FOF-1520、养老FOF基金-1530、1540

# 目标表
SHZQ_Rank_Return_Weekly = 'SHZQ_Rank_Return_Weekly'  # 基金单一指标排名-定制周收益率表

# 源表
MF_FundArchives = 'MF_FundArchives'
QT_TradingDayNew = 'QT_TradingDayNew'
MF_FundNetValueRe = 'MF_FundNetValueRe'
MF_BenchmarkGrowthRate = 'MF_BenchmarkGrowthRate'

MFE_FundTypeII = 'MFE_FundTypeII'
MFE_FundTypeChangeII = 'MFE_FundTypeChangeII'


# 读取目标基金
def get_target_fund(engine):
    sql = f'''select InnerCode, SecuCode, EstablishmentDate, ExpireDate
              from jydb.{MF_FundArchives}
              where EstablishmentDate is not null
    '''
    df_fund = pd.read_sql(sql, engine).drop_duplicates()
    logger.info(f'df_fund: {len(df_fund)}')

    # 合并基金类型
    sql = f'''select a.InnerCode, a.StartDate, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {MFE_FundTypeChangeII} a
              left join {MFE_FundTypeII} b on b.FundTypeCode=a.FundType
              left join {MFE_FundTypeII} c on c.FundTypeCode=b.FNodeCode
              left join {MFE_FundTypeII} d on d.FundTypeCode=c.FNodeCode
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    # 满足条件的基金类型
    # 主动投资股票基金-1010、混合基金-11、主动投资债券基金-1210、普通FOF-1520、养老FOF基金-1530、1540
    # 20251017 增加一级分类类型：FOF、股票基金、债券基金、QDII基金、封闭式基金
    df_target = df_type[df_type['FundTypeLevel1'].isin(['混合基金', 'FOF', '股票基金', '债券基金', 'QDII基金', '封闭式基金'])]
    # df_target = df_type[df_type['FundTypeLevel1'].isin(['混合基金']) |
    #                     df_type['FundTypeLevel2'].isin(['主动投资股票基金', '主动投资债券基金',
    #                                                     '普通FOF', '养老目标日期FOF', '养老目标风险FOF'])]
    fund_target = df_target['InnerCode'].drop_duplicates()
    logger.info(f'fund_target: {len(fund_target)}')
    df_target = df_fund[df_fund['InnerCode'].isin(fund_target)]
    # logger.info(f'df_target: {len(df_target)}')

    return df_target


# 读取基金日收益率
def get_return_daily(engine, df_fund):
    today = datetime.date.today()
    end_date = today - relativedelta(days=today.weekday()+1)  # last_sunday
    start_date = end_date - relativedelta(days=6)
    logger.info(f'get_return_daily: {start_date} ~ {end_date}')

    # 基金
    # fund_str = str(tuple(df_fund['InnerCode'])).replace(',)', ')')
    # sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate as DailyGrowthRate
    #           from jydb.{MF_FundNetValueRe}
    #           where InnerCode in {fund_str} and TradingDay between '{start_date}' and '{end_date}'
    #                 and NVRDailyGrowthRate is not null
    # '''
    sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate as DailyGrowthRate
              from jydb.{MF_FundNetValueRe}
              where TradingDay between '{start_date}' and '{end_date}' 
                    and NVRDailyGrowthRate is not null 
    '''
    df_return_daily = pd.read_sql(sql, engine)
    df_return_daily = df_return_daily[df_return_daily['InnerCode'].isin(df_fund['InnerCode'])]
    df_return_daily['DailyGrowthRate'] = df_return_daily['DailyGrowthRate'] / 100
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    # logger.info(df_return_daily[df_return_daily['InnerCode'] == 705746])
    # pdb.set_trace()

    # 基准
    # sql = f'''select InnerCode, EndDate, DailyBenchGR as DailyGrowthRate
    #           from jydb.{MF_BenchmarkGrowthRate}
    #           where InnerCode in {fund_str} and EndDate between '{start_date}' and '{end_date}'
    #                 and DailyBenchGR is not null
    # '''
    sql = f'''select InnerCode, EndDate, DailyBenchGR as DailyGrowthRate
              from jydb.{MF_BenchmarkGrowthRate} 
              where EndDate between '{start_date}' and '{end_date}'
                    and DailyBenchGR is not null
    '''
    df_return_daily_bm = pd.read_sql(sql, engine)
    df_return_daily_bm = df_return_daily_bm[df_return_daily_bm['InnerCode'].isin(df_fund['InnerCode'])]
    logger.info(f'df_return_daily_bm: {len(df_return_daily_bm)}')
    df_return_daily_bm['DailyGrowthRate'] = df_return_daily_bm['DailyGrowthRate'] / 100

    # 交易日
    sql = f'''select TradingDate 
              from jydb.{QT_TradingDayNew} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate between '{start_date}' and '{end_date}'
              order by TradingDate
    '''

    df_trading_days = pd.read_sql(sql, engine)
    logger.info(f'df_trading_days: {len(df_trading_days)}')

    return df_return_daily, df_return_daily_bm, df_trading_days, end_date


# 历史部分
def get_return_daily_his(start_date, end_date, df_fund):
    engine = DbUtil.get_engine('jywinnet')

    # 基金
    sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate as DailyGrowthRate
              from jydb.{MF_FundNetValueRe}
              where TradingDay between '{start_date}' and '{end_date}' 
                    and NVRDailyGrowthRate is not null 
    '''
    df_return_daily = pd.read_sql(sql, engine)
    df_return_daily = df_return_daily[df_return_daily['InnerCode'].isin(df_fund['InnerCode'])]
    df_return_daily['DailyGrowthRate'] = df_return_daily['DailyGrowthRate'] / 100
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    # 基准
    sql = f'''select InnerCode, EndDate, DailyBenchGR as DailyGrowthRate
              from jydb.{MF_BenchmarkGrowthRate} 
              where EndDate between '{start_date}' and '{end_date}'
                    and DailyBenchGR is not null
    '''
    df_return_daily_bm = pd.read_sql(sql, engine)
    df_return_daily_bm = df_return_daily_bm[df_return_daily_bm['InnerCode'].isin(df_fund['InnerCode'])]
    logger.info(f'df_return_daily_bm: {len(df_return_daily_bm)}')
    df_return_daily_bm['DailyGrowthRate'] = df_return_daily_bm['DailyGrowthRate'] / 100

    # 交易日
    sql = f'''select TradingDate 
              from jydb.{QT_TradingDayNew} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate between '{start_date}' and '{end_date}'
              order by TradingDate
    '''

    df_trading_days = pd.read_sql(sql, engine)
    logger.info(f'df_trading_days: {len(df_trading_days)}')

    return df_return_daily, df_return_daily_bm, df_trading_days


# 计算周收益率
def calc_return_weekly(df_fund, df_return_daily, df_return_daily_bm, df_trading_days):
    # df_return_daily: InnerCode, EndDate, DailyGrowthRate
    if df_trading_days.empty:  # 该周无交易日
        return pd.DataFrame()

    df_return_daily = df_return_daily[df_return_daily['EndDate'].isin(df_trading_days['TradingDate'])]
    df_return_daily_bm = df_return_daily_bm[df_return_daily_bm['EndDate'].isin(df_trading_days['TradingDate'])]
    df_return_daily_bm = df_return_daily_bm.rename(columns={'DailyGrowthRate': 'DailyGrowthRate_BM'})

    # 构造组合 InnerCode, SecuCode, EndDate
    df_merge = df_fund.assign(key=1).merge(df_trading_days.assign(key=1), on='key').drop('key', axis=1)
    df_merge = df_merge.rename(columns={'TradingDate': 'EndDate'})
    df_merge = (df_merge[(df_merge['EndDate'] >= df_merge['EstablishmentDate']) &
                         (pd.isna(df_merge['ExpireDate']) | (df_merge['EndDate'] < df_merge['ExpireDate']))]
                .drop(['EstablishmentDate', 'ExpireDate'], axis=1))
    logger.info(f'df_merge: {len(df_merge)}')

    # InnerCode, SecuCode, EndDate, DailyGrowthRate, DailyGrowthRate_BM
    df = (df_merge.join(df_return_daily.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate'])
          .join(df_return_daily_bm.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate']))

    day_cnt = len(df_trading_days)
    if day_cnt == 1:  # 该周只有一个交易日
        df['Valid'] = np.where(pd.isna(df['DailyGrowthRate']), 0, 1)
        df['Valid_BM'] = np.where(pd.isna(df['DailyGrowthRate_BM']), 0, 1)
        df_wr = df.drop('EndDate', axis=1)
    else:
        df_wr = df.groupby(['InnerCode', 'SecuCode'])['DailyGrowthRate'].apply(lambda x: (1+x).product()-1)
        df_wr_bm = df.groupby(['InnerCode', 'SecuCode'])['DailyGrowthRate_BM'].apply(lambda x: (1 + x).product() - 1)
        df_wr = df_wr.reset_index().join(df_wr_bm, on=['InnerCode', 'SecuCode'])
        logger.info(f'df_wr: {len(df_wr)}')

        # df_cnt = df.groupby('InnerCode')['DailyGrowthRate'].count().reset_index()
        # df_cnt = df_cnt[df_cnt['DailyGrowthRate'] >= day_cnt - 1]
        # logger.info(f'df_cnt: {len(df_cnt)}')
        #
        # df_cnt_bm = df.groupby('InnerCode')['DailyGrowthRate_BM'].count().reset_index()
        # df_cnt_bm = df_cnt_bm[df_cnt_bm['DailyGrowthRate_BM'] >= day_cnt - 1]
        # logger.info(f'df_cnt_bm: {len(df_cnt_bm)}')

        df['size'] = df.groupby('InnerCode')['DailyGrowthRate'].transform('size')
        df['cnt'] = df.groupby('InnerCode')['DailyGrowthRate'].transform('count')
        df['cnt_bm'] = df.groupby('InnerCode')['DailyGrowthRate_BM'].transform('count')

        df['diff'] = df['size'] - df['cnt']
        df['Valid'] = np.where(df['diff'] > 1, 0, 1)
        valid_codes = df[df['Valid'] == 1]['InnerCode']
        logger.info(f'valid_codes: {len(valid_codes)}')

        df['diff_bm'] = df['size'] - df['cnt_bm']
        df['Valid_BM'] = np.where(df['diff_bm'] > 1, 0, 1)
        valid_codes_bm = df[df['Valid_BM'] == 1]['InnerCode']
        logger.info(f'valid_codes_bm: {len(valid_codes_bm)}')

        # logger.info(df[df['InnerCode'] == 705746])
        # pdb.set_trace()

        df_wr['Valid'] = np.where(df_wr['InnerCode'].isin(valid_codes), 1, 0)
        df_wr['Valid_BM'] = np.where(df_wr['InnerCode'].isin(valid_codes_bm), 1, 0)
        logger.info(f'df_wr: {len(df_wr)}')

    df_wr = df_wr.rename(columns={'DailyGrowthRate': 'Return', 'DailyGrowthRate_BM': 'Return_BM'})
    return df_wr


# 历史部分
def calc_return_weekly_his(df_fund, df_return_daily, df_return_daily_bm, df_trading_days):
    # df_return_daily: InnerCode, EndDate, DailyGrowthRate
    if df_trading_days.empty:  # 该周无交易日
        return pd.DataFrame()

    df_return_daily = df_return_daily[df_return_daily['EndDate'].isin(df_trading_days['TradingDate'])]
    df_return_daily_bm = df_return_daily_bm[df_return_daily_bm['EndDate'].isin(df_trading_days['TradingDate'])]
    df_return_daily_bm = df_return_daily_bm.rename(columns={'DailyGrowthRate': 'DailyGrowthRate_BM'})

    # 构造组合 InnerCode, SecuCode, EndDate
    df_merge = df_fund.assign(key=1).merge(df_trading_days.assign(key=1), on='key').drop('key', axis=1)
    df_merge = df_merge.rename(columns={'TradingDate': 'EndDate'})
    df_merge = (df_merge[(df_merge['EndDate'] >= df_merge['EstablishmentDate']) &
                         (pd.isna(df_merge['ExpireDate']) | (df_merge['EndDate'] < df_merge['ExpireDate']))]
                .drop(['EstablishmentDate', 'ExpireDate'], axis=1))
    logger.info(f'df_merge: {len(df_merge)}')

    # InnerCode, SecuCode, EndDate, DailyGrowthRate, DailyGrowthRate_BM
    df = (df_merge.join(df_return_daily.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate'])
          .join(df_return_daily_bm.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate']))

    df['EndDate'] = df['EndDate'].apply(lambda x: x + relativedelta(days=6-x.weekday()))  # 转换为周日
    df['size'] = df.groupby(['InnerCode', 'EndDate'])['DailyGrowthRate'].transform('size')
    df['cnt'] = df.groupby(['InnerCode', 'EndDate'])['DailyGrowthRate'].transform('count')
    df['cnt_bm'] = df.groupby(['InnerCode', 'EndDate'])['DailyGrowthRate_BM'].transform('count')

    cols = ['InnerCode', 'SecuCode', 'EndDate', 'DailyGrowthRate', 'DailyGrowthRate_BM', 'Valid', 'Valid_BM']
    # 只有一个交易日的周
    df_trading_days['TradingDate'] = (df_trading_days['TradingDate']
                                      .apply(lambda x: x + relativedelta(days=6 - x.weekday())))  # 转换为周日
    df_trading_days['cnt'] = df_trading_days.groupby('TradingDate')['TradingDate'].transform('count')
    # logger.info(df_trading_days.head())
    df_tmp = df_trading_days[df_trading_days['cnt'] == 1]
    logger.info(f'df_tmp: {len(df_tmp)}')

    # df_1 = df[df['size'] == 1]
    df_1 = df[df['EndDate'].isin(df_tmp['TradingDate'])]
    # logger.info(df_1.head())
    df_1['Valid'] = np.where(pd.isna(df_1['DailyGrowthRate']), 0, 1)
    df_1['Valid_BM'] = np.where(pd.isna(df_1['DailyGrowthRate_BM']), 0, 1)
    df_1 = df_1[cols]
    logger.info(f'df_1: {len(df_1)}')

    # df_2 = df[df['size'] > 1]
    df_2 = df[~df['EndDate'].isin(df_tmp['TradingDate'])]
    df_2['diff'] = df_2['size'] - df_2['cnt']
    df_2['Valid'] = np.where(df_2['diff'] > 1, 0, 1)
    df_2['diff_bm'] = df_2['size'] - df_2['cnt_bm']
    df_2['Valid_BM'] = np.where(df_2['diff_bm'] > 1, 0, 1)
    logger.info(111)
    df_wr = (df_2.groupby(['InnerCode', 'SecuCode', 'EndDate', 'Valid'])['DailyGrowthRate']
             .apply(lambda x: (1+x).product()-1))
    logger.info(222)
    df_wr_bm = (df_2.groupby(['InnerCode', 'SecuCode', 'EndDate', 'Valid_BM'])['DailyGrowthRate_BM']
                .apply(lambda x: (1 + x).product() - 1))
    logger.info(333)
    df_wr = df_wr.reset_index().join(df_wr_bm.reset_index().set_index(['InnerCode', 'SecuCode', 'EndDate']),
                                     on=['InnerCode', 'SecuCode', 'EndDate'])
    logger.info(f'df_wr: {len(df_wr)}')

    df_wr = pd.concat([df_1, df_wr], ignore_index=True)
    logger.info(f'df_wr: {len(df_wr)}')

    df_wr = df_wr.rename(columns={'DailyGrowthRate': 'Return', 'DailyGrowthRate_BM': 'Return_BM'})
    return df_wr


# 入库
def write_db(df_return_weekly, end_date):
    engine = DbUtil.get_engine('jywinnet')

    cnt = len(df_return_weekly)
    logger.info(f'cnt: {cnt}')
    if cnt > 0:
        # 删除旧数据
        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_Rank_Return_Weekly} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        df_return_weekly['EndDate'] = end_date
        # 插入新数据
        df_return_weekly.to_sql(SHZQ_Rank_Return_Weekly, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 入库
def write_db_his(df_return_weekly):
    engine = DbUtil.get_engine('jywinnet')

    cnt = len(df_return_weekly)
    logger.info(f'cnt: {cnt}')
    if cnt > 0:
        # 插入数据
        df_return_weekly.to_sql(SHZQ_Rank_Return_Weekly, engine, if_exists='append', index=False)
    logger.info(f'his_data write done')


# 主流程
def shzq_rank_return_weekly():
    try:
        logger.info(f'start shzq_rank_return_weekly')
        engine = DbUtil.get_engine('jywinnet')

        df_target = get_target_fund(engine)
        logger.info(f'df_target: {len(df_target)}')

        df_return_daily, df_return_daily_bm, df_trading_days, end_date = get_return_daily(engine, df_target)
        df_return_weekly = calc_return_weekly(df_target, df_return_daily, df_return_daily_bm, df_trading_days)

        # 入库
        write_db(df_return_weekly, end_date)

    except Exception as e:
        logger.info(e)
        logger.info(traceback.format_exc())
        sys.exit(1)

    logger.info(f'shzq_rank_return_weekly finish')


# 初始化历史数据：插入空表
def shzq_rank_return_weekly_his():
    try:
        logger.info(f'start shzq_rank_return_weekly_his')
        engine = DbUtil.get_engine('jywinnet')

        df_target = get_target_fund(engine)
        logger.info(f'df_target: {len(df_target)}')

        # 为了降低数据量，采取每n年循环一次
        today = datetime.date.today()
        end_date = today - relativedelta(days=today.weekday() + 1)  # last_sunday
        logger.info(f'end_date: {end_date}')

        # 2000-2017：耗时1.5h左右  2018-2025：耗时6h左右
        start_lst = ['1998-01-05', '1999-01-04',
                     '2000-01-03', '2001-01-01', '2002-01-07', '2003-01-06', '2004-01-05', '2005-01-03', '2006-01-02',
                     '2007-01-01', '2008-01-07', '2009-01-05', '2010-01-04', '2011-01-03', '2012-01-02', '2013-01-07',
                     '2014-01-06', '2015-01-05', '2016-01-04', '2017-01-02', '2018-01-01', '2019-01-07', '2020-01-06',
                     '2021-01-04', '2022-01-03', '2023-01-02', '2024-01-01', '2025-01-06']  # 周一
        # start_lst = ['2025-07-07']  # 周一
        start_lst = [pd.to_datetime(i) for i in start_lst]
        logger.info(set([i.weekday() for i in start_lst]))
        end_lst = [i - relativedelta(days=1) for i in start_lst[1:]] + [end_date]

        for start, end in zip(start_lst, end_lst):
            logger.info(f'get_return_daily: {start} ~ {end}')

            df_return_daily, df_return_daily_bm, df_trading_days = get_return_daily_his(start, end, df_target)
            if len(df_return_daily) > 0 or len(df_return_daily_bm) > 0:
                df_return_weekly = calc_return_weekly_his(df_target, df_return_daily, df_return_daily_bm, df_trading_days)
                # 入库
                write_db_his(df_return_weekly)
            else:
                logger.info(f'skip: no_data')

    except Exception as e:
        logger.info(e)
        logger.info(traceback.format_exc())
        sys.exit(1)

    logger.info(f'shzq_rank_return_weekly_his finish')


if __name__ == '__main__':
    # shzq_rank_return_weekly_his()  # 耗时1.5小时
    shzq_rank_return_weekly()  # 耗时3分钟左右

