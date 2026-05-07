#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/19 3:16 下午  

'''
http://hq.sinajs.cn/list=s_sh000905
http://data.gtimg.cn/flashdata/hushen/minute/sh000906.js?maxage=110&0.28163905744440854
'''

import datetime
import re
from datetime import datetime

import pandas as pd
import requests

from app.common.log import logger
from app.resources import StockMinData


class StockMarketIndex:

    @classmethod
    def get_df_stock_market_index(cls, code):
        df = pd.DataFrame(columns=["day", "index"])
        try:
            response = requests.get(
                "http://data.gtimg.cn/flashdata/hushen/minute/%s.js?maxage=110&0.28163905744440854" % code)
            if response.text and ("min_data=" in response.text):
                min_data = response.text.replace("\\n\\", ",")
                min_data_arr = min_data.split("=")[1].split(",\n")
                date = min_data_arr[1].split(":")[1]
                date = "20" + date[0:2] + "-" + date[2:4] + "-" + date[4:6]
                for item in min_data_arr[2:len(min_data_arr) - 1]:
                    item_arr = item.split(" ")
                    date_time_str = date + " " + item_arr[0][0:2] + ":" + item_arr[0][2:4] + ":" + "00"
                    min_date_time = datetime.strptime(date_time_str, '%Y-%m-%d %H:%M:%S')
                    df = df.append(pd.DataFrame([{'day': min_date_time, 'index': item_arr[1]}]), ignore_index=True)
        except Exception as e:
            logger.exception('by http get stock market index:%s  data error' % code)
        return df

    @classmethod
    def get_json_current_stock_market_index(cls, codes):
        # 国内主要指数
        chinaindexes = [
            "sh000001",  # sh000001 上证指数
            "sz399001",  # sz399001 深证成指
            "sz399006",  # sz399006 创业板指
            "sh000300",  # sh000300 沪深300
            "sz399005",  # sz399005 中小板指
            "sh000003",  # sh000003 B股指数
        ]
        data = {}
        index_data = []
        try:
            param = ','.join(codes)
            # param = "s_sh000001,s_sz399001,s_sz399006,s_sh000300"
            response = requests.get("http://hq.sinajs.cn/list=%s" % param)
            if response.text and ("var" in response.text):
                for index in range(len(codes)):
                    code = response.text.replace("%", "").splitlines()[index]
                    if re.search('(")(.+)(")', code):
                        code = response.text.replace("%", "").splitlines()[index]
                        rawdata = re.search('(")(.+)(")', code).group(2)
                        code_data = rawdata.split(",")
                        index_data.append(code_data)
                    else:
                        index_data.append([])
            data = {"time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'), "index_data": index_data}
        except Exception as e:
            logger.exception('by http get cn stock market index data error')
        return data

    @classmethod
    def get_json_current_stock_price(cls, codes):
        data = {}
        index_data = []
        try:
            for index in range(len(codes)):
                codes[index] = StockMinData.stock_index(codes[index])
            param = ','.join(codes)
            # param = "sh600519,sh600809"
            response = requests.get("http://hq.sinajs.cn/list=%s" % param)
            if response.text and ("var" in response.text):
                for index in range(len(codes)):
                    code = response.text.replace("%", "").splitlines()[index]
                    if re.search('(")(.+)(")', code):
                        rawdata = re.search('(")(.+)(")', code).group(2)
                        code_data = rawdata.split(",")
                        if 'hk' in codes[index]:
                            rv = float(code_data[8])
                        else:
                            rv = round((float(code_data[3]) - float(code_data[2])) / float(code_data[2]) * 100, 2)
                        if rv == float(-100.00) or rv == float(100.00):
                            rv = float(0.00)
                        code_data[0] = rv
                        index_data.append(code_data)
                    else:
                        index_data.append([])
            data = {"time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'), "index_data": index_data}
        except Exception as e:
            logger.exception('by http get stock  price data error')
        return data

    @classmethod
    def get_json_current_stock_close_price(cls, codes):
        data = {}
        index_data = []
        try:
            for index in range(len(codes)):
                codes[index] = StockMinData.stock_index(codes[index])
            param = ','.join(codes)
            # param = "sh600519,sh600809"
            response = requests.get("http://hq.sinajs.cn/list=%s" % param)
            if response.text and ("var" in response.text):
                for index in range(len(codes)):
                    code = response.text.replace("%", "").splitlines()[index]
                    if re.search('(")(.+)(")', code):
                        rawdata = re.search('(")(.+)(")', code).group(2)
                        code_data = rawdata.split(",")
                        if 'hk' in codes[index]:
                            close = float(code_data[3])
                        else:
                            close = float(code_data[2])
                        code_data[0] = close
                        index_data.append(code_data)
                    else:
                        index_data.append([])
            data = {"time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'), "index_data": index_data}
        except Exception as e:
            logger.exception('by http get stock  price data error')
        return data