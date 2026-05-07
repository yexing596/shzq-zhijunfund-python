# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
计算发行以来的区间收益率并入库
@author: Administrator
"""

from __future__ import division
import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import relativedelta
from dateutil import parser
import math
import statsmodels.api as sm
from scipy import stats
from app.repository.MF_FundArchives import fund_pool_rank
from app.repository.mutual_fund_ret import get_fund_netvaluere, get_fund_start_end_nvs
from app.repository.fund_information import get_fund_secucodes
from app.repository.MF_FundNetValueRe import accumulated_unit_nv_indicator, accumulated_unit_nv_indicator_all
from app.repository.QT_IndexQuote import index_price
from app.repository.fund_type import get_fund_type
from app.repository.fund_change_new import *
from app.utils import *
from app.common.log import logger


def cal_interval_return_all():
    ### 定义变量
    # 获取基金池时间
    # benchmark = '399300'
    # 数据加载区间
    today = datetime.datetime.today()
    # today = parser.parse('2020-12-07')
    # 加载数据库配置
    # 计算逻辑
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])
    my_fund_type = get_fund_type()
    my_fund_type = my_fund_type.drop_duplicates(subset=['InnerCode'])
    my_fund_type = my_fund_type[my_fund_type['ListedState'].isin([1, 9])]
    fund_ = fund_all.query("Type != 1")
    fund_ = fund_.merge(my_fund_type[['InnerCode', 'first_class_type']], on='InnerCode')
    # 计算区间收益率
    out = list()
    fund_innercodes = fund_['InnerCode'].tolist()
    current_convert_codes = convert_codes(fund_innercodes)
    convert_innercodes = current_convert_codes['InnerCode'].tolist()
    non_convert_innercodes = np.setdiff1d(fund_innercodes, convert_innercodes)
    fund_secucodes = get_fund_secucodes(non_convert_innercodes)
    non_convert_secucodes = fund_secucodes['SecuCode'].tolist()

    convert_secucodes = get_fund_secucodes(convert_innercodes)
    convert_secucodes = convert_secucodes['SecuCode'].tolist()
    df1 = calculate_non_convert_interval_return_all(non_convert_secucodes)
    df2 = calculate_convert_interval_return_all(convert_secucodes)
    df = df1.append(df2)
    # df = fund_[['InnerCode', 'SecuCode','first_class_type']].merge(df, on='InnerCode')
    # df = df.rename(columns={'first_class_type':'fund_type'})
    # DbHandleUtil.save('mf_interval_return_1', df)
    return df


def calculate_convert_interval_return_all(convert_secucodes):
    out = list()
    for i in convert_secucodes:
        ret = list()
        nv = get_fund_netvaluere(i)
        if not nv.empty:
            chg = np.exp(nv['complex_log_return'].sum()) - 1
            date = nv['EndDate'].iloc[-1]
            ret.append(i)
            ret.append(date)
            ret.append(chg)
            out.append(ret)
    df = pd.DataFrame(out, columns=['SecuCode', 'EndDate', 'interval_return_all'])
    return df


def calculate_non_convert_interval_return_all(non_convert_secucodes):
    out = list()
    for i in non_convert_secucodes:
        ret = list()
        nv = get_fund_start_end_nvs(i)
        if len(nv) > 1:
            chg = (nv.iloc[0, 1] / nv.iloc[1, 1]) - 1
            date = nv.iloc[0, 2]
            ret.append(i)
            ret.append(date)
            ret.append(chg)
            out.append(ret)
    df = pd.DataFrame(out, columns=['SecuCode', 'EndDate', 'interval_return_all'])
    return df

if __name__ == '__main__':
    print("V")
