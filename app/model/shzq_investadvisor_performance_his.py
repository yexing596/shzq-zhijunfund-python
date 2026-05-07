#! usr/bin/env python3
# -*- coding:utf-8 -*-

from dateutil.relativedelta import relativedelta
import pandas as pd
from app.utils import *
from app.common.log import logger

# 历史部分：20140101开始
# 20240103 基金公司业绩指数，拼接分类为产品属性（不含：其他 101818）
# T+1更新（其中QDII 101817 T+2更新， FOF 101816 T+3更新）

his_start = '2014-01-01'
his_end = '2024-01-05'
nv_start = '2013-10-01'


# 获取产品属性
def get_fund_label(engine):
    tn = 'SHZQ_FundTagChange'
    sql = f'''select InnerCode, FundTag, StartDate, EndDate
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


# 获取基金净值和日增长率: 近十年的数据
def get_nv(engine):
    tn = 'jydb.MF_FundNetValueRe'
    sql = f'''select InnerCode, TradingDay, UnitNV, NVRDailyGrowthRate
              from {tn} 
              where TradingDay>='{nv_start}'
        '''
    df_nv = pd.read_sql(sql, engine)
    df_nv['NVRDailyGrowthRate'] = df_nv['NVRDailyGrowthRate'] / 100
    df_nv['TradingDay'] = df_nv['TradingDay'].astype(str).str[:10]
    logger.info(f'df_nv: {len(df_nv)}')
    return df_nv


# 获取交易日数据
def get_trading_day(engine):
    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate>='{his_start}' and TradingDate <= '{his_end}'
        '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]
    df_day = df_day.drop_duplicates().sort_values(by='TradingDate')
    logger.info(f'df_day: {len(df_day)}')

    return df_day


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


# 入库
def write_db(df_all):
    tn = 'SHZQ_InvestAdvisor_Performance'

    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'delete from {tn}'
        conn.execute(sql)
        logger.info(f'delete_old_finish')

    df_all.to_sql(tn, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish: {len(df_all)}')


# 接口 -----------------------------------------------------------------------
def shzq_investadvisor_performance_his():
    engine = DbUtil.get_engine('jywinnet')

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
    df_nv = get_nv(engine)

    # InnerCode, StartDate, EndDate
    df_relation = get_code_relation(engine)

    df_all = []
    # 循环交易日
    df_day = get_trading_day(engine)
    for date in df_day['TradingDate'].tolist():
        logger.info(f'date: {date} -------------------------')
        df_sub = df[(df['EstablishmentDate'] <= date) & (df['StartDate'] <= date) & (df['EndDate'] > date)]
        logger.info(f'df_sub: {len(df_sub)}')

        # 剔除联接基金
        df_relation_sub = df_relation[(df_relation['StartDate'] <= date) & (df_relation['EndDate'] > date)]
        df_sub = df_sub[~df_sub['InnerCode'].isin(df_relation_sub['InnerCode'])]
        logger.info(f'[del_relation] df_sub: {len(df_sub)}')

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
        logger.info(f'df_result: {len(df_result)}')

        if len(df_result) > 0:
            df_all.append(df_result)

    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        write_db(df_all)
        logger.info(f'history_finish')
    else:
        logger.info(f'no_result')


if __name__ == '__main__':
    shzq_investadvisor_performance_his()
