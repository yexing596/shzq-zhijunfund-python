# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""
from app.repository.mf_return import get_funds_returns
from app.repository.shzq_fund_five_star_index import *
from app.repository.index_daily_quote import get_industry_returns_by_codes
from app.common.log import logger
import datetime
import numpy as np
import pandas as pd
from app.utils import *



# 获取季度时间
def get_times_quarter(date):
    # 季初：
    month = (date.month - 1) - (date.month - 1) % 3 + 1
    newdate = datetime.datetime(date.year, month, 1)
    stat_condtions = newdate.strftime('%Y-%m-%d')
    # 季末：
    month = (date.month - 1) - (date.month - 1) % 3 + 1
    if month == 10:
        newdate = datetime.datetime(date.year + 1, 1, 1) + datetime.timedelta(days=-1)
    else:
        newdate = datetime.datetime(date.year, month + 3, 1) + datetime.timedelta(days=-1)
    end_condtions = newdate.strftime('%Y-%m-%d')

    # 上季初：
    month = (date.month - 1) - (date.month - 1) % 3 + 1
    newdate = datetime.datetime(date.year, month, 1)
    newdate = newdate + datetime.timedelta(days=-1)
    newdate = datetime.datetime(newdate.year, newdate.month - 2, 1)
    ll_condtions = newdate.strftime('%Y-%m-%d')

    # 上季末：
    month = (date.month - 1) - (date.month - 1) % 3 + 1  # 10
    newdate = datetime.datetime(date.year, month, 1)
    newdate = newdate + datetime.timedelta(days=-1)
    last_condtions = newdate.strftime('%Y-%m-%d')
    date_times = [ll_condtions, last_condtions, stat_condtions, end_condtions]
    return date_times

def get_data(date,index_name):
    date_times = get_times_quarter(pd.to_datetime(date))

    crash = get_index_crash(date_times[0], date_times[1], index_name)
    logger.info(crash)
    #计算出上季度各基金的占比
    data = get_fund_five_star(date_times[1], index_name)
    if data.empty:
        return pd.DataFrame()
    maincodes_sizes = sum(data['size'])
    data['ratio'] = data['size'] / maincodes_sizes

    #获取季度时间内目标基金每天的对数收益
    dfs = get_funds_returns(data['secucode'].tolist(), date_times[2], date_times[3])
    dfs = dfs.rename(columns={'SecuCode': 'secucode', 'TradingDay': 'report_date'})
    data = dfs.merge(data, on='secucode', how='left')

    #累加算出累计收益率，并乘以权重
    data_2 = data.groupby(['secucode'])
    data['cumsum_log_return'] = np.exp(data_2['log_return'].cumsum())-1
    data['interval_return'] = data['ratio'] * data['cumsum_log_return']

    #更具时间分组求和
    df = data.groupby('report_date')['interval_return'].sum().reset_index()
    df['crash'] = (df['interval_return']+1) * crash
    df['index_name'] = index_name
    DbHandleUtil.save('shzq_fund_five_star_index', df, 'zhijunfund', ext_sql=None, del_data=False)

def sync_fund_star_index():
    yesterday = (datetime.date.today() + datetime.timedelta(days=-1)).strftime("%Y-%m-%d")
    max_time = get_max_time_crash()
    logger.info(max_time)
    if max_time == '2015-1-1':
        query = """
            select distinct end_date
                      from shzq_fund_five_star_quarterly
                      where date_format(end_date, '%c-%e') in ('3-31','6-30','9-30','12-31') and end_date >'2015-1-1'
    order by end_date
                        """
        data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['end_date'].tolist()+[yesterday]
        yesterday = max_time
        for x in data_p:
            logger.info(x)
            ds = get_data(x, '普通股票基金')
            dsc = get_data(x, '偏股混合基金')
    else:
        ds = get_data(yesterday, '普通股票基金')
        dsc = get_data(yesterday, '偏股混合基金')
    #'市场市值'
    max_time_index = get_max_time_crash()
    logger.info(max_time_index)
    if str(max_time_index) >= str(yesterday):
        # yesterday = (datetime.date.today() + datetime.timedelta(days=-1)).strftime("%Y-%m-%d")
        data = get_industry_returns_by_codes(['000985', 'H11001'], str(yesterday))
        # data['interval_return'] = data['growth_rate'] * 0.5
        weights = {'000985': 0.6, 'H11001': 0.4}
        data['interval_return'] = data.apply(lambda row: row['growth_rate'] * weights[row['code']], axis=1)
        df = data.groupby('date')['interval_return'].sum().reset_index()
        df['interval_return'] = df['interval_return'] + 1
        df = df.rename(columns={'date': 'report_date'})
        df['index_name'] = '市场市值'
        DbHandleUtil.save('shzq_fund_five_star_index', df, 'zhijunfund', ext_sql=None,
                                  del_data=False)

if __name__ == '__main__':
    df = sync_fund_star_index()
