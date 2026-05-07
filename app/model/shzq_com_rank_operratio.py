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


# 20241226 sp12 基金公司偏股基金-持营占比排名
# 更新频率：半年更新，3月31日后第2个工作日更新上年12月31日数据，8月31日后第2个工作日更新当年6月30日数据 定时任务crontab： 25 23 1-10 4,9 *
# 基金范围：
# 0 以主基金口径计算申购额
# 1 申购：至统计截止日期基金成立的 [主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020] (20250211 取消满一年的要求)
# 2 申购：每一年样本认定：每一年样本需满足基金成立日期与生效日期孰晚必须在当年截止日之前，基金到期日必须在该年起始日之后或为空，才算该年的样本
# 3 认购：统计期内公司发行的基金，同一基金的不同份额需分别计算

# 公司范围：
# 公司旗下在数据截止日期前推三、五年至少有1个上述类型基金且在数据截止日期后有1个上述类型基金

# 排名规则
# 1 分为三组：以三（五）年平均非货规模为阈值，高于1000亿的为大公司组；间于200亿与1000亿元之间的为中公司组；低于200亿元的为小公司组
# 2 同一组别下的满足条件的公司样本需满10个才参与排名
# 3 持营占比越大排名越靠前

SHZQ_ComRank_OperRatio = 'SHZQ_ComRank_OperRatio'
tn_type = 'MFE_FundTypeII'
tn_type_change = 'MFE_FundTypeChangeII'

# jydb
MF_FundArchives = 'MF_FundArchives'
MF_InvestAdvisorOutline = 'MF_InvestAdvisorOutline'
MF_MainFinancialIndexQ = 'MF_MainFinancialIndexQ'
MF_IssueAndListing = 'MF_IssueAndListing'
SecuMain = 'SecuMain'
MF_NVChange = 'MF_NVChange'

periods = [3, 5]  # 三年期、五年期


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
    # run_day = pd.to_datetime('2024-05-31')  # debug
    logger.info(f'run_day: {run_day}')
    year = run_day.year
    month = run_day.month

    if 4 <= month < 9:  # 4月份
        report_date = str(year-1) + '-12-31'
        specific_date = str(year) + '-03-31'
    else:  # 9月份
        report_date = str(year) + '-06-30'
        specific_date = str(year) + '-08-31'

    # 运行日期要求：指定日期（3月31日或者8月31日）后的第2个工作日
    date_target = get_trading_day_nth(specific_date, 2)
    logger.info(f'date_target: {date_target}')

    if run_day == date_target:
        flag = True
    elif run_day > date_target:
        engine = DbUtil.get_engine('jywinnet')
        # 当期数据为空的情况
        sql = f'''select count(*) as cnt from {SHZQ_ComRank_OperRatio} where EndDate='{report_date}'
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


# 20250214 获取封闭式基金
def get_fund_fb(engine, report_date, start_5y):
    # 基金类型
    sql = f'''select InnerCode, StartDate, EndDate
              from {tn_type_change}
              where left(FundType, 2)='16'
    '''
    df_fund_fb = pd.read_sql(sql, engine)
    df_fund_fb = df_fund_fb.drop_duplicates()
    logger.info(f'df_fund_fb: {len(df_fund_fb)}')

    # 过滤日期
    df_fund_fb = df_fund_fb[pd.isna(df_fund_fb['EndDate']) | (df_fund_fb['EndDate'] > start_5y)]
    df_fund_fb = df_fund_fb[df_fund_fb['StartDate'] <= report_date]
    logger.info(f'[date_filter] df_fund_fb: {len(df_fund_fb)}')
    return df_fund_fb


def get_fund(engine, report_date, start_5y):
    # start_1y = report_date - relativedelta(years=1)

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

    # 基金公司和基金简称
    sql = f'''select a.InnerCode, a.EstablishmentDate, b.InvestAdvisorCode, b.InvestAdvisorAbbrName, c.SecuAbbr
              from jydb.{MF_FundArchives} a
              inner join jydb.{MF_InvestAdvisorOutline} b on b.InvestAdvisorCode = a.InvestAdvisorCode
              left join jydb.{SecuMain} c on c.InnerCode = a.InnerCode
              where a.EstablishmentDate is not null
    '''
    df_fund_com = pd.read_sql(sql, engine)
    df_fund_com = df_fund_com.drop_duplicates()
    logger.info(f'df_fund_com: {len(df_fund_com)}')

    # df_fund_com = df_fund_com[~df_fund_com['SecuAbbr'].str.contains('持有期')]
    # logger.info(f'[del_cyq] df_fund_com: {len(df_fund_com)}')

    df_target = df_fund_type.join(df_fund_com.set_index('InnerCode'), on='InnerCode', how='inner')
    # 成立日期与类型生效日期孰晚
    df_target['StartDate'] = np.where(df_target['StartDate'] < df_target['EstablishmentDate'],
                                      df_target['EstablishmentDate'], df_target['StartDate'])

    # 认购：发行日期和成立日期需均在统计期间才纳入样本
    df_target = df_target[df_target['EstablishmentDate'] <= report_date]
    cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'StartDate', 'EndDate', 'EstablishmentDate']
    df_target = df_target[cols]

    return df_target


# 获取主代码基金
def get_main_fund(engine):
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from {tn_fund} 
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
    return s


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


# 合并时间区间
def combine(df):
    df_tmp = df.sort_values(by='StartDate')
    merged = [(df_tmp['StartDate'].iloc[0], df_tmp['EndDate'].iloc[0])]
    for i in range(1, len(df_tmp)):
        start = df_tmp['StartDate'].iloc[i]
        end = df_tmp['EndDate'].iloc[i]
        if start == merged[-1][1]:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))

    merged_df = pd.DataFrame(merged, columns=['StartDate','EndDate'])
    return merged_df


def get_transfomation_date(engine):
    sql = f'''select DISTINCT InnerCode, RelatedInnerCode, TransformationDate from jydb.MF_Transformation 
    '''
    df = pd.read_sql(sql, engine)
    # logger.info(f'df: {len(df)}')

    return df


# 合并数据
def union_data(df, df_date, end_i, cross_year_flag):
    # df_date: InnerCode, StartDate, ExpireDate, InvestAdvisorCode
    # 计算06-30的合计
    df_1 = df[df['ReportDate'].dt.month <= 6]
    df_1['ReportDate'] = df_1['ReportDate'].apply(lambda x: pd.to_datetime(str(x.year) + '-06-30'))
    df_1 = df_1.groupby(['InnerCode', 'ReportDate', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).sum().reset_index()

    # 计算12-30的合计
    df_2 = df[~((df['ReportDate'].dt.month == 6) & (df['ReportDate'].dt.day == 30))]

    # 删除字段都是0的行
    numeric_cols = df_2.select_dtypes(include=[np.floating]).columns
    logger.info(numeric_cols)
    condition = (df_2[numeric_cols] == 0).all(axis=1)
    df_2 = df_2[~condition]

    df_2['ReportDate'] = df_2['ReportDate'].apply(lambda x: pd.to_datetime(str(x.year) + '-12-31'))
    df_2 = df_2.groupby(['InnerCode', 'ReportDate', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).sum().reset_index()

    # 若基金提前到期未披露年报，则用半年报替代
    if not cross_year_flag:
        df_tmp = df_date[df_date['ExpireDate'] <= end_i]
        df_tmp = df_tmp[(~df_tmp['InnerCode'].isin(df_2['InnerCode'])) &
                        (df_tmp['InnerCode'].isin(df_1['InnerCode']))]

        df_1_1 = df_1[~df_1['InnerCode'].isin(df_tmp['InnerCode'])]
        df_1_2 = df_1[df_1['InnerCode'].isin(df_tmp['InnerCode'])]
        df_1_2['ReportDate'] = df_1_2['ReportDate'].apply(lambda x: pd.to_datetime(str(x.year) + '-12-31'))
        df_1 = df_1_1.append(df_1_2, ignore_index=True)

    df = df_1.append(df_2, ignore_index=True)
    return df


def process_trans(df_ar, df_fund, df_transfomation_date, df_date, middle_i,
                  code_mapping, start_i, end_i, cross_year_flag=False):
    # 1 转型前后都满足基金类型条件，合并申赎数据，否则：
    # 2 转型前后季报数据分开披露的情况：只取满足基金类型条件的基金数据，否则：
    # 3 不取改基金的申赎数据

    # 删除转型但代码不变的数据
    df_transfomation_date = df_transfomation_date[df_transfomation_date['InnerCode'] != df_transfomation_date['RelatedInnerCode']]

    df_fund = df_fund.join(df_date[['InnerCode', 'ExpireDate']].set_index('InnerCode'), on='InnerCode')

    # 第1部分：基金代码无变化，滚动年内成立且全部时段满足基金类型条件的基金
    df_cl = df_date[(df_date['StartDate'] > start_i) & (df_date['StartDate'] <= end_i)]
    df_fund_1 = df_fund[(df_fund['InnerCode'].isin(df_cl['InnerCode'])) &
                        (~df_fund['InnerCode'].isin(df_transfomation_date['InnerCode'])) &
                        (df_fund['StartDate'] > (start_i + relativedelta(days=1))) &
                        (df_fund['StartDate'] <= end_i) &
                        (pd.isna(df_fund['EndDate']) | (df_fund['EndDate'] >= end_i) |
                         (df_fund['EndDate'] == df_fund['ExpireDate']))]
    df_fund_1 = df_fund_1[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
    df_ar_1 = df_ar.join(df_fund_1.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'df_ar_1: {len(df_ar_1)}')

    # 第2部分：基金代码无变化，滚动年内全部满足基金类型条件的基金
    df_fund_2 = df_fund[(df_fund['StartDate'] <= (start_i + relativedelta(days=1))) &
                        (~df_fund['InnerCode'].isin(df_transfomation_date['InnerCode'])) &
                        (pd.isna(df_fund['EndDate']) | (df_fund['EndDate'] >= end_i) |
                         (df_fund['EndDate'] == df_fund['ExpireDate']))]
    df_fund_2 = df_fund_2[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
    df_ar_2 = df_ar.join(df_fund_2.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'df_ar_2: {len(df_ar_2)}')

    # 20251022 需求改动：删除封闭式基金相关内容
    # # 第3部分：基金代码无变化，滚动年内取封闭式基金转型而来并且满足基金类型条件的基金（只取转型后的数据）
    # fund_before = df_fund_1['InnerCode'].append(df_fund_2['InnerCode'])
    # df_fund_3 = df_fund[(~df_fund['InnerCode'].isin(fund_before)) &
    #                     (~df_fund['InnerCode'].isin(df_transfomation_date['InnerCode']))]
    #
    # # 在该滚动年内转型的封闭式基金
    # fb = df_fund_fb[(df_fund_fb['EndDate'] > start_i) & (df_fund_fb['EndDate'] <= end_i)]
    #
    # fb = fb[['InnerCode', 'EndDate']].rename(columns={'EndDate': 'StartDate'})
    # df_fund_3 = pd.merge(fb, df_fund_3, on=['InnerCode', 'StartDate'])
    # df_fund_3 = df_fund_3[pd.isna(df_fund_3['EndDate']) | (df_fund_3['EndDate'] >= end_i) |
    #                       (df_fund_3['EndDate'] == df_fund_3['ExpireDate'])]
    # df_ar_3 = df_ar.join(df_fund_3.set_index('InnerCode'), on='InnerCode', how='inner')
    # df_ar_3 = df_ar_3[df_ar_3['ReportDate'] >= df_ar_3['StartDate']]
    # logger.info(f'df_ar_3: {len(df_ar_3)}')

    # 20251029：修改
    # 第3部分：基金代码无变化，滚动年：前半年发生转型且未分别披露，需统计后半年的数据（后半年发生转型且未分别披露，数据都不要）
    fund_before = df_fund_1['InnerCode'].append(df_fund_2['InnerCode'])
    df_fund_3 = df_fund[(~df_fund['InnerCode'].isin(fund_before)) &
                        (~df_fund['InnerCode'].isin(df_transfomation_date['InnerCode']))]

    # 前半年发生转型的基金
    df_ar_3 = df_fund_3[(df_fund_3['StartDate'] > start_i) & (df_fund_3['StartDate'] <= middle_i)]
    df_ar_3['ReportDate'] = df_ar_3['StartDate'].apply(lambda x: x - relativedelta(days=1))  # DateBefore
    df_tmp = pd.merge(df_ar, df_ar_3[['InnerCode', 'ReportDate']], on=['InnerCode', 'ReportDate'])
    df_ar_3 = df_ar_3[~df_ar_3['InnerCode'].isin(df_tmp['InnerCode'])]  # 未分别披露
    del df_ar_3['ReportDate']
    df_ar_3 = df_ar.join(df_ar_3.set_index('InnerCode'), on='InnerCode', how='inner')
    df_ar_3 = df_ar_3[(df_ar_3['ReportDate'] > middle_i) &
                      (pd.isna(df_ar_3['EndDate']) | (df_ar_3['ReportDate'] < df_ar_3['EndDate']))]
    logger.info(f'df_ar_3: {len(df_ar_3)}')

    # 第4部分：基金代码无变化，发生转型，转型前后只有一个满足基金类型条件并且分别披露季报数据
    fund_before = fund_before.append(df_fund_3['InnerCode'])
    df_fund_4 = df_fund[(~df_fund['InnerCode'].isin(fund_before)) &
                        (~df_fund['InnerCode'].isin(df_transfomation_date['InnerCode']))]

    # 转型后符合的基金
    df_fund_4_a = df_fund_4[(df_fund_4['StartDate'] > start_i) & (df_fund_4['StartDate'] <= end_i)]
    df_fund_4_a['ReportDate'] = df_fund_4_a['StartDate'].apply(lambda x: x - relativedelta(days=1))  # DateBefore
    df_tmp = pd.merge(df_ar, df_fund_4_a[['InnerCode', 'ReportDate']], on=['InnerCode', 'ReportDate'])
    df_fund_4_a = df_fund_4_a[df_fund_4_a['InnerCode'].isin(df_tmp['InnerCode'])]
    del df_fund_4_a['ReportDate']
    df_ar_4_a = df_ar.join(df_fund_4_a.set_index('InnerCode'), on='InnerCode', how='inner')
    df_ar_4_a = df_ar_4_a[(df_ar_4_a['ReportDate'] >= df_ar_4_a['StartDate']) &
                      (pd.isna(df_ar_4_a['EndDate']) | (df_ar_4_a['ReportDate'] < df_ar_4_a['EndDate']))]
    logger.info(f'df_ar_4_a: {len(df_ar_4_a)}')

    # 转型前符合的基金
    df_fund_4_b = df_fund_4[(df_fund_4['StartDate'] <= start_i) &
                            (df_fund_4['EndDate'] <= end_i)]
    df_fund_4_b['ReportDate'] = df_fund_4_b['EndDate'].apply(lambda x: x - relativedelta(days=1))  # DateBefore
    df_tmp = pd.merge(df_ar, df_fund_4_b[['InnerCode', 'ReportDate']], on=['InnerCode', 'ReportDate'])
    df_fund_4_b = df_fund_4_b[df_fund_4_b['InnerCode'].isin(df_tmp['InnerCode'])]
    del df_fund_4_b['ReportDate']
    df_ar_4_b = df_ar.join(df_fund_4_b.set_index('InnerCode'), on='InnerCode', how='inner')
    df_ar_4_b = df_ar_4_b[(df_ar_4_b['ReportDate'] >= df_ar_4_b['StartDate']) &
                          (df_ar_4_b['ReportDate'] < df_ar_4_b['EndDate'])]
    logger.info(f'df_ar_4_b: {len(df_ar_4_b)}')

    df_fund_4 = df_fund_4_a.append(df_fund_4_b)
    df_ar_4 = df_ar_4_a.append(df_ar_4_b)
    logger.info(f'df_ar_4: {len(df_ar_4)}')

    # 第5部分：基金代码因转型而变化，滚动年内全部满足基金类型条件的基金
    fund_before = fund_before.append(df_fund_4['InnerCode'])
    df_fund_5 = df_fund[~df_fund['InnerCode'].isin(fund_before)].\
        replace({'InnerCode': code_mapping}).drop_duplicates()

    df_fund_5 = df_fund_5.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(combine)\
        .reset_index()  # 合并日期

    df_fund_5 = df_fund_5.join(df_date[['InnerCode', 'ExpireDate']].set_index('InnerCode'), on='InnerCode')
    df_fund_5 = df_fund_5[(df_fund_5['StartDate'] <= (start_i + relativedelta(days=1))) &
                          (pd.isna(df_fund_5['EndDate']) | (df_fund_5['EndDate'] >= end_i) |
                           (df_fund_5['EndDate'] == df_fund_5['ExpireDate']))]
    df_fund_5 = df_fund_5[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
    df_ar_trans = df_ar.replace({'InnerCode': code_mapping}).drop_duplicates()
    df_ar_5 = df_ar_trans.join(df_fund_5.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'df_ar_5: {len(df_ar_5)}')

    # 第6部分：基金代码因转型而变化，滚动年内只取满足基金类型条件的基金代码
    fund_tmp = [k for k, v in code_mapping.items() if v in df_fund_5['InnerCode'].tolist()]
    s_fund_before = fund_before.append(df_fund_5['InnerCode'])
    s_fund_before = list(s_fund_before) + fund_tmp
    df_fund_6 = df_fund[~df_fund['InnerCode'].isin(s_fund_before)]

    if cross_year_flag:
        start_i = pd.to_datetime(str(start_i.year - 1) + '-12-31')
    # 首先找出存在时间交集的基金
    df_fund_6 = df_fund_6[((df_fund_6['StartDate'] > start_i) & (df_fund_6['StartDate'] <= end_i)) |
                          ((df_fund_6['EndDate'] > (start_i + relativedelta(days=1))) & (df_fund_6['EndDate'] <= end_i))]

    def check(row):
        code = row['InnerCode']
        start = row['StartDate']
        end = row['EndDate']
        expire = row['ExpireDate']
        df_code = df_transfomation_date[df_transfomation_date['InnerCode'] == code]
        df_code_related = df_transfomation_date[df_transfomation_date['RelatedInnerCode'] == code]
        cnt = len(df_code[(df_code['TransformationDate'] > start_i) & (df_code['TransformationDate'] <= end_i)])
        cnt_related = len(df_code_related[(df_code_related['TransformationDate'] > start_i) &
                                          (df_code_related['TransformationDate'] <= end_i)])
        if start_i < start < end <= end_i:
            if cnt == 1 and (cnt_related == 1 or expire <= end_i):
                return 1
        elif start_i < start <= end_i:
            if cnt == 1:
                return 1
        else:
            if cnt_related == 1 or expire <= end_i:
                return 1
        return 0

    # 判断转型情况
    df_fund_6['flag'] = df_fund_6.apply(check, axis=1)
    df_fund_6 = df_fund_6[df_fund_6['flag'] == 1]
    df_fund_6 = df_fund_6[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
    df_ar_6 = df_ar.join(df_fund_6.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'df_ar_6: {len(df_ar_6)}')

    # df_ar = df_ar_1.append(df_ar_2).append(df_ar_4).append(df_ar_5).append(df_ar_6)
    df_ar = df_ar_1.append(df_ar_2).append(df_ar_3).append(df_ar_4).append(df_ar_5).append(df_ar_6)
    df_ar = df_ar[['InnerCode', 'ReportDate', 'ApplyingMoney', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']]

    df_ar = df_ar.replace({'InnerCode': code_mapping}).drop_duplicates()

    # 20250228 截至上一年12月31日的基金申购款直接取年报数据，若基金提前到期未披露年报，则用半年报替代
    df_ar = union_data(df_ar, df_date, end_i, cross_year_flag)
    return df_ar


# 获取基金申购金额
def get_applying(engine, report_date, start_5y):
    logger.info('get_applying')
    # 滚动年需要多查一个报告期
    start_5y = start_5y - relativedelta(months=6)
    sql = f'''select InnerCode, ReportDate, ApplyingMoney
              from jydb.{MF_NVChange} 
              where ReportDate between '{start_5y}' and '{report_date}'
    '''

    df = pd.read_sql(sql, engine)
    df = df.fillna({'ApplyingMoney': 0})

    logger.info(f'df: {len(df)}')
    return df


# 获取发行[认购]份额
def get_issue_shares(engine, report_date, start_5y, df_fund):

    sql = f'''select DISTINCT InnerCode, IssueStartDate, ShareIssued
              from jydb.{MF_IssueAndListing}
              where IssueStartDate is not null and ShareIssued is not null
                and IssueStartDate between '{start_5y}' and '{report_date}'
    '''
    df_issue_shares = pd.read_sql(sql, engine)
    # logger.info(f'df_issue_shares: {len(df_issue_shares)}')

    df_issue_shares = df_issue_shares.join(df_fund[['InnerCode', 'EstablishmentDate']].set_index('InnerCode'),
                                           on='InnerCode')
    # 20250219 发行日期取与成立日期孰大
    df_issue_shares['IssueStartDate'] = np.where(df_issue_shares['IssueStartDate'] < df_issue_shares['EstablishmentDate'],
                                                 df_issue_shares['EstablishmentDate'], df_issue_shares['IssueStartDate'])
    del df_issue_shares['EstablishmentDate']
    return df_issue_shares


# 计算五年期、三年期的总认购额 InvestAdvisorCode, InvestAdvisorAbbrName, ShareIssued
def get_com_shares(df_issue_shares, df_fund, code_mapping, start_3y):
    # df_issue_shares: InnerCode, IssueStartDate, ShareIssued

    # InnerCode, IssueStartDate, ShareIssued, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
    df = df_issue_shares.join(df_fund.set_index('InnerCode'), on='InnerCode', how='inner')

    # 20250113 发行时必须满足基金类型的要求
    df = df[(df['IssueStartDate'] >= df['StartDate']) &
            (pd.isna(df['EndDate']) | (df['IssueStartDate'] < df['EndDate']))]
    df = df.drop_duplicates(subset=['InnerCode'])

    # 5年区间
    df_5 = df.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ShareIssued'].sum().reset_index()

    # 3年区间
    df_3 = df[df['IssueStartDate'] >= start_3y].groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ShareIssued'] \
        .sum().reset_index()

    return df_5, df_3


# 总申购总额：五年期和三年期
def get_com_apply_all(df_ar, df_fund, df_transfomation_date, df_date, df_fund_fb,
                      code_mapping, report_date, cross_year_flag):
    # df_ar: InnerCode, ReportDate, ApplyingMoney
    # df_date: InnerCode, StartDate, ExpireDate, InvestAdvisorCode
    logger.info(f'get_com_apply_all')
    df_lst = []
    if cross_year_flag:  # 跨年
        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            middle_i = start_i + pd.offsets.YearEnd()
            end_i = start_i + relativedelta(years=1)
            logger.info(f'start_i: {start_i} middle_i: {middle_i} end_i: {end_i}')

            start_tmp = pd.to_datetime(str(start_i.year-1) + '-12-31')
            df_i = df_ar[(df_ar['ReportDate'] > start_tmp) & (df_ar['ReportDate'] <= end_i)]
            # 20250212 修改需求：
            # 1 转型前后都满足基金类型条件，合并申赎数据，否则：
            # 2 转型前后季报数据分开披露的情况：只取满足基金类型条件的基金数据，否则：
            # 3 不取该基金的申赎数据
            df_i = process_trans(df_i, df_fund, df_transfomation_date, df_date, middle_i,
                                 code_mapping, start_i, end_i, True)
            df_i = df_i[(df_i['ReportDate'] >= start_i) & (df_i['ReportDate'] <= end_i)]

            # 截至6月30日的基金申购款取当年半年报数据+前一年年报数据-前一年半年报数据
            def get_apply(df):
                v_lst = []
                for dt in [start_i, middle_i, end_i]:
                    v = df[df['ReportDate'] == dt]
                    if v.empty:
                        v = 0
                    else:
                        v = v['ApplyingMoney'].iloc[0]
                    v_lst.append(v)

                # 如基金样本期间半年报申购金额大于年报申购金额，不予采信，当期总申购统一置为0
                if v_lst[0] > v_lst[1]:
                    r = 0
                else:
                    r = v_lst[2] + v_lst[1] - v_lst[0]
                return r

            # 计算基金的滚动年净申购额、总申购金额
            df_i = df_i.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(get_apply)
            df_i.name = 'ApplyingMoney'

            df_i = df_i.reset_index()
            # logger.info(df_i.head(3))

            # 计算基金公司的滚动年
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ApplyingMoney'].sum()\
                .reset_index()
            logger.info(f'df_i: {len(df_i)}')
            df_lst.append(df_i)

    else:  # 不跨年
        # df_ar = df_ar[df_ar['ReportDate'].dt.is_year_end]

        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            middle_i = start_i + relativedelta(months=6)
            end_i = start_i + relativedelta(years=1)
            logger.info(f'end_i: {end_i}')

            df_i = df_ar[(df_ar['ReportDate'] > start_i) & (df_ar['ReportDate'] <= end_i)]
            df_i = process_trans(df_i, df_fund, df_transfomation_date, df_date, middle_i,
                                 code_mapping, start_i, end_i)

            # 截至上一年12月31日的基金申购款直接取年报数据
            df_i = df_i[df_i['ReportDate'] == end_i]

            # 计算基金公司
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ApplyingMoney'].sum()\
                .reset_index()
            logger.info(f'df_i: {len(df_i)}')
            df_lst.append(df_i)

    logger.info(f'df_lst: {len(df_lst)}')
    # 公司范围：公司旗下在数据截止日期前推三、五年至少有1个上述类型基金且在数据截止日期后有1个上述类型基金
    df_5, df_3 = com_filter(df_lst, df_fund, report_date)

    return df_5, df_3


# 公司范围：公司旗下在统计期初和期末至少有1个上述类型基金
def com_filter(df_lst, df_fund, report_date):
    start_3y = report_date - relativedelta(years=3) + relativedelta(days=1)
    start_5y = report_date - relativedelta(years=5) + relativedelta(days=1)

    # 五年期
    df_5 = pd.concat(df_lst, ignore_index=True)
    logger.info(f'df_5: {len(df_5)}')
    com_5 = df_5.join(df_fund.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                      on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
    com_5_a = com_5[(pd.isna(com_5['EndDate']) | (com_5['EndDate'] > report_date))]['InvestAdvisorCode']
    com_5_b = com_5[com_5['StartDate'] <= start_5y]['InvestAdvisorCode']
    com_5 = list(set(com_5_a).intersection(set(com_5_b)))  # 取交集
    df_5 = df_5[df_5['InvestAdvisorCode'].isin(com_5)]
    logger.info(f'[com_target] df_5: {len(df_5)}')

    # 三年期
    df_3 = pd.concat(df_lst[:3], ignore_index=True)
    logger.info(f'df_3: {len(df_3)}')
    com_3 = df_3.join(df_fund.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                      on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
    com_3_a = com_3[(pd.isna(com_3['EndDate']) | (com_3['EndDate'] > report_date))]['InvestAdvisorCode']
    com_3_b = com_3[com_3['StartDate'] <= start_3y]['InvestAdvisorCode']
    com_3 = list(set(com_3_a).intersection(set(com_3_b)))  # 取交集
    df_3 = df_3[df_3['InvestAdvisorCode'].isin(com_3)]
    logger.info(f'[com_target] df_3: {len(df_3)}')

    # 求和
    df_5 = df_5.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ApplyingMoney'].sum().reset_index()
    df_3 = df_3.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['ApplyingMoney'].sum().reset_index()

    return df_5, df_3


def write_db(df):
    db_cnt = len(df)
    logger.info(f'db_cnt: {db_cnt}')
    if db_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_ComRank_OperRatio} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_ComRank_OperRatio, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def get_fund_date(engine, df_fund):
    # 查询成立日期和生效日期的孰晚值
    sql = f'''select InnerCode, EstablishmentDate, ExpireDate, InvestAdvisorCode
              from jydb.{MF_FundArchives}
              where EstablishmentDate is not null
    '''
    df_date = pd.read_sql(sql, engine)
    # df_date['StartDate'] = np.where(pd.isna(df_date['ListedDate']), df_date['EstablishmentDate'], df_date['ListedDate'])

    # df = df_fund.groupby('InnerCode')['StartDate'].min()
    # df_date = df_date.join(df, on='InnerCode')
    # df_date['StartDate'] = np.where(df_date['StartDate'] > df_date['EstablishmentDate'], df_date['StartDate'],
    #                                 df_date['EstablishmentDate'])
    # df_date = df_date[['InnerCode', 'StartDate', 'ExpireDate', 'InvestAdvisorCode']]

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
    # 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period', 'IndicatorValue', 'SubscriptionShares', 'SubscriptionAll'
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
                 'Group', 'IndicatorValue', 'Rank', 'SubscriptionShares', 'SubscriptionAll']]
    return df_r


def shzq_com_rank_operratio():
    logger.info(f'start shzq_com_rank_operratio ----------------------')

    flag, report_date = check_date()
    # flag = True
    logger.info(f'flag: {flag}  report_date: {report_date}')

    cross_year_flag = not report_date.is_year_end  # 如果截止日期不是12-31，则为06-30，按滚动年计算就是跨年
    logger.info(f'cross_year_flag: {cross_year_flag}')

    if flag:
        try:
            period_dict = get_period_dict(report_date)
            logger.info(f'period_dict: {period_dict}')

            start_3y = period_dict[3][0] + relativedelta(days=1)
            start_5y = period_dict[5][0] + relativedelta(days=1)
            logger.info(f'start_5y: {start_5y} start_3y: {start_3y}')

            engine = DbUtil.get_engine('jywinnet')

            # InnerCode, StartDate, EndDate
            df_fund_fb = get_fund_fb(engine, report_date, start_5y)

            # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate, EstablishmentDate
            df_fund = get_fund(engine, report_date, start_5y)
            logger.info(f'df_fund: {len(df_fund)}')

            # 转型前后映射关系
            code_mapping = trans_mapping(engine, report_date, df_fund)

            # 发行[认购]份额 InnerCode, IssueStartDate, ShareIssued
            df_issue_shares = get_issue_shares(engine, report_date, start_5y, df_fund)
            logger.info(f'df_issue_shares: {len(df_issue_shares)}')

            # 计算五年期、三年期的总认购额 InvestAdvisorCode, InvestAdvisorAbbrName, ShareIssued
            df_5y_s, df_3y_s = get_com_shares(df_issue_shares, df_fund, code_mapping, start_3y)
            logger.info(f'df_3y_s: {len(df_3y_s)}')
            logger.info(f'df_5y_s: {len(df_5y_s)}')

            del df_fund['EstablishmentDate']

            # 合并日期
            df_fund = df_fund.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(combine) \
                .reset_index()

            s_main = get_main_fund(engine)
            df_fund_main = df_fund[df_fund['InnerCode'].isin(s_main)]  # 申购：以主基金口径计算
            logger.info(f'df_fund_main: {len(df_fund_main)}')

            # 查询成立日期和生效日期的孰晚值  InnerCode, StartDate, ExpireDate, InvestAdvisorCode
            df_date = get_fund_date(engine, df_fund)
            logger.info(f'df_date: {len(df_date)}')

            df_transfomation_date = get_transfomation_date(engine)
            logger.info(f'df_transfomation_date: {len(df_transfomation_date)}')

            # 获取规模数据 InnerCode, EndDate, NetAssetsValue
            df_nav = get_asset(engine, report_date, start_5y)
            logger.info(f'df_nav: {len(df_nav)}')

            # 获取基金申购金额 InnerCode, ReportDate, ApplyingMoney
            df_a = get_applying(engine, report_date, start_5y)

            # 计算五年期、三年期的总申购额 InvestAdvisorCode, InvestAdvisorAbbrName, ApplyingMoney
            df_5y, df_3y = get_com_apply_all(df_a, df_fund_main, df_transfomation_date, df_date, df_fund_fb,
                                             code_mapping, report_date, cross_year_flag)
            logger.info(f'df_3y: {len(df_3y)}')
            logger.info(f'df_5y: {len(df_5y)}')

            # 20250220 统计期间无认购，置为0
            df_5y = df_5y.join(df_5y_s.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                               on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
            df_3y = df_3y.join(df_3y_s.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                               on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
            df_5y = df_5y.fillna({'ShareIssued': 0})
            df_3y = df_3y.fillna({'ShareIssued': 0})
            logger.info(f'[join] df_3y: {len(df_3y)}')
            logger.info(f'[join] df_5y: {len(df_5y)}')

            # 计算净申购占比 [=净申购金额/总申购金额]
            df_5y['Period'] = 5
            df_3y['Period'] = 3

            df_5y['IndicatorValue'] = df_5y['ApplyingMoney'] / (df_5y['ApplyingMoney'] + df_5y['ShareIssued'])
            df_3y['IndicatorValue'] = df_3y['ApplyingMoney'] / (df_3y['ApplyingMoney'] + df_3y['ShareIssued'])

            df_5y = df_5y.rename(columns={'ShareIssued': 'SubscriptionShares', 'ApplyingMoney': 'SubscriptionAll'})
            df_3y = df_3y.rename(columns={'ShareIssued': 'SubscriptionShares', 'ApplyingMoney': 'SubscriptionAll'})

            # 排名 ----------------------------------------------------
            s_com_5 = df_5y['InvestAdvisorCode'].drop_duplicates()
            s_com_3 = df_3y['InvestAdvisorCode'].drop_duplicates()
            # InvestAdvisorCode, size_nomoney
            df_size_nomoney_5 = get_com_size_nomoney(s_com_5, df_nav, df_date, 5, report_date, start_5y)
            df_size_nomoney_3 = get_com_size_nomoney(s_com_3, df_nav, df_date, 3, report_date, start_3y)

            # InvestAdvisorCode, InvestAdvisorAbbrName, Period, IndicatorValue,
            # Group, Rank, SubscriptionShares, SubscriptionAll
            df_5y = calc_indicator_rank(df_5y, df_size_nomoney_5)
            df_3y = calc_indicator_rank(df_3y, df_size_nomoney_3)

            # 合并及入库
            df_all = pd.concat([df_5y, df_3y], ignore_index=True)
            df_all['EndDate'] = report_date

            write_db(df_all)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_com_rank_operratio finish')


if __name__ == '__main__':

    shzq_com_rank_operratio()
