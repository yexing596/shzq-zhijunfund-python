#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/10/16 4:35 下午
import pandas as pd
from dateutil.relativedelta import relativedelta

from app.utils import DbUtil


def get_tradingDate(today):
    query = """
    select TradingDate TradingDay
    from QT_TradingDayNew
    where SecuMarket = 72
    and IfTradingDay = 1
    and TradingDate <= '%s'
    order by TradingDate desc
    limit 1
    """ % (today)
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return df.loc[0]['TradingDay']


def get_end_date_QT_HKBefRehDQuote_by_innercode(innercode, start_date, end_date):
    query = """
    select InnerCode, TradingDay, ClosePrice
    from QT_HKBefRehDQuote
    where InnerCode = %s
    and TradingDay >= '%s'
    and TradingDay <= '%s'
    order by TradingDay desc 
    limit 1
    """ % (innercode, start_date, end_date)
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return df


def get_start_date_QT_HKBefRehDQuote_by_innercode(innercode, start_date, end_date):
    query = """
    select InnerCode, TradingDay, ClosePrice
    from QT_HKBefRehDQuote
    where InnerCode = %s
    and TradingDay >= '%s'
    and TradingDay <= '%s'
    order by TradingDay  
    limit 1
    """ % (innercode, start_date, end_date)
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return df

def get_date_QT_HKBefRehDQuote_by_innercode(innercode, start_date, end_date):
    query = """
    select InnerCode, TradingDay, ClosePrice
    from QT_HKBefRehDQuote
    where InnerCode = {}
    and TradingDay >= '{}'
    and TradingDay <= '{}'
    order by TradingDay  
    """.format(innercode, start_date, end_date)
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return df

def get_price_data(data):
    start_date = data[data['TradingDay'] == data['TradingDay'].min()]['ClosePrice'].iloc[0]
    end_date = data[data['TradingDay'] == data['TradingDay'].max()]['ClosePrice'].iloc[0]
    data = end_date / start_date - 1
    return data

def hk_stock_interval_return_1(request_id, type, fund_innercode, interval, end_date):
    num = int(interval)
    end_date = get_tradingDate(end_date)
    before_day = end_date + relativedelta(months=-num)
    start_date = get_tradingDate(before_day)

    # df1 = get_end_date_QT_HKBefRehDQuote_by_innercode(fund_innercode, start_date, end_date)
    # if df1.empty:
    #     return pd.DataFrame()
    # p1 = df1['ClosePrice'].iloc[0]
    # df2 = get_start_date_QT_HKBefRehDQuote_by_innercode(fund_innercode, start_date, end_date)
    # p0 = df2['ClosePrice'].iloc[0]
    # nv = p1 / p0 - 1

    df = get_date_QT_HKBefRehDQuote_by_innercode(fund_innercode, start_date, end_date)
    if df.empty:
        return pd.DataFrame()
    df = df.groupby('InnerCode').apply(get_price_data).reset_index().rename(columns={0: 'return_12'})
    df['TradingDay'] = end_date
    df = df.dropna()
    data = df['return_12'].iloc[0]
    return data


if __name__ == '__main__':
    today = "2020-10-16 12:00:00"
    innercode = 1177909
    df = hk_stock_interval_return_1(request_id=111, type=111, fund_innercode=1000546, interval=12, end_date='2026-01-06')
    print(df)
