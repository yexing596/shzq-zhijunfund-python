#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime

import numpy as np
from dateutil.relativedelta import relativedelta
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240201 SP7-ETF规模和份额
# 更新频率： 每日早上9点前更新截至当天的数据
# 范围：上市ETF基金 (以下两个条件取交集)
# 判断逻辑：1 jydb.MF_IssueAndListing where FundType=4 and ListedDate<=截止日期
#         2 基金已上市（MF_ListStatus.ChangeType=1 ,ChangeDate<=截止日期）且（不存在【4-终止上市】或者【4-终止上市】的日期大于截止日期）
# 规模=份额*净值

tn_output_total = 'SHZQ_ETF_SizeShareST'  # ETF规模和份额统计
tn_output_trend = 'SHZQ_ETF_SizeShareTrend'  # ETF规模和份额走势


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


# 获取基金份额  993-截止时点 (20240306 改为：996-日  EndShares字段改为 FloatShares)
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

    # 每个基金取最新份额
    df_share['rank'] = df_share.groupby('InnerCode')['EndDate'].rank(ascending=False, method='first')
    df_share = df_share[df_share['rank'] == 1]
    logger.info(f'[max_enddate] df_share: {len(df_share)}')

    # # 取时间大于上市日期的份额
    # df_share = df_share.join(df_eft.set_index('InnerCode'), on='InnerCode')
    # df_share = df_share[df_share['EndDate'] >= df_share['ListedDate']]
    # logger.info(f'[>=ListedDate] df_share: {len(df_share)}')

    # logger.info(df_share.head())
    df_share = df_share[['InnerCode', 'FloatShares']]
    return df_share


# 获取基金净值
def get_etf_nv(engine, end_date, df_share):
    fund_lst = str(tuple(df_share['InnerCode'])).replace(',)', ')')
    tn = 'jydb.MF_FundNetValueRe'
    # sql = f'''select InnerCode, TradingDay as EndDate, UnitNV
    #           from {tn}
    #           where InnerCode in {fund_lst} and TradingDay <= '{end_date}'
    # '''
    # df_nv = pd.read_sql(sql, engine)
    # df_nv = df_nv.drop_duplicates()
    # logger.info(f'df_nv: {len(df_nv)}')
    #
    # # 每个基金取最新净值
    # df_nv['rank'] = df_nv.groupby('InnerCode')['EndDate'].rank(ascending=False, method='first')
    # df_nv = df_nv[df_nv['rank'] == 1]
    # logger.info(f'[max_enddate] df_nv: {len(df_nv)}')

    sql = f'''select t1.InnerCode, t1.TradingDay as EndDate, t1.UnitNV 
              from {tn} t1
              inner join (select InnerCode, max(TradingDay) as TradingDay from {tn} 
                          where InnerCode in {fund_lst} and TradingDay <= '{end_date}'
                          group by InnerCode) t2 
              on t2.InnerCode=t1.InnerCode and t2.TradingDay=t1.TradingDay
    '''
    df_nv = pd.read_sql(sql, engine)
    df_nv = df_nv.drop_duplicates()
    logger.info(f'df_nv: {len(df_nv)}')
    # logger.info(df_nv.head())
    df_nv = df_nv[['InnerCode', 'UnitNV']]

    return df_nv


# 统计
def compute(df_share, df_nv):
    df = df_share.join(df_nv.set_index('InnerCode'), on='InnerCode')
    df['Size'] = df['FloatShares'] * df['UnitNV']
    size = df['Size'].sum()
    share = df['FloatShares'].sum()
    num = df['InnerCode'].drop_duplicates().count()
    logger.info(f'size: {size}')
    logger.info(f'share: {share}')
    logger.info(f'num: {num}')

    df = pd.DataFrame({'Size': [size], 'Share': [share], 'Number': [num]})
    return df


# 规模和份额走势计算
def compute_by_type(df_eft_target, df_share, df_nv):
    df = df_share.join(df_nv.set_index('InnerCode'), on='InnerCode')
    df['Size'] = df['FloatShares'] * df['UnitNV']

    df = df.join(df_eft_target.set_index('InnerCode'), on='InnerCode')
    df = df[['ETFTypeCode', 'FloatShares', 'Size']]
    df = df.groupby('ETFTypeCode').aggregate('sum').reset_index()
    df = df.rename(columns={'FloatShares': 'Share'})

    logger.info(f'df: {len(df)}')
    # logger.info(df.head())

    return df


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


def write_db_trend(df, end_date, table_name, delete_date=None):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        df['EndDate'] = end_date
        frequency = df['Frequency'].iloc[0]
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        if delete_date is None:
            sql_del = f'''delete from {table_name} where EndDate='{end_date}' and Frequency={frequency} '''
        else:
            sql_del = f'''delete from {table_name} where EndDate>'{delete_date}' and Frequency={frequency} '''

        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# ETF规模和份额统计
def etf_size_share_st(today):
    logger.info(f'etf_size_share_st --------------------------')

    run_day = str(today)
    logger.info(f'run_day: {run_day}')

    engine = DbUtil.get_engine('jywinnet')

    end_date = get_trading_day_last(engine, run_day)
    logger.info(f'end_date: {end_date}')

    try:
        df_eft = get_etf_fund(engine, end_date)
        df_share = get_etf_share(engine, end_date, df_eft)
        df_nv = get_etf_nv(engine, end_date, df_share)

        df = compute(df_share, df_nv)

        write_db(df, end_date, tn_output_total)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_size_share_st finish')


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
    logger.info(df_type_code)
    # logger.info(df_type_code.dtypes)

    return df_type_code


# 获取目标ETF类别的基金
def get_etf_target(engine, end_date, df_eft, df_eft_type_code):
    code_lst = str(tuple(df_eft_type_code['TypeCode'])).replace(',)', ')')
    tn = 'SHZQ_ETFTypeChange'
    sql = f'''select InnerCode, TypeCodeLevel1, TypeCodeLevel2 
              from {tn}
              where IfLatest=1 and (TypeCodeLevel1 in {code_lst} or TypeCodeLevel2 in {code_lst}) 
                and StartDate <= '{end_date}' and (EndDate is null or EndDate > '{end_date}')
    '''
    df_fund = pd.read_sql(sql, engine)
    df_fund = df_fund.drop_duplicates()
    logger.info(f'df_fund: {len(df_fund)}')

    # 类别转为一列
    df_fund['ETFTypeCode'] = df_fund.apply(
        lambda x: x['TypeCodeLevel2'] if x['TypeCodeLevel2'] in df_eft_type_code['TypeCode'].tolist() else x['TypeCodeLevel1'],
        axis=1).astype('int')
    df_fund = df_fund[['InnerCode', 'ETFTypeCode']]
    # logger.info(df_fund.dtypes)
    # logger.info(df_fund['TypeCode'])

    # 上市ETF
    df_fund = df_fund[df_fund['InnerCode'].isin(df_eft['InnerCode'])]
    logger.info(f'df_fund: {len(df_fund)}')

    return df_fund


# 存储中间数据，供测试使用
def save_middle_data(end_date, df_eft_target, df_share, df_nv):
    logger.info(f'save_middle_data ----------------------')

    df = df_share.join(df_nv.set_index('InnerCode'), on='InnerCode')
    df['Size'] = df['FloatShares'] * df['UnitNV']

    df = df.join(df_eft_target.set_index('InnerCode'), on='InnerCode')
    # EndDate, InnerCode， ETFTypeCode， Size， FloatShares， UnitNV
    df['EndDate'] = end_date

    # 入库 ---------------------------------
    table_name = 'SHZQ_ETF_SizeShareTrend_Middle'
    n = len(df)
    logger.info(f'[middle] df_db: {n}')
    if n > 0:
        engine = DbUtil.get_engine('jywinnet')
        # 删除旧数据
        sql_del = f'''delete from {table_name} where EndDate='{end_date}' '''

        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'[middle] old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'[middle] new_data write done')


# ETF规模和份额走势-日频
def etf_size_share_trend_daily(today):
    logger.info(f'etf_size_share_trend_daily -------------------------')
    engine = DbUtil.get_engine('jywinnet')
    frequency = 1  # 1-日频 2-周频 3-月频

    run_day = str(today)
    logger.info(f'run_day: {run_day}')

    end_date = get_trading_day_last(engine, run_day)
    logger.info(f'end_date: {end_date}')

    try:
        df_eft_type_code = get_etf_type_code(engine)
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, FloatShares
        df_nv = get_etf_nv(engine, end_date, df_share)  # InnerCode, UnitNV

        # save_middle_data(end_date, df_eft_target, df_share, df_nv)  # debug 仅供测试使用

        df = compute_by_type(df_eft_target, df_share, df_nv)
        df['Frequency'] = frequency

        write_db_trend(df, end_date, tn_output_trend)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_size_share_trend_daily finish')


# ETF规模和份额走势-周频
def etf_size_share_trend_weekly(today):
    logger.info(f'etf_size_share_trend_weekly -------------------------')
    engine = DbUtil.get_engine('jywinnet')
    frequency = 2  # 1-日频 2-周频 3-月频

    weekday = today.weekday()

    run_day = str(today)
    logger.info(f'run_day: {run_day}')

    trading_day = get_trading_day_last(engine, run_day)
    logger.info(f'trading_day: {trading_day}')

    # 运行日是周二-周六， EndDate取本周的上一交易日；入库时删除EndDate>上个周日的周频数据
    if weekday in [1, 2, 3, 4, 5]:
        end_date = trading_day
        last_week = pd.date_range(end=today, periods=1, freq='W')
        last_week = str(last_week.tolist()[0])[:10]
    else:
        last_week = pd.date_range(end=today, periods=2, freq='W')
        if weekday == 6:  # 运行日是周日， EndDate取本周的上一交易日
            end_date = trading_day
        else:
            end_date = str(last_week.tolist()[1])[:10]  # 运行日是周一， EndDate取上周日
        last_week = str(last_week.tolist()[0])[:10]  # 入库时删除EndDate>上上个周日的周频数据
    logger.info(f'last_week: {last_week}')

    # 上一交易日不在本周内，跳过不计算
    if trading_day <= last_week:
        logger.info(f'[skip] no_trading_day for this week')
        return None

    try:
        df_eft_type_code = get_etf_type_code(engine)
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, FloatShares
        df_nv = get_etf_nv(engine, end_date, df_share)  # InnerCode, UnitNV
        df = compute_by_type(df_eft_target, df_share, df_nv)
        df['Frequency'] = frequency

        write_db_trend(df, end_date, tn_output_trend, last_week)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_size_share_trend_weekly finish')


# ETF规模和份额走势-月频
def etf_size_share_trend_monthly(today):
    logger.info(f'etf_size_share_trend_monthly -------------------------')
    engine = DbUtil.get_engine('jywinnet')
    frequency = 3  # 1-日频 2-周频 3-月频

    run_day = str(today)
    logger.info(f'run_day: {run_day}')

    trading_day = get_trading_day_last(engine, run_day)
    logger.info(f'trading_day: {trading_day}')

    # 运行日是1号， EndDate取上月末日期；入库时删除EndDate>上上月末的月频数据
    if run_day.endswith('-01'):
        last_month = pd.date_range(end=today, periods=2, freq='M')
        end_date = str(last_month.tolist()[1])[:10]
        last_month = str(last_month.tolist()[0])[:10]
    # EndDate取本月上一交易日；入库时删除EndDate>上个月末的月频数据
    else:
        end_date = trading_day
        last_month = pd.date_range(end=today, periods=1, freq='M')
        last_month = str(last_month.tolist()[0])[:10]
        if run_day == last_month:
            last_month = pd.date_range(end=today, periods=2, freq='M')
            last_month = str(last_month.tolist()[0])[:10]
    logger.info(f'last_month: {last_month}')

    # 上一交易日不在本月内，跳过不计算
    if trading_day <= last_month:
        logger.info(f'[skip] no_trading_day for this month')
        return None

    try:
        df_eft_type_code = get_etf_type_code(engine)
        df_eft = get_etf_fund(engine, end_date)
        df_eft_target = get_etf_target(engine, end_date, df_eft, df_eft_type_code)

        df_share = get_etf_share(engine, end_date, df_eft_target)  # InnerCode, FloatShares
        df_nv = get_etf_nv(engine, end_date, df_share)  # InnerCode, UnitNV
        df = compute_by_type(df_eft_target, df_share, df_nv)
        df['Frequency'] = frequency

        write_db_trend(df, end_date, tn_output_trend, last_month)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())

    logger.info(f'etf_size_share_trend_monthly finish')


# ETF市场概览-日频的总规模总份额统计、日频/周频/月频的走势
def etf_size_share():
    today = datetime.date.today()
    # today = datetime.datetime.strptime('2023-04-04', '%Y-%m-%d').date()  # debug

    etf_size_share_st(today)
    etf_size_share_trend_daily(today)
    etf_size_share_trend_weekly(today)
    etf_size_share_trend_monthly(today)


# 数据初始化，跑历史数据
def etf_size_share_his():
    end = str(datetime.date.today())

    today_list = pd.date_range(start='2024-01-01', end=end, freq='D')
    for today in today_list:
        today = today.date()
        etf_size_share_st(today)

    today_list = pd.date_range(start='2023-11-02', end=end, freq='D')
    for today in today_list:
        today = today.date()
        etf_size_share_trend_daily(today)

    today_list = pd.date_range(start='2023-01-02', end=end, freq='W')
    for today in today_list:
        today = today.date() + relativedelta(days=1)
        etf_size_share_trend_weekly(today)
    etf_size_share_trend_weekly(datetime.date.today())

    today_list = pd.date_range(start='2021-01-01', end=end, freq='M')
    for today in today_list:
        today = today.date() + relativedelta(days=1)
        etf_size_share_trend_monthly(today)
    etf_size_share_trend_monthly(datetime.date.today())


# 20240510 重跑历史接口： ETF分类全量更新后，重跑规模份额趋势所有历史数据
def etf_size_share_trend_his():
    logger.info(f'start etf_size_share_trend_his')
    end = str(datetime.date.today())

    today_list = pd.date_range(start='2023-11-02', end=end, freq='D')
    for today in today_list:
        today = today.date()
        etf_size_share_trend_daily(today)

    today_list = pd.date_range(start='2023-01-02', end=end, freq='W')
    for today in today_list:
        today = today.date() + relativedelta(days=1)
        etf_size_share_trend_weekly(today)
    etf_size_share_trend_weekly(datetime.date.today())

    today_list = pd.date_range(start='2021-01-01', end=end, freq='M')
    for today in today_list:
        today = today.date() + relativedelta(days=1)
        etf_size_share_trend_monthly(today)
    etf_size_share_trend_monthly(datetime.date.today())

    logger.info(f'etf_size_share_trend_his finish')


if __name__ == '__main__':
    # etf_size_share()
    # etf_size_share_his()
    etf_size_share_trend_his()
