#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb

from dateutil.relativedelta import relativedelta
import pandas as pd
import numpy as np
import traceback
from app.common.log import logger
from app.utils import DbUtil

# 20240730 sp10 单一指标排名-年化夏普比率
# 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
# 20250715 周收益率改为从定制表中获取 SHZQ_Rank_Return_Weekly （原来的获取表：zhijunfund.mf_weekly_ret）
# 20250716 若基金类型变更表中有多条记录，但是类型不变的也算发生过变更（无需改动）

# 更新频率： 月度更新，月度结束后的第前5个工作日早上9点更新 定时任务crontab： 0 9 1-20 * *
# 字段：参考单一指标排名-基金收益率
# 基金范围：
# 主动投资股票基金-1010、混合基金-11、主动投资债券基金-1210、普通FOF-1520、设立或转型满5年的养老FOF基金-1530、1540
# 年化夏普比率：（平均周收益率 - 无风险周收益率）/ 周收益率标准差 * sqrt(52)
# 无风险收益率折算周收益率： （1 + 无风险年收益率）^(1/52) - 1
# 不同的区间，无风险收益率取值相同： 取截止日期之前最新的数据

MFE_FundTypeII = 'MFE_FundTypeII'
MFE_FundTypeChangeII = 'MFE_FundTypeChangeII'
SHZQ_Rank_Return_Weekly = 'SHZQ_Rank_Return_Weekly'  # 基金单一指标排名-定制周收益率表

SHZQ_Sharpe_Rank = 'SHZQ_Sharpe_Rank'
SHZQ_Sharpe_Rank_BasicInfo = 'SHZQ_Sharpe_Rank_BasicInfo'

year_cnt = 50  # 最大取近50年


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取交易日：start之后的n个交易日
def get_trading_days(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序

    df = pd.read_sql(sql, engine)
    df['TradingDate'] = df['TradingDate'].astype(str).str[:10]
    result = df['TradingDate'].tolist()
    return result


# 检查运行日期是否满足要求
def check_date(engine):
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')

    # 月度截止日期
    month_date = pd.date_range(end=run_day, periods=1, freq='M')
    month_date = str(month_date.tolist()[0])[:10]
    logger.info(f'month_date: {month_date}')

    # # 运行日期要求：月度结束后的第5个工作日
    # date_target = get_trading_day_nth(month_date, 5, engine)  # %Y-%m-%d
    # logger.info(f'date_target: {date_target}')

    date_target = get_trading_days(month_date, 5, engine)
    logger.info(f'date_target: {len(date_target)} {date_target}')

    if run_day_str in date_target:
        flag = True
    elif run_day_str > date_target[-1]:
        # 第5个工作日后，当期数据为空的情况
        sql = f'''select count(*) as cnt from {SHZQ_Sharpe_Rank} where EndDate='{month_date}'
            '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, month_date


# 获取近N年区间的开始日期、以及该日期前6个月的开始日期
def get_firstday_period_dict(month_date, n=year_cnt):
    # n = 50  # 近N年
    end = datetime.datetime.strptime(month_date, '%Y-%m-%d')
    end_next = end + datetime.timedelta(days=1)
    year = end_next.year
    month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()
    firstday_dict_6m = dict()  # 区间前6个月开始日期

    for i in range(n):
        j = i + 1
        firstday_dict[j] = str(year - j) + month_day
        firstday_dict_6m[j] = get_date_6m_before(firstday_dict[j])

    return firstday_dict, firstday_dict_6m


def get_date_6m_before(date_str):
    date_6m = datetime.datetime.strptime(date_str, '%Y-%m-%d') - relativedelta(months=6)
    date_6m = date_6m.strftime('%Y-%m-%d')
    return date_6m


def read_data(end_date, firstday_dict, firstday_dict_6m, engine):
    # 成立大于1.5年且未终止的基金
    table_name = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    tn_trustee = 'jydb.LC_InstiArchive'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate, a.ExpireDate, 
                    b.InvestAdvisorAbbrName, c.AbbrChiName as TrusteeAbbrName
                  from {table_name} a
                  left join {tn_advisor} b on b.InvestAdvisorCode = a.InvestAdvisorCode
                  left join {tn_trustee} c on c.CompanyCode = a.TrusteeCode
                  where a.EstablishmentDate < '{firstday_dict_6m.get(1)}' and (a.ExpireDate is null or a.ExpireDate > '{end_date}')
            '''
    df_target = pd.read_sql(sql, engine)
    df_target['EstablishmentDate'] = df_target['EstablishmentDate'].astype(str).str[:10]
    df_target['ExpireDate'] = df_target['ExpireDate'].astype(str).str[:10]
    logger.info(f'df_target: {len(df_target)}')

    # 合并基金类型
    sql = f'''select a.InnerCode, a.StartDate, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {MFE_FundTypeChangeII} a
              left join {MFE_FundTypeII} b on b.FundTypeCode=a.FundType
              left join {MFE_FundTypeII} c on c.FundTypeCode=b.FNodeCode
              left join {MFE_FundTypeII} d on d.FundTypeCode=c.FNodeCode
              where a.StartDate <= '{firstday_dict_6m.get(1)}' and (a.EndDate is null or a.EndDate > '{end_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')

    # 满足条件的基金类型
    # 主动投资股票基金-1010、混合基金-11、主动投资债券基金-1210、普通FOF-1520、设立或转型满5年的养老FOF基金-1530、1540
    df_target = df_target[df_target['FundTypeLevel1'].isin(['混合基金']) |
                          df_target['FundTypeLevel2'].isin(['主动投资股票基金', '主动投资债券基金',
                                                            '普通FOF', '养老目标日期FOF', '养老目标风险FOF'])]
    df_target = df_target[~(df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF']) &
                            (df_target['EstablishmentDate'] > firstday_dict.get(5)))]
    logger.info(f'[target_type] df_target: {len(df_target)}')
    if df_target.empty:
        return None, None, None

    # 基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')
    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 基金经理
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as Manager, AccessionDate from {tn_manager} 
                  where PostName=1 and AccessionDate <= '{end_date}' and (DimissionDate is null or DimissionDate > '{end_date}')
        '''
    df_manager = pd.read_sql(sql, engine)
    df_manager['AccessionDate'] = df_manager['AccessionDate'].astype(str).str[:10]
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager2 = df_manager[['InnerCode', 'Manager']].groupby('InnerCode').apply(lambda x: ','.join(x['Manager']))
    df_manager2.name = 'Manager'
    df_manager2 = df_manager2.to_frame()
    logger.info(f'[str_join] df_manager2: {len(df_manager2)}')

    df_target = df_target.join(df_manager2, on='InnerCode')

    return df_target, df_type, df_manager


def get_rmb_weekly_rate(end_date, engine):
    # 无风险收益：一年期定存利率
    # 20240822 按实际时点的数据进行计算

    table_name = 'jydb.Bond_RMBInterestRate'
    sql = f'''select AdjustDate, TimeDeposit1Y
              from {table_name} 
              where AdjustDate <= '{end_date}' 
              order by AdjustDate 
    '''

    # sql = f'''select TimeDeposit1Y
    #           from {table_name}
    #           where AdjustDate <= '{end_date}'
    #           order by AdjustDate desc limit 1
    # '''
    df_rmb = pd.read_sql(sql, engine)
    logger.info(f'df_rmb: {len(df_rmb)}')
    #
    # deposit1y = df_rmb.iloc[0]['TimeDeposit1Y']
    # rmb_weekly_rate = pow(1 + deposit1y, 1/52) - 1
    # logger.info(f'rmb_weekly_rate: {rmb_weekly_rate}  deposit1y: {deposit1y}')
    # return rmb_weekly_rate

    df_rmb['rmb_weekly_rate'] = df_rmb['TimeDeposit1Y'].apply(lambda x: pow(1 + x, 1/52) - 1)
    # df_rmb['AdjustDate'] = df_rmb['AdjustDate'].astype(str).str[:10]
    return df_rmb


# 获取暂停运作和异常数据
def get_abnormal(end_date, engine):
    # 20230606 基金暂停运作信息 71-暂停基金运作 72-恢复基金运作
    table_name = 'jydb.MF_ListStatus'
    sql = f'''select InnerCode, ChangeDate, ChangeType
              from {table_name}
              where ChangeType in (71,72) and ChangeDate <= '{end_date}'
    '''
    df_change = pd.read_sql(sql, engine)
    df_change['ChangeDate'] = df_change['ChangeDate'].astype(str).str[:10]
    logger.info(f'df_change: {len(df_change)}')

    # 20230607 基金净值异常数据
    table_name = 'SHZQ_FundNavAbnormal'
    sql = f'''select distinct InnerCode, TradingDay
              from {table_name}
              where IfEffected=1 and TradingDay <= '{end_date}'
    '''
    df_abnormal = pd.read_sql(sql, engine)
    df_abnormal['TradingDay'] = df_abnormal['TradingDay'].astype(str).str[:10]
    logger.info(f'df_abnormal: {len(df_abnormal)}')

    return df_change, df_abnormal


# 增加字段：异常说明 例如：xx日至xx日暂停运作，xx日该基金净值异常
def set_abnormal(df_target, df_change, df_abnormal, df_shares, firstday_dict):

    def process_change(df):
        s_71 = df[df['ChangeType'] == 71]['ChangeDate']
        s_72 = df[df['ChangeType'] == 72]['ChangeDate']
        s_e_lst = list(zip(s_71, s_72))

        str_lst = []
        for (s, e) in s_e_lst:
            e2 = datetime.datetime.strptime(e, '%Y-%m-%d') - datetime.timedelta(days=1)
            e2 = e2.strftime('%Y-%m-%d')
            str_lst.append(f'{s}至{e2}暂停运作')

        if len(s_71) > len(s_72):
            start = s_71.iloc[len(s_71) - 1]
            str_lst.append(f'{start}至今暂停运作')

        if len(str_lst) == 0:
            return None

        return ','.join(str_lst)

    def process_abnormal(x):
        ret = None
        for i in range(1, year_cnt + 1):
            if x > firstday_dict.get(i):
                ret = f'近{i}年疑似存在净值异常'
                break
        return ret

    if df_change.empty and df_abnormal.empty:
        df_target['AbnormalNotes'] = None
    else:
        if not df_change.empty:
            df_change = df_change.groupby('InnerCode').apply(process_change)
            df_change.name = 'AbnormalNotes'
            df_change = df_change.to_frame()

            df_target = df_target.join(df_change, on='InnerCode')
        else:
            df_target['AbnormalNotes'] = None

        if not df_abnormal.empty:
            # 基金净值异常数据
            df_abnormal = df_abnormal.groupby('InnerCode')['TradingDay'].max()
            df_abnormal = df_abnormal.reset_index()
            df_abnormal['Notes'] = df_abnormal['TradingDay'].apply(process_abnormal)

            df_target = df_target.join(df_abnormal[['InnerCode', 'Notes']].set_index('InnerCode'), on='InnerCode')
        else:
            df_target['Notes'] = None

        df_target['AbnormalNotes'] = df_target.apply(combine_notes, axis=1)
        # df_target['AbnormalNotes'] = df_target.parallel_apply(combine_notes, axis=1)
        del df_target['Notes']

    df_target = set_abnormal_shares(df_target, df_shares, firstday_dict)

    return df_target


def combine_notes(s):
    n = s['Notes']
    nvan = s['AbnormalNotes']
    if pd.isna(n):
        return nvan
    elif pd.isna(nvan):
        return n
    else:
        return nvan + ';' + n


def set_abnormal_shares(df_target, df_shares, firstday_dict):
    df_tmp = df_shares[df_shares['EndShares'] == 0]
    s_zero = df_tmp['InnerCode'].drop_duplicates().tolist()
    logger.info(f'zero_shares_fund: {len(s_zero)}')

    df_tmp = df_tmp.groupby('InnerCode')['EndDate'].max()
    df_tmp = df_tmp.reset_index()

    def process_shares(x):
        ret = None
        for i in range(1, year_cnt + 1):
            if x > firstday_dict.get(i):
                ret = f'近{i}年疑似存在季度末基金份额为0'
                break
        return ret

    df_tmp['Notes'] = df_tmp['EndDate'].apply(process_shares)
    df_target = df_target.join(df_tmp[['InnerCode', 'Notes']].set_index('InnerCode'), on='InnerCode')
    df_target['AbnormalNotes'] = df_target.apply(combine_notes, axis=1)
    del df_target['Notes']

    return df_target


# 季度末基金份额
def get_shares(month_date, engine, start_date=None):
    table_name = 'jydb.MF_SharesChange'
    if start_date:
        sql = f'''select distinct InnerCode, EndDate, EndShares
                  from {table_name}
                  where EndDate between '{start_date}' and '{month_date}' and StatPeriod=3
        '''
    else:
        sql = f'''select distinct InnerCode, EndDate, EndShares
                  from {table_name}
                  where EndDate <= '{month_date}' and StatPeriod=3
        '''
    df_shares = pd.read_sql(sql, engine)
    df_shares = df_shares.drop_duplicates()
    df_shares['EndDate'] = df_shares['EndDate'].astype(str).str[:10]
    logger.info(f'df_shares: {len(df_shares)}')

    return df_shares


# def get_period_data(period, df_return_daily, df_fund_target, firstday_period_dict):
#     period_startdate = firstday_period_dict.get(period)
#     logger.info(f'period_startdate: {period_startdate}')
#     df_fund_period = df_fund_target[df_fund_target['EstablishmentDate'] <= period_startdate]
#     df = df_return_daily[df_return_daily['InnerCode'].isin(df_fund_period['InnerCode'])]
#     df = df[df['EndDate'] >= period_startdate]
#     logger.info(f'[period={period}] df: {len(df)}')
#     return df


# 获取主代码基金
def get_main_fund(engine):
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from {tn_fund} 
    '''
    df_fund_target = pd.read_sql(sql, engine)
    df_fund_target = df_fund_target.drop_duplicates()
    logger.info(f'df_fund_target: {len(df_fund_target)}')

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund: {len(s)}')
    return s


# 获取交易日：start前推第n个交易日
def get_trading_day_nth_before(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{start}' 
              order by TradingDate desc limit {n}
            '''  # 降序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取截止日期前推5个工作日都没有净值的基金
def get_no_nv_fund(df_return_daily, df_target, end_date, engine):
    date_taret = get_trading_day_nth_before(end_date, 5, engine)
    logger.info(f'trading_day_before_5: {date_taret}')

    df_tmp = df_return_daily.groupby('InnerCode')['EndDate'].max().reset_index()
    s = df_tmp[df_tmp['EndDate'] < date_taret]['InnerCode']
    s = pd.concat([s, pd.Series(list(set(df_target['InnerCode']) - set(df_tmp['InnerCode'])))])
    return s


# 获取日频收益率数据
def get_return_daily(end_date, df_target, engine, start_date=None):
    logger.info(f'target_fund_num: {len(df_target["InnerCode"].drop_duplicates())}')
    fund_str = str(tuple(df_target["InnerCode"].drop_duplicates())).replace(',)', ')')
    # 查询时间较长
    table_name = 'jydb.MF_FundNetValueRe'
    if start_date:
        sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate as DailyGrowthRate
                  from {table_name}
                  where InnerCode in {fund_str} and TradingDay between '{start_date}' and '{end_date}' and NVRDailyGrowthRate is not null 
        '''
    else:
        sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate as DailyGrowthRate
                  from {table_name}
                  where InnerCode in {fund_str} and TradingDay <= '{end_date}' and NVRDailyGrowthRate is not null 
        '''
    df_return_daily = pd.read_sql(sql, engine)
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    df_return_daily['EndDate'] = df_return_daily['EndDate'].astype(str).str[:10]
    df_return_daily['DailyGrowthRate'] = df_return_daily['DailyGrowthRate'] / 100
    # df_return_daily = df_return_daily[df_return_daily['InnerCode'].isin(df_target['InnerCode'])]
    # logger.info(f'[target] df_return_daily: {len(df_return_daily)}')
    logger.info(df_return_daily.head())

    return df_return_daily


# 20250715 周收益率改为从定制表中获取 SHZQ_Rank_Return_Weekly （原来的获取表：zhijunfund.mf_weekly_ret）
def get_return_weekly(end_date, df_target, engine, start_date=None):
    logger.info(f'target_fund_num: {len(df_target["SecuCode"].drop_duplicates())}')
    fund_str = str(tuple(df_target["SecuCode"].drop_duplicates())).replace(',)', ')')

    if start_date:
        sql = f'''select SecuCode, EndDate, `Return` as weekly_return, Valid
                  from {SHZQ_Rank_Return_Weekly}
                  where SecuCode in {fund_str} and EndDate between '{start_date}' and '{end_date}'
        '''
    else:
        sql = f'''select SecuCode, EndDate, `Return` as weekly_return, Valid
                  from {SHZQ_Rank_Return_Weekly}
                  where SecuCode in {fund_str} and EndDate <= '{end_date}'
        '''
    df_return_weekly = pd.read_sql(sql, engine)
    logger.info(f'df_return_weekly: {len(df_return_weekly)}')

    df_return_weekly['EndDate'] = df_return_weekly['EndDate'].astype(str).str[:10]
    logger.info(df_return_weekly.head())

    return df_return_weekly


# 统计区间内存在暂停运作的基金
def get_suspend(df_change, firstday):
    df_tmp1 = df_change[(df_change['ChangeType'] == 71) & (df_change['ChangeDate'] >= firstday)]
    # logger.info(f'df_tmp1: {len(df_tmp1)}')

    df_change_sub = df_change[df_change['ChangeDate'] < firstday]
    if len(df_change_sub) > 0:
        df_tmp = df_change_sub.groupby('InnerCode')['ChangeDate'].max().reset_index()
        df_change_sub = df_tmp.join(df_change_sub.set_index(['InnerCode', 'ChangeDate']),
                                    on=['InnerCode', 'ChangeDate'])
        df_tmp2 = df_change_sub[df_change_sub['ChangeType'] == 71]
        # logger.info(f'df_tmp2: {len(df_tmp2)}')

        s_tmp = df_tmp1['InnerCode'].append(df_tmp2['InnerCode']).drop_duplicates()
    else:
        s_tmp = df_tmp1['InnerCode'].drop_duplicates()

    # logger.info(f'[suspend] s_tmp: {len(s_tmp)}')
    return s_tmp


# 统计区间内存在季度末基金份额是0的基金
def get_zero_shares(df_shares, firstday):
    df_tmp = df_shares[(df_shares['EndDate'] >= firstday) & (df_shares['EndShares'] == 0)]
    s_tmp = df_tmp['InnerCode'].drop_duplicates()

    return s_tmp


def compute_sharpe(df_period, df_rmb):
    # df_period: SecuCode, EndDate, weekly_return
    # df_rmb: AdjustDate, TimeDeposit1Y, rmb_weekly_rate
    df_period['EndDate'] = pd.to_datetime(df_period['EndDate'])
    df_period = df_period.sort_values(by='EndDate')

    df_period = pd.merge_asof(df_period, df_rmb, left_on='EndDate', right_on='AdjustDate', direction='backward')
    df_period = df_period[['SecuCode', 'weekly_return', 'rmb_weekly_rate']]
    # ddof 默认为1（分母为N-1） 如果需要与Numpy std保持一致（分母为N），需要设置ddof=0
    # s = df_period.groupby('InnerCode')['WeeklyGR'].apply(lambda x: (x.mean() - rmb_rate)/x.std(ddof=1) * np.sqrt(52))

    s = df_period.groupby('SecuCode').apply(
        lambda x: (x['weekly_return'].mean() - x['rmb_weekly_rate'].mean()) / x['weekly_return'].std(ddof=1) * np.sqrt(
            52))
    s.name = 'IndicatorValue'
    df = s.reset_index()
    df = df.replace({np.inf: np.NaN, -np.inf: np.NaN})  # 标准差为0，不计算
    return df


# 计算年化夏普比率和排名
def calc_sharpe_rank(df_target, df_weekly_rate, df_type, s_main, df_change, df_shares,
                     df_abnormal, firstday_dict, firstday_dict_6m, df_rmb, engine):

    df_lst = []
    for key, firstday in firstday_dict.items():
        logger.info(f'period={key} ---------------------')
        firstday_6m = firstday_dict_6m.get(key)
        logger.info(f'firstday: {firstday}  firstday_6m: {firstday_6m}')

        # 满足区间要求的基金
        s_code = df_target[(df_target['EstablishDate'] < firstday_6m) &
                           (df_target['StartDate'] <= firstday_6m)]['SecuCode']
        logger.info(f's_code: {len(s_code)}')
        if s_code.empty:
            logger.info(f'no_fund')
            break

        # SecuCode, EndDate, weekly_return, Valid
        df_wr_period = df_weekly_rate[(df_weekly_rate['EndDate'] >= firstday) &
                                         (df_weekly_rate['SecuCode'].isin(s_code))]
        logger.info(f'df_wr_period: {len(df_wr_period)}')

        # 20250821 剔除包含区间外交易日的周收益率
        min_date = df_wr_period['EndDate'].min()
        sunday = pd.to_datetime(min_date) - relativedelta(days=7)  # 周日
        td = get_trading_day_nth(sunday, 1, engine)
        if td < firstday:
            df_wr_period = df_wr_period[df_wr_period['EndDate'] != min_date]
            logger.info(f'df_wr_period: {len(df_wr_period)}')

        # 20250715 不完整周所在的区间内该基金不参与评价指标与排名的计算
        code_del = df_wr_period[df_wr_period['Valid'] == 0]['SecuCode']
        df_wr_period = df_wr_period[~df_wr_period['SecuCode'].isin(code_del)]
        df_wr_period = df_wr_period.drop('Valid', axis=1)
        logger.info(f'[del_not_complete_week] df_wr_period: {len(df_wr_period)}')

        if df_wr_period.empty:
            continue

        df_sharpe = compute_sharpe(df_wr_period, df_rmb)

        # InnerCode, SecuCode, IndicatorValue
        df_sharpe = df_sharpe.join(df_target[['InnerCode', 'SecuCode']].set_index('SecuCode'), on='SecuCode')

        # 计算排名 ----------------------------------
        # 仅主代码参与排名
        df_rank = df_sharpe[df_sharpe['InnerCode'].isin(s_main)]
        logger.info(f'[maincode] df_rank: {len(df_rank)}')

        # 存在暂停运作的基金，不参与排名
        s_tmp = get_suspend(df_change, firstday_6m)
        logger.info(f'suspend_fund: {len(s_tmp)}')
        df_rank = df_rank[~df_rank['InnerCode'].isin(s_tmp)]
        logger.info(f'[del_suspend] df_rank: {len(df_rank)}')

        # 季度末基金份额存在为0的基金，不参与排名
        s_tmp = get_zero_shares(df_shares, firstday_6m)
        logger.info(f'zero_shares_fund: {len(s_tmp)}')
        df_rank = df_rank[~df_rank['InnerCode'].isin(s_tmp)]
        logger.info(f'[del_zero_shares] df_rank: {len(df_rank)}')

        # 存在净值异常的基金，不参与排名
        df_abnormal_sub = df_abnormal[df_abnormal['TradingDay'] >= firstday]
        logger.info(f'nv_abnormal_fund: {len(df_abnormal_sub["InnerCode"].drop_duplicates())}')
        df_rank = df_rank[~df_rank['InnerCode'].isin(df_abnormal_sub['InnerCode'])]
        logger.info(f'[del_abnormal] df_rank: {len(df_rank)}')

        if df_rank.empty:
            continue

        # 20240806 当值为负值时，不进行排名
        df_rank_sub = df_rank[df_rank['IndicatorValue'] >= 0]
        logger.info(f'[>=0] df_rank_sub: {len(df_rank_sub)}')

        # 添加排名字段
        # InnerCode, SecuCode, IndicatorValue, FundTypeCode
        df_rank_sub = df_rank_sub.join(df_type[['InnerCode', 'FundTypeCode']].set_index('InnerCode'), on='InnerCode')
        df_rank_sub['rank'] = df_rank_sub.groupby('FundTypeCode')['IndicatorValue'].rank(ascending=False, method='min')
        s = df_rank_sub.groupby('FundTypeCode')['IndicatorValue'].count()
        s.name = 'cnt'
        df_cnt = s.to_frame()

        df_rank_sub = df_rank_sub.join(df_cnt, on='FundTypeCode')
        logger.info(df_rank_sub.head(2))

        df_rank_sub['Rank'] = df_rank_sub.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
        df_rank_sub['RankPercent'] = df_rank_sub.apply(lambda x: round(int(x['rank']) / int(x['cnt']), 4), axis=1)
        # 对参与排名的样本小于10的类型，不进行排名
        df_rank_sub['Rank'] = df_rank_sub['Rank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
        df_rank_sub['RankPercent'] = np.where(pd.isna(df_rank_sub['Rank']), None, df_rank_sub['RankPercent'])

        df_rank = df_rank.join(df_rank_sub[['InnerCode', 'Rank', 'RankPercent']].set_index('InnerCode'), on='InnerCode')
        df_rank['Period'] = key
        # df_rank = df_rank[['InnerCode', 'SecuCode', 'Period', 'IndicatorValue', 'Rank', 'RankPercent']]
        df_lst.append(df_rank)

    if len(df_lst) > 0:
        df_sharpe_rank = pd.concat(df_lst, ignore_index=True)
    else:
        df_sharpe_rank = pd.DataFrame()
    return df_sharpe_rank


def write_db(df, df_sharpe_rank):
    rank_cnt = len(df_sharpe_rank)
    logger.info(f'rank_cnt: {rank_cnt} basic_cnt: {len(df)}')
    if rank_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_Sharpe_Rank_BasicInfo} where EndDate='{end_date}' '''
            conn.execute(sql_del)
            sql_del = f'''delete from {SHZQ_Sharpe_Rank} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_Sharpe_Rank_BasicInfo, engine, if_exists='append', index=False)
        df_sharpe_rank.to_sql(SHZQ_Sharpe_Rank, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'df_sharpe_rank: no new_data')


# 主方法
def shzq_sharpe_rank():
    logger.info(f'start shzq_sharpe_rank ----------------')
    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    flag, run_day, month_date = check_date(engine)
    # flag, run_day, month_date = True, '2025-08-21', '2025-04-30'  # debug
    logger.info(f'flag: {flag}  run_day: {run_day}  month_date: {month_date}')

    if flag:
        try:
            firstday_dict, firstday_dict_6m = get_firstday_period_dict(month_date)
            logger.info(f'firstday_dict: {len(firstday_dict)} {firstday_dict}')
            logger.info(f'firstday_dict_6m: {len(firstday_dict_6m)} {firstday_dict_6m}')

            # 获取符合条件的基金及关联字段
            df_target, df_type, df_manager = read_data(month_date, firstday_dict, firstday_dict_6m, engine)

            # 获取目标基金对应的日频收益率
            # InnerCode, EndDate, DailyGrowthRate
            # 20240808 只查下近一个月的，用于剔除5个工作日无净值的基金
            start_tmp = str(datetime.datetime.strptime(month_date, '%Y-%m-%d') - relativedelta(months=1))[:10]
            logger.info(f'start_tmp: {start_tmp}')
            df_return_daily = get_return_daily(month_date, df_target, engine, start_tmp)

            # 20240808 周收益率需求方确认：为了统一改为取数据表 mf_weekly_ret
            # SecuCode, EndDate, weekly_return, Valid
            df_weekly_rate = get_return_weekly(month_date, df_target, engine)

            df_rmb = get_rmb_weekly_rate(month_date, engine)

            # 剔除5个工作日内都没有披露净值的基金
            s_no_nv = get_no_nv_fund(df_return_daily, df_target, month_date, engine)
            logger.info(f's_no_nv: {len(s_no_nv)}')

            df_target = df_target[~df_target['InnerCode'].isin(s_no_nv)]
            df_weekly_rate = df_weekly_rate[df_weekly_rate['SecuCode'].isin(df_target['SecuCode'])]
            logger.info(f'[del_nonv] df_target: {len(df_target)}')
            logger.info(f'[del_nonv] df_weekly_rate: {len(df_weekly_rate)}')

            # 主代码基金
            s_main = get_main_fund(engine)

            # 增加字段： 是否参与排名份额
            df_target['IfRank'] = np.where(df_target['InnerCode'].isin(s_main), 1, 0)

            # 暂停运作、净值异常
            df_change, df_abnormal = get_abnormal(month_date, engine)

            # 季度末基金份额
            df_shares = get_shares(month_date, engine)

            # 设置字段 AbnormalNotes
            df_target = set_abnormal(df_target, df_change, df_abnormal, df_shares, firstday_dict)
            logger.info(f'set_abnormal done')

            df_target['EndDate'] = month_date
            df_target = df_target.rename(columns={'EstablishmentDate': 'EstablishDate'})
            df_target = df_target.replace({'ExpireDate': {'NaT': None}})
            logger.info(df_target.head(2))

            # 年化夏普比率和排名
            # df_return_daily['week'] = pd.to_datetime(df_return_daily['EndDate']).\
            #     apply(lambda x: '-'.join(map(str, x.isocalendar()))[:7])
            df_sharpe_rank = calc_sharpe_rank(df_target, df_weekly_rate, df_type, s_main, df_change, df_shares,
                                              df_abnormal, firstday_dict, firstday_dict_6m, df_rmb, engine)
            df_sharpe_rank['EndDate'] = month_date
            logger.info(f'df_sharpe_rank: {len(df_sharpe_rank)}')
            logger.info(df_sharpe_rank.head(3))

            df_target = df_target[['EndDate', 'InnerCode', 'SecuCode', 'SecuAbbr', 'MainCode', 'EstablishDate',
                                   'ExpireDate', 'FundTypeLevel1', 'FundTypeLevel2', 'FundType', 'FundTypeCode',
                                   'InvestAdvisorAbbrName', 'TrusteeAbbrName', 'Manager', 'IfRank', 'AbnormalNotes'
                                   ]]

            # 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
            df_tmp = df_target[df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF'])]
            df_sharpe_rank = df_sharpe_rank[~(df_sharpe_rank['InnerCode'].isin(df_tmp['InnerCode']) &
                                              (df_sharpe_rank['Period'] < 5)
                                             )]
            logger.info(f'df_sharpe_rank: {len(df_sharpe_rank)}')

            write_db(df_target, df_sharpe_rank)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_sharpe_rank finish')


def shzq_sharpe_rank_his():
    logger.info(f'start shzq_sharpe_rank_his ----------------')
    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    # 主代码基金
    s_main = get_main_fund(engine)

    start_year = 2024
    for i in range(year_cnt-20):
        month_date = str(start_year - i) + '-12-31'
        logger.info(f'month_date: {month_date}')

        try:
            firstday_dict, firstday_dict_6m = get_firstday_period_dict(month_date)
            logger.info(f'firstday_dict: {len(firstday_dict)} {firstday_dict}')
            logger.info(f'firstday_dict_6m: {len(firstday_dict_6m)} {firstday_dict_6m}')

            # 获取符合条件的基金及关联字段
            df_target, df_type, df_manager = read_data(month_date, firstday_dict, firstday_dict_6m, engine)
            if df_target is None:
                continue

            # # 获取目标基金对应的日频收益率
            # df_return_daily = get_return_daily(month_date, df_target, engine)
            # 20240808 只查下近一个月的，用于剔除5个工作日无净值的基金
            start_tmp = str(datetime.datetime.strptime(month_date, '%Y-%m-%d') - relativedelta(months=1))[:10]
            logger.info(f'start_tmp: {start_tmp}')
            df_return_daily = get_return_daily(month_date, df_target, engine, start_tmp)

            # 20240808 周收益率需求方确认：为了统一改为取数据表 mf_weekly_ret
            # SecuCode, EndDate, weekly_return, Valid
            df_weekly_rate = get_return_weekly(month_date, df_target, engine)

            df_rmb = get_rmb_weekly_rate(month_date, engine)

            # 剔除5个工作日内都没有披露净值的基金
            s_no_nv = get_no_nv_fund(df_return_daily, df_target, month_date, engine)
            logger.info(f's_no_nv: {len(s_no_nv)}')

            df_target = df_target[~df_target['InnerCode'].isin(s_no_nv)]
            df_weekly_rate = df_weekly_rate[df_weekly_rate['SecuCode'].isin(df_target['SecuCode'])]
            # df_return_daily = df_return_daily[~df_return_daily['InnerCode'].isin(s_no_nv)]
            logger.info(f'[del_nonv] df_target: {len(df_target)}')
            logger.info(f'[del_nonv] df_weekly_rate: {len(df_weekly_rate)}')

            # 增加字段： 是否参与排名份额
            df_target['IfRank'] = np.where(df_target['InnerCode'].isin(s_main), 1, 0)

            # 暂停运作、净值异常
            df_change, df_abnormal = get_abnormal(month_date, engine)

            # 季度末基金份额
            df_shares = get_shares(month_date, engine)

            # 设置字段 AbnormalNotes
            df_target = set_abnormal(df_target, df_change, df_abnormal, df_shares, firstday_dict)
            logger.info(f'set_abnormal done')

            df_target['EndDate'] = month_date
            df_target = df_target.rename(columns={'EstablishmentDate': 'EstablishDate'})
            df_target = df_target.replace({'ExpireDate': {'NaT': None}})
            logger.info(df_target.head(2))

            # 年化夏普比率和排名
            firstday_dict_tmp = {1: firstday_dict.get(1)}
            # df_return_daily['week'] = pd.to_datetime(df_return_daily['EndDate']).\
            #     apply(lambda x: '-'.join(map(str, x.isocalendar()))[:7])
            df_sharpe_rank = calc_sharpe_rank(df_target, df_weekly_rate, df_type, s_main, df_change, df_shares,
                                              df_abnormal, firstday_dict_tmp, firstday_dict_6m, df_rmb, engine)
            df_sharpe_rank['EndDate'] = month_date
            logger.info(f'df_sharpe_rank: {len(df_sharpe_rank)}')
            logger.info(df_sharpe_rank.head(3))

            df_target = df_target[['EndDate', 'InnerCode', 'SecuCode', 'SecuAbbr', 'MainCode', 'EstablishDate',
                                   'ExpireDate', 'FundTypeLevel1', 'FundTypeLevel2', 'FundType', 'FundTypeCode',
                                   'InvestAdvisorAbbrName', 'TrusteeAbbrName', 'Manager', 'IfRank', 'AbnormalNotes'
                                   ]]

            # 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
            df_tmp = df_target[df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF'])]
            df_sharpe_rank = df_sharpe_rank[~(df_sharpe_rank['InnerCode'].isin(df_tmp['InnerCode']) &
                                              (df_sharpe_rank['Period'] < 5)
                                              )]
            logger.info(f'df_sharpe_rank: {len(df_sharpe_rank)}')

            write_db(df_target, df_sharpe_rank)

        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_sharpe_rank_his finish')


if __name__ == '__main__':
    # shzq_sharpe_rank_his()
    shzq_sharpe_rank()
