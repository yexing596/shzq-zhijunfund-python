#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/9/12 3:13 下午
import json

from app.utils.RedisUtil import RedisUtil

redis_client = RedisUtil.get_redis_client()
fund_innercode_list_key = "zhijunfund-java:real_time_valuation:real_time_fund_innercode_list"
fund_innercode_list = redis_client.smembers(fund_innercode_list_key)
print(len(fund_innercode_list))
for item in fund_innercode_list:
    fund_innercode = item.decode().replace('"', "")
    #print(fund_innercode)





