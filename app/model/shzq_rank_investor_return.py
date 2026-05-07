#! usr/bin/env python3
# -*- coding:utf-8 -*-

import pdb
import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240722 sp10 单一指标排名-投资者回报
# 20250716 若基金类型变更表中有多条记录，但是类型不变的也算发生过变更（无需改动）

# 更新频率： 年度更新，03-31之后的第2个工作日更新上一年12-31的数据
# 范围：四个权益类榜单 [1-普通股票基金101010、2-偏股混合基金111010、3-灵活配置混合基金111020、4-指数型股票基金1020]
# 20240910 要求排名具体到三级分类，故范围扩展到五个权益类榜单
# [1-普通股票基金101010、2-偏股混合基金111010、3-灵活配置混合基金111020、4-标准指数股票基金102010、5-增强指数股票基金102020]

SHZQ_InvestorReturn_Rank = 'SHZQ_InvestorReturn_Rank'
MFE_FundTypeII = 'MFE_FundTypeII'
MFE_FundTypeChangeII = 'MFE_FundTypeChangeII'
MF_MainFinancialIndex = 'MF_MainFinancialIndex'
MF_MainFinancialIndexQ = 'MF_MainFinancialIndexQ'
MF_SharesChange = 'MF_SharesChange'


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    engine = DbUtil.get_engine('jywinnet')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
    '''  # 升序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')

    year = run_day.year
    report_date = str(year - 1) + '-12-31'
    d = str(year) + '-03-31'

    # 运行日期要求：每年3月31日之后的第2个工作日
    date_target = get_trading_day_nth(d, 2)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 当期数据为空的情况
        engine = DbUtil.get_engine('jywinnet')
        sql = f'''select count(*) as cnt from {SHZQ_InvestorReturn_Rank} where EndDate='{report_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


# 获取资产净值
def get_asset(report_date, df_target, engine):
    report_date_start = str(int(report_date[:4]) - 3) + '-12-31'
    # right(left(EndDate, 10), 5) in ('03-31', '06-30', '09-30', '12-31')
    sql = f'''select InnerCode, EndDate, NetAssetsValue
              from jydb.{MF_MainFinancialIndexQ} 
              where EndDate >= '{report_date_start}' and EndDate <= '{report_date}' 
                    and InfoSource in (17,61,23,63) 
                    and NetAssetsValue is not null
    '''
    df_nav = pd.read_sql(sql, engine)
    df_nav['EndDate'] = df_nav['EndDate'].astype(str).str[:10]
    df_nav = df_nav[df_nav['InnerCode'].isin(df_target['InnerCode'])]
    # logger.info(f'df_nav: {len(df_nav)}')
    return df_nav


# 计算满足规模条件的基金: 近3年平均、近1年平均、最近一个报告期资产净值不小于2亿
def filter_asset(df, df_nav):
    # df: InnerCode, EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    ends = df['EndDate'].max()
    logger.info(f'ends: {ends}')

    # 近3年平均
    s_mean = df.groupby('InnerCode')['AVG_Asset'].mean()
    df_mean = s_mean.reset_index()
    size = 2 * 10 ** 8  # 2亿
    s_asset = df_mean[df_mean['AVG_Asset'] >= size]['InnerCode']
    logger.info(f's_asset: {len(s_asset)}')

    s_1 = df[(df['EndDate'] == ends) & (df['AVG_Asset'] < size)]['InnerCode']  # 近1年平均
    s_2 = df_nav[(df_nav['EndDate'] == ends) & (df_nav['NetAssetsValue'] < size)]['InnerCode']  # 最近一个报告期

    s_asset = set(s_asset).difference(set(s_1)).difference(set(s_2))  # 剔除
    logger.info(f'[del] s_asset: {len(s_asset)}')
    return s_asset


# 计算年平均规模
def process_asset(df, report_date):
    # df_nav： InnerCode, EndDate, NetAssetsValue
    s_cnt = df.groupby('InnerCode')['NetAssetsValue'].count()
    s_cnt.name = 'cnt'
    df = df.join(s_cnt, on='InnerCode')
    df = df[df['cnt'] == 5]
    logger.info(f'[have_5] df: {len(df)}')

    s_mean = df.groupby('InnerCode')['NetAssetsValue'].mean()
    df_mean = s_mean.reset_index()
    size = 2 * 10 ** 8  # 2亿
    s_asset = df_mean[df_mean['NetAssetsValue'] >= size]['InnerCode']
    logger.info(f's_asset: {len(s_asset)}')

    # 最近1个报告期期末资产净值不小于2亿元
    df_tmp = df[df['EndDate'] == report_date]
    s_tmp = df_tmp[df_tmp['NetAssetsValue'] < size]['InnerCode']

    s_asset = set(s_asset).difference(set(s_tmp))  # 剔除
    logger.info(f'[del] s_asset: {len(s_asset)}')
    return s_asset


# 获取T年 非浮动费率型 的基金: 截止日期下 ChargeRateType=15000 ChargeRateDiv=170000000 且不存在ChargeRateType=21000的记录
def get_not_floating(report_date, engine):
    tn = 'jydb.MF_ChargeRateNew'
    sql = f'''select InnerCode, ChargeRateType
              from {tn}
              where ExcuteDate <= '{report_date}' and (CancelDate is null or CancelDate > '{report_date}')
                and (ChargeRateType=21000 or (ChargeRateType=15000 and ChargeRateDiv=170000000))
    '''
    df = pd.read_sql(sql, engine)
    fund_21000 = df[df['ChargeRateType'] == 21000]['InnerCode'].drop_duplicates()
    fund_code = df[~df['InnerCode'].isin(fund_21000)]['InnerCode'].drop_duplicates()
    logger.info(f'[{report_date}] not_floating: {len(fund_code)}')

    return fund_code


# 获取T年 无子代码的基金
def get_no_subcode(report_date, engine):
    tn = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, MainCode
              from {tn}
              where EstablishmentDate <= '{report_date}' 
    '''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()
    s_cnt = df.groupby('MainCode')['InnerCode'].count()
    s_cnt.name = 'cnt'
    df_cnt = s_cnt.to_frame()
    df = df.join(df_cnt, on='MainCode')
    fund_code = df[df['cnt'] == 1]['InnerCode'].drop_duplicates()
    logger.info(f'[{report_date}] no_subcode: {len(fund_code)}')
    return fund_code


# 获取T年管理费率
def get_manage_rate(report_date, engine):
    tn = 'jydb.MF_ChargeRateNew'
    sql = f'''select InnerCode, MinChargeRate/100 as MinChargeRate
              from {tn}
              where ExcuteDate <= '{report_date}' and (CancelDate is null or CancelDate > '{report_date}')
                and ChargeRateType=15000
    '''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()
    df['EndDate'] = report_date
    logger.info(f'[{report_date}] manage_rate: {len(df)}')
    return df


# 获取近3年管理费、管理费率
def get_manage_fee(report_date, engine):
    dt1 = str(int(report_date[:4]) - 1) + '-12-31'
    dt2 = str(int(report_date[:4]) - 2) + '-12-31'
    # 20240820 每年下半年的多条记录进行汇总  表中ReportPeriod字段只有3一个值（3-期末累计），故条件可以不加
    start = str(int(report_date[:4]) - 3) + '-12-31'
    tn = 'jydb.MF_FundsReference'
    sql = f'''select InnerCode, EndDate, EndingBalance
                  from {tn}
                  where ProjectCode=204010 and EndDate> '{start}' and EndDate <= '{report_date}'
        '''
    # where ProjectCode=204010 and EndDate in ('{report_date}', '{dt1}', '{dt2}')

    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    df = df.drop_duplicates()
    logger.info(f'manage_fee: {len(df)}')

    df['Month'] = df['EndDate'].apply(lambda x: int(x[5:7]))
    df = df[df['Month'] > 6]
    del df['Month']
    df['EndDate'] = df['EndDate'].apply(lambda x: x[:4] + '-12-31')
    logger.info(f'[month>6] manage_fee: {len(df)}')

    df = df.groupby(['InnerCode', 'EndDate']).sum().reset_index()
    logger.info(f'[sum] manage_fee: {len(df)}')

    df_r1 = get_manage_rate(report_date, engine)
    df_r2 = get_manage_rate(dt1, engine)
    df_r3 = get_manage_rate(dt2, engine)
    df_r = pd.concat([df_r1, df_r2, df_r3], ignore_index=True)
    logger.info(f'manage_rate: {len(df_r)}')

    # InnerCode, EndDate, EndingBalance, MinChargeRate
    df = df.join(df_r.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate'])
    return df


# 计算T年平均资产净值
def calc_avg_asset_t(row, df_nav, fee_dict, df_fee, s_etf_linked):
    # df_nav: InnerCode, EndDate, NetAssetsValue
    # df_fee: InnerCode, EndDate, EndingBalance, MinChargeRate
    code = row['InnerCode']
    end_dt = row['EndDate']
    start_dt = str(int(end_dt[:4]) - 1) + '-12-31'

    avg_asset = None
    # 如果是 无子代码且非浮动费率型基金，优先使用 T年管理费/T年管理费率 来计算T年平均规模
    if code in fee_dict[end_dt] and code not in s_etf_linked.tolist():
        df_tmp = df_fee[(df_fee['InnerCode'] == code) & (df_fee['EndDate'] == end_dt)]
        if len(df_tmp) == 0:
            logger.warning(f'code: {code}')
            logger.warning(df_fee[(df_fee['InnerCode'] == code)])
        else:
            avg_asset = df_tmp.iloc[0]['EndingBalance'] / df_tmp.iloc[0]['MinChargeRate']

    if pd.isna(avg_asset) or avg_asset == 0:
        df_tmp = df_nav[(df_nav['InnerCode'] == code) & (df_nav['EndDate'] >= start_dt) & (df_nav['EndDate'] <= end_dt)]
        avg_asset = df_tmp['NetAssetsValue'].mean()
    return avg_asset


# 三年加权平均净值利润率=Π（1+WR*weight）-1
def calc_profit_rate(df):
    # df: EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    df_tmp = df[['WANVProfitRate', 'AVG_Asset']]
    df_tmp['Weight'] = df_tmp['AVG_Asset'] / df_tmp['AVG_Asset'].mean()
    df_tmp['R'] = df_tmp['WANVProfitRate'] * df_tmp['Weight'] + 1
    r = df_tmp['R'].prod() - 1
    return r


def get_fee(report_date, report_date_1, report_date_2, engine):
    # 获取对应年度的 无子代码且非浮动利率的基金
    s1 = get_not_floating(report_date, engine)
    s1 = s1[s1.isin(get_no_subcode(report_date, engine))].tolist()
    logger.info(f's1: {len(s1)}')

    s2 = get_not_floating(report_date_1, engine)
    s2 = s2[s2.isin(get_no_subcode(report_date_1, engine))].tolist()
    logger.info(f's2: {len(s2)}')

    s3 = get_not_floating(report_date_2, engine)
    s3 = s3[s3.isin(get_no_subcode(report_date_2, engine))].tolist()
    logger.info(f's3: {len(s3)}')

    fee_dict = {report_date: s1, report_date_1: s2, report_date_2: s3}

    # 获取管理费、管理费率
    df_fee = get_manage_fee(report_date, engine)
    return fee_dict, df_fee


# 发生转型的基金（此处转型指的是年报中有两条分开的数据，而非上证分类转型）
def get_change_report(engine, start_date, report_date):
    sql = f'''
        select DISTINCT A.InnerCode from 
        (select * from jydb.{MF_MainFinancialIndex} 
         where BulletinType=5 and EndDate>='{start_date}' and EndDate<='{report_date}') A
        JOIN (select * from jydb.{MF_MainFinancialIndex} 
              where BulletinType=5 and EndDate>='{start_date}' and EndDate<='{report_date}') B 
        ON A.TransCode=B.TransCode
        WHERE A.InfoPublDate=B.InfoPublDate AND DATEDIFF(A.EndDate,B.EndDate)>0 AND DATEDIFF(A.EndDate,B.EndDate)<365            
    '''
    df = pd.read_sql(sql, engine)
    # logger.info(f'df_change_report: {len(df)}')
    return df


def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {SHZQ_InvestorReturn_Rank} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(SHZQ_InvestorReturn_Rank, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def read_data(report_date):
    engine = DbUtil.get_engine('jywinnet')

    report_date_1 = str(int(report_date[:4]) - 1) + '-12-31'
    report_date_2 = str(int(report_date[:4]) - 2) + '-12-31'
    # 设立或转型后运作满36+6个月
    start_date = str(int(report_date[:4]) - 3) + '-07-01'

    logger.info(f'report_date_1: {report_date_1}')
    logger.info(f'report_date_2: {report_date_2}')
    logger.info(f'start_date: {start_date}')

    # 20250626 小于等于 -> 小于
    # 成立日期满足 小于等于统计区间起始日期
    sql = f'''select a.InnerCode, a.SecuCode, a.Type, a.MainCode, a.EstablishmentDate as EstablishDate, a.ExpireDate,
              b.InvestAdvisorAbbrName  
              from jydb.MF_FundArchives a
              left join jydb.MF_InvestAdvisorOutline b on b.InvestAdvisorCode=a.InvestAdvisorCode 
              where a.EstablishmentDate < '{start_date}' and  (a.ExpireDate is null or a.ExpireDate > '{report_date}')
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    # 基金类型要求
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {MFE_FundTypeChangeII} a 
              left join {MFE_FundTypeII} b on b.FundTypeCode=a.FundType
              left join {MFE_FundTypeII} c on c.FundTypeCode=b.FNodeCode
              left join {MFE_FundTypeII} d on d.FundTypeCode=c.FNodeCode
              where a.StartDate <= '{start_date}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    # 普通股票基金101010、偏股混合基金111010、灵活配置混合基金111020、标准指数股票基金102010、增强指数股票基金102020
    df_target = df_info.join(df_type.set_index('InnerCode'), on='InnerCode')
    logger.info(f'df_target: {len(df_target)}')

    type_lst = ['普通股票基金', '偏股混合基金', '灵活配置混合基金', '标准指数股票基金', '增强指数股票基金']
    # df_target = df_target[(df_target['FundTypeLevel2'] == '指数型股票基金') | (df_target['FundType'].isin(type_lst))]
    df_target = df_target[df_target['FundType'].isin(type_lst)]
    logger.info(f'[filte_type] df_target: {len(df_target)}')

    type_dict = {101010: 1, 111010: 2, 111020: 3, 102010: 4, 102020: 5}
    df_target['BDType'] = df_target['FundTypeCode'].map(type_dict)
    # df_target['BDType'] = df_target['BDType'].fillna(4)

    # 基金经理
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as Manager from {tn_manager} 
              where PostName=1 and AccessionDate <= '{report_date}' and (DimissionDate is null or DimissionDate > '{report_date}')
          '''
    df_manager = pd.read_sql(sql, engine)
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager = df_manager.groupby('InnerCode').apply(lambda x: ','.join(x['Manager']))
    df_manager.name = 'Manager'
    df_manager = df_manager.to_frame()
    logger.info(f'[str_join] df_manager: {len(df_manager)}')

    df_target = df_target.join(df_manager, on='InnerCode')

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')

    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    s_etf_linked = df_info[df_info['Type'] == 8]['InnerCode']
    logger.info(f's_etf_linked: {len(s_etf_linked)}')
    del df_target['Type']

    # BulletinType=5 年度报告 ------------------------------------------------------
    # 20240820 对同年度中多条记录进行汇总
    start_tmp = str(int(report_date[:4]) - 3) + '-12-31'
    sql = f'''select InnerCode, CONCAT(left(EndDate, 4), '-12-31') as EndDate, WANVProfitRate, TotalProfit
              from jydb.{MF_MainFinancialIndex} 
              where EndDate > '{start_tmp}' and EndDate <= '{report_date}' and BulletinType=5
    '''
    # where EndDate in ('{report_date}', '{report_date_1}', '{report_date_2}') and BulletinType=5

    df = pd.read_sql(sql, engine)
    # df['EndDate'] = df['EndDate'].astype(str).str[:10]
    df = df[df['InnerCode'].isin(df_target['InnerCode'])]
    df = df.groupby(['InnerCode', 'EndDate']).sum().reset_index()
    logger.info(f'df: {len(df)}')

    # 获取规模数据
    df_nav = get_asset(report_date, df_target, engine)
    logger.info(f'df_nav: {len(df_nav)}')
    df_nav = df_nav[df_nav['InnerCode'].isin(df_target['InnerCode'])]
    logger.info(f'[target] df_nav: {len(df_nav)}')

    fee_dict, df_fee = get_fee(report_date, report_date_1, report_date_2, engine)
    logger.info(f'df_fee: {len(df_fee)}')

    # 首先计算T年平均资产净值
    # df: InnerCode, EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    df['AVG_Asset'] = df.apply(calc_avg_asset_t, args=(df_nav, fee_dict, df_fee, s_etf_linked), axis=1)
    s_asset = filter_asset(df, df_nav)  # 满足规模条件的基金
    df_target = df_target[df_target['InnerCode'].isin(s_asset)]
    logger.info(f'[asset] df_target: {len(df_target)}')

    # 20240816 新需求无此条件限制
    # # 20231207 剔除区间内基金发生转型的基金（此处转型指的是年报中有两条分开的数据，而非上证分类转型）
    # df_change_report = get_change_report(engine, start_date, report_date)
    # logger.info(f'df_change_report: {len(df_change_report)}')
    # df_target = df_target[~df_target['InnerCode'].isin(df_change_report['InnerCode'])]
    # logger.info(f'[del_change] df_target: {len(df_target)}')

    # 季度末基金份额存在为0的基金，不参与排名
    df_shares = get_shares(report_date, engine, start_date)  # 季度末基金份额
    df_tmp = df_shares[df_shares['EndShares'] == 0]
    s_zero = df_tmp['InnerCode'].drop_duplicates().tolist()
    logger.info(f'zero_shares_fund: {len(s_zero)}')

    # 存在暂停运作的基金，不参与排名
    df_change = get_abnormal(report_date, engine)  # 暂停运作

    # 设置字段 AbnormalNotes
    df_target = set_abnormal(df_target, df_change, s_zero)
    logger.info(f'set_abnormal done')

    s_main = get_main_fund(engine)

    # 增加字段：基金利润 TotalProfit ------------------------------
    df_profit = df.groupby('InnerCode')['TotalProfit'].sum().reset_index()

    # 20240815 基金利润合并值：合并多代码为主代码
    # 20240821 需求确认：为了与该表中另一个指标（加权平均利润率）保持一致，基金利润不合并
    # _, main_map_inverse = get_main_mapping(s_main, engine)
    # df_profit_main = df_profit.copy()
    # df_profit_main = df_profit_main.replace({'InnerCode': main_map_inverse})
    # df_profit_main = df_profit_main.groupby('InnerCode')['TotalProfit'].sum().reset_index()
    # logger.info(f'df_profit_main: {len(df_profit_main)}')
    # df_profit = df_profit_main[df_profit_main['InnerCode'].isin(s_main)]\
    #     .append(df_profit[~df_profit['InnerCode'].isin(s_main)])

    logger.info(f'df_profit: {len(df_profit)}')
    df_target = df_target.join(df_profit.set_index('InnerCode'), on='InnerCode')

    # 增加字段：加权平均净值利润率 ---------------------------------
    s_profit_rate = df.groupby('InnerCode').apply(calc_profit_rate)
    s_profit_rate.name = 'WANVProfitRate'
    df_profit_rate = s_profit_rate.to_frame()
    df_target = df_target.join(df_profit_rate, on='InnerCode')

    # df_rank ---------------------------------------------
    df_rank = df_target[~df_target['InnerCode'].isin(s_zero)]
    logger.info(f'[del_zero_shares] df_rank: {len(df_rank)}')

    # 20240815 仅主代码参与排名
    df_rank = df_rank[df_rank['InnerCode'].isin(s_main)]
    logger.info(f'[maincode] df_rank: {len(df_rank)}')

    s_tmp = get_suspend(df_change, start_date)
    logger.info(f'suspend_fund: {len(s_tmp)}')
    df_rank = df_rank[~df_rank['InnerCode'].isin(s_tmp)]
    logger.info(f'[del_suspend] df_rank: {len(df_rank)}')
    # logger.info(df_rank.head())

    # 增加字段：WANVProfitRateScore TotalProfitScore
    df_rank['WANVProfitRateScore'] = df_rank.groupby('BDType')['WANVProfitRate'].rank(ascending=False)
    df_rank['TotalProfitScore'] = df_rank.groupby('BDType')['TotalProfit'].rank(ascending=False)

    # 增加字段：CompositeScore CompositeRank
    df_rank['CompositeScore'] = df_rank['WANVProfitRateScore']*0.5 + df_rank['TotalProfitScore']*0.5
    s = df_rank.groupby('BDType')['CompositeScore'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()
    df_rank = df_rank.join(df_cnt, on='BDType')

    df_rank['CompositeRank'] = df_rank.groupby('BDType')['CompositeScore'].rank(method='min')
    df_rank['RankPercent'] = df_rank.apply(lambda x: round(int(x['CompositeRank']) / int(x['cnt']), 4), axis=1)
    df_rank['CompositeRank'] = df_rank.apply(lambda x: str(int(x['CompositeRank'])) + '/' + str(int(x['cnt'])), axis=1)

    df_rank['CompositeRank'] = df_rank['CompositeRank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
    df_rank['RankPercent'] = np.where(pd.isna(df_rank['CompositeRank']), None, df_rank['RankPercent'])

    rank_field = ['InnerCode', 'WANVProfitRateScore', 'TotalProfitScore', 'CompositeScore', 'CompositeRank', 'RankPercent']
    df_target = df_target.join(df_rank[rank_field].set_index('InnerCode'), on='InnerCode')

    df_target['EndDate'] = report_date
    df_target['Period'] = 1  # 近3年
    logger.info(f'df_target: {len(df_target)}')
    # logger.info(df_target.head())
    # pdb.set_trace()

    return df_target


# 获取主代码基金
def get_main_fund(engine):
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from {tn_fund} 
    '''
    df_fund = pd.read_sql(sql, engine)
    df_fund = df_fund.drop_duplicates()
    logger.info(f'df_fund: {len(df_fund)}')

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund[df_fund['SecuCode'] == df_fund['MainCode']]
    logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund[~df_fund['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund: {len(s)}')
    return s


def get_main_mapping(s_main, engine):
    main_lst = s_main.tolist()

    sql = f'''select InnerCode, MainCode from jydb.MF_FundArchives'''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()

    df_tmp = df.groupby('MainCode')['InnerCode'].apply(lambda x: x.tolist()).reset_index()
    df_tmp['Main'] = df_tmp['InnerCode'].apply(lambda x: [i for i in x if i in main_lst])
    df_tmp['MainCnt'] = df_tmp['Main'].apply(lambda x: len(x))
    max_main_cnt = df_tmp["MainCnt"].max()
    logger.info(f'main_cnt max should be 1: {max_main_cnt}')
    if max_main_cnt > 1:
        logger.info(df_tmp[df_tmp['MainCnt'] > 1].sample(2))

    main_map = {}          # 主代码：[非主代码]
    main_map_inverse = {}  # 非主代码： 主代码

    def get_map(s):
        m = s['Main']
        a = s['InnerCode']
        if len(m) > 0:
            a.pop(a.index(m[0]))
            main_map[m[0]] = a
            for i in a:
                main_map_inverse[i] = m[0]

    df_tmp.apply(get_map, axis=1)

    logger.info(f'main_map: {len(main_map)}')
    logger.info(f'main_map_inverse: {len(main_map_inverse)}')

    return main_map, main_map_inverse


# 统计区间内存在暂停运作的基金
def get_suspend(df_change, firstday):
    df_tmp1 = df_change[(df_change['ChangeType'] == 71) & (df_change['ChangeDate'] >= firstday)]

    df_change_sub = df_change[df_change['ChangeDate'] < firstday]
    if len(df_change_sub) > 0:
        df_tmp = df_change_sub.groupby('InnerCode')['ChangeDate'].max().reset_index()
        df_change_sub = df_tmp.join(df_change_sub.set_index(['InnerCode', 'ChangeDate']),
                                    on=['InnerCode', 'ChangeDate'])
        df_tmp2 = df_change_sub[df_change_sub['ChangeType'] == 71]

        s_tmp = df_tmp1['InnerCode'].append(df_tmp2['InnerCode']).drop_duplicates()
    else:
        s_tmp = df_tmp1['InnerCode'].drop_duplicates()

    return s_tmp


# 季度末基金份额
def get_shares(end_date, engine, start_date=None):
    if start_date:
        sql = f'''select distinct InnerCode, EndDate, EndShares
                  from jydb.{MF_SharesChange}
                  where EndDate between '{start_date}' and '{end_date}' and StatPeriod=3
        '''
    else:
        sql = f'''select distinct InnerCode, EndDate, EndShares
                  from jydb.{MF_SharesChange}
                  where EndDate <= '{end_date}' and StatPeriod=3
        '''
    df_shares = pd.read_sql(sql, engine)
    df_shares = df_shares.drop_duplicates()
    df_shares['EndDate'] = df_shares['EndDate'].astype(str).str[:10]
    logger.info(f'df_shares: {len(df_shares)}')

    return df_shares


# 获取暂停运作
def get_abnormal(end_date, engine):
    # 基金暂停运作信息 71-暂停基金运作 72-恢复基金运作
    table_name = 'jydb.MF_ListStatus'
    sql = f'''select InnerCode, ChangeDate, ChangeType
              from {table_name}
              where ChangeType in (71,72) and ChangeDate <= '{end_date}'
    '''
    df_change = pd.read_sql(sql, engine)
    df_change['ChangeDate'] = df_change['ChangeDate'].astype(str).str[:10]
    logger.info(f'df_change: {len(df_change)}')

    return df_change


# 增加字段：异常说明 例如：xx日至xx日暂停运作
def set_abnormal(df_target, df_change, s_zero):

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

    if df_change.empty:
        df_target['AbnormalNotes'] = None
    else:
        df_change = df_change.groupby('InnerCode').apply(process_change)
        df_change.name = 'AbnormalNotes'
        df_change = df_change.to_frame()

        df_target = df_target.join(df_change, on='InnerCode')

    df_target = set_abnormal_shares(df_target, s_zero)

    return df_target


def set_abnormal_shares(df_target, s_zero):
    def process_shares(x):
        notes = '疑似存在季度末基金份额为0'
        if pd.isna(x['AbnormalNotes']):
            if x['InnerCode'] in s_zero:
                return notes
            else:
                return None
        else:
            if x['InnerCode'] in s_zero:
                return x['AbnormalNotes'] + ';' + notes
            else:
                return x['AbnormalNotes']

    df_target['AbnormalNotes'] = df_target.apply(lambda x: process_shares(x), axis=1)
    return df_target


def shzq_investor_return_rank():
    logger.info(f'start shzq_investor_return_rank ---------------------')

    flag, run_day, report_date = check_date()
    # flag, run_day, report_date = True, '2024-04-04', '2023-12-31'  # debug
    logger.info(f'flag: {flag}  report_date: {report_date} run_day: {run_day}')

    if flag:
        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())
    logger.info(f'shzq_investor_return_rank finish')


if __name__ == '__main__':
    shzq_investor_return_rank()
