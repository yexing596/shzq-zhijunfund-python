#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd
from app.utils import *
from app.common.log import logger

# 实时部分-每日定时任务 (186上耗时大概2分钟)
# 20240103 基金公司业绩指数，拼接分类为产品属性（不含：其他 101818）
# T+1更新（其中QDII 101817 T+2更新， FOF 101816 T+3更新）

fof_code = 101816
qdii_code = 101817

tn_output = 'SHZQ_InvestAdvisor_Performance'  # 输出表


# 获取产品属性
def get_fund_label(engine):
    tn = 'SHZQ_FundTagChange'
    sql = f'''select InnerCode, FundTag, StartDate, EndDate, IfEffected
              from {tn}
              where left(FundTag, 4)=1018
    '''

    df_fund_label = pd.read_sql(sql, engine)
    df_fund_label['StartDate'] = df_fund_label['StartDate'].astype(str).str[:10]
    df_fund_label['EndDate'] = df_fund_label['EndDate'].astype(str).str[:10]

    df_fund_label = df_fund_label[df_fund_label['FundTag'] != 101818]  # 删除：其他
    logger.info(f'df_fund_label: {len(df_fund_label)}')
    return df_fund_label


# 获取基金的公司代码
def get_fund_company(engine):
    tn = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, EstablishmentDate, InvestAdvisorCode
              from {tn}
              where EstablishmentDate is not null
    '''

    df_company = pd.read_sql(sql, engine)
    df_company['EstablishmentDate'] = df_company['EstablishmentDate'].astype(str).str[:10]
    logger.info(f'df_company: {len(df_company)}')
    return df_company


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


# 获取份额数据  StatPeriod=993 截止时点
def get_shares(engine):
    tn = 'jydb.MF_SharesChange'
    sql = f'''select InnerCode, EndDate, EndShares
              from {tn} 
              where StatPeriod=993
    '''
    df_shares = pd.read_sql(sql, engine)
    df_shares['EndDate'] = df_shares['EndDate'].astype(str).str[:10]
    logger.info(f'df_shares: {len(df_shares)}')
    return df_shares


# 获取基金净值和日增长率: 3天的数据
def get_nv(engine, day_t_1, day_t_2, day_t_3):
    tn = 'jydb.MF_FundNetValueRe'
    sql = f'''select InnerCode, TradingDay, UnitNV, NVRDailyGrowthRate
              from {tn} 
              where TradingDay in ('{day_t_1}', '{day_t_2}', '{day_t_3}')
        '''
    df_nv = pd.read_sql(sql, engine)
    df_nv['NVRDailyGrowthRate'] = df_nv['NVRDailyGrowthRate'] / 100
    df_nv['TradingDay'] = df_nv['TradingDay'].astype(str).str[:10]
    logger.info(f'df_nv: {len(df_nv)}')
    return df_nv


# 获取联接基金
def get_code_relation(engine):
    tn = 'jydb.MF_CodeRelationshipNew'
    sql = f'''select RelatedInnerCode as InnerCode, StartDate, EndDate
              from {tn} 
              where CodeDefine=24
    '''
    df_relation = pd.read_sql(sql, engine)
    df_relation = df_relation.fillna(value={'EndDate': pd.to_datetime('2199-01-01')})
    df_relation['StartDate'] = df_relation['StartDate'].astype(str).str[:10]
    df_relation['EndDate'] = df_relation['EndDate'].astype(str).str[:10]
    df_relation = df_relation.drop_duplicates()
    logger.info(f'df_relation: {len(df_relation)}')
    return df_relation


# 计算
def compute(df_sub, df_shares, df_nv, date):
    # 增加净值字段
    # InvestAdvisorCode, InnerCode, FundTag, UnitNV, NVRDailyGrowthRate
    df_sub = df_sub.join(df_nv[df_nv['TradingDay'] == date].set_index('InnerCode'), on='InnerCode')
    # df_sub = df_sub[~df_sub['NVRDailyGrowthRate'].isna()]
    df_sub = df_sub.fillna(value={'NVRDailyGrowthRate': 0})
    logger.info(f'[add_nv] df_sub: {len(df_sub)}')

    # 增加份额字段 EndShares
    df_shares_sub = df_shares[df_shares['EndDate'] <= date]
    df_tmp = df_shares_sub.groupby('InnerCode')['EndDate'].max().reset_index()
    df_tmp = df_tmp.join(df_shares_sub.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate'])
    df_sub = df_sub.join(df_tmp[['InnerCode', 'EndShares']].set_index('InnerCode'), on='InnerCode')

    # 计算
    df_sub['NV'] = df_sub['UnitNV'] * df_sub['EndShares']
    df_sub['NVTotal'] = df_sub.groupby(['InvestAdvisorCode', 'FundTag'])['NV'].transform('sum')
    df_sub['GRWeighted'] = df_sub['NVRDailyGrowthRate'] * df_sub['NV'] / df_sub['NVTotal']

    df_result = df_sub.groupby(['InvestAdvisorCode', 'FundTag'])['GRWeighted'].sum().reset_index()
    df_result['EndDate'] = date
    df_result['ComputeType'] = 0  # 规模加权
    df_result = df_result.rename(columns={'FundTag': 'SpliceClass', 'GRWeighted': 'GrowthRate'})
    # logger.info(f'df_result: {len(df_result)}')
    return df_result


# 剔除联接基金
def del_relation(df_relation, df_sub, date):
    df_relation_sub = df_relation[(df_relation['StartDate'] <= date) & (df_relation['EndDate'] > date)]
    df_sub = df_sub[~df_sub['InnerCode'].isin(df_relation_sub['InnerCode'])]
    return df_sub


# 处理 FOF: T+3更新
def process_fof(df, df_shares, df_nv, df_relation, date):
    df_sub = df[(df['EstablishmentDate'] <= date) & (df['StartDate'] <= date) & (df['EndDate'] > date)]
    df_sub = df_sub[df_sub['FundTag'] == fof_code]
    logger.info(f'[FOF] df_sub: {len(df_sub)}')

    df_sub = del_relation(df_relation, df_sub, date)
    logger.info(f'[FOF][del_relation] df_sub: {len(df_sub)}')

    df_result = compute(df_sub, df_shares, df_nv, date)
    logger.info(f'[FOF] df_result: {len(df_result)}')

    return df_result


# 处理 QDII: T+2更新
def process_qdii(df, df_shares, df_nv, df_relation, date):
    df_sub = df[(df['EstablishmentDate'] <= date) & (df['StartDate'] <= date) & (df['EndDate'] > date)]
    df_sub = df_sub[df_sub['FundTag'] == qdii_code]
    logger.info(f'[QDII] df_sub: {len(df_sub)}')

    df_sub = del_relation(df_relation, df_sub, date)
    logger.info(f'[QDII][del_relation] df_sub: {len(df_sub)}')

    df_result = compute(df_sub, df_shares, df_nv, date)
    logger.info(f'[QDII] df_result: {len(df_result)}')

    return df_result


# 处理 除FOF、QDII之外的产品属性
def process_rest(df, df_shares, df_nv, df_relation, date):
    df_sub = df[(df['EstablishmentDate'] <= date) & (df['StartDate'] <= date) & (df['EndDate'] > date)]
    df_sub = df_sub[~df_sub['FundTag'].isin([qdii_code, fof_code])]
    logger.info(f'df_sub: {len(df_sub)}')

    df_sub = del_relation(df_relation, df_sub, date)
    logger.info(f'[del_relation] df_sub: {len(df_sub)}')

    df_result = compute(df_sub, df_shares, df_nv, date)
    logger.info(f'df_result: {len(df_result)}')

    return df_result


# 入库
def write_db_fof(df, end_date):

    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'delete from {tn_output} where EndDate="{end_date}" and SpliceClass={fof_code} '
        conn.execute(sql)
        logger.info(f'[FOF] delete_old_finish')

    df.to_sql(tn_output, engine, if_exists='append', index=False)
    logger.info(f'[FOF] write_db_finish: {len(df)}')


def write_db_qdii(df, end_date):

    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'delete from {tn_output} where EndDate="{end_date}" and SpliceClass={qdii_code} '
        conn.execute(sql)
        logger.info(f'[QDII] delete_old_finish')

    df.to_sql(tn_output, engine, if_exists='append', index=False)
    logger.info(f'[QDII] write_db_finish: {len(df)}')


def write_db(df, end_date):

    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'delete from {tn_output} where EndDate="{end_date}"'
        conn.execute(sql)
        logger.info(f'delete_old_finish')

    df.to_sql(tn_output, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish: {len(df)}')


# 接口 -----------------------------------------------------------------------
def shzq_investadvisor_performance():
    engine = DbUtil.get_engine('jywinnet')

    today = str(datetime.date.today())
    # today = '2024-01-08'  # debug

    day_t_1, day_t_2, day_t_3 = get_trading_day(engine, today)
    logger.info(f't-1: {day_t_1}')
    logger.info(f't-2: {day_t_2}')
    logger.info(f't-3: {day_t_3}')

    # 获取产品属性；基金的基础数据：基金公司、成立日期
    df_fund_label = get_fund_label(engine)
    df_company = get_fund_company(engine)

    # InvestAdvisorCode, InnerCode, EstablishmentDate, FundTag, StartDate, EndDate
    df = df_company.join(df_fund_label.set_index('InnerCode'), on='InnerCode')

    # 剔除建仓期
    df['EstablishmentDate'] = df['EstablishmentDate'].apply(lambda x: pd.to_datetime(x) + relativedelta(months=3))
    df['EstablishmentDate'] = df['EstablishmentDate'].astype(str).str[:10]

    # 获取基金份额 InnerCode, EndDate, EndShares
    df_shares = get_shares(engine)
    # InnerCode, TradingDay, UnitNV, NVRDailyGrowthRate
    df_nv = get_nv(engine, day_t_1, day_t_2, day_t_3)

    # 获取联接基金 InnerCode, StartDate, EndDate
    df_relation = get_code_relation(engine)

    # 处理 FOF --------------------------------------------
    df_fof = process_fof(df, df_shares, df_nv, df_relation, day_t_3)
    write_db_fof(df_fof, day_t_3)
    logger.info(f'process_fof finish')

    # 处理 QDII --------------------------------------------
    df_qdii = process_qdii(df, df_shares, df_nv, df_relation, day_t_2)
    write_db_qdii(df_qdii, day_t_2)
    logger.info(f'process_qdii finish')

    # 处理剩下的产品属性 --------------------------------------
    df_rest = process_rest(df, df_shares, df_nv, df_relation, day_t_1)
    write_db(df_rest, day_t_1)
    logger.info(f'process_rest finish')


if __name__ == '__main__':
    shzq_investadvisor_performance()
