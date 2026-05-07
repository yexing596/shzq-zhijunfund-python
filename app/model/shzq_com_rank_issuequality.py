#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb

from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20241230 sp12 基金公司偏股基金-发行质量排名
# 更新频率：半年更新，12月31日后第17个工作日更新上年末数据，6月30日后第17个工作日更新上半年数据 定时任务crontab： 30 23 * 1,2,7 *
# 基金范围：
# 1 最近三、五年公司发行的 [主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020]
# 2 发行后的3个报告期内（发行日期所在季度末为第1个报告期）至少有两个已披露的季报，且开放赎回
# 3 需剔除：成立后的3个报告期中最早2个有披露季报的，2个报告期中赎回金额均为0或为空、且两个期末赎回状态均为暂停赎回或封闭期，
# 即 jydb.MF_PurchaseAndRedeem 中期末时点对应的RedeemType IN ('封闭期','不可赎回')）。

# 20250603
# 1 删除关于发行日期字段的限制
# 2 基金公司：增加成立日期范围限制 and 限定基金为区间首次成立而非转型而来
# 3 山西证券改成山证上海资产管理
# 4 剔除主基金成立不在区间内的非主基金
# 20250108 发行后的3个报告期中 改为 成立后的3个报告期中

# 公司范围：
# 三、五年内至少发行过1个上述类型产品的公司

# 排名规则
# 1 分为三组：以三（五）年平均非货规模为阈值，高于1000亿的为大公司组；间于200亿与1000亿元之间的为中公司组；低于200亿元的为小公司组
# 2 同一组别下的满足条件的公司样本需满10个才参与排名
# 3 新发质量越大排名越靠前

SHZQ_ComRank_IssueQuality = 'SHZQ_ComRank_IssueQuality'
tn_type = 'MFE_FundTypeII'
tn_type_change = 'MFE_FundTypeChangeII'

# jydb
MF_FundArchives = 'MF_FundArchives'
MF_InvestAdvisorOutline = 'MF_InvestAdvisorOutline'
MF_MainFinancialIndexQ = 'MF_MainFinancialIndexQ'
MF_PurchaseAndRedeem = 'MF_PurchaseAndRedeem'
MF_IssueAndListing = 'MF_IssueAndListing'
MF_SharesChange = 'MF_SharesChange'

periods = [3, 5]  # 三年期、五年期
replace_map_code = {41181: 96694533}
replace_map_name = {'山西证券': '山证上海资产管理'}


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    return result


# 获取交易日：start之前的交易日
def get_trading_day_before(start):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{start}' 
              order by TradingDate desc limit 1
            '''
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    # run_day = pd.to_datetime('2024-12-31')  # debug
    logger.info(f'run_day: {run_day}')
    year = run_day.year
    month = run_day.month

    if month < 7:  # 1、2月份
        report_date = str(year-1) + '-12-31'
    else:  # 7月份
        report_date = str(year) + '-06-30'

    # 运行日期要求：报告期后的第17个工作日
    date_target = get_trading_day_nth(report_date, 17)
    logger.info(f'date_target: {date_target}')

    if run_day == date_target:
        flag = True
    elif run_day > date_target:
        engine = DbUtil.get_engine('jywinnet')
        # 当期数据为空的情况
        sql = f'''select count(*) as cnt from {SHZQ_ComRank_IssueQuality} where EndDate='{report_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    report_date = pd.to_datetime(report_date)
    return flag, report_date


# 获取近3年、近5年区间
def get_period_dict(report_date):
    period_dict = dict()
    for i in periods:
        period_dict[i] = [report_date - relativedelta(years=i), report_date]

    return period_dict


def get_fund_type(engine, report_date, start_5y):
    # 获取五年期内，类型为下列4种类型的基金： 主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020
    type_level_2 = ['主动投资股票基金', '指数投资股票基金']
    type_level_3 = ['偏股混合基金']
    # 基金类型
    sql = f'''select a.InnerCode, a.StartDate, a.EndDate, b.FundTypeName as FundTypeLevel3,
                         c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
                  from {tn_type_change} a
                  left join {tn_type} b on b.FundTypeCode=a.FundType
                  left join {tn_type} c on c.FundTypeCode=b.FNodeCode
                  left join {tn_type} d on d.FundTypeCode=c.FNodeCode
        '''
    df_fund_type = pd.read_sql(sql, engine)
    df_fund_type = df_fund_type.drop_duplicates()
    logger.info(f'df_fund_type: {len(df_fund_type)}')

    # 筛选类型
    df_fund_type = df_fund_type[df_fund_type['FundTypeLevel2'].isin(type_level_2) |
                                df_fund_type['FundTypeLevel3'].isin(type_level_3)]
    logger.info(f'[type_filter] df_fund_type: {len(df_fund_type)}')

    # 过滤日期
    df_fund_type = df_fund_type[pd.isna(df_fund_type['EndDate']) | (df_fund_type['EndDate'] > start_5y)]
    df_fund_type = df_fund_type[df_fund_type['StartDate'] <= report_date]
    logger.info(f'[date_filter] df_fund_type: {len(df_fund_type)}')
    return df_fund_type


def get_main_fund(engine):
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from jydb.{MF_FundArchives} 
    '''
    df_fund_target = pd.read_sql(sql, engine)
    df_fund_target = df_fund_target.drop_duplicates()
    # logger.info(f'df_fund_target: {len(df_fund_target)}')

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
    logger.info(f'main_fund: {len(s)}')

    df_main_info = df_fund_target[['InnerCode', 'MainCode']]

    return s, df_main_info


def get_fund_com(engine, report_date, start_5y):
    # 基金公司
    # 20250603 增加成立日期范围限制 and 限定基金为区间首次成立而非转型而来
    # 20250108 增加字段：MainCode、EstablishmentDate
    sql = f'''select a.InnerCode, a.MainCode, a.EstablishmentDate, b.InvestAdvisorCode, b.InvestAdvisorAbbrName
              from jydb.{MF_FundArchives} a
              inner join jydb.{MF_InvestAdvisorOutline} b on b.InvestAdvisorCode = a.InvestAdvisorCode
              where a.EstablishmentDate between '{start_5y}' and '{report_date}' and a.EstablishmentDateII is null
    '''
    df_fund_com = pd.read_sql(sql, engine)
    df_fund_com['InvestAdvisorCode'] = df_fund_com['InvestAdvisorCode'].replace(replace_map_code)
    df_fund_com['InvestAdvisorAbbrName'] = df_fund_com['InvestAdvisorAbbrName'].replace(replace_map_name)
    df_fund_com = df_fund_com.drop_duplicates()
    logger.info(f'df_fund_com: {len(df_fund_com)}')
    return df_fund_com


def get_fund_expire(report_date, df_fund_target, df_date):
    # df_fund_target: InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName
    # df_date:        InnerCode, StartDate, ExpireDate, InvestAdvisorCode
    df = df_fund_target.merge(df_date[['InnerCode', 'ExpireDate']], on='InnerCode')
    df = df[df['ExpireDate'] <= report_date]
    return df


# 获取赎回状态
# 20250109 需求更新：增加申购状态的判断
def get_redeem_status(engine, report_date, start_5y, df_fund):
    code_lst = str(tuple(df_fund['InnerCode'].drop_duplicates())).replace(',)', ')')
    sql = f'''select InnerCode, EndDate, RedeemType, ApplyingType
              from jydb.{MF_PurchaseAndRedeem}
              where InnerCode in {code_lst} and EndDate between '{start_5y}' and '{report_date}'
                and RIGHT(LEFT(EndDate,10),5) in ('03-31', '06-30', '09-30', '12-31')
    '''
    df_redeem_status = pd.read_sql(sql, engine)
    # logger.info(f'df_redeem_status: {len(df_redeem_status)}')
    return df_redeem_status


# 获取发行[认购]份额
# 20250603 删除关于发行日期字段的限制
# 20250110 若基金发行份额为空则按0处理
def get_issue_shares(engine):

    # sql = f'''select DISTINCT InnerCode, IssueStartDate, ShareIssued
    #           from jydb.{MF_IssueAndListing}
    #           where IssueStartDate between '{start_5y}' and '{report_date}'
    # '''
    sql = f'''select DISTINCT InnerCode, ShareIssued
              from jydb.{MF_IssueAndListing}
    '''
    df_issue_shares = pd.read_sql(sql, engine)
    df_issue_shares = df_issue_shares.fillna({'ShareIssued': 0})
    # logger.info(f'df_issue_shares: {len(df_issue_shares)}')
    return df_issue_shares


# 获取资产净值
def get_asset(engine, report_date, start_5y):

    # 采用5个季度报告期期末规模相加除以5计算每个年度/滚动年的规模, 需要多查一个报告期
    start_5y = start_5y - relativedelta(months=3)

    sql = f'''select InnerCode, EndDate, NetAssetsValue
              from jydb.{MF_MainFinancialIndexQ} 
              where EndDate between '{start_5y}' and '{report_date}' 
                    and InfoSource in (17,61,23,63) 
                    and NetAssetsValue is not null
    '''
    df_nav = pd.read_sql(sql, engine)
    # logger.info(f'df_nav: {len(df_nav)}')
    return df_nav


# 获取基金赎回金额: StatPeriod=3 (3-季度)
def get_redemption(engine, report_date, start_5y):

    sql = f'''select InnerCode, EndDate as ReportDate, RedeemShares, EndShares
              from jydb.{MF_SharesChange} 
              where EndDate between '{start_5y}' and '{report_date}'  and StatPeriod=3
    '''
    df = pd.read_sql(sql, engine)
    df = df.fillna({'RedeemShares': 0, 'EndShares': 0})

    # 20250604 合并
    df['ReportDate'] = pd.to_datetime(df['ReportDate'].dt.to_period('Q').dt.end_time.dt.strftime('%Y-%m-%d'))
    df = df.groupby(['InnerCode', 'ReportDate']).sum().reset_index()

    return df


# def get_end_shares(engine, df_date):
#     sql = f'''select InnerCode, EndDate, EndShares
#               from jydb.{MF_SharesChange}
#               where InfoSource='清算报告'
#     '''
#     df = pd.read_sql(sql, engine)
#     df = df.sort_values('EndDate')
#     df_date = df_date[df_date['InnerCode'].isin(df['InnerCode'])].sort_values('ExpireDate')
#     df = pd.merge_asof(df_date, df, left_on='ExpireDate', right_on='EndDate', direction='backward', by='InnerCode')
#     df = df[['InnerCode', 'EndShares']]
#     return df


# 20250207 修改
def get_end_shares(engine, df_date):
    df_tmp = df_date[~pd.isna(df_date['ExpireDate'])]
    code_str = str(tuple(df_tmp['InnerCode'])).replace(',)', ')')

    sql = f'''select InnerCode, EndDate, EndShares 
              from jydb.{MF_SharesChange}
              where InnerCode in {code_str}
    '''
    df = pd.read_sql(sql, engine)
    df = df.sort_values('EndDate')
    df_tmp = df_tmp.sort_values('ExpireDate')
    df = pd.merge_asof(df_tmp, df, left_on='ExpireDate', right_on='EndDate', direction='backward', by='InnerCode')
    df = df[['InnerCode', 'EndShares']]
    return df


# 计算五年期、三年期的赎回额：五年期和三年期
# 20250108 发行数量统计主基金
def get_com_redemption(df_fund, start_3y, s_main):
    # df_fund: InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, EstablishmentDate,ShareIssued,RedeemShares,MainCode
    logger.info(f'get_com_redemption')

    df_fund_3 = df_fund[df_fund['EstablishmentDate'] >= start_3y]

    s_5_cnt = df_fund[df_fund['InnerCode'].isin(s_main)].groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['MainCode'].nunique()
    s_5_cnt.name = 'IssueCnt'
    df_5 = df_fund.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])[['ShareIssued', 'RedeemShares']].sum()\
        .reset_index()
    df_5 = df_5.join(s_5_cnt, on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
    # logger.info(f'df_5: {len(df_5)}')

    s_3_cnt = df_fund_3[df_fund_3['InnerCode'].isin(s_main)].groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['MainCode'].nunique()
    s_3_cnt.name = 'IssueCnt'
    df_3 = df_fund_3.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])[['ShareIssued', 'RedeemShares']].sum() \
        .reset_index()
    df_3 = df_3.join(s_3_cnt, on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
    # logger.info(f'df_3: {len(df_3)}')

    return df_5, df_3


def write_db(df):
    db_cnt = len(df)
    logger.info(f'db_cnt: {db_cnt}')
    if db_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_ComRank_IssueQuality} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_ComRank_IssueQuality, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def get_fund_date(engine):
    # 查询成立日期
    sql = f'''select InnerCode, EstablishmentDate, ExpireDate, InvestAdvisorCode
              from jydb.{MF_FundArchives}
              where EstablishmentDate is not null
    '''
    df_date = pd.read_sql(sql, engine)
    df_date['InvestAdvisorCode'] = df_date['InvestAdvisorCode'].replace(replace_map_code)

    df_date = df_date.rename(columns={'EstablishmentDate': 'StartDate'})
    df_date = df_date.drop_duplicates()
    return df_date


# 获取基金公司非货基金的规模 InvestAdvisorCode, size_nomoney
def get_com_size_nomoney(s_com, df_nav, df_date, period, report_date, start):
    logger.info(f'get_com_size_nomoney')
    # df_nav: InnerCode, EndDate, NetAssetsValue
    engine = DbUtil.get_engine('jywinnet')

    # 货币基金
    sql = f'''select distinct InnerCode from {tn_type_change} where left(FundType,2)='13'
    '''
    df_fund_money = pd.read_sql(sql, engine)
    logger.info(f'df_fund_money: {len(df_fund_money)}')

    # 过滤:基金、公司和日期
    df = df_date[df_date['InvestAdvisorCode'].isin(s_com) &
                 (df_date['StartDate'] < report_date) &
                 (pd.isna(df_date['ExpireDate']) | (df_date['ExpireDate'] > start)) &
                 ~(df_date['InnerCode'].isin(df_fund_money['InnerCode']))]
    df = df[['InvestAdvisorCode', 'InnerCode']].drop_duplicates()
    logger.info(f'df: {len(df)}')

    # 合并规模数据
    start_before = start - relativedelta(days=1)
    df_size = df_nav[df_nav['EndDate'] >= start_before]
    # InvestAdvisorCode, InnerCode, EndDate, NetAssetsValue
    df = df.join(df_size.set_index('InnerCode'), on='InnerCode', how='inner')
    df = df.groupby('InvestAdvisorCode')['NetAssetsValue'].sum().reset_index()
    if period == 3:
        df['size_nomoney'] = df['NetAssetsValue'] / 13
    elif period == 5:
        df['size_nomoney'] = df['NetAssetsValue'] / 21
    df = df[['InvestAdvisorCode', 'size_nomoney']]
    return df


# 计算利润排名
def calc_indicator_rank(df, df_size_nomoney):
    # 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period', 'IndicatorValue', 'Redemption', 'IssueSize', 'IssueCnt'
    df = df.join(df_size_nomoney.set_index('InvestAdvisorCode'), on='InvestAdvisorCode')
    df = df.fillna({'size_nomoney': 0})
    threshold_1 = 2 * 10 ** 10  # 200亿
    threshold_2 = 10 ** 11  # 1000亿
    bins = [0, threshold_1, threshold_2, np.Infinity]
    # labels = ['Low', 'Medium', 'High']
    labels = [1, 2, 3]
    df['Group'] = pd.cut(df['size_nomoney'], bins=bins, labels=labels, right=False)  # right=False 右开：不包括右边界

    # 添加排名字段
    df['rank'] = df.groupby('Group')['IndicatorValue'].rank(ascending=False, method='min')
    s = df.groupby('Group')['IndicatorValue'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()

    df_r = df.join(df_cnt, on='Group')
    # logger.info(df_r.head(2))

    df_r['Rank'] = df_r.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    # 对参与排名的样本小于10的类型，不进行排名
    df_r['Rank'] = df_r['Rank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
    df_r = df_r[['InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period',
                 'Group', 'IndicatorValue', 'Rank', 'Redemption', 'IssueSize', 'IssueCnt']]
    return df_r


# 获取第三个季报日期
def get_third_report_date(date):
    a = pd.date_range(start=date, periods=3, freq='Q')
    report_date = a.tolist()[-1]
    return report_date


# 基金范围过滤-提前到期的基金
def fund_expire_filter(df_fund_expire, df_issue_shares, df_redemption, df_end_shares):
    # df_redemption:   InnerCode, ReportDate, RedeemShares, EndShares
    # df_end_shares:   InnerCode, EndShares

    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, EstablishmentDate, ShareIssued
    df_fund_expire = df_fund_expire.join(df_issue_shares.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'[issue] df_fund_expire: {len(df_fund_expire)}')

    df_fund_expire['third_report'] = df_fund_expire['EstablishmentDate'].apply(get_third_report_date)

    # InnerCode,InvestAdvisorCode,InvestAdvisorAbbrName,EstablishmentDate,ShareIssued,ReportDate,RedeemShares,EndShares
    df_fund_expire = df_fund_expire.join(df_redemption.set_index('InnerCode'), on='InnerCode')
    logger.info(f'[join] df_fund_expire: {len(df_fund_expire)}')

    cols = ['InnerCode', 'MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'EstablishmentDate', 'ShareIssued']
    # 没有披露过季报数据的基金
    df_fund_expire_1 = df_fund_expire[pd.isna(df_fund_expire['RedeemShares'])]
    df_fund_expire_1 = df_fund_expire_1[cols]
    df_fund_expire_1['RedeemShares'] = df_fund_expire_1['ShareIssued']
    logger.info(f'df_fund_expire_1: {len(df_fund_expire_1)}')

    # 只有1个季报数据
    df_fund_expire_2 = df_fund_expire[~df_fund_expire['InnerCode'].isin(df_fund_expire_1['InnerCode'])]
    df_fund_expire_2 = df_fund_expire_2[df_fund_expire_2['ReportDate'] <= df_fund_expire_2['third_report']]
    s_cnt = df_fund_expire_2.groupby('InnerCode')['RedeemShares'].count()
    s_cnt.name = 'cnt'
    df_fund_expire_2 = df_fund_expire_2.join(s_cnt, on='InnerCode')
    df_fund_expire_2 = df_fund_expire_2[df_fund_expire_2['cnt'] == 1]
    logger.info(f'df_fund_expire_2: {len(df_fund_expire_2)}')

    df_end_shares = df_end_shares.rename(columns={'EndShares': 'EndShares2'})
    df_fund_expire_2 = df_fund_expire_2.join(df_end_shares.set_index('InnerCode'), on='InnerCode', how='inner')
    df_fund_expire_2['RedeemShares'] = df_fund_expire_2['RedeemShares'] + df_fund_expire_2['EndShares'] - \
                                       df_fund_expire_2['EndShares2']
    df_fund_expire_2 = df_fund_expire_2[cols + ['RedeemShares']]
    logger.info(f'df_fund_expire_2: {len(df_fund_expire_2)}')

    df_fund = df_fund_expire_1.append(df_fund_expire_2)
    return df_fund


# 基金范围过滤
def fund_filter(engine, report_date, start_5y, df_fund, df_issue_shares, df_redemption):
    # df_redemption:    InnerCode, ReportDate, RedeemShares

    # 20250206 转型前后映射关系
    code_mapping = trans_mapping(engine, report_date, df_fund)

    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, IssueStartDate, ShareIssued, MainCode, EstablishmentDate
    df_fund = df_fund.join(df_issue_shares.set_index('InnerCode'), on='InnerCode', how='inner')
    df_fund = df_fund[(df_fund['EstablishmentDate'] >= df_fund['StartDate']) &
                      (pd.isna(df_fund['EndDate']) | (df_fund['EstablishmentDate'] < df_fund['EndDate']))]
    df_fund = df_fund.drop(['StartDate', 'EndDate'], axis=1)
    logger.info(f'[issue] df_fund: {len(df_fund)}')

    df_fund['third_report'] = df_fund['EstablishmentDate'].apply(get_third_report_date)

    # 赎回数据转型前后拼接
    new_mapping = {v: k for k, v in code_mapping.items() if k in df_fund['InnerCode'].tolist()}
    df_redemption = df_redemption.replace({'InnerCode': new_mapping}).drop_duplicates()
    logger.info(f'[replace] df_redemption: {len(df_redemption)}')

    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, IssueStartDate, ShareIssued, ReportDate, RedeemShares
    df_fund = df_fund.join(df_redemption.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'[join] df_fund: {len(df_fund)}')

    # 至少有2个季报数据
    df_fund = df_fund[df_fund['ReportDate'] <= df_fund['third_report']]
    s_cnt = df_fund.groupby('InnerCode')['RedeemShares'].count()
    s_cnt.name = 'cnt'
    df_fund = df_fund.join(s_cnt, on='InnerCode')
    df_fund = df_fund[df_fund['cnt'] >= 2]
    logger.info(f'[>=2] df_fund: {len(df_fund)}')

    # 取出对应前2个季报数据
    df_fund['sort'] = df_fund.groupby('InnerCode')['ReportDate'].rank(ascending=True)
    df_fund = df_fund[df_fund['sort'] != 3]
    logger.info(f'[!=3] df_fund: {len(df_fund)}')

    # 剔除 2个报告期中赎回金额均为0或为空、且两个期末赎回状态均为‘不可赎回’或‘封闭期’

    # 获取赎回状态 InnerCode, EndDate, RedeemType, ApplyingType
    df_redeem_status = get_redeem_status(engine, report_date, start_5y, df_fund)
    logger.info(f'df_redeem_status: {len(df_redeem_status)}')

    df_sum = df_fund.groupby('InnerCode')['RedeemShares'].sum().reset_index()
    df_0 = df_sum[df_sum['RedeemShares'] == 0]
    df_fund_0 = df_fund[df_fund['InnerCode'].isin(df_0['InnerCode'])]
    logger.info(f'df_fund_0: {len(df_fund_0)}')

    df_fund_0 = df_fund_0.merge(df_redeem_status, left_on=['InnerCode', 'ReportDate'],
                                right_on=['InnerCode', 'EndDate'])
    df_tmp = df_fund_0[df_fund_0['RedeemType'] == '可赎回']
    df_del = df_fund_0[~df_fund_0['InnerCode'].isin(df_tmp['InnerCode'])]
    logger.info(f'df_del: {len(df_del)}')

    # # 第二个剔除条件
    # df_fund_1 = df_fund.merge(df_redeem_status, left_on=['InnerCode', 'ReportDate'],
    #                             right_on=['InnerCode', 'EndDate'])
    # df_tmp = df_fund_1[df_fund_1['ApplyingType'] == '不可申购']
    # df_cnt = df_tmp.groupby('InnerCode')['ApplyingType'].count().reset_index()
    # df_del_2 = df_cnt[df_cnt['ApplyingType'] == 2]
    # logger.info(f'df_del_2: {len(df_del_2)}')

    # s_del = df_del['InnerCode'].append(df_del_2['InnerCode']).unique()
    s_del = df_del['InnerCode'].unique()
    logger.info(f's_del: {len(s_del)}')

    df_fund = df_fund[~df_fund['InnerCode'].isin(s_del)]
    cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'MainCode',
            'EstablishmentDate', 'ShareIssued', 'RedeemShares']
    df_fund = df_fund[cols]

    # 两个报告期内赎回份额
    s_redeem = df_fund.groupby('InnerCode')['RedeemShares'].sum()
    df_fund = df_fund[['InnerCode', 'MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName',
                       'EstablishmentDate', 'ShareIssued']].drop_duplicates().join(s_redeem, on='InnerCode')

    # # 至少有2个季报数据, 且对应季报日期的赎回状态为"可赎回"
    # df_fund = df_fund[df_fund['ReportDate'] <= df_fund['third_report']]
    # s_cnt = df_fund.groupby('InnerCode')['RedeemShares'].count()
    # s_cnt.name = 'cnt'
    # df_fund = df_fund.join(s_cnt, on='InnerCode')

    # # 只有2个季报数据
    # df_fund_2 = df_fund[df_fund['cnt'] == 2]
    # df_fund_2 = df_fund_2.merge(df_redeem_status, left_on=['InnerCode', 'ReportDate'], right_on=['InnerCode', 'EndDate'])
    # df_tmp = df_fund_2[df_fund_2['RedeemType'] != '可赎回']
    # df_fund_2 = df_fund_2[~df_fund_2['InnerCode'].isin(df_tmp['InnerCode'])]
    #
    # cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'ShareIssued', 'RedeemShares']
    # df_fund_2 = df_fund_2[cols]
    #
    # # 有3个季报数据
    # df_fund_3 = df_fund[df_fund['cnt'] == 3]
    # df_fund_3 = df_fund_3.merge(df_redeem_status, left_on=['InnerCode', 'ReportDate'], right_on=['InnerCode', 'EndDate'])
    # df_tmp = df_fund_3[df_fund_3['RedeemType'] == '可赎回']
    # s_cnt = df_tmp.groupby('InnerCode')['RedeemShares'].count()
    # s_cnt.name = 'cnt2'
    # df_fund_3 = df_fund_3.join(s_cnt, on='InnerCode')
    # df_fund_3 = df_fund_3[df_fund_3['cnt2'] >= 2]

    return df_fund


def trans_mapping(engine, report_date, df_fund_target):
    sql = f'''select distinct InnerCode, EstablishmentDate, TransCode 
              from jydb.{MF_FundArchives}
              where EstablishmentDate < '{report_date}'
        '''
    df_trans = pd.read_sql(sql, engine)
    logger.info(f'df_trans: {len(df_trans)}')

    def get_lst(df_input):
        return df_input.sort_values(by='EstablishmentDate', ascending=False)['InnerCode'].to_list()

    s = df_trans.groupby('TransCode').apply(get_lst)  # mapping
    code_lst = [i for i in s.values if len(i) > 1]
    code_mapping = dict()
    for code in df_fund_target['InnerCode']:
        for i in code_lst:
            if code in i:
                for j in i[i.index(code) + 1:]:
                    code_mapping[j] = code
    logger.info(f'code_mapping: {len(code_mapping)}')
    return code_mapping


def shzq_com_rank_issuequality():
    logger.info(f'start shzq_com_rank_issuequality ----------------------')

    flag, report_date = check_date()
    # flag = True
    logger.info(f'flag: {flag}  report_date: {report_date}')

    # cross_year_flag = not report_date.is_year_end  # 如果截止日期不是12-31，则为06-30，按滚动年计算就是跨年
    # logger.info(f'cross_year_flag: {cross_year_flag}')

    if flag:
        try:
            period_dict = get_period_dict(report_date)
            logger.info(f'period_dict: {period_dict}')

            start_3y = period_dict[3][0] + relativedelta(days=1)
            start_5y = period_dict[5][0] + relativedelta(days=1)
            logger.info(f'start_5y: {start_5y} start_3y: {start_3y}')

            engine = DbUtil.get_engine('jywinnet')

            df_fund_type = get_fund_type(engine, report_date, start_5y)
            df_fund_com = get_fund_com(engine, report_date, start_5y)

            # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate, MainCode, EstablishmentDate
            df_fund_target = df_fund_type.join(df_fund_com.set_index('InnerCode'), on='InnerCode', how='inner')
            df_fund_target = df_fund_target.drop_duplicates()
            logger.info(f'df_fund_target: {len(df_fund_target)}')

            # 查询成立日期  InnerCode, StartDate, ExpireDate, InvestAdvisorCode
            df_date = get_fund_date(engine)
            logger.info(f'df_date: {len(df_date)}')

            # 获取规模数据 InnerCode, EndDate, NetAssetsValue
            df_nav = get_asset(engine, report_date, start_5y)
            logger.info(f'df_nav: {len(df_nav)}')

            # 发行[认购]份额 InnerCode, ShareIssued
            df_issue_shares = get_issue_shares(engine)
            logger.info(f'df_issue_shares: {len(df_issue_shares)}')

            # 获取基金赎回金额 InnerCode, ReportDate, RedeemShares, EndShares
            df_redemption = get_redemption(engine, report_date, start_5y)
            logger.info(f'df_redemption: {len(df_redemption)}')

            # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, EstablishmentDate,ShareIssued, RedeemShares, MainCode
            df_fund = fund_filter(engine, report_date, start_5y, df_fund_target, df_issue_shares, df_redemption)
            logger.info(f'[filter] df_fund: {len(df_fund)}')

            # 基金提前到期情况
            # 假如基金披露一次季报，其第二个赎回额用前一个报告期基金份额减去到期日基金份额；假如基金未披露季报，其赎回额为其发行份额
            df_fund_expire = get_fund_expire(report_date, df_fund_target, df_date)
            df_fund_expire = df_fund_expire[['InnerCode', 'MainCode', 'EstablishmentDate',
                                             'InvestAdvisorCode', 'InvestAdvisorAbbrName']]
            logger.info(f'df_fund_expire: {len(df_fund_expire)}')
            # 剔除已经纳入过的基金
            df_fund_expire = df_fund_expire[~df_fund_expire['InnerCode'].isin(df_fund['InnerCode'])]
            logger.info(f'[target] df_fund_expire: {len(df_fund_expire)}')

            df_end_shares = get_end_shares(engine, df_date)
            logger.info(f'df_end_shares: {len(df_end_shares)}')

            df_fund_expire = fund_expire_filter(df_fund_expire, df_issue_shares, df_redemption, df_end_shares)
            logger.info(f'[filter] df_fund_expire: {len(df_fund_expire)}')

            # 需要合并提前到期的基金数据
            if len(df_fund_expire) > 0:
                df_fund = df_fund.append(df_fund_expire)
                logger.info(f'[union_expire] df_fund: {len(df_fund)}')

            s_main, df_main_info = get_main_fund(engine)
            # 剔除主基金不在区间内的非主基金
            df_not_main = df_fund[~df_fund['InnerCode'].isin(s_main)]
            df_main = df_fund[df_fund['InnerCode'].isin(s_main)]
            logger.info(f'df_main: {len(df_main)} df_not_main: {len(df_not_main)}')

            df_tmp = df_main_info[(df_main_info['InnerCode'].isin(df_not_main['InnerCode'])) &
                                  (~df_main_info['MainCode'].isin(df_main['MainCode']))]
            df_fund = df_fund[~df_fund['InnerCode'].isin(df_tmp['InnerCode'])]
            logger.info(f'[delete_not_main] df_fund: {len(df_fund)}')

            # 计算五年期、三年期的赎回额和总规模 InvestAdvisorCode, InvestAdvisorAbbrName, ShareIssued, RedeemShares, IssueCnt
            df_5y, df_3y = get_com_redemption(df_fund, start_3y, s_main)
            logger.info(f'df_3y: {len(df_3y)}')
            logger.info(f'df_5y: {len(df_5y)}')

            # 计算净申购占比 [=净申购金额/总申购金额]
            df_5y['Period'] = 5
            df_3y['Period'] = 3

            df_5y = df_5y[df_5y['ShareIssued'] > 0]
            df_3y = df_3y[df_3y['ShareIssued'] > 0]
            df_5y['IndicatorValue'] = 1 - df_5y['RedeemShares'] / df_5y['ShareIssued']
            df_3y['IndicatorValue'] = 1 - df_3y['RedeemShares'] / df_3y['ShareIssued']

            # pdb.set_trace()

            df_5y = df_5y.rename(columns={'RedeemShares': 'Redemption', 'ShareIssued': 'IssueSize'})
            df_3y = df_3y.rename(columns={'RedeemShares': 'Redemption', 'ShareIssued': 'IssueSize'})

            # 排名 ----------------------------------------------------
            s_com_5 = df_5y['InvestAdvisorCode'].drop_duplicates()
            s_com_3 = df_3y['InvestAdvisorCode'].drop_duplicates()
            # InvestAdvisorCode, size_nomoney
            df_size_nomoney_5 = get_com_size_nomoney(s_com_5, df_nav, df_date, 5, report_date, start_5y)
            df_size_nomoney_3 = get_com_size_nomoney(s_com_3, df_nav, df_date, 3, report_date, start_3y)

            # InvestAdvisorCode, InvestAdvisorAbbrName, Period, IndicatorValue,
            # Group, Rank, SubscriptionNet, SubscriptionAll
            df_5y = calc_indicator_rank(df_5y, df_size_nomoney_5)
            df_3y = calc_indicator_rank(df_3y, df_size_nomoney_3)

            # 合并及入库
            df_all = pd.concat([df_5y, df_3y], ignore_index=True)
            df_all['EndDate'] = report_date

            write_db(df_all)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_com_rank_issuequality finish')


if __name__ == '__main__':
    shzq_com_rank_issuequality()
