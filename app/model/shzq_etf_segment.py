#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime

import numpy as np
from dateutil.relativedelta import relativedelta
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240226 SP7.3-细分ETF总览
# 更新频率： 每日早上9点前更新截至当天的数据
# 范围：上市ETF基金 (以下两个条件取交集)
# 判断逻辑：1 jydb.MF_IssueAndListing where FundType=4 and ListedDate<=截止日期
#         2 基金已上市（MF_ListStatus.ChangeType=1 ,ChangeDate<=截止日期）且（不存在【4-终止上市】或者【4-终止上市】的日期大于截止日期）
# 规模=份额*净值
# 统计区间：1-近5个交易日 2-近10个交易日 3-近1个月 4-近3个月 5-近1年
# 20250605 新增近3个月、近1年、
# 20250605 新增自定义时间段的实时计算接口 get_etf_segment_summary、get_etf_segment_detail

tn_output_fund = 'SHZQ_ETF_Segment_FundDetail'  # 细分ETF基金列表
tn_output_summary = 'SHZQ_ETF_Segment_Summary'  # 细分ETF总览


# 获取上一个交易日
def get_trading_day_last(engine, run_day):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{run_day}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取上一个交易日
def get_trading_days(engine, start, end):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate between '{start}' and '{end}' 
              order by TradingDate 
    '''

    df = pd.read_sql(sql, engine)
    df['TradingDate'] = df['TradingDate'].astype(str).str[:10]

    return df


# 获取交易日：end前n个交易日
def get_trading_day_nth(end, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{end}' 
              order by TradingDate desc limit {n}
            '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取统计区间的开始日期
def get_firstday_period_dict(engine, end_date):
    firstday_dict = dict()
    end_date = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    # 1-近5个交易日 2-近10个交易日 3-近1个月 4-近3个月 5-近1年
    firstday_dict[1] = get_trading_day_nth(end_date, 5, engine)
    firstday_dict[2] = get_trading_day_nth(end_date, 10, engine)
    firstday_dict[3] = (end_date - relativedelta(months=1) + relativedelta(days=1)).strftime('%Y-%m-%d')
    firstday_dict[4] = (end_date - relativedelta(months=3) + relativedelta(days=1)).strftime('%Y-%m-%d')
    firstday_dict[5] = (end_date - relativedelta(years=1) + relativedelta(days=1)).strftime('%Y-%m-%d')

    return firstday_dict


# 获取上市ETF基金  ChangeType 1-上市，4-终止上市
def get_etf_fund(engine, end_date):

    # 获取当前处于上市状态的基金（ETF/LOF）
    tn = 'jydb.MF_ListStatus'
    sql = f'''select InnerCode
              from {tn}
              where InnerCode not in (select InnerCode from {tn} where ChangeDate <= '{end_date}' and ChangeType=4) 
                and ChangeDate <= '{end_date}' and ChangeType=1
    '''
    df_listing = pd.read_sql(sql, engine)
    df_listing = df_listing.drop_duplicates()
    logger.info(f'df_listing: {len(df_listing)}')

    # 获取ETF基金 FundType=4
    fund_lst = str(tuple(df_listing['InnerCode'])).replace(',)', ')')
    tn = 'jydb.MF_IssueAndListing'
    sql = f'''select InnerCode, ListedDate
              from {tn}
              where InnerCode in {fund_lst} and FundType=4 and ListedDate <= '{end_date}'
    '''
    df_eft = pd.read_sql(sql, engine)
    df_eft = df_eft.drop_duplicates()
    logger.info(f'df_eft: {len(df_eft)}')

    return df_eft


# ----------------------------------------------------------------------------
# 获取目标ETF分类的代码：
# 一级分类有：债券ETF、商品ETF、货币ETF、跨境ETF； 股票ETF下的二级分类有：宽基、行业主题、风格策略
def get_etf_type_code(engine):
    tn = 'SHZQ_ETFType'
    sql = f'''select TypeCode 
              from {tn}
              where IfLatest=1 and IfEffected=1 
                and ((Level=1 and TypeName in ('债券ETF', '商品ETF', '货币ETF', '跨境ETF')) or 
                     (Level=2 and TypeName in ('宽基', '行业主题', '风格策略') and 
                        FNodeCode=(select TypeCode from {tn} where IfLatest=1 and IfEffected=1 and TypeName='股票ETF'))
                    )
    '''
    df_type_code = pd.read_sql(sql, engine)
    df_type_code = df_type_code.drop_duplicates()
    logger.info(f'df_type_code: {len(df_type_code)}')
    # logger.info(df_type_code)
    # logger.info(df_type_code.dtypes)

    return df_type_code


# 获取涵盖所有分类的ETF分类的代码：增加二级分类股票ETF下的其他
def get_etf_type_code_all(engine):
    tn = 'SHZQ_ETFType'
    sql = f'''select TypeCode 
              from {tn}
              where IfLatest=1 and IfEffected=1 
                and ((Level=1 and TypeName in ('债券ETF', '商品ETF', '货币ETF', '跨境ETF')) or 
                     (Level=2 and TypeName in ('宽基', '行业主题', '风格策略', '其他') and 
                        FNodeCode=(select TypeCode from {tn} where IfLatest=1 and IfEffected=1 and TypeName='股票ETF'))
                    )
    '''
    df_type_code = pd.read_sql(sql, engine)
    df_type_code = df_type_code.drop_duplicates()
    logger.info(f'df_type_code: {len(df_type_code)}')

    return df_type_code


# 获取目标ETF类别的基金
def get_etf_target(engine, end_date, df_eft, df_eft_type_code):
    code_lst = str(tuple(df_eft_type_code['TypeCode'])).replace(',)', ')')
    tn = 'SHZQ_ETFTypeChange'
    sql = f'''select InnerCode, TypeCodeLevel1, TypeCodeLevel2, TypeCodeLevel3  
              from {tn}
              where IfLatest=1 and (TypeCodeLevel1 in {code_lst} or TypeCodeLevel2 in {code_lst}) 
                and StartDate <= '{end_date}' and (EndDate is null or EndDate > '{end_date}')
    '''
    df_fund = pd.read_sql(sql, engine)
    df_fund = df_fund.drop_duplicates()
    logger.info(f'df_fund: {len(df_fund)}')

    # 类别-大类
    df_fund['TypeCode'] = df_fund.apply(
        lambda x: x['TypeCodeLevel2'] if x['TypeCodeLevel2'] in df_eft_type_code['TypeCode'].tolist() else x['TypeCodeLevel1'],
        axis=1).astype('int')
    # 类别-最细一层
    df_fund['TypeCodeDetail'] = df_fund.apply(
        lambda x: x['TypeCodeLevel3'] if not pd.isna(x['TypeCodeLevel3']) else x['TypeCodeLevel2'] if not pd.isna(x['TypeCodeLevel2']) else x['TypeCodeLevel1'],
        axis=1).astype('int')
    df_fund = df_fund[['InnerCode', 'TypeCode', 'TypeCodeDetail']]
    # logger.info(df_fund.dtypes)
    # logger.info(df_fund['TypeCode'])

    # 上市ETF
    df_fund = df_fund[df_fund['InnerCode'].isin(df_eft['InnerCode'])]
    logger.info(f'[target] df_fund: {len(df_fund)}')

    return df_fund


# 获取符合区间要求的基金： 上市日期<=区间起始日期
def fund_filter(df_result, df_eft, start_date):
    df = df_result.join(df_eft.set_index('InnerCode'), on='InnerCode')
    df = df[df['ListedDate'] <= start_date]
    del df['ListedDate']
    return df


# 获取基金份额  993-截止时点 (20240306 改为：996-日   EndShares字段改为 FloatShares)
def get_etf_share(engine, end_date, df_eft):
    fund_lst = str(tuple(df_eft['InnerCode'])).replace(',)', ')')
    start_d = str((datetime.datetime.strptime(end_date, '%Y-%m-%d') - relativedelta(years=1)).date())
    logger.info(f'[get_etf_share] start: {start_d}')
    tn = 'jydb.MF_SharesChange'
    sql = f'''select InnerCode, EndDate, FloatShares
              from {tn}
              where InnerCode in {fund_lst} and EndDate <= '{end_date}' and EndDate >= '{start_d}' and StatPeriod=996
    '''
    df_share = pd.read_sql(sql, engine)
    df_share = df_share.drop_duplicates()
    logger.info(f'df_share: {len(df_share)}')

    return df_share


def get_etf_share_latest(df_share_all, end_date):
    df_share = df_share_all[df_share_all['EndDate'] <= end_date]
    # 每个基金取最新份额
    df_share['rank'] = df_share.groupby('InnerCode')['EndDate'].rank(ascending=False, method='first')
    df_share = df_share[df_share['rank'] == 1]
    logger.info(f'[max_enddate] df_share: {len(df_share)}')

    df_share = df_share[['InnerCode', 'FloatShares']]
    return df_share


# 获取基金净值
def get_etf_nv_latest(engine, end_date, df_share):
    fund_lst = str(tuple(df_share['InnerCode'].drop_duplicates())).replace(',)', ')')
    tn = 'jydb.MF_FundNetValueRe'
    sql = f'''select t1.InnerCode, t1.TradingDay as EndDate, t1.UnitNV 
              from {tn} t1
              inner join (select InnerCode, max(TradingDay) as TradingDay from {tn} 
                          where InnerCode in {fund_lst} and TradingDay <= '{end_date}'
                          group by InnerCode) t2 
              on t2.InnerCode=t1.InnerCode and t2.TradingDay=t1.TradingDay
    '''
    df_nv = pd.read_sql(sql, engine)
    df_nv = df_nv.drop_duplicates()
    logger.info(f'df_nv_latest: {len(df_nv)}')
    df_nv = df_nv[['InnerCode', 'UnitNV']]

    return df_nv


# 获取基金净值增长率
def get_etf_growthrate(engine, end_date, min_date, df_share):
    fund_lst = str(tuple(df_share['InnerCode'].drop_duplicates())).replace(',)', ')')
    tn = 'jydb.MF_FundNetValueRe'
    sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate/100 as DailyGrowthRate
              from {tn}
              where InnerCode in {fund_lst} and TradingDay between '{min_date}' and '{end_date}'
    '''
    df_gr = pd.read_sql(sql, engine)
    df_gr = df_gr.drop_duplicates()
    logger.info(f'df_gr: {len(df_gr)}')

    return df_gr


# 获取基金代码和简称
def get_fund_info(engine, df_result):
    fund_lst = str(tuple(df_result['InnerCode'])).replace(',)', ')')
    tn = 'jydb.SecuMain'
    sql = f'''select InnerCode, SecuCode, ChiNameAbbr
              from {tn} 
              where InnerCode in {fund_lst} 
    '''
    df_info = pd.read_sql(sql, engine)
    df_info = df_info.drop_duplicates()
    logger.info(f'df_info: {len(df_info)}')

    df_result = df_result.join(df_info.set_index('InnerCode'), on='InnerCode')
    return df_result


# 计算规模
def get_size(df_eft_target, df_share, df_nv):
    df = df_share.join(df_nv.set_index('InnerCode'), on='InnerCode')
    df['Size'] = df['FloatShares'] * df['UnitNV']

    df = df.join(df_eft_target.set_index('InnerCode'), on='InnerCode')
    df = df[['InnerCode', 'TypeCode', 'TypeCodeDetail', 'Size']]
    logger.info(f'[get_size] df: {len(df)}')

    return df


# 计算增长率 -----------------
def calc_return(s):
    r = 1
    for i in s:
        if not pd.isna(i):
            r = r * (1 + i)
    r = r - 1
    return r


# 计算区间收益率
def get_etf_return(df_growth_rate, start_date):
    df = df_growth_rate[df_growth_rate['EndDate'] >= start_date]
    df_return = df.groupby('InnerCode')['DailyGrowthRate'].apply(calc_return)
    df_return = df_return.reset_index()
    df_return = df_return.rename(columns={'DailyGrowthRate': 'GrowthRate'})
    logger.info(f'df_return: {len(df_return)}')
    return df_return


def write_db(df, end_date, table_name):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        df['EndDate'] = end_date
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        sql_del = f'''delete from {table_name} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def write_db_his(df, table_name):
    logger.info(f'start write_db_his')
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        sql_del = f'''delete from {table_name}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'all old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')

    logger.info(f'write_db_his finish')


def write_db_fund(df, end_date, table_name):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        df['EndDate'] = end_date
        period = df['Period'].iloc[0]
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        sql_del = f'''delete from {table_name} where EndDate='{end_date}' and Period={period} '''

        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 细分ETF基金列表-数据统计 -------------------------------------------------------------
# 20240513 SP9需求： 该表存储的类别范围覆盖全量分类，即增加其他类别
def etf_segment_fund_detail(end_date):
    logger.info(f'etf_segment_fund_detail .........')
    engine = DbUtil.get_engine('jywinnet')

    # 获取区间起始日期
    firstday_dict = get_firstday_period_dict(engine, end_date)
    logger.info(f'firstday_dict: {firstday_dict}')

    # 最小日期
    min_date = min(firstday_dict.values())
    logger.info(f'min_date: {min_date}')

    try:
        # df_eft_type_code = get_etf_type_code(engine)
        df_eft_type_code = get_etf_type_code_all(engine)  # 覆盖全量分类
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)  # InnerCode,TypeCode,TypeCodeDetail

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, EndDate, FloatShares
        df_share_latest = get_etf_share_latest(df_share, end_date)

        df_growth_rate = get_etf_growthrate(engine, end_date, min_date, df_share)  # InnerCode, EndDate, DailyGrowthRate
        df_nv_latest = get_etf_nv_latest(engine, end_date, df_share)  # InnerCode, UnitNV

        # 计算规模
        df_result = get_size(df_eft_target, df_share_latest, df_nv_latest)  # InnerCode,TypeCode,TypeCodeDetail, Size
        df_result['EndDate'] = end_date

        # 添加ETF代码和简称 SecuCode, ChiNameAbbr
        df_result = get_fund_info(engine, df_result)

        df_lst = []
        # 1-近5个交易日 2-近10个交易日 3-近1个月 4-近3个月 5-近1年
        for period, start_date in firstday_dict.items():
            logger.info(f'period: {period}  start_date: {start_date} ------')

            # 剔除上市日期大于区间起始日期的基金
            df_result_period = fund_filter(df_result, df_eft, start_date)
            logger.info(f'df_result_period: {len(df_result_period)}')

            e_date = (datetime.datetime.strptime(start_date, '%Y-%m-%d') - relativedelta(days=1)).strftime('%Y-%m-%d')
            df_share_latest_before = get_etf_share_latest(df_share, e_date)

            # 份额变动
            df_share_change = df_share_latest.merge(df_share_latest_before, on='InnerCode', how='left')
            logger.info(df_share_change.sample(3))
            df_share_change = df_share_change.fillna(0)
            df_share_change['ShareChange'] = df_share_change['FloatShares_x'] - df_share_change['FloatShares_y']

            df_share_change = df_share_change[['InnerCode', 'ShareChange']]
            df = df_result_period.join(df_share_change.set_index('InnerCode'), on='InnerCode')

            # 收益率
            df_return = get_etf_return(df_growth_rate, start_date)
            df = df.join(df_return.set_index('InnerCode'), on='InnerCode')

            df['Period'] = period
            df_lst.append(df)

            # write_db_fund(df, end_date, tn_output_fund)
        df_db = pd.concat(df_lst, ignore_index=True)
        write_db(df_db, end_date, tn_output_fund)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_segment_fund_detail finish')


# 获取基金列表数据
def get_etf_fund_detail(engine, end_date=None):
    # 20240513 限定分类范围
    df_eft_type_code = get_etf_type_code(engine)
    logger.info(f'df_eft_type_code: {len(df_eft_type_code)}')
    code_lst = str(tuple(df_eft_type_code['TypeCode'])).replace(',)', ')')

    if end_date:
        sql = f'''select EndDate, Period, TypeCode, TypeCodeDetail, Size, ShareChange, GrowthRate
                  from {tn_output_fund}
                  where EndDate = '{end_date}' and TypeCode in {code_lst}
        '''
    else:
        sql = f'''select EndDate, Period, TypeCode, TypeCodeDetail, Size, ShareChange, GrowthRate
                  from {tn_output_fund}
                  where TypeCode in {code_lst}
        '''
    df_fund_detail = pd.read_sql(sql, engine)
    df_fund_detail = df_fund_detail.drop_duplicates()
    logger.info(f'df_fund_detail: {len(df_fund_detail)}')
    return df_fund_detail


def calc_summary(df):
    size = df['Size'].sum()
    share_change = df['ShareChange'].sum()
    agr = 0
    for w, gr in zip(df['Size'], df['GrowthRate']):
        agr += w/size * gr

    return pd.Series({'Size': size, 'ShareChange': share_change, 'GrowthRate': agr})


def calc_etf_segment_summary(df_fund_detail):
    df_summary = df_fund_detail.groupby(['EndDate', 'Period', 'TypeCode', 'TypeCodeDetail']).apply(calc_summary)
    df_summary = df_summary.reset_index()
    return df_summary


# 细分ETF总览-数据统计 -------------------------------------------------------------
def etf_segment_summary(end_date):
    logger.info(f'start etf_segment_summary ---------------------')
    engine = DbUtil.get_engine('jywinnet')

    try:
        df_fund_detail = get_etf_fund_detail(engine, end_date)
        df = calc_etf_segment_summary(df_fund_detail)
        write_db(df, end_date, tn_output_summary)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_segment_summary finish')


# 更新分类字段 TypeCode、TypeCodeDetail
def etf_segment_fund_detail_update():
    logger.info(f'start etf_segment_fund_detail_update')
    engine = DbUtil.get_engine('jywinnet')

    # 查询基金明细列表
    sql = f'''select distinct EndDate, InnerCode
              from {tn_output_fund}
    '''
    df_fund_detail = pd.read_sql(sql, engine)
    # df_fund_detail = df_fund_detail.drop_duplicates()
    logger.info(f'df_fund_detail: {len(df_fund_detail)}')

    # 查询ETF分类数据
    sql = f'''select InnerCode, StartDate, EndDate, TypeCodeLevel1, TypeCodeLevel2, TypeCodeLevel3
              from SHZQ_ETFTypeChange
              where IfLatest=1 
    '''
    df_type_change = pd.read_sql(sql, engine)
    df_type_change = df_type_change.drop_duplicates()
    logger.info(f'df_type_change: {len(df_type_change)}')

    # 查询目标分类代码
    df_eft_type_code = get_etf_type_code(engine)
    logger.info(f'df_eft_type_code: {len(df_eft_type_code)}')
    typecode_lst = df_eft_type_code['TypeCode'].tolist()
    logger.info(f'typecode_lst: {typecode_lst}')

    dates = df_fund_detail['EndDate'].drop_duplicates().sort_values()
    logger.info(f'dates: {len(dates)}')

    # for end_date in dates:
    #     with engine.connect() as conn:
    #         logger.info(f'end_date: {end_date}')
    #
    #         codes = df_fund_detail[df_fund_detail['EndDate'] == end_date]['InnerCode']
    #         logger.info(f'codes: {len(codes)}')
    #         for code in codes:
    #             # 获取该基金在该日期的类型
    #             df = df_type_change[(df_type_change['InnerCode'] == code) &
    #                                 (df_type_change['StartDate'] <= end_date) &
    #                                 (pd.isna(df_type_change['EndDate']) | (df_type_change['EndDate'] > end_date))]
    #             # logger.info(f'df: {len(df)}  InnerCode: {code}')
    #             if df.empty:
    #                 logger.warn(f'[end_date={end_date} innercode={code}] skip_update: etf_type_change not found')
    #                 continue
    #
    #             type1 = df['TypeCodeLevel1'].tolist()[-1]
    #             type2 = df['TypeCodeLevel2'].tolist()[-1]
    #             type3 = df['TypeCodeLevel3'].tolist()[-1]
    #             type_code = type2 if type2 in typecode_lst else type1
    #             type_code_detail = type3 if not pd.isna(type3) else type2 if not pd.isna(type2) else type1
    #
    #             # 更新数据库
    #             sql = f'''update {tn_output_fund} set TypeCode={type_code}, TypeCodeDetail={type_code_detail}
    #                       where EndDate='{end_date}' and InnerCode={code}
    #             '''
    #             conn.execute(sql)

    # 耗时优化版 ---------------------------------------------
    codes = df_fund_detail['InnerCode'].drop_duplicates()
    fund_cnt = len(codes)
    logger.info(f'fund_cnt: {fund_cnt}')

    with engine.connect() as conn:
        cnt = 0
        for code in codes:
            cnt += 1
            logger.info(f'processing: {cnt}/{fund_cnt}')
            logger.info(f'InnerCode: {code}')

            # 获取该基金在该日期的类型
            df = df_type_change[df_type_change['InnerCode'] == code].sort_values('StartDate')
            logger.info(f'df: {len(df)}')

            if df.empty:
                logger.warn(f'[innercode={code}] skip_update: etf_type_change not found')
                continue

            for idx, row in df.iterrows():
                start_date = row['StartDate']
                end_date = row['EndDate']
                type1 = row['TypeCodeLevel1']
                type2 = row['TypeCodeLevel2']
                type3 = row['TypeCodeLevel3']
                type_code = type2 if type2 in typecode_lst else type1
                type_code_detail = type3 if not pd.isna(type3) else type2 if not pd.isna(type2) else type1

                # 更新数据库
                if pd.isna(end_date):
                    sql = f'''update {tn_output_fund} set TypeCode={type_code}, TypeCodeDetail={type_code_detail}
                              where EndDate>='{start_date}' and InnerCode={code}
                    '''
                else:
                    sql = f'''update {tn_output_fund} set TypeCode={type_code}, TypeCodeDetail={type_code_detail}
                              where EndDate>='{start_date}' and EndDate<'{end_date}' and InnerCode={code}
                    '''
                conn.execute(sql)

    logger.info(f'etf_segment_fund_detail_update finish')


def etf_segment_summary_his():
    logger.info(f'start etf_segment_summary_his')
    engine = DbUtil.get_engine('jywinnet')

    today = datetime.date.today()
    run_day = str(today)
    logger.info(f'run_day: {run_day}')

    try:
        df_fund_detail = get_etf_fund_detail(engine)  # 全表数据
        df = calc_etf_segment_summary(df_fund_detail)
        write_db_his(df, tn_output_summary)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_segment_summary_his finish')


# 定时任务 ---------------------------------------------------
def shzq_etf_segment():
    logger.info(f'start shzq_etf_segment')

    engine = DbUtil.get_engine('jywinnet')
    run_day = str(datetime.date.today())
    # run_day = str(datetime.datetime.strptime('2023-04-04', '%Y-%m-%d').date())  # debug
    logger.info(f'run_day: {run_day}')

    end_date = get_trading_day_last(engine, run_day)
    logger.info(f'end_date: {str(end_date)}')

    etf_segment_fund_detail(end_date)
    etf_segment_summary(end_date)

    logger.info(f'shzq_etf_segment finish')


# 20240510 重跑历史接口
# ETF分类全量更新后，1 更新 SHZQ_ETF_Segment_FundDetail 中的分类字段  2 重跑 SHZQ_ETF_Segment_Summary 所有历史数据
def shzq_etf_segment_his():
    etf_segment_fund_detail_update()  # 更新分类字段 TypeCode、TypeCodeDetail

    # 更新所有历史，起始日期为 SHZQ_ETF_Segment_FundDetail 中最早日期
    etf_segment_summary_his()


# 20240513 SP9 重刷基金明细表的历史数据
def etf_segment_fund_detail_his_test():
    engine = DbUtil.get_engine('jywinnet')

    sql = f'''select min(EndDate) as EndDate
              from {tn_output_fund}
    '''
    df_fund_detail = pd.read_sql(sql, engine)
    logger.info(f'df_fund_detail: {len(df_fund_detail)}')

    # start = '2024-03-12'
    start = df_fund_detail['EndDate'].tolist()[-1]
    start = start.strftime('%Y-%m-%d')

    end = get_trading_day_last(engine, str(datetime.date.today()))
    logger.info(f'start: {start}  end: {end}')

    days = get_trading_days(engine, start, end)
    logger.info(f'days: {len(days)}')
    for end_date in days['TradingDate']:
        logger.info(f'end_date: {str(end_date)}')
        etf_segment_fund_detail(end_date)


# 异步接口： 自定义时间段
def get_etf_segment_summary(request_id, start_date, end_date):
    logger.info(f'start get_etf_segment_summary')
    logger.info(f'request_id: {request_id} start_date: {start_date} end_date: {end_date}')
    # 异步接口 请求参数要加 exec_type字段（比如等于1 or True）

    result = {'code': 0}  # 异步处理必须返回字典类型  key: code, error_message（失败才有）

    try:
        engine = DbUtil.get_engine('jywinnet')

        # 基金列表 ---------------------------------------------------------------------
        df_eft_type_code = get_etf_type_code_all(engine)  # 覆盖全量分类
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)  # InnerCode,TypeCode,TypeCodeDetail

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, EndDate, FloatShares
        df_share_latest = get_etf_share_latest(df_share, end_date)

        df_growth_rate = get_etf_growthrate(engine, end_date, start_date, df_share)  # InnerCode, EndDate, DailyGrowthRate
        df_nv_latest = get_etf_nv_latest(engine, end_date, df_share)  # InnerCode, UnitNV

        # 计算规模
        df_result = get_size(df_eft_target, df_share_latest, df_nv_latest)  # InnerCode,TypeCode,TypeCodeDetail, Size
        df_result['EndDate'] = end_date

        # 添加ETF代码和简称 SecuCode, ChiNameAbbr
        df_result = get_fund_info(engine, df_result)

        # 剔除上市日期大于区间起始日期的基金
        df_result_period = fund_filter(df_result, df_eft, start_date)
        logger.info(f'df_result_period: {len(df_result_period)}')

        e_date = (datetime.datetime.strptime(start_date, '%Y-%m-%d') - relativedelta(days=1)).strftime('%Y-%m-%d')
        df_share_latest_before = get_etf_share_latest(df_share, e_date)

        # 份额变动
        df_share_change = df_share_latest.merge(df_share_latest_before, on='InnerCode', how='left')
        # logger.info(df_share_change.sample(3))
        df_share_change = df_share_change.fillna(0)
        df_share_change['ShareChange'] = df_share_change['FloatShares_x'] - df_share_change['FloatShares_y']

        df_share_change = df_share_change[['InnerCode', 'ShareChange']]
        df = df_result_period.join(df_share_change.set_index('InnerCode'), on='InnerCode')

        # 收益率
        df_return = get_etf_return(df_growth_rate, start_date)
        df_detail = df.join(df_return.set_index('InnerCode'), on='InnerCode')
        df_detail['EndDate'] = pd.to_datetime(df_detail['EndDate'])
        logger.info(f'df_detail: {len(df_detail)}')

        # 总览 -----------------------------------------------------------------
        # 20240513 限定分类范围
        df_eft_type_code = get_etf_type_code(engine)
        logger.info(f'df_eft_type_code: {len(df_eft_type_code)}')

        df_fund_detail = df_detail[df_detail['TypeCode'].isin(df_eft_type_code['TypeCode'])]
        df_fund_detail = df_fund_detail.drop_duplicates()
        logger.info(f'df_fund_detail: {len(df_fund_detail)}')

        df_summary = df_fund_detail.groupby(['EndDate', 'TypeCode', 'TypeCodeDetail']).apply(calc_summary)
        df_summary = df_summary.reset_index()
        df_summary['EndDate'] = pd.to_datetime(df_summary['EndDate'])
        logger.info(f'df_summary: {len(df_summary)}')

        # 20250618 增加名称字段
        sql = f'''select TypeCode, TypeName
                  from SHZQ_ETFType
                  where IfLatest=1 and IfEffected=1 
        '''
        df_type_code_name = pd.read_sql(sql, engine)
        df_type_code_name = df_type_code_name.drop_duplicates()
        logger.info(f'df_type_code_name: {len(df_type_code_name)}')

        map_dict = dict(zip(df_type_code_name['TypeCode'], df_type_code_name['TypeName']))
        df_summary['TypeCodeName'] = df_summary['TypeCode'].map(map_dict)
        df_summary['TypeCodeDetailName'] = df_summary['TypeCodeDetail'].map(map_dict)
        result['data'] = df_summary

    except Exception as e:
        logger.error(f'{traceback.format_exc()}')
        error_msg = f"{type(e).__name__}: {e}"
        result = {'code': 1, 'error_message': error_msg}

    # logger.info(result)
    logger.info(f'get_etf_segment_summary finish：{request_id}')
    return result


# 异步接口： 某个细分类别的列表数据 自定义时间段
def get_etf_segment_detail(request_id, start_date, end_date, type_code_detail):
    logger.info(f'start get_etf_segment_detail')
    logger.info(f'request_id: {request_id} start_date: {start_date} end_date: {end_date} type_code_detail:{type_code_detail}')
    # 异步接口 请求参数要加 exec_type字段（比如等于1 or True）

    result = {'code': 0}  # 异步处理必须返回字典类型  key: code, error_message（失败才有）

    try:
        engine = DbUtil.get_engine('jywinnet')

        # 基金列表 ---------------------------------------------------------------------
        df_eft_type_code = get_etf_type_code_all(engine)  # 覆盖全量分类
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)  # InnerCode,TypeCode,TypeCodeDetail
        df_eft_target = df_eft_target[df_eft_target['TypeCodeDetail'] == type_code_detail]
        logger.info(f'[TypeCodeDetail] df_eft_target: {len(df_eft_target)}')

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, EndDate, FloatShares
        df_share_latest = get_etf_share_latest(df_share, end_date)

        df_growth_rate = get_etf_growthrate(engine, end_date, start_date, df_share)  # InnerCode, EndDate, DailyGrowthRate
        df_nv_latest = get_etf_nv_latest(engine, end_date, df_share)  # InnerCode, UnitNV

        # 计算规模
        df_result = get_size(df_eft_target, df_share_latest, df_nv_latest)  # InnerCode,TypeCode,TypeCodeDetail, Size
        df_result['EndDate'] = end_date

        # 添加ETF代码和简称 SecuCode, ChiNameAbbr
        df_result = get_fund_info(engine, df_result)

        # 剔除上市日期大于区间起始日期的基金
        df_result_period = fund_filter(df_result, df_eft, start_date)
        logger.info(f'df_result_period: {len(df_result_period)}')

        e_date = (datetime.datetime.strptime(start_date, '%Y-%m-%d') - relativedelta(days=1)).strftime('%Y-%m-%d')
        df_share_latest_before = get_etf_share_latest(df_share, e_date)

        # 份额变动
        df_share_change = df_share_latest.merge(df_share_latest_before, on='InnerCode', how='left')
        # logger.info(df_share_change.sample(3))
        df_share_change = df_share_change.fillna(0)
        df_share_change['ShareChange'] = df_share_change['FloatShares_x'] - df_share_change['FloatShares_y']

        df_share_change = df_share_change[['InnerCode', 'ShareChange']]
        df = df_result_period.join(df_share_change.set_index('InnerCode'), on='InnerCode')

        # 收益率
        df_return = get_etf_return(df_growth_rate, start_date)
        df_detail = df.join(df_return.set_index('InnerCode'), on='InnerCode')
        df_detail['EndDate'] = pd.to_datetime(df_detail['EndDate'])
        logger.info(f'df_detail: {len(df_detail)}')

        result['data'] = df_detail

    except Exception as e:
        logger.error(f'{traceback.format_exc()}')
        error_msg = f"{type(e).__name__}: {e}"
        result = {'code': 1, 'error_message': error_msg}

    # logger.info(result)
    logger.info(f'get_etf_segment_detail finish：{request_id}')
    return result


if __name__ == '__main__':
    # shzq_etf_segment()
    # etf_segment_fund_detail_his_test()
    # shzq_etf_segment_his()
    request_id = '123'
    get_etf_segment_summary(request_id, '2021-03-31', '2024-03-31')
