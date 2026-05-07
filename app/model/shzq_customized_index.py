#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
import math
import pdb
from app.utils import *
from app.common.log import logger

# 自定义指数-回测接口 index_back_testing(request_id, index_id)
# 自定义指数-保存接口 compute_custom_index_indicators(新建自定义指数-计算指标：包括日频净值表、调仓前后权重、业绩表现)

# 日频定时任务 计算自定义指数每日点位和日涨跌幅 compute_ci_nv
# 日频定时任务 成分的调仓前后权重 compute_ci_adjust_weight
# 日频定时任务 成分的日频权重 compute_ci_daily_weight
# 日频定时计算 业绩表现：区间收益率、成立以来年化收益率和最大回撤 compute_ci_performance
# 日频定时任务 当前成分纳入以来的指标计算：年化收益率和最大回撤  compute_ci_component_indicator

# 业绩分析页面-区间收益率接口 get_ci_return_period
# 业绩分析页面-时序收益率接口 get_ci_return_rolling

# 20260107 股票行情增加科创板、港股
# 20241021 受制于后端的限制，接口的参数中包含 index_type 字段的，都必须视为字符型

base_point = 1000  # 指数基点均默认为1000点

# jywinnet 数据库
SHZQ_CustomIndex_NV = 'SHZQ_CustomIndex_NV'
SHZQ_CustomIndex_Weight = 'SHZQ_CustomIndex_Weight'
SHZQ_CustomIndex_Weight_Daily = 'SHZQ_CustomIndex_Weight_Daily'
SHZQ_CustomIndex_Performance = 'SHZQ_CustomIndex_Performance'
SHZQ_CustomIndex_CompoInd = 'SHZQ_CustomIndex_CompoInd'

# zhijunfund 数据库
custom_index_basic_info = 'custom_index_basic_info'
custom_index_component = 'custom_index_component'
index_daily_quote = 'index_daily_quote'
shzq_index_daily_quote = 'shzq_index_daily_quote'
index_monthly_ret = 'index_monthly_ret'
index_quarterly_ret = 'index_quarterly_ret'
index_yearly_ret = 'index_yearly_ret'

# jydb 数据库
QT_Performance = 'QT_Performance'
LC_STIBPerformance = 'LC_STIBPerformance'  # 科创板行情表现
CS_HKStockPerformance = ' CS_HKStockPerformance '  # 港股行情表现
LC_Dividend = 'LC_Dividend'
MF_FundNetValueRe = 'MF_FundNetValueRe'
MF_SharesChange = 'MF_SharesChange'


# 查询指定自定义指数的基本信息
def get_basic_info(engine, index_id):
    # index_type 指数类型 1-复合指数,2-股票指数,3-基金指数
    # base_date 指数基日
    sql = f'''select base_date, index_type, weight_type as weight_method, 
                     rebalance_type as balance_cycle, benchmark_secu_code as bench_code
              from {custom_index_basic_info}
              where index_id = '{index_id}'
    '''
    df_basic_info = pd.read_sql(sql, engine)
    df_basic_info['base_date'] = pd.to_datetime(df_basic_info['base_date'])  # date 转为 datetime
    df_basic_info = df_basic_info.drop_duplicates()
    logger.info(f'df_basic_info: {len(df_basic_info)}')
    return df_basic_info


# 查询自定义指数基本信息 index_id, base_date, index_type, weight_method, balance_cycle, bench_code
def get_basic_info_all(engine):
    sql = f'''select index_id, base_date, index_type, weight_type as weight_method, 
                     rebalance_type as balance_cycle, benchmark_secu_code as bench_code
              from {custom_index_basic_info}
              where if_eternal = 1
    '''
    df_index_all = pd.read_sql(sql, engine)
    df_index_all = df_index_all.drop_duplicates()
    # logger.info(f'df_index_all: {len(df_index_all)}')
    return df_index_all


# 查询指数的成分、权重、调仓日
def get_constituent_composite(engine, index_id):
    sql = f'''select adjust_date as end_date, secu_code as secucode, inner_code as InnerCode, weight, name
              from {custom_index_component}
              where index_id = '{index_id}'
    '''
    df = pd.read_sql(sql, engine)
    df['end_date'] = pd.to_datetime(df['end_date'])  # date 转换为 datetime
    df = df.drop_duplicates().sort_values('end_date')
    return df


# 更新数据库计算状态
def update_db_status(index_status, index_id, msg):
    engine = DbUtil.get_engine('zhijunfund')
    # index_status 0-计算失败，1-计算成功
    with engine.connect() as conn:
        sql_del = f'''update {custom_index_basic_info} set index_status = {index_status}, index_status_msg = '{msg}'
                      where index_id='{index_id}' '''
        conn.execute(sql_del)
    logger.info(f'update_status done, index_id: {index_id}')


# 统一回测接口 ------------------------------------------------------------------------
def index_back_testing(request_id, index_id):
    # index_id: 自定义指数id

    result = {}  # 异步处理必须返回字典类型

    logger.info(f'start index_back_testing ---------------------------')
    logger.info(f'request_id：{request_id} index_id: {index_id}')

    try:
        engine = DbUtil.get_engine('zhijunfund')

        df_basic_info = get_basic_info(engine, index_id)
        if df_basic_info.empty or len(df_basic_info) > 1:
            msg = f'index_basic_info not_found or more_than_one: {index_id}'
            logger.info(msg)
            result['error_message'] = msg
            return result

        base_date = df_basic_info['base_date'].iloc[0]
        index_type = df_basic_info['index_type'].iloc[0]
        weight_method = df_basic_info['weight_method'].iloc[0]
        balance_cycle = df_basic_info['balance_cycle'].iloc[0]
        bench_code = df_basic_info['bench_code'].iloc[0]
        logger.info(f'base_date: {base_date} index_type: {index_type} bench_code: {bench_code}')
        logger.info(f'weight_method: {weight_method} balance_cycle: {balance_cycle}')

        if index_type == 1:  # 复合指数
            data = composite_index_back_testing(index_id, base_date, balance_cycle)
        elif index_type == 2:  # 股票指数
            data = stock_index_back_testing(index_id, base_date, weight_method, balance_cycle, bench_code)
        else:  # 基金指数
            data = fund_index_back_testing(index_id, base_date, weight_method, balance_cycle, bench_code)

        result['data'] = data

        # 更新数据库计算状态
        msg = 'success'
        update_db_status(1, index_id, msg)

    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        result['error_message'] = f'index_id {index_id}: Exception {e}'

        # 更新数据库计算状态
        update_db_status(0, index_id, error_msg)

    logger.info(f'index_back_testing finish')
    return result


# 复合指数: 收益走势和区间表现数据包括复合指数及其成份指数
def composite_index_back_testing(index_id, base_date, balance_cycle):
    # base_date 指数基日
    # weight_method 加权方式：0-用户录入、1-等权
    # balance_cycle 再平衡周期，自然季度/半年度/年度的首个交易日进行再平衡，包括： 0-无、1-季度、2-半年度、3-年度
    logger.info(f'start composite_index_back_testing -----------')
    engine = DbUtil.get_engine('zhijunfund')

    # 调仓日、各指数成分及其权重
    df_composite = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite: {len(df_composite)}')

    # if weight_method == 1:  # 如果是等权，数据库无权重字段值  20241018：取数据库中数据
    #     df_composite['weight'] = df_composite.groupby('end_date')['InnerCode'].transform('count')
    #     df_composite['weight'] = 1 / df_composite['weight']

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    trading_days = get_trading_days(engine, base_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 获取一年期国债收益率，用于夏普比率计算
    df_dret_bond = get_dret_bond(engine)
    logger.info(f'bond_return_1y：{len(df_dret_bond)}')

    # 最新计算至所有样本指数均披露行情的最新行情日期
    df_point, df_pct = calc_point_composite_index(engine, df_composite, base_date, td_last, trading_days,
                                                  balance_cycle, base_point)
    logger.info(f'df_point: {len(df_point)}')

    # 计算收益率
    if df_point.empty:
        logger.info(f'df_point empty')
        return {}

    df_point = df_point.sort_values('end_date')
    df_point['last_point'] = df_point['point'].shift()
    df_point['return'] = df_point['point'] / df_point['last_point'] - 1
    df_point['return'] = df_point['return'].fillna(0)

    # 计算累计收益率走势
    df_point['cum_return'] = np.exp(np.log(df_point['return'] + 1).cumsum()) - 1

    # 计算区间收益
    index_interval_return = df_point['cum_return'].iloc[-1]

    # 计算年化收益
    end_date = df_point['end_date'].max()
    day_num = (end_date - base_date).days + 1
    logger.info(f'day_num: {day_num}  end_date: {end_date}')
    index_annualized_return = (1 + index_interval_return) ** (365 / day_num) - 1

    # 计算波动率
    index_volatility = df_point['return'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

    # 计算夏普比率
    df_dret_bond_interval = df_dret_bond[(df_dret_bond['end_date'] >= base_date) &
                                         (df_dret_bond['end_date'] <= end_date)]  # 区间数据

    # 如果数据不足以覆盖给定区间，使用最早日期对应数据进行填充
    df_end_date = df_point[['end_date']].drop_duplicates()
    df_dret_bond_interval = df_end_date.join(df_dret_bond_interval.set_index('end_date'), on='end_date')\
        .sort_values(by='end_date', ascending=False)\
        .fillna(method="ffill")

    bond_return_mean = df_dret_bond_interval['Yield'].mean()
    # logger.info(f'bond_return_mean: {bond_return_mean}')
    index_sharpe = (df_point['return'].mean() - bond_return_mean) / index_volatility

    # 计算成份指数的指标：累计收益率走势和区间收益、年化收益、波动率、夏普比率
    df_trend = df_point[['end_date', 'cum_return']]

    indicator_dict = dict()
    indicator_dict['index'] = [index_interval_return, index_annualized_return, index_volatility, index_sharpe]

    for code, name in zip(df_composite['secucode'], df_composite['name']):
        # df_pct: secucode, end_date, ChangePCT
        df_pct_code = df_pct[df_pct['secucode'] == code]
        df_pct_code = df_pct_code.sort_values('end_date')

        # 计算累计收益率走势
        df_pct_code[f'{name}'] = np.exp(np.log(df_pct_code['ChangePCT'] + 1).cumsum()) - 1

        # 计算区间收益
        interval_return = df_pct_code[f'{name}'].iloc[-1]

        # 计算年化收益
        end_date = df_pct_code['end_date'].max()
        day_num = (end_date - base_date).days + 1
        logger.info(f'[bench] day_num: {day_num}  end_date: {end_date}')
        annualized_return = (1 + interval_return) ** (365 / day_num) - 1

        # 计算波动率
        volatility = df_pct_code['ChangePCT'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

        # 计算夏普比率
        sharpe = (df_pct_code['ChangePCT'].mean() - bond_return_mean) / volatility

        indicator_dict[name] = [interval_return, annualized_return, volatility, sharpe]

        df_trend = df_trend.join(df_pct_code[['end_date', f'{name}']].set_index('end_date'), on='end_date')

    indicator_dict['name'] = ['interval_return', 'annualized_return', 'volatility', 'sharpe']
    df_indicator = pd.DataFrame(indicator_dict).T
    df_indicator.index.name = 'type'
    # type, interval_return, annualized_return, volatility, sharpe
    df_indicator = df_indicator.reset_index()

    # 20241121 配合前端调整复合指数的展示顺序
    c = df_indicator['type'].tolist()
    intersection = [i for i in c if i in df_trend.columns]
    other = [i for i in df_trend.columns if i not in intersection]
    df_trend = df_trend[other + intersection]

    df_trend['end_date'] = df_trend['end_date'].astype('str')
    df_trend = df_trend.set_index('end_date')
    # df_trend = pd.DataFrame(df_trend).T
    df_trend = df_trend.T
    df_trend.index.name = 'type'
    df_trend = df_trend.reset_index()
    logger.info(f'df_trend: {type(df_trend)}')

    data = {'return_trend:': df_trend, 'indicator': df_indicator}
    logger.info(f'composite_index_back_testing finish')

    return data


# 回测接口：自定义指数-基金指数
def fund_index_back_testing(index_id, base_date, weight_method, balance_cycle, bench_code):
    # base_date 指数基日
    # weight_method 加权方式：1-等权、2-规模加权
    # balance_cycle 再平衡周期，自然季度/半年度/年度的首个交易日进行再平衡，包括： 0-无、1-季度、2-半年度、3-年度（加权方式为等权时有该参数）
    # bench_code 基准代码

    logger.info(f'start fund_index_back_testing -------------')
    engine = DbUtil.get_engine('zhijunfund')

    # df_fund: end_date, secucode, InnerCode, weight
    df_fund = get_constituent_composite(engine, index_id)
    logger.info(f'df_fund: {len(df_fund)}')

    # if weight_method == 1:  # 如果是等权，设置权重字段
    #     df_fund['weight'] = df_fund.groupby('end_date')['InnerCode'].transform('count')
    #     df_fund['weight'] = 1 / df_fund['weight']

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    trading_days = get_trading_days(engine, base_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 获取一年期国债收益率，用于夏普比率计算
    df_dret_bond = get_dret_bond(engine)
    logger.info(f'bond_return_1y：{len(df_dret_bond)}')

    # 获取基准的收盘价
    # df_bench_price = get_index_price_from_daily_quote(engine, bench_code, start_date, td_last)
    df_bench_return = get_index_return_from_daily_quote(engine, bench_code, base_date, td_last)
    logger.info(f'df_bench_return：{len(df_bench_return)}')

    if weight_method == 2:  # 规模加权
        df_point = calc_point_by_scale_fund(engine, df_fund, base_date, td_last, trading_days, base_point)
        logger.info(f'df_point: {len(df_point)}')

    else:  # if weight_method == 1:  # 等权
        df_point, df_pct = calc_point_by_equal_fund(engine, df_fund, base_date, td_last, trading_days, balance_cycle,
                                            base_point)
        logger.info(f'df_point: {len(df_point)}')

    # 计算收益率
    if df_point.empty:
        logger.info(f'df_point empty')
        return {}

    df_point = df_point.sort_values('end_date')
    df_point['last_point'] = df_point['point'].shift()
    df_point['return'] = df_point['point'] / df_point['last_point'] - 1
    df_point['return'] = df_point['return'].fillna(0)

    # 计算累计收益率走势
    df_point['cum_return'] = np.exp(np.log(df_point['return'] + 1).cumsum()) - 1

    # 计算区间收益
    index_interval_return = df_point['cum_return'].iloc[-1]

    # 计算年化收益
    end_date = df_point['end_date'].max()
    day_num = (end_date - base_date).days + 1
    logger.info(f'day_num: {day_num}  end_date: {end_date}')
    index_annualized_return = (1 + index_interval_return) ** (365 / day_num) - 1

    # 计算波动率
    index_volatility = df_point['return'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

    # 计算夏普比率
    df_dret_bond_interval = df_dret_bond[(df_dret_bond['end_date'] >= base_date) &
                                         (df_dret_bond['end_date'] <= end_date)]  # 区间数据

    # 如果数据不足以覆盖给定区间，使用最早日期对应数据进行填充
    df_end_date = df_point[['end_date']].drop_duplicates()
    df_dret_bond_interval = df_end_date.join(df_dret_bond_interval.set_index('end_date'), on='end_date')\
        .sort_values(by='end_date', ascending=False)\
        .fillna(method="ffill")

    index_sharpe = (df_point['return'].mean() - df_dret_bond_interval['Yield'].mean()) / index_volatility

    # 计算基准的指标：累计收益率走势和区间收益、年化收益、波动率、夏普比率
    if df_bench_return.empty:
        logger.info(f'df_bench_return empty: {bench_code}')
        return {}
    else:
        # df_bench_price['return'] = df_bench_price['close'] / df_bench_price['close'].shift(1) - 1
        df_bench_return = df_bench_return[(df_bench_return['end_date'] >= base_date) &
                                          (df_bench_return['end_date'] <= end_date)]
        df_bench_return = df_bench_return.fillna(0)
        df_bench_return = df_bench_return.sort_values(by='end_date')

        # 计算累计收益率走势
        df_bench_return['bench_cum_return'] = np.exp(np.log(df_bench_return['return'] + 1).cumsum()) - 1

        # 计算区间收益
        bench_interval_return = df_bench_return['bench_cum_return'].iloc[-1]

        # 计算年化收益
        end_date = df_bench_return['end_date'].max()
        day_num = (end_date - base_date).days + 1
        logger.info(f'[bench] day_num: {day_num}  end_date: {end_date}')
        bench_annualized_return = (1 + bench_interval_return) ** (365 / day_num) - 1

        # 计算波动率
        bench_volatility = df_bench_return['return'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

        # 计算夏普比率
        bench_sharpe = (df_bench_return['return'].mean() - df_dret_bond_interval['Yield'].mean()) / bench_volatility

    df_return_trend = df_point[['end_date', 'cum_return']]\
        .join(df_bench_return[['end_date', 'bench_cum_return']].set_index('end_date'), on='end_date')
    logger.info(f'df_return_trend: {len(df_return_trend)}')

    df_indicator = pd.DataFrame({'type': ['index', bench_code],
                                 'interval_return': [index_interval_return, bench_interval_return],
                                 'annualized_return': [index_annualized_return, bench_annualized_return],
                                 'volatility': [index_volatility, bench_volatility],
                                 'sharpe': [index_sharpe, bench_sharpe]})

    data = {'return_trend:': df_return_trend, 'indicator': df_indicator}
    logger.info(f'fund_index_back_testing finish')
    return data


# 回测接口：自定义指数-股票指数
def stock_index_back_testing(index_id, base_date, weight_method, balance_cycle, bench_code):
    # start_date 指数基日
    # weight_method 加权方式：1-等权、2-规模加权
    # balance_cycle 再平衡周期，自然季度/半年度/年度的首个交易日进行再平衡，包括： 0-无、1-季度、2-半年度、3-年度（加权方式为等权时有该参数）
    # bench_code 基准代码

    logger.info(f'start fund_index_back_testing -------------')
    engine = DbUtil.get_engine('zhijunfund')

    # df_stock: end_date, secucode, InnerCode, weight
    df_stock = get_constituent_composite(engine, index_id)
    logger.info(f'df_stock: {len(df_stock)}')

    # if weight_method == 1:  # 如果是等权，设置权重字段
    #     df_stock['weight'] = df_stock.groupby('end_date')['InnerCode'].transform('count')
    #     df_stock['weight'] = 1 / df_stock['weight']

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    trading_days = get_trading_days(engine, base_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 获取一年期国债收益率
    df_dret_bond = get_dret_bond(engine)
    logger.info(f'bond_return_1y：{len(df_dret_bond)}')

    # 获取基准的收盘价
    # df_bench_price = get_index_price_from_daily_quote(engine, bench_code, start_date, td_last)
    df_bench_return = get_index_return_from_daily_quote(engine, bench_code, base_date, td_last)
    logger.info(f'df_bench_return：{len(df_bench_return)}')

    if weight_method == 2:  # 规模加权
        df_point = calc_point_by_scale_stock(engine, df_stock, base_date, td_last, trading_days, base_point)
        logger.info(f'df_point: {len(df_point)}')

    else:  # if weight_method == 1:  # 等权
        df_point, df_pct = calc_point_by_equal_stock(engine, df_stock, base_date, td_last, trading_days, balance_cycle,
                                                     base_point)
        logger.info(f'df_point: {len(df_point)}')

    # 计算收益率
    df_point = df_point.sort_values('end_date')
    # df_point['point'] = round(df_point['point'], 6)
    if df_point.empty:
        logger.info(f'df_point empty')
        return {}

    df_point['last_point'] = df_point['point'].shift()
    df_point['return'] = df_point['point'] / df_point['last_point'] - 1
    df_point['return'] = df_point['return'].fillna(0)

    # 计算累计收益率走势
    df_point['cum_return'] = np.exp(np.log(df_point['return'] + 1).cumsum()) - 1

    # 计算区间收益
    index_interval_return = df_point['cum_return'].iloc[-1]

    # 计算年化收益
    end_date = df_point['end_date'].max()
    day_num = (end_date - base_date).days + 1
    logger.info(f'day_num: {day_num}  end_date: {end_date}')
    index_annualized_return = (1 + index_interval_return) ** (365 / day_num) - 1

    # 计算波动率
    index_volatility = df_point['return'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

    # 计算夏普比率
    df_dret_bond_interval = df_dret_bond[(df_dret_bond['end_date'] >= base_date) &
                                         (df_dret_bond['end_date'] <= end_date)]  # 区间数据

    # 如果数据不足以覆盖给定区间，使用最早日期对应数据进行填充
    df_end_date = df_point[['end_date']].drop_duplicates()
    df_dret_bond_interval = df_end_date.join(df_dret_bond_interval.set_index('end_date'), on='end_date')\
        .sort_values(by='end_date', ascending=False)\
        .fillna(method="ffill")

    index_sharpe = (df_point['return'].mean() - df_dret_bond_interval['Yield'].mean()) / index_volatility

    # 计算基准的指标：累计收益率走势和区间收益、年化收益、波动率、夏普比率
    if df_bench_return.empty:
        logger.info(f'df_bench_return empty: {bench_code}')
        return {}
    else:
        # df_bench_price['return'] = df_bench_price['close'] / df_bench_price['close'].shift(1) - 1
        df_bench_return = df_bench_return[(df_bench_return['end_date'] >= base_date) &
                                          (df_bench_return['end_date'] <= end_date)]
        df_bench_return = df_bench_return.fillna(0)
        df_bench_return = df_bench_return.sort_values(by='end_date')

        # 计算累计收益率走势
        df_bench_return['bench_cum_return'] = np.exp(np.log(df_bench_return['return'] + 1).cumsum()) - 1

        # 计算区间收益
        bench_interval_return = df_bench_return['bench_cum_return'].iloc[-1]

        # 计算年化收益
        end_date = df_bench_return['end_date'].max()
        day_num = (end_date - base_date).days + 1
        logger.info(f'[bench] day_num: {day_num}  end_date: {end_date}')
        bench_annualized_return = (1 + bench_interval_return) ** (365 / day_num) - 1

        # 计算波动率
        bench_volatility = df_bench_return['return'].std(ddof=1)  # 自由度为1，无偏估计，除以n-1

        # 计算夏普比率
        bench_sharpe = (df_bench_return['return'].mean() - df_dret_bond_interval['Yield'].mean()) / bench_volatility

    df_return_trend = df_point[['end_date', 'cum_return']]\
        .join(df_bench_return[['end_date', 'bench_cum_return']].set_index('end_date'), on='end_date')
    logger.info(f'df_return_trend: {len(df_return_trend)}')

    df_indicator = pd.DataFrame({'type': ['index', bench_code],
                                 'interval_return': [index_interval_return, bench_interval_return],
                                 'annualized_return': [index_annualized_return, bench_annualized_return],
                                 'volatility': [index_volatility, bench_volatility],
                                 'sharpe': [index_sharpe, bench_sharpe]})

    data = {'return_trend:': df_return_trend, 'indicator': df_indicator}
    logger.info(f'stock_index_back_testing finish')

    return data


# # 获取基准的收盘价
# def get_index_price_from_daily_quote(engine, index_code, start_date, end_date):
#     query = f"""
#         SELECT end_date, close
#         FROM {index_daily_quote}
#         WHERE index_code = '{index_code}'
#         AND end_date >= '{start_date}'
#         AND end_date <= '{end_date}'
#         order by end_date
#     """
#     df_index_price = pd.read_sql(query, engine)
#     return df_index_price


# 获取基准的收益率
def get_index_return_from_daily_quote(engine, index_code, start_date, end_date):
    query = f"""
        SELECT end_date, growth_rate
        FROM {index_daily_quote}
        WHERE index_code = '{index_code}'
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
        order by end_date
    """
    df_index_return = pd.read_sql(query, engine)
    df_index_return = df_index_return.drop_duplicates()
    df_index_return = df_index_return.rename(columns={'growth_rate': 'return'})
    return df_index_return


# 获取成分指数的日收益率
def get_component_index_return(engine, code_str, start_date, end_date):
    query = f"""
        SELECT index_code, end_date, growth_rate
        FROM {index_daily_quote}
        WHERE index_code in {code_str}
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
        
        union all
        
        SELECT index_code, end_date, growth_rate
        FROM {shzq_index_daily_quote}
        WHERE index_code in {code_str}
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
    """
    df_index_return = pd.read_sql(query, engine)
    df_index_return = df_index_return.drop_duplicates()
    return df_index_return


# 获取成分股票的日收益率
def get_component_stock_return(engine, code_str, start_date, end_date):
    query = f"""
        SELECT InnerCode as inner_code, TradingDay, ChangePCT as growth_rate
        FROM jydb.{QT_Performance}
        WHERE InnerCode in {code_str}
        AND TradingDay >= '{start_date}'
        AND TradingDay <= '{end_date}'
        
        union all
        
        SELECT InnerCode as inner_code, TradingDay, ChangePCT as growth_rate
        FROM jydb.{LC_STIBPerformance}
        WHERE InnerCode in {code_str}
        AND TradingDay >= '{start_date}'
        AND TradingDay <= '{end_date}'
        
        union all
        
        SELECT InnerCode as inner_code, TradingDay, ChangePCT as growth_rate
        FROM jydb.{CS_HKStockPerformance}
        WHERE InnerCode in {code_str}
        AND TradingDay >= '{start_date}'
        AND TradingDay <= '{end_date}'
    """
    df_stock_return = pd.read_sql(query, engine)
    df_stock_return = df_stock_return.sort_values('TradingDay')
    df_stock_return = df_stock_return.drop_duplicates()
    df_stock_return['growth_rate'] = df_stock_return['growth_rate'] / 100
    return df_stock_return


# 获取成分基金的日收益率
def get_component_fund_return(engine, code_str, start_date, end_date):
    sql = f'''select InnerCode as inner_code, TradingDay, NVRDailyGrowthRate as growth_rate
              from jydb.{MF_FundNetValueRe}
              where InnerCode in {code_str} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_fund_return = pd.read_sql(sql, engine)
    df_fund_return = df_fund_return.drop_duplicates()
    df_fund_return['growth_rate'] = df_fund_return['growth_rate'] / 100
    if not df_fund_return.empty:
        # 特殊处理非交易日数据
        df_fund_return = process_fund_growth_rate(engine, start_date, end_date, df_fund_return)
    return df_fund_return


# 特殊处理非交易日数据: 将非交易日的收益率通过加1后累乘再减1的方式增加到后一个交易日的收益率上
def process_fund_growth_rate(engine, start_date, end_date, df_fund_return):

    t_days = get_trading_days(engine, start_date, end_date)
    columns = df_fund_return.columns
    column_code = columns[0]
    column_date = columns[1]
    column_gr = columns[2]

    # 处理单个基金
    def process_one_fund(df):
        if df[~df[column_date].isin(t_days)].empty:
            return df

        df = df.sort_values(column_date)  # 升序
        # 增加是否交易日的标签
        df['tag'] = np.where(df[column_date].isin(t_days), True, False)
        # 确定非交易之后的第一个交易日
        df['target'] = ~df['tag'].shift().fillna(True) & df['tag']
        # 获取目标数据
        df_target = df[df['tag'] == df['target']]
        # 使用第一个交易日的日期作为分组
        df_target['group'] = np.where(df_target['tag'], df_target[column_date], pd.NaT)
        df_target['group'] = df_target['group'].astype('datetime64[ns]').bfill()
        # 计算新的收益率
        df_target = df_target[pd.notna(df_target['group'])]
        s = df_target.groupby('group')[column_gr].apply(lambda x: np.exp(np.log(x + 1).sum()) - 1)
        s.name = 'gr'

        df = df.join(s, on=column_date)
        df[column_gr] = np.where(pd.isna(df['gr']), df[column_gr], df['gr'])
        df = df.drop(['tag', 'target', 'gr'], axis=1)
        return df

    df_tmp = df_fund_return.groupby(column_code).apply(process_one_fund)
    df_fund_return = df_tmp.reset_index(drop=True)
    df_fund_return = df_fund_return[columns]
    # 过滤掉非交易日数据
    df_fund_return = df_fund_return[df_fund_return[column_date].isin(t_days)]

    return df_fund_return


# 获取一年期国债收益率  年化收益率转换为 日收益率
def get_dret_bond(engine):
    sql = f'''select EndDate as end_date, Yield
              from jydb.Bond_CBYieldCurveOpen 
              where CurveCode=10 and YieldTypeCode=1 and YearsToMaturity=1 
    '''
    df = pd.read_sql(sql, engine)
    # df['end_date'] = df['end_date'].astype(str).str[:10]
    # logger.info(f'bond_return_1y：{len(df)}')

    df['Yield'] = df['Yield'].apply(lambda x: pow(1 + x, 1/250) - 1)
    return df


# 计算基金指数点数-规模加权
def calc_point_by_scale_fund(engine, df_fund, start_date, end_date, trading_days, start_point, all_flag=True):
    if all_flag:
        df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})  # 指数基点默认为1000点
    else:
        # 非全量情况下，获取计算区间对应的指数成分
        start_date_max = df_fund[df_fund['end_date'] <= start_date]['end_date'].max()
        df_fund = df_fund[(df_fund['end_date'] >= start_date_max) & (df_fund['end_date'] <= end_date)]

        date_before = get_trading_day_last(engine, start_date)
        df_result = pd.DataFrame({'end_date': [date_before], 'point': [start_point]})

    # 查询区间内的基金复权单位净值增长率、规模（单位净值*基金份额）
    code_lst = str(tuple(df_fund['InnerCode'].drop_duplicates())).replace(',)', ')')
    # InnerCode, EndDate, NVRDailyGrowthRate, size
    start_date_1 = get_trading_day_last(engine, start_date)
    # InnerCode, EndDate, NVRDailyGrowthRate, size
    df_nv_size = get_nv_size(engine, code_lst, start_date_1, end_date)
    logger.info(f'df_nv_size: {len(df_nv_size)}')

    s_date = df_fund['end_date'].drop_duplicates().sort_values()
    logger.info(f's_date: {len(s_date)}')

    point = df_result['point'].iloc[-1]
    for idx, date in enumerate(trading_days):
        # logger.info(f'date: {date}')
        if all_flag and date == start_date:  # 剔除第一天
            continue

        # 成份基金
        sample_date = s_date[s_date <= date].max()
        # logger.info(f'sample_date: {sample_date}')
        df_sample = df_fund[df_fund['end_date'] == sample_date]
        s_sample = df_sample['InnerCode'].drop_duplicates()
        # logger.info(f's_sample: {len(s_sample)}')

        # 合并 日涨跌幅
        df_nv_sample = df_nv_size[(df_nv_size['EndDate'] == date) & (df_nv_size['InnerCode'].isin(s_sample))]
        if df_nv_sample.empty:
            df_result = df_result.append(pd.DataFrame({'end_date': [date], 'point': point}))
            continue

        df_nv_sample = df_nv_sample[['InnerCode', 'NVRDailyGrowthRate']]
        df_sample = df_sample.join(df_nv_sample.set_index('InnerCode'), on='InnerCode')

        # 合并 上一个交易日的规模
        date_last = get_trading_day_last(engine, date) if idx == 0 else trading_days[idx - 1]
        df_size_sample = df_nv_size[(df_nv_size['EndDate'] == date_last) & (df_nv_size['InnerCode'].isin(s_sample))]
        df_size_sample = df_size_sample[['InnerCode', 'size']]
        df_sample = df_sample.join(df_size_sample.set_index('InnerCode'), on='InnerCode')
        df_sample = df_sample[['secucode', 'InnerCode', 'NVRDailyGrowthRate', 'size']]
        df_sample = df_sample.fillna({'NVRDailyGrowthRate': 0, 'size': 0})

        # # 规模 使用date之前最大值替换空值
        # if not df_sample[df_sample['size'] == 0].empty:
        #     df_max_mv = df_nv_size[(df_nv_size['EndDate'] <= date) & (df_nv_size['InnerCode'].isin(s_sample))]
        #     df_max_mv = df_max_mv.groupby('InnerCode')['size'].max().reset_index()
        #     logger.info(f'df_max_mv: {len(df_max_mv)}')
        #     df_max_mv = df_max_mv.rename(columns={'size': 'MV'})
        #     df_sample = df_sample.join(df_max_mv.set_index('InnerCode'), on='InnerCode')
        #     df_sample['size'] = np.where((df_sample['size'] == 0) & (df_sample['MV'] > 0), df_sample['MV'], df_sample['size'])
        #     df_sample = df_sample[['secucode', 'InnerCode', 'NVRDailyGrowthRate', 'size']]

        df_sample = df_sample.rename(columns={'NVRDailyGrowthRate': 'ChangePCT', 'size': 'MV'})
        point = calc_point_scale(df_sample, point)
        # logger.info(f'point: {point}')

        df_result = df_result.append(pd.DataFrame({'end_date': [date], 'point': point}))

    return df_result


# 计算股票指数点数-规模加权（流通市值加权）
def calc_point_by_scale_stock(engine, df_stock, start_date, end_date, trading_days, start_point, all_flag=True):
    if all_flag:
        df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})  # 指数基点默认为1000点
    else:
        # 非全量情况下，获取计算区间对应的指数成分
        start_date_max = df_stock[df_stock['end_date'] <= start_date]['end_date'].max()
        df_stock = df_stock[(df_stock['end_date'] >= start_date_max) & (df_stock['end_date'] <= end_date)]

        date_before = get_trading_day_last(engine, start_date)
        df_result = pd.DataFrame({'end_date': [date_before], 'point': [start_point]})
        # trading_days = get_trading_days(engine, start_date, end_date)

    code_lst = str(tuple(df_stock['InnerCode'].drop_duplicates())).replace(',)', ')')
    # 查询区间内的股票日涨跌幅、流通市值
    start_date_1 = get_trading_day_last(engine, start_date)
    df_pct_mv = get_pct_mv(engine, code_lst, start_date_1, end_date)
    logger.info(f'df_pct_mv: {len(df_pct_mv)}')

    # 查询区间内的股票分红
    df_divi = get_divi(engine, code_lst, start_date_1, end_date)
    logger.info(f'df_divi: {len(df_divi)}')

    s_date = df_stock['end_date'].drop_duplicates().sort_values()
    logger.info(f's_date: {len(s_date)}')

    point = df_result['point'].iloc[-1]
    for date in trading_days:
        logger.info(f'date: {date}')
        if all_flag and date == start_date:  # 剔除第一天
            continue

        # 成份股
        sample_date = s_date[s_date <= date].max()
        logger.info(f'sample_date: {sample_date}')
        df_sample = df_stock[df_stock['end_date'] == sample_date]
        s_sample = df_sample['InnerCode'].drop_duplicates()
        logger.info(f's_sample: {len(s_sample)}')

        # 合并 日涨跌幅  InnerCode, end_date, ChangePCT
        df_pct_mv_sample = df_pct_mv[(df_pct_mv['end_date'] == date) & (df_pct_mv['InnerCode'].isin(s_sample))]
        del df_pct_mv_sample['end_date']
        if df_pct_mv_sample.empty:
            df_result = df_result.append(pd.DataFrame({'end_date': [date], 'point': point}))
            continue

        df_sample = df_sample.join(df_pct_mv_sample.set_index('InnerCode'), on='InnerCode')
        df_sample = df_sample[['secucode', 'InnerCode', 'ChangePCT']]

        # 合并 上一个交易日的流通市值
        df_tmp = df_pct_mv[(df_pct_mv['end_date'] < date) & (df_pct_mv['InnerCode'].isin(s_sample))]
        date_tmp = df_tmp['end_date'].max()
        df_pct_mv_sample = df_pct_mv[(df_pct_mv['end_date'] == date_tmp) & (df_pct_mv['InnerCode'].isin(s_sample))]
        df_pct_mv_sample = df_pct_mv_sample[['InnerCode', 'NegotiableMV']]
        df_sample = df_sample.join(df_pct_mv_sample.set_index('InnerCode'), on='InnerCode')
        # df_sample = df_sample[['secucode', 'InnerCode', 'ChangePCT', 'NegotiableMV']]
        df_sample = df_sample.fillna({'ChangePCT': 0, 'NegotiableMV': 0})

        # # 流通市值 使用date之前最大值替换空值
        # if not df_sample[df_sample['NegotiableMV'] == 0].empty:
        #     df_max_mv = df_pct_mv[(df_pct_mv['end_date'] <= date) & (df_pct_mv['InnerCode'].isin(s_sample))]
        #     df_max_mv = df_max_mv.groupby('InnerCode')['NegotiableMV'].max().reset_index()
        #     logger.info(f'df_max_mv: {len(df_max_mv)}')
        #     df_max_mv = df_max_mv.rename(columns={'NegotiableMV': 'MV'})
        #     df_sample = df_sample.join(df_max_mv.set_index('InnerCode'), on='InnerCode')
        #     df_sample['NegotiableMV'] = np.where((df_sample['NegotiableMV'] == 0) & (df_sample['MV'] > 0),
        #                                          df_sample['MV'],
        #                                          df_sample['NegotiableMV'])
        #     df_sample = df_sample[['secucode', 'InnerCode', 'ChangePCT', 'NegotiableMV']]

        # 合并 上一个交易日的分红数据  InnerCode, ExDiviDate, CashDiviAShare
        df_divi_sample = df_divi[(df_divi['ExDiviDate'] == date_tmp) & (df_divi['InnerCode'].isin(s_sample))]
        df_sample = df_sample.join(df_divi_sample.set_index('InnerCode'), on='InnerCode')
        df_sample = df_sample[['secucode', 'InnerCode', 'ChangePCT', 'NegotiableMV', 'CashDiviAShare']]
        df_sample = df_sample.fillna({'CashDiviAShare': 0})
        df_sample['MV'] = df_sample['NegotiableMV'] + df_sample['CashDiviAShare']
        df_sample = df_sample[['secucode', 'InnerCode', 'ChangePCT', 'MV']]

        point = calc_point_scale(df_sample, point)
        logger.info(f'point: {point}')

        df_result = df_result.append(pd.DataFrame({'end_date': [date], 'point': point}))

    return df_result


# 计算复合指数点数
def calc_point_composite_index(engine, df_index, start_date, end_date, trading_days, balance_cycle,
                               start_point, all_flag=True):
    # all_flag: 是否从指数基日开始全量计算
    # start_point： 非全量情况下，当前成分调仓之前的最新指数点位
    logger.info(f'start calc_point_composite_index')

    if all_flag:
        df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})  # 指数基点默认为1000点
    else:
        # 非全量情况下，获取计算区间对应的指数成分
        # 20250617 复合指数、股票和基金指数的等权情况下，更新start_date日期
        start_date = df_index[df_index['end_date'] <= start_date]['end_date'].max()
        if start_date == df_index['end_date'].min():
            df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})
            all_flag = True
        else:
            date_before = get_trading_day_last(engine, start_date)  # 调仓前最新日期
            df_result = pd.DataFrame({'end_date': [date_before], 'point': [start_point]})
        trading_days = get_trading_days(engine, start_date, end_date)
        df_index = df_index[(df_index['end_date'] >= start_date) & (df_index['end_date'] <= end_date)]

    # 查询区间内的成份指数日涨跌幅  secucode, end_date, ChangePCT
    df_pct, end_date = get_index_return(engine, df_index, start_date, end_date)
    logger.info(f'df_pct: {len(df_pct)}')

    # 样本变更日期
    date_lst = df_index['end_date'].drop_duplicates().tolist()
    # if balance_cycle == 0:  # 无再平衡
    #     df_result = process_balance_no_composite(df_index, df_pct, df_result)
    if balance_cycle == 0:  # 无再平衡
        pass
    elif balance_cycle == 1:  # 季度再平衡： 自然季度的首个交易日进行再平衡
        date_lst = date_lst + get_quarter_firstday(start_date, end_date, trading_days)
    elif balance_cycle == 2:  # 半年度再平衡： 自然半年度的首个交易日进行再平衡
        date_lst = date_lst + get_half_year_firstday(start_date, end_date, trading_days)
    else:  # 年度再平衡： 自然年度的首个交易日进行再平衡
        date_lst = date_lst + get_year_firstday(start_date, end_date, trading_days)

    df_result = process_balance_composite(date_lst, start_date, end_date, df_index, df_pct, df_result, all_flag)

    logger.info(f'calc_point_composite_index finish')
    return df_result, df_pct


# 计算基金指数点数-等权
def calc_point_by_equal_fund(engine, df_fund, start_date, end_date, trading_days, balance_cycle,
                             start_point, all_flag=True):
    # all_flag: 是否从指数基日开始全量计算
    # start_point： 非全量情况下，start_date当前成分调仓之前的最新指数点位

    logger.info(f'start calc_point_by_equal_fund')
    if all_flag:
        df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})  # 指数基点默认为1000点
    else:
        # 非全量情况下，获取计算区间对应的指数成分
        # 20250617 复合指数、股票和基金指数的等权情况下，更新start_date日期
        start_date = df_fund[df_fund['end_date'] <= start_date]['end_date'].max()
        if start_date == df_fund['end_date'].min():
            df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})
            all_flag = True
        else:
            date_before = get_trading_day_last(engine, start_date)  # 调仓前最新日期
            df_result = pd.DataFrame({'end_date': [date_before], 'point': [start_point]})
        trading_days = get_trading_days(engine, start_date, end_date)
        df_fund = df_fund[(df_fund['end_date'] >= start_date) & (df_fund['end_date'] <= end_date)]

    # 查询区间内的基金日涨跌幅  InnerCode, end_date, ChangePCT
    code_lst = str(tuple(df_fund['InnerCode'].drop_duplicates())).replace(',)', ')')
    df_pct = get_nvgr(engine, code_lst, start_date, end_date)
    logger.info(f'df_pct: {len(df_pct)}')

    date_lst = df_fund['end_date'].drop_duplicates().sort_values().tolist()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')

    if balance_cycle == 0:  # 无再平衡
        pass
        # df_result = process_balance_no(date_lst, date_cnt, end_date, df_fund, df_pct, df_result)
    elif balance_cycle == 1:  # 季度再平衡： 自然季度的首个交易日进行再平衡
        date_lst = date_lst + get_quarter_firstday(start_date, end_date, trading_days)
    elif balance_cycle == 2:  # 半年度再平衡： 自然半年度的首个交易日进行再平衡
        date_lst = date_lst + get_half_year_firstday(start_date, end_date, trading_days)
    else:  # 年度再平衡： 自然年度的首个交易日进行再平衡
        date_lst = date_lst + get_year_firstday(start_date, end_date, trading_days)

    df_result = process_balance(date_lst, start_date, end_date, df_fund, df_pct, df_result, all_flag)

    logger.info(f'calc_point_by_equal_fund finish')
    return df_result, df_pct


# 计算股票指数点数-等权
def calc_point_by_equal_stock(engine, df_stock, start_date, end_date, trading_days, balance_cycle,
                              start_point, all_flag=True):
    # all_flag: 是否从指数基日开始全量计算
    # start_point： 非全量情况下，start_date当前成分调仓之前的最新指数点位

    logger.info(f'start calc_point_by_equal_stock')
    if all_flag:
        df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})  # 指数基点默认为1000点
    else:
        # 非全量情况下，获取计算区间对应的指数成分
        # 20250617 复合指数、股票和基金指数的等权情况下，更新start_date日期
        start_date = df_stock[df_stock['end_date'] <= start_date]['end_date'].max()
        if start_date == df_stock['end_date'].min():
            df_result = pd.DataFrame({'end_date': [start_date], 'point': [base_point]})
            all_flag = True
        else:
            date_before = get_trading_day_last(engine, start_date)  # 调仓前最新日期
            df_result = pd.DataFrame({'end_date': [date_before], 'point': [start_point]})
        trading_days = get_trading_days(engine, start_date, end_date)
        df_stock = df_stock[(df_stock['end_date'] >= start_date) & (df_stock['end_date'] <= end_date)]

    # 查询区间内的股票日涨跌幅  InnerCode, end_date, ChangePCT
    code_lst = str(tuple(df_stock['InnerCode'].drop_duplicates())).replace(',)', ')')
    df_pct = get_pct(engine, code_lst, start_date, end_date)
    logger.info(f'df_pct: {len(df_pct)}')

    # 样本变更日期
    date_lst = df_stock['end_date'].drop_duplicates().sort_values().tolist()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')

    if balance_cycle == 0:  # 无再平衡
        pass
        # df_result = process_balance_no(date_lst, date_cnt, end_date, df_stock, df_pct, df_result)
    elif balance_cycle == 1:  # 季度再平衡： 自然季度的首个交易日进行再平衡
        date_lst = date_lst + get_quarter_firstday(start_date, end_date, trading_days)
    elif balance_cycle == 2:  # 半年度再平衡： 自然半年度的首个交易日进行再平衡
        date_lst = date_lst + get_half_year_firstday(start_date, end_date, trading_days)
    else:  # 年度再平衡： 自然年度的首个交易日进行再平衡
        date_lst = date_lst + get_year_firstday(start_date, end_date, trading_days)

    df_result = process_balance(date_lst, start_date, end_date, df_stock, df_pct, df_result, all_flag)

    logger.info(f'calc_point_by_equal_stock finish')
    return df_result, df_pct


# # 处理无再平衡
# def process_balance_no(date_lst, date_cnt, end_date, df_sample_all, df_pct, df_result):
#     logger.info(f'start process_balance_no')
#     for index, date in enumerate(date_lst):
#         point = 1000 if index == 0 else df_result['point'].iloc[-1]
#
#         if index < date_cnt - 1:
#             next_date = date_lst[index + 1]  # 计算该date到下一个样本调整日之间的数据
#         else:
#             next_date = end_date + relativedelta(days=1)  # 计算该date到最新交易日之间的数据
#         logger.info(f'date: {date}  next_date: {next_date}')
#
#         df_sample = df_sample_all[df_sample_all['end_date'] == date]
#
#         df_point_sample = process_equal(df_sample, df_pct, date, next_date, index, point)
#         if not df_point_sample.empty:
#             df_result = df_result.append(df_point_sample)
#
#     logger.info(f'process_balance_no finish')
#     return df_result


# # 处理无再平衡-复合指数
# def process_balance_no_composite(df_index, df_pct, df_result):
#     logger.info(f'start process_balance_no_composite')
#
#     point = df_result['point'].iloc[-1]
#
#     df_point = calc_point_weight(df_index, df_pct, point)
#     logger.info(f'df_point: {len(df_point)}')
#
#     df_point = df_point.sort_values('end_date')
#     if not df_point.empty:
#         df_result = df_result.append(df_point)
#
#     logger.info(f'process_balance_no_composite finish')
#     return df_result


# 处理再平衡
def process_balance(date_lst, start_date, end_date, df_sample_all, df_pct, df_result, all_flag):
    logger.info(f'start process_balance')

    date_lst = list(set(date_lst))
    date_lst.sort()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')

    for index, date in enumerate(date_lst):
        # point = 1000 if index == 0 else df_result['point'].iloc[-1]
        point = df_result['point'].iloc[-1]

        if index < date_cnt - 1:
            next_date = date_lst[index + 1]  # 计算该date到下一个样本调整日之间的数据
        else:
            next_date = end_date + relativedelta(days=1)  # 计算该date到最新交易日之间的数据
        # logger.info(f'date: {date}  next_date: {next_date}')

        df_sample = df_sample_all[df_sample_all['end_date'] == date]
        if df_sample.empty:  # 如果为空，表明date为 季度/半年度/年度 的第一个交易日
            date_max = df_sample_all[df_sample_all['end_date'] < date]['end_date'].max()
            # logger.info(f'date_max: {date_max}')
            df_sample = df_sample_all[df_sample_all['end_date'] == date_max]

        if index == 0 and all_flag and date == start_date:  # 基日点位默认1000, 不考虑基日的计算
            df_pct_period = df_pct[(df_pct['end_date'] > date) & (df_pct['end_date'] < next_date)]
        else:
            df_pct_period = df_pct[(df_pct['end_date'] >= date) & (df_pct['end_date'] < next_date)]
        if df_pct_period.empty:
            continue

        df_point_sample = process_equal(df_sample, df_pct_period, point)
        if not df_point_sample.empty:
            df_result = df_result.append(df_point_sample)

    logger.info(f'process_balance finish')
    return df_result


# 处理再平衡-复合指数
def process_balance_composite(date_lst, start_date, end_date, df_index, df_pct, df_result, all_flag):
    logger.info(f'start process_balance_composite')

    date_lst = list(set(date_lst))
    date_lst.sort()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')

    for index, date in enumerate(date_lst):
        # point = 1000 if index == 0 else df_result['point'].iloc[-1]
        point = df_result['point'].iloc[-1]

        if index < date_cnt - 1:
            next_date = date_lst[index + 1]  # 计算该date到下一个调整日之间的数据
        else:
            next_date = end_date + relativedelta(days=1)  # 计算该date到最新交易日之间的数据
        logger.info(f'date: {date}  next_date: {next_date}')

        if index == 0 and all_flag and date == start_date:  # 基日点位默认1000, 不考虑基日的计算
            df_pct_period = df_pct[(df_pct['end_date'] > date) & (df_pct['end_date'] < next_date)]
        else:
            df_pct_period = df_pct[(df_pct['end_date'] >= date) & (df_pct['end_date'] < next_date)]
        if df_pct_period.empty:
            continue

        df_point_period = calc_point_weight(df_index, df_pct_period, point)
        # pdb.set_trace()
        logger.info(f'df_point_period: {len(df_point_period)}')

        df_point_period = df_point_period.sort_values('end_date')
        if not df_point_period.empty:
            df_result = df_result.append(df_point_period)

    logger.info(f'process_balance_composite finish')
    return df_result


# 加权算法-复合指数
def calc_point_weight(df_index, df_pct, point):
    df_pct_period = df_pct.sort_values('end_date')
    df_cum_return = df_pct_period.groupby('secucode').apply(calc_cum_return)
    df_cum_return = df_cum_return.reset_index()
    df_cum_return = df_cum_return[['secucode', 'end_date', 'cum_return']]

    # 增加权重字段 weight
    df_cum_return = df_cum_return.sort_values('end_date')
    df_index = df_index.sort_values('end_date')
    df_cum_return = pd.merge_asof(df_cum_return, df_index, on='end_date', direction='backward', by='secucode')
    df_cum_return['cum_return_weighted'] = df_cum_return['cum_return'] * df_cum_return['weight']

    df_point_period = df_cum_return.groupby('end_date')['cum_return_weighted'].sum().reset_index()
    df_point_period['point'] = point * (1 + df_point_period['cum_return_weighted'])
    # pdb.set_trace()
    df_point_period = df_point_period[['end_date', 'point']]

    return df_point_period


# 规模加权算法
def calc_point_scale(df_sample, point):
    mv_total = df_sample['MV'].sum()
    df_sample['ChangePCT_Weighted'] = df_sample['ChangePCT'] * df_sample['MV'] / mv_total
    sum_pct = df_sample['ChangePCT_Weighted'].sum()
    point = point * (1 + sum_pct)

    return point


# 获取年度第一个交易日
def get_year_firstday(start_date, end_date, trading_days):
    # trading_days: 升序 list
    year_date = pd.date_range(start=start_date, end=end_date, freq='Y').tolist()
    firstday_lst = []
    s_trading_days = pd.Series(trading_days).sort_values()
    for d in year_date:
        s_d = s_trading_days[s_trading_days > d]
        if not s_d.empty:
            firstday_lst.append(s_d.min())

    return firstday_lst


# 获取半年度第一个交易日
def get_half_year_firstday(start_date, end_date, trading_days):
    # trading_days: 升序 list
    quarter_date = pd.date_range(start=start_date, end=end_date, freq='Q').tolist()
    half_year_date = [i for i in quarter_date if i.month in [6, 12]]

    firstday_lst = []
    s_trading_days = pd.Series(trading_days).sort_values()
    for d in half_year_date:
        s_d = s_trading_days[s_trading_days > d]
        if not s_d.empty:
            firstday_lst.append(s_d.min())

    return firstday_lst


# 获取季度第一个交易日
def get_quarter_firstday(start_date, end_date, trading_days):
    # trading_days: 升序 list
    quarter_date = pd.date_range(start=start_date, end=end_date, freq='Q').tolist()
    firstday_lst = []
    s_trading_days = pd.Series(trading_days).sort_values()
    for d in quarter_date:
        s_d = s_trading_days[s_trading_days > d]
        if not s_d.empty:
            firstday_lst.append(s_d.min())

    return firstday_lst


def process_equal(df_sample, df_pct, point):
    s_sample = df_sample['InnerCode'].drop_duplicates()  # 成份股
    sample_cnt = len(s_sample)  # 样本数
    logger.info(f'sample_cnt: {sample_cnt}')

    df_pct_sample = df_pct[df_pct['InnerCode'].isin(s_sample)]
    if df_pct_sample.empty:
        return pd.DataFrame()

    df_pct_sample = df_pct_sample.sort_values('end_date')
    df_point_sample = calc_point_equal(df_pct_sample, sample_cnt, point)  # 等权算法
    logger.info(f'df_point_sample: {len(df_point_sample)}')
    df_point_sample = df_point_sample.sort_values('end_date')

    return df_point_sample


# 计算累计收益
def calc_cum_return(df):
    df_return = df.sort_values('end_date')
    df_return['cum_return'] = (df_return['ChangePCT'] + 1).cumprod() - 1
    df_return['cum_return'] = round(df_return['cum_return'], 6)
    df_return = df_return[['end_date', 'cum_return']]
    return df_return


# 等权算法
def calc_point_equal(df_pct_sample, sample_cnt, point):
    df_cum_return = df_pct_sample.groupby('InnerCode').apply(calc_cum_return)
    df_cum_return = df_cum_return.reset_index()
    # pdb.set_trace()
    df_cum_return = df_cum_return[['end_date', 'cum_return']]

    df_point = df_cum_return.groupby('end_date')['cum_return'].sum().reset_index()
    df_point['point'] = point * (df_point['cum_return'] / sample_cnt + 1)
    df_point = df_point[['end_date', 'point']]
    # pdb.set_trace()

    return df_point


# 查询指数的日收益率
def get_index_return(engine, df_index, start_date, end_date):
    code_tuple = tuple(df_index['secucode'].drop_duplicates())
    logger.info(f'index_cnt: {len(code_tuple)}')
    code_lst_str = str(code_tuple).replace(',)', ')')

    query = f"""
        SELECT index_code, end_date, growth_rate
        FROM {index_daily_quote}
        WHERE index_code in {code_lst_str}
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
        
        union all
        
        SELECT index_code, end_date, growth_rate
        FROM {shzq_index_daily_quote}
        WHERE index_code in {code_lst_str}
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
        
    """
    df_index_gr = pd.read_sql(query, engine)
    df_index_gr = df_index_gr.drop_duplicates()
    logger.info(f'df_index_gr: {len(df_index_gr)}')

    # query = f"""
    #     SELECT index_code, end_date, close
    #     FROM {index_daily_quote}
    #     WHERE index_code in {code_lst_str}
    #     AND end_date >= '{start_date}'
    #     AND end_date <= '{end_date}'
    # """
    # df_index_price = pd.read_sql(query, engine)
    # df_index_price = df_index_price.drop_duplicates()
    # logger.info(f'df_index_price: {len(df_index_price)}')

    # 根据调仓日划分
    date_lst = df_index['end_date'].drop_duplicates().tolist()
    date_cnt = len(date_lst)
    end_date_max = None  # 所有样本指数均披露行情的最新行情日期
    df_lst = []
    for idx, dt in enumerate(date_lst):
        index_dt = df_index[df_index['end_date'] == dt]['secucode'].drop_duplicates()  # 该日期对应的样本指数
        if idx < date_cnt - 1:
            end = date_lst[idx + 1]
            df_dt = df_index_gr[(df_index_gr['index_code'].isin(index_dt)) &
                                (df_index_gr['end_date'] >= dt) &
                                (df_index_gr['end_date'] < end)]
        else:
            end = end_date
            df_dt = df_index_gr[(df_index_gr['index_code'].isin(index_dt)) &
                                (df_index_gr['end_date'] >= dt) &
                                (df_index_gr['end_date'] <= end)]

            end_date_max = df_dt.groupby('index_code')['end_date'].max().min()  # 获取最大日期
            logger.info(f'end_date_max: {end_date_max}')
            df_dt = df_dt[df_dt['end_date'] <= end_date_max]

        logger.info(f'end: {end} df_dt: {len(df_dt)}')
        df_lst.append(df_dt)
        # for code in index_dt:
        #     df_code = df_dt[df_dt['index_code'] == code]
        #     df_code = df_code.sort_values(by='end_date')
        #     df_code['return'] = df_code['close'] / df_code['close'].shift(1) - 1
        #     df_code = df_code.fillna(0)
        #     df_lst.append(df_code)

    logger.info(f'df_lst: {len(df_lst)}')
    df_nvgr = pd.concat(df_lst, ignore_index=True)
    df_nvgr = df_nvgr.rename(columns={'index_code': 'secucode', 'growth_rate': 'ChangePCT'})
    df_nvgr = df_nvgr[['secucode', 'end_date', 'ChangePCT']]
    return df_nvgr, end_date_max


# 查询区间内的基金复权净值日增长率(%)
def get_nvgr(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, TradingDay as end_date, NVRDailyGrowthRate as ChangePCT
              from jydb.{MF_FundNetValueRe}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_nvgr = pd.read_sql(sql, engine)
    df_nvgr = df_nvgr.drop_duplicates()
    # logger.info(f'df_nvgr: {len(df_nvgr)}')

    df_nvgr['ChangePCT'] = df_nvgr['ChangePCT'] / 100
    if not df_nvgr.empty:
        # 特殊处理非交易日数据
        df_nvgr = process_fund_growth_rate(engine, start_date, end_date, df_nvgr)
    return df_nvgr


# 查询区间内的基金复权单位净值增长率、单位净值和基金份额
def get_nv_size(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate, UnitNV
              from jydb.{MF_FundNetValueRe}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_nv = pd.read_sql(sql, engine)
    # logger.info(sql)
    df_nv = df_nv.drop_duplicates()
    df_nv['NVRDailyGrowthRate'] = df_nv['NVRDailyGrowthRate'] / 100

    if not df_nv.empty:
        # 特殊处理非交易日数据
        df_nv = process_fund_growth_rate(engine, start_date, end_date, df_nv)
    logger.info(f'df_nv: {len(df_nv)}')

    quarter_date = pd.date_range(end=start_date, periods=1, freq='Q')
    quarter_date = quarter_date.tolist()[0]
    logger.info(f'start_date: {start_date}  quarter_date: {quarter_date}')
    sql = f'''select InnerCode, EndDate, EndShares
              from jydb.{MF_SharesChange}
              where InnerCode in {code_lst} and EndDate between '{quarter_date}' and '{end_date}' and StatPeriod=3
    '''
    df_shares = pd.read_sql(sql, engine)
    df_shares = df_shares.drop_duplicates()
    logger.info(f'df_shares: {len(df_shares)}')

    # 近似合并
    def merge_group(df1, df2):
        left = df1.sort_values('EndDate')
        right = df2[df2['InnerCode'] == df1.name]
        right = right.sort_values('EndDate')
        df = pd.merge_asof(left, right, on='EndDate', direction='backward')
        return df

    df_nv_shares = df_nv.groupby('InnerCode').apply(merge_group, df2=df_shares)
    df_nv_shares = df_nv_shares.reset_index()
    df_nv_shares['size'] = df_nv_shares['UnitNV'] * df_nv_shares['EndShares']
    df_nv_size = df_nv_shares[['InnerCode', 'EndDate', 'NVRDailyGrowthRate', 'size']]
    return df_nv_size


# 查询股票分红： CashDiviAShare(元)
def get_divi(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, ExDiviDate, CashDiviAShare
              from jydb.{LC_Dividend} 
              where InnerCode in {code_lst} and ExDiviDate between '{start_date}' and '{end_date}'
    '''
    df_divi = pd.read_sql(sql, engine)
    df_divi = df_divi.drop_duplicates()

    # 按天汇总
    if not df_divi.empty:
        df_divi = df_divi.groupby(['InnerCode', 'ExDiviDate'])['CashDiviAShare'].sum().reset_index()
    return df_divi


# 查询区间内的股票日涨跌幅(%)和流通市值(万元)
def get_pct_mv(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, TradingDay as end_date, ChangePCT, NegotiableMV * 10000 as NegotiableMV
              from jydb.{QT_Performance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, ChangePCT, NegotiableMV
              from jydb.{LC_STIBPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, ChangePCT, NegotiableMV
              from jydb.{CS_HKStockPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_pct_mv = pd.read_sql(sql, engine)
    df_pct_mv = df_pct_mv.drop_duplicates()
    # logger.info(f'df_pct_mv: {len(df_pct_mv)}')

    df_pct_mv['ChangePCT'] = df_pct_mv['ChangePCT'] / 100
    # df_pct_mv['NegotiableMV'] = df_pct_mv['NegotiableMV'] * 10000
    return df_pct_mv


# 查询区间内的股票-流通市值(万元)
def get_mv(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, TradingDay as end_date, NegotiableMV * 10000 as NegotiableMV
              from jydb.{QT_Performance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, NegotiableMV
              from jydb.{LC_STIBPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, NegotiableMV
              from jydb.{CS_HKStockPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_mv = pd.read_sql(sql, engine)
    df_mv = df_mv.drop_duplicates()

    # df_mv['NegotiableMV'] = df_mv['NegotiableMV'] * 10000
    return df_mv


# 查询区间内的股票日涨跌幅(%)
def get_pct(engine, code_lst, start_date, end_date):
    sql = f'''select InnerCode, TradingDay as end_date, ChangePCT
              from jydb.{QT_Performance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, ChangePCT
              from jydb.{LC_STIBPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
              
              union all
              
              select InnerCode, TradingDay as end_date, ChangePCT
              from jydb.{CS_HKStockPerformance}
              where InnerCode in {code_lst} and TradingDay between '{start_date}' and '{end_date}'
    '''
    df_pct = pd.read_sql(sql, engine)
    df_pct = df_pct.drop_duplicates()
    # logger.info(f'df_pct: {len(df_pct)}')

    df_pct['ChangePCT'] = df_pct['ChangePCT'] / 100
    return df_pct


# 获取上一个交易日
def get_trading_day_last(engine, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    if df.empty:
        result = pd.to_datetime('1990-12-18')
        logger.info(f'result: {result}')
    else:
        result = df['TradingDate'].iloc[0]

    return result


# 获取下一个交易日
def get_trading_day_next(engine, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{today}' 
              order by TradingDate limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].iloc[0]

    return result


# 获取区间交易日
def get_trading_days(engine, start_date, end_date):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate between '{start_date}' and '{end_date}' 
              order by TradingDate 
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()

    return result


# 日频定时任务：计算自定义指数的每日点位和日涨跌幅 ----------------------------------------------------------
def compute_ci_nv():
    logger.info(f'start compute_ci_nv ----------------')
    engine = DbUtil.get_engine('zhijunfund')

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询自定义指数基本信息
    # index_id, base_date, index_type, weight_method, balance_cycle, bench_code
    df_index_all = get_basic_info_all(engine)
    logger.info(f'df_index_all: {len(df_index_all)}')

    # 查询净值表中每个指数的最新净值和对应日期
    df_nv_latest = get_index_nv_latest(engine)
    logger.info(f'df_nv_latest: {len(df_nv_latest)}')
    index_enddate_dict = dict(zip(df_nv_latest['index_id'], df_nv_latest['end_date']))
    index_point_dict = dict(zip(df_nv_latest['index_id'], df_nv_latest['nv']))

    # 循环每个指数，进行计算
    for index, row in df_index_all.iterrows():
        index_id = row['index_id']
        base_date = row['base_date']
        logger.info(f'[compute_ci_nv] index_id: {index_id} base_date：{base_date}')
        index_type = row['index_type']
        weight_method = row['weight_method']
        balance_cycle = row['balance_cycle']

        try:
            nv_end_date = index_enddate_dict.get(index_id)
            start_point = index_point_dict.get(index_id)
            if nv_end_date is None:
                start_date = base_date
                all_flag = True
            else:
                start_date = get_trading_day_next(engine, nv_end_date)  # 下一个交易日作为计算区间起始日期
                all_flag = False
            logger.info(f'start_date: {start_date} all_flag: {all_flag}')
            if start_date > td_last:  # 如果起始日期 大于 最新交易日，跳过该指数的计算
                continue

            compute_nv_by_index(index_id, index_type, start_date, td_last, nv_end_date, weight_method, balance_cycle,
                                start_point, all_flag)
        except Exception as e:
            logger.error(f'[compute_ci_nv] error: {index_id}')
            logger.error(traceback.format_exc())

    logger.info(f'compute_ci_nv finish')


def compute_nv_by_index(index_id, index_type, start_date, td_last, nv_end_date, weight_method, balance_cycle,
                        start_point, all_flag):
    # all_flag 为 True时，不会用到 start_point参数值
    # 返回各成分的日收益率 df_pct
    if index_type == 1:
        # df_pct：secucode, end_date, ChangePCT
        df_nv, df_pct = compute_nv_composite(index_id, start_date, td_last, balance_cycle, all_flag)
    elif index_type == 2:
        # df_pct： InnerCode, end_date, ChangePCT
        df_nv, df_pct = compute_nv_stock(index_id, start_date, td_last, weight_method, balance_cycle, start_point, all_flag)
    else:
        # df_pct： InnerCode, end_date, ChangePCT
        df_nv, df_pct = compute_nv_fund(index_id, start_date, td_last, weight_method, balance_cycle, start_point, all_flag)

    # 计算日涨跌幅
    df_nv = df_nv[df_nv['end_date'] >= start_date]
    if not all_flag:
        df_nv = df_nv.append(pd.DataFrame({'end_date': [nv_end_date], 'point': [start_point]}))
    logger.info(f'df_nv: {len(df_nv)}')

    df_nv = df_nv.sort_values('end_date')
    df_nv['growth_rate'] = df_nv['point'] / df_nv['point'].shift() - 1
    df_nv['growth_rate'] = df_nv['growth_rate'].fillna(0)
    if not all_flag:
        df_nv = df_nv[df_nv['end_date'] > nv_end_date]

    # 入库
    df_nv['index_id'] = index_id
    df_nv = df_nv.rename(columns={'point': 'nv'})
    write_db(df_nv, SHZQ_CustomIndex_NV)

    logger.info(f'compute_nv_by_index finish: {index_id}')

    return df_nv, df_pct


def write_db(df, table_name):
    engine = DbUtil.get_engine('jywinnet')
    db_cnt = len(df)
    logger.info(f'db_cnt: {db_cnt}')
    if db_cnt > 0:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done -----')
    else:
        logger.info(f'no new_data')


def compute_nv_composite(index_id, start_date, td_last, balance_cycle, all_flag):
    logger.info(f'start compute_nv_composite')
    engine = DbUtil.get_engine('zhijunfund')

    # 调仓日、各指数成分及其权重
    df_composite = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite: {len(df_composite)}')
    if df_composite.empty:
        return pd.DataFrame()

    trading_days = get_trading_days(engine, start_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 针对start_date，获取最近一次调仓日期之前的最新点位，无则设置1000
    start_point = get_start_point(engine, index_id, df_composite, start_date)
    logger.info(f'start_point: {start_point}')

    # 最新计算至所有样本指数均披露行情的最新行情日期
    df_point, df_pct = calc_point_composite_index(engine, df_composite, start_date, td_last, trading_days,
                                             balance_cycle, start_point, all_flag)
    logger.info(f'df_point: {len(df_point)}')

    return df_point, df_pct


def compute_nv_stock(index_id, start_date, td_last, weight_method, balance_cycle, start_point, all_flag):
    logger.info(f'start compute_nv_stock')
    engine = DbUtil.get_engine('zhijunfund')

    # 调仓日、各指数成分及其权重
    df_composite = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite: {len(df_composite)}')
    if df_composite.empty:
        return pd.DataFrame()

    # if weight_method == 1:  # 如果是等权，设置权重字段
    #     df_composite['weight'] = df_composite.groupby('end_date')['InnerCode'].transform('count')
    #     df_composite['weight'] = 1 / df_composite['weight']

    trading_days = get_trading_days(engine, start_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    if weight_method == 2:  # 规模加权
        logger.info(f'start_point: {start_point}')
        df_point = calc_point_by_scale_stock(engine, df_composite, start_date, td_last, trading_days,
                                             start_point, all_flag)
        df_pct = None  # 规模加权不需要返回，置空
    else:  # if weight_method == 1:  # 等权
        # 针对start_date，获取最近一次调仓日期之前的最新点位，无则设置1000
        start_point = get_start_point(engine, index_id, df_composite, start_date)
        logger.info(f'start_point: {start_point}')
        df_point, df_pct = calc_point_by_equal_stock(engine, df_composite, start_date, td_last, trading_days,
                                                     balance_cycle, start_point, all_flag)

    logger.info(f'df_point: {len(df_point)}')

    return df_point, df_pct


def compute_nv_fund(index_id, start_date, td_last, weight_method, balance_cycle, start_point, all_flag):
    logger.info(f'start compute_nv_fund')
    engine = DbUtil.get_engine('zhijunfund')

    # 调仓日、各指数成分及其权重
    df_composite = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite: {len(df_composite)}')
    if df_composite.empty:
        return pd.DataFrame()

    # if weight_method == 1:  # 如果是等权，设置权重字段
    #     df_composite['weight'] = df_composite.groupby('end_date')['InnerCode'].transform('count')
    #     df_composite['weight'] = 1 / df_composite['weight']

    trading_days = get_trading_days(engine, start_date, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    if weight_method == 2:  # 规模加权
        logger.info(f'start_point: {start_point}')
        df_point = calc_point_by_scale_fund(engine, df_composite, start_date, td_last, trading_days,
                                             start_point, all_flag)
        df_pct = None  # 规模加权不需要返回，置空
    else:  # if weight_method == 1:  # 等权
        # 针对start_date，获取最近一次调仓日期之前的最新点位，无则设置1000
        start_point = get_start_point(engine, index_id, df_composite, start_date)
        logger.info(f'start_point: {start_point}')
        df_point, df_pct = calc_point_by_equal_fund(engine, df_composite, start_date, td_last, trading_days,
                                                    balance_cycle, start_point, all_flag)

    logger.info(f'df_point: {len(df_point)}')

    return df_point, df_pct


# # 针对start_date，获取最近一次调仓日期之前的最新点位，无则设置1000
def get_start_point(engine, index_id, df_composite, start_date):
    adjust_date = df_composite[df_composite['end_date'] <= start_date]['end_date'].max()
    if pd.isna(adjust_date):
        return base_point

    date_before = get_trading_day_last(engine, adjust_date)

    sql = f'''
          select nv
          from jywinnet.{SHZQ_CustomIndex_NV}
          where index_id='{index_id}' and end_date='{date_before}'
    '''
    df_nv = pd.read_sql(sql, engine)
    if df_nv.empty:
        return base_point

    point = df_nv['nv'].iloc[0]
    return point


def get_index_nv_latest(engine):
    sql = f'''
            select a.index_id, a.end_date, a.nv
            from jywinnet.{SHZQ_CustomIndex_NV} a
            inner join (
              select index_id, max(end_date) as end_date
              from jywinnet.{SHZQ_CustomIndex_NV}
              group by index_id
            ) b on b.index_id=a.index_id and b.end_date=a.end_date
    '''
    df_max_enddate = pd.read_sql(sql, engine)
    return df_max_enddate


def get_index_weight_latest(engine):
    sql = f'''
          select index_id, max(end_date) as end_date
          from jywinnet.{SHZQ_CustomIndex_Weight}
          group by index_id
    '''
    df_max_enddate = pd.read_sql(sql, engine)
    return df_max_enddate


def get_index_daily_weight_latest(engine):
    sql = f'''
          select index_id, max(end_date) as end_date
          from jywinnet.{SHZQ_CustomIndex_Weight_Daily}
          group by index_id
    '''
    df_max_enddate = pd.read_sql(sql, engine)
    return df_max_enddate


# 日频定时任务：成分的日频权重 SHZQ_CustomIndex_Weight_Daily -------------------------------------
def compute_ci_daily_weight():
    logger.info(f'start compute_ci_daily_weight ----------------')
    engine = DbUtil.get_engine('zhijunfund')

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询自定义指数基本信息
    # index_id, base_date, index_type, weight_method, balance_cycle, bench_code
    df_index_all = get_basic_info_all(engine)
    logger.info(f'df_index_all: {len(df_index_all)}')

    # 查询日频权重表中每个指数的最新日期
    df_weight_latest = get_index_daily_weight_latest(engine)
    logger.info(f'df_weight_latest: {len(df_weight_latest)}')
    index_enddate_dict = dict(zip(df_weight_latest['index_id'], df_weight_latest['end_date']))

    base_date_min = df_index_all['base_date'].min()
    trading_days = get_trading_days(engine, base_date_min, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 循环每个指数，进行计算
    for index, row in df_index_all.iterrows():
        index_id = row['index_id']
        base_date = row['base_date']
        logger.info(f'[compute_weight] index_id: {index_id} base_date：{base_date}')
        index_type = row['index_type']
        weight_method = row['weight_method']
        balance_cycle = row['balance_cycle']

        try:
            start_date = index_enddate_dict.get(index_id)
            if start_date is None:
                start_date = base_date
                all_flag = True
            else:
                all_flag = False
            logger.info(f'all_flag: {all_flag} start_date: {start_date}')

            # 定时任务：df_pct 置空，数据从下一级方法中查询
            df_pct = None
            compute_daily_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                                          index_type, weight_method, balance_cycle, all_flag)
        except Exception as e:
            logger.error(f'[compute_ci_daily_weight] error: {index_id}')
            logger.error(traceback.format_exc())

    logger.info(f'compute_ci_daily_weight finish')


# 日频定时任务：成分的调仓前后权重 SHZQ_CustomIndex_Weight ---------------------------------------------
def compute_ci_adjust_weight():
    logger.info(f'start compute_ci_adjust_weight ----------------')
    engine = DbUtil.get_engine('zhijunfund')

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询自定义指数基本信息
    # index_id, base_date, index_type, weight_method, balance_cycle, bench_code
    df_index_all = get_basic_info_all(engine)
    logger.info(f'df_index_all: {len(df_index_all)}')

    # 查询调仓权重表中每个指数的最新调仓日期
    df_weight_latest = get_index_weight_latest(engine)
    logger.info(f'df_weight_latest: {len(df_weight_latest)}')
    index_enddate_dict = dict(zip(df_weight_latest['index_id'], df_weight_latest['end_date']))

    base_date_min = df_index_all['base_date'].min()
    trading_days = get_trading_days(engine, base_date_min, td_last)
    logger.info(f'trading_days: {len(trading_days)}')

    # 循环每个指数，进行计算
    for index, row in df_index_all.iterrows():
        index_id = row['index_id']
        base_date = row['base_date']
        logger.info(f'[compute_weight] index_id: {index_id} base_date：{base_date}')
        index_type = row['index_type']
        weight_method = row['weight_method']
        balance_cycle = row['balance_cycle']

        try:
            start_date = index_enddate_dict.get(index_id)
            if start_date is None:
                start_date = base_date
                all_flag = True
            else:
                all_flag = False
            logger.info(f'all_flag: {all_flag} start_date: {start_date}')

            # 定时任务：df_pct 置空，数据从下一级方法中查询
            df_pct = None
            compute_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                                    index_type, weight_method, balance_cycle, all_flag)
        except Exception as e:
            logger.error(f'[compute_ci_adjust_weight] error: {index_id}')
            logger.error(traceback.format_exc())

    logger.info(f'compute_ci_adjust_weight finish')


# 指定指数的日频权重计算
def compute_daily_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                                  index_type, weight_method, balance_cycle, all_flag):
    engine = DbUtil.get_engine('zhijunfund')

    df_composite_all = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite_all: {len(df_composite_all)}')
    df_composite = df_composite_all[df_composite_all['end_date'] <= td_last]
    logger.info(f'[<= td_last] df_composite: {len(df_composite)}')

    if df_composite.empty:
        return

    if all_flag:
        date_lst = [i for i in trading_days if start_date <= i <= td_last]
    else:
        date_lst = [i for i in trading_days if start_date < i <= td_last]
    logger.info(f'date_lst: {len(date_lst)}')

    if balance_cycle == 0:  # 无再平衡
        balance_date_lst = []
    elif balance_cycle == 1:  # 季度再平衡： 自然季度的首个交易日进行再平衡
        balance_date_lst = get_quarter_firstday(start_date, td_last, trading_days)
    elif balance_cycle == 2:  # 半年度再平衡： 自然半年度的首个交易日进行再平衡
        balance_date_lst = get_half_year_firstday(start_date, td_last, trading_days)
    else:  # 年度再平衡： 自然年度的首个交易日进行再平衡
        balance_date_lst = get_year_firstday(start_date, td_last, trading_days)

    date_lst = list(set(date_lst))
    date_lst.sort()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')
    if date_cnt == 0:
        return

    if index_type == 1:
        df_weight = compute_daily_weight_composite(df_composite, weight_method, df_pct, date_lst, balance_date_lst)
    elif index_type == 2:
        df_weight = compute_daily_weight_stock(df_composite, weight_method, df_pct, date_lst, balance_date_lst)
    else:
        df_weight = compute_daily_weight_fund(df_composite, weight_method, df_pct, date_lst, balance_date_lst)

    if df_weight.empty:
        return

    # 入库 ------------------------------
    df_weight['index_id'] = index_id

    # 设置字段 if_effected
    date_max = df_weight['end_date'].max()
    df_weight['if_effected'] = np.where(df_weight['end_date'] == date_max, 1, 0)

    # 更新字段 if_effected
    if len(df_weight) > 0:
        engine = DbUtil.get_engine('jywinnet')
        sql = f'''update {SHZQ_CustomIndex_Weight_Daily} set if_effected=0 
                  where index_id='{index_id}' and if_effected=1'''
        with engine.connect() as conn:
            conn.execute(sql)
        logger.info(f'update if_effected done')

    write_db(df_weight, SHZQ_CustomIndex_Weight_Daily)

    logger.info(f'compute_daily_weight_by_index finish: {index_id}')


# 指定指数的计算
def compute_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                            index_type, weight_method, balance_cycle, all_flag=True):
    # all_flag：是否全量计算
    # start_date：非全量计算时，计算范围为大于该日期的调仓日
    engine = DbUtil.get_engine('zhijunfund')

    df_composite_all = get_constituent_composite(engine, index_id)  # end_date, secucode, InnerCode, weight
    logger.info(f'df_composite_all: {len(df_composite_all)}')
    df_composite = df_composite_all[df_composite_all['end_date'] <= td_last]
    logger.info(f'[<= td_last] df_composite: {len(df_composite)}')

    if not all_flag:
        df_composite = df_composite[df_composite['end_date'] > start_date]
        logger.info(f'[> start_date] df_composite: {len(df_composite)}')

    if df_composite.empty:
        return

    # 获取：调仓日+再平衡日期
    date_lst = df_composite['end_date'].drop_duplicates().tolist()
    logger.info(f'date_lst: {len(date_lst)}')

    if balance_cycle == 0:  # 无再平衡
        pass
    elif balance_cycle == 1:  # 季度再平衡： 自然季度的首个交易日进行再平衡
        date_lst = date_lst + get_quarter_firstday(start_date, td_last, trading_days)
    elif balance_cycle == 2:  # 半年度再平衡： 自然半年度的首个交易日进行再平衡
        date_lst = date_lst + get_half_year_firstday(start_date, td_last, trading_days)
    else:  # 年度再平衡： 自然年度的首个交易日进行再平衡
        date_lst = date_lst + get_year_firstday(start_date, td_last, trading_days)

    date_lst = list(set(date_lst))
    date_lst.sort()
    date_cnt = len(date_lst)
    logger.info(f'date_cnt: {date_cnt}')

    if index_type == 1:
        df_weight = compute_weight_composite(df_composite, df_composite_all, weight_method, df_pct, date_lst)
    elif index_type == 2:
        df_weight = compute_weight_stock(df_composite, df_composite_all, weight_method, df_pct, date_lst)
    else:
        df_weight = compute_weight_fund(df_composite, df_composite_all, weight_method, df_pct, date_lst)

    if df_weight.empty:
        return

    # 入库
    df_weight['index_id'] = index_id
    write_db(df_weight, SHZQ_CustomIndex_Weight)

    logger.info(f'compute_weight_by_index finish: {index_id}')


# 20241115 计算等权算法中调仓前的实际权重：成分i初始权重*（1+成分i的区间累计收益率）/sum[成分i初始权重*(1+成分i的区间累计收益率)]
def compute_actual_weigth(df, df_pct, start, end, type):
    if type == 'composite':  # 复合指数
        df_weight = df_pct[df_pct['secucode'].isin(df['secucode']) &
                           (df_pct['end_date'] >= start) &
                           (df_pct['end_date'] < end)]
        df_weight['ChangePCT'] = df_weight['ChangePCT'] + 1
        df_weight = df_weight.groupby('secucode')['ChangePCT'].prod().reset_index()
        df_weight = df_weight.join(df[['secucode', 'weight_before']].set_index('secucode'), on='secucode')
        df_weight['weight_before'] = df_weight['weight_before'] * df_weight['ChangePCT']
        df_weight = df_weight[['secucode', 'weight_before']]

    else:  # 股票指数/基金指数
        df_weight = df_pct[df_pct['InnerCode'].isin(df['inner_code']) &
                           (df_pct['end_date'] >= start) &
                           (df_pct['end_date'] < end)]
        df_weight['ChangePCT'] = df_weight['ChangePCT'] + 1
        df_weight = df_weight.groupby('InnerCode')['ChangePCT'].prod().reset_index()

        df_weight = df_weight.join(df[['inner_code', 'weight_before']].set_index('inner_code'), on='InnerCode')
        df_weight['weight_before'] = df_weight['weight_before'] * df_weight['ChangePCT']
        df_weight = df_weight[['InnerCode', 'weight_before']]
        df_weight = df_weight.rename(columns={'InnerCode': 'inner_code'})

    df_weight['weight_before'] = df_weight['weight_before'] / df_weight['weight_before'].sum()
    return df_weight


# 复合指数-日频权重-指定指数的计算
def compute_daily_weight_composite(df_composite, weight_method, df_pct, date_lst, balance_date_lst):
    # df_weight： end_date, inner_code, weight, if_effected
    # 复合指数的权重是用户输入或者等权的

    if df_pct is None:  # 适用于定时任务
        # 查询区间内的成份指数日涨跌幅  secucode, end_date, ChangePCT
        engine = DbUtil.get_engine('zhijunfund')
        start_date = df_composite[df_composite['end_date'] <= date_lst[0]]['end_date'].max()
        code_str = str(tuple(df_composite[df_composite['end_date'] >= start_date]['secucode']
                             .drop_duplicates())).replace(',)', ')')
        # index_code, end_date, growth_rate
        df_pct = get_component_index_return(engine, code_str, start_date, date_lst[-1])
        df_pct = df_pct.rename(columns={'index_code': 'secucode', 'growth_rate': 'ChangePCT'})
        logger.info(f'df_pct: {len(df_pct)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        # dt对应的持仓
        date_max_tmp = df_composite[df_composite['end_date'] <= dt]['end_date'].max()
        df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        if dt not in balance_date_lst:  # 非再平衡日
            if dt in df_composite['end_date'].values:  # 调仓日
                # 用户输入 或 等权 都使用表中数据
                df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
                df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})
            else:
                # 计算实际权重
                # df_actual_weigth: secucode, weight_before
                df_tmp = df_composite_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_before'})
                df_weight_dt = compute_actual_weigth(df_tmp, df_pct, date_max_tmp, dt, 'composite')
                df_weight_dt = df_weight_dt.join(df_composite_dt[['secucode', 'InnerCode']].set_index('secucode'), on='secucode')
                df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code', 'weight_before': 'weight'})
                df_weight_dt = df_weight_dt[['inner_code', 'weight']]

        else:  # 再平衡日
            # 用户输入 或 等权 都使用表中数据
            df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
            df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})

        if not df_weight_dt.empty:
            df_weight_dt['end_date'] = dt
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    df_weight = df_weight[['end_date', 'inner_code', 'weight']]
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


# 复合指数-调仓前后权重-指定指数的计算
def compute_weight_composite(df_composite, df_composite_all, weight_method, df_pct, date_lst):
    # df_weight： end_date, inner_code, weight_before, weight_after, adjust_date
    # 复合指数的权重是用户输入或者等权的

    if df_pct is None:  # 适用于定时任务
        # 查询区间内的成份指数日涨跌幅  secucode, end_date, ChangePCT
        engine = DbUtil.get_engine('zhijunfund')
        start_date = date_lst[0]
        df_date_tmp = df_composite_all[df_composite_all['end_date'] < start_date]
        if not df_date_tmp.empty:
            start_date = df_date_tmp['end_date'].max()

        code_str = str(tuple(df_composite_all[df_composite_all['end_date'] >= start_date]['secucode']
                             .drop_duplicates())).replace(',)', ')')
        # index_code, end_date, growth_rate
        df_pct = get_component_index_return(engine, code_str, start_date, date_lst[-1])
        df_pct = df_pct.rename(columns={'index_code': 'secucode', 'growth_rate': 'ChangePCT'})
        logger.info(f'df_pct: {len(df_pct)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        # dt对应的持仓
        df_composite_dt = df_composite[df_composite['end_date'] == dt]
        if df_composite_dt.empty:
            # 如果为空，说明为再平衡日期
            date_max_tmp = df_composite[df_composite['end_date'] < dt]['end_date'].max()
            df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        # dt之前对应的持仓
        df_composite_old = df_composite_all[df_composite_all['end_date'] < dt]

        # 用户输入 或 等权 都使用表中数据
        df_weight_dt = df_composite_dt[['end_date', 'InnerCode', 'weight', 'secucode']].drop_duplicates()
        df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date',
                                                    'InnerCode': 'inner_code', 'weight': 'weight_after'})
        # 增加 weight_before
        if df_composite_old.empty:
            df_weight_dt['weight_before'] = 0
        else:
            dt_max = df_composite_old['end_date'].max()
            df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max]
            df_tmp = df_tmp.rename(columns={'end_date': 'adjust_date',
                                            'InnerCode': 'inner_code', 'weight': 'weight_before'})
            # df_actual_weigth: secucode, weight_before
            df_actual_weigth = compute_actual_weigth(df_tmp, df_pct, dt_max, dt, 'composite')
            df_weight_dt = df_weight_dt.join(df_actual_weigth.set_index('secucode'), on='secucode')
            # 20241112 增加剔除成分
            df_tmp = df_tmp[~df_tmp['inner_code'].isin(df_weight_dt['inner_code'])]
            df_tmp = df_tmp[['adjust_date', 'inner_code', 'secucode', 'weight_before']]
            if not df_tmp.empty:
                df_tmp['weight_after'] = 0
                df_weight_dt = df_weight_dt.append(df_tmp)

        if not df_weight_dt.empty:
            df_weight_dt['end_date'] = dt
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    df_weight = df_weight[['end_date', 'adjust_date', 'inner_code', 'weight_before', 'weight_after']]
    df_weight = df_weight.fillna({'weight_before': 0})
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


# 股票指数-日频权重-指定指数的计算
def compute_daily_weight_stock(df_composite, weight_method, df_pct, date_lst, balance_date_lst):
    # df_weight： end_date, inner_code, weight, if_effected
    # 股票指数的权重是等权或者规模加权的

    # 查询区间内的股票流通市值、股票分红
    df_mv = None
    df_divi = None
    engine = DbUtil.get_engine('zhijunfund')

    if weight_method == 1 and df_pct is None:  # 适用于定时任务
        # 查询区间内的股票日涨跌幅  InnerCode, end_date, ChangePCT
        start_date = df_composite[df_composite['end_date'] <= date_lst[0]]['end_date'].max()
        code_str = str(tuple(df_composite[df_composite['end_date'] >= start_date]['InnerCode']
                             .drop_duplicates())).replace(',)', ')')
        df_pct = get_pct(engine, code_str, start_date, date_lst[-1])
        logger.info(f'df_pct: {len(df_pct)}')

    if weight_method == 2:  # 规模加权
        start_date = date_lst[0]
        end_date = date_lst[-1]

        dt_max = df_composite[df_composite['end_date'] <= start_date]['end_date'].max()
        df_tmp = df_composite[df_composite['end_date'] >= dt_max].drop_duplicates()
        code_lst = str(tuple(df_tmp['InnerCode'].drop_duplicates())).replace(',)', ')')
        # 查询区间内的股票流通市值
        df_mv = get_mv(engine, code_lst, start_date, end_date)  # InnerCode, end_date, NegotiableMV
        logger.info(f'df_mv: {len(df_mv)}')

        # 查询区间内的股票分红
        df_divi = get_divi(engine, code_lst, start_date, end_date)  # InnerCode, ExDiviDate, CashDiviAShare
        df_divi = df_divi.rename(columns={'ExDiviDate': 'end_date'})
        logger.info(f'df_divi: {len(df_divi)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        date_max_tmp = df_composite[df_composite['end_date'] <= dt]['end_date'].max()
        df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        if weight_method == 2:  # 规模加权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode']]
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date'})
            df_weight_dt['end_date'] = dt
            df_weight_dt = calc_stock_weight_dt(df_weight_dt, df_mv, df_divi)
            df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})
            df_weight_dt = df_weight_dt[['end_date', 'inner_code', 'weight']]

        else:  # 等权
            if dt not in balance_date_lst:  # 非再平衡日
                if dt in df_composite['end_date'].values:  # 调仓日
                    # 等权使用表中数据
                    df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
                    df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})
                else:
                    # 计算实际权重
                    # df_actual_weigth: inner_code, weight_before
                    df_tmp = df_composite_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_before'})
                    df_weight_dt = compute_actual_weigth(df_tmp, df_pct, date_max_tmp, dt, 'stock')
                    df_weight_dt = df_weight_dt.rename(columns={'weight_before': 'weight'})
                    df_weight_dt = df_weight_dt[['inner_code', 'weight']]

            else:  # 再平衡日
                # 等权使用表中数据
                df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
                df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})

        if not df_weight_dt.empty:
            df_weight_dt['end_date'] = dt
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


# 股票指数-调仓前后权重-指定指数的计算
def compute_weight_stock(df_composite, df_composite_all, weight_method, df_pct, date_lst):
    # df_weight： end_date, inner_code, weight_before, weight_after, adjust_date
    # 股票指数的权重是等权或者规模加权的

    # 查询区间内的股票流通市值、股票分红
    df_mv = None
    df_divi = None
    engine = DbUtil.get_engine('zhijunfund')

    if weight_method == 1 and df_pct is None:  # 适用于定时任务
        # 查询区间内的股票日涨跌幅  InnerCode, end_date, ChangePCT
        start_date = date_lst[0]
        df_date_tmp = df_composite_all[df_composite_all['end_date'] < start_date]
        if not df_date_tmp.empty:
            start_date = df_date_tmp['end_date'].max()

        code_str = str(tuple(df_composite_all[df_composite_all['end_date'] >= start_date]['InnerCode']
                             .drop_duplicates())).replace(',)', ')')
        df_pct = get_pct(engine, code_str, start_date, date_lst[-1])
        logger.info(f'df_pct: {len(df_pct)}')

    if weight_method == 2:  # 规模加权
        start_date = date_lst[0]
        end_date = date_lst[-1]

        df_composite_old = df_composite_all[df_composite_all['end_date'] < start_date]
        if not df_composite_old.empty:
            # 调仓前权重对应的日期
            start_date = get_trading_day_last(engine, start_date)

        dt_max = df_composite_old['end_date'].max()
        df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
        df_tmp = df_tmp.append(df_composite)
        code_lst = str(tuple(df_tmp['InnerCode'].drop_duplicates())).replace(',)', ')')
        # 查询区间内的股票流通市值
        df_mv = get_mv(engine, code_lst, start_date, end_date)  # InnerCode, end_date, NegotiableMV
        logger.info(f'df_mv: {len(df_mv)}')

        # 查询区间内的股票分红
        df_divi = get_divi(engine, code_lst, start_date, end_date)  # InnerCode, ExDiviDate, CashDiviAShare
        df_divi = df_divi.rename(columns={'ExDiviDate': 'end_date'})
        logger.info(f'df_divi: {len(df_divi)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        # dt对应的持仓
        df_composite_dt = df_composite[df_composite['end_date'] == dt]
        if df_composite_dt.empty:
            # 如果为空，说明为再平衡日期
            date_max_tmp = df_composite[df_composite['end_date'] < dt]['end_date'].max()
            df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        # dt之前对应的持仓
        df_composite_old = df_composite_all[df_composite_all['end_date'] < dt]

        if weight_method == 2:  # 规模加权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode']]
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date'})
            df_weight_dt['end_date'] = dt
            df_weight_dt = calc_stock_weight_dt(df_weight_dt, df_mv, df_divi)
            df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_after'})

            # 增加 weight_before
            if df_composite_old.empty:
                df_weight_dt['weight_before'] = 0
            else:
                dt_max = df_composite_old['end_date'].max()
                df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
                df_tmp = df_tmp.rename(columns={'end_date': 'adjust_date'})
                df_tmp['end_date'] = get_trading_day_last(engine, dt)
                df_tmp_dt = calc_stock_weight_dt(df_tmp, df_mv, df_divi)
                df_tmp_dt = df_tmp_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_before'})
                df_weight_dt = df_weight_dt.join(df_tmp_dt[['inner_code', 'weight_before']].set_index('inner_code'),
                                                 on='inner_code')

                # 20241112 增加剔除成分
                df_tmp_dt = df_tmp_dt[~df_tmp_dt['inner_code'].isin(df_weight_dt['inner_code'])]
                if not df_tmp_dt.empty:
                    df_tmp_dt['weight_after'] = 0
                    df_tmp_dt['end_date'] = dt
                    df_weight_dt = df_weight_dt.append(df_tmp_dt)

        else:  # 等权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode', 'weight']].drop_duplicates()
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date',
                                                        'InnerCode': 'inner_code', 'weight': 'weight_after'})
            df_weight_dt['end_date'] = dt
            # df_weight_dt['weight_after'] = 1 / len(df_weight_dt)

            # 增加 weight_before
            if df_composite_old.empty:
                df_weight_dt['weight_before'] = 0
            else:
                dt_max = df_composite_old['end_date'].max()
                df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
                df_tmp = df_tmp.rename(columns={'end_date': 'adjust_date',
                                                'InnerCode': 'inner_code', 'weight': 'weight_before'})
                # df_actual_weigth: inner_code, weight_before
                df_actual_weigth = compute_actual_weigth(df_tmp, df_pct, dt_max, dt, 'stock')
                df_weight_dt = df_weight_dt.join(df_actual_weigth.set_index('inner_code'), on='inner_code')

                # 20241112 增加剔除成分
                df_tmp = df_tmp[~df_tmp['inner_code'].isin(df_weight_dt['inner_code'])]
                df_tmp = df_tmp[['adjust_date', 'inner_code', 'weight_before']]
                if not df_tmp.empty:
                    df_tmp['end_date'] = dt
                    df_tmp['weight_after'] = 0
                    df_weight_dt = df_weight_dt.append(df_tmp)

        if not df_weight_dt.empty:
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    df_weight = df_weight.fillna({'weight_before': 0})
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


def calc_stock_weight_dt(df_weight_dt, df_mv, df_divi):
    df_weight_dt = df_weight_dt.merge(df_mv, how='left', on=['end_date', 'InnerCode'])
    df_weight_dt = df_weight_dt.merge(df_divi, how='left', on=['end_date', 'InnerCode'])
    df_weight_dt = df_weight_dt.fillna(0)
    df_weight_dt['MV'] = df_weight_dt['NegotiableMV'] + df_weight_dt['CashDiviAShare']
    df_weight_dt['weight'] = df_weight_dt['MV'] / df_weight_dt['MV'].sum()
    df_weight_dt = df_weight_dt[['end_date', 'adjust_date', 'InnerCode', 'weight']]
    return df_weight_dt


def calc_fund_weight_dt(df_weight_dt, df_mv):
    df_weight_dt = df_weight_dt.merge(df_mv, how='left', on=['end_date', 'InnerCode'])
    df_weight_dt['weight'] = df_weight_dt['size'] / df_weight_dt['size'].sum()
    df_weight_dt = df_weight_dt[['end_date', 'adjust_date', 'InnerCode', 'weight']]
    return df_weight_dt


# 基金指数-日频权重-指定指数的计算
def compute_daily_weight_fund(df_composite, weight_method, df_pct, date_lst, balance_date_lst):
    # df_weight： end_date, inner_code, weight, if_effected
    # 基金指数的权重是等权或者规模加权的

    # 查询区间内的基金规模（单位净值*基金份额）
    df_mv = None
    engine = DbUtil.get_engine('zhijunfund')

    if weight_method == 1 and df_pct is None:  # 适用于定时任务
        # 查询区间内的基金日涨跌幅  InnerCode, end_date, ChangePCT
        start_date = df_composite[df_composite['end_date'] <= date_lst[0]]['end_date'].max()
        code_str = str(tuple(df_composite[df_composite['end_date'] >= start_date]['InnerCode']
                             .drop_duplicates())).replace(',)', ')')
        df_pct = get_nvgr(engine, code_str, start_date, date_lst[-1])
        logger.info(f'df_pct: {len(df_pct)}')

    if weight_method == 2:  # 规模加权
        start_date = date_lst[0]
        end_date = date_lst[-1]

        dt_max = df_composite[df_composite['end_date'] <= start_date]['end_date'].max()
        df_tmp = df_composite[df_composite['end_date'] >= dt_max].drop_duplicates()
        code_lst = str(tuple(df_tmp['InnerCode'].drop_duplicates())).replace(',)', ')')

        df_mv = get_nv_size(engine, code_lst, start_date, end_date)  # InnerCode, EndDate, NVRDailyGrowthRate, size
        df_mv = df_mv[['InnerCode', 'EndDate', 'size']]
        df_mv = df_mv.rename(columns={'EndDate': 'end_date'})
        logger.info(f'df_mv: {len(df_mv)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        # dt对应的持仓
        date_max_tmp = df_composite[df_composite['end_date'] <= dt]['end_date'].max()
        df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        if weight_method == 2:  # 规模加权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode']]
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date'})
            df_weight_dt['end_date'] = dt

            df_weight_dt = calc_fund_weight_dt(df_weight_dt, df_mv)
            df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})
            df_weight_dt = df_weight_dt[['end_date', 'inner_code', 'weight']]

        else:  # 等权
            if dt not in balance_date_lst:  # 非再平衡日
                if dt in df_composite['end_date'].values:  # 调仓日
                    # 等权使用表中数据
                    df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
                    df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})
                else:
                    # 计算实际权重
                    # df_actual_weigth: inner_code, weight_before
                    df_tmp = df_composite_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_before'})
                    df_weight_dt = compute_actual_weigth(df_tmp, df_pct, date_max_tmp, dt, 'fund')
                    df_weight_dt = df_weight_dt.rename(columns={'weight_before': 'weight'})
                    df_weight_dt = df_weight_dt[['inner_code', 'weight']]

            else:  # 再平衡日
                # 等权使用表中数据
                df_weight_dt = df_composite_dt[['InnerCode', 'weight']].drop_duplicates()
                df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code'})

        if not df_weight_dt.empty:
            df_weight_dt['end_date'] = dt
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


# 基金指数-调仓前后权重-指定指数的计算
def compute_weight_fund(df_composite, df_composite_all, weight_method, df_pct, date_lst):
    # df_weight： end_date, inner_code, weight_before, weight_after, adjust_date
    # 基金指数的权重是等权或者规模加权的

    # 查询区间内的基金规模（单位净值*基金份额）
    df_mv = None
    engine = DbUtil.get_engine('zhijunfund')

    if weight_method == 1 and df_pct is None:  # 适用于定时任务
        # 查询区间内的基金日涨跌幅  InnerCode, end_date, ChangePCT
        start_date = date_lst[0]
        df_date_tmp = df_composite_all[df_composite_all['end_date'] < start_date]
        if not df_date_tmp.empty:
            start_date = df_date_tmp['end_date'].max()

        code_str = str(tuple(df_composite_all[df_composite_all['end_date'] >= start_date]['InnerCode']
                             .drop_duplicates())).replace(',)', ')')
        df_pct = get_nvgr(engine, code_str, start_date, date_lst[-1])
        logger.info(f'df_pct: {len(df_pct)}')

    if weight_method == 2:  # 规模加权
        start_date = date_lst[0]
        end_date = date_lst[-1]

        df_composite_old = df_composite_all[df_composite_all['end_date'] < start_date]
        if not df_composite_old.empty:
            # 调仓前权重对应的日期
            start_date = get_trading_day_last(engine, start_date)

        dt_max = df_composite_old['end_date'].max()
        df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
        df_tmp = df_tmp.append(df_composite)
        code_lst = str(tuple(df_tmp['InnerCode'].drop_duplicates())).replace(',)', ')')

        df_mv = get_nv_size(engine, code_lst, start_date, end_date)  # InnerCode, EndDate, NVRDailyGrowthRate, size
        df_mv = df_mv[['InnerCode', 'EndDate', 'size']]
        df_mv = df_mv.rename(columns={'EndDate': 'end_date'})
        logger.info(f'df_mv: {len(df_mv)}')

    df_lst = []
    for idx, dt in enumerate(date_lst):
        # dt对应的持仓
        df_composite_dt = df_composite[df_composite['end_date'] == dt]
        if df_composite_dt.empty:
            # 如果为空，说明为再平衡日期
            date_max_tmp = df_composite[df_composite['end_date'] < dt]['end_date'].max()
            df_composite_dt = df_composite[df_composite['end_date'] == date_max_tmp]

        # dt之前对应的持仓
        df_composite_old = df_composite_all[df_composite_all['end_date'] < dt]

        if weight_method == 2:  # 规模加权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode']]
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date'})
            df_weight_dt['end_date'] = dt

            df_weight_dt = calc_fund_weight_dt(df_weight_dt, df_mv)
            df_weight_dt = df_weight_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_after'})

            # 增加 weight_before
            if df_composite_old.empty:
                df_weight_dt['weight_before'] = 0
            else:
                dt_max = df_composite_old['end_date'].max()
                df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
                df_tmp = df_tmp.rename(columns={'end_date': 'adjust_date'})
                df_tmp['end_date'] = get_trading_day_last(engine, dt)
                df_tmp_dt = calc_fund_weight_dt(df_tmp, df_mv)
                df_tmp_dt = df_tmp_dt.rename(columns={'InnerCode': 'inner_code', 'weight': 'weight_before'})
                df_weight_dt = df_weight_dt.join(df_tmp_dt[['inner_code', 'weight_before']].set_index('inner_code'),
                                                 on='inner_code')

                # 20241112 增加剔除成分
                df_tmp_dt = df_tmp_dt[~df_tmp_dt['inner_code'].isin(df_weight_dt['inner_code'])]
                if not df_tmp_dt.empty:
                    df_tmp_dt['weight_after'] = 0
                    df_tmp_dt['end_date'] = dt
                    df_weight_dt = df_weight_dt.append(df_tmp_dt)

        else:  # 等权
            df_weight_dt = df_composite_dt[['end_date', 'InnerCode', 'weight']].drop_duplicates()
            df_weight_dt = df_weight_dt.rename(columns={'end_date': 'adjust_date',
                                                        'InnerCode': 'inner_code', 'weight': 'weight_after'})
            df_weight_dt['end_date'] = dt
            # df_weight_dt['weight_after'] = 1 / len(df_weight_dt)

            # 增加 weight_before
            if df_composite_old.empty:
                df_weight_dt['weight_before'] = 0
            else:
                dt_max = df_composite_old['end_date'].max()
                df_tmp = df_composite_old[df_composite_old['end_date'] == dt_max].drop_duplicates()
                df_tmp = df_tmp.rename(columns={'end_date': 'adjust_date',
                                                'InnerCode': 'inner_code', 'weight': 'weight_before'})
                # df_actual_weigth: inner_code, weight_before
                df_actual_weigth = compute_actual_weigth(df_tmp, df_pct, dt_max, dt, 'fund')
                df_weight_dt = df_weight_dt.join(df_actual_weigth.set_index('inner_code'), on='inner_code')

                # 20241112 增加剔除成分
                df_tmp = df_tmp[~df_tmp['inner_code'].isin(df_weight_dt['inner_code'])]
                df_tmp = df_tmp[['adjust_date', 'inner_code', 'weight_before']]
                if not df_tmp.empty:
                    df_tmp['end_date'] = dt
                    df_tmp['weight_after'] = 0
                    df_weight_dt = df_weight_dt.append(df_tmp)

        if not df_weight_dt.empty:
            df_lst.append(df_weight_dt)

    logger.info(f'df_lst: {len(df_lst)}')
    df_weight = pd.concat(df_lst, ignore_index=True)
    df_weight = df_weight.fillna({'weight_before': 0})
    logger.info(f'df_weight: {len(df_weight)}')

    return df_weight


# 日频定时计算-业绩表现：区间收益率、成立以来年化收益率和最大回撤 -------------------------------
# 只保存最新的数据
def compute_ci_performance():
    logger.info(f'start compute_ci_performance ----------------')
    engine = DbUtil.get_engine('zhijunfund')

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询自定义指数-日收益率
    sql = f'''select index_id, end_date, growth_rate 
              from jywinnet.{SHZQ_CustomIndex_NV}
              where end_date <= '{td_last}'
    '''
    df_growth_rate = pd.read_sql(sql, engine)
    logger.info(f'df_growth_rate: {len(df_growth_rate)}')

    # 查询有效的自定义指数
    sql = f'''select index_id from {custom_index_basic_info} where if_eternal = 1
    '''
    df_index_valid = pd.read_sql(sql, engine)
    df_index_valid = df_index_valid.drop_duplicates()
    logger.info(f'df_index_valid: {len(df_index_valid)}')

    df_growth_rate = df_growth_rate[df_growth_rate['index_id'].isin(df_index_valid['index_id'])]
    logger.info(f'[target] df_growth_rate: {len(df_growth_rate)}')

    index_cnt = len(df_growth_rate['index_id'].drop_duplicates())
    logger.info(f'index_cnt: {index_cnt}')

    if df_growth_rate.empty:
        return

    df_performance = df_growth_rate.groupby('index_id').apply(compute_performance_by_index)
    df_performance = df_performance.reset_index()
    logger.info(f'df_performance: {len(df_performance)}')

    # 入库
    truncate_write_db(df_performance, SHZQ_CustomIndex_Performance)

    logger.info(f'compute_ci_performance finish')


def truncate_write_db(df, table_name):
    logger.info(f'start truncate_write_db')
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        engine = DbUtil.get_engine('jywinnet')

        # 删除旧数据
        sql_del = f'''truncate table {table_name} '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'truncate table done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done -----')
    else:
        logger.info(f'no new_data')


# 返回pd.Series
def compute_performance_by_index(df_index):
    # df: index_id, end_date, growth_rate
    df = df_index.sort_values('end_date')
    index_id = df['index_id'].iloc[0]
    start_date = df['end_date'].min()
    end_date = df['end_date'].max()

    firstday_dict = get_firstday_period_dict(end_date)

    ir_week = calc_return(df, start_date, firstday_dict.get('week'))
    ir_1 = calc_return(df, start_date, firstday_dict.get('1M'))
    ir_3 = calc_return(df, start_date, firstday_dict.get('3M'))
    ir_6 = calc_return(df, start_date, firstday_dict.get('6M'))
    ir_thisyear = calc_return(df, start_date, firstday_dict.get('thisyear'))
    ir_12 = calc_return(df, start_date, firstday_dict.get(1))
    ir_24 = calc_return(df, start_date, firstday_dict.get(2))
    ir_36 = calc_return(df, start_date, firstday_dict.get(3))
    ir_60 = calc_return(df, start_date, firstday_dict.get(5))
    ir_84 = calc_return(df, start_date, firstday_dict.get(7))
    ir_120 = calc_return(df, start_date, firstday_dict.get(10))

    # 计算年化收益
    interval_return = calc_return(df, start_date, start_date)
    day_num = (end_date - start_date).days + 1
    annual_return = (1 + interval_return) ** (365 / day_num) - 1

    # 计算最大回撤
    drawdown = calc_max_drawdown(df)

    d = {'end_date': end_date, 'interval_return_week': ir_week,
         'interval_return_1': ir_1, 'interval_return_3': ir_3, 'interval_return_6': ir_6,
         'interval_return_thisyear': ir_thisyear, 'interval_return_12': ir_12, 'interval_return_24': ir_24,
         'interval_return_36': ir_36, 'interval_return_60': ir_60, 'interval_return_84': ir_84,
         'interval_return_120': ir_120, 'annual_return_all': annual_return, 'interval_return_all': interval_return,
         'maximum_drawdown_all': drawdown}
    s_performance = pd.Series(d)

    logger.info(f'compute_performance_by_index finish: {index_id}')
    return s_performance


# 计算区间收益率
def calc_return(df, start_date, firstday):
    if firstday < start_date:
        return None

    s_sum = df[df['end_date'] >= firstday]['growth_rate'].apply(lambda x: math.log(1+x)).sum()
    r = math.exp(s_sum) - 1
    return r


# 计算区间收益率
def calc_interval_return(s_return):
    s_sum = s_return.apply(lambda x: math.log(1+x)).sum()
    r = math.exp(s_sum) - 1
    return r


# 计算最大回撤
def calc_max_drawdown(df):
    s_return = df['growth_rate']
    s0 = pd.concat([pd.Series(0), s_return], ignore_index=True)
    s_log = s0.apply(lambda x: math.log(1 + x))
    s_cumsum = s_log.cumsum()  # 累加
    running_max = np.maximum.accumulate(s_cumsum)  # 累计最大值
    underwater = s_cumsum - running_max
    underwater = np.exp(underwater) - 1
    mdd = underwater.min()

    return mdd


# 获取区间的开始日期
def get_firstday_period_dict(end_date):
    year = end_date.year

    firstday_dict = dict()
    for i in [1, 2, 3, 5, 7, 10]:  # 近N年
        firstday_dict[i] = end_date - relativedelta(years=i) + relativedelta(days=1)

    firstday_dict['thisyear'] = pd.to_datetime(str(year) + '-01-01')
    firstday_dict['6M'] = end_date - relativedelta(months=6) + relativedelta(days=1)
    firstday_dict['3M'] = end_date - relativedelta(months=3) + relativedelta(days=1)
    firstday_dict['1M'] = end_date - relativedelta(months=1) + relativedelta(days=1)
    firstday_dict['week'] = end_date - relativedelta(days=7) + relativedelta(days=1)

    return firstday_dict


# 实时调用接口（前端页面 保存按钮触发的接口）  --------------------------
# 新建自定义指数-计算指标包括 日频净值表、调仓前后权重、业绩表现
def compute_custom_index_indicators(request_id, index_id):
    result = {}  # 异步处理必须返回字典类型

    logger.info(f'start compute_custom_index_indicators ----------------')
    logger.info(f'request_id：{request_id} index_id: {index_id}')

    try:
        engine = DbUtil.get_engine('zhijunfund')

        today = datetime.date.today()
        td_last = get_trading_day_last(engine, today)
        logger.info(f'td_last: {td_last}')

        df_basic_info = get_basic_info(engine, index_id)
        if df_basic_info.empty or len(df_basic_info) > 1:
            msg = f'index_basic_info not_found or more_than_one: {index_id}'
            logger.info(msg)
            result['error_message'] = msg
            return result

        start_date = df_basic_info['base_date'].iloc[0]
        index_type = df_basic_info['index_type'].iloc[0]
        weight_method = df_basic_info['weight_method'].iloc[0]
        balance_cycle = df_basic_info['balance_cycle'].iloc[0]
        # bench_code = df_basic_info['bench_code'].iloc[0]
        logger.info(f'start_date: {start_date} index_type: {index_type}')
        logger.info(f'weight_method: {weight_method} balance_cycle: {balance_cycle}')

        # 日频净值表
        df_nv, df_pct = compute_nv_by_index(index_id, index_type, start_date, td_last, None,
                                            weight_method, balance_cycle, base_point, True)

        trading_days = get_trading_days(engine, start_date, td_last)
        logger.info(f'trading_days: {len(trading_days)}')

        # 调仓前后权重
        compute_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                                index_type, weight_method, balance_cycle, True)

        # 业绩表现
        df_nv = df_nv[['index_id', 'end_date', 'growth_rate']]
        s = compute_performance_by_index(df_nv)
        df_performance = pd.DataFrame(data=[s])
        df_performance['index_id'] = index_id
        logger.info(f'df_performance: {len(df_performance)}')
        # 插入新数据
        engine_jywinnet = DbUtil.get_engine('jywinnet')
        df_performance.to_sql(SHZQ_CustomIndex_Performance, engine_jywinnet, if_exists='append', index=False)
        logger.info(f'[df_performance] write done -----')

        # 当前成分纳入以来的指标计算
        # 查询当前成分 index_id, index_type, end_date, inner_code, secu_code
        df_current_component = get_current_component(engine, index_id, td_last)
        df_current_component['index_type'] = index_type

        # end_date, inner_code, annual_return, maximum_drawdown
        df_indicator = compute_component_indicator_by_index(df_current_component, engine, td_last)
        logger.info(f'df_indicator: {len(df_indicator)}')

        if not df_indicator.empty:
            # df_indicator['index_id'] = index_id
            # 入库
            df_indicator.to_sql(SHZQ_CustomIndex_CompoInd, engine_jywinnet, if_exists='append', index=False)
            logger.info(f'[df_indicator] write done -----')

        # 日频权重
        compute_daily_weight_by_index(index_id, df_pct, start_date, td_last, trading_days,
                                      index_type, weight_method, balance_cycle, True)

        # 更新数据库计算状态
        msg = 'success'
        update_db_status(1, index_id, msg)

    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        result['error_message'] = f'index_id {index_id}: Exception {e}'

        # 更新数据库计算状态
        update_db_status(0, index_id, error_msg)

    logger.info(f'compute_custom_index_indicators finish')
    return result


# 日频定时计算 -----------------------------------------------------------------------------------
# 当前成分纳入以来的指标计算：年化收益率和最大回撤
def compute_ci_component_indicator():
    logger.info(f'start compute_ci_component_indicator ----------------')
    engine = DbUtil.get_engine('zhijunfund')

    today = datetime.date.today()
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询自定义指数-成分
    sql = f'''select index_id, adjust_date as end_date, secu_code, inner_code
              from {custom_index_component}
              where adjust_date <= '{td_last}'
    '''
    df_component = pd.read_sql(sql, engine)
    df_component['end_date'] = pd.to_datetime(df_component['end_date'])  # date 转换为 datetime
    df_component = df_component.drop_duplicates()
    logger.info(f'df_component: {len(df_component)}')

    # 查询有效的自定义指数及类型
    sql = f'''select index_id, index_type from {custom_index_basic_info} where if_eternal = 1
    '''
    df_index_valid = pd.read_sql(sql, engine)
    df_index_valid = df_index_valid.drop_duplicates()
    logger.info(f'df_index_valid: {len(df_index_valid)}')

    df_component = df_component[df_component['index_id'].isin(df_index_valid['index_id'])]
    logger.info(f'[target] df_component: {len(df_component)}')

    # 当前成分
    df_max = df_component.groupby('index_id')['end_date'].max().reset_index()
    df_component = df_max.join(df_component.set_index(['index_id', 'end_date']), on=['index_id', 'end_date'])
    logger.info(f'[current] df_component: {len(df_component)}')

    # 添加指数类型 index_id, index_type, end_date, inner_code, secu_code
    df_component = df_component.join(df_index_valid.set_index('index_id'), on='index_id')
    index_cnt = len(df_component['index_id'].drop_duplicates())
    logger.info(f'index_cnt: {index_cnt}')

    if df_component.empty:
        return

    df_indicator = df_component.groupby('index_id').apply(compute_component_indicator_by_index, engine, td_last)
    logger.info(f'df_indicator: {len(df_indicator)} {df_indicator.columns}')
    logger.info(df_indicator.head())
    df_indicator = df_indicator.reset_index(drop=True)
    logger.info(f'df_indicator: {len(df_indicator)} {df_indicator.columns}')
    logger.info(df_indicator.head())
    if not df_indicator.empty:
        # 入库
        df_indicator = df_indicator[['index_id', 'end_date', 'inner_code', 'annual_return', 'maximum_drawdown']]
        truncate_write_db(df_indicator, SHZQ_CustomIndex_CompoInd)

    logger.info(f'compute_ci_component_indicator finish')


# 当前成分纳入以来的指标-指定指数的计算
def compute_component_indicator_by_index(df, engine, td_last):
    # df：index_id, index_type, end_date, inner_code, secu_code
    index_id = df['index_id'].iloc[0]
    index_type = df['index_type'].iloc[0]
    end_date = df['end_date'].iloc[0]  # 纳入日期

    day_num = (td_last - end_date).days + 1
    logger.info(f'index_id: {index_id} day_num: {day_num}')

    if index_type == 1:  # 复合指数
        code_str = str(tuple(df['secu_code'].drop_duplicates())).replace(',)', ')')
        # index_code, end_date, growth_rate
        df_index_return = get_component_index_return(engine, code_str, end_date, td_last)
        df_index_return = df_index_return.sort_values('end_date')  # 按日期排序
        logger.info(f'df_index_return：{len(df_index_return)}')

        if df_index_return.empty:
            return pd.DataFrame()

        df_index_return = df_index_return.fillna(0)

        # index_code, annual_return, maximum_drawdown
        df_tmp = df_index_return.groupby('index_code').apply(calc_return_and_max_drawdown, day_num)
        df_result = df.join(df_tmp, on='secu_code')

    elif index_type == 2:  # 股票指数
        code_str = str(tuple(df['inner_code'].drop_duplicates())).replace(',)', ')')
        # inner_code, TradingDay, growth_rate
        df_stock_return = get_component_stock_return(engine, code_str, end_date, td_last)
        df_stock_return = df_stock_return.sort_values('TradingDay')  # 按日期排序
        logger.info(f'df_stock_return：{len(df_stock_return)}')

        if df_stock_return.empty:
            return pd.DataFrame()

        df_stock_return = df_stock_return.fillna(0)

        # inner_code, annual_return, maximum_drawdown
        df_tmp = df_stock_return.groupby('inner_code').apply(calc_return_and_max_drawdown, day_num)
        df_result = df.join(df_tmp, on='inner_code')

    else:  # 基金指数
        code_str = str(tuple(df['inner_code'].drop_duplicates())).replace(',)', ')')
        # inner_code, TradingDay, growth_rate
        df_fund_return = get_component_fund_return(engine, code_str, end_date, td_last)
        df_fund_return = df_fund_return.sort_values('TradingDay')  # 按日期排序
        logger.info(f'df_fund_return：{len(df_fund_return)}')

        if df_fund_return.empty:
            return pd.DataFrame()

        df_fund_return = df_fund_return.fillna(0)

        # inner_code, annual_return, maximum_drawdown
        df_tmp = df_fund_return.groupby('inner_code').apply(calc_return_and_max_drawdown, day_num)
        df_result = df.join(df_tmp, on='inner_code')

    df_result = df_result[['end_date', 'inner_code', 'annual_return', 'maximum_drawdown']]
    df_result['index_id'] = index_id
    return df_result


# 返回pd.Series
def calc_return_and_max_drawdown(df, day_num):
    # 年化收益率
    s_sum = df['growth_rate'].apply(lambda x: math.log(1 + x)).sum()
    r = math.exp(s_sum) - 1
    annual_return = (1 + r) ** (365 / day_num) - 1

    # 最大回撤
    mdd = calc_max_drawdown(df)
    d = {'annual_return': annual_return, 'maximum_drawdown': mdd}
    s = pd.Series(d)
    return s


# 查询指定指数-当前成分
def get_current_component(engine, index_id, td_last):

    sql = f'''select index_id, adjust_date as end_date, secu_code, inner_code
              from {custom_index_component}
              where index_id = '{index_id}' and adjust_date <= '{td_last}'
    '''
    df_component = pd.read_sql(sql, engine)
    df_component['end_date'] = pd.to_datetime(df_component['end_date'])  # date 转换为 datetime
    dt_max = df_component['end_date'].max()
    df_current_component = df_component[df_component['end_date'] == dt_max]
    df_current_component = df_current_component.drop_duplicates()
    logger.info(f'df_current_component: {len(df_current_component)}')
    return df_current_component


# 业绩分析页面-区间收益率接口 20240927 -------------------------------------------------------------------
# 参考自私募基金接口 get_pf_return_period（数据包括：该基金、同类平均(基金类型)、指数、同类排名、四分位排名）
# 复合指数-展示该复合指数、该复合指数的成分指数和基准的区间收益率、股票指数或基金指数-展示该股票指数/基金指数和基准的区间收益率
# def get_ci_return_period(index_id, index_type, benchmark_code, base_date, end_date):
    # end_date 截止日期 [20240927: 暂时在前端页面隐藏，因为自定义指数区间收益率的数据目前只有最新的]
def get_ci_return_period(index_id, index_type, benchmark_code, base_date):
    # index_type 指数类型 1-复合指数, 2-股票指数, 3-基金指数 [后端传入的为字符串类型]
    logger.info(f'start get_ci_return_period')
    logger.info(f'index_id:{index_id} index_type:{index_type} benchmark_code:{benchmark_code}')
    # logger.info(f'base_date:{base_date} end_date:{end_date}')
    logger.info(f'base_date:{base_date}')

    base_date = pd.to_datetime(base_date)
    # end_date = pd.to_datetime(end_date)
    engine = DbUtil.get_engine('zhijunfund')
    td_last = get_trading_day_last(engine, datetime.date.today())

    # index_id, end_date, nv, growth_rate
    df_ci_return = get_ci_daily_return(engine, index_id, base_date, td_last)
    logger.info(f'df_index_return: {len(df_ci_return)}')
    if df_ci_return.empty:
        logger.info(f'df_ci_return empty: {index_id}')
        return pd.DataFrame()

    nv_start_date = df_ci_return['end_date'].iloc[0]
    start = max(base_date, nv_start_date)
    end = df_ci_return['end_date'].iloc[-1]
    logger.info(f'start: {start}  end: {end}')

    # 该指数区间收益
    df_ci_interval_return = get_ci_interval_return_by_date(engine, index_id)
    logger.info(f'df_ci_interval_return: {len(df_ci_interval_return)}')
    if df_ci_interval_return.empty:
        return pd.DataFrame()

    # 该指数最新净值日期
    date = df_ci_interval_return['end_date'].iloc[0]
    logger.info(f'date: {date}')

    indicator_columns = ['interval_return_1', 'interval_return_3', 'interval_return_6', 'interval_return_12',
                         'interval_return_36', 'interval_return_60', 'interval_return_84', 'interval_return_120',
                         'interval_return_thisyear', 'interval_return_week']

    df_ci_interval_return = df_ci_interval_return[indicator_columns]
    df_ci_interval_return['index_type'] = '该指数'

    period_map_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                       '12': 'interval_return_12', '36': 'interval_return_36', '60': 'interval_return_60',
                       '84': 'interval_return_84', '120': 'interval_return_120',
                       '0': 'interval_return_thisyear', '0p25': 'interval_return_week'}

    df_bench_returns = get_bench_returns(engine, benchmark_code, date, indicator_columns, period_map_dict)
    # 合并指数和基准
    df = pd.concat([df_ci_interval_return, df_bench_returns])
    # 复合指数-增加成分指数的区间收益率
    if index_type == '1':
        # df_current_component： index_id, end_date, secu_code, inner_code
        df_current_component = get_current_component(engine, index_id, td_last)

        # 循环成分指数
        for secucode in df_current_component['secu_code'].drop_duplicates().tolist():
            if secucode == benchmark_code:
                continue
            df_bench_returns = get_bench_returns(engine, secucode, date, indicator_columns, period_map_dict)
            df = pd.concat([df, df_bench_returns])

    df = df.reset_index(level=0, drop=True)
    df = df[['index_type'] + indicator_columns]
    df = df.set_index('index_type').T
    df.loc[df['该指数'].isnull(), benchmark_code] = None
    df = df.T.reset_index().drop_duplicates()
    logger.info(f'df: {len(df)}')
    logger.info(f'get_ci_return_period finish: {index_id}')

    return df


def get_bench_returns(engine, benchmark_code, end_date, indicator_columns, period_map_dict):
    # 基准区间收益  index_code, interval_return, period
    df_bench_returns = get_index_indicator_by_date(engine, benchmark_code, 'interval_return', end_date)
    logger.info(f'df_bench_returns: {len(df_bench_returns)}')
    if df_bench_returns.empty:
        return pd.DataFrame()

    df_bench_returns = df_bench_returns[~df_bench_returns['period'].isin(['24'])]
    df_bench_returns['interval_type'] = df_bench_returns['period'].map(period_map_dict)
    df_bench_returns = df_bench_returns.rename(columns={'interval_return': benchmark_code})
    df_bench_returns = df_bench_returns.set_index('interval_type')[[benchmark_code]].T.reset_index()
    df_bench_returns = df_bench_returns.rename(columns={'index': 'index_type'})
    df_bench_returns = df_bench_returns[['index_type'] + indicator_columns]
    # logger.info(df_bench_returns)
    # pdb.set_trace()
    return df_bench_returns


# 时序收益率接口 (参考自私募基金接口 get_pf_return_rolling)
# 复合指数-展示该复合指数、该复合指数的成分指数和基准的区间收益率、股票指数或基金指数-展示该股票指数/基金指数和基准的区间收益率
# 根据所选频率往前展示8个时间周期
def get_ci_return_rolling(index_id, index_type, benchmark_code, end_date, freq):
    # freq: monthly/quarter/year
    logger.info(f'start get_ci_return_rolling')
    logger.info(f'index_id:{index_id} index_type:{index_type}')
    logger.info(f'benchmark_code:{benchmark_code} end_date:{end_date} freq:{freq}')

    engine = DbUtil.get_engine('zhijunfund')

    if freq == 'monthly':
        rolling_returns = get_monthly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date)
    elif freq == 'quarter':
        rolling_returns = get_quarterly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date)
    else:
        rolling_returns = get_yearly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date)

    logger.info(f'rolling_returns: {len(rolling_returns)}')
    logger.info(f'get_ci_return_rolling finish')
    return rolling_returns


def get_ci_daily_return(engine, index_id, start_date, end_date):
    sql = f'''
        select index_id, end_date, nv, growth_rate
        from jywinnet.{SHZQ_CustomIndex_NV}
        where index_id='{index_id}' and end_date between '{start_date}' and '{end_date}'
        order by end_date
    '''

    df_daily_return = pd.read_sql(sql, engine)
    df_daily_return['end_date'] = pd.to_datetime(df_daily_return['end_date'])
    return df_daily_return


def get_ci_interval_return_by_date(engine, index_id):
    query = f"""
        SELECT index_id, end_date, interval_return_week, interval_return_thisyear, 
            interval_return_1, interval_return_3, interval_return_6, interval_return_12, interval_return_36, 
            interval_return_60, interval_return_84, interval_return_120
        FROM jywinnet.{SHZQ_CustomIndex_Performance}
        where index_id = '{index_id}' 
        order by end_date desc 
        limit 1
    """
    data = pd.read_sql(query, engine)
    return data


def get_index_indicator_by_date(engine, index_code, indicator, end_date):
    query = f"""
        select code as index_code, {indicator}, period
        from index_indicators
        where EndDate = '{end_date}' and code = '{index_code}' and period != 'all'
    """
    df = pd.read_sql(query, engine)
    return df


def get_index_mreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, month, monthly_return as '{index_code}'
        from {index_monthly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_mreturn = pd.read_sql(sql, engine)
    return df_mreturn


def get_index_qreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, quarter, quarterly_return as '{index_code}'
        from {index_quarterly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_qreturn = pd.read_sql(sql, engine)
    return df_qreturn


def get_index_yreturn(engine, index_code, start_date, end_date):
    sql = f"""
        select year, yearly_return as '{index_code}'
        from {index_yearly_ret}
        where index_code = '{index_code}' and end_date between '{start_date}' and '{end_date}'
        order by end_date desc
    """
    df_yreturn = pd.read_sql(sql, engine)
    return df_yreturn


def get_monthly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    td_last = get_trading_day_last(engine, datetime.date.today())
    start_date = (end_date - relativedelta(months=7)).replace(day=1)  # 8个月之前的首日
    logger.info(f'start_date: {start_date}')

    # 根据日频收益率计算自定义指数的时序收益率
    # index_id, end_date, nv, growth_rate
    df_ci_return = get_ci_daily_return(engine, index_id, start_date, td_last)
    logger.info(f'df_index_return: {len(df_ci_return)}')
    if df_ci_return.empty:
        logger.info(f'df_ci_return empty: {index_id}')
        return {}

    df_ci_return['year'] = df_ci_return['end_date'].dt.year
    df_ci_return['month'] = df_ci_return['end_date'].dt.month

    df_ci_mreturn = df_ci_return.groupby(['year', 'month'])['growth_rate'].apply(calc_interval_return)
    df_ci_mreturn = df_ci_mreturn.reset_index()
    df_ci_mreturn = df_ci_mreturn.rename(columns={'growth_rate': 'monthly_return'})
    logger.info(f'df_ci_mreturn: {len(df_ci_mreturn)}')

    start_date = max(start_date, df_ci_return['end_date'].min())
    max_date = df_ci_return['end_date'].max()

    bench_mreturn = get_index_mreturn(engine, benchmark_code, start_date, max_date)
    logger.info(f'bench_mreturn: {len(bench_mreturn)}')

    df_mreturn = df_ci_mreturn.merge(bench_mreturn, on=['year', 'month'], how='left')

    # 如果是复合指数，需要增加成分指数的数据
    if index_type == '1':
        # df_current_component： index_id, end_date, secu_code, inner_code
        df_current_component = get_current_component(engine, index_id, td_last)

        # 循环成分指数
        for secucode in df_current_component['secu_code'].drop_duplicates().tolist():
            if secucode == benchmark_code:
                continue
            df_index_mreturn = get_index_mreturn(engine, secucode, start_date, max_date)
            logger.info(f'df_index_mreturn: {len(df_index_mreturn)}')
            df_mreturn = df_mreturn.merge(df_index_mreturn, on=['year', 'month'], how='left')

    df_mreturn['date'] = df_mreturn['year'].apply(lambda x: str(int(x))) \
                         + '-' \
                         + df_mreturn['month'].apply(lambda x: str(int(x)))

    df_mreturn = df_mreturn.drop(['year', 'month'], axis=1)
    df_mreturn = df_mreturn.rename(columns={'monthly_return': '阶段涨幅'})
    df_mreturn = df_mreturn.set_index('date')
    rolling_returns = df_mreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())

    return rolling_returns


def get_quarterly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    # td_last = get_trading_day_last(engine, datetime.date.today())
    if end_date.is_quarter_end:
        quarter_dates = pd.date_range(end=end_date, periods=9, freq='Q')
    else:
        quarter_dates = pd.date_range(end=end_date, periods=8, freq='Q')
    start_date = quarter_dates[0] + relativedelta(days=1)  # 8个季度前的首日
    logger.info(f'start_date: {start_date}')

    # 根据日频收益率计算自定义指数的时序收益率
    # index_id, end_date, nv, growth_rate
    df_ci_return = get_ci_daily_return(engine, index_id, start_date, end_date)
    logger.info(f'df_index_return: {len(df_ci_return)}')
    if df_ci_return.empty:
        logger.info(f'df_ci_return empty: {index_id}')
        return {}

    df_ci_return['year'] = df_ci_return['end_date'].dt.year
    df_ci_return['quarter'] = df_ci_return['end_date'].dt.quarter

    df_ci_qreturn = df_ci_return.groupby(['year', 'quarter'])['growth_rate'].apply(calc_interval_return)
    df_ci_qreturn = df_ci_qreturn.reset_index()
    df_ci_qreturn = df_ci_qreturn.rename(columns={'growth_rate': 'quarterly_return'})
    logger.info(f'df_ci_qreturn: {len(df_ci_qreturn)}')

    start_date = max(start_date, df_ci_return['end_date'].min())
    # max_date = df_ci_return['end_date'].max()

    bench_qreturn = get_index_qreturn(engine, benchmark_code, start_date, end_date)
    logger.info(f'bench_qreturn: {len(bench_qreturn)}')

    df_qreturn = df_ci_qreturn.merge(bench_qreturn, on=['year', 'quarter'], how='left')

    # 如果是复合指数，需要增加成分指数的数据
    if index_type == '1':
        # df_current_component： index_id, end_date, secu_code, inner_code
        df_current_component = get_current_component(engine, index_id, end_date)

        # 循环成分指数
        for secucode in df_current_component['secu_code'].drop_duplicates().tolist():
            if secucode == benchmark_code:
                continue
            df_index_qreturn = get_index_qreturn(engine, secucode, start_date, end_date)
            logger.info(f'df_index_qreturn: {len(df_index_qreturn)}')
            df_qreturn = df_qreturn.merge(df_index_qreturn, on=['year', 'quarter'], how='left')

    df_qreturn['date'] = df_qreturn['year'].apply(lambda x: str(int(x))) \
                         + '-' \
                         + df_qreturn['quarter'].apply(lambda x: str(int(x)))

    df_qreturn = df_qreturn.drop(['year', 'quarter'], axis=1)
    df_qreturn = df_qreturn.rename(columns={'quarterly_return': '阶段涨幅'})
    df_qreturn = df_qreturn.set_index('date')
    rolling_returns = df_qreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())

    return rolling_returns


def get_yearly_rolling_returns(engine, index_id, index_type, benchmark_code, end_date):
    end_date = pd.to_datetime(end_date)
    # td_last = get_trading_day_last(engine, datetime.date.today())
    if end_date.is_year_end:
        year_dates = pd.date_range(end=end_date, periods=9, freq='Y')
    else:
        year_dates = pd.date_range(end=end_date, periods=8, freq='Y')
    start_date = year_dates[0] + relativedelta(days=1)  # 8个年度前的首日
    logger.info(f'start_date: {start_date}')

    # 根据日频收益率计算自定义指数的时序收益率
    # index_id, end_date, nv, growth_rate
    df_ci_return = get_ci_daily_return(engine, index_id, start_date, end_date)
    logger.info(f'df_index_return: {len(df_ci_return)}')
    if df_ci_return.empty:
        logger.info(f'df_ci_return empty: {index_id}')
        return {}

    df_ci_return['year'] = df_ci_return['end_date'].dt.year

    df_ci_yreturn = df_ci_return.groupby('year')['growth_rate'].apply(calc_interval_return)
    df_ci_yreturn = df_ci_yreturn.reset_index()
    df_ci_yreturn = df_ci_yreturn.rename(columns={'growth_rate': 'yearly_return'})
    logger.info(f'df_ci_yreturn: {len(df_ci_yreturn)}')

    start_date = max(start_date, df_ci_return['end_date'].min())
    # max_date = df_ci_return['end_date'].max()

    bench_yreturn = get_index_yreturn(engine, benchmark_code, start_date, end_date)
    logger.info(f'bench_yreturn: {len(bench_yreturn)}')

    df_yreturn = df_ci_yreturn.merge(bench_yreturn, on=['year'], how='left')

    # 如果是复合指数，需要增加成分指数的数据
    if index_type == '1':
        # df_current_component： index_id, end_date, secu_code, inner_code
        df_current_component = get_current_component(engine, index_id, end_date)

        # 循环成分指数
        for secucode in df_current_component['secu_code'].drop_duplicates().tolist():
            if secucode == benchmark_code:
                continue
            df_index_yreturn = get_index_yreturn(engine, secucode, start_date, end_date)
            logger.info(f'df_index_yreturn: {len(df_index_yreturn)}')
            df_yreturn = df_yreturn.merge(df_index_yreturn, on=['year'], how='left')

    df_yreturn['year'] = df_yreturn['year'].astype('str')
    df_yreturn = df_yreturn.rename(columns={'yearly_return': '阶段涨幅'})
    df_yreturn = df_yreturn.set_index('year')
    rolling_returns = df_yreturn.T.reset_index().rename(columns={'index': 'fund_type'})
    rolling_returns = dict(rolling_returns)
    rolling_returns = {k: dict(v) for k, v in rolling_returns.items()}
    rolling_returns['sort'] = list(rolling_returns.keys())
    return rolling_returns


if __name__ == '__main__':
    index_id = 'CI900000542'
    index_type = '1'
    benchmark_code = 'CBA00101' # 000300
    end_date = '2024-10-22'
    freq = 'quarter'
    base_date = '2002-01-22'
    # index_back_testing('4ca68a92d78747528732e5bcea73be9b', 'CI900000692')
    # compute_custom_index_indicators('111', 'CI900000444')
    # stock_index_back_testing(index_id, weight_method, balance_cycle, bench_code)
    # df = get_ci_return_rolling(index_id, index_type, benchmark_code, end_date, freq)
    # df = get_ci_return_period(index_id, index_type, benchmark_code, base_date)
    # print(df)
    # compute_ci_component_indicator()
    compute_ci_nv()


