# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
新基金总结-基金经理偏好
@author: Administrator
"""
from app.model import asset_distribution, stock_distribution_time_period, \
    max_industry_distribution, industry_distribution_change, max_stocks_changes
from app.repository.MF_FundManagerNew import get_basic_manager_information_lfp
from app.repository.fund_manager_information import get_manager_info
from app.repository.fund_information import get_fund_secucodes
from app.repository.manager_funds import get_fund_managers_by_date
from app.model.fund_manager_prefer_remark import manager_preference
import datetime
import pandas as pd
from app.common.log import logger

def get_pub_day(pub_day):
    year = int(pub_day[:4])
    month = int(pub_day[5:7])
    if month in [11, 12, 1]:
        if month == 1:
            year = year - 1
            month = 9
            day = 30
        else:
            month = 9
            day = 30
    elif month in [2, 3, 4]:
        year = year - 1
        month = 12
        day = 31
    elif month in [5, 6, 7]:
        month = 3
        day = 31
    elif month in [8, 9, 10]:
        month = 6
        day = 30
    rt = str(year) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
    return rt


def get_last_pub_day(pub_day):
    year = int(pub_day[:4])
    month = int(pub_day[5:7])
    if month == 3:
        year = year - 1
        month = 12
        day = 31
    else:
        month = month - 3
        if month in [6, 9]:
            day = 30
        else:
            day = 31
    rt = str(year) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
    return rt


def fund_manager_preferrence(request_id, type, fund_innercode, end_date):
    # 基金代码
    try:
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        remark_new_manager = ""
        manager = get_fund_managers_by_date(fund_secucode, end_date)
        for m in manager.manager_code.tolist():
            remark_r_1 = manager_preference(m, end_date)
            remark_r_1 = ', '.join(str(i) for i in remark_r_1)
            remark_r_1 = '<p>' + remark_r_1 + '</p>'
            remark_new_manager = remark_new_manager + remark_r_1
        if len(remark_new_manager) == 0:
            remark_new_manager = '<p>' + "暂无数据" + '</p>'
        return [remark_new_manager]
    except:
        return ['<p>' + "暂无数据" + '</p>']


if __name__ == '__main__':
    request_id = 1
    type = 1
    fund_innercode = 463919
    end_date = '2022-08-26'
    n = fund_manager_preferrence(request_id, type, fund_innercode, end_date)
