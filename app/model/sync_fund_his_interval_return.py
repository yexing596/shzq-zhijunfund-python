# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""

from app.common.log import logger
import datetime
import requests
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from app.utils import *
from dateutil.relativedelta import relativedelta
from app.common.log import logger

pd.set_option('mode.chained_assignment', None)


def find_first_day(day):
    year_start = pd.to_datetime(day[:4] + '-' + '01-01')
    return year_start


def find_week_first_day(day):
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return res


# 用实时计算计算
def get_inter_return(secucodes, start_date, end_date):
    url1 = 'http://10.4.2.87:8201/get_fund_history'
    data = {
        "type": "get_interval_return",
        "secucodes": secucodes,
        "freq": "日",
        "start_date": start_date,
        "end_date": end_date
    }
    r = requests.post(url1, data=json.dumps(data))
    r.close()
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
            this_all_day = date_format + relativedelta(days=1)
            dast['all'] = this_all_day
        else:
            s_time = date_format - relativedelta(months=p-1) + relativedelta(days=1)
            dast[p] = s_time
    return dast


def get_fund_type(secucode):
    query = f"""select third_class_type from fund_type
                where secucode = '{secucode}'"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return str(data['third_class_type'][0])


def sync_interval_return():
    logger.info(123)
    pd.options.display.max_columns = None
    queryd = """
        select secucode ,min(end_date) end_date from mf_return group by secucode
        UNION ALL 
SELECT secucode,min(end_date) end_date FROM mf_mfreturn group by secucode
        """
    data = pd.read_sql(queryd, DbUtil.get_conn('zhijunfund'))

    query = """
    select distinct end_date from mf_return where end_date<'20190101' order by end_date
    """

    times_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['end_date'].tolist()

    for dates in times_data:
        logger.info(dates)
        result_df = pd.DataFrame()
        # 获得设定的数据时间 近一周\一月\二月...
        data_times = get_timsdata(dates)
        for values in data_times:
            # 获得在设定数据的时间段内存在数据的代码
            if values == 'all':
                end_time = datetime.datetime.strftime(data_times[values], '%Y-%m-%d')
                start_time = datetime.datetime.strftime(dates, '%Y-%m-%d')
            else:
                start_time = datetime.datetime.strftime(data_times[values], '%Y-%m-%d')
                end_time = datetime.datetime.strftime(dates, '%Y-%m-%d')
            if values != 'thisyear':
                df_clean = data[data['end_date'] <= data_times[values]]
            else:
                df_clean = data[data['end_date'] <= data_times['all']]


            if not df_clean.empty:
                # 计算当前时间的值
                inter_result = get_inter_return(df_clean['secucode'].tolist(), start_time, end_time)

                if not inter_result.empty:
                    inter_result['end_date'] = datetime.datetime.strftime(dates, '%Y-%m-%d')
                    inter_result = inter_result[['secucode', 'end_date', 'interval_return']]

                    inter_result.rename(columns={'interval_return': f'interval_return_{values}'}, inplace=True)

                    inter_result['fund_type'] = inter_result['secucode'].apply(get_fund_type)

                    if not result_df.empty:

                        result_df = pd.merge(result_df, inter_result, how='outer',
                                             on=['secucode', 'end_date', 'fund_type'])
                    else:
                        result_df = inter_result
            else:
                pass
        if not result_df.empty:
                logger.info(result_df)
                DbHandleUtil.save('mf_interval_return', result_df, 'zhijunfund', ext_sql=None, del_data=False)


sync_interval_return()