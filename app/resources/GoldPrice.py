#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/21 11:45 上午  
'''
http://api.k780.com/?app=finance.gold_price&goldid=1053&appkey=10003&sign=b59bc3ef6191eb9f747dd4e83c99f2a4&format=json
'''

from datetime import datetime
import time, datetime
import re, json
import pandas as pd
import requests

from app.common.log import logger


class GoldPrice:

    @classmethod
    def get_json_au9999_price(cls):
        data = {}
        try:
            response = requests.get("http://api.k780.com/?app=finance.gold_price&goldid=1053&appkey=10003&sign=b59bc3ef6191eb9f747dd4e83c99f2a4&format=json" )
            json_data = json.loads(response.text)
            if json_data.get('success') == '1':
                data = json_data.get('result').get('dtList').get('1053')
        except Exception as e:
            logger.exception('by http get gold price error')
        return data
