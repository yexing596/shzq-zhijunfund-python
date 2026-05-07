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


# 20241210 sp12 基金公司偏股基金-资产回报率排名
# 更新频率：半年更新，3月31日后第2个工作日更新上年12月31日数据，8月31日后第2个工作日更新当年6月30日数据 定时任务crontab： 0 23 1-10 4,9 *
# 基金范围：
# 0 以主基金口径计算合计净利润和合计规模
# 1 主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020、封闭式股票基金161010
# 2 统计指标按滚动年统计，且基金在期间内有运作过，类型有过为上述类型

# 公司范围：
# 至少在期初有1只上述类型的产品，且在期末也至少有一只上述类型的产品

# 排名规则
# 1 分为三组：以三（五）年平均非货规模为阈值，高于1000亿的为大公司组；间于200亿与1000亿元之间的为中公司组；低于200亿元的为小公司组
# 2 同一组别下的满足条件的公司样本需满10个才参与排名
# 3 比值做降序排列，数值越大排名越高

SHZQ_ComRank_AssetReturn = 'SHZQ_ComRank_AssetReturn'
tn_type = 'MFE_FundTypeII'
tn_type_change = 'MFE_FundTypeChangeII'

# jydb
MF_FundArchives = 'MF_FundArchives'
MF_InvestAdvisorOutline = 'MF_InvestAdvisorOutline'
MF_ChargeRateNew = 'MF_ChargeRateNew'
MF_IncomeStatementNew = 'MF_IncomeStatementNew'  # 20250304 利润取值由MF_MainFinancialIndex 改为 MF_IncomeStatementNew
MF_ScaleAnalysis = 'MF_ScaleAnalysis'  # 20250304 基金季度规模由 MF_MainFinancialIndexQ 改为 MF_ScaleAnalysis
MF_IssueAndListing = 'MF_IssueAndListing'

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


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    # run_day = pd.to_datetime('2024-09-02')  # debug
    # run_day = pd.to_datetime('2024-04-02')  # debug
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
        sql = f'''select count(*) as cnt from {SHZQ_ComRank_AssetReturn} where EndDate='{report_date}'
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


def get_fund(engine, report_date, start_5y):

    # 获取五年期内，类型为下列4种类型的基金： 主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020、封闭式股票基金161010
    type_level_2 = ['主动投资股票基金', '指数投资股票基金']
    type_level_3 = ['偏股混合基金', '封闭式股票基金']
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
    start_tmp = start_5y - relativedelta(months=6)  # 20250303 修改
    df_fund_type = df_fund_type[pd.isna(df_fund_type['EndDate']) | (df_fund_type['EndDate'] > start_tmp)]
    df_fund_type = df_fund_type[df_fund_type['StartDate'] <= report_date]
    logger.info(f'[date_filter] df_fund_type: {len(df_fund_type)}')

    # 基金公司
    sql = f'''select a.InnerCode, b.InvestAdvisorCode, b.InvestAdvisorAbbrName
              from jydb.{MF_FundArchives} a
              inner join jydb.{MF_InvestAdvisorOutline} b on b.InvestAdvisorCode = a.InvestAdvisorCode
              where a.ExpireDate is null or a.ExpireDate > '{start_5y}' 
    '''
    df_fund_com = pd.read_sql(sql, engine)
    df_fund_com = df_fund_com.drop_duplicates()
    logger.info(f'df_fund_com: {len(df_fund_com)}')

    df_target = df_fund_type.join(df_fund_com.set_index('InnerCode'), on='InnerCode', how='inner')
    df_target = df_target[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'StartDate', 'EndDate']]

    logger.info(f'df_target: {len(df_target)}')
    return df_target


# # 20250225 获取封闭式基金(除封闭式股票基金以外的)
# def get_fund_fb(engine, report_date, start_5y):
#     # 基金类型
#     sql = f'''select InnerCode, StartDate, EndDate
#               from {tn_type_change}
#               where left(FundType, 2)='16' and left(FundType, 4)!='1610'
#     '''
#     df_fund_fb = pd.read_sql(sql, engine)
#     df_fund_fb = df_fund_fb.drop_duplicates()
#     logger.info(f'df_fund_fb: {len(df_fund_fb)}')
#
#     # 过滤日期
#     df_fund_fb = df_fund_fb[pd.isna(df_fund_fb['EndDate']) | (df_fund_fb['EndDate'] > start_5y)]
#     df_fund_fb = df_fund_fb[df_fund_fb['StartDate'] <= report_date]
#     logger.info(f'[date_filter] df_fund_fb: {len(df_fund_fb)}')
#     return df_fund_fb


# 20250225 获取封闭式基金(除封闭式股票基金以外的)
def get_fund_fb(engine, report_date, start_5y):
    # 基金类型
    sql = f'''select InnerCode, StartDate, EndDate, FundType
              from {tn_type_change}              
    '''
    df_fund_tc = pd.read_sql(sql, engine)
    df_fund_tc = df_fund_tc.drop_duplicates()
    df_fund_tc['FundType'] = df_fund_tc['FundType'].astype(str)

    # 过滤日期
    df_fund_tc = df_fund_tc[(pd.isna(df_fund_tc['EndDate']) | (df_fund_tc['EndDate'] > start_5y)) &
                            (df_fund_tc['StartDate'] <= report_date)]

    # where left(FundType, 2)='16' and left(FundType, 4)!='1610'
    df_fund_fb = df_fund_tc[df_fund_tc['FundType'].str.startswith('16') &
                            (~df_fund_tc['FundType'].str.startswith('1610'))]
    if not df_fund_fb.empty:
        df_fund_fb = df_fund_fb.groupby('InnerCode').apply(combine).reset_index()  # 合并日期
    else:
        del df_fund_fb['FundType']
    logger.info(f'df_fund_fb: {len(df_fund_fb)}')

    # df_fund_tc = df_fund_tc.groupby('InnerCode').apply(combine).reset_index()  # 合并日期
    df_fund_tc = df_fund_tc.groupby('InnerCode')['StartDate'].min().reset_index()
    logger.info(f'df_fund_tc: {len(df_fund_tc)}')
    return df_fund_tc, df_fund_fb


# 获取主代码披露规模  CombNVII:实际规模合并值(元)
def get_asset(engine, report_date, start_5y, s_main, df_fund_main):
    code_str = str(tuple(s_main.drop_duplicates())).replace(',)', ')')

    # 采用5个季度报告期期末规模相加除以5计算每个年度/滚动年的规模, 需要多查一个报告期
    start_5y = start_5y - relativedelta(months=3)

    # and RIGHT(LEFT(EndDate,10),5) in ('03-31', '06-30', '09-30', '12-31')
    sql = f'''select InnerCode, EndDate as ReportDate, CombNVII as NetAssetsValue
              from jydb.{MF_ScaleAnalysis} 
              where InnerCode in {code_str} and 
                    EndDate between '{start_5y}' and '{report_date}'                     
    '''
    df_nav_all = pd.read_sql(sql, engine).drop_duplicates()
    df_nav_all = df_nav_all.fillna({'NetAssetsValue': 0})

    # 20250306 能取到季度末的数据，就用季度末的数据，取不到就往前取
    # 取最大最小日期
    df_min_max = df_nav_all.groupby('InnerCode')['ReportDate'].agg(['min', 'max'])
    df_min_max['min'] = df_min_max['min'].apply(
        lambda x: x if x.is_quarter_end else x + pd.offsets.QuarterEnd(startingMonth=3))
    df_min_max['max'] = df_min_max['max'].apply(
        lambda x: x if x.is_quarter_end else x + pd.offsets.QuarterEnd(startingMonth=3))
    # 构造笛卡尔积
    fund = df_nav_all['InnerCode'].drop_duplicates()
    dates = df_nav_all[df_nav_all['ReportDate'].dt.is_quarter_end]['ReportDate'].drop_duplicates()
    index = pd.MultiIndex.from_product([fund, dates], names=['InnerCode', 'ReportDate'])
    df_cross = pd.DataFrame(index=index).reset_index()

    df_cross = df_cross.sort_values('ReportDate')
    df_nav_all = df_nav_all.sort_values('ReportDate')
    df_nav_all = pd.merge_asof(df_cross, df_nav_all, by='InnerCode', on='ReportDate', direction='backward')
    df_nav_all = df_nav_all.join(df_min_max, on='InnerCode')
    df_nav_all = df_nav_all[(df_nav_all['ReportDate'] >= df_nav_all['min']) & (df_nav_all['ReportDate'] <= df_nav_all['max'])]

    df_nav = df_nav_all[df_nav_all['InnerCode'].isin(df_fund_main['InnerCode'])]
    return df_nav_all, df_nav


# # 获取资产净值
# def get_asset(engine, report_date, start_5y):
#
#     # 采用5个季度报告期期末规模相加除以5计算每个年度/滚动年的规模, 需要多查一个报告期
#     start_5y = start_5y - relativedelta(months=3)
#
#     sql = f'''select InnerCode, EndDate, NetAssetsValue
#               from jydb.{MF_MainFinancialIndexQ}
#               where EndDate between '{start_5y}' and '{report_date}'
#                     and InfoSource in (17,61,23,63)
#                     and NetAssetsValue is not null
#     '''
#     df_nav = pd.read_sql(sql, engine)
#     # logger.info(f'df_nav: {len(df_nav)}')
#     return df_nav


# # 基金利润 5-年度报告，6-中期报告
# def get_profit(engine, report_date, start_5y, cross_year_flag):
#     if cross_year_flag:
#         start_5y = start_5y - relativedelta(months=6)  # 跨年情况需要多查一个报告期
#     sql = f'''select InnerCode, EndDate as ReportDate, TotalProfit, BulletinType
#               from jydb.{MF_MainFinancialIndex}
#               where EndDate between '{start_5y}' and '{report_date}' and BulletinType in (5, 6)
#     '''
#     df_profit = pd.read_sql(sql, engine)
#     df_profit = df_profit.drop_duplicates()
#     df_profit = df_profit.fillna({'TotalProfit': 0})
#     logger.info(f'df_profit: {len(df_profit)}')
#     return df_profit


# 托管费和利润 [BulletinType 5-年度报告，6-中期报告]
def get_fee_profit(engine, report_date, start_5y):
    start_5y = start_5y - relativedelta(months=6)
    sql = f'''select InnerCode, EndDate as ReportDate, TrusteeExpense, TotalProfit, BulletinType, Mark
              from jydb.{MF_IncomeStatementNew}
              where EndDate between '{start_5y}' and '{report_date}' and BulletinType in (5,6)
    '''
    df_fee = pd.read_sql(sql, engine)

    # 调整标志Mark,优先取1
    df_fee_1 = df_fee[df_fee['Mark'] == 1]
    df_fee_2 = df_fee[df_fee['Mark'] == 2]
    df_fee_2 = df_fee_2.join(df_fee_1.set_index(['InnerCode', 'ReportDate']), on=['InnerCode', 'ReportDate'], rsuffix='_1')
    df_fee_2 = df_fee_2[pd.isna(df_fee_2['Mark_1'])]
    logger.info(f'df_fee_1: {len(df_fee_1)}')
    logger.info(f'df_fee_2: {len(df_fee_2)}')
    cols = ['InnerCode', 'ReportDate', 'TrusteeExpense', 'TotalProfit', 'BulletinType']
    df_fee_1 = df_fee_1[cols]
    df_fee_2 = df_fee_2[cols]
    df_fee = pd.concat([df_fee_1, df_fee_2], ignore_index=True)
    logger.info(f'df_fee: {len(df_fee)}')

    df_profit = df_fee[['InnerCode', 'ReportDate', 'TotalProfit', 'BulletinType']]
    df_profit = df_profit.fillna({'TotalProfit': 0}).drop_duplicates()
    logger.info(f'df_profit: {len(df_profit)}')

    cols = ['InnerCode', 'ReportDate', 'TrusteeExpense', 'BulletinType']
    df_fee = df_fee[cols]

    return df_fee, df_profit


def combine_fee(df_fee, cross_year_flag):
    # InnerCode, ReportDate, TrusteeExpense, BulletinType, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
    # 托管费: 合并中报、合并年报
    if cross_year_flag:
        df_fee['BulletinType'] = np.where((df_fee['BulletinType'] == 5) & (df_fee['ReportDate'].dt.month <= 6), 6,
                                          df_fee['BulletinType'])
    df_fee['year'] = df_fee['ReportDate'].dt.year
    df_fee['year'] = df_fee['year'].astype('str')
    df_fee = df_fee.reset_index(drop=True).groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName',
                                                    'BulletinType', 'ChargeRate', 'year'])['TrusteeExpense'].sum().reset_index()
    df_fee['ReportDate'] = np.where(df_fee['BulletinType'] == 5,
                                 pd.to_datetime(df_fee['year']+'-12-31'),
                                 pd.to_datetime(df_fee['year']+'-06-30'))
    # logger.info(f'[sum] df_fee: {len(df_fee)}')
    return df_fee


def combine_size(df):
    # InnerCode', 'ReportDate', 'size', 'InvestAdvisorCode', 'InvestAdvisorAbbrName
    df = df.reset_index(drop=True).groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName',
                                            'ReportDate'])['size'].sum().reset_index()
    return df


# 托管费率 ChargeRateType=16000
# 20241212 托管费率表中都是单一费率 MinChargeRate=MaxChargeRate； 查表发现：除了3只FOF类型的基金，主代码和子代码基金的托管费率是一致的
def get_fee_rate(engine):
    sql = f'''select InnerCode, ExcuteDate, CancelDate, MinChargeRate/100 as ChargeRate
              from jydb.{MF_ChargeRateNew} 
              where ChargeRateType=16000 
    '''
    df_fee_rate = pd.read_sql(sql, engine)
    return df_fee_rate


# 公司范围：公司旗下在统计期初和期末至少有1个上述类型基金
def com_filter(df_lst, df_fund, df_date, report_date, indicator_name):
    start_3y = report_date - relativedelta(years=3) + relativedelta(days=1)
    start_5y = report_date - relativedelta(years=5) + relativedelta(days=1)

    df_tmp = df_date.rename(columns={'StartDate': 'EstablishDate'})
    # 五年期
    df_5 = pd.concat(df_lst, ignore_index=True)
    logger.info(f'df_5: {len(df_5)}')
    com_5 = df_5.join(df_fund.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                      on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])\
        .join(df_tmp[['InnerCode', 'EstablishDate']].set_index('InnerCode'), on='InnerCode')
    com_5_a = com_5[(pd.isna(com_5['EndDate']) | (com_5['EndDate'] > report_date))]['InvestAdvisorCode']
    com_5_b = com_5[com_5['EstablishDate'] <= start_5y]['InvestAdvisorCode']
    com_5 = list(set(com_5_a).intersection(set(com_5_b)))  # 取交集
    df_5 = df_5[df_5['InvestAdvisorCode'].isin(com_5)]
    logger.info(f'[com_target] df_5: {len(df_5)}')

    # 三年期
    df_3 = pd.concat(df_lst[:3], ignore_index=True)
    logger.info(f'df_3: {len(df_3)}')
    com_3 = df_3.join(df_fund.set_index(['InvestAdvisorCode', 'InvestAdvisorAbbrName']),
                      on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])\
        .join(df_tmp[['InnerCode', 'EstablishDate']].set_index('InnerCode'), on='InnerCode')
    com_3_a = com_3[(pd.isna(com_3['EndDate']) | (com_3['EndDate'] > report_date))]['InvestAdvisorCode']
    com_3_b = com_3[com_3['EstablishDate'] <= start_3y]['InvestAdvisorCode']
    com_3 = list(set(com_3_a).intersection(set(com_3_b)))  # 取交集
    df_3 = df_3[df_3['InvestAdvisorCode'].isin(com_3)]
    logger.info(f'[com_target] df_3: {len(df_3)}')

    # 求和
    df_5 = df_5.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])[indicator_name].sum().reset_index()
    df_3 = df_3.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])[indicator_name].sum().reset_index()

    return df_5, df_3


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

    merged_df = pd.DataFrame(merged, columns=['StartDate', 'EndDate'])
    return merged_df


# 20250220 从非偏股基金转到了偏股基金，只要转型后的偏股基金的利润
# 1 转型前后都满足基金类型条件，合并利润数据，否则：
# 2 转型前后季报数据分开披露的情况：只取满足基金类型条件的基金数据，否则：
# 3 不取该基金的利润数据
# 如基金在当期截止日转型，满足偏股基金的数据要保留
def process_trans(df_ar, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                  code_mapping, start_i, end_i, cross_year_flag=False):
    # df_ar: InnerCode, ReportDate, TotalProfit
    if cross_year_flag:
        start_tmp = pd.to_datetime(str(start_i.year - 1) + '-12-31') + relativedelta(days=1)
    else:
        start_tmp = start_i + relativedelta(days=1)
    df_transfomation_i = df_transfomation_date[(df_transfomation_date['TransformationDate'] > start_tmp) &
                                               (df_transfomation_date['TransformationDate'] <= end_i)]
    trans_codes = set(df_transfomation_i['InnerCode']).union(set(df_transfomation_i['RelatedInnerCode']))

    df_fund = df_fund.join(df_date[['InnerCode', 'ExpireDate']].set_index('InnerCode'), on='InnerCode')

    # 第1部分：基金代码无变化，滚动年内成立且全部时段满足基金类型条件的基金
    df_cl = df_date[(df_date['StartDate'] > start_i) & (df_date['StartDate'] <= end_i)]
    df_fund_1 = df_fund[(df_fund['InnerCode'].isin(df_cl['InnerCode'])) &
                        (~df_fund['InnerCode'].isin(trans_codes)) &
                        (df_fund['StartDate'] > (start_i + relativedelta(days=1))) &
                        (df_fund['StartDate'] <= end_i) &
                        (pd.isna(df_fund['EndDate']) | (df_fund['EndDate'] >= end_i) |
                         ((df_fund['EndDate'] == df_fund['ExpireDate']) &
                          (~df_fund['InnerCode'].isin(trans_codes))))]
    df_fund_1 = df_fund_1[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
    df_ar_1 = df_ar.join(df_fund_1.set_index('InnerCode'), on='InnerCode', how='inner')
    logger.info(f'df_ar_1: {len(df_ar_1)}')

    # 第3部分：基金代码无变化，滚动年内取封闭式基金转型而来并且满足基金类型条件的基金（只取转型后的数据）
    df_fund_3 = df_fund[(~df_fund['InnerCode'].isin(df_fund_1)) &
                        (~df_fund['InnerCode'].isin(trans_codes))]

    # 在该滚动年内转型的封闭式基金
    start_tmp = pd.to_datetime(str(start_i.year - 1) + '-12-31')  # 20250303 修改：未单独披露的数据需剔除
    fb = df_fund_fb[(df_fund_fb['EndDate'] > start_tmp) & (df_fund_fb['EndDate'] <= end_i)]

    fb = fb[['InnerCode', 'EndDate']].rename(columns={'EndDate': 'StartDate'})
    df_fund_3 = pd.merge(fb, df_fund_3, on=['InnerCode', 'StartDate'])
    df_fund_3 = df_fund_3[pd.isna(df_fund_3['EndDate']) | (df_fund_3['EndDate'] >= end_i) |
                          (df_fund_3['EndDate'] == df_fund_3['ExpireDate'])]
    df_ar_3 = df_ar.join(df_fund_3.set_index('InnerCode'), on='InnerCode', how='inner')
    df_ar_3['LastDay'] = df_ar_3['StartDate'].apply(lambda x: x - relativedelta(days=1))

    df_ar_3_1 = df_ar_3[df_ar_3['ReportDate'] == df_ar_3['LastDay']]
    logger.info(f'df_ar_3_1: {len(df_ar_3_1)}')
    df_ar_3_2 = df_ar_3[~df_ar_3['InnerCode'].isin(df_ar_3_1['InnerCode'])]
    df_ar_3_1 = df_ar_3[(df_ar_3['ReportDate'] >= df_ar_3['StartDate']) &
                        (df_ar_3['InnerCode'].isin(df_ar_3_1['InnerCode']))]
    df_ar_3_2['StartDate'] = df_ar_3_2['StartDate'].apply(lambda x:
                                                          pd.to_datetime(str(x.year) + '-06-30') if x.month <= 6
                                                          else pd.to_datetime(str(x.year) + '-12-31'))
    df_ar_3_2 = df_ar_3_2[df_ar_3_2['ReportDate'] > df_ar_3_2['StartDate']]
    df_ar_3 = df_ar_3_1.append(df_ar_3_2)
    del df_ar_3['LastDay']
    logger.info(f'df_ar_3: {len(df_ar_3)}')

    # 第2部分：基金代码无变化，滚动年内全部满足基金类型条件的基金
    fund_before = df_fund_1['InnerCode'].append(df_fund_3['InnerCode'])
    df_fund_2 = df_fund[(~df_fund['InnerCode'].isin(fund_before)) &
                        (df_fund['StartDate'] <= (start_i + relativedelta(days=1))) &
                        (~df_fund['InnerCode'].isin(trans_codes)) &
                        (pd.isna(df_fund['EndDate']) | (df_fund['EndDate'] >= end_i) |
                         ((df_fund['EndDate'] == df_fund['ExpireDate']) &
                          (~df_fund['InnerCode'].isin(trans_codes))))]
    df_fund_2 = df_fund_2[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'StartDate']].drop_duplicates()
    df_ar_2 = df_ar.join(df_fund_2.set_index('InnerCode'), on='InnerCode', how='inner')

    df_ar_2 = delete_pl_together(df_ar_2, df_fund_tc, start_i)
    logger.info(f'df_ar_2: {len(df_ar_2)}')

    # 第4部分：基金代码无变化，发生转型，转型前后只有一个基金满足基金类型条件并且分别披露季报数据
    fund_before = fund_before.append(df_fund_2['InnerCode'])
    df_fund_4 = df_fund[(~df_fund['InnerCode'].isin(fund_before)) &
                        (~df_fund['InnerCode'].isin(trans_codes))]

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
    if df_fund_5.empty:
        df_ar_5 = pd.DataFrame()
    else:
        df_fund_5 = df_fund_5.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(combine)\
            .reset_index()  # 合并日期
        df_fund_5 = df_fund_5.join(df_date[['InnerCode', 'ExpireDate']].set_index('InnerCode'), on='InnerCode')

        df_tmp = df_date.replace({'InnerCode': code_mapping}).drop_duplicates().groupby('InnerCode')['StartDate'].min()
        df_tmp.name = 'CLDate'
        df_fund_5 = df_fund_5.join(df_tmp, on='InnerCode')

        df_fund_5 = df_fund_5[((df_fund_5['StartDate'] <= (start_i + relativedelta(days=1))) |
                                   ((df_fund_5['StartDate'] > (start_i + relativedelta(days=1))) &
                                    (df_fund_5['CLDate'] > (start_i + relativedelta(days=1))))) &
                              (pd.isna(df_fund_5['EndDate']) | (df_fund_5['EndDate'] >= end_i) |
                               ((df_fund_5['EndDate'] == df_fund_5['ExpireDate']) &
                                (~df_fund_5['InnerCode'].isin(trans_codes))))]
        df_fund_5 = df_fund_5[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'StartDate']].drop_duplicates()
        # df_ar_trans = df_ar.replace({'InnerCode': code_mapping}).\
        #     drop_duplicates(subset=['InnerCode', 'ReportDate'], keep='last')
        df_ar_trans = df_ar.replace({'InnerCode': code_mapping})
        if 'min' in df_ar_trans.columns:
            df_ar_trans = df_ar_trans.sort_values('min')
        df_ar_trans = df_ar_trans.drop_duplicates(subset=['InnerCode', 'ReportDate'], keep='last')
        df_ar_5 = df_ar_trans.join(df_fund_5.set_index('InnerCode'), on='InnerCode', how='inner')
        df_fund_tc_trans = df_fund_tc.replace({'InnerCode': code_mapping}).drop_duplicates()
        df_ar_5 = delete_pl_together(df_ar_5, df_fund_tc_trans, start_i)
        if not df_ar_5.empty:
            df_ar_5 = trans_restore(df_ar_5, df_transfomation_date)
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

    logger.info(f'df_fund_6: {len(df_fund_6)}')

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

    if df_fund_6.empty:
        df_ar_6 = pd.DataFrame()
    else:
        # 判断转型情况
        df_fund_6['flag'] = df_fund_6.apply(check, axis=1)
        df_fund_6 = df_fund_6[df_fund_6['flag'] == 1]
        df_fund_6 = df_fund_6[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']].drop_duplicates()
        df_ar_6 = df_ar.join(df_fund_6.set_index('InnerCode'), on='InnerCode', how='inner')

        # 如从封闭式混合基金转到了偏股混合，且未分开披露，则该基金当期的利润数据均不要
        df_ar_6 = df_ar_6.replace({'InnerCode': code_mapping}).drop_duplicates()
        fb = fb.replace({'InnerCode': code_mapping}).drop_duplicates()
        if not df_ar_6.empty:
            df_ar_6 = df_ar_6.join(fb.set_index('InnerCode'), on='InnerCode')
            df_ar_6_1 = df_ar_6[df_ar_6['ReportDate'] == df_ar_6['StartDate']]
            df_ar_6_2 = df_ar_6[~df_ar_6['InnerCode'].isin(df_ar_6_1['InnerCode'])]
            df_ar_6_1 = df_ar_6[(df_ar_6['ReportDate'] >= df_ar_6['StartDate']) &
                                (df_ar_6['InnerCode'].isin(df_ar_6_1['InnerCode']))]
            df_ar_6_2['StartDate'] = df_ar_6_2['StartDate'].apply(lambda x: x if pd.isna(x) else
                                                                    pd.to_datetime(str(x.year) + '-06-30') if x.month <= 6
                                                                    else pd.to_datetime(str(x.year) + '-12-31'))

            df_ar_6_2 = df_ar_6_2[(df_ar_6_2['ReportDate'] > df_ar_6_2['StartDate']) | (pd.isna(df_ar_6_2['StartDate']))]
            df_ar_6 = df_ar_6_1.append(df_ar_6_2)
            del df_ar_6['StartDate']
        if not df_ar_6.empty:
            df_ar_6 = trans_restore(df_ar_6, df_transfomation_date)
    logger.info(f'df_ar_6: {len(df_ar_6)}')

    df_ar = df_ar_1.append(df_ar_2).append(df_ar_3).append(df_ar_4).append(df_ar_5).append(df_ar_6)
    return df_ar


def trans_restore(df, df_transfomation_date):
    df_tmp = df.copy()
    for i in range(2):
        df_tmp_0 = df_tmp[~df_tmp['InnerCode'].isin(df_transfomation_date['InnerCode'])]
        df_tmp = df_tmp.join(df_transfomation_date.set_index('InnerCode'), on='InnerCode', how='inner')
        df_tmp_1 = df_tmp[df_tmp['ReportDate'] >= df_tmp['TransformationDate']]
        df_tmp_2 = df_tmp[df_tmp['ReportDate'] < df_tmp['TransformationDate']]
        df_tmp_2['InnerCode'] = df_tmp_2['RelatedInnerCode']
        df_tmp = df_tmp_1.append(df_tmp_2).append(df_tmp_0)
        df_tmp = df_tmp.drop(['RelatedInnerCode', 'TransformationDate'], axis=1)
    return df_tmp


# 删除合并披露的数据
def delete_pl_together(df_ar_i, df_fund_tc, start_i):
    df_ar_i['LastDay'] = df_ar_i['StartDate'].apply(lambda x: x - relativedelta(days=1))

    # 20250307 修改：未单独披露的数据需剔除
    df_ar_i_1 = df_ar_i[df_ar_i['ReportDate'] == df_ar_i['LastDay']]
    logger.info(f'df_ar_i_1: {len(df_ar_i_1)}')
    df_ar_i_2 = df_ar_i[~df_ar_i['InnerCode'].isin(df_ar_i_1['InnerCode'])]
    df_ar_i_1 = df_ar_i[(df_ar_i['ReportDate'] >= df_ar_i['StartDate']) &
                        (df_ar_i['InnerCode'].isin(df_ar_i_1['InnerCode']))]

    def p_date(row):
        date_min = row['DateMin']
        date = row['StartDate']

        if date_min == date or (date.month == 1 and date.day == 1) or (date.month == 7 and date.day == 1):
            return date
        else:
            r = pd.to_datetime(str(date.year) + '-06-30') if date.month <= 6 \
                else pd.to_datetime(str(date.year) + '-12-31')
            return r

    if not df_ar_i_2.empty:
        # 20250317 再拆分为两部分
        df_tmp = df_ar_i_2[df_ar_i_2['ReportDate'] < start_i]
        df_ar_i_2_a = df_ar_i_2[df_ar_i_2['InnerCode'].isin(df_tmp['InnerCode'])]
        df_ar_i_2_a = df_ar_i_2_a[df_ar_i_2_a['ReportDate'] >= start_i]
        df_ar_i_2_b = df_ar_i_2[~df_ar_i_2['InnerCode'].isin(df_ar_i_2_a['InnerCode'])]
        df_fund_tc_min = df_fund_tc.groupby('InnerCode')['StartDate'].min()
        df_fund_tc_min.name = 'DateMin'
        df_ar_i_2_b = df_ar_i_2_b.join(df_fund_tc_min, on='InnerCode')
        if not df_ar_i_2_b.empty:
            df_ar_i_2_b['StartDate'] = df_ar_i_2_b.apply(p_date, axis=1)
            df_ar_i_2_b = df_ar_i_2_b[df_ar_i_2_b['ReportDate'] > df_ar_i_2_b['StartDate']]
            df_ar_i_2 = df_ar_i_2_a.append(df_ar_i_2_b)
            df_ar_i = df_ar_i_1.append(df_ar_i_2)
        else:
            df_ar_i = df_ar_i_1.append(df_ar_i_2_a)

        logger.info(f'df_ar_i_2: {len(df_ar_i_2)}')
    else:
        df_ar_i = df_ar_i_1

    del df_ar_i['LastDay']
    # logger.info(f'df_ar_i: {len(df_ar_i)}')
    return df_ar_i


# 合并数据
def union_data(df):
    # 计算06-30的合计
    df_1 = df[df['ReportDate'].dt.month <= 6]
    df_1['ReportDate'] = df_1['ReportDate'].apply(lambda x: pd.to_datetime(str(x.year) + '-06-30'))
    df_1 = df_1.groupby(['InnerCode', 'ReportDate', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).sum().reset_index()

    # 计算12-30的合计
    df_2 = df[~((df['ReportDate'].dt.month == 6) & (df['ReportDate'].dt.day == 30))]
    df_2['ReportDate'] = df_2['ReportDate'].apply(lambda x: pd.to_datetime(str(x.year) + '-12-31'))
    df_2 = df_2.groupby(['InnerCode', 'ReportDate', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).sum().reset_index()

    df = df_1.append(df_2, ignore_index=True)
    return df


# 获取需要通过托管费来计算规模的基金 20250305
def process_size(df_fund_i, df_fee_i, df_relation_i, df_transfomation_i):
    # 托管费 df_fee_i: InnerCode, ReportDate, TrusteeExpense, BulletinType
    # 托管费率 InnerCode, ExcuteDate, CancelDate(含), ChargeRate
    # 联接基金 df_relation: InnerCode, StartDate, EndDate
    # 转型基金 df_transfomation_i： InnerCode, RelatedInnerCode, TransformationDate
    # 第1部分，区间内无联接基金
    df_fund_1 = df_fund_i[~df_fund_i['InnerCode'].isin(df_relation_i['InnerCode'])]

    # 去掉转型前或后为联接基金的基金
    df_tmp = df_transfomation_i[df_transfomation_i['RelatedInnerCode'].isin(df_relation_i['InnerCode']) |
                                df_transfomation_i['InnerCode'].isin(df_relation_i['InnerCode'])]
    df_fund_1 = df_fund_1[~df_fund_1['InnerCode'].isin(df_tmp['InnerCode']) &
                          (~df_fund_1['InnerCode'].isin(df_tmp['RelatedInnerCode']))]
    if not df_fund_1.empty:
        df_fund_1 = df_fund_1.join(df_fee_i.set_index('InnerCode'), on='InnerCode', how='inner')
        logger.info(f'[join] df_fund_1: {len(df_fund_1)}')
    logger.info(f'df_fund_1: {len(df_fund_1)}')

    # 第2部分，转型前为联接基金，转型后非联接基金，独立披露托管费，取转型后基金
    df_tmp = df_transfomation_i[df_transfomation_i['RelatedInnerCode'].isin(df_relation_i['InnerCode']) &
                                ~df_transfomation_i['InnerCode'].isin(df_relation_i['InnerCode'])]
    df_tmp['LastDay'] = df_tmp['TransformationDate'].apply(lambda x: x - relativedelta(days=1))

    df_tmp_2 = pd.merge(df_tmp, df_fee_i, left_on=['InnerCode', 'LastDay'], right_on=['InnerCode', 'ReportDate'])

    df_fund_2 = df_fund_i[df_fund_i['InnerCode'].isin(df_tmp_2['InnerCode'])]
    if not df_fund_2.empty:
        df_fund_2 = df_fund_2.join(df_tmp_2[['InnerCode', 'LastDay']].set_index('InnerCode'), on='InnerCode', how='inner')
        df_fund_2 = df_fund_2.join(df_fee_i.set_index('InnerCode'), on='InnerCode', how='inner')
        df_fund_2 = df_fund_2[df_fund_2['ReportDate'] > df_fund_2['LastDay']]
    logger.info(f'df_fund_2: {len(df_fund_2)}')

    # 第3部分，转型前为非联接基金，转型后联接基金，独立披露托管费，取转型前基金
    df_tmp = df_transfomation_i[df_transfomation_i['InnerCode'].isin(df_relation_i['InnerCode']) &
                                ~df_transfomation_i['RelatedInnerCode'].isin(df_relation_i['InnerCode'])]
    df_tmp['LastDay'] = df_tmp['TransformationDate'].apply(lambda x: x - relativedelta(days=1))

    df_tmp_3 = pd.merge(df_tmp, df_fee_i, left_on=['RelatedInnerCode', 'LastDay'], right_on=['InnerCode', 'ReportDate'])
    df_fund_3 = df_fund_i[df_fund_i['InnerCode'].isin(df_tmp_3['RelatedInnerCode'])]
    if not df_fund_3.empty:
        df_fund_3 = df_fund_3.join(df_tmp_3[['RelatedInnerCode', 'LastDay']].set_index('RelatedInnerCode'),
                                   on='InnerCode', how='inner')
        df_fund_3 = df_fund_3.join(df_fee_i.set_index('InnerCode'), on='InnerCode', how='inner')
        df_fund_3 = df_fund_3[df_fund_3['ReportDate'] <= df_fund_3['LastDay']]
    logger.info(f'df_fund_3: {len(df_fund_3)}')

    # 合并
    df_fund_fee = df_fund_1.append(df_fund_2).append(df_fund_3)

    # 第4部分 转型前后代码不变，独立披露托管费，取非联接基金
    df_tmp_4 = df_transfomation_i[df_transfomation_i['InnerCode'] == df_transfomation_i['RelatedInnerCode']]
    df_tmp_4['LastDay'] = df_tmp_4['TransformationDate'].apply(lambda x: x - relativedelta(days=1))
    df_tmp_4 = pd.merge(df_tmp_4, df_fee_i, left_on=['InnerCode', 'LastDay'], right_on=['InnerCode', 'ReportDate'])
    df_fund_4 = df_fund_i[~df_fund_i['InnerCode'].isin(df_fund_fee['InnerCode']) &
                          (df_fund_i['InnerCode'].isin(df_tmp_4['InnerCode'])) &
                          (df_fund_i['InnerCode'].isin(df_relation_i['InnerCode']))]
    if not df_fund_4.empty:
        df_fund_4 = df_fund_4.join(df_tmp_4[['InnerCode', 'LastDay']].set_index('InnerCode'), on='InnerCode', how='inner')
        df_fund_4 = df_fund_4.join(df_fee_i.set_index('InnerCode'), on='InnerCode', how='inner')
        df_tmp = df_relation_i.rename(columns={'StartDate': 'start', 'EndDate': 'end'})
        df_fund_4 = df_fund_4.join(df_tmp.set_index('InnerCode'), on='InnerCode', how='inner')

        df_fund_4 = df_fund_4[(df_fund_4['ReportDate'] < df_fund_4['start']) |
                              (df_fund_4['ReportDate'] >= df_fund_4['end'])]
    logger.info(f'df_fund_4: {len(df_fund_4)}')
    # 合并
    df_fund_4 = df_fund_4[[i for i in df_fund_4.columns if i in df_fund_fee.columns]]
    df_fund_fee = df_fund_fee.append(df_fund_4)
    logger.info(f'df_fund_fee: {len(df_fund_fee)}')

    return df_fund_fee


# 基金规模总额：五年期和三年期
def get_com_size_all(engine, report_date, s_main, df_main_info, df_profit, df_date, df_fund_tc, df_fund_fb, code_mapping,
                     df_fee, df_fund, df_transfomation_date, df_transfomation_date_all, df_nav, df_relation, cross_year_flag):
    logger.info(f'get_com_size_all')
    # df_profit: InnerCode, ReportDate, TrusteeExpense, BulletinType
    # 托管费 df_fee: InnerCode, ReportDate, TrusteeExpense, BulletinType
    # 托管费率 InnerCode, ExcuteDate, CancelDate(含), ChargeRate
    # 联接基金 df_relation: InnerCode, StartDate, EndDate
    # df_transfomation_date： InnerCode, RelatedInnerCode, TransformationDate

    df_fee_rate = get_fee_rate(engine)
    logger.info(f'df_fee_rate: {len(df_fee_rate)}')
    df_fee_rate = df_fee_rate[df_fee_rate['InnerCode'].isin(df_fund['InnerCode'])]
    logger.info(f'[target_fund] df_fee_rate: {len(df_fee_rate)}')

    if cross_year_flag:  # 跨年
        df_lst = []
        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            middle_i = start_i + pd.offsets.YearEnd()
            end_i = start_i + relativedelta(years=1)
            logger.info(f'start_i: {start_i} middle_i: {middle_i} end_i: {end_i}')

            # 托管费 InnerCode, ReportDate, TrusteeExpense, BulletinType
            start_tmp = pd.to_datetime(str(start_i.year-1) + '-12-31')
            df_fee_i = df_fee[(df_fee['ReportDate'] > start_tmp) & (df_fee['ReportDate'] <= end_i)]

            # 返回结果没有进行转型前后代码的替换，目的是满足 process_size 方法入参的需要
            df_fee_i = process_trans(df_fee_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                                 code_mapping, start_i, end_i, True)
            cols = ['InnerCode', 'ReportDate', 'TrusteeExpense', 'BulletinType']
            df_fee_i = df_fee_i[cols]
            # df_fee_i = df_fee_i.replace({'InnerCode': code_mapping}).drop_duplicates()
            df_fee_i = df_fee_i[(df_fee_i['ReportDate'] >= start_i) & (df_fee_i['ReportDate'] <= end_i)]
            # 满足滚动年内有过指定类型的基金
            start = start_i + relativedelta(days=1)
            df_fund['flag'] = np.where((df_fund['StartDate'] > end_i) | (df_fund['EndDate'] <= start), 0, 1)
            df_fund_i = df_fund[df_fund['flag'] == 1]
            del df_fund['flag']
            del df_fund_i['flag']

            df_relation['flag'] = np.where((df_relation['StartDate'] > end_i) | (df_relation['EndDate'] <= start), 0, 1)
            df_relation_i = df_relation[df_relation['flag'] == 1]
            del df_relation['flag']
            del df_relation_i['flag']

            df_transfomation_i = df_transfomation_date_all[(df_transfomation_date_all['TransformationDate'] > start) &
                                                           (df_transfomation_date_all['TransformationDate'] <= end_i)]

            # 获取需要通过托管费来计算规模的基金
            df_fund_fee = process_size(df_fund_i, df_fee_i, df_relation_i, df_transfomation_i)
            df_fund_fee = df_fund_fee.join(df_fee_rate.set_index('InnerCode'), on='InnerCode', how='inner')
            df_fund_fee['valid'] = np.where((df_fund_fee['ExcuteDate'] <= df_fund_fee['ReportDate']) &
                                   (pd.isna(df_fund_fee['CancelDate']) |
                                    (df_fund_fee['CancelDate'] >= df_fund_fee['ReportDate'])), 1, 0)
            df_fund_fee = df_fund_fee[df_fund_fee['valid'] == 1]
            df_fund_fee = df_fund_fee.drop(['ExcuteDate', 'CancelDate', 'valid'], axis=1)
            df_fund_fee = combine_fee(df_fund_fee, cross_year_flag)

            # 第一部分 通过托管费
            # 20250226 如果通过费率方式计算，后续通过5个季度方式计算时需要剔除主代码及其非主代码，否则会重复计算（因为托管费是合并在主代码的）
            df_fund_fee = df_fund_fee[df_fund_fee['InnerCode'].isin(s_main)]
            df_fund_fee['size'] = df_fund_fee['TrusteeExpense'] / df_fund_fee['ChargeRate']
            df_size_1 = df_fund_fee[['InnerCode', 'ReportDate', 'size', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']]
            df_size_1 = df_size_1.replace({'InnerCode': code_mapping}).drop_duplicates()
            df_size_1 = combine_size(df_size_1)
            logger.info(f'df_size_1: {len(df_size_1)}')

            def get_size(df):
                pv_lst = []
                for dt in [start_i, middle_i, end_i]:
                    pv = df[df['ReportDate'] == dt]
                    if pv.empty:
                        pv = 0
                        # logger.warning(f'[{dt}] size not found: {df["InnerCode"].iloc[0]}')
                    else:
                        pv = pv['size'].iloc[0]
                    pv_lst.append(pv)

                if pv_lst[1] == 0:  # 20250226: 当年报为0时，该滚动年等于当年中报数据
                    p = pv_lst[2]
                else:
                    p = pv_lst[2] + pv_lst[1] - pv_lst[0]
                return p

            # 计算基金的滚动年规模
            df_size_1 = df_size_1.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(get_size)
            df_size_1.name = 'size'
            df_size_1 = df_size_1.reset_index()

            # 根据5个季度规模的平均来计算规模 --------------------------------------------
            main_code = df_main_info[df_main_info['InnerCode'].isin(df_fund_fee['InnerCode'])]['MainCode']
            df_tmp = df_main_info[df_main_info['MainCode'].isin(main_code)]
            # df_fund_other = df_fund[~df_fund['InnerCode'].isin(df_size_1['InnerCode'])]
            df_size_2 = df_fund[~df_fund['InnerCode'].isin(df_tmp['InnerCode']) |
                                (df_fund['InnerCode'].isin(df_relation_i['InnerCode']))]
            logger.info(f'df_size_2: {len(df_size_2)}')

            # 季度规模 InnerCode, ReportDate, NetAssetsValue
            df_nav_i = df_nav[(df_nav['ReportDate'] >= start_i) & (df_nav['ReportDate'] <= end_i)]
            df_nav_i_1 = df_nav_i[~df_nav_i['InnerCode'].isin(df_tmp['InnerCode'])]
            df_nav_i_2 = df_nav_i[~df_nav['InnerCode'].isin(df_nav_i_1['InnerCode']) &
                                  df_nav['InnerCode'].isin(df_relation_i['InnerCode'])]
            df_nav_i_2 = df_nav_i_2.join(df_relation_i.set_index('InnerCode'), on='InnerCode')
            df_nav_i_2 = df_nav_i_2[(df_nav_i_2['ReportDate'] >= df_nav_i_2['StartDate']) &
                                    (pd.isna(df_nav_i_2['EndDate']) | (df_nav_i_2['ReportDate'] < df_nav_i_2['EndDate']))]
            df_nav_i_2 = df_nav_i_2[df_nav_i_1.columns]
            df_nav_i = df_nav_i_1.append(df_nav_i_2)

            df_nav_i = process_trans(df_nav_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                                     code_mapping, start_i, end_i, True)
            cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'ReportDate', 'NetAssetsValue']
            df_nav_i = df_nav_i[cols]
            # df_nav_i = df_nav_i.replace({'InnerCode': code_mapping}).drop_duplicates()
            # df_size_2 = df_size_2.replace({'InnerCode': code_mapping}).drop_duplicates()

            # 计算T年平均资产净值
            def calc_avg_size(row, df_nav, end):
                # df_nav: InnerCode, ReportDate, NetAssetsValue
                code = row['InnerCode']
                start = end - relativedelta(years=1)

                df_tmp = df_nav[
                    (df_nav['InnerCode'] == code) & (df_nav['ReportDate'] >= start) & (df_nav['ReportDate'] <= end)]
                avg_size = df_tmp['NetAssetsValue'].sum() / 5
                return avg_size

            df_size_2['size'] = df_size_2.apply(calc_avg_size, args=(df_nav_i, end_i), axis=1)
            df_size_2 = df_size_2[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'size']]
            logger.info(f'df_size_2: {len(df_size_2)}')

            # 20250306 只取有利润但托管费是0的基金
            df_tmp = df_profit[df_profit['ReportDate'] == end_i]
            df_tmp2 = df_fee_i[(df_fee_i['ReportDate'] == end_i) & (df_fee_i['TrusteeExpense'] > 0)]

            s = set(df_tmp['InnerCode']) - set(df_tmp2['InnerCode'])
            # 此处需要解决：联接基金合并披露时，联接基金之前的基金被排除的情况
            s2 = set(df_relation_i['InnerCode'])
            # 联接基金转型前后的基金，并且不属于 df_size_1 中的基金
            df_tmp3 = df_transfomation_i[df_transfomation_i['InnerCode'].isin(s2) |
                                         df_transfomation_i['RelatedInnerCode'].isin(s2)]
            s3 = set(df_tmp3['InnerCode']).union(df_tmp3['RelatedInnerCode']) - set(df_size_1['InnerCode'])
            s = s.union(s2).union(s3)
            # s = s.union(set(df_relation_i['InnerCode']))
            df_size_2 = df_size_2[df_size_2['InnerCode'].isin(s)]
            logger.info(f'[target] df_size_2: {len(df_size_2)}')

            df_i = pd.concat([df_size_1, df_size_2], ignore_index=True)
            logger.info(f'df_i: {len(df_i)}')

            # # 合并到主基金, 便于核对数据
            # df_i = df_i.join(df_main_info.set_index('InnerCode'), on='InnerCode')
            # df_i = df_i.groupby(['MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName'])['size'].sum()\
            #     .reset_index()
            #
            # df_i[df_i['InvestAdvisorCode'] == c_code][['size', 'MainCode']].\
            #     sort_values('MainCode').to_csv(f'size2_{i}.csv')

            # 计算基金公司的滚动年规模 ----------------------------------
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['size'].sum().reset_index()
            logger.info(f'df_i: {len(df_i)}')

            df_lst.append(df_i)

    else:  # 不跨年
        df_lst = []
        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            end_i = start_i + relativedelta(years=1)
            logger.info(f'start_i: {start_i} end_i: {end_i}')

            # 托管费 InnerCode, ReportDate, TrusteeExpense, BulletinType
            df_fee_i = df_fee[(df_fee['ReportDate'] >= start_i) & (df_fee['ReportDate'] <= end_i)]
            df_fee_i = process_trans(df_fee_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                                 code_mapping, start_i, end_i)
            cols = ['InnerCode', 'ReportDate', 'TrusteeExpense', 'BulletinType']
            df_fee_i = df_fee_i[cols]

            # 满足滚动年内有过指定类型的基金
            start = start_i + relativedelta(days=1)
            df_fund['flag'] = np.where((df_fund['StartDate'] > end_i) | (df_fund['EndDate'] <= start), 0, 1)
            df_fund_i = df_fund[df_fund['flag'] == 1]
            del df_fund['flag']
            del df_fund_i['flag']

            df_relation['flag'] = np.where((df_relation['StartDate'] > end_i) | (df_relation['EndDate'] <= start), 0, 1)
            df_relation_i = df_relation[df_relation['flag'] == 1]
            del df_relation['flag']
            del df_relation_i['flag']

            df_transfomation_i = df_transfomation_date_all[(df_transfomation_date_all['TransformationDate'] > start) &
                                                           (df_transfomation_date_all['TransformationDate'] <= end_i)]

            # 获取需要通过托管费来计算规模的基金
            df_fund_fee = process_size(df_fund_i, df_fee_i, df_relation_i, df_transfomation_i)
            df_fund_fee = df_fund_fee.join(df_fee_rate.set_index('InnerCode'), on='InnerCode', how='inner')
            df_fund_fee['valid'] = np.where((df_fund_fee['ExcuteDate'] <= df_fund_fee['ReportDate']) &
                                            (pd.isna(df_fund_fee['CancelDate']) |
                                             (df_fund_fee['CancelDate'] >= df_fund_fee['ReportDate'])), 1, 0)
            df_fund_fee = df_fund_fee[df_fund_fee['valid'] == 1]
            df_fund_fee = combine_fee(df_fund_fee, cross_year_flag)

            # 第一部分 通过托管费
            # 20250226 如果通过费率方式计算，后续通过5个季度方式计算时需要剔除主代码及其非主代码，否则会重复计算（因为托管费是合并在主代码的）
            df_fund_fee = df_fund_fee[df_fund_fee['InnerCode'].isin(s_main)]
            df_fund_fee['size'] = df_fund_fee['TrusteeExpense'] / df_fund_fee['ChargeRate']
            df_size_1 = df_fund_fee[['InnerCode', 'ReportDate', 'size', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']]
            df_size_1 = df_size_1.replace({'InnerCode': code_mapping}).drop_duplicates()
            df_size_1 = combine_size(df_size_1)
            logger.info(f'df_size_1: {len(df_size_1)}')

            df_size_1 = df_size_1[df_size_1['ReportDate'] == end_i]

            # 根据5个季度规模的平均来计算规模 --------------------------------------------
            main_code = df_main_info[df_main_info['InnerCode'].isin(df_fund_fee['InnerCode'])]['MainCode']
            df_tmp = df_main_info[df_main_info['MainCode'].isin(main_code)]
            df_size_2 = df_fund[~df_fund['InnerCode'].isin(df_tmp['InnerCode'])]
            logger.info(f'df_size_2: {len(df_size_2)}')
            if df_size_2.empty:
                df_size_2 = pd.DataFrame()
            else:
                # 季度规模 InnerCode, ReportDate, NetAssetsValue
                df_nav_i = df_nav[(df_nav['ReportDate'] >= start_i) & (df_nav['ReportDate'] <= end_i)]
                df_nav_i_1 = df_nav_i[~df_nav_i['InnerCode'].isin(df_tmp['InnerCode'])]
                df_nav_i_2 = df_nav_i[~df_nav['InnerCode'].isin(df_nav_i_1['InnerCode']) &
                                      df_nav['InnerCode'].isin(df_relation_i['InnerCode'])]
                df_nav_i_2 = df_nav_i_2.join(df_relation_i.set_index('InnerCode'), on='InnerCode')
                df_nav_i_2 = df_nav_i_2[(df_nav_i_2['ReportDate'] >= df_nav_i_2['StartDate']) &
                                        (pd.isna(df_nav_i_2['EndDate']) | (df_nav_i_2['ReportDate'] < df_nav_i_2['EndDate']))]
                df_nav_i_2 = df_nav_i_2[df_nav_i_1.columns]
                df_nav_i = df_nav_i_1.append(df_nav_i_2)

                df_nav_i = process_trans(df_nav_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                                     code_mapping, start_i, end_i)
                cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'ReportDate', 'NetAssetsValue']
                df_nav_i = df_nav_i[cols]

                # 计算T年平均资产净值
                def calc_avg_size(row, df_nav, end):
                    # df_nav: InnerCode, ReportDate, NetAssetsValue
                    code = row['InnerCode']
                    start = end - relativedelta(years=1)

                    df_tmp = df_nav[
                        (df_nav['InnerCode'] == code) & (df_nav['ReportDate'] >= start) & (df_nav['ReportDate'] <= end)]
                    avg_size = df_tmp['NetAssetsValue'].sum() / 5
                    return avg_size

                df_size_2['size'] = df_size_2.apply(calc_avg_size, args=(df_nav_i, end_i), axis=1)
                df_size_2 = df_size_2[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'size']]
                logger.info(f'df_size_2: {len(df_size_2)}')

                # 20250306 只取有利润但托管费是0的基金
                df_tmp = df_profit[df_profit['ReportDate'] == end_i]
                df_tmp2 = df_fee_i[(df_fee_i['ReportDate'] == end_i) & (df_fee_i['TrusteeExpense'] > 0)]

                s = set(df_tmp['InnerCode']) - set(df_tmp2['InnerCode'])
                # 此处需要解决：联接基金合并披露时，联接基金之前的基金被排除的情况
                s2 = set(df_relation_i['InnerCode'])
                # 联接基金转型前后的基金，并且不属于 df_size_1 中的基金
                df_tmp3 = df_transfomation_i[df_transfomation_i['InnerCode'].isin(s2) |
                                             df_transfomation_i['RelatedInnerCode'].isin(s2)]
                s3 = set(df_tmp3['InnerCode']).union(df_tmp3['RelatedInnerCode']) - set(df_size_1['InnerCode'])
                s = s.union(s2).union(s3)
                # s = s.union(set(df_relation_i['InnerCode']))
                df_size_2 = df_size_2[df_size_2['InnerCode'].isin(s)]
            logger.info(f'[target] df_size_2: {len(df_size_2)}')

            df_i = pd.concat([df_size_1, df_size_2], ignore_index=True)
            logger.info(f'df_i: {len(df_i)}')

            # # 合并到主基金, 便于核对数据
            # df_i = df_i.join(df_main_info.set_index('InnerCode'), on='InnerCode')
            # df_i = df_i.groupby(['MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName'])['size'].sum()\
            #     .reset_index()
            #
            # df_i[df_i['InvestAdvisorCode'] == c_code][['size', 'MainCode']].\
            #     sort_values('MainCode').to_csv(f'size2_{i}.csv')

            # 计算基金公司的滚动年规模 ----------------------------------
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['size'].sum().reset_index()
            logger.info(f'df_i: {len(df_i)}')

            df_lst.append(df_i)

    logger.info(f'df_lst: {len(df_lst)}')
    # 公司范围：期初和期末都有数据
    df_5, df_3 = com_filter(df_lst, df_fund, df_date, report_date, 'size')
    df_5['size'] = df_5['size'] / 5
    df_3['size'] = df_3['size'] / 3

    return df_5, df_3


# 基金利润总额：五年期和三年期
def get_com_profit_all(df_main_info, df_profit, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                       code_mapping, report_date, cross_year_flag):
    # df_profit: InnerCode, ReportDate, TotalProfit, BulletinType
    logger.info(f'get_com_profit_all')

    df_lst = []
    if cross_year_flag:  # 跨年
        del df_profit['BulletinType']
        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            middle_i = start_i + pd.offsets.YearEnd()
            end_i = start_i + relativedelta(years=1)
            logger.info(f'start_i: {start_i} middle_i: {middle_i} end_i: {end_i}')

            start_tmp = pd.to_datetime(str(start_i.year-1) + '-12-31')
            df_i = df_profit[(df_profit['ReportDate'] > start_tmp) & (df_profit['ReportDate'] <= end_i)]

            df_i = process_trans(df_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb,
                                 code_mapping, start_i, end_i, True)
            cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'ReportDate', 'TotalProfit']
            df_i = df_i[cols]
            df_i = df_i.replace({'InnerCode': code_mapping}).drop_duplicates()
            df_i = union_data(df_i)

            df_i = df_i[(df_i['ReportDate'] >= start_i) & (df_i['ReportDate'] <= end_i)]

            def get_fund_profit(df):
                pv_lst = []
                for dt in [start_i, middle_i, end_i]:
                    pv = df[df['ReportDate'] == dt]
                    if pv.empty:
                        pv = 0
                        # logger.warn(f'[{dt}] profit not found: {df["InnerCode"].iloc[0]}')
                    else:
                        pv = pv['TotalProfit'].iloc[0]
                    pv_lst.append(pv)

                if pv_lst[1] == 0:  # 20250226: 当年报利润为0时，该滚动年的利润等于当年中报数据
                    p = pv_lst[2]
                else:
                    p = pv_lst[2] + pv_lst[1] - pv_lst[0]
                return p

            # 计算基金的滚动年利润
            df_i = df_i.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(get_fund_profit)
            df_i.name = 'TotalProfit'
            df_i = df_i.reset_index()

            # 合并到主基金, 便于核对数据
            df_i = df_i.join(df_main_info.set_index('InnerCode'), on='InnerCode')
            df_i = df_i.groupby(['MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName'])['TotalProfit'].sum()\
                .reset_index()

            # 计算基金公司的滚动年利润
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['TotalProfit'].sum().reset_index()
            logger.info(f'df_i: {len(df_i)}')

            df_lst.append(df_i)

    else:  # 不跨年
        # df_profit = df_profit[df_profit['BulletinType'] == 5]
        del df_profit['BulletinType']
        for i in [1, 2, 3, 4, 5]:
            logger.info(f'i: {i} -----------------------')
            start_i = report_date - relativedelta(years=i)
            end_i = start_i + relativedelta(years=1)
            logger.info(f'start_i: {start_i} end_i: {end_i}')

            df_i = df_profit[(df_profit['ReportDate'] > start_i) & (df_profit['ReportDate'] <= end_i)]
            df_i = process_trans(df_i, df_fund, df_transfomation_date, df_date, df_fund_tc, df_fund_fb, code_mapping,
                                 start_i, end_i)
            cols = ['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'ReportDate', 'TotalProfit']
            df_i = df_i[cols]
            df_i = df_i.replace({'InnerCode': code_mapping}).drop_duplicates()
            df_i = union_data(df_i)

            # 截至上一年12月31日的基金年报数据
            df_i = df_i[df_i['ReportDate'] == end_i]

            # # 合并到主基金, 便于核对数据
            # df_i = df_i.join(df_main_info.set_index('InnerCode'), on='InnerCode')
            # df_i = df_i.groupby(['MainCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName'])['TotalProfit'].sum()\
            #     .reset_index()

            # 计算基金公司的滚动年利润
            df_i = df_i.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['TotalProfit'].sum().reset_index()
            logger.info(f'df_i: {len(df_i)}')

            df_lst.append(df_i)

    logger.info(f'df_lst: {len(df_lst)}')
    # 公司范围：期初和期末都有数据
    df_5, df_3 = com_filter(df_lst, df_fund, df_date, report_date, 'TotalProfit')

    return df_5, df_3


def write_db(df):
    db_cnt = len(df)
    logger.info(f'db_cnt: {db_cnt}')
    if db_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_ComRank_AssetReturn} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_ComRank_AssetReturn, engine, if_exists='append', index=False)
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
    #
    # df_date = df_date.join(df, on='InnerCode')
    # df_date['StartDate'] = np.where(df_date['StartDate'] > df_date['EstablishmentDate'], df_date['StartDate'],
    #                                 df_date['EstablishmentDate'])
    # df_date = df_date[['InnerCode', 'StartDate', 'ExpireDate', 'InvestAdvisorCode']]
    df_date = df_date.rename(columns={'EstablishmentDate': 'StartDate'})
    df_date = df_date.drop_duplicates()
    # logger.info(f'df_date: {len(df_date)}')

    return df_date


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


# 获取基金公司非货基金的规模 InvestAdvisorCode, size_nomoney
def get_com_size_nomoney(s_com, df_nav, df_date, period, report_date, start):
    logger.info(f'get_com_size_nomoney')
    # df_nav: InnerCode, ReportDate, NetAssetsValue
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
    df_size = df_nav[df_nav['ReportDate'] >= start_before]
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
    # 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period', 'IndicatorValue', 'Profit', 'AvgSize'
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
                 'Group', 'IndicatorValue', 'Rank', 'Profit', 'AvgSize']]
    return df_r


# 20250225 获取联接基金
def get_code_relation(engine):
    tn = 'jydb.MF_CodeRelationshipNew'
    sql = f'''select RelatedInnerCode as InnerCode, StartDate, EndDate
              from {tn} 
              where CodeDefine=24
    '''
    df_relation = pd.read_sql(sql, engine)
    df_relation = df_relation.fillna(value={'EndDate': pd.to_datetime('2199-01-01')})
    # df_relation['StartDate'] = df_relation['StartDate'].astype(str).str[:10]
    # df_relation['EndDate'] = df_relation['EndDate'].astype(str).str[:10]
    df_relation = df_relation.drop_duplicates()
    logger.info(f'df_relation: {len(df_relation)}')
    return df_relation


def shzq_com_rank_assetreturn():
    logger.info(f'start shzq_com_rank_assetreturn ----------------------')

    flag, report_date = check_date()
    # flag = True  # debug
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
            # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
            df_fund = get_fund(engine, report_date, start_5y)
            df_fund = df_fund.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(combine) \
                .reset_index()  # 合并日期

            # InnerCode, StartDate, EndDate
            df_fund_tc, df_fund_fb = get_fund_fb(engine, report_date, start_5y)

            # 获取联接基金 InnerCode, StartDate, EndDate
            df_relation = get_code_relation(engine)

            # 查询成立日期和生效日期的孰晚值  InnerCode, StartDate, ExpireDate, InvestAdvisorCode
            df_date = get_fund_date(engine, df_fund)
            logger.info(f'df_date: {len(df_date)}')

            df_transfomation_date, df_transfomation_date_all = get_transfomation_date(engine)
            logger.info(f'df_transfomation_date_all: {len(df_transfomation_date_all)}')
            logger.info(f'df_transfomation_date: {len(df_transfomation_date)}')

            s_main, df_main_info = get_main_fund(engine)

            # 转型前后映射关系
            code_mapping = trans_mapping(engine, report_date, df_fund)

            # 托管费 InnerCode, ReportDate, TrusteeExpense, BulletinType
            df_fee, df_profit = get_fee_profit(engine, report_date, start_5y)
            logger.info(f'df_fee: {len(df_fee)}')
            df_fee = df_fee[df_fee['InnerCode'].isin(df_fund['InnerCode'])]
            df_fee = df_fee.join(df_date[['InnerCode', 'StartDate']].set_index('InnerCode'), on='InnerCode')
            df_fee = df_fee[df_fee['ReportDate'] >= df_fee['StartDate']]
            del df_fee['StartDate']
            logger.info(f'[target_fund] df_fee: {len(df_fee)}')

            # 基金利润 InnerCode, ReportDate, TotalProfit
            # df_profit = get_profit(engine, report_date, start_5y, cross_year_flag)
            df_profit = df_profit[df_profit['InnerCode'].isin(df_fund['InnerCode'])]
            df_profit = df_profit.join(df_date[['InnerCode', 'StartDate']].set_index('InnerCode'), on='InnerCode')
            df_profit = df_profit[df_profit['ReportDate'] >= df_profit['StartDate']]
            del df_profit['StartDate']
            logger.info(f'[target_fund] df_profit: {len(df_profit)}')

            # 获取规模数据 InnerCode, ReportDate, NetAssetsValue
            df_fund_main = df_fund[df_fund['InnerCode'].isin(s_main)]
            df_nav_all, df_nav = get_asset(engine, report_date, start_5y, s_main, df_fund_main)
            logger.info(f'df_nav_all: {len(df_nav_all)}')
            logger.info(f'df_nav: {len(df_nav)}')

            # 计算五年期、三年期的平均规模 InvestAdvisorCode, InvestAdvisorAbbrName, size
            df_size_5, df_size_3 = get_com_size_all(engine, report_date, s_main, df_main_info, df_profit, df_date, df_fund_tc,
                                                    df_fund_fb, code_mapping, df_fee, df_fund, df_transfomation_date, df_transfomation_date_all,
                                                    df_nav, df_relation, cross_year_flag)
            logger.info(f'df_size_5: {len(df_size_5)}')
            logger.info(f'df_size_3: {len(df_size_3)}')

            # 计算五年期、三年期的利润总额 InvestAdvisorCode, InvestAdvisorAbbrName, TotalProfit
            df_profit_5, df_profit_3 = get_com_profit_all(df_main_info, df_profit, df_fund, df_transfomation_date, df_date,
                                                          df_fund_tc, df_fund_fb, code_mapping, report_date, cross_year_flag)
            logger.info(f'df_profit_3: {len(df_profit_3)}')
            logger.info(f'df_profit_5: {len(df_profit_5)}')

            # 计算平均资产回报率 [=本期利润/平均规模]
            def get_indicator_value(df_profit, df_size, period):
                df = df_profit.merge(df_size, on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
                df['IndicatorValue'] = df['TotalProfit'] / df['size']
                df = df.rename(columns={'size': 'AvgSize', 'TotalProfit': 'Profit'})
                df['Period'] = period
                return df

            df_5y = get_indicator_value(df_profit_5, df_size_5, 5)
            df_3y = get_indicator_value(df_profit_3, df_size_3, 3)

            # 排名 ----------------------------------------------------
            s_com_5 = df_5y['InvestAdvisorCode'].drop_duplicates()
            s_com_3 = df_3y['InvestAdvisorCode'].drop_duplicates()
            # InvestAdvisorCode, size_nomoney
            df_size_nomoney_5 = get_com_size_nomoney(s_com_5, df_nav_all, df_date, 5, report_date, start_5y)
            df_size_nomoney_3 = get_com_size_nomoney(s_com_3, df_nav_all, df_date, 3, report_date, start_3y)

            # InvestAdvisorCode, InvestAdvisorAbbrName, Period, IndicatorValue, Group, Rank, Profit, AvgSize
            df_5y = calc_indicator_rank(df_5y, df_size_nomoney_5)
            df_3y = calc_indicator_rank(df_3y, df_size_nomoney_3)

            # 合并及入库
            df_all = pd.concat([df_5y, df_3y], ignore_index=True)
            df_all['EndDate'] = report_date

            write_db(df_all)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_com_rank_assetreturn finish')


def get_transfomation_date(engine):
    sql = f'''select DISTINCT InnerCode, RelatedInnerCode, TransformationDate from jydb.MF_Transformation 
    '''
    df_all = pd.read_sql(sql, engine).drop_duplicates()
    # 删除转型但代码不变的数据
    df = df_all[df_all['InnerCode'] != df_all['RelatedInnerCode']]
    return df, df_all


# 历史数据只计算每年最后一个季度区间为近1年的数据
def shzq_com_rank_assetreturn_his():
    logger.info(f'start shzq_com_rank_assetreturn_his ------------------------')
    start_year = 2023  # 2023
    flag = True
    for i in range(25):
        for j in [1, 2]:
            if flag:
                report_date = pd.to_datetime(str(start_year - i) + '-12-31')
                flag = False
            else:
                report_date = pd.to_datetime(str(start_year - i) + '-06-30')
                flag = True
            logger.info(f'report_date: {report_date} --------------')
            cross_year_flag = not report_date.is_year_end
            logger.info(f'cross_year_flag: {cross_year_flag}')

            period_dict = get_period_dict(report_date)
            logger.info(f'period_dict: {period_dict}')

            start_3y = period_dict[3][0] + relativedelta(days=1)
            start_5y = period_dict[5][0] + relativedelta(days=1)
            logger.info(f'start_5y: {start_5y} start_3y: {start_3y}')

            engine = DbUtil.get_engine('jywinnet')
            # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
            df_fund = get_fund(engine, report_date, start_5y)
            df_fund = df_fund.groupby(['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName']).apply(combine) \
                .reset_index()  # 合并日期

            # InnerCode, StartDate, EndDate
            df_fund_tc, df_fund_fb = get_fund_fb(engine, report_date, start_5y)

            # 获取联接基金 InnerCode, StartDate, EndDate
            df_relation = get_code_relation(engine)

            # 查询成立日期和生效日期的孰晚值  InnerCode, StartDate, ExpireDate, InvestAdvisorCode
            df_date = get_fund_date(engine, df_fund)
            logger.info(f'df_date: {len(df_date)}')

            df_transfomation_date, df_transfomation_date_all = get_transfomation_date(engine)
            logger.info(f'df_transfomation_date_all: {len(df_transfomation_date_all)}')
            logger.info(f'df_transfomation_date: {len(df_transfomation_date)}')

            s_main, df_main_info = get_main_fund(engine)

            # 转型前后映射关系
            code_mapping = trans_mapping(engine, report_date, df_fund)

            # 托管费 InnerCode, EndDate, TrusteeExpense, BulletinType
            df_fee, df_profit = get_fee_profit(engine, report_date, start_5y)
            logger.info(f'df_fee: {len(df_fee)}')
            df_fee = df_fee[df_fee['InnerCode'].isin(df_fund['InnerCode'])]
            df_fee = df_fee.join(df_date[['InnerCode', 'StartDate']].set_index('InnerCode'), on='InnerCode')
            df_fee = df_fee[df_fee['ReportDate'] >= df_fee['StartDate']]
            del df_fee['StartDate']
            logger.info(f'[target_fund] df_fee: {len(df_fee)}')

            # 基金利润 InnerCode, EndDate, TotalProfit
            # df_profit = get_profit(engine, report_date, start_5y, cross_year_flag)
            df_profit = df_profit[df_profit['InnerCode'].isin(df_fund['InnerCode'])]
            df_profit = df_profit.join(df_date[['InnerCode', 'StartDate']].set_index('InnerCode'), on='InnerCode')
            df_profit = df_profit[df_profit['ReportDate'] >= df_profit['StartDate']]
            del df_profit['StartDate']
            logger.info(f'[target_fund] df_profit: {len(df_profit)}')

            # 获取规模数据 InnerCode, ReportDate, NetAssetsValue
            df_fund_main = df_fund[df_fund['InnerCode'].isin(s_main)]
            df_nav_all, df_nav = get_asset(engine, report_date, start_5y, s_main, df_fund_main)
            logger.info(f'df_nav_all: {len(df_nav_all)}')
            logger.info(f'df_nav: {len(df_nav)}')

            # 计算五年期、三年期的平均规模 InvestAdvisorCode, InvestAdvisorAbbrName, size
            df_size_5, df_size_3 = get_com_size_all(engine, report_date, s_main, df_main_info, df_profit, df_date, df_fund_tc,
                                                    df_fund_fb, code_mapping, df_fee, df_fund, df_transfomation_date, df_transfomation_date_all,
                                                    df_nav, df_relation, cross_year_flag)
            logger.info(f'df_size_5: {len(df_size_5)}')
            logger.info(f'df_size_3: {len(df_size_3)}')

            # 计算五年期、三年期的利润总额 InvestAdvisorCode, InvestAdvisorAbbrName, TotalProfit
            df_profit_5, df_profit_3 = get_com_profit_all(df_main_info, df_profit, df_fund, df_transfomation_date, df_date, df_fund_tc,
                                                          df_fund_fb, code_mapping, report_date, cross_year_flag)
            logger.info(f'df_profit_3: {len(df_profit_3)}')
            logger.info(f'df_profit_5: {len(df_profit_5)}')

            # 计算平均资产回报率 [=本期利润/平均规模]
            def get_indicator_value(df_profit, df_size, period):
                df = df_profit.merge(df_size, on=['InvestAdvisorCode', 'InvestAdvisorAbbrName'])
                df['IndicatorValue'] = df['TotalProfit'] / df['size']
                df = df.rename(columns={'size': 'AvgSize', 'TotalProfit': 'Profit'})
                df['Period'] = period
                return df

            df_5y = get_indicator_value(df_profit_5, df_size_5, 5)
            df_3y = get_indicator_value(df_profit_3, df_size_3, 3)

            # 排名 ----------------------------------------------------
            s_com_5 = df_5y['InvestAdvisorCode'].drop_duplicates()
            s_com_3 = df_3y['InvestAdvisorCode'].drop_duplicates()
            # InvestAdvisorCode, size_nomoney
            df_size_nomoney_5 = get_com_size_nomoney(s_com_5, df_nav_all, df_date, 5, report_date, start_5y)
            df_size_nomoney_3 = get_com_size_nomoney(s_com_3, df_nav_all, df_date, 3, report_date, start_3y)

            # InvestAdvisorCode, InvestAdvisorAbbrName, Period, IndicatorValue, Group, Rank, Profit, AvgSize
            df_5y = calc_indicator_rank(df_5y, df_size_nomoney_5)
            df_3y = calc_indicator_rank(df_3y, df_size_nomoney_3)

            # 合并及入库
            df_all = pd.concat([df_5y, df_3y], ignore_index=True)
            df_all['EndDate'] = report_date

            write_db(df_all)

    logger.info(f'shzq_com_rank_assetreturn_his finish')


if __name__ == '__main__':
    # shzq_com_rank_assetreturn_his()
    shzq_com_rank_assetreturn()
