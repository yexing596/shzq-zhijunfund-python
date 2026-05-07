# -*- coding: utf-8 -*-
"""
Created on 2020-12-03
基金快筛-基金六个标签计算
@author: Administrator
"""
from __future__ import division
import pandas as pd
import numpy as np

from app.repository.mf_volatility_1 import get_volatility_quick_selcect
from app.utils import *
from app.repository.fund_type import get_fund_type
from app.repository.mf_interval_return_1 import get_interval_quick_selcect


def save_data():
    # 参数
    # 累计收益率阈值
    rev_para = [0, 0.05, 0.10]
    rev_label = ['收益高', '收益较高', '收益适中']
    vol_label = ['波动高', '波动适中', '波动低']
    # 确定基金池,保留股票，混合，债券型，并对其中None,alpha,beta型进行处理
    fund_pools = get_fund_type()
    fund_pools = fund_pools.query("ListedState == 1")
    fund_pools = fund_pools[fund_pools.first_class_type.isin(['股票基金', '混合基金', '债券基金'])]
    # fund_pools.second_class_type = fund_pools.second_class_type.fillna('0')
    # fund_pools = fund_pools[~fund_pools.second_class_type.isin(['alpha型', 'beta型'])]
    # fund_pools = fund_pools[(fund_pools['first_class_type'] != '混合型') | (fund_pools['second_class_type'] != '0')]
    # fund_pools = fund_pools[(fund_pools['first_class_type'] != '混合型') | (~fund_pools.second_class_type.isin(['alpha型', 'beta型']))]
    fund_pools = fund_pools.drop_duplicates(subset=['InnerCode'])
    # 新增一列，表示偏股还是偏债
    fund_pools['type'] = np.nan
    fund_pools.loc[(fund_pools.first_class_type == '债券基金') | (fund_pools.second_class_type == '偏债混合基金'), 'type'] = '偏债型'
    fund_pools.type = fund_pools.type.fillna("偏股型")
    # 提取基金近3年的累计收益率 和 近3年的年化波动率
    rev_36 = get_interval_quick_selcect(fund_pools.InnerCode.tolist())
    rev_36 = rev_36.dropna()

    volatility_36 = get_volatility_quick_selcect(fund_pools.InnerCode.tolist())
    volatility_36 = volatility_36.dropna()

    # 计算标签
    # 计算收益标签
    # 计算 收益率标签
    tmp1 = fund_pools[['InnerCode', 'SecuCode', 'type']].merge(rev_36, on='InnerCode')
    ret_1 = list()
    for idx, group_ in tmp1.groupby("type"):
        tmp = group_.copy()
        tmp['counts'] = len(tmp)
        tmp['rank'] = tmp.interval_return_36.rank(ascending=False, method='max')
        tmp['ratio'] = tmp['rank'] / tmp['counts']
        ret_1.append(tmp)
    ret_df_1 = pd.concat(ret_1)
    ret_df_1['label'] = ''
    ret_df_1['rev_dj'] = ''
    ret_df_1.loc[
        ret_df_1.ratio < 0.33, 'rev_dj'] = '1'
    ret_df_1.loc[
        (ret_df_1.ratio >= 0.33) & (ret_df_1.ratio < 0.67), 'rev_dj'] = '2'
    ret_df_1.loc[
        (ret_df_1.ratio > 0.67), 'rev_dj'] = '3'

    ret_df_1.loc[
        (ret_df_1.rev_dj == '1') & (ret_df_1.interval_return_36 > rev_para[2]), 'label'] = rev_label[0]

    ret_df_1.loc[
        (ret_df_1.rev_dj == '2') & (ret_df_1.interval_return_36 > rev_para[1]), 'label'] = rev_label[1]

    ret_df_1.loc[
        (ret_df_1.rev_dj == '3') & (ret_df_1.interval_return_36 > rev_para[0]), 'label'] = rev_label[2]
    ret_df_1 = ret_df_1[ret_df_1['label'] != '']
    DbHandleUtil.save('fund_labels_quick_select', ret_df_1[['InnerCode', 'SecuCode', 'EndDate', 'label', 'type']])
    # 计算波动率标签
    tmp2 = fund_pools[['InnerCode', 'SecuCode', 'type']].merge(volatility_36, on='InnerCode')
    ret_2 = list()
    for idx, group_ in tmp2.groupby("type"):
        tmp = group_.copy()
        tmp['counts'] = len(tmp)
        tmp['rank'] = tmp.volatility_36.rank(method='max')
        tmp['ratio'] = tmp['rank'] / tmp['counts']
        ret_2.append(tmp)
    ret_df_2 = pd.concat(ret_2)
    ret_df_2['label'] = ''
    ret_df_2.loc[
        ret_df_2.ratio < 0.33, 'label'] = vol_label[2]
    ret_df_2.loc[
        (ret_df_2.ratio >= 0.33) & (ret_df_2.ratio < 0.67), 'label'] = vol_label[1]
    ret_df_2.loc[
        (ret_df_2.ratio > 0.67), 'label'] = vol_label[0]
    ret_df_2 = ret_df_2[ret_df_2['label'] != '']
    DbHandleUtil.save('fund_labels_quick_select', ret_df_2[['InnerCode', 'SecuCode', 'EndDate', 'label', 'type']])
    return "success"


if __name__ == '__main__':
    print("V")
    # ss = ret_df_1[['InnerCode','SecuCode','label']].merge(ret_df_2[['InnerCode','SecuCode','label']],on=['InnerCode','SecuCode'],how='outer')
    # ss1 = ss.merge(fund_pools[['InnerCode','SecuCode','type']],on=['InnerCode','SecuCode'],how='outer')
    # # 特别处理
    # stars = get_fundrate_last_lfp_1203()
    # ss2 = ss1.merge(stars[['InnerCode','stars']],how='left')
    # ss2.to_excel("quick_select.xls",encoding='gbk')
    # stars = stars.query("stars > 3")
    # ss = stars[['InnerCode', 'stars']].merge(ret_df_2)
    # ss1 = ss[ss['type'] == '偏股型']
    # ss1 = ss1.sort_values(by='InnerCode')
    # ss1.label.value_counts()
    #
    # ss2 = ss[ss['type'] == '偏债型']
    # ss2.label.value_counts()
