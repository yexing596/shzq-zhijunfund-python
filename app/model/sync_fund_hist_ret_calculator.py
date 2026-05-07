# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""

import datetime
import requests
import json
import numpy as np
import pandas as pd
from app.repository.fund_hist_type import get_all_funds_hist_type
from app.utils import *
from dateutil.relativedelta import relativedelta
from app.common.log import logger
from app.utils.ConfigUtil import *

pd.set_option('mode.chained_assignment', None)


def find_first_day(day):
    year_start = pd.to_datetime(day[:4] + '-' + '01-01')
    return year_start


def find_week_first_day(day):
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return res


# 用实时计算计算
def get_inter_return(secucodes, index_code, indicator_calculator_type, start_date, end_date, if_main):
    if if_main == 0:
        data = {
            "type": indicator_calculator_type,
            "secucodes": secucodes,
            "start_date": start_date,
            "end_date": end_date,
            "annualization": "1",
            "freq": "日",
            "interest": "0.03"
        }
        url = ConfigUtil.get_fund_computer_url() + '/get_fund_index_by_type'
    else:
        data = {
            "type": indicator_calculator_type,
            "secucodes": secucodes,
            "index_code": index_code,
            "start_date": start_date,
            "end_date": end_date,
            "freq": "日",
            "annualization": "1",
            "interest": "0.03"
        }
        url = ConfigUtil.get_fund_computer_url() + '/get_fund_index_data'
    # logger.info(url)
    # logger.info(json.dumps(data))
    r = requests.post(url, data=json.dumps(data), timeout=15)
    r.close()
    # print(r.text )
    if r.text == 'Internal Server Error':
        return pd.DataFrame()
    elif r.json()['code'] != 500:
        df = pd.DataFrame(r.json()['data'])
        return df
    else:
        return pd.DataFrame()


# 获取时间
def get_timsdata(dates):
    date_format = pd.to_datetime(dates)
    periods = ['all', 'week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    dast = {}
    for p in periods:
        if p == 'week':
            this_week_first_day = find_week_first_day(date_format) + relativedelta(days=1)
            dast['week'] = this_week_first_day
        elif p == 'thisyear':
            this_year_first_day = find_first_day(date_format.strftime('%Y-%m-%d'))
            dast['thisyear'] = this_year_first_day
        elif p == 'all':
            # this_all_day = date_format + relativedelta(days=1)
            dast['all'] = pd.to_datetime('1980-1-1')
        else:
            s_time = date_format - relativedelta(months=p) + relativedelta(days=1)
            dast[p] = s_time
    return dast


def fund_hist_ret_calculator():
    hist_type = get_all_funds_hist_type()
    hist_type = hist_type[hist_type['first_class_type'] != '已终止'].rename(columns={'start_date': 'start_date_his'})

    indicator_calculators = ['get_interval_return', 'get_max_drawdown', 'get_downside_volatility', 'get_shap',
                             'get_sortino', 'get_historical_var', 'get_annualized_return', 'get_annualized_volatility']

    index_indicator_calculators = ['get_treynor_ratio', 'get_information_ratio', 'get_m2', 'get_jensens', 'get_alpha',
                                   'get_beta', 'get_excess_annualised_return']

    # 获取基金
    queryd = """
        select secucode ,StartDate start_date, expire_date from fund_information
        """
    data = pd.read_sql(queryd, DbUtil.get_conn('zhijunfund'))

    # 防止断点，续上之前跑的
    queryds = """
            select max(end_date) end_date from mf_interval_return 
            where end_date <= '2019-1-1'
            """
    data_maxtime = pd.read_sql(queryds, DbUtil.get_conn('zhijunfund')).dropna()
    if data_maxtime.empty:
        end_date = '1980-1-1'
    else:
        end_date = data_maxtime['end_date'].iloc[0]

    logger.info(end_date)
    ##获取时间
    query = """
    select distinct end_date from mf_return where
      end_date > '{}' and end_date < '2019-1-1' order by end_date
    """.format(end_date)

    times_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['end_date'].tolist()[:20]
    logger.info(times_data)
    # times_data = [pd.to_datetime('2021-01-08 00:00:00')]
    for dates in times_data:
        logger.info(pd.to_datetime('today'))
        # 获得设定的数据时间 近一周\一月\二月...
        data_times = get_timsdata(dates)
        logger.info(data_times)

        df_clean = data[
            ((data['expire_date'] >= dates) | (data['expire_date'].isnull())) & (data['start_date'] <= dates)]
        hist_type_s = hist_type[hist_type['start_date_his'] <= dates]
        hist_type_s = hist_type_s.groupby('secucode').apply(
            lambda x: x[x['start_date_his'] == x['start_date_his'].max()]) \
            .reset_index(drop=True)

        df_clean = df_clean.merge(hist_type_s, on='secucode', how='left')
        df_clean = df_clean[~(df_clean['third_class_type'].isnull())]
        end_time = dates
        if not df_clean.empty:
            df_clean_all = df_clean[['secucode', 'third_class_type', 'start_date']]
            # 不 参与指数的计算
            if_main = 0
            index_code = '000300'
            datss = get_indicator_calculator_data(indicator_calculators, data_times, df_clean_all, index_code, end_time,
                                                  if_main)

            if str(end_time) > '2002-01-04 00:00:00':
                if_main = 1
                # 参与指数的计算
                df_clean_zq = df_clean[
                    ((df_clean['third_class_type'] == '长期纯债基金') | (df_clean['third_class_type'] == '中短期纯债基金') | (df_clean['third_class_type'] == '短期纯债基金') | (df_clean['third_class_type'] == np.nan) |
                     (df_clean['third_class_type'] == '标准指数债券基金')) & (
                            df_clean['first_class_type'] == '债券基金')]
                df_clean_zq = df_clean_zq[['secucode', 'third_class_type', 'start_date']]
                index_code = 'H11001'
                datss_zq = get_indicator_calculator_data(index_indicator_calculators, data_times, df_clean_zq, index_code,
                                                         end_time, if_main)

                df_clean_s = df_clean[~df_clean['secucode'].isin(df_clean_zq['secucode'].tolist())]
                df_clean_s = df_clean_s[['secucode', 'third_class_type', 'start_date']]
                index_code = '000300'
                datss_st = get_indicator_calculator_data(index_indicator_calculators, data_times, df_clean_s, index_code,
                                                         end_time, if_main)


def get_indicator_calculator_data(indicator_calculators, data_times, df_clean, index_code, end_time, if_main):
    indicator_calculator_dict = {'get_interval_return': 'interval_return', 'get_max_drawdown': 'maximum_drawdown',
                                 'get_downside_volatility': 'down_std', 'get_shap': 'sharpe', 'get_sortino': 'sortino',
                                 'get_historical_var': 'var', 'get_annualized_return': 'annual_return',
                                 'get_annualized_volatility': 'volatility', 'get_alpha': 'alpha', 'get_beta': 'beta',
                                 'get_treynor_ratio': 'treynor', 'get_information_ratio': 'information_ratio',
                                 'get_m2': 'm2', 'get_jensens': 'jensens',
                                 'get_excess_annualised_return': 'ex_annual_return'}
    for indicator_calculator_type in indicator_calculators:
        # logger.info((indicator_calculator_type, if_main))
        result_df = pd.DataFrame()
        for values in data_times:

            # 获得在设定数据的时间段内存在数据的代码
            start_time = str(data_times[values])
            df_clean = df_clean[df_clean['start_date'] < start_time]
            # logger.info((values,df_clean['secucode'].tolist(), str(end_time),start_time))
            # 计算当前时间的值
            inter_result = get_inter_return(df_clean['secucode'].tolist(), index_code,
                                            indicator_calculator_type, start_time, str(end_time), if_main)
            # logger.info(inter_result)
            if not inter_result.empty:
                inter_result['end_date'] = end_time
                inter_result = inter_result[['secucode', 'end_date', 'result']]

                inter_result.rename(
                    columns={'result': f'{indicator_calculator_dict[indicator_calculator_type]}_{values}'},
                    inplace=True)

                if not result_df.empty:
                    result_df = pd.merge(result_df, inter_result, how='outer',
                                         on=['secucode', 'end_date'])
                else:
                    result_df = inter_result
        if not result_df.empty:
            result_df = result_df.merge(df_clean, on='secucode', how='left') \
                .rename(columns={'third_class_type': 'fund_type'})
            logger.info(result_df)
            DbHandleUtil.save('mf_{}'.format(indicator_calculator_dict[indicator_calculator_type]),
                              result_df, 'zhijunfund', ext_sql=None, del_data=False)


if __name__ == '__main__':
    # pd.set_option('display.max_rows', None)  # 展示所有行 2023-02-01 14:18:22,816
    pd.set_option('display.max_columns', None)  # 展示所有列
    data_times = get_timsdata('2022-8-9')
    fund_hist_ret_calculator()
    inter_result = get_timsdata('1998-09-30')
    print(inter_result)
    # df_clean = pd.DataFrame({'secucode':['008080']})
    # m2_ = get_indicator_calculator_data(['get_information_ratio'], {'all': '1980-1-1'}, df_clean,
    # 'H11001', '2021-01-08', 1)
    # 2023-01-31 10:06:26,
