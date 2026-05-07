#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/4 4:09 下午
import asyncio
import json
from datetime import datetime

import aiohttp
import pandas as pd
import numpy as np
import requests

from app.common.log import logger


class StockMinData:
    '''
    http://data.gtimg.cn/flashdata/hk/minute/hk01810.js?maxage=110&0.28163905744440854
    http://web.ifzq.gtimg.cn/appstock/app/minute/query?code=sz300318
    '''
    @classmethod
    def stock_index(cls, code):
        if code.startswith('0') and len(code) < 6:
            return 'hk%s' % code

        if (code.startswith('0') and len(code) == 6) or code.startswith('3'):
            return 'sz%s' % code

        if code.startswith('6'):
            return 'sh%s' % code

        if code.startswith('4') or code.startswith('8'):
            return 'nq%s' % code

        raise ValueError('Unsupported stock code %s' % code)

    @classmethod
    def get_df_stock_min_price(cls, code):
        df = pd.DataFrame(columns=["day", "price"])
        date_str = None
        try:
            param = cls.stock_index(code)
            response = requests.get("http://web.ifzq.gtimg.cn/appstock/app/minute/query?code=%s" % param)
            json_data = json.loads(response.text)
            if json_data.get('code') == 0:
                if not date_str:
                    date = json_data.get('data').get(param).get('data').get('date')
                    date_str = date[0:4]+"-"+date[4:6]+"-"+date[6:8]
                minutes_array = json_data.get('data').get(param).get('data').get('data')
                if len(minutes_array):
                    minutes_array = pd.DataFrame(minutes_array)
                    
                    def get_time(item):
                        item_arr = item.split()
                        date_now_str = date_str + " " + item_arr[0][0:2] + ":" + item_arr[0][2:4] + ":00"
                        date_now = datetime.strptime(date_now_str, '%Y-%m-%d %H:%M:%S')
                        return date_now
                    minutes_array['day'] = minutes_array[0].apply(get_time)
                    minutes_array['price'] = minutes_array[0].apply(lambda x: x.split()[1])
                    df = minutes_array[['day', 'price']]
        except Exception as e:
            logger.exception('by http get stock df:%s  data error' % code)
        return df

    @classmethod
    def get_json_stock_min_price(cls, code):
        print("~~~~~~~~~~~~~~~~~~~~~~"+code)
        data = None
        try:
            param = cls.stock_index(code)
            response = requests.get("http://web.ifzq.gtimg.cn/appstock/app/minute/query?code=%s" % param)
            json_data = json.loads(response.text)
            if json_data.get('code') == 0:
                data = json_data.get('data').get(param).get('data')
        except Exception as e:
            logger.exception('by http get stock array:%s  data error' % code)
        print("!!!!!!!!!!!!!!!!!!!!!!" + code)
        return data

    @classmethod
    async def fetch_async(cls, code, url):
        # 协程嵌套，只需要处理最外层协程即可fetch_async
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                # 因为这里使用到了await关键字，实现异步，所有他上面的函数体需要声明为异步async
                # resp.status
                result = await resp.text()
                return {"code": code, "result": result}

    @classmethod
    def get_stock_min_price_async(cls, codes):
        event_loop = asyncio.get_event_loop()

        result = {}
        try:
            tasks = []
            for value in codes:
                param = cls.stock_index(value)
                url = "http://web.ifzq.gtimg.cn/appstock/app/minute/query?code=%s" % param
                tasks.append(cls.fetch_async(value, url))
            results = event_loop.run_until_complete(asyncio.gather(*tasks))
            event_loop.close()
            for value in results:
                json_data = json.loads(value.get('result'))
                code = value.get('code')
                df = pd.DataFrame(columns=["day", code])
                if json_data.get('code') == 0:
                    param = cls.stock_index(code)
                    date = json_data.get('data').get(param).get('data').get('date')
                    date_str = date[0:4]+"-"+date[4:6]+"-"+date[6:8]
                    minutes_array = json_data.get('data').get(param).get('data').get('data')
                    if len(minutes_array):
                        for item in minutes_array:
                            item_arr = item.split()
                            date_now_str = date_str + " " + item_arr[0][0:2] + ":" + item_arr[0][2:4] + ":00"
                            date = datetime.strptime(date_now_str, '%Y-%m-%d %H:%M:%S')
                            df = df.append(pd.DataFrame([{'day': date, code: item_arr[1]}]), sort=False, ignore_index=True)
                result[code] = df
        except Exception as e:
            logger.exception('by http get stock:%s  data error' % codes)
        return result



