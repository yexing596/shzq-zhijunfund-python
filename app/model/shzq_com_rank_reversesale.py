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


# 20241217 sp12 基金公司偏股基金-逆向销售排名
# 更新频率：半年更新，12月31日后第17个工作日更新上年末数据，6月30日后第17个工作日更新上半年数据 定时任务crontab： 10 23 * 1,2,7 *
# 基金范围：
# 0 以主基金口径计算合计发行份额
# 1 主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020、封闭式股票基金1610

# 公司范围：
# 统计期间公司至少每年发行1个产品或3年累计发行6个或以上（5年累计发行10个或以上）

# 排名规则
# 1 分为三组：以三（五）年平均非货规模为阈值，高于1000亿的为大公司组；间于200亿与1000亿元之间的为中公司组；低于200亿元的为小公司组
# 2 同一组别下的满足条件的公司样本需满10个才参与排名
# 3 点位做升序排列，点位越低排名越高

# 基金公司的平均点位=sum(基金公司旗下三（五）年内第i个产品的发行点位(发行第一天中证全指全收益指数H00985.CSI收盘点位))/基金公司旗下产品数量


SHZQ_ComRank_ReverseSale = 'SHZQ_ComRank_ReverseSale'
tn_type = 'MFE_FundTypeII'
tn_type_change = 'MFE_FundTypeChangeII'

# jydb
MF_FundArchives = 'MF_FundArchives'
MF_InvestAdvisorOutline = 'MF_InvestAdvisorOutline'
MF_MainFinancialIndexQ = 'MF_MainFinancialIndexQ'
MF_IssueAndListing = 'MF_IssueAndListing'
QT_IndexQuote = 'QT_IndexQuote'

periods = [3, 5]  # 三年期、五年期
InnerCode_H00985 = 18069  # 中证全指全收益指数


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
        sql = f'''select count(*) as cnt from {SHZQ_ComRank_ReverseSale} where EndDate='{report_date}'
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


def get_fund(engine, report_date, start_5y):

    # 获取五年期内，类型为下列4种类型的基金： 主动投资股票基金1010、偏股混合基金111010、指数投资股票基金1020、封闭式股票基金1610
    type_level_2 = ['主动投资股票基金', '指数投资股票基金', '封闭式股票基金']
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

    # 基金公司
    sql = f'''select a.InnerCode, b.InvestAdvisorCode, b.InvestAdvisorAbbrName
              from jydb.{MF_FundArchives} a
              inner join jydb.{MF_InvestAdvisorOutline} b on b.InvestAdvisorCode = a.InvestAdvisorCode
    '''
    df_fund_com = pd.read_sql(sql, engine)
    df_fund_com = df_fund_com.drop_duplicates()
    logger.info(f'df_fund_com: {len(df_fund_com)}')

    df_target = df_fund_type.join(df_fund_com.set_index('InnerCode'), on='InnerCode', how='inner')
    df_target = df_target[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'StartDate', 'EndDate']]

    logger.info(f'df_target: {len(df_target)}')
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


# 获取发行日期
def get_issue_date(engine, report_date, start_5y):
    sql = f'''select DISTINCT InnerCode, IssueStartDate 
              from jydb.{MF_IssueAndListing} 
              where IssueStartDate between '{start_5y}' and '{report_date}' and IssueState not in (2,6)
    '''

    # sql = f'''select DISTINCT InnerCode, ShareIssued, IssueStartDate
    #           from jydb.{MF_IssueAndListing}
    #           where IssueStartDate is not null and ShareIssued is not null
    #             and IssueStartDate between '{start_5y}' and '{report_date}'
    # '''
    df_issue_date = pd.read_sql(sql, engine)
    # logger.info(f'df_issue_date: {len(df_issue_date)}')
    return df_issue_date


# 中证全指全收益指数H00985.CSI收盘点位
def get_issue_point(engine, report_date, start_5y):
    start = get_trading_day_before(start_5y)
    sql = f'''select TradingDay, ClosePrice 
              from jydb.{QT_IndexQuote} 
              where InnerCode={InnerCode_H00985} and TradingDay between '{start}' and '{report_date}' 
    '''
    df_point = pd.read_sql(sql, engine)
    # logger.info(f'df_point: {len(df_point)}')
    return df_point


# 基金公司平均发行点位和发行数量：五年期和三年期
# 发行数量：主代码基金的个数 [20241223]
def get_com_point_cnt(df_point, df_fund, df_issue, start_3y, start_5y, report_date):
    # df_point： TradingDay, ClosePrice
    # df_fund: InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
    # df_issue： InnerCode, IssueStartDate
    logger.info(f'get_com_point')

    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate, IssueStartDate
    df = df_fund.join(df_issue.set_index('InnerCode'), on='InnerCode', how='inner')
    df = df[(df['StartDate'] <= df['IssueStartDate']) &
            (pd.isna(df['EndDate']) | (df['EndDate'] > df['IssueStartDate']))]
    logger.info(f'[type_date_filter] df: {len(df)}')

    df = df.sort_values('IssueStartDate')
    df_point = df_point.sort_values('TradingDay')

    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate, IssueStartDate, ClosePrice
    # df = df.join(df_point.set_index('TradingDay'), on='IssueStartDate', how='inner')
    # 与业务确认：如果发行第一天是非交易日，取前一个交易日的点位
    df = pd.merge_asof(df, df_point, left_on='IssueStartDate', right_on='TradingDay', direction='backward')
    logger.info(f'[merge_point] df: {len(df)}')

    # 去重
    df = df[['InnerCode', 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'IssueStartDate', 'ClosePrice']]
    df = df.drop_duplicates()
    logger.info(f'df: {len(df)}')

    def get_n_point_cnt(df, period):
        df['IssueCnt'] = df.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['InnerCode'].transform('count')
        df['ClosePrice'] = df['ClosePrice'] / df['IssueCnt']
        df_pc = df.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName', 'IssueCnt'])['ClosePrice'].sum()
        df_pc = df_pc.reset_index().rename(columns={'ClosePrice': 'IndicatorValue'})
        df_pc['Period'] = period
        return df_pc

    # 五年期 InvestAdvisorCode, InvestAdvisorAbbrName, IndicatorValue, IssueCnt, Period
    df_5 = df[df['IssueStartDate'] >= start_5y]
    logger.info(f'df_5: {len(df_5)}')
    df_5 = com_filter(df_5, report_date, 5)
    logger.info(f'[com_filter] df_5: {len(df_5)}')
    df_5 = get_n_point_cnt(df_5, 5)
    # logger.info(f'df_5: {len(df_5)}')

    # 三年期 InvestAdvisorCode, InvestAdvisorAbbrName, IndicatorValue, IssueCnt, Period
    df_3 = df[df['IssueStartDate'] >= start_3y]
    logger.info(f'df_3: {len(df_3)}')
    df_3 = com_filter(df_3, report_date, 3)
    logger.info(f'[com_filter] df_3: {len(df_3)}')
    df_3 = get_n_point_cnt(df_3, 3)
    # logger.info(f'df_3: {len(df_3)}')

    return df_5, df_3


# 公司范围：统计期间公司至少每年发行1个产品或3年累计发行6个或以上（5年累计发行10个或以上）
def com_filter(df_n, report_date, period):
    # df: InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, IssueStartDate, ClosePrice
    start_5 = report_date - relativedelta(years=5) + relativedelta(days=1)
    start_4 = report_date - relativedelta(years=4) + relativedelta(days=1)
    start_3 = report_date - relativedelta(years=3) + relativedelta(days=1)
    start_2 = report_date - relativedelta(years=2) + relativedelta(days=1)
    start_1 = report_date - relativedelta(years=1) + relativedelta(days=1)
    start = report_date + relativedelta(days=1)
    if period == 5:
        bins = [start_5, start_4, start_3, start_2, start_1, start]
        labels = [5, 4, 3, 2, 1]
    else:
        bins = [start_3, start_2, start_1, start]
        labels = [3, 2, 1]

    df = df_n.copy()
    df['year'] = pd.cut(df['IssueStartDate'], bins=bins, labels=labels, right=False)  # right=False 右开：不包括右边界

    # 统计发行个数
    df_cnt = df.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName', 'year'])['InnerCode'].count().reset_index()
    num_dict = {5: 10, 3: 6}
    # 公司-第1部分：满足累计发行个数
    df_cum = df_cnt.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['InnerCode'].sum().reset_index()
    com_1 = df_cum[df_cum['InnerCode'] >= num_dict[period]]['InvestAdvisorCode'].drop_duplicates()
    logger.info(f'com_1: {len(com_1)}')
    # 公司-第2部分：满足至少每年发行1个产品
    df_count = df_cnt.groupby(['InvestAdvisorCode', 'InvestAdvisorAbbrName'])['year'].count().reset_index()
    com_2 = df_count[df_count['year'] == period]['InvestAdvisorCode'].drop_duplicates()
    logger.info(f'com_2: {len(com_2)}')

    com_all = com_1.append(com_2).drop_duplicates()
    logger.info(f'com_all: {len(com_all)}')

    df_n = df_n[df_n['InvestAdvisorCode'].isin(com_all)]
    return df_n


def write_db(df):
    db_cnt = len(df)
    logger.info(f'db_cnt: {db_cnt}')
    if db_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_ComRank_ReverseSale} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_ComRank_ReverseSale, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 获取基金公司非货基金的规模 InvestAdvisorCode, size_nomoney
def get_com_size_nomoney(s_com, df_nav, period, report_date, start, df_date):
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
    # 'InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period', 'IndicatorValue', 'IssueCnt'
    df = df.join(df_size_nomoney.set_index('InvestAdvisorCode'), on='InvestAdvisorCode')
    df = df.fillna({'size_nomoney': 0})
    threshold_1 = 2 * 10 ** 10  # 200亿
    threshold_2 = 10 ** 11  # 1000亿
    bins = [0, threshold_1, threshold_2, np.Infinity]
    # labels = ['Low', 'Medium', 'High']
    labels = [1, 2, 3]
    df['Group'] = pd.cut(df['size_nomoney'], bins=bins, labels=labels, right=False)  # right=False 右开：不包括右边界

    # 添加排名字段
    df['rank'] = df.groupby('Group')['IndicatorValue'].rank(ascending=True, method='min')
    s = df.groupby('Group')['IndicatorValue'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()

    df_r = df.join(df_cnt, on='Group')
    logger.info(df_r.head(2))
    df_r['Rank'] = df_r.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    # 对参与排名的样本小于10的类型，不进行排名
    df_r['Rank'] = df_r['Rank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
    df_r = df_r[['InvestAdvisorCode', 'InvestAdvisorAbbrName', 'Period',
                 'Group', 'IndicatorValue', 'Rank', 'IssueCnt']]
    return df_r


def shzq_com_rank_reversesale():
    logger.info(f'start shzq_com_rank_reversesale ----------------------')

    flag, report_date = check_date()
    # flag = True
    logger.info(f'flag: {flag}  report_date: {report_date}')

    if flag:
        try:
            run_one_report(report_date)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_com_rank_reversesale finish')


def get_fund_date(engine, df_fund):
    # 查询成立日期和生效日期的孰晚值
    sql = f'''select InnerCode, EstablishmentDate, ExpireDate, InvestAdvisorCode
              from jydb.{MF_FundArchives}
              where EstablishmentDate is not null
    '''
    df_date = pd.read_sql(sql, engine)

    # df = df_fund.groupby('InnerCode')['StartDate'].min()
    # df_date = df_date.join(df, on='InnerCode')
    # df_date['StartDate'] = np.where(df_date['StartDate'] > df_date['EstablishmentDate'], df_date['StartDate'],
    #                                 df_date['EstablishmentDate'])
    # df_date = df_date[['InnerCode', 'StartDate', 'ExpireDate', 'InvestAdvisorCode']]

    df_date = df_date.rename(columns={'EstablishmentDate': 'StartDate'})
    df_date = df_date.drop_duplicates()

    return df_date


def run_one_report(report_date):
    period_dict = get_period_dict(report_date)
    logger.info(f'period_dict: {period_dict}')

    start_3y = period_dict[3][0] + relativedelta(days=1)
    start_5y = period_dict[5][0] + relativedelta(days=1)
    logger.info(f'start_5y: {start_5y} start_3y: {start_3y}')

    engine = DbUtil.get_engine('jywinnet')
    # InnerCode, InvestAdvisorCode, InvestAdvisorAbbrName, StartDate, EndDate
    df_fund = get_fund(engine, report_date, start_5y)
    s_main = get_main_fund(engine)
    df_fund = df_fund[df_fund['InnerCode'].isin(s_main)]
    logger.info(f'[main] df_fund: {len(df_fund)}')

    # 查询成立日期和生效日期的孰晚值  InnerCode, StartDate, ExpireDate, InvestAdvisorCode
    df_date = get_fund_date(engine, df_fund)
    logger.info(f'df_date: {len(df_date)}')

    # 发行日期 InnerCode, IssueStartDate
    df_issue = get_issue_date(engine, report_date, start_5y)
    logger.info(f'df_issue: {len(df_issue)}')
    df_issue = df_issue[df_issue['InnerCode'].isin(df_fund['InnerCode'])]
    logger.info(f'[target_fund] df_issue: {len(df_issue)}')

    # 收盘点位 TradingDay, ClosePrice
    df_point = get_issue_point(engine, report_date, start_5y)
    logger.info(f'df_point: {len(df_point)}')

    # 获取规模数据 InnerCode, EndDate, NetAssetsValue
    df_nav = get_asset(engine, report_date, start_5y)
    logger.info(f'df_nav: {len(df_nav)}')

    # 计算五年期、三年期的点位和主代码基金数量 InvestAdvisorCode, InvestAdvisorAbbrName, IndicatorValue,IssueCnt,Period
    df_5, df_3 = get_com_point_cnt(df_point, df_fund, df_issue, start_3y, start_5y, report_date)
    logger.info(f'df_5: {len(df_5)}')
    logger.info(f'df_3: {len(df_3)}')

    df_5y, df_3y = None, None
    # 排名 ----------------------------------------------------
    if not df_5.empty:
        s_com_5 = df_5['InvestAdvisorCode'].drop_duplicates()
        # InvestAdvisorCode, size_nomoney
        df_size_nomoney_5 = get_com_size_nomoney(s_com_5, df_nav, 5, report_date, start_5y, df_date)
        # InvestAdvisorCode, InvestAdvisorAbbrName, Period, IndicatorValue, Group, Rank, IssueCnt
        df_5y = calc_indicator_rank(df_5, df_size_nomoney_5)
    else:
        logger.info(f'df_5 empty')

    if not df_3.empty:
        s_com_3 = df_3['InvestAdvisorCode'].drop_duplicates()
        df_size_nomoney_3 = get_com_size_nomoney(s_com_3, df_nav, 3, report_date, start_3y, df_date)
        df_3y = calc_indicator_rank(df_3, df_size_nomoney_3)
    else:
        logger.info(f'df_3 empty')

    # 合并及入库
    if df_3y is None and df_5y is None:
        logger.info(f'df_all empty')
    else:
        df_all = pd.concat([df_5y, df_3y], ignore_index=True)
        if not df_all.empty:
            df_all['EndDate'] = report_date
            write_db(df_all)
        else:
            logger.info(f'df_all empty')


# 历史数据只计算每年最后一个季度区间为近1年的数据
def shzq_com_rank_reversesale_his():
    logger.info(f'start shzq_com_rank_reversesale_his ------------------------')
    start_year = 2023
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
            try:
                run_one_report(report_date)
            except Exception as e:
                logger.error(e)
                logger.error(traceback.format_exc())

    logger.info(f'shzq_com_rank_reversesale_his finish')


if __name__ == '__main__':
    # shzq_com_rank_reversesale_his()
    shzq_com_rank_reversesale()
