#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime

import numpy as np
from dateutil.relativedelta import relativedelta
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20231116 SP6-ETF新发基金
# 更新频率： 每日早上9点前更新截至当天的数据
# 范围：ETF基金
# MF_IssueAndListing.FundType=4（ETF）；募资方式：MF_IssueAndListing.FundRaisingMethod=1（基金发行），且满足下述基金状态，
# (1)即将发行：IssueState=1；IssueStartDate不为空（20231128新增条件）
# (2)正在发行：IssueState=3；
# (3)即将上市：IssueState=5，且ListedDate>当天；
# (4)新上市：IssueState=5，且ListedDate在近1个月范围内，即ListedDate小于等于当天，且ListedDate大于（当天-1个自然月）

tn_output = 'SHZQ_ETF_IssueLatest'


def read_data(run_day):
    date_month = datetime.datetime.strptime(run_day, '%Y-%m-%d') - relativedelta(months=1)
    date_month = date_month.strftime('%Y-%m-%d')
    logger.info(f'date_before_1month: {date_month}')

    engine = DbUtil.get_engine('jywinnet')
    tn = 'jydb.MF_IssueAndListing'
    sql = f'''select InnerCode, IssueState, IssueStartDate, IssueEndDate, EstablishmentDate, ListedDate
              from {tn}
              where FundType=4 and FundRaisingMethod=1 and 
                    ((IssueState=1 and IssueStartDate is not null) or IssueState=3 or (IssueState=5 and ListedDate>'{date_month}'))
    '''
    df = pd.read_sql(sql, engine)
    logger.info(f'df: {len(df)}')

    df = df.rename(columns={'IssueState': 'FundState', 'EstablishmentDate': 'EstablishDate'})
    # FundState: 1-即将发行、2-正在发行、3-即将上市、4-新上市
    df = df.replace({'FundState': {3: 2}})
    df['FundState'] = np.where((df['FundState'] == 5) & (df['ListedDate'] > run_day), 3, df['FundState'])
    df['FundState'] = np.where(df['FundState'] == 5, 4, df['FundState'])

    # 合并基础信息 SecuCode, MainCode, InvestAdvisorAbbrName
    tn_fund = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, b.InvestAdvisorAbbrName
              from {tn_fund} a 
              left join {tn_advisor} b on b.InvestAdvisorCode=a.InvestAdvisorCode
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')
    df = df.join(df_info.set_index('InnerCode'), on='InnerCode')

    # 合并基金名称 ChiNameAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = str(tuple(df['InnerCode'])).replace(',)', ')')
    sql = f'''select InnerCode, ChiNameAbbr from {tn_abbr} where InnerCode in {fund_lst}'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')
    df = df.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 合并ETF分类字段
    tn_change = 'SHZQ_ETFTypeChange'
    tn = 'SHZQ_ETFType'
    sql = f'''SELECT a.InnerCode, b.TypeName as FundTypeLevel1, c.TypeName as FundTypeLevel2, 
                d.TypeName as FundType, d.TypeCode as FundTypeCode 
              from {tn_change} a
              left JOIN {tn} b on b.TypeCode=a.TypeCodeLevel1 and b.IfLatest=1
              left JOIN {tn} c on c.TypeCode=a.TypeCodeLevel2 and c.IfLatest=1
              left JOIN {tn} d on d.TypeCode=a.TypeCodeLevel3 and d.IfLatest=1
              where a.IfLatest=1 and a.InnerCode in {fund_lst} 
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_etf_type: {len(df_type)}')
    df = df.join(df_type.set_index('InnerCode'), on='InnerCode')

    df['EndDate'] = run_day
    logger.info(df.head(2))
    return df


def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        end_date = df.iloc[0]['EndDate']
        sql_del = f'''delete from {tn_output} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def etf_issue_latest():
    logger.info(f'etf_issue_latest -----------------------------------------')

    run_day = datetime.date.today().strftime('%Y-%m-%d')
    logger.info(f'run_day: {run_day}')

    # run_day = '2023-04-04'  # debug

    try:
        df = read_data(run_day)
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    etf_issue_latest()
