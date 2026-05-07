#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil

# 20240718 sp10 单一指标排名-基金加权平均利润率 [原 SHZQ_CLS_BD_WANVProfitRate]
# 20250716 若基金类型变更表中有多条记录，但是类型不变的也算发生过变更（无需改动）

# 更新频率： 年度更新，03-31之后的第2个工作日更新上一年12-31的数据
# 范围：
# 1 普通股票基金、偏股混合基金、灵活配置基金与指数投资股票基金
# 2 最近1年平均资产净值不小于2亿元且最近1个报告期期末资产净值不小于2亿元

# 排名规则： 仅对主代码排名； 基于三级分类进行排名；
# 不参与排名情况：
# 1 统计区间前6个月-区间结束，存在暂停运作
# 2 统计区间前6个月-区间结束，任一季度末份额为0

SHZQ_WANVProfitRate_Rank = 'SHZQ_WANVProfitRate_Rank'
year_cnt = 25  # 历史自然年度取近25年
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
        sql = f'''select count(*) as cnt from {SHZQ_WANVProfitRate_Rank} where EndDate='{report_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


# 20230628 获取主代码基金
def get_main_fund(df_target):
    df_fund_target = df_target.rename(columns={'EstablishDate': 'EstablishmentDate'})
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode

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


def read_data(report_date):
    start_date_6m = str(int(report_date[:4]) - 1) + '-07-01'  # 统计区间为自然年度，故统计前6个月的起始日期为上一个自然年的7月1日
    logger.info(f'start_date_6m: {start_date_6m}')

    engine = DbUtil.get_engine('jywinnet')

    # BulletinType 5-年度报告，6-中期报告
    sql = f'''select InnerCode, EndDate, WANVProfitRate
              from jydb.{MF_MainFinancialIndex} 
              where EndDate = '{report_date}' and BulletinType=5 and WANVProfitRate is not null
    '''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    logger.info(f'df: {len(df)}')
    if df.empty:
        return pd.DataFrame()

    # 合并基础信息
    tn_fund = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate as EstablishDate, a.ExpireDate,
                b.InvestAdvisorAbbrName  
              from {tn_fund} a
              left join {tn_advisor} b on b.InvestAdvisorCode=a.InvestAdvisorCode 
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    # 20231101 基金经理 取数逻辑修改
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

    # df: InnerCode,SecuCode,MainCode,EstablishDate,ExpireDate,InvestAdvisorAbbrName,Manager,EndDate,WANVProfitRate
    df_info = df_info.join(df_manager, on='InnerCode')
    df = df.join(df_info.set_index('InnerCode'), on='InnerCode')

    # 成立日期要求
    df = df[pd.isna(df['ExpireDate']) | (df['ExpireDate'] > report_date)]
    df_target = df[df['EstablishDate'] < start_date_6m]
    logger.info(f'df_target: {len(df_target)}')

    # 基金类型要求
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {MFE_FundTypeChangeII} a 
              left join {MFE_FundTypeII} b on b.FundTypeCode=a.FundType
              left join {MFE_FundTypeII} c on c.FundTypeCode=b.FNodeCode
              left join {MFE_FundTypeII} d on d.FundTypeCode=c.FNodeCode
              where a.StartDate <= '{start_date_6m}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    # 普通股票基金101010、偏股混合基金111010、灵活配置混合基金111020与指数投资股票基金1020
    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')
    type_lst = ['普通股票基金', '偏股混合基金', '灵活配置混合基金']
    df_target = df_target[(df_target['FundTypeLevel2'] == '指数投资股票基金') | (df_target['FundType'].isin(type_lst))]
    logger.info(f'[filte_type] df_target: {len(df_target)}')

    # 20230703 仅取主代码
    df_tmp = df_target[['InnerCode', 'SecuCode', 'MainCode', 'EstablishDate']].drop_duplicates()
    s_main = get_main_fund(df_tmp)
    df_target = df_target[df_target['InnerCode'].isin(s_main)]
    logger.info(f'[main_code] df_target: {len(df_target)}')

    df_target = df_target[pd.isna(df_target['ExpireDate']) | (df_target['ExpireDate'] > report_date)]
    logger.info(f'[del_expire] df_target: {len(df_target)}')
    if df_target.empty:
        return pd.DataFrame()

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')

    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 年平均规模数据-5个季度的平均规模不小于2亿，且最近1个报告期期末资产净值不小于2亿元
    report_date_start = str(int(report_date[:4]) - 1) + '-12-31'
    sql = f'''select InnerCode, EndDate, NetAssetsValue
              from jydb.{MF_MainFinancialIndexQ} 
              where EndDate >= '{report_date_start}' and EndDate <= '{report_date}' 
                and InfoSource in (17,61,23,63) and NetAssetsValue is not null
        '''
    df_nav = pd.read_sql(sql, engine)
    df_nav = df_nav.drop_duplicates()
    df_nav['EndDate'] = df_nav['EndDate'].astype(str).str[:10]
    logger.info(f'df_nav: {len(df_nav)}')
    if df_nav.empty:
        return pd.DataFrame()

    s_asset = process_asset(df_nav, report_date)
    df_target = df_target[df_target['InnerCode'].isin(s_asset)]
    logger.info(f'df_target: {len(df_target)}')
    if df_target.empty:
        return pd.DataFrame()

    # 季度末基金份额存在为0的基金，不参与排名
    df_shares = get_shares(report_date, engine, start_date_6m)  # 季度末基金份额
    df_tmp = df_shares[df_shares['EndShares'] == 0]
    s_zero = df_tmp['InnerCode'].drop_duplicates().tolist()
    logger.info(f'zero_shares_fund: {len(s_zero)}')

    df_rank = df_target[~df_target['InnerCode'].isin(s_zero)]
    logger.info(f'[del_zero_shares] df_rank: {len(df_rank)}')

    # 存在暂停运作的基金，不参与排名
    df_change = get_abnormal(report_date, engine)  # 暂停运作

    # 设置字段 AbnormalNotes
    df_target = set_abnormal(df_target, df_change, s_zero)
    logger.info(f'set_abnormal done')

    s_tmp = get_suspend(df_change, start_date_6m)
    logger.info(f'suspend_fund: {len(s_tmp)}')
    df_rank = df_rank[~df_rank['InnerCode'].isin(s_tmp)]
    logger.info(f'[del_suspend] df_rank: {len(df_rank)}')

    df_rank['rank'] = df_rank.groupby('FundTypeCode')['WANVProfitRate'].rank(ascending=False, method='min')
    s = df_rank.groupby('FundTypeCode')['WANVProfitRate'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()
    df_rank = df_rank.join(df_cnt, on='FundTypeCode')
    df_rank['Rank'] = df_rank.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    df_rank['RankPercent'] = df_rank.apply(lambda x: round(int(x['rank']) / int(x['cnt']), 4), axis=1)
    # df_rank = df_rank.drop(['rank', 'cnt'], axis=1)
    df_rank['Rank'] = df_rank['Rank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
    df_rank['RankPercent'] = np.where(pd.isna(df_rank['Rank']), None, df_rank['RankPercent'])

    df_target = df_target.join(df_rank[['InnerCode', 'Rank', 'RankPercent']].set_index('InnerCode'), on='InnerCode')

    logger.info(f'df_target: {len(df_target)}')
    logger.info(df_target.head())

    return df_target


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


def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {SHZQ_WANVProfitRate_Rank} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(SHZQ_WANVProfitRate_Rank, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def shzq_wanvprofitrate_rank_his():
    logger.info(f'start shzq_wanvprofitrate_rank_his ----------------')

    start_year = 2022
    for i in range(year_cnt):
        report_date = str(start_year - i) + '-12-31'
        logger.info(f'report_date: {report_date} --------------')

        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())
    logger.info(f'shzq_wanvprofitrate_rank_his finish')


def shzq_wanvprofitrate_rank():
    logger.info(f'start shzq_wanvprofitrate_rank ----------------')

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
    logger.info(f'shzq_wanvprofitrate_rank finish')


if __name__ == '__main__':
    # shzq_wanvprofitrate_rank_his()
    shzq_wanvprofitrate_rank()
