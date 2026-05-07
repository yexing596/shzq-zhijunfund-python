#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback

import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230525 基金榜单-公募基金评价榜-投资性价比
# 20230824 增加字段
# 更新频率： 月度更新，月度结束后的第5个工作日更新
# 定时任务(时间在夏普比率及排名任务之后) crontab： 30 23 5-20 * *
# 范围：成立时长大于1年的基金
# 20231101 基金样本剔除 FOF(15)/货币市场基金(13)/其他基金(17)/其他QDII基金(145010)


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


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    engine = DbUtil.get_engine('jywinnet')

    # 月度截止日期
    month_date = pd.date_range(end=run_day, periods=1, freq='M')
    month_date = str(month_date.tolist()[0])[:10]
    logger.info(f'month_date: {month_date}')

    # 运行日期要求：月度结束后的第5个工作日
    date_target = get_trading_day_nth(month_date, 5, engine)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 20230712 或者第5个工作日后，当期数据为空的情况
        table_name = 'SHZQ_CLS_BD_Performance'
        sql = f'''select count(*) as cnt from {table_name} where EndDate='{month_date}'
            '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, month_date


# 获取近十年区间的开始日期
def get_firstday_period_dict(month_date):
    end = datetime.datetime.strptime(month_date, '%Y-%m-%d')
    end_next = end + datetime.timedelta(days=1)
    year = end_next.year
    month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()
    firstday_dict[10] = str(year - 10) + month_day
    firstday_dict[7] = str(year - 7) + month_day
    firstday_dict[5] = str(year - 5) + month_day
    firstday_dict[3] = str(year - 3) + month_day
    firstday_dict[1] = str(year - 1) + month_day

    month = end_next.month
    if month > 6:
        firstday_dict[0.5] = str(year) + '-0' + str(month - 6) + '-01'
    else:
        firstday_dict[0.5] = str(year - 1) + '-' + str(month + 6) + '-01'
    return firstday_dict


def read_data(end_date):

    engine = DbUtil.get_engine('jywinnet')

    # 成立大于1年的基金
    end_next = datetime.datetime.strptime(end_date, '%Y-%m-%d') + datetime.timedelta(days=1)
    start = str(end_next.year - 1) + end_next.strftime('%Y-%m-%d')[4:]

    tn_fund = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate as EstablishDate, a.ExpireDate,
                b.InvestAdvisorAbbrName 
              from {tn_fund} a
              left join {tn_advisor} b on b.InvestAdvisorCode=a.InvestAdvisorCode
              where a.EstablishmentDate < '{start}' and (a.ExpireDate is null or a.ExpireDate > '{end_date}')
    '''
    df_target = pd.read_sql(sql, engine)
    logger.info(f'df_target: {len(df_target)}')

    # 20231101 基金经理 取数逻辑修改
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as Manager from {tn_manager} 
              where PostName=1 and AccessionDate <= '{end_date}' and (DimissionDate is null or DimissionDate > '{end_date}')
          '''
    df_manager = pd.read_sql(sql, engine)
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager = df_manager.groupby('InnerCode').apply(lambda x: ','.join(x['Manager']))
    df_manager.name = 'Manager'
    df_manager = df_manager.to_frame()
    logger.info(f'[str_join] df_manager: {len(df_manager)}')

    df_target = df_target.join(df_manager, on='InnerCode')

    # 主代码
    s_main = get_main_fund(df_target[['InnerCode', 'SecuCode', 'MainCode', 'EstablishDate']])
    logger.info(f's_main: {len(s_main)}')
    df_target['IfRank'] = np.where(df_target['InnerCode'].isin(s_main), 1, 0)

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')

    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 合并基金类型
    tn_type = 'MFE_FundTypeII'
    tn_type_change = 'MFE_FundTypeChangeII'
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                         c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
                  from {tn_type_change} a
                  left join {tn_type} b on b.FundTypeCode=a.FundType
                  left join {tn_type} c on c.FundTypeCode=b.FNodeCode
                  left join {tn_type} d on d.FundTypeCode=c.FNodeCode
                  where a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}')
        '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')
    df_target = df_target[~df_target['FundTypeLevel1'].isin(['FOF', '货币市场基金', '其他基金'])]  # 剔除
    df_target = df_target[df_target['FundTypeCode'] != 145010]  # 剔除 其他QDII基金
    logger.info(f'[del_type] df_target: {len(df_target)}')

    # 夏普比率数据
    table_name = 'SHZQ_Fund_SharpeRank'
    sql = f'''select InnerCode, Sharpe_6, Sharpe_12, Sharpe_36, Sharpe_60, Sharpe_84, Sharpe_120, 
                Rank_12, Rank_All_12, Rank_36, Rank_All_36,
                Rank_60, Rank_All_60, Rank_84, Rank_All_84, Rank_120, Rank_All_120
              from {table_name} where EndDate='{end_date}'    
    '''
    df_sharpe = pd.read_sql(sql, engine)
    logger.info(f'df_sharpe: {len(df_sharpe)}')

    df_sharpe = df_sharpe.rename(columns={'Sharpe_6': 'Sharpe6M', 'Sharpe_12': 'Sharpe1Y', 'Sharpe_36': 'Sharpe3Y',
                                          'Sharpe_60': 'Sharpe5Y', 'Sharpe_84': 'Sharpe7Y', 'Sharpe_120': 'Sharpe10Y'})
    df_sharpe['Sharpe1YRank'] = df_sharpe.apply(lambda x: None if pd.isna(x['Rank_12']) else str(int(x['Rank_12'])) + '/' + str(int(x['Rank_All_12'])), axis=1)
    df_sharpe['Sharpe3YRank'] = df_sharpe.apply(lambda x: None if pd.isna(x['Rank_36']) else str(int(x['Rank_36'])) + '/' + str(int(x['Rank_All_36'])), axis=1)
    df_sharpe['Sharpe5YRank'] = df_sharpe.apply(
        lambda x: None if pd.isna(x['Rank_60']) else str(int(x['Rank_60'])) + '/' + str(int(x['Rank_All_60'])), axis=1)
    df_sharpe['Sharpe7YRank'] = df_sharpe.apply(
        lambda x: None if pd.isna(x['Rank_84']) else str(int(x['Rank_84'])) + '/' + str(int(x['Rank_All_84'])), axis=1)
    df_sharpe['Sharpe10YRank'] = df_sharpe.apply(
        lambda x: None if pd.isna(x['Rank_120']) else str(int(x['Rank_120'])) + '/' + str(int(x['Rank_All_120'])), axis=1)

    df_sharpe = df_sharpe[['InnerCode', 'Sharpe6M', 'Sharpe1Y', 'Sharpe3Y',  'Sharpe5Y', 'Sharpe7Y', 'Sharpe10Y',
                           'Sharpe1YRank', 'Sharpe3YRank', 'Sharpe5YRank', 'Sharpe7YRank', 'Sharpe10YRank']]

    df_target = df_target.join(df_sharpe.set_index('InnerCode'), on='InnerCode')

    # 收益率数据 20240129 改为 SHZQ_Performance_Rank 取数
    table_name = 'SHZQ_Performance_Rank'
    sql = f'''select distinct SecuCode, Return6M, Return1Y, Return3Y, Return5Y, Return7Y, Return10Y
              from {table_name} 
              where EndDate='{end_date}'    
    '''
    # table_name = 'zhijunfund.fund_index_performance'
    # sql = f'''select distinct SecuCode, interval_return_6, interval_return_12, interval_return_36,
    #             interval_return_60, interval_return_84, interval_return_120
    #           from {table_name}
    #           where end_date='{end_date}'
    #     '''
    df_return = pd.read_sql(sql, engine)
    logger.info(f'df_return: {len(df_return)}')
    # df_return = df_return.rename(columns={'interval_return_6': 'Return6M', 'interval_return_12': 'Return1Y',
    #                                       'interval_return_36': 'Return3Y', 'interval_return_60': 'Return5Y',
    #                                       'interval_return_84': 'Return7Y', 'interval_return_120': 'Return10Y'})
    # df_return['Return6M'] = df_return['Return6M'] / 100
    # df_return['Return1Y'] = df_return['Return1Y'] / 100
    # df_return['Return3Y'] = df_return['Return3Y'] / 100
    # df_return['Return5Y'] = df_return['Return5Y'] / 100
    # df_return['Return7Y'] = df_return['Return7Y'] / 100
    # df_return['Return10Y'] = df_return['Return10Y'] / 100
    df_target = df_target.join(df_return.set_index('SecuCode'), on='SecuCode')

    # 今年以来 ReturnYTD
    tn_return_daily = 'jydb.MF_FundNetValueRe'
    sql = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate, TradingDay
              from {tn_return_daily}
              where TradingDay<='{end_date}' and TradingDay>='{end_date[:4] + "-01-01"}' 
                    and NVRDailyGrowthRate is not null 
        '''
    df_return_daily = pd.read_sql(sql, engine)
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    def compute_ytd(s):
        ytd = 1
        for i in s:
            ytd = ytd * (1 + i)
        ytd = ytd - 1
        return ytd

    df_ytd = df_return_daily.groupby('InnerCode')['DailyGrowthRate'].apply(compute_ytd)
    df_ytd.name = 'ReturnYTD'
    df_ytd = df_ytd.to_frame()
    logger.info(f'df_ytd: {len(df_ytd)}')
    df_target = df_target.join(df_ytd, on='InnerCode')

    # 20230824 增加字段：最新净值日期
    df_nv_end = df_return_daily.groupby('InnerCode')['TradingDay'].max()
    df_nv_end.name = 'NVEndDate'
    df_nv_end = df_nv_end.to_frame()
    logger.info(f'df_nv_end: {len(df_nv_end)}')
    df_target = df_target.join(df_nv_end, on='InnerCode')

    # 20230824 增加字段：净值异常说明 例如：xx日至xx日暂停运作，xx日该基金净值异常
    table_name = 'jydb.MF_ListStatus'  # 基金暂停运作信息 71-暂停基金运作 72-恢复基金运作
    sql = f'''select InnerCode, ChangeDate, ChangeType
              from {table_name}
              where ChangeType in (71,72) and ChangeDate <= '{end_date}'
    '''
    df_change = pd.read_sql(sql, engine)
    df_change['ChangeDate'] = df_change['ChangeDate'].astype(str).str[:10]
    logger.info(f'df_change: {len(df_change)}')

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
            start = s_71.iloc[len(s_71)-1]
            str_lst.append(f'{start}至今暂停运作')

        return ','.join(str_lst)

    df_change = df_change.groupby('InnerCode').apply(process_change)
    df_change.name = 'NVAbnormalNotes'
    df_change = df_change.to_frame()
    df_target = df_target.join(df_change, on='InnerCode')

    # 基金净值异常数据
    table_name = 'SHZQ_FundNavAbnormal'
    sql = f'''select InnerCode, max(TradingDay) as TradingDay
                  from {table_name}
                  where IfEffected=1 and TradingDay <= '{end_date}'
                  group by InnerCode
    '''
    df_abnormal = pd.read_sql(sql, engine)
    df_abnormal['TradingDay'] = df_abnormal['TradingDay'].astype(str).str[:10]
    logger.info(f'df_abnormal: {len(df_abnormal)}')

    firstday_period_dict = get_firstday_period_dict(end_date)
    logger.info(f'firstday_period_dict: {firstday_period_dict}')

    def process_abnormal(x):
        ret = None
        for i in [1, 3, 5, 7, 10]:
            if x > firstday_period_dict.get(i):
                ret = f'近{i}年疑似存在净值异常'
                break
        return ret

    df_abnormal['Notes'] = df_abnormal['TradingDay'].apply(process_abnormal)
    df_target = df_target.join(df_abnormal[['InnerCode', 'Notes']].set_index('InnerCode'), on='InnerCode')

    def combine_notes(s):
        n = s['Notes']
        nvan = s['NVAbnormalNotes']
        if pd.isna(n):
            return nvan
        elif pd.isna(nvan):
            return n
        else:
            return nvan + ';' + n

    df_target['NVAbnormalNotes'] = df_target.apply(combine_notes, axis=1)
    del df_target['Notes']

    # 20230531 限定近1年夏普比率有值的数据
    df_target = df_target[~pd.isna(df_target['Sharpe1Y'])]
    logger.info(f'[Sharpe1Y_NotNULL] df_target: {len(df_target)}')
    logger.info(df_target.head())

    df_target['EndDate'] = end_date
    logger.info(f'df_target: {len(df_target)}')

    df_target = df_target.drop_duplicates()
    logger.info(f'[drop_duplicates] df_target: {len(df_target)}')

    return df_target


# 获取主代码基金
def get_main_fund(df_target):
    # df_target: InnerCode, EstablishDate, SecuCode, MainCode
    df_fund_target = df_target.rename(columns={'EstablishDate': 'EstablishmentDate'})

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


def write_db(df):
    table_name = 'SHZQ_CLS_BD_Performance'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def cls_bd_performance():
    logger.info(f'cls_bd_performance --------------------------------------------')

    flag, run_day, month_date = check_date()
    logger.info(f'flag: {flag}  run_day: {run_day}')

    # # debug
    # flag = True
    # month_date = '2023-04-30'

    if flag:
        try:
            df = read_data(month_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_performance()
