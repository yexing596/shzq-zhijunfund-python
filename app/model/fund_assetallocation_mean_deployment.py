# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
1、对基金大类资产配置取同类均值
@author: Administrator
"""

import pandas as pd
import numpy as np
import datetime

from app.repository.MF_AssetAllocation import get_assets_total_lfp
from app.repository.fund_type import get_first_type_lfp
from app.repository.MFE_FundTypeChangeNew import get_funds_with_type_by_date
from app.utils import *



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


def save_data():
    # 时间
    today = datetime.datetime.today()
    e_day = str(today)[:10]
    date = get_pub_day(e_day)
    # 计算基金资产配置信息
    # 基金的基本信息
    # fund_info = get_main_code_lfp()
    # 基金池
    fund_pool = get_funds_with_type_by_date(date)
    # fund_pool = fund_pool.query("ListedState==1")
    # fund_pool.drop_duplicates(inplace=True)
    # fund_pool.drop_duplicates(subset=['MainCode'], inplace=True)

    ss = get_assets_total_lfp(fund_pool.InnerCode, date)
    # 求同类均值
    ss = ss.merge(fund_pool[['InnerCode', 'fund_type']])
    ratio_sum = ss[['fund_type', 'AssetTypeCode', 'RatioInNV']].groupby(['fund_type', 'AssetTypeCode'])[
        'RatioInNV'].sum().reset_index()
    tt = ss.groupby('fund_type')['InnerCode'].apply(lambda x: len(x.drop_duplicates())).reset_index()
    tt = tt.rename(columns={'InnerCode': 'counts'})
    # tt = fund_pool[['InnerCode', 'fund_type']].groupby('fund_type').count().reset_index().rename(
    #     columns={'InnerCode': 'counts'})
    ratio_sum = ratio_sum.merge(tt, on='fund_type')
    ratio_sum['RatioInNV_mean'] = ratio_sum['RatioInNV'] / ratio_sum['counts']
    out = ratio_sum[['fund_type', 'AssetTypeCode', 'RatioInNV_mean']]
    out.columns = ['fund_type', 'AssetTypeCode', 'Ratio']
    out['EndDate'] = date
    DbHandleUtil.save('fund_asset_mean', out)
    return "Success"


if __name__ == '__main__':
    save_data()
