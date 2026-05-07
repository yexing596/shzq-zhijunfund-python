#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd
from app.utils import *
from app.common.log import logger

# 定时任务部分: 在 mf_interval_return_monthly/mf_interval_return 和 shzq_investadvisor_performance_st更新之后运行
# 基金公司业绩，对应产品属性（不含：其他 101818）下，基金表现最好的Top3和最差的Top3基金(仅考虑主代码)
# 20240115 区间统计: 每个交易日（包括月度截止日）统计一次  （186运行一天的耗时2分钟）
# T+1更新（其中QDII T+2更新， FOF T+3更新）

tn_input = 'SHZQ_InvestAdvisor_PerformanceST'  # 基金公司业绩-统计指标
tn_return = 'zhijunfund.mf_interval_return'  # 基金关联数据取自 mf_interval_return
tn_return_monthly = 'zhijunfund.mf_interval_return_monthly'  # 基金关联数据取自 mf_interval_return_monthly
tn_output = 'SHZQ_InvestAdvisor_FundTop3'  # 输出表

fof_code = 101816
qdii_code = 101817

# 数据库Period: 1-近1年、2-近2年、3-近3年、4-近5年、5-近7年、6-近10年
period_year = [1, 2, 3, 5, 7, 10]
period_db = [1, 2, 3, 4, 5, 6]
period_mapping = dict(zip(period_year, period_db))


# 基金公司业绩-统计指标
def get_performance(engine, performance_start):
    sql = f'''select InvestAdvisorCode, EndDate, SpliceClass, Period
              from {tn_input} 
              where EndDate >= '{performance_start}' and ComputeType=0 and GrowthRate is not null
    '''

    df_performance = pd.read_sql(sql, engine)
    df_performance['EndDate'] = df_performance['EndDate'].astype(str).str[:10]
    logger.info(f'df_performance: {len(df_performance)}')
    return df_performance


# 基金关联数据取自 mf_interval_return
def get_fund_return(engine, performance_start):
    sql = f'''select secucode, end_date, fund_type, interval_return_12, interval_return_24, interval_return_36, 
                interval_return_60, interval_return_84, interval_return_120,
                rank_12, rank_24, rank_36, rank_60, rank_84, rank_120, 
                rank_all_num_12, rank_all_num_24, rank_all_num_36,rank_all_num_60, rank_all_num_84, rank_all_num_120
              from {tn_return} 
              where end_date >= '{performance_start}'
    '''

    df_return = pd.read_sql(sql, engine)
    df_return['end_date'] = df_return['end_date'].astype(str).str[:10]
    logger.info(f'df_return: {len(df_return)}')
    return df_return


# 基金关联数据取自 mf_interval_return_monthly
def get_fund_return_monthly(engine, month_date):
    sql = f'''select secucode, end_date, fund_type, interval_return_12, interval_return_24, interval_return_36, 
                interval_return_60, interval_return_84, interval_return_120,
                rank_12, rank_24, rank_36, rank_60, rank_84, rank_120, 
                rank_all_num_12, rank_all_num_24, rank_all_num_36,rank_all_num_60, rank_all_num_84, rank_all_num_120
              from {tn_return_monthly} 
              where end_date = '{month_date}'
    '''

    df_return_monthly = pd.read_sql(sql, engine)
    df_return_monthly['end_date'] = df_return_monthly['end_date'].astype(str).str[:10]
    logger.info(f'df_return_monthly: {len(df_return_monthly)}')
    return df_return_monthly


# 获取交易日数据： T-1, T-2, T-3
def get_trading_day(engine, today):

    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}'
              order by TradingDate desc limit 3
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]
    logger.info(f'df_day: {len(df_day)}')

    day_list = df_day['TradingDate'].tolist()
    day_t_1 = day_list[0]
    day_t_2 = day_list[1]
    day_t_3 = day_list[2]

    return day_t_1, day_t_2, day_t_3


# 获取上一个交易日
def get_last_trading_day(engine, date):
    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{date}'
              order by TradingDate desc limit 1
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]

    last_trading_day = df_day['TradingDate'].tolist()[0]
    logger.info(f'[{date}] last_trading_day: {last_trading_day}')
    return last_trading_day


# 判断是否补充月度末非交易日数据
def get_monthly_flag(engine, day_t_1, day_t_2, day_t_3):
    add_flag = False
    add_type = None  # 需要补充数据的类别
    month_date = None  # 月度日
    if day_t_1[:7] == day_t_2[:7] == day_t_3[:7]:  # 月份相同
        # 如果月末位于 T-3日及其前一个交易日之间，则需要补充FOF月末的数据
        month_date = pd.date_range(end=day_t_3, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_3)
        if day_t_3 > month_date > last_trading_day:
            add_flag = True
            add_type = 'FOF'
    elif day_t_2[:7] == day_t_3[:7]:  # T-2、T-3在前一月、T-1在当月
        month_date = pd.date_range(end=day_t_1, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_1)
        if day_t_1 > month_date > last_trading_day:
            add_flag = True
            add_type = 'REST'
    elif day_t_2[:7] == day_t_1[:7]:  # T-3在前一月、T-1、T-2在当月
        month_date = pd.date_range(end=day_t_2, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_2)
        if day_t_2 > month_date > last_trading_day:
            add_flag = True
            add_type = 'QDII'

    return add_flag, add_type, month_date


# 获取产品属性
def get_fund_label(engine):
    tn = 'SHZQ_FundTagChange'
    sql = f'''select InnerCode, FundTag, StartDate, EndDate
              from {tn}
              where left(FundTag, 4)=1018
    '''

    df_fund_label = pd.read_sql(sql, engine)
    df_fund_label = df_fund_label.fillna(value={'EndDate': pd.to_datetime('2199-01-01')})
    df_fund_label['StartDate'] = df_fund_label['StartDate'].astype(str).str[:10]
    df_fund_label['EndDate'] = df_fund_label['EndDate'].astype(str).str[:10]

    df_fund_label = df_fund_label[df_fund_label['FundTag'] != 101818]  # 删除：其他
    logger.info(f'df_fund_label: {len(df_fund_label)}')
    return df_fund_label


# 获取基金的公司代码
def get_fund_company(engine):
    tn = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, EstablishmentDate, InvestAdvisorCode
              from {tn}
              where EstablishmentDate is not null
    '''

    df_company = pd.read_sql(sql, engine)
    df_company['EstablishmentDate'] = df_company['EstablishmentDate'].astype(str).str[:10]
    logger.info(f'df_company: {len(df_company)}')
    return df_company


# 获取联接基金
def get_code_relation(engine):
    tn = 'jydb.MF_CodeRelationshipNew'
    sql = f'''select RelatedInnerCode as InnerCode, StartDate, EndDate
              from {tn} 
              where CodeDefine=24
    '''
    df_relation = pd.read_sql(sql, engine)
    df_relation = df_relation.fillna(value={'EndDate': pd.to_datetime('2199-01-01')})
    df_relation['StartDate'] = df_relation['StartDate'].astype(str).str[:10]
    df_relation['EndDate'] = df_relation['EndDate'].astype(str).str[:10]
    df_relation = df_relation.drop_duplicates()
    logger.info(f'df_relation: {len(df_relation)}')
    return df_relation


# 获取主代码
def get_main_fund(engine):
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from {tn_fund} 
              where EstablishmentDate is not null
    '''
    df_fund_target = pd.read_sql(sql, engine)
    df_fund_target = df_fund_target.drop_duplicates()
    # logger.info(f'df_fund_target: {len(df_fund_target)}')

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    logger.info(f'main_fund_1:{len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name ='EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2:{len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund:{len(s)}')
    return s


# 获取近N年区间的开始日期
def get_firstday_period_dict(date):
    end = datetime.datetime.strptime(date, '%Y-%m-%d')
    # end_next = end + datetime.timedelta(days=1)
    # year = end_next.year
    # month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()

    for i in period_year:  # 近N年
        # firstday_dict[i] = str(year - i) + month_day
        firstday_dict[i] = (end - relativedelta(years=i) + relativedelta(days=1)).strftime('%Y-%m-%d')

    return firstday_dict


# 获取满足区间要求的基金
def get_target_fund(row, df, df_relation, start_date, date):
    com = row['InvestAdvisorCode']
    splice_class = row['SpliceClass']

    # 整个区间都为该产品属性的基金才考虑
    df_sub = df[(df['InvestAdvisorCode'] == com) & (df['EstablishmentDate'] <= start_date) &
                (df['FundTag'] == splice_class) & (df['StartDate'] <= start_date) & (df['EndDate'] > date)]
    # 与区间存在交集的联接基金
    df_relation_sub = df_relation[((df_relation['StartDate'] >= start_date) & (date > df_relation['StartDate'])) |
                                  ((df_relation['EndDate'] > start_date) & (start_date >= df_relation['StartDate']))]
    df_sub = df_sub[~df_sub['InnerCode'].isin(df_relation_sub['InnerCode'])]

    if df_sub.empty:
        return None
    else:
        return df_sub['InnerCode'].tolist()


# 主处理流程 ------------------------------------------------
def process(df_performance, date, df, df_relation):
    # df_performance: InvestAdvisorCode, EndDate, SpliceClass, Period
    # df: InvestAdvisorCode, InnerCode, EstablishmentDate, FundTag, StartDate, EndDate
    # df_relation: InnerCode, StartDate, EndDate

    logger.info(f'date: {date} ----------------------')

    df_key = df_performance[df_performance['EndDate'] == date]
    logger.info(f'df_key: {len(df_key)}')

    firstday_dict = get_firstday_period_dict(date)
    logger.info(f'firstday_dict: {firstday_dict}')

    df_all = []
    for period in period_year:
        logger.info(f'period: {period}')
        # 无对应区间数据，则跳过
        df_key_period = df_key[df_key['Period'] == period_mapping.get(period)]
        if df_key_period.empty:
            logger.info(f'[period={period}] no_data')
            continue

        start_date = firstday_dict.get(period)

        df_key_period['FundLst'] = df_key_period.apply(get_target_fund,
                                                       args=(df, df_relation, start_date, date), axis=1)
        logger.info(f'df_key_period: {len(df_key_period)}')
        df_key_period = df_key_period[~df_key_period['FundLst'].isna()]
        logger.info(f'[has_fund] df_key_period: {len(df_key_period)}')

        if len(df_key_period) > 0:
            df_all.append(df_key_period)

    return df_all


# 获取top基金及关联字段
def get_fund_top(df, df_return):
    # df: InvestAdvisorCode, EndDate, SpliceClass, Period, FundLst
    # df_return: secucode, end_date, fund_type, interval_return_12, interval_return_24, interval_return_36,
    #            interval_return_60, interval_return_84, interval_return_120,
    #            rank_12, rank_24, rank_36, rank_60, rank_84, rank_120,
    #            rank_all_num_12, rank_all_num_24, rank_all_num_36,rank_all_num_60, rank_all_num_84, rank_all_num_120

    key_filed = ['InvestAdvisorCode', 'EndDate', 'SpliceClass', 'Period']
    p_dict = {1: 12, 2: 24, 3: 36, 4: 60, 5: 84, 6: 120}

    def get_top3(df, df_return):
        fund_lst = df.iloc[0]['FundLst']
        end_date = df['EndDate'].iloc[0]
        period = df['Period'].iloc[0]

        df_tmp = df_return[(df_return['end_date'] == end_date) & (df_return['secucode'].isin(fund_lst))]
        if df_tmp.empty:
            return pd.DataFrame()

        months = p_dict.get(period)
        df_tmp = df_tmp.sort_values(by=f'interval_return_{months}', ascending=False)  # 降序

        df_top3 = df_tmp.head(3).copy().reset_index(drop=True)
        df_top3.loc[:, 'TopType'] = df_top3.index + 1
        df_bottom3 = df_tmp.tail(3).sort_values(by=f'interval_return_{months}', ascending=True).copy().reset_index(drop=True)
        df_bottom3.loc[:, 'TopType'] = (df_bottom3.index + 1) * -1
        df_result = pd.concat([df_top3, df_bottom3], ignore_index=True)

        df_result['IntervalReturn'] = df_result[f'interval_return_{months}']
        df_result['Rank'] = df_result.apply(lambda x:
                                            str(int(x[f'rank_{months}'])) + '/' + str(int(x[f'rank_all_num_{months}'])),
                                            axis=1)
        df_result = df_result.rename(columns={'secucode': 'SecuCode', 'fund_type': 'FundType'})
        df_result = df_result[['SecuCode', 'FundType', 'IntervalReturn', 'TopType', 'Rank']]
        return df_result

    df_result = df.groupby(key_filed).apply(get_top3, df_return)
    if df_result.empty:
        return pd.DataFrame()

    df_result = df_result.reset_index()
    df_result = df_result[['InvestAdvisorCode', 'EndDate', 'SpliceClass', 'Period',
                           'TopType', 'SecuCode', 'FundType', 'IntervalReturn', 'Rank']]
    return df_result


# 入库
def write_db_fof(df, end_date):
    logger.info(f'write_db_fof ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    if len(df) > 0:
        with engine.connect() as conn:
            sql = f'delete from {tn_output} where EndDate="{end_date}" and SpliceClass={fof_code} '
            conn.execute(sql)
            logger.info(f'delete_old_finish')

        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'write_db_finish: {len(df)}')


def write_db_qdii(df, end_date):
    logger.info(f'write_db_qdii ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    if len(df) > 0:
        with engine.connect() as conn:
            sql = f'delete from {tn_output} where EndDate="{end_date}" and SpliceClass={qdii_code} '
            conn.execute(sql)
            logger.info(f'delete_old_finish')

        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'write_db_finish: {len(df)}')


def write_db(df, end_date):
    logger.info(f'write_db ---------------')
    engine = DbUtil.get_engine('jywinnet')
    logger.info(f'df_db: {len(df)}')

    if len(df) > 0:
        with engine.connect() as conn:
            sql = f'delete from {tn_output} where EndDate="{end_date}" '
            conn.execute(sql)
            logger.info(f'delete_old_finish')

        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'write_db_finish: {len(df)}')


# 处理 FOF: T+3更新
def process_fof(df_performance, date, df, df_relation, df_return):
    logger.info(f'process_fof --------------------------------------')
    df_sub = df_performance[df_performance['SpliceClass'] == fof_code]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, date, df, df_relation)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        df_all = get_fund_top(df_all, df_return)
        write_db_fof(df_all, date)
        logger.info(f'process_fof finish')
    else:
        logger.info(f'no_data')


# 处理 QDII: T+2更新
def process_qdii(df_performance, date, df, df_relation, df_return):
    logger.info(f'process_qdii -------------------------------------')
    df_sub = df_performance[df_performance['SpliceClass'] == qdii_code]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, date, df, df_relation)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        df_all = get_fund_top(df_all, df_return)
        write_db_qdii(df_all, date)
        logger.info(f'process_qdii finish')
    else:
        logger.info(f'no_data')


# 处理 除FOF、QDII之外的产品属性
def process_rest(df_performance, date, df, df_relation, df_return):
    logger.info(f'process_rest ---------------------------------------')
    df_sub = df_performance[~df_performance['SpliceClass'].isin([qdii_code, fof_code])]
    logger.info(f'df_sub: {len(df_sub)}')

    df_all = process(df_sub, date, df, df_relation)
    if len(df_all) > 0:
        df_all = pd.concat(df_all, ignore_index=True)
        df_all = get_fund_top(df_all, df_return)
        write_db(df_all, date)
        logger.info(f'process_rest finish')
    else:
        logger.info(f'no_data')


# 接口 -------------------------------------------------------------------------
def shzq_investadvisor_top3():
    logger.info(f'shzq_investadvisor_top3 -----------------------------')
    engine = DbUtil.get_engine('jywinnet')

    today = str(datetime.date.today())
    # today = '2024-01-06'  # debug

    day_t_1, day_t_2, day_t_3 = get_trading_day(engine, today)
    logger.info(f't-1: {day_t_1}')
    logger.info(f't-2: {day_t_2}')
    logger.info(f't-3: {day_t_3}')

    add_flag, add_type, month_date = get_monthly_flag(engine, day_t_1, day_t_2, day_t_3)
    logger.info(f'add_flag: {add_flag}  add_type: {add_type}  month_date: {month_date}')

    # 获取：读取管理业绩表的起始日期
    df_return_monthly = None
    if add_flag:
        performance_st_start = min([day_t_3, month_date])
        df_return_monthly = get_fund_return_monthly(engine, month_date)
        logger.info(f'df_return_monthly: {len(df_return_monthly)}')
    else:
        performance_st_start = day_t_3
    logger.info(f'performance_st_start: {performance_st_start}')

    # InvestAdvisorCode, EndDate, SpliceClass, Period
    df_performance = get_performance(engine, performance_st_start)  # 读取目标表的关键字段

    # 获取基金区间收益率及排名
    df_return = get_fund_return(engine, performance_st_start)

    s_main_fund = get_main_fund(engine)  # 获取基金主代码
    logger.info(f's_main_fund: {len(s_main_fund)}')

    # 获取产品属性；基金的基础数据：基金公司、成立日期
    df_fund_label = get_fund_label(engine)  # InnerCode, FundTag, StartDate, EndDate
    df_company = get_fund_company(engine)  # InnerCode, EstablishmentDate, InvestAdvisorCode

    # InvestAdvisorCode, InnerCode, EstablishmentDate, FundTag, StartDate, EndDate
    df = df_company.join(df_fund_label.set_index('InnerCode'), on='InnerCode')
    logger.info(f'df: {len(df)}')
    df = df[df['InnerCode'].isin(s_main_fund)]  # 只取主代码
    logger.info(f'[main_code] df: {len(df)}')

    # 剔除建仓期
    df['EstablishmentDate'] = df['EstablishmentDate'].apply(lambda x: pd.to_datetime(x) + relativedelta(months=3))
    df['EstablishmentDate'] = df['EstablishmentDate'].astype(str).str[:10]

    # 获取联接基金 InnerCode, StartDate, EndDate
    df_relation = get_code_relation(engine)

    inner_secu_map = dict(zip(df_company['InnerCode'], df_company['SecuCode']))  # 代码映射
    logger.info(f'inner_secu_map: {len(inner_secu_map)}')

    # 替换基金代码
    df_relation = df_relation.replace({'InnerCode': inner_secu_map})
    df = df.replace({'InnerCode': inner_secu_map})

    # 处理 FOF --------------------------------------------
    if add_flag and add_type == 'FOF':
        process_fof(df_performance, month_date, df, df_relation, df_return_monthly)
    process_fof(df_performance, day_t_3, df, df_relation, df_return)

    # 处理 QDII --------------------------------------------
    if add_flag and add_type == 'QDII':
        process_qdii(df_performance, month_date, df, df_relation, df_return_monthly)
    process_qdii(df_performance, day_t_2, df, df_relation, df_return)

    # 处理剩下的产品属性 --------------------------------------
    if add_flag and add_type == 'REST':
        process_rest(df_performance, month_date, df, df_relation, df_return_monthly)
    process_rest(df_performance, day_t_1, df, df_relation, df_return)

    logger.info(f'shzq_investadvisor_top3 finish')


if __name__ == '__main__':
    shzq_investadvisor_top3()
