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


# 20240709 sp10 单一指标排名-基金利润
# 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
# 20250716 若基金类型变更表中有多条记录，但是类型不变的也算发生过变更（无需改动）

# 更新频率：季度更新，季度结束后的第17个工作日更新 定时任务crontab： 0 23 * 1,2,4,5,7,8,10,11 *
# 基金范围：
# 0 统计区间开始日期之前6个月前已完成设立或转型，统计区间结束日期基金未终止
# 1 区间内基金类型未发生过变更：类型起始日期 <= 统计区间前6个月的起始日期
# 2 剔除成立不满5年的养老目标日期FOF和养老目标风险FOF、货币市场基金、其他基金、其他QDII基金

# 排名规则： 仅对主代码排名； 基于三级分类进行排名；
# 不参与排名情况：
# 1 统计区间前6个月-区间结束，存在暂停运作
# 2 统计区间前6个月-区间结束，任一季度末份额为0

SHZQ_Profit_Rank = 'SHZQ_Profit_Rank'
SHZQ_Profit_Rank_BasicInfo = 'SHZQ_Profit_Rank_BasicInfo'
year_cnt = 50  # 最大取近50年

MFE_FundTypeII = 'MFE_FundTypeII'
MFE_FundTypeChangeII = 'MFE_FundTypeChangeII'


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
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month <= 3:
        report_date = str(year-1) + '-12-31'
    elif month <= 6:
        report_date = str(year) + '-03-31'
    elif month <= 9:
        report_date = str(year) + '-06-30'
    else:
        report_date = str(year) + '-09-30'

    # 运行日期要求：季度结束后的第17个工作日
    date_target = get_trading_day_nth(report_date, 17)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        engine = DbUtil.get_engine('jywinnet')
        # 当期数据为空的情况
        sql = f'''select count(*) as cnt from {SHZQ_Profit_Rank} where EndDate='{report_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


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


# 获取最近N个报告期日期
def get_lastest_report_date(end_date, n):
    result = [end_date]
    report_dict = {'-03-31': '-12-31', '-06-30': '-03-31', '-09-30': '-06-30', '-12-31': '-09-30'}
    for i in range(n-1):
        last_date = result[-1]
        end_year = int(last_date[:4])
        end_m_d = last_date[4:]
        if end_m_d == '-03-31':
            end_year = end_year-1
        result.append(str(end_year) + report_dict.get(end_m_d))

    return result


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
def set_abnormal(df_target, df_change, df_shares, firstday_dict):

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

    df_target = set_abnormal_shares(df_target, df_shares, firstday_dict)

    return df_target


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


def combine_notes(s):
    n = s['Notes']
    nvan = s['AbnormalNotes']
    if pd.isna(n):
        return nvan
    elif pd.isna(nvan):
        return n
    else:
        return nvan + ';' + n


def read_data(report_date, firstday_dict, firstday_dict_6m, his_flag=False):
    engine = DbUtil.get_engine('jywinnet')

    # 成立大于1.5年且未终止的基金
    table_name = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate, a.ExpireDate, b.InvestAdvisorAbbrName
              from {table_name} a
              left join {tn_advisor} b on b.InvestAdvisorCode = a.InvestAdvisorCode
              where a.EstablishmentDate < '{firstday_dict_6m.get(1)}' and (a.ExpireDate is null or a.ExpireDate > '{report_date}')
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
              where a.StartDate <= '{firstday_dict_6m.get(1)}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')

    # 剔除不满足条件的基金类型
    df_target = df_target[~df_target['FundTypeLevel1'].isin(['货币市场基金', '其他基金'])]
    df_target = df_target[~df_target['FundTypeLevel2'].isin(['其他QDII基金'])]
    df_target = df_target[~(df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF']) &
                            (df_target['EstablishmentDate'] > firstday_dict.get(5)))]
    logger.info(f'[del_type] df_target: {len(df_target)}')
    if df_target.empty:
        return [pd.DataFrame()] * 5

    # 基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')
    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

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

    s_main = get_main_fund(engine)

    # 增加字段： 是否参与排名份额
    df_target['IfRank'] = np.where(df_target['InnerCode'].isin(s_main), 1, 0)

    # 暂停运作
    df_change = get_abnormal(report_date, engine)

    # 季度末基金份额
    df_shares = get_shares(report_date, engine)

    # 设置字段 AbnormalNotes
    df_target = set_abnormal(df_target, df_change, df_shares, firstday_dict)
    logger.info(f'set_abnormal done')

    df_target = df_target.rename(columns={'EstablishmentDate': 'EstablishDate'})
    df_target['EndDate'] = report_date
    df_target = df_target.replace({'ExpireDate': {'NaT': None}})
    logger.info(f'df_target: {len(df_target)}')

    # 基金利润 ---------------------------------------------------
    table_name = 'jydb.MF_MainFinancialIndexQ'
    if his_flag:
        sql = f'''select InnerCode, EndDate, TotalProfit
                  from {table_name} 
                  where EndDate between '{firstday_dict.get(1)}' and '{report_date}' and InfoSource in (17,61,23,63) 
                    and TotalProfit is not null
        '''
    else:
        sql = f'''select InnerCode, EndDate, TotalProfit
                  from {table_name} 
                  where EndDate <= '{report_date}' and InfoSource in (17,61,23,63) and TotalProfit is not null
        '''
    df_all = pd.read_sql(sql, engine)
    df_all['EndDate'] = df_all['EndDate'].astype(str).str[:10]
    logger.info(f'df_all: {len(df_all)}')

    # 20240723 合并子代码利润，无需考虑子代码的成立日期是否满足要求
    # 基金利润合并值：合并多代码为主代码
    _, main_map_inverse = get_main_mapping(s_main, engine)
    df_all = df_all.replace({'InnerCode': main_map_inverse})

    df_all = df_all[df_all['InnerCode'].isin(df_target['InnerCode'])]
    logger.info(f'[target] df_all: {len(df_all)}')

    df_all = df_all.groupby(['InnerCode', 'EndDate'])['TotalProfit'].sum().reset_index()
    logger.info(f'[main] df_all: {len(df_all)}')
    if df_all.empty:
        return [pd.DataFrame()] * 5

    # 20231027：仅保留“主代码成立大于6个月，且有披露近2个季度基金利润数据的基金”
    date_top2 = get_lastest_report_date(report_date, 2)
    logger.info(f'date_top2: {date_top2}')

    df_tmp = df_all[df_all['EndDate'].isin(date_top2)].groupby('InnerCode')['EndDate'].count()
    # logger.info(set(df_all["InnerCode"].drop_duplicates()) - set(df_tmp.index.values))
    df_tmp = df_tmp[df_tmp == 2]
    logger.info(f'fund_cnt: {len(df_tmp)}')

    df_profit = df_all[df_all['InnerCode'].isin(df_tmp.index.values)]
    logger.info(f'[has_top2] df_profit: {len(df_profit)}')

    return df_target, df_profit, s_main, df_change, df_shares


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


def write_db(df, df_rank):
    rank_cnt = len(df_rank)
    logger.info(f'rank_cnt: {rank_cnt} basic_cnt: {len(df)}')
    if rank_cnt > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        end_date = df.iloc[0]['EndDate']

        with engine.connect() as conn:
            sql_del = f'''delete from {SHZQ_Profit_Rank_BasicInfo} where EndDate='{end_date}' '''
            conn.execute(sql_del)
            sql_del = f'''delete from {SHZQ_Profit_Rank} where EndDate='{end_date}' '''
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(SHZQ_Profit_Rank_BasicInfo, engine, if_exists='append', index=False)
        df_rank.to_sql(SHZQ_Profit_Rank, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'df_profit_rank: no new_data')


# 计算利润排名
def calc_profit_rank(df_target, df_profit, s_main, df_change, df_shares, firstday_dict, firstday_dict_6m):

    df_lst = []
    for key, firstday in firstday_dict.items():
        logger.info(f'period={key} ---------------------')
        firstday_6m = firstday_dict_6m.get(key)
        logger.info(f'firstday: {firstday}  firstday_6m: {firstday_6m}')

        # 满足区间要求的基金
        s_code = df_target[(df_target['EstablishDate'] < firstday_6m) &
                           (df_target['StartDate'] <= firstday_6m)]['InnerCode']
        logger.info(f's_code: {len(s_code)}')
        if s_code.empty:
            logger.info(f'no_fund')
            break

        # InnerCode, EndDate, TotalProfit
        df_period = df_profit[(df_profit['EndDate'] >= firstday) & (df_profit['InnerCode'].isin(s_code))]
        logger.info(f'df_period: {len(df_period)}')
        if df_period.empty:
            continue

        df_period = df_period.groupby('InnerCode')['TotalProfit'].sum().reset_index()
        df_period = df_period.rename(columns={'TotalProfit': 'IndicatorValue'})
        logger.info(f'[sum] df_period: {len(df_period)}')

        # InnerCode, SecuCode, IndicatorValue, FundTypeCode
        df_rank = df_period.join(df_target[['InnerCode', 'SecuCode', 'FundTypeCode']].set_index('InnerCode'), on='InnerCode')

        # 计算排名 ----------------------------------
        # 仅主代码参与排名
        df_rank = df_rank[df_rank['InnerCode'].isin(s_main)]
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

        if df_rank.empty:
            continue

        # 添加排名字段
        df_rank['rank'] = df_rank.groupby('FundTypeCode')['IndicatorValue'].rank(ascending=False, method='min')
        s = df_rank.groupby('FundTypeCode')['IndicatorValue'].count()
        s.name = 'cnt'
        df_cnt = s.to_frame()

        df_rank = df_rank.join(df_cnt, on='FundTypeCode')
        logger.info(df_rank.head(2))

        df_rank['Rank'] = df_rank.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
        df_rank['RankPercent'] = df_rank.apply(lambda x: round(int(x['rank']) / int(x['cnt']), 4), axis=1)
        # 对参与排名的样本小于10的类型，不进行排名
        df_rank['Rank'] = df_rank['Rank'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
        df_rank['RankPercent'] = np.where(pd.isna(df_rank['Rank']), None, df_rank['RankPercent'])
        df_rank['Period'] = key
        df_rank = df_rank[['InnerCode', 'SecuCode', 'Period', 'IndicatorValue', 'Rank', 'RankPercent']]
        df_lst.append(df_rank)

    if len(df_lst) > 0:
        df_profit_rank = pd.concat(df_lst, ignore_index=True)
    else:
        df_profit_rank = pd.DataFrame()
    return df_profit_rank


def shzq_profit_rank():
    logger.info(f'start shzq_profit_rank ----------------------')

    flag, run_day, report_date = check_date()
    # flag, run_day, report_date = True, '2024-07-23', '2024-06-30'  # debug
    # flag, run_day, report_date = True, '2024-07-23', '2024-03-31'  # debug
    logger.info(f'flag: {flag}  run_day: {run_day}  report_date: {report_date}')

    if flag:
        try:
            firstday_dict, firstday_dict_6m = get_firstday_period_dict(report_date)
            logger.info(f'firstday_dict: {len(firstday_dict)} {firstday_dict}')
            logger.info(f'firstday_dict_6m: {len(firstday_dict_6m)} {firstday_dict_6m}')

            # df_profit：InnerCode, EndDate, TotalProfit
            df_target, df_profit, s_main, df_change, df_shares = read_data(report_date, firstday_dict, firstday_dict_6m)
            if df_profit.empty or df_target.empty:
                return

            # 利润及排名
            df_rank = calc_profit_rank(df_target, df_profit, s_main, df_change, df_shares, firstday_dict, firstday_dict_6m)
            df_rank['EndDate'] = report_date
            logger.info(f'df_rank: {len(df_rank)}')
            logger.info(df_rank.head(3))

            df_target = df_target[['EndDate', 'InnerCode', 'SecuCode', 'SecuAbbr', 'MainCode', 'EstablishDate',
                                   'ExpireDate', 'FundTypeLevel1', 'FundTypeLevel2', 'FundType', 'FundTypeCode',
                                   'InvestAdvisorAbbrName', 'Manager', 'IfRank', 'AbnormalNotes'
                                   ]]

            # 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
            df_tmp = df_target[df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF'])]
            df_rank = df_rank[~(df_rank['InnerCode'].isin(df_tmp['InnerCode']) &
                                (df_rank['Period'] < 5)
                               )]
            logger.info(f'df_rank: {len(df_rank)}')

            write_db(df_target, df_rank)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_profit_rank finish')


# 历史数据只计算每年最后一个季度区间为近1年的数据
def shzq_profit_rank_his():
    logger.info(f'start shzq_profit_rank_his ------------------------')

    start_year = 2023
    for i in range(year_cnt-25):
        report_date = str(start_year - i) + '-12-31'
        logger.info(f'report_date: {report_date} --------------')

        try:
            firstday_dict, firstday_dict_6m = get_firstday_period_dict(report_date)
            logger.info(f'firstday_dict: {len(firstday_dict)} {firstday_dict}')
            logger.info(f'firstday_dict_6m: {len(firstday_dict_6m)} {firstday_dict_6m}')

            # df_profit：InnerCode, EndDate, TotalProfit
            df_target, df_profit, s_main, df_change, df_shares = read_data(report_date,
                                                                           firstday_dict, firstday_dict_6m, True)
            if df_profit.empty or df_target.empty:
                continue

            # 利润及排名
            firstday_dict_tmp = {1: firstday_dict.get(1)}
            df_rank = calc_profit_rank(df_target, df_profit, s_main, df_change, df_shares,
                                       firstday_dict_tmp, firstday_dict_6m)
            df_rank['EndDate'] = report_date
            logger.info(f'df_rank: {len(df_rank)}')
            logger.info(df_rank.head(3))

            df_target = df_target[['EndDate', 'InnerCode', 'SecuCode', 'SecuAbbr', 'MainCode', 'EstablishDate',
                                   'ExpireDate', 'FundTypeLevel1', 'FundTypeLevel2', 'FundType', 'FundTypeCode',
                                   'InvestAdvisorAbbrName', 'Manager', 'IfRank', 'AbnormalNotes'
                                   ]]

            # 20250710 二级分类为“养老目标日期FOF”和“养老目标风险FOF”的基金，不生成小于5年区间的指标与排名数据
            df_tmp = df_target[df_target['FundTypeLevel2'].isin(['养老目标日期FOF', '养老目标风险FOF'])]
            df_rank = df_rank[~(df_rank['InnerCode'].isin(df_tmp['InnerCode']) &
                                (df_rank['Period'] < 5)
                                )]
            logger.info(f'df_rank: {len(df_rank)}')

            write_db(df_target, df_rank)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    logger.info(f'shzq_profit_rank_his finish')


if __name__ == '__main__':
    # shzq_profit_rank_his()
    shzq_profit_rank()
