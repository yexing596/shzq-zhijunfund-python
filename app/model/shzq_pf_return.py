#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb

from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger

# 20250812 删除朝阳永续数据源
# 20250625 同类均值和排名的新版表的对应接口修改 get_pf_return_rolling

# 20250320
# 接口：get_pf_return_trend 私募基金-私募指数-收益率走势
# 接口：get_pf_size_trend   私募基金-私募分析-产品概览-基金规模

# 20240527 私募基金-收益页面相关接口  data_source 数据源: ’1‘-朝阳永续
# 20240712 接口增加数据源-私募代销库  data_source 数据源: ’3‘-代销
# 20241029 接口增加数据源-私募评价库  data_source 数据源: ’4‘-评价库
# 接口： get_pf_return_rolling 私募基金-私募分析-收益-滚动收益
# 接口： get_pf_return_period 私募基金-私募分析-收益-区间收益
# 接口： get_pf_return_and_distribution 私募基金-私募分析-收益-收益及分布
# 接口： get_pf_nv_return_his 私募基金-私募分析-收益-历史净值

# priv_fund 私募数据库
pf_fund_info = 'pf_fund_info'
pf_nav_re = 'pf_nav_re'
pf_nav_re_dx = 'pf_nav_re_dx'
pf_weekly_ret = 'pf_weekly_ret'  # 私募基金周收益
pf_monthly_ret = 'pf_monthly_ret'  # 私募基金月收益
pf_quarterly_ret = 'pf_quarterly_ret'  # 私募基金季收益
pf_yearly_ret = 'pf_yearly_ret'  # 私募基金年收益
pf_week_miss_rate = 'pf_week_miss_rate'
pf_interval_return = 'pf_interval_return'  # 私募区间收益和排名
pf_indicator_mean = 'pf_indicator_mean'  # 私募同类平均

# 同类均值和排名表-私排网分类
pf_ret_rank_monthly = 'pf_ret_rank_monthly'  # 私募基金月收益-同类排名
pf_ret_rank_quarterly = 'pf_ret_rank_quarterly'  # 私募基金季收益-同类排名
pf_ret_rank_yearly = 'pf_ret_rank_yearly'  # 私募基金年收益-同类排名
pf_ret_mean_monthly = 'pf_ret_mean_monthly'  # 私募基金月收益-同类均值
pf_ret_mean_quarterly = 'pf_ret_mean_quarterly'  # 私募基金季收益-同类均值
pf_ret_mean_yearly = 'pf_ret_mean_yearly'  # 私募基金年收益-同类均值

pf_type = 'pf_type'  # 基金分类常量表
pf_strategy_type_change = 'pf_strategy_type_change'  # 基金策略分类
pf_vol_type_change = 'pf_vol_type_change'  # 基金波动率分类

pf_index_weekly_quote = 'pf_index_weekly_quote'  # 20250320 私募指数周频收益率
pf_index_category = 'pf_index_category'  # 指数基日

# zyyx 朝阳永续数据库
t_fund_code_dx = 't_fund_code_dx'  # 代销
t_fund_info_dx = 't_fund_info_dx'  # 代销

# zhijunfund 数据库
index_monthly_ret = 'index_monthly_ret'
index_quarterly_ret = 'index_quarterly_ret'
index_yearly_ret = 'index_yearly_ret'
# index_indicators_week = 'index_indicators_week'  # 20250320 指数的收益率等指标（根据周频收益率来计算的）
index_daily_quote = 'index_daily_quote'  # 20250407 指数周频收益率通过该表的日频收益率计算

# PPW
ASSET = 'ASSET'  # 私募基金规模


# 20250331 SP13 私募接口：私募基金-私募分析-产品概览-基金规模
def get_pf_size_trend(fund_code, end_date, period):
    # fund_code：inner_code  因为入参名称必须在框架定义的范围内（model_api.py文件中）
    # period: "all"、"12", "24", "36", "60" [近1年、近2年、近3年、近5年、全部]
    logger.info('get_pf_size_trend ------------------')
    logger.info(f'inner_code:{fund_code} end_date:{end_date} period:{period}')
    end_date = pd.to_datetime(end_date)
    engine = DbUtil.get_engine('zhijunfund')

    sql = f'''select p_fund_id, fund_id, inner_code, fund_short_name, inception_date, performance_start_date
              from priv_fund.{pf_fund_info}
              where inner_code={fund_code} and isvalid=1
    '''
    df = pd.read_sql(sql, engine).drop_duplicates()
    logger.info(f'df: {len(df)}')
    if df.empty:
        logger.info(f'fund:{fund_code} not found in pf_fund_info')
        return {}

    # 获取 start_date
    if period == 'all':  # 开始运作日期pf_fund_info.performance_start_date”有值的，则计算时以该日期替代成立日期
        start_date = df['performance_start_date'].iloc[0]
        if pd.isna(start_date):
            start_date = df['inception_date'].iloc[0]
        start_date = pd.to_datetime(start_date)
    else:
        firstday_dict = get_firstday_period_dict(end_date)
        start_date = firstday_dict.get(period)
    logger.info(f'start_date: {start_date} end_date: {end_date}')

    p_fund_id = df['p_fund_id'].iloc[0]  # 主基金代码
    logger.info(f'p_fund_id: {p_fund_id}')

    cols = ['fund_id', 'inner_code', 'fund_short_name']
    # 查询子基金
    if pd.isna(p_fund_id):  # 无子基金
        df_fund = df[cols]
        df_fund['is_main'] = 1
    else:
        sql = f'''
              select p_fund_id, fund_id, inner_code, fund_short_name
              from priv_fund.{pf_fund_info}
              where p_fund_id='{p_fund_id}' and isvalid=1
        '''
        df_fund = pd.read_sql(sql, engine).drop_duplicates()
        df_fund['is_main'] = np.where(df_fund['p_fund_id'] == df_fund['fund_id'], 1, 0)
        df_fund = df_fund[cols + ['is_main']]
    logger.info(f'df_fund: {len(df_fund)}')

    # 查询规模数据
    fund_id_str = str(tuple(df_fund['fund_id'].drop_duplicates())).replace(',)', ')')
    sql = f'''select FUND_ID as fund_id, PRICE_DATE as end_date, ASSET_NET as asset_net
              from ppw.{ASSET}
              where FUND_ID in {fund_id_str} and ISVALID=1 and PRICE_DATE between '{start_date}' and '{end_date}'
    '''
    df_asset = pd.read_sql(sql, engine).drop_duplicates()
    logger.info(f'df_asset: {len(df_asset)}')
    if df_asset.empty:
        logger.info(f'ASSET_NET not found in ppw.ASSET')
        return {}

    # 基金排序：如当前基金非主代码的，主代码默认展示在最后方，其他份额基金按后方的编号排序（如A/B/C依次展示）
    # df_fund: fund_id, inner_code, fund_short_name, is_main, order
    df_fund['order'] = np.where(df_fund['inner_code'] == fund_code, 1, 0)
    df_fund.loc[(df_fund['order'] == 0) & (df_fund['is_main'] == 1), 'order'] = len(df_fund)
    df_tmp = df_fund[df_fund['order'] == 0]
    if not df_tmp.empty:
        df_fund_1 = df_fund[df_fund['order'] != 0]
        df_tmp['t'] = df_tmp['fund_short_name'].str[-1]  # 以简称最后一个字符进行排序
        df_tmp = df_tmp.sort_values('t').drop(columns='t')
        df_tmp['order'] = range(2, len(df_tmp) + 2)
        df_fund = df_fund_1.append(df_tmp).sort_values('order').reset_index(drop=True)

    df_fund = df_fund[df_fund['fund_id'].isin(df_asset['fund_id'])]
    df_fund = df_fund.sort_values('order')
    df_fund['order'] = range(1, len(df_fund) + 1)

    # df_asset = df_asset.join(df_fund.set_index('fund_id'), on='fund_id')
    # logger.info(f'df_asset: {len(df_asset)}')
    # 行转列
    df_asset = df_asset.pivot_table(index='end_date', columns='fund_id', values='asset_net')\
        .reset_index().rename_axis(columns=None)

    # 结果中如果有日期字段，需要强制改为日期类型，否则前端返回500
    df_asset['end_date'] = pd.to_datetime(df_asset['end_date'])

    result = {'df_fund': df_fund, 'df_asset': df_asset}
    return result


# 20250320 SP13 私募基金-私募指数-收益率走势
def get_pf_return_trend(index_code, benchmark_code, end_date, period):
    # period: "week"、"1","3","6","12","24","36","60","84","120","thisyear","year1","year2","year3","year4","year5"
    # 如果end_date是以2025开头的，year1就是2025-1=2024  year5=2025-5=2020

    logger.info('get_pf_return_trend ------------------')
    logger.info(f'index_code:{index_code} benchmark_code:{benchmark_code} end_date:{end_date} period:{period}')
    end_date = pd.to_datetime(end_date)
    engine = DbUtil.get_engine('zhijunfund')

    firstday_dict = get_firstday_period_dict(end_date)
    start_date = firstday_dict.get(period)
    if period.startswith('year'):
        end_date = start_date + pd.offsets.YearEnd()
    logger.info(f'start_date: {start_date} end_date: {end_date}')

    # 查询私募指数基日
    sql = f'''select base_date from priv_fund.{pf_index_category} where index_code='{index_code}'
    '''
    df_date = pd.read_sql(sql, engine)
    logger.info(f'df_date: {len(df_date)}')
    if df_date.empty:
        logger.info(f'base_date not found')
        return {}
    base_date = df_date['base_date'].iloc[0]
    logger.info(f'base_date: {base_date}')

    # 私募指数-收益率
    sql = f'''select end_date, growth_rate 
              from priv_fund.{pf_index_weekly_quote}
              where end_date between '{start_date}' and '{end_date}' and index_code='{index_code}'
    '''
    df_gr = pd.read_sql(sql, engine)
    logger.info(f'df_gr: {len(df_gr)}')

    # 趋势图起点日期：如起始日期是指数基日（成立以来），起点就是基日；如果是近N年，那就是近N年起始日期的前一个交易日/周
    # 基准和指数的日期要对齐
    start_date_weekly = df_gr['end_date'].min()
    logger.info(f'start_date_weekly: {start_date_weekly}')
    date_0 = get_trading_day_last_weekly(engine, start_date_weekly)
    logger.info(f'date_0: {date_0}')

    date_0 = max(date_0, base_date)
    logger.info(f'date_0: {date_0}')

    # 计算累计收益率
    df_gr = df_gr[df_gr['end_date'] > date_0]
    logger.info(f'df_gr: {len(df_gr)}')
    df_gr = df_gr.append(pd.DataFrame({'end_date': [date_0], 'growth_rate': [0.0]}))
    df_gr = df_gr.sort_values(by='end_date')
    df_gr['index_cum_return'] = (1 + df_gr['growth_rate']).cumprod() - 1

    # 基准指数-收益率
    # sql = f'''select EndDate as end_date, interval_return as growth_rate
    #           from {index_indicators_week}
    #           where EndDate between '{start_date}' and '{end_date}' and code='{benchmark_code}' and period='0p25'
    # '''
    sql = f'''select end_date, growth_rate
              from {index_daily_quote}
              where end_date > '{date_0}' and end_date <= '{end_date}' and index_code='{benchmark_code}'
    '''
    df_gr_bm_daily = pd.read_sql(sql, engine)
    logger.info(f'df_gr_bm_daily: {len(df_gr_bm_daily)}')

    # 计算基准周频收益率
    df_days_weekly = get_trading_days_weekly(engine, date_0, end_date)
    logger.info(f'df_days_weekly: {len(df_days_weekly)}')

    df_gr_bm_daily['weekend'] = np.where(df_gr_bm_daily['end_date'].isin(df_days_weekly['TradingDate']), 1, 0)
    df_gr_bm_daily = df_gr_bm_daily.sort_values('end_date')
    df_gr_bm_daily['key'] = df_gr_bm_daily['weekend'].cumsum()
    df_gr_bm_daily['key'] = df_gr_bm_daily['key'] - df_gr_bm_daily['weekend']

    df_gr_bm = df_gr_bm_daily.groupby('key')['growth_rate'].apply(lambda x: (1+x).product()-1)
    df_gr_bm.name = 'gr_weekly'
    df_gr_bm = df_gr_bm_daily.join(df_gr_bm, on='key')
    df_gr_bm = df_gr_bm[df_gr_bm['weekend'] == 1][['end_date', 'gr_weekly']].rename(
        columns={'gr_weekly': 'growth_rate'})

    df_gr_bm = df_gr_bm.append(pd.DataFrame({'end_date': [date_0], 'growth_rate': [0.0]}))
    # df_gr_bm = df_gr_bm[df_gr_bm['end_date'].isin(df_gr['end_date'])]
    logger.info(f'[weekly] df_gr_bm: {len(df_gr_bm)}')
    df_gr_bm = df_gr_bm.sort_values(by='end_date')
    df_gr_bm['index_cum_return'] = (1 + df_gr_bm['growth_rate']).cumprod() - 1

    cols = ['end_date', 'index_cum_return']
    r = {'index': df_gr[cols], 'benchmark': df_gr_bm[cols]}
    return r


# 获取上一个交易周
def get_trading_day_last_weekly(engine, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where TradingDate < '{today}' and SecuMarket=83 and IfTradingDay=1 and IfWeekEnd=1
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].iloc[0]

    return result


# 获取交易周日期
def get_trading_days_weekly(engine, start, end):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where TradingDate between '{start}' and '{end}' and SecuMarket=83 and IfTradingDay=1 and IfWeekEnd=1
    '''
    df_days_weekly = pd.read_sql(sql, engine)
    df_days_weekly = df_days_weekly.sort_values('TradingDate')
    return df_days_weekly


# 获取区间的开始日期
def get_firstday_period_dict(end_date):
    year = end_date.year

    firstday_dict = dict()
    firstday_dict['thisyear'] = pd.to_datetime(str(year) + '-01-01')
    firstday_dict['week'] = end_date - relativedelta(days=7) + relativedelta(days=1)
    # 近N个月
    for i in ["1", "3", "6", "12", "24", "36", "60", "84", "120"]:
        firstday_dict[i] = end_date - relativedelta(months=int(i)) + relativedelta(days=1)
    # 自然年
    for i in range(1, 6):
        firstday_dict[f'year{i}'] = pd.to_datetime(str(year-i) + '-01-01')

    return firstday_dict


# 私募基金-基金分析-收益-滚动收益接口 (参考自公募基金接口 get_rolling_returns)
def get_pf_return_rolling(fund_innercode, index_code, freq, end_date, category, data_source):
    # 20240724 data_source 为了与后端定义一致，类型改为字符串类型
    # data_source 数据源: ’3‘-代销  ’4‘-评价库
    # category 分类类型：1策略分类 2波动率分类
    logger.info(f'start get_pf_return_rolling')
    logger.info(f'fund_innercode:{fund_innercode} index_code:{index_code} end_date:{end_date}')
    logger.info(f'freq:{freq} data_source:{data_source} category:{category}')

    engine = DbUtil.get_engine('zhijunfund')

    # 获取基金分类
    fund_type = get_fund_type(engine, fund_innercode, end_date, category)
    logger.info(f'innercode: {fund_innercode} fund_type: {fund_type}')
    if fund_type is None:
        logger.info(f'[category={category}] fund_type not found: {fund_innercode}')
        return pd.DataFrame()

    # 20250625 评价库改为与公开库保持一致：增加了同类相关数据
    if freq == 'monthly':
        rolling_returns = get_monthly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date)
    elif freq == 'quarter':
        rolling_returns = get_quarterly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date)
    else:
        rolling_returns = get_yearly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date)

    logger.info(f'rolling_returns: {len(rolling_returns)}')
    # logger.info(rolling_returns)
    logger.info(f'get_pf_return_rolling finish')
    return rolling_returns


# 获取基金一级分类名称
def get_fund_type(engine, innercode, end_date, category):
    if category == 1:  # 策略分类 （20241126 yexing: category 为1表示朝阳永续-策略分类或私排网策略分类）
        # 20250812 data_source 3-代销 4-评价库 统一处理，都使用priv_fund.pf_type.category=3的数据
        sql = f'''
               select a.type_code_level1_name as type_name
               from priv_fund.{pf_strategy_type_change} a
               left join priv_fund.{pf_type} b on b.type_code = a.type_code_level1
               where a.innercode={innercode} and 
                 a.start_date<='{end_date}' and (a.end_date is null or a.end_date>'{end_date}')
                 and b.category=3
               limit 1
        '''
        df = pd.read_sql(sql, engine)
        if df.empty:
            fund_type = None
        else:
            fund_type = df['type_name'].iloc[0]
    else:  # 波动率分类
        sql = f'''
            select type_name 
            from priv_fund.{pf_type} 
            where category={category} and 
                type_code=(select type_code
                           from priv_fund.{pf_vol_type_change}
                           where innercode={innercode} and 
                             start_date<='{end_date}' and (end_date is null or end_date>'{end_date}')
                           limit 1
                          )
        '''
        df = pd.read_sql(sql, engine)
        if df.empty:
            fund_type = None
        else:
            fund_type = df['type_name'].iloc[0]

    return fund_type


def get_monthly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date):
    # 20250812 废弃老的朝阳永续同类排名和同类均值表 pf_monthly_ret_mean pf_monthly_ret_rank
    # 20250625 改为 left join 同类均值
    query = f"""
        select mt.*, mm.mean_return
        from (select mr.date as end_date, mr.year, mr.month, mr.monthly_return, mr.week_miss_rate, 
                mk.rank_num, mk.rank_all_num, mk.fund_type
                from priv_fund.{pf_monthly_ret} mr
                left join priv_fund.{pf_ret_rank_monthly} mk
                    on mr.innercode = mk.innercode
                    and mr.year = mk.year
                    and mr.month = mk.month
                    and mk.fund_type='{fund_type}'
                where mr.innercode = {fund_innercode} and mr.date <= '{end_date}'
                order by mr.date desc) mt
        left join priv_fund.{pf_ret_mean_monthly} mm  
        on mm.year = mt.year 
        and mm.month = mt.month
        and mm.fund_type = mt.fund_type
    """
    monthly_ret = pd.read_sql(query, engine)
    logger.info(f'monthly_ret: {len(monthly_ret)}')

    fund_monthly_ret = monthly_ret[['end_date', 'year', 'month', 'monthly_return', 'week_miss_rate',
                                    'rank_num', 'rank_all_num', 'mean_return']]
    fund_monthly_ret = fund_monthly_ret.sort_values(by='end_date', ascending=False)
    # logger.info(fund_monthly_ret)
    fund_monthly_ret = fund_monthly_ret.rename(columns={'mean_return': f'同类平均({fund_type})'})
    if fund_monthly_ret.empty:
        return pd.DataFrame()

    max_date = fund_monthly_ret['end_date'].max()
    max_date = get_month_end_date(max_date)
    query = f"""
        select year, month, monthly_return as '{index_code}'
        from {index_monthly_ret}
        where index_code = '{index_code}' and end_date <= '{max_date}'
        order by end_date desc
    """
    index_return = pd.read_sql(query, engine)
    logger.info(f'index_return: {len(index_return)}')

    fund_monthly_ret = fund_monthly_ret.merge(index_return, on=['year', 'month'], how='left')
    fund_monthly_ret['同类排名'] = fund_monthly_ret['rank_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x))) \
                               + '|' \
                               + fund_monthly_ret['rank_all_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x)))
    fund_monthly_ret['date'] = fund_monthly_ret['year'].apply(lambda x: str(int(x))) \
                               + '-' \
                               + fund_monthly_ret['month'].apply(lambda x: str(int(x)))
    fund_monthly_ret.loc[fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.25) &
                         (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.5) &
                         (fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_monthly_ret.loc[(fund_monthly_ret['rank_num'] / fund_monthly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_monthly_ret = fund_monthly_ret.drop(['end_date', 'year', 'month', 'rank_num', 'rank_all_num'], axis=1)
    fund_monthly_ret = fund_monthly_ret.rename(columns={'monthly_return': '阶段涨幅',
                                                        '000300': '沪深300',
                                                        'H11001': '中证全债',
                                                        'quartile': '四分位排名',
                                                        'week_miss_rate': '数据缺失率'})
    fund_monthly_ret = fund_monthly_ret.set_index('date')
    rolling_returns = fund_monthly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())

    return rolling_returns


# def get_quarterly_rolling_returns_ppw(engine, fund_innercode, index_code, end_date):
#     query = f"""
#
#         select date as end_date, year, quarter, quarterly_return, week_miss_rate
#         from priv_fund.{pf_quarterly_ret}
#         where innercode = {fund_innercode} and date <= '{end_date}'
#         order by date desc
#     """
#
#     quarterly_ret = pd.read_sql(query, engine)
#     logger.info(f'quarterly_ret: {len(quarterly_ret)}')
#
#     if quarterly_ret.empty:
#         return pd.DataFrame()
#
#     max_date = quarterly_ret['end_date'].max()
#     max_date = get_quarter_end_date(max_date)
#     query = f"""
#         select year, quarter, quarterly_return as '{index_code}'
#         from {index_quarterly_ret}
#         where index_code = '{index_code}' and end_date <= '{max_date}'
#         order by end_date desc
#     """
#     index_return = pd.read_sql(query, engine)
#     logger.info(f'index_return: {len(index_return)}')
#
#     fund_quarterly_ret = quarterly_ret.merge(index_return, on=['year', 'quarter'], how='left')
#     fund_quarterly_ret['date'] = fund_quarterly_ret['year'].apply(lambda x: str(int(x))) \
#                                  + '-' \
#                                  + fund_quarterly_ret['quarter'].apply(lambda x: str(int(x)))
#
#     fund_quarterly_ret = fund_quarterly_ret.drop(['end_date', 'year', 'quarter'], axis=1)
#     fund_quarterly_ret = fund_quarterly_ret.rename(columns={'quarterly_return': '阶段涨幅',
#                                                             '000300': '沪深300',
#                                                             'H11001': '中证全债',
#                                                             'week_miss_rate': '数据缺失率'})
#     fund_quarterly_ret = fund_quarterly_ret.set_index('date')
#     rolling_returns = fund_quarterly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
#
#     # 20241126 增加同类相关数据，配合前端，值全部置空
#     df2 = pd.DataFrame({'fund_type': ['同类平均()', '同类排名', '四分位排名']})
#     rolling_returns = rolling_returns.join(df2.set_index('fund_type'), on='fund_type', how='outer')
#     rolling_returns = rolling_returns.reset_index(drop=True)
#     # 配合前端调整顺序：倒数第三行和倒数第四行交换位置
#     n = len(rolling_returns)
#     if n >= 4:
#         temp_df = rolling_returns.iloc[[n-4, n-3]].copy()
#         temp_df = temp_df.iloc[[1, 0]]  # 交换这两行的位置
#         rolling_returns.iloc[n-4:n-2] = temp_df.values
#
#     rolling_returns = dict(rolling_returns)
#     rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
#     rolling_returns['sort'] = list(rolling_returns.keys())
#     return rolling_returns


def get_quarterly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date):
    # 20250812 废弃老的朝阳永续同类排名和同类均值表 pf_quarterly_ret_mean pf_quarterly_ret_rank
    # 20250625 改为 left join 同类均值
    query = f"""
            select mt.*, mm.mean_return
            from (select mr.date as end_date, mr.year, mr.quarter, mr.quarterly_return, mr.week_miss_rate,
                    mk.rank_num, mk.rank_all_num, mk.fund_type
                    from priv_fund.{pf_quarterly_ret} mr
                    left join priv_fund.{pf_ret_rank_quarterly} mk
                        on mr.innercode = mk.innercode
                        and mr.year = mk.year
                        and mr.quarter = mk.quarter
                        and mk.fund_type='{fund_type}'
                    where mr.innercode = {fund_innercode} and mr.date <= '{end_date}'
                    order by mr.date desc) mt
            left join priv_fund.{pf_ret_mean_quarterly} mm
            on mm.year = mt.year
            and mm.quarter = mt.quarter
            and mm.fund_type = mt.fund_type
        """

    quarterly_ret = pd.read_sql(query, engine)
    logger.info(f'quarterly_ret: {len(quarterly_ret)}')

    fund_quarterly_ret = quarterly_ret[['end_date', 'year', 'quarter', 'quarterly_return', 'week_miss_rate',
                                        'rank_num', 'rank_all_num', 'mean_return']]
    fund_quarterly_ret = fund_quarterly_ret.sort_values(by='end_date', ascending=False)
    fund_quarterly_ret = fund_quarterly_ret.rename(columns={'mean_return': f'同类平均({fund_type})'})
    if fund_quarterly_ret.empty:
        return pd.DataFrame()

    max_date = fund_quarterly_ret['end_date'].max()
    max_date = get_quarter_end_date(max_date)
    query = f"""
        select year, quarter, quarterly_return as '{index_code}'
        from {index_quarterly_ret}
        where index_code = '{index_code}' and end_date <= '{max_date}'
        order by end_date desc
    """
    index_return = pd.read_sql(query, engine)
    logger.info(f'index_return: {len(index_return)}')

    fund_quarterly_ret = fund_quarterly_ret.merge(index_return, on=['year', 'quarter'], how='left')
    fund_quarterly_ret['同类排名'] = fund_quarterly_ret['rank_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x))) \
                                 + '|' \
                                 + fund_quarterly_ret['rank_all_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x)))
    fund_quarterly_ret['date'] = fund_quarterly_ret['year'].apply(lambda x: str(int(x))) \
                                 + '-' \
                                 + fund_quarterly_ret['quarter'].apply(lambda x: str(int(x)))

    fund_quarterly_ret.loc[fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.25) &
                           (fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.5) &
                           (fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_quarterly_ret.loc[(fund_quarterly_ret['rank_num'] / fund_quarterly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_quarterly_ret = fund_quarterly_ret.drop(['end_date', 'year', 'quarter', 'rank_num', 'rank_all_num'], axis=1)
    fund_quarterly_ret = fund_quarterly_ret.rename(columns={'quarterly_return': '阶段涨幅',
                                                            '000300': '沪深300',
                                                            'H11001': '中证全债',
                                                            'quartile': '四分位排名',
                                                            'week_miss_rate': '数据缺失率'})
    fund_quarterly_ret = fund_quarterly_ret.set_index('date')
    rolling_returns = fund_quarterly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


def get_yearly_rolling_returns(engine, fund_innercode, fund_type, index_code, end_date):
    # 20250812 废弃老的朝阳永续同类排名和同类均值表 pf_quarterly_ret_mean pf_quarterly_ret_rank
    # 20250625 改为 left join 同类均值
    query = f"""
            select mt.*, mm.mean_return
            from (select mr.date as end_date, mr.year, mr.yearly_return, mr.week_miss_rate, 
                    mk.rank_num, mk.rank_all_num, mk.fund_type
                    from priv_fund.{pf_yearly_ret} mr
                    left join priv_fund.{pf_ret_rank_yearly} mk
                        on mr.innercode = mk.innercode
                        and mr.year = mk.year
                        and mk.fund_type='{fund_type}'
                    where mr.innercode = {fund_innercode} and mr.date <= '{end_date}'
                    order by mr.date desc) mt 
            left join priv_fund.{pf_ret_mean_yearly} mm 
            on mm.year = mt.year 
            and mm.fund_type = mt.fund_type
        """

    yearly_ret = pd.read_sql(query, engine)
    logger.info(f'yearly_ret: {len(yearly_ret)}')

    fund_yearly_ret = yearly_ret[['end_date', 'year', 'yearly_return', 'week_miss_rate',
                                  'rank_num', 'rank_all_num', 'mean_return']]
    fund_yearly_ret = fund_yearly_ret.sort_values(by='end_date', ascending=False)
    fund_yearly_ret = fund_yearly_ret.rename(columns={'mean_return': f'同类平均({fund_type})'})
    if fund_yearly_ret.empty:
        return pd.DataFrame()

    max_date = fund_yearly_ret['end_date'].max()
    max_date = get_year_end_date(max_date)
    query = f"""
        select year, yearly_return as '{index_code}'
        from {index_yearly_ret}
        where index_code = '{index_code}' and end_date <= '{max_date}'
        order by end_date desc
    """
    index_return = pd.read_sql(query, engine)
    logger.info(f'index_return: {len(index_return)}')

    fund_yearly_ret = fund_yearly_ret.merge(index_return, on='year', how='left')
    fund_yearly_ret['同类排名'] = fund_yearly_ret['rank_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x))) \
                              + '|' \
                              + fund_yearly_ret['rank_all_num'].apply(lambda x: '--' if pd.isna(x) else str(int(x)))
    fund_yearly_ret.loc[fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.25, 'quartile'] = 4
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.25) &
                        (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.5), 'quartile'] = 3
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.5) &
                        (fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] <= 0.75), 'quartile'] = 2
    fund_yearly_ret.loc[(fund_yearly_ret['rank_num'] / fund_yearly_ret['rank_all_num'] > 0.75), 'quartile'] = 1
    fund_yearly_ret = fund_yearly_ret.drop(['end_date', 'rank_num', 'rank_all_num'], axis=1)
    fund_yearly_ret = fund_yearly_ret.rename(columns={'yearly_return': '阶段涨幅',
                                                      '000300': '沪深300',
                                                      'H11001': '中证全债',
                                                      'quartile': '四分位排名',
                                                      'week_miss_rate': '数据缺失率'})
    fund_yearly_ret['year'] = fund_yearly_ret['year'].astype('str')
    fund_yearly_ret = fund_yearly_ret.set_index('year')
    rolling_returns = fund_yearly_ret.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


# 私募基金-基金分析-收益-区间收益接口 (参考自公募基金接口 cal_first_page_rev_stat)
# 数据包括：该基金、同类平均(基金类型)、指数、同类排名、四分位排名
def get_pf_return_period(fund_innercode, index_code, end_date, category, data_source):
    # data_source 数据源: 3代销库 4评价库
    # category 分类类型：1策略分类 2波动率分类
    logger.info(f'start get_pf_return_period')
    logger.info(f'fund_innercode:{fund_innercode} index_code:{index_code} end_date:{end_date}')
    logger.info(f'data_source:{data_source} category:{category}')

    engine = DbUtil.get_engine('zhijunfund')

    fund_periods = get_fund_period(engine, fund_innercode, end_date, data_source)
    if len(fund_periods) == 0:
        return pd.DataFrame()

    # 此处只用到 成立以来
    start = fund_periods[fund_periods['period_name'] == 'since_founded']['start_date'].iloc[0]
    end = fund_periods[fund_periods['period_name'] == 'since_founded']['end_date'].iloc[0]
    logger.info(f'start: {start}  end: {end}')

    # 指数收益率
    index_return_all = calculate_index_return_by_period(engine, index_code, start, end)
    logger.info(f'index_return_all: {index_return_all}')

    # 获取私募基金相应分类下的区间收益和排名
    fund_return = get_fund_interval_return_by_date(engine, fund_innercode, end_date, category)
    logger.info(f'fund_return: {len(fund_return)}')
    if fund_return.empty:
        return pd.DataFrame()

    fund_type = fund_return['fund_type'].iloc[0]
    date = fund_return['end_date'].iloc[0]

    # 指数收益
    index_returns = get_index_indicator_by_date(engine, index_code, 'interval_return', date)
    logger.info(f'index_returns: {len(index_returns)}')

    index_returns = index_returns[~index_returns['period'].isin(['24'])]
    index_column_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                         '12': 'interval_return_12', '36': 'interval_return_36', '60': 'interval_return_60',
                         '0': 'interval_return_thisyear', '0p25': 'interval_return_week', '84': 'interval_return_84',
                         '120': 'interval_return_120'}
    index_returns['interval_type'] = index_returns['period'].map(index_column_dict)
    index_returns = index_returns.rename(columns={'interval_return': index_code})
    index_returns = index_returns.set_index('interval_type')[[index_code]].T.reset_index()
    index_returns = index_returns.rename(columns={'index': 'fund_type'})
    index_returns['interval_return_all'] = index_return_all

    # 私募同类平均
    fund_ret_avg = get_indicator_mean_by_date(engine, fund_type, 'interval_return', date, category, data_source)
    logger.info(f'fund_ret_avg: {len(fund_ret_avg)}')

    fund_ret_avg = fund_ret_avg[~fund_ret_avg['period'].isin(['24'])]
    column_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                   '12': 'interval_return_12', '36': 'interval_return_36', '60': 'interval_return_60',
                   '84': 'interval_return_84', '120': 'interval_return_120',
                   'thisyear': 'interval_return_thisyear', 'week': 'interval_return_week'}
    fund_ret_avg['interval_type'] = fund_ret_avg['period'].map(column_dict)
    fund_ret_avg = fund_ret_avg.rename(columns={'interval_return': f'同类平均({fund_type})'})
    fund_ret_avg = fund_ret_avg.set_index('interval_type')[[f'同类平均({fund_type})']].T.reset_index()
    fund_ret_avg = fund_ret_avg.rename(columns={'index': 'fund_type'})

    indicator_columns = ['interval_return_1', 'interval_return_3', 'interval_return_6', 'interval_return_12',
                         'interval_return_36', 'interval_return_60', 'interval_return_84', 'interval_return_120',
                         'interval_return_thisyear', 'interval_return_week']
    # 同类排名
    fund_ranking = fund_return[np.setdiff1d(fund_return.columns.tolist(), indicator_columns)]
    fund_ranking = fund_ranking.replace({None: np.nan})
    ranking = pd.DataFrame()
    periods = [1, 3, 6, 12, 36, 60, 84, 120, 'week', 'thisyear']
    for p in periods:
        ranking[f'interval_return_{p}'] = fund_ranking[f'rank_{p}'].apply(lambda x: '--' if pd.isna(x) else str(int(x)))\
                                          + '|' \
                                          + fund_ranking[f'rank_all_num_{p}'].apply(lambda x: '--' if pd.isna(x) else str(int(x)))
        ranking.loc[ranking[f'interval_return_{p}'] == '--|--', f'interval_return_{p}'] = np.nan
    ranking['fund_type'] = '同类排名'

    # 四分位排名
    quartile = pd.DataFrame()
    for p in periods:
        quartile[f'quartile_{p}'] = fund_ranking[f'rank_{p}'] / fund_ranking[f'rank_all_num_{p}']
        quartile.loc[quartile[f'quartile_{p}'] <= 0.25, f'interval_return_{p}'] = 4
        quartile.loc[(quartile[f'quartile_{p}'] > 0.25) & (quartile[f'quartile_{p}'] <= 0.5), f'interval_return_{p}'] = 3
        quartile.loc[(quartile[f'quartile_{p}'] > 0.5) & (quartile[f'quartile_{p}'] <= 0.75), f'interval_return_{p}'] = 2
        quartile.loc[quartile[f'quartile_{p}'] > 0.75, f'interval_return_{p}'] = 1
    quartile = quartile[indicator_columns]
    quartile['fund_type'] = '四分位排名'

    # 该基金
    fund_return = fund_return[indicator_columns + ['interval_return_all']]
    fund_return['fund_type'] = '该基金'

    # 20240605 增加缺失率数据
    df_miss_rate = get_week_miss_rate(engine, fund_innercode, end_date, category)
    logger.info(f'df_miss_rate: {len(df_miss_rate)}')
    column_dict = {'week_miss_rate_1': 'interval_return_1', 'week_miss_rate_3': 'interval_return_3',
                   'week_miss_rate_6': 'interval_return_6', 'week_miss_rate_12': 'interval_return_12',
                   'week_miss_rate_36': 'interval_return_36', 'week_miss_rate_60': 'interval_return_60',
                   'week_miss_rate_84': 'interval_return_84', 'week_miss_rate_120': 'interval_return_120',
                   'week_miss_rate_thisyear': 'interval_return_thisyear', 'week_miss_rate_week': 'interval_return_week',
                   'week_miss_rate_all': 'interval_return_all'
                   }
    df_miss_rate = df_miss_rate.rename(columns=column_dict)
    if df_miss_rate.empty:
        df_miss_rate.loc[0] = [np.NaN] * len(df_miss_rate.columns)  # 20240621 占位
    df_miss_rate['fund_type'] = '数据缺失率'
    logger.info(f'df_miss_rate: {len(df_miss_rate)}')
    # logger.info(df_miss_rate)

    # 合并
    ss = pd.concat([fund_return, df_miss_rate, fund_ret_avg, index_returns, ranking, quartile])
    ss = ss.reset_index(level=0, drop=True)

    out = ss[['fund_type', 'interval_return_all'] + indicator_columns]
    out = out.set_index('fund_type').T
    out.loc[out['该基金'].isnull(), f'同类平均({fund_type})'] = None
    out.loc[out['该基金'].isnull(), index_code] = None
    out = out.T.reset_index()
    logger.info(f'out: {len(out)}')
    logger.info(f'get_pf_return_period finish')

    return out


def get_week_miss_rate(engine, innercode, end_date, category):
    query = f"""
        SELECT week_miss_rate_week, week_miss_rate_1, week_miss_rate_3, week_miss_rate_6, week_miss_rate_thisyear, 
            week_miss_rate_12, week_miss_rate_36, week_miss_rate_60, week_miss_rate_84, week_miss_rate_120,
            week_miss_rate_all
        from priv_fund.{pf_week_miss_rate}
        where innercode = {innercode} and end_date = '{end_date}' and category={category}
    """
    df = pd.read_sql(query, engine)
    return df


def get_indicator_mean_by_date(engine, fund_type, indicator, end_date, category, data_source):
    # 表中source字段 1: 朝阳永续  2: 代销  3: 私募排排网
    map_dict = {'3': 2, '4': 3}
    source = map_dict.get(data_source)
    query = f"""
        select fund_type, {indicator}, period
        from priv_fund.{pf_indicator_mean}
        where fund_type = '{fund_type}' and end_date = '{end_date}' and category={category} and source={source}
    """
    df = pd.read_sql(query, engine)
    return df


def get_index_indicator_by_date(engine, index_code, indicator, end_date):
    query = f"""
        select code as index_code, {indicator}, period
        from index_indicators
        where EndDate = '{end_date}' and code = '{index_code}'
    """
    df = pd.read_sql(query, engine)
    return df


# 指定日期或之前最新的数据
def get_fund_interval_return_by_date(engine, innercode, end_date, category):
    query = f"""
        SELECT innercode, end_date, interval_return_week, interval_return_thisyear, 
            interval_return_1, interval_return_3, interval_return_6, interval_return_12, interval_return_36, 
            interval_return_60, interval_return_84, interval_return_120, interval_return_all,
            rank_week, rank_thisyear, rank_1, rank_3, rank_6, rank_12, rank_36, rank_60, rank_84, rank_120, 
            rank_all_num_week, rank_all_num_thisyear, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, 
            rank_all_num_36, rank_all_num_60, rank_all_num_84, rank_all_num_120, fund_type
        FROM priv_fund.{pf_interval_return}
        where innercode = {innercode} and end_date <= '{end_date}' and category={category}
        order by end_date desc 
        limit 1
    """
    data = pd.read_sql(query, engine)
    return data


def calculate_index_return_by_period(engine, index_code, start_date, end_date):
    query = """
        select i.end_date, i.close
        from index_daily_quote i join (
        select max(end_date) end_date
        from index_daily_quote
        where index_code = '{index_code}'
        and end_date < '{start_date}') d 
        on i.end_date = d.end_date
        where i.index_code = '{index_code}'

        union 

        select i.end_date, i.close
        from index_daily_quote i join (
        select max(end_date) end_date
        from index_daily_quote
        where index_code = '{index_code}'
        and end_date <= '{end_date}') d 
        on i.end_date = d.end_date
        where i.index_code = '{index_code}'
    """.format(index_code=index_code, start_date=start_date, end_date=end_date)
    data = pd.read_sql(query, engine)
    index_return = data['close'].iloc[-1] / data['close'].iloc[0] - 1
    return index_return


def get_fund_period(engine, fund_innercode, end_date, data_source):
    end_date = pd.to_datetime(end_date)

    fund_start_date = get_fund_start_date(engine, fund_innercode, data_source)
    if fund_start_date is None:
        logger.info(f'fund_start_date not found: {fund_innercode}')
        return {}

    df_weekly_return = get_fund_weekly_return(engine, fund_innercode, fund_start_date, end_date)
    if df_weekly_return.empty:
        logger.info(f'df_weekly_return empty: {fund_innercode}')
        return {}

    nv_start_date = df_weekly_return['end_date'].iloc[0]
    # start_date = max(fund_start_date, nv_start_date) + relativedelta(days=1)
    start_date = max(fund_start_date, nv_start_date)
    end_date = df_weekly_return['end_date'].iloc[-1]

    # year_start = max(pd.to_datetime(datetime.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    # one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    # three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    # six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    # one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    # three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    # five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    # seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
    # ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
    # fund_periods = pd.DataFrame({
    #     'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
    #                     'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
    #     'start_date': [start_date, year_start, one_month, three_month, six_month,
    #                    one_year, three_years, five_years, seven_years, ten_years],
    #     'end_date': [end_date] * 10
    # })

    fund_periods = pd.DataFrame({'period_name': ['since_founded'], 'start_date': [start_date], 'end_date': [end_date]})

    return fund_periods


def get_fund_weekly_return(engine, innercode, start_date, end_date):
    query = f'''
        select innercode, date as end_date, complexnv, weekly_return
        from priv_fund.{pf_weekly_ret}
        where innercode={innercode} and date between '{start_date}' and '{end_date}'
        order by date
    '''
    fund_weekly_return = pd.read_sql(query, engine)
    return fund_weekly_return


# 基金成立日期
def get_fund_start_date(engine, innercode, data_source):
    # if data_source == '1':
    #     sql = f'''select foundation_date from zyyx.{t_fund_info} where fund_id = {innercode}'''
    #     df = pd.read_sql(sql, engine)
    #     df = df.drop_duplicates().dropna()
    if data_source == '4':  # 评价库
        sql = f'''select inception_date as foundation_date from priv_fund.{pf_fund_info} 
                  where inner_code={innercode} and isvalid=1'''
        df = pd.read_sql(sql, engine)
        df = df.drop_duplicates().dropna()
    else:  # 3-代销库
        sql = f'''select effectdate as foundation_date from zyyx.{t_fund_info_dx} 
                  where prod_code = (select prod_code from zyyx.{t_fund_code_dx} where innercode = {innercode})
        '''
        df = pd.read_sql(sql, engine)
        df = df.drop_duplicates().dropna()
        # 如果找不到成立日期，取最小净值日期作为成立日期
        if df.empty :
            sql = f'''select min(price_date) as foundation_date
                      from priv_fund.{pf_nav_re_dx}
                      where innercode={innercode}
            '''
            df = pd.read_sql(sql, engine)
        df['foundation_date'] = pd.to_datetime(df['foundation_date'])

    if df.empty:
        start_date = None
    else:
        start_date = df['foundation_date'].iloc[0]
    return start_date


# 私募基金-基金分析-收益-收益及分布 (参考自公募基金接口 get_fund_return_and_distribution)
def get_pf_return_and_distribution(fund_innercode, index_code, start_date, end_date, data_source):
    # data_source 数据源: 1朝阳永续 3代销库 4评价库 [使用表没有变化，故该接口无需对该参数进行特殊处理]
    logger.info(f'start get_pf_return_and_distribution')
    logger.info(f'fund_innercode:{fund_innercode} index_code:{index_code} data_source:{data_source}')
    logger.info(f'start_date:{start_date} end_date:{end_date}')

    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    engine = DbUtil.get_engine('zhijunfund')

    fund_index_monthly_return = get_fund_and_index_monthly_return(engine, fund_innercode, index_code, start_date, end_date)
    logger.info(f'fund_index_monthly_return: {len(fund_index_monthly_return)}')
    fund_index_quarterly_return = get_fund_and_index_quarterly_return(engine, fund_innercode, index_code, start_date, end_date)
    logger.info(f'fund_index_quarterly_return: {len(fund_index_quarterly_return)}')
    fund_index_yearly_return = get_fund_and_index_yearly_return(engine, fund_innercode, index_code, start_date, end_date)
    logger.info(f'fund_index_yearly_return: {len(fund_index_yearly_return)}')

    if not fund_index_monthly_return.empty:
        return_distribution = get_return_distribution(fund_index_monthly_return,
                                                      fund_index_quarterly_return, fund_index_yearly_return)
        logger.info(f'return_distribution: {len(return_distribution)}')
        return_distribution_by_zero = get_return_distribution_by_zero([
            fund_index_monthly_return, fund_index_quarterly_return, fund_index_yearly_return])

        result = {'fund_index_monthly_return': fund_index_monthly_return,
                  'fund_index_quarter_return': fund_index_quarterly_return,
                  'fund_index_annual_return': fund_index_yearly_return,
                  'return_distribution': return_distribution,
                  'return_distribution_by_zero': return_distribution_by_zero}
    else:
        result = pd.DataFrame()

    logger.info(f'result: {len(result)}')
    logger.info(f'get_pf_return_and_distribution finish')
    return result


def get_return_distribution_by_zero(fund_index_return):
    period_list = ['monthly', 'quarter', 'annual']
    return_distribution_zero = {}

    for period, fund_index_period_return in zip(period_list, fund_index_return):
        fund_lower_than_zero_num = len(fund_index_period_return[fund_index_period_return[f'fund_{period}_return'] <= 0])
        fund_higher_than_zero_num = len(fund_index_period_return[fund_index_period_return[f'fund_{period}_return'] > 0])
        index_lower_than_zero_num = len(fund_index_period_return[fund_index_period_return[f'index_{period}_return'] <= 0])
        index_higher_than_zero_num = len(fund_index_period_return[fund_index_period_return[f'index_{period}_return'] > 0])
        total_num = len(fund_index_period_return)
        fund_lower_than_zero_ratio = fund_lower_than_zero_num / total_num
        fund_higher_than_zero_ratio = fund_higher_than_zero_num / total_num
        index_lower_than_zero_rato = index_lower_than_zero_num / total_num
        index_higher_than_zero_ratio = index_higher_than_zero_num / total_num

        return_distribution_by_zero = pd.DataFrame(
            {'fund_lower_than_zero_num': [fund_lower_than_zero_num],
             'fund_higher_than_zero_num': [fund_higher_than_zero_num],
             'index_lower_than_zero_num': [index_lower_than_zero_num],
             'index_higher_than_zero_num': [index_higher_than_zero_num],
             'fund_lower_than_zero_ratio': [fund_lower_than_zero_ratio],
             'fund_higher_than_zero_ratio': [fund_higher_than_zero_ratio],
             'index_lower_than_zero_ratio': [index_lower_than_zero_rato],
             'index_higher_than_zero_ratio': [index_higher_than_zero_ratio]})

        return_distribution_zero[period] = return_distribution_by_zero

    return return_distribution_zero


def get_return_distribution(fund_and_index_monthly_return, fund_index_quarter_return, fund_index_annual_return):
    fund_monthly_return = (100 * fund_and_index_monthly_return['fund_monthly_return']).tolist()
    index_monthly_return = (100 * fund_and_index_monthly_return['index_monthly_return']).tolist()
    fund_quarter_return = (100 * fund_index_quarter_return['fund_quarter_return']).tolist()
    index_quarter_return = (100 * fund_index_quarter_return['index_quarter_return']).tolist()
    fund_annual_return = (100 * fund_index_annual_return['fund_annual_return']).tolist()
    index_annual_return = (100 * fund_index_annual_return['index_annual_return']).tolist()

    fund_returns = [fund_monthly_return, fund_quarter_return, fund_annual_return]
    index_returns = [index_monthly_return, index_quarter_return, index_annual_return]

    intervals = ['monthly', 'quarter', 'annual']
    return_distributions = {}

    for j in range(3):
        interval = intervals[j]

        fund_return = fund_returns[j]
        index_return = index_returns[j]
        returns = fund_return + index_return

        num_bin = 8
        bin_range = np.int((np.int(np.abs(np.min(returns)) + np.abs(np.max(returns))) + 1) / num_bin) + 1
        bin_lims = np.array([np.int(np.min(returns)) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
        hist1_num, _ = np.histogram(fund_return, bins=bin_lims)
        hist2_num, _ = np.histogram(index_return, bins=bin_lims)
        hist1 = hist1_num / hist1_num.sum()
        hist2 = hist2_num / hist2_num.sum()

        last_loc_notzero = None  # 倒数第几个开始不为0
        for i in np.arange(num_bin) + 1:
            if hist1[num_bin - i] != 0 or hist2[num_bin - i] != 0:
                last_loc_notzero = i
                break

        if last_loc_notzero != 1:
            hist1 = hist1[: - last_loc_notzero + 1]
            hist2 = hist2[: - last_loc_notzero + 1]
            hist1_num = hist1_num[: - last_loc_notzero + 1]
            hist2_num = hist2_num[: - last_loc_notzero + 1]
            bin_lims = bin_lims[: - last_loc_notzero + 1]

        bin_lims = pd.DataFrame({'bin_lims': list(bin_lims / 100)})
        return_distribution = pd.DataFrame({'fund_return_distribution': list(hist1),
                                            'index_return_distribution': list(hist2),
                                            'fund_return_num': list(hist1_num),
                                            'index_return_num': list(hist2_num)})

        return_distributions[f'{interval}_bin_lims'] = bin_lims
        return_distributions[f'{interval}_return_distribution'] = return_distribution

    return return_distributions


def get_fund_and_index_yearly_return(engine, innercode, index_code, start_date, end_date):
    fund_yearly_return = get_fund_yearly_return(engine, innercode, start_date, end_date)
    if not fund_yearly_return.empty:
        fund_yearly_return = fund_yearly_return[['EndDate', 'year', 'fund_annual_return']]
        index_yearly_return = get_index_yearly_return(engine, index_code, start_date, end_date)
        index_yearly_return = index_yearly_return.drop('EndDate', axis=1)
        fund_and_index_yearly_return = pd.merge(fund_yearly_return, index_yearly_return, on='year', how='left')
        fund_and_index_yearly_return = fund_and_index_yearly_return.fillna(0)
        return fund_and_index_yearly_return
    else:
        return pd.DataFrame()


def get_index_yearly_return(engine, index_code, start_date, end_date):
    year_start_date = get_year_start_date(start_date)
    year_end_date = get_year_end_date(end_date)
    query = f"""
        select end_date as EndDate, year, yearly_return as index_annual_return
        from {index_yearly_ret}
        where index_code = '{index_code}' and end_date >= '{year_start_date}' and end_date <= '{year_end_date}' 
        order by end_date
    """
    index_yearly_return = pd.read_sql(query, engine)
    return index_yearly_return


def get_fund_yearly_return(engine, innercode, start_date, end_date):
    year_start_date = get_year_start_date(start_date)
    year_end_date = get_year_end_date(end_date)
    query = f'''
            SELECT date as EndDate, year, yearly_return as fund_annual_return
            FROM priv_fund.{pf_yearly_ret} 
            WHERE innercode = {innercode} AND date >= '{year_start_date}' AND date <= '{year_end_date}' 
            order by date
    '''
    fund_yearly_return = pd.read_sql(query, engine)
    return fund_yearly_return


def get_year_start_date(date):
    date = pd.to_datetime(date)
    year_start_date = date if date.is_year_start else date - pd.offsets.YearBegin()
    return year_start_date


def get_year_end_date(date):
    date = pd.to_datetime(date)
    year_end_date = date if date.is_year_end else date + pd.offsets.YearEnd()
    return year_end_date


def get_fund_and_index_quarterly_return(engine, innercode, index_code, start_date, end_date):
    fund_quarterly_return = get_fund_quarterly_return(engine, innercode, start_date, end_date)
    if not fund_quarterly_return.empty:
        fund_quarterly_return = fund_quarterly_return[['EndDate', 'year', 'quarter', 'fund_quarter_return']]
        index_quarterly_return = get_index_quarterly_return(engine, index_code, start_date, end_date)
        index_quarterly_return = index_quarterly_return.drop('EndDate', axis=1)
        fund_and_index_quarterly_return = pd.merge(fund_quarterly_return, index_quarterly_return,
                                                   on=['year', 'quarter'], how='left')
        fund_and_index_quarterly_return = fund_and_index_quarterly_return.fillna(0)
        return fund_and_index_quarterly_return
    else:
        return pd.DataFrame()


def get_index_quarterly_return(engine, index_code, start_date, end_date):
    quarter_start_date = get_quarter_start_date(start_date)
    quarter_end_date = get_quarter_end_date(end_date)
    query = f"""
        select end_date as EndDate, year, quarter, quarterly_return as index_quarter_return
        from {index_quarterly_ret}
        where index_code = '{index_code}' and end_date >= '{quarter_start_date}' and end_date <= '{quarter_end_date}' 
        order by end_date
    """
    index_quarterly_return = pd.read_sql(query, engine)
    return index_quarterly_return


def get_fund_quarterly_return(engine, innercode, start_date, end_date):
    quarter_start_date = get_quarter_start_date(start_date)
    quarter_end_date = get_quarter_end_date(end_date)
    query = f'''
            SELECT date as EndDate, year, quarter, quarterly_return as fund_quarter_return
            FROM priv_fund.{pf_quarterly_ret} 
            WHERE innercode = {innercode} AND date >= '{quarter_start_date}' AND date <= '{quarter_end_date}' 
            order by date
    '''
    fund_quarterly_return = pd.read_sql(query, engine)
    return fund_quarterly_return


def get_quarter_start_date(date):
    date = pd.to_datetime(date)
    quarter_start_date = date if date.is_quarter_start else date - pd.offsets.QuarterBegin(startingMonth=1)
    return quarter_start_date


def get_quarter_end_date(date):
    date = pd.to_datetime(date)
    quarter_end_date = date if date.is_quarter_end else date + pd.offsets.QuarterEnd(startingMonth=3)
    return quarter_end_date


def get_fund_and_index_monthly_return(engine, innercode, index_code, start_date, end_date):
    fund_monthly_return = get_fund_monthly_return(engine, innercode, start_date, end_date)
    if not fund_monthly_return.empty:
        fund_monthly_return = fund_monthly_return[['EndDate', 'year', 'month', 'fund_monthly_return']]
        index_monthly_return = get_index_monthly_return(engine, index_code, start_date, end_date)
        index_monthly_return = index_monthly_return.drop('EndDate', axis=1)
        fund_and_index_monthly_return = pd.merge(fund_monthly_return, index_monthly_return,
                                                 on=['year', 'month'], how='left')
        fund_and_index_monthly_return = fund_and_index_monthly_return.fillna(0)
        return fund_and_index_monthly_return
    else:
        return pd.DataFrame()


def get_fund_monthly_return(engine, innercode, start_date, end_date):
    month_start_date = get_month_start_date(start_date)
    month_end_date = get_month_end_date(end_date)

    query = f'''
        SELECT date as EndDate, year, month, monthly_return as fund_monthly_return
        FROM priv_fund.{pf_monthly_ret} 
        WHERE innercode = {innercode} AND date >= '{month_start_date}' AND date <= '{month_end_date}' 
        order by date
    '''
    fund_monthly_return = pd.read_sql(query, engine)
    return fund_monthly_return


def get_index_monthly_return(engine, index_code, start_date, end_date):
    month_start_date = get_month_start_date(start_date)
    month_end_date = get_month_end_date(end_date)
    query = f'''
        select end_date as EndDate, year, month, monthly_return as index_monthly_return
        from {index_monthly_ret}
        where index_code = '{index_code}' and end_date >= '{month_start_date}' and end_date <= '{month_end_date}' 
        order by end_date
    '''
    index_monthly_return = pd.read_sql(query, engine)
    return index_monthly_return


def get_month_start_date(date):
    date = pd.to_datetime(date)
    month_start_date = date if date.is_month_start else date - pd.offsets.MonthBegin()
    return month_start_date


def get_month_end_date(date):
    date = pd.to_datetime(date)
    month_end_date = date if date.is_month_end else date + pd.offsets.MonthEnd()
    return month_end_date


# 私募基金-基金分析-收益-历史净值  (参考自公募基金接口 get_nv_return_table)
def get_pf_nv_return_his(fund_innercode, freq, start_date, end_date, pagenum, num, data_source):
    # data_source 数据源: 3代销库 4评价库
    # freq: 原始频率 'raw' / 周频 'weekly'
    logger.info(f'start get_pf_nv_return_his')
    logger.info(f'fund_innercode:{fund_innercode} data_source:{data_source}')
    logger.info(f'freq:{freq} start_date:{start_date} end_date:{end_date} pagenum:{pagenum} num:{num} ')

    if (len(start_date) == 0) | (len(end_date) == 0):
        return {}

    engine = DbUtil.get_engine('zhijunfund')

    # innercode, EndDate, UnitNV, AccuUnitNV, ComplexNV, complex_return
    df_nv_return = get_fund_nv_return(fund_innercode, data_source, freq, start_date, end_date, engine)
    logger.info(f'df_nv_return: {len(df_nv_return)}')
    if df_nv_return.empty:
        return {}

    fund_nv_return = df_nv_return.copy()
    all_num = len(df_nv_return)

    if freq == 'weekly':
        nv_list_original = ['UnitNV', 'ComplexNV']
        nv_list = ['unitnv_cumulative_nv', 'complexnv_cumulative_nv']
        fund_nv_return = fund_nv_return.rename(columns=dict(zip(nv_list_original, nv_list)))
        fund_nv_return = fund_nv_return[['EndDate', 'NVEndDate', 'complex_return'] + nv_list]
    else:
        nv_list_original = ['UnitNV', 'AccuUnitNV', 'ComplexNV']
        nv_list = ['unitnv_cumulative_nv', 'accuunitnv_cumulative_nv', 'complexnv_cumulative_nv']
        fund_nv_return = fund_nv_return.rename(columns=dict(zip(nv_list_original, nv_list)))
        fund_nv_return = fund_nv_return[['EndDate', 'complex_return'] + nv_list]

    # 按日期降序排列
    fund_nv_return = fund_nv_return.sort_values('EndDate', ascending=False)
    fund_nv_return_page = fund_nv_return.iloc[pagenum * (num - 1): pagenum * num]

    logger.info(f'all_num: {all_num}')
    logger.info(f'fund_nv_return: {len(fund_nv_return)}')
    logger.info(f'fund_nv_return_page: {len(fund_nv_return_page)}')
    logger.info(f'get_pf_nv_return_his finish')
    # logger.info(f'fund_nv_return_page: {fund_nv_return_page.dtypes}')
    # logger.info(f'fund_nv_return: {fund_nv_return.dtypes}')
    return {'nv_return_table': fund_nv_return_page, 'all_num': all_num, 'all_nv_return_table': fund_nv_return}


# 获取基金周频、原始频率的净值、复权净值和复权净值收益率
def get_fund_nv_return(innercode, data_source, freq, start_date, end_date, engine):
    # 周频： 周截止日期、最新净值截止日期、单位净值、复权净值、周收益率
    # 原始频率： 净值日期、单位净值、累计净值、复权净值、复权净值收益率
    if freq == 'weekly':
        # 20240710 修改取值逻辑, 周频不展示累计净值,增加字段：周最新净值日期
        sql = f'''select innercode, date as EndDate, end_date as NVEndDate, complexnv as ComplexNV, 
                    unitnv as UnitNV, weekly_return as complex_return
                  from priv_fund.{pf_weekly_ret}
                  where innercode={innercode} and date between '{start_date}' and '{end_date}'
        '''
        df = pd.read_sql(sql, engine)
        df['EndDate'] = pd.to_datetime(df['EndDate'])
    else:
        if data_source == '4':  # 评价库
            tn = f'priv_fund.{pf_nav_re}'
        else:  # 代销库
            tn = f'priv_fund.{pf_nav_re_dx}'

        # 获取 start_date 上一个日期
        sql = f'''select max(price_date) as price_date
                  from {tn}
                  where innercode={innercode} and price_date < '{start_date}'
        '''
        date_last = pd.read_sql(sql, engine)
        date_last = date_last['price_date'].iloc[0]

        if not pd.isna(date_last):
            start = date_last
        else:
            start = start_date

        sql = f'''select innercode, price_date as EndDate, nav as UnitNV, 
                        cumulative_nav_withdrawal as AccuUnitNV, nav_restored as ComplexNV
                  from {tn}
                  where innercode={innercode} and price_date between '{start}' and '{end_date}'
        '''
        df = pd.read_sql(sql, engine)
        df['EndDate'] = pd.to_datetime(df['EndDate'])

        df['ComplexNV_last'] = df['ComplexNV'].shift()
        df['complex_return'] = df['ComplexNV'] / df['ComplexNV_last'] - 1

        df = df[['innercode', 'EndDate', 'UnitNV', 'AccuUnitNV', 'ComplexNV', 'complex_return']]
        df = df[df['EndDate'] >= pd.to_datetime(start_date)]

    return df


# # 获取基金的备案编号，相当于公募基金的secucode
# def get_fund_regcode(fund_innercode, engine):
#     sql = f'''select reg_code from zyyx.{t_fund_info} where fund_id = {fund_innercode}
#     '''
#     df = pd.read_sql(sql, engine)
#     df = df.drop_duplicates().dropna()
#     if df.empty:
#         reg_code = None
#     else:
#         reg_code = df['reg_code'].iloc[0]
#     return reg_code


if __name__ == '__main__':
    # df = get_pf_return_trend('PF300017', '000300', '2025-04-03', '12')
    # df = get_pf_size_trend(800458243, '2024-07-19', 'all')
    # df = get_pf_return_rolling(800245301, '000300', 'annual', '2025-03-07', 1, '4')
    df = get_pf_return_rolling(800314800, 'H11001', 'quarter', '2025-10-31', 2, '4')
    # df = get_pf_return_period(800359379, '000300', '2023-05-19', 2, '4')
    # df = get_pf_nv_return_his('800476339', 'raw', '2023-03-06', '2025-04-03', 10, 1, '4')
    logger.info(len(df))
    pd.set_option('display.max_columns', 20)  # 设置显示最大列数
    pd.set_option('max_colwidth', 20)  # 列长度
    pd.set_option('display.width', 200)  # 横向最多显示多少个字符
    logger.info(df)
