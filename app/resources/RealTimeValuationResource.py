#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/9/9 5:23 下午
import decimal
import json
from datetime import datetime

import MySQLdb
import pandas as pd
import pyarrow as pa

from app.resources import StockMinData
from app.resources.ConstantsResource import ConstantsResource
from app.resources.StockMarketIndex import StockMarketIndex
from app.utils import DbUtil
from app.utils.DecimalEncoder import DecimalEncoder
from app.utils.RedisUtil import RedisUtil


class RealTimeValuationResource:
    prefix_key = 'zhijunfund-python:real_time_valuation:'
    expires = 10 * 3600

    @classmethod
    def get_innercode_by_innercode_cache(cls, fund_innercode):
        key = cls.prefix_key + "get_innercode_by_innercode_cache:" + str(fund_innercode)
        redis_client = RedisUtil.get_redis_client()
        innercode = redis_client.get(key)
        if not innercode:
            innercode = cls.get_innercode_by_innercode(fund_innercode)
            if innercode:
                redis_client.set(key, innercode, cls.expires)
        return int(innercode)

    @classmethod
    def get_holding_tracking_data2_by_innercode_cache(cls, fund_innercode):
        key = cls.prefix_key + "get_holding_tracking_data2_by_innercode_cache:" + str(fund_innercode)
        redis_client = RedisUtil.get_redis_client()
        redis_data = redis_client.get(key)
        if not redis_data:
            data = cls.get_holding_tracking_data2_by_innercode(fund_innercode)
            if data:
                for k in data.keys():
                    if isinstance(data[k], decimal.Decimal):
                        data[k] = float(data[k])
                redis_client.set(key, json.dumps(data), cls.expires)
            return data
        else:
            return json.loads(redis_data)

    @classmethod
    def get_tradingDate_today_cache(cls, fund_innercode, today):
        redis_client = RedisUtil.get_redis_client()
        key = 'zhijunfund-python:real_time_valuation:get_tradingDate_today_cache:' + str(
            fund_innercode) + ":" + today.strftime('%Y-%m-%d')
        df_bytes_from_redis = redis_client.get(key)
        context = pa.default_serialization_context()

        if df_bytes_from_redis:
            df_from_redis = context.deserialize(df_bytes_from_redis)
            return df_from_redis
        else:
            df = cls.get_tradingDate_today(today)
            if not df.empty:
                df_bytes = context.serialize(df).to_buffer().to_pybytes()
                redis_client.set(key, df_bytes, cls.expires)
            return df

    @classmethod
    def get_price_today_cache(cls, fund_innercode, codes, tradingdays):
        redis_client = RedisUtil.get_redis_client()
        key = 'zhijunfund-python:real_time_valuation:get_price_today_cache:' + str(fund_innercode) + ":" + str(codes) + \
              tradingdays.iloc[
                  -2].strftime('%Y-%m-%d')
        price = redis_client.get(key)
        if price:
            return float(price)
        else:
            price = cls.get_price_today(codes, tradingdays)
            if price:
                redis_client.set(key, float(price), cls.expires)
            return float(price)

    @classmethod
    def get_UnitNV_by_innercode_cache(cls, fund_innercode, tradingdays):
        redis_client = RedisUtil.get_redis_client()
        key = 'zhijunfund-python:real_time_valuation:get_UnitNV_by_innercode_cache:' + str(
            fund_innercode) + ":" + tradingdays.iloc[-2].strftime('%Y-%m-%d')
        UnitNV = redis_client.get(key)
        if UnitNV:
            return float(UnitNV)
        else:
            UnitNV = cls.get_UnitNV_by_innercode(fund_innercode, tradingdays)
            if UnitNV:
                redis_client.set(key, float(UnitNV), cls.expires)
            return float(UnitNV)

    @classmethod
    def get_stock_close_by_code_cache(cls, code):
        redis_client = RedisUtil.get_redis_client()
        key = 'zhijunfund-python:real_time_valuation:get_stock_close_by_code_cache:' + code
        data = redis_client.get(key)
        if data:
            return json.loads(data)
        else:
            codes = [code]
            close_data = StockMarketIndex.get_json_current_stock_close_price(codes)
            data = close_data['index_data'][0][0]
            if data:
                result_data = {'close': float(data), 'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
                redis_client.set(key, json.dumps(result_data, cls=DecimalEncoder), cls.expires)
                return result_data

    @classmethod
    def get_innercode_by_innercode(cls, fund_innercode):
        query = """select InnerCode from zhijunfund.fund_information where SecuCode = (select MainCode
        from zhijunfund.fund_information where InnerCode = {InnerCode})""".format(InnerCode=fund_innercode)
        conn = DbUtil.get_conn()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query)
                result = cursor.fetchone()
                innercode = result[0]
        finally:
            # conn.close()
            pass
        return innercode

    @classmethod
    def get_holding_tracking_data2_by_innercode(cls, fund_innercode):
        query = """select alpha_2, beta1_2, beta2_2 from zhijunfund.holding_tracking_data2 where TradingDay = (
            select max(TradingDay) from zhijunfund.holding_tracking_data2 where alpha_2 is not null and beta1_2 is not null
            and beta2_2 is not null and InnerCode = {fund}) and InnerCode = {fund}""".format(fund=fund_innercode)
        conn = DbUtil.get_conn()
        try:
            with conn.cursor(cursorclass=MySQLdb.cursors.DictCursor) as cursor:
                cursor.execute(query)
                result = cursor.fetchone()
        finally:
            # conn.close()
            pass
        return result

    @classmethod
    def get_tradingDate_today(cls, today):
        query = """select TradingDate from QT_TradingDayNew where TradingDate <= '{today}' and TradingDate >= '{last}'
        and IfTradingDay = 1 and SecuMarket = 83""".format(
            today=today.strftime('%Y-%m-%d'), last=(today - pd.offsets.DateOffset(months=1)).strftime('%Y-%m-%d'))
        tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))['TradingDate'].drop_duplicates().sort_values()
        return tradingdays

    @classmethod
    def get_price_today(cls, codes, tradingdays):
        query = """select close price from zj_data.index_daily_quote where code = '000300'
        and date = '{last}'""".format(codes="','".join(codes), last=tradingdays.iloc[-2])
        last_index_price = pd.read_sql(query, DbUtil.get_conn())['price'][0]
        return last_index_price

    @classmethod
    def get_UnitNV_by_innercode(cls, fund_innercode, tradingdays):
        query = """select UnitNV from JYDB.MF_FundNetValueRe where InnerCode = {fund} and TradingDay = '{last}'""".format(
            fund=fund_innercode, last=tradingdays.iloc[-2])
        UnitNV = pd.read_sql(query, DbUtil.get_conn())['UnitNV'].iloc[0]
        return UnitNV

    @classmethod
    def get_stock_close_by_code(cls, code):
        query = """select close,date from zj_data.stock_daily_quote where code='{code}' ORDER BY id desc limit 1""".format(
            code=code)
        conn = DbUtil.get_conn()
        with conn.cursor(cursorclass=MySQLdb.cursors.DictCursor) as cursor:
            cursor.execute(query)
            result = cursor.fetchone()
        return result

    @classmethod
    def get_stock_codes_nv(cls, nv_time, stock_codes):
        key = "zhijunfund-java:real_time_valuation:stock_min_data:"
        redis_client = RedisUtil.get_redis_client()
        nv_arr = []
        for code in stock_codes:
            stock_code_key = key + code
            time_price = redis_client.hget(stock_code_key, str(nv_time))
            if not time_price:
                return None
            else:
                stock_json = RealTimeValuationResource.get_stock_close_by_code_cache(code)
                if not stock_json:
                    return None
                else:
                    close_price = float(stock_json.get('close'))
                    nv = (float(time_price.decode().replace('"', ''))-close_price) / close_price * 100
                    nv_arr.append([nv])
        return nv_arr

    @classmethod
    def get_stock_index_price(cls, nv_time, stock_index):
        redis_client = RedisUtil.get_redis_client()
        key = "zhijunfund-java:real_time_valuation:stock_min_data:{stock_index}".format(stock_index=stock_index)
        data = redis_client.hget(key, nv_time)
        if data:
            return float(data.decode().replace('"', ''))
        else:
            return None


