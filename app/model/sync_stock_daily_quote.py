import pandas as pd
import datetime
import numpy as np
from app.utils import *
from datetime import date, datetime, timedelta
import math
from app.repository.SecuMain import *
from app.repository.QT_Performance import *
from app.repository.QT_AdjustingFactor import *
from app.repository.LC_STIBPerformance import *
from app.repository.LC_STIBAdjustingFactor import *
from app.repository.stock_daily_quote import *
from app.common.log import logger


def sync_return(df):
    df = df.sort_values(by='date')
    df['close'] = df['close'].astype('float')
    df['growth'] = df['close'].diff()
    df['simple_return'] = df['close'].pct_change()
    df['log_return'] = np.log(df['close'] / df['close'].shift(1))
    df['change_range'] = (df['high'] - df['low']) / df['close'].shift(1)
    df['ma5'] = df['close'].rolling(window=5).mean()
    df['ma10'] = df['close'].rolling(window=10).mean()
    df['ma20'] = df['close'].rolling(window=20).mean()
    return df


def get_stock_adjusted_price(stock_innercode: int, stock_type: str, **kwargs):
    """
    Return adjusted stock prices up until the date specified.
    Use parameter window to limit the size of returned data.
    """
    current_date = kwargs.get('end_date', pd.to_datetime('today').strftime("%Y-%m-%d"))
    start_date = kwargs.get('start_date', '1990-01-01')
    # helper function
    def _price_adjuster(df, data_factor):
        df = df.merge(data_factor, left_on='date', right_on='ExDiviDate', how='outer')
        date_list = df['date'].tolist()
        df.loc[df['date'].isnull(), 'date'] = df['ExDiviDate']
        df = df.sort_values(by='date', ascending=False)
        df['factor'] = df['factor'].bfill()
        df = df[df['date'].isin(date_list)]
        df[['close', 'open', 'high', 'low', 'factor']] = df[['close', 'open', 'high', 'low', 'factor']].astype('float')
        df['close'] = round(df['close'] * df['factor'], 4)
        df['open'] = round(df['open'] * df['factor'], 4)
        df['high'] = round(df['high'] * df['factor'], 4)
        df['low'] = round(df['low'] * df['factor'], 4)
        df = df.drop(['factor', 'ExDiviDate'], axis=1)
        df = df.dropna(subset=['close'])
        return df
    if stock_type == 'a':
        data_factor = read_a_share_adjusting_factor(stock_innercode)
        data_stock = read_stock_price(stock_innercode, start_date, current_date)
    else:
        data_factor = read_kc_share_adjusting_factor(stock_innercode)
        data_stock = read_kc_stock_price(stock_innercode, start_date, current_date)
    if data_stock.empty:
        return pd.DataFrame()
    data_factor = data_factor.query(f"ExDiviDate <= '{current_date}'")
    if not data_factor.empty:
        data_factor = data_factor.append({'ExDiviDate': pd.to_datetime('1900-01-01'),
                                          'factor': 1}, ignore_index=True)
        # at the beginning, factor is 1.
        # This needs to be added manually, because it's lacking in JYDB
        data_factor['factor'] /= data_factor['factor'].iloc[0]
        data_stock = _price_adjuster(data_stock, data_factor)
    return data_stock


def sync_stock_daily_quote(request_id, type, secucodes=None):

    if secucodes:
        stocks = get_stock_innercode(secucodes)
    else:
        stocks = get_stock_info()
    if stocks.empty:
        return {'if_success': 'no update'}
    logger.info('number of A shares to update: %s' % (len(stocks)))
    for i in np.arange(len(stocks)):
        stock_code = stocks['stock_code'].iloc[i]
        logger.info('update stock %s: %s' % (i, stock_code))
        innercode = stocks['stock_innercode'].iloc[i]
        max_updatetime = get_stock_price_max_updatetime(stock_code)
        if max_updatetime.empty:
            df = get_stock_adjusted_price(innercode, 'a')
            if df.empty:
                continue
            df = sync_return(df)
        else:
            updatetime = max_updatetime['update_time'].iloc[0]
            date = max_updatetime['date'].iloc[0]
            data_factor = read_a_share_adjusting_factor_by_date(innercode, updatetime)
            if not data_factor.empty:
                df = get_stock_adjusted_price(innercode, 'a')
                if df.empty:
                    continue
                df = sync_return(df)
            else:
                hist_data = get_stock_price_by_num(stock_code, date, num=20)
                start_date = hist_data['date'].iloc[0]
                df = get_stock_adjusted_price(innercode, 'a', start_date=start_date)
                if df.empty:
                    continue
                df = df.append(hist_data)
                df = sync_return(df)
                df = df[df['date'] > date]
        if not df.empty:
            df['code'] = stock_code
            DbHandleUtil.save('stock_daily_quote', df, 'zhijunfund')

    return {'if_success': 'sucess'}


def sync_kc_stock_daily_quote(request_id, type, secucodes=None):

    if secucodes:
        stocks = get_stock_innercode(secucodes)
    else:
        stocks = get_kc_stock_info()
    if stocks.empty:
        return {'if_success': 'no update'}
    logger.info('number of KC shares to update: %s' % (len(stocks)))
    for i in np.arange(len(stocks)):
        stock_code = stocks['stock_code'].iloc[i]
        logger.info('update stock %s: %s' % (i, stock_code))
        innercode = stocks['stock_innercode'].iloc[i]
        max_updatetime = get_stock_price_max_updatetime(stock_code)
        if max_updatetime.empty:
            df = get_stock_adjusted_price(innercode, 'kc')
            if df.empty:
                continue
            df = sync_return(df)
        else:
            updatetime = max_updatetime['update_time'].iloc[0]
            date = max_updatetime['date'].iloc[0]
            data_factor = read_kc_share_adjusting_factor_by_date(innercode, updatetime)
            if not data_factor.empty:
                df = get_stock_adjusted_price(innercode, 'kc')
                if df.empty:
                    continue
                df = sync_return(df)
            else:
                hist_data = get_stock_price_by_num(stock_code, date, num=20)
                start_date = hist_data['date'].iloc[0]
                df = get_stock_adjusted_price(innercode, 'kc', start_date=start_date)
                if df.empty:
                    continue
                df = df.append(hist_data)
                df = sync_return(df)
                df = df[df['date'] > date]
        if not df.empty:
            df['code'] = stock_code
            DbHandleUtil.save('stock_daily_quote', df, 'zhijunfund')

    return {'if_success': 'sucess'}


