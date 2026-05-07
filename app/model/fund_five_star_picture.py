# -*- coding: utf-8 -*-

from app.repository.shzq_fund_five_star_index import *
from app.repository.MF_BenchmarkGrowthRate import *
from app.repository.index_daily_quote import *
from app.repository.QT_TradingDayNew import get_pre_tradingday
from app.repository.mf_week_ret import *
from app.model.fund_ret_calculator import get_funds_weekly_returns
from app.common.log import logger
import pandas as pd
from app.utils import *
from dateutil.relativedelta import relativedelta
from datetime import timedelta
from app.model.good_funds_index_deployment import cal_good_funds_rev


def fund_five_star_picture(request_id, type, end_date):
    # pd.set_option('display.max_columns', None)
    # pd.set_option('display.max_rows', None)
    df = pd.DataFrame()
    date_format = pd.to_datetime(end_date)
    s_time1 = date_format - relativedelta(years=5) + timedelta(days=1)
    s_time2 = date_format - relativedelta(months=62) + relativedelta(day=1)
    logger.info((date_format, s_time1, s_time2))
    s_time1 = pd.to_datetime('2021-07-01') if s_time1 < pd.to_datetime('2021-07-01') else s_time1
    s_time1 = get_pre_tradingday(s_time1, 1)

    # 获取5年前五星指数的crash
    # five_last_cash = get_index_name_last_crash(s_time1)
    # five_all_cash = get_index_name_all_crash(s_time1, date_format)
    # five_data = five_all_cash.merge(five_last_cash, on='index_name', how='left')
    # five_data['reto'] = (five_data['crash'] / five_data['last_cash']) - 1
    # five_data = five_data[['index_name', 'end_date', 'reto']]
    # five_data.loc[five_data['end_date'] == five_data['end_date'].iloc[0], 'reto'] = 0.000
    fund_type = ['普通股票基金', '纯债基金']
    five_data = []
    for f_type in fund_type:
        result = cal_good_funds_rev(request_id, type, f_type, s_time1, date_format)
        result = result[0][['TradingDay', 'portfolio_chg']]
        result['index_name'] = f_type
        result.rename(columns={'TradingDay': 'end_date', 'portfolio_chg': 'reto'}, inplace=True)
        five_data.append(result)
    five_data = pd.concat(five_data, ignore_index=True)
    df = df.append(five_data)

    # 获取指数计算
    s_time1 = get_pre_tradingday(s_time1, 2)
    index_last_cash = get_index_last_close(s_time1)
    index_all_cash = get_index_close_data(s_time1, date_format)
    index_data = index_all_cash.merge(index_last_cash, on='index_name', how='left')
    index_data['reto'] = (index_data['close'] / index_data['last_close']) - 1
    index_data = index_data[['index_name', 'end_date', 'reto']]
    index_data.loc[index_data['end_date'] == index_data['end_date'].iloc[0], 'reto'] = 0.000
    df = df.append(index_data)

    # 中证全指和市场指数
    # sczs = get_index_interval_return_data(s_time1, date_format)
    # sczs['reto'] = 0
    # for i in range(1, len(sczs)):
    #     sczs.loc[i, 'reto'] = (sczs.loc[i - 1, 'reto'] + 1) * sczs.loc[i, 'close'] - 1
    # sczs = sczs[['index_name', 'end_date', 'reto']]
    # df = df.append(sczs)

    test_data = pd.pivot(data=df, index='end_date', columns='index_name', values='reto')
    test_data.reset_index(inplace=True)
    # test_data = test_data.rename(
    #     columns={'主动投资混合基金': '五星混合型基金', 'CN6071': '中国混基指数', '主动投资债券基金': '五星债券型基金',
    #              'CN6072': '中国债基指数', 'H11001': '中证全债', '市场市值': '市场指数'})
    test_data = test_data.rename(
        columns={'普通股票基金': '五星普通股票基金', '纯债基金': '五星纯债基金', 'CN6070': '中国股基指数', 'CN6072': '中国债基指数'})
    return test_data


def fund_five_star_nav_pic(request_id, type, secuCode, start_date, end_date, index_type):
    # pd.set_option('display.max_columns', None)
    # pd.set_option('display.max_rows', None)
    df = pd.DataFrame()
    date_format = pd.to_datetime(start_date)
    s_time1 = date_format + relativedelta(days=90)
    # 获取周时间 基金数据
    data_fund = get_fund_week_end_date(secuCode, s_time1, end_date)
    week_times = data_fund['end_date'].tolist()
    data_fund['interval_return'] = 1
    for i in range(1, len(data_fund)):
        data_fund.loc[i, 'interval_return'] = data_fund.loc[i - 1, 'interval_return'] * (
                    1 + data_fund.loc[i, 'weekly_return'])

    # 获取基准指数数据
    df = get_fund_benchmark_daily_return(secuCode)
    jz_data_week = get_funds_weekly_returns(df)
    # data_fund_jz = jz_data_week[jz_data_week['end_date'].isin(week_times)]
    data_fund_jz = pd.merge(jz_data_week, data_fund[['year', 'week']], on=['year', 'week'], how='inner')
    # data_fund_jz = jz_data_week
    data_fund_jz['jz_interval_return'] = 1
    data_fund_jz = data_fund_jz.reset_index(drop=True)
    data_fund_jz.sort_values(by=["end_date"],inplace=True)
    data_fund_jz.drop_duplicates(subset=["year","week"], keep='first', inplace=True)
    data_fund_jz.reset_index(drop=True, inplace=True)
    data_fund_jz.drop(columns="end_date", inplace=True)

    for i in range(1, len(data_fund_jz)):
        data_fund_jz.loc[i, 'jz_interval_return'] = data_fund_jz.loc[i - 1, 'jz_interval_return'] * (
                    1 + data_fund_jz.loc[i, 'weekly_return'])
    logger.info(data_fund_jz)
    data_fund = pd.merge(data_fund, data_fund_jz, on=["year","week"], how="left")
    #data_fund['jz_interval_return'] = data_fund_jz['jz_interval_return']
    data_fund = data_fund[['end_date', 'interval_return', 'jz_interval_return']]

    logger.info(min(week_times))
    # 指数计算
    max_close = get_index_max_close(min(week_times), 'H11001')
    logger.info(max_close)
    index_data = get_index_close_times_return('H11001', week_times)
    index_data['indexs_H11001'] = ((index_data['close'] - max_close) / max_close) + 1

    if index_type == '债券基金':
        data_fund['index_interval_return'] = index_data['indexs_H11001']
    elif index_type == '股票基金':
        max_close_2 = get_index_max_close(min(week_times), '000985')
        index_data_985 = get_index_close_times_return('000985', week_times)
        index_data_985['indexcs_985'] = ((index_data_985['close'] - max_close_2) / max_close_2) + 1
        data_fund['index_interval_return'] = index_data_985['indexcs_985']
    else:
        max_close_2 = get_index_max_close(min(week_times), '000985')
        index_data_985 = get_index_close_times_return('000985', week_times)
        index_data_985['indexcs_985'] = ((index_data_985['close'] - max_close_2) / max_close_2) + 1
        index_data['indexcs_985'] = index_data_985['indexcs_985']
        index_data['indexs_data_return'] = (index_data['indexcs_985'] + index_data['indexs_H11001']) / 2
        data_fund['index_interval_return'] = index_data['indexs_data_return']
    return data_fund


if __name__ == '__main__':
    df = fund_five_star_picture(1, 2, '2025-06-30')
    # df = fund_five_star_nav_pic("request_id", "type", "001097", "2015-03-26", "2024-03-31", "股票基金")
    logger.info(df)
