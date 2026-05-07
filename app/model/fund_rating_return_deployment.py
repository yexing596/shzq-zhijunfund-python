# -*- coding: utf-8 -*-
"""
Created on Thu Apr 30 10:39:53 2020
货币基金各周期收益率-部署任务-基金投顾业务
@author: Administrator
"""

from __future__ import division
import pandas as pd
import datetime
import numpy as np
from dateutil.relativedelta import relativedelta

from app.repository.MF_FundArchives import fund_pool
from app.repository.MF_MFNetValue import get_LatestWeeklyYield
from app.repository.fund_type import get_fund_type
from app.utils import *
from app.common.log import logger


# 统计数据在同周期商品的排名
def rank_fund(rev_daily):
    tmp = rev_daily.copy()
    ret = list()
    for idx, group_ in tmp.groupby(['period']):
        print(idx)
        temp = group_.copy()
        temp['rank'] = temp['weeklyyieldavg'].rank(method='first', ascending=False)
        temp['Count'] = len(temp)
        ret.append(temp)
    result = pd.concat(ret)
    return result


def save_data():
    month_period = [1, 3, 6, 12, 24, 36, 60]
    #
    # 日期更新
    today = datetime.datetime.today()
    e_day = str(today)[:10]
    s_day = str(today - relativedelta(months=65))[:10]

    # 取全部基金,计算存续期，填写管理人信息
    fund_all = fund_pool()
    fund_all = fund_all[['InnerCode', 'SecuCode', 'ListedState']]
    fund_all = fund_all[fund_all['ListedState'] == 1]
    my_fund_type = get_fund_type()
    my_fund_type = my_fund_type.drop_duplicates(subset=['InnerCode'])
    my_fund_type = my_fund_type[['InnerCode', 'first_class_type', 'third_class_type']]
    hb_fund_type = my_fund_type.query("first_class_type == '货币市场基金' | third_class_type == '短期理财债券基金'")
    hb_fund_type = hb_fund_type.merge(fund_all, on='InnerCode')
    # ###
    # # 统计近7日收益率
    fund_lst = hb_fund_type.InnerCode.tolist()
    ret = list()
    for f in fund_lst:
        print(f)
        rev7 = get_LatestWeeklyYield(f, s_day)
        rev7 = rev7.dropna(subset=['LatestWeeklyYield'])
        if len(rev7) > 0:
            for p in month_period:
                print(p)
                res = list()
                start_day = today - relativedelta(months=p)
                tmp = rev7[rev7['EndDate'] >= start_day]
                if len(tmp) > 0:
                    tmp = tmp.sort_values(by='EndDate')
                    real_s_day = tmp.EndDate.tolist()[0]
                    real_e_day = tmp.EndDate.tolist()[-1]

                    if (real_s_day - start_day).days <= 7:
                        rev_m = tmp.LatestWeeklyYield.mean()
                        res.append(f)
                        res.append(real_e_day)
                        res.append(p)
                        res.append(rev_m)
                        ret.append(res)
    df_rev = pd.DataFrame(ret, columns=['InnerCode', 'EndDate', 'period', 'weeklyyieldavg'])
    # 排序
    rank_ = rank_fund(df_rev)
    rank_1 = rank_[['InnerCode', 'Count', 'EndDate', 'weeklyyieldavg', 'rank', 'period']]
    rank_1['rank'] = rank_1['rank'].round().astype('Int64')
    ret = list()
    for i in month_period:
        tmp = rank_1.query("period==%s" % i)
        tmp = tmp.rename(columns={'weeklyyieldavg': 'weeklyyieldavg_' + str(i), 'rank': 'rank_' + str(i),
                                  'Count': 'rank_all_num_' + str(i)})
        del tmp['period']
        ret.append(tmp)

    for i in range(len(ret)):
        print(i)
        if i == 0:
            out = ret[i].copy()
        else:
            tmp = ret[i].copy()
            if len(tmp) > 0:
                tmp = tmp.iloc[:, [0, 1, 3, 4]]
                out = out.merge(tmp, on='InnerCode', how='left')

    fund_info = hb_fund_type[['InnerCode', 'SecuCode']]
    out_ = fund_info.merge(out, on='InnerCode')
    out_['EndDate'] = out_['EndDate'].mode()[0]
    all_num_lst = ['rank_all_num_' + str(t) for t in month_period]
    out_[all_num_lst] = out_[all_num_lst].fillna(method='ffill')
    out_ = out_.astype('object')
    DbHandleUtil.save('mf_mfweeklyyieldavg', out_)
    return "Success"


if __name__ == '__main__':
    save_data()
