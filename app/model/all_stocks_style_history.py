# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基于全部持仓给基金打风格标签
@author: Administrator
"""
from __future__ import division
import math
import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
from dateutil import parser
import datetime

from app.common.log import logger
from app.repository.LC_ExgIndustry import get_industry
from app.repository.LC_MainindexNew import get_finance_indicators_lfp, get_finance_DividendPS_lfp, \
    get_interval_finance_indicators_lfp, get_internal_finance_DividendPS_lfp
from app.repository.MF_KeyStockPortfolio import get_key_stocks, get_interval_key_stocks
from app.repository.MF_StockPortfolioDetail import get_stock_portfolio_details_interval_lfp
from app.repository.QT_Performance import get_one_price_nv
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository.SecuMain import get_stock_name, get_stock_name_hk
from app.repository.fund_information import get_main_code_lfp, get_main_code
from app.repository.fund_type import get_first_type_lfp
from app.utils import *


def get_max_enddate(df):
    ret = list()
    for idx, group in df.groupby('CompanyCode'):
        tmp = group.sort_values(by='EndDate').tail(1)
        ret.append(tmp)
    return pd.concat(ret)


def topsis(df, zb_lst, direc, w):
    temp = df.copy()
    zb_list = zb_lst
    tmp = temp[zb_list]
    tmp1 = (tmp - tmp.min()) / (tmp.max() - tmp.min())
    g = list()
    b = list()
    for i in range(len(direc)):
        if direc[i] > 0:
            g.append(tmp1.iloc[:, i].max())
            b.append(tmp1.iloc[:, i].min())
        else:
            g.append(tmp1.iloc[:, i].min())
            b.append(tmp1.iloc[:, i].max())
    g_d = pd.Series(g, index=zb_list)
    b_d = pd.Series(b, index=zb_list)
    tmp2 = tmp1.copy()
    G_tmp = tmp1 - g_d
    tmp2['G'] = G_tmp.apply(lambda x: (x.multiply(x)).multiply(np.array(w)).sum() ** 0.5, axis=1)
    B_tmp = tmp1 - b_d
    tmp2['B'] = B_tmp.apply(lambda x: (x.multiply(x)).multiply(np.array(w)).sum() ** 0.5, axis=1)
    temp['topsis'] = tmp2['B'] / (tmp2['G'] + tmp2['B'])
    return temp


def save_data():
    logger.info("start exec all_stocks_style_history")
    year = range(2010, 2021)
    history = list()
    for i in year:
        for m in ['-04-01', '-10-01']:
            history.append(str(i) + m)

    # history = ['2020-03-31']

    # 基础标签标识
    # main_code = get_main_code()
    style_nv = ['大盘', '中盘', '小盘']
    style_value = ['价值型', '平衡型', '成长型']
    label_lst = []
    for a in style_nv:
        for b in style_value:
            label_lst.append(a + '-' + b)
    label_df = pd.DataFrame(label_lst, columns=['style'])
    for day in history:
        logger.info(day)
        if day > '2020-12-31':
            break
        # 当天的日期
        today = parser.parse(day)
        e_day = str(today)[:10]
        # 半年前
        half_years_ago = str(today - relativedelta(months=6))[:10]
        one_years_ago = str(today - relativedelta(months=12))[:10]
        # 获取最近一个交易日
        last_td = get_last_tradingday(e_day)
        # 获取全部股票
        all_stock = get_stock_name()

        # 基金风格标签
        price_nv = get_one_price_nv(all_stock.InnerCode, str(last_td)[:10])
        #  贴总市值风格标签
        nv_label = price_nv[['InnerCode', 'TotalMV']]
        nv_label = nv_label.merge(all_stock)
        nv_label.sort_values(by='TotalMV', ascending=False, inplace=True)
        nv_label['cum_totalmv'] = nv_label.TotalMV.cumsum()
        nv_label['cum_totalmv_ratio'] = nv_label['cum_totalmv'] / nv_label.TotalMV.sum()
        nv_label['mv_label'] = ''
        nv_label.loc[nv_label['cum_totalmv_ratio'] < 0.5, 'mv_label'] = '大盘'
        nv_label.loc[(nv_label['cum_totalmv_ratio'] >= 0.5) & (nv_label['cum_totalmv_ratio'] < 0.85), 'mv_label'] = '中盘'
        nv_label.loc[nv_label['cum_totalmv_ratio'] >= 0.85, 'mv_label'] = '小盘'
        nv_label = nv_label.rename(columns={'InnerCode': 'StockInnerCode'})
        # 贴价值风格标签
        all_finance_ind = get_interval_finance_indicators_lfp(all_stock.CompanyCode, half_years_ago, e_day)
        all_finance_ind = get_max_enddate(all_finance_ind)
        DividendPS = get_internal_finance_DividendPS_lfp(all_stock.CompanyCode, one_years_ago, e_day)
        DividendPS = get_max_enddate(DividendPS)
        all_finance_ind = all_finance_ind.merge(DividendPS[['CompanyCode', 'DividendPS']])
        all_finance_ind = all_stock[['InnerCode', 'SecuCode', 'CompanyCode']].merge(all_finance_ind)
        all_finance_ind[['EPSTTM', 'OperatingRevenuePSTTM', 'NetAssetPS', 'OperCashFlowPSTTM', 'DividendPS']] = \
            all_finance_ind[
                ['EPSTTM', 'OperatingRevenuePSTTM', 'NetAssetPS', 'OperCashFlowPSTTM', 'DividendPS']].fillna(0)

        all_finance_ind[
            ['OperatingRevenueGrowRate', 'NetProfitGrowRate', 'NetOperateCashFlowYOY', 'NetAssetGrowRate']] = \
            all_finance_ind[
                ['OperatingRevenueGrowRate', 'NetProfitGrowRate', 'NetOperateCashFlowYOY', 'NetAssetGrowRate']].fillna(
                -100)
        all_finance_ind = all_finance_ind.merge(price_nv[['InnerCode', 'ClosePrice']])
        all_finance_ind['EPSTTM'] = all_finance_ind['EPSTTM'] / all_finance_ind['ClosePrice']
        all_finance_ind['OperatingRevenuePSTTM'] = all_finance_ind['OperatingRevenuePSTTM'] / all_finance_ind[
            'ClosePrice']
        all_finance_ind['NetAssetPS'] = all_finance_ind['NetAssetPS'] / all_finance_ind['ClosePrice']
        all_finance_ind['OperCashFlowPSTTM'] = all_finance_ind['OperCashFlowPSTTM'] / all_finance_ind['ClosePrice']
        all_finance_ind['DividendPS'] = all_finance_ind['DividendPS'] / all_finance_ind['ClosePrice']
        # 贴价值指标评分
        zb_lst_1 = ['EPSTTM', 'OperatingRevenuePSTTM', 'NetAssetPS', 'OperCashFlowPSTTM', 'DividendPS']
        direc = [1, 1, 1, 1, 1]
        w = [4, 1, 1, 1, 1]
        # a_lst = col + aggressive
        out1 = topsis(all_finance_ind, zb_lst_1, direc, w)
        out1 = out1.rename(columns={'topsis': 'ovs'})
        # 贴成长指标评分
        zb_lst_2 = ['OperatingRevenueGrowRate', 'NetProfitGrowRate', 'NetOperateCashFlowYOY', 'NetAssetGrowRate']
        direc_2 = [1, 1, 1, 1]
        w_2 = [1, 1, 1, 1]
        out2 = topsis(all_finance_ind, zb_lst_2, direc_2, w_2)
        out2 = out2.rename(columns={'topsis': 'ogs'})
        # 价值成长标签计算
        vg_lable = out1[['InnerCode', 'ovs']].merge(out2[['InnerCode', 'ogs']])
        vg_lable = all_stock.merge(vg_lable)
        vg_lable['vcg'] = vg_lable['ogs'] - vg_lable['ovs']
        vg_lable = vg_lable.sort_values(by='vcg')
        vg_lable['tmp'] = range(len(vg_lable))
        vg_lable['style_label'] = ''
        vg_lable.loc[vg_lable['tmp'] < (len(vg_lable) / 3), 'style_label'] = '价值型'
        vg_lable.loc[
            (vg_lable['tmp'] >= (len(vg_lable) / 3)) & (
                    vg_lable['tmp'] < (len(vg_lable) * 2 / 3)), 'style_label'] = '平衡型'
        vg_lable.loc[vg_lable['tmp'] > (len(vg_lable) * 2 / 3), 'style_label'] = '成长型'
        vg_lable = vg_lable.rename(columns={'InnerCode': 'StockInnerCode'})

        # 输出个股风格
        stock_style = nv_label[['StockInnerCode', 'mv_label']].merge(vg_lable[['StockInnerCode', 'style_label']])
        stock_style['style'] = stock_style['mv_label'] + '-' + stock_style['style_label']

        # 给基金贴标签
        # end_date = datetime.datetime.now().strftime('%Y-%m-%d')
        # start_date = (today - relativedelta(months=6)).strftime('%Y-%m-%d')
        base_label = get_first_type_lfp()
        base_label = base_label[base_label.first_class_type.isin(['股票型', '混合型', '债券型', '指数型', 'ETF联接', 'FOF'])]
        base_label = base_label.drop_duplicates(subset=['InnerCode'])
        base_label = base_label.query("ListedState == 1")

        fund_style_cell = list()
        for f in base_label.InnerCode:
            print(str(f) + ' is get key_holds')
            tmp = get_stock_portfolio_details_interval_lfp(half_years_ago, e_day, f)
            if len(tmp) > 0:
                top10 = tmp[tmp['ReportDate'] == tmp['ReportDate'].max()].copy()
                top10_style = top10.merge(stock_style[['StockInnerCode', 'style']])
                if len(top10_style) > 0:
                    top10_style['RatioInNV'] = top10_style['RatioInNV'] / top10_style['RatioInNV'].sum()
                    fund_stock_style_cell = top10_style[['InnerCode', 'style', 'RatioInNV']].groupby(
                        ['InnerCode', 'style']).sum().reset_index()
                    fund_stock_style_cell_all = label_df.merge(fund_stock_style_cell, how='left')
                    fund_stock_style_cell_all['EndDate'] = tmp['ReportDate'].max()
                    fund_stock_style_cell_all['RatioInNV'] = fund_stock_style_cell_all['RatioInNV'].fillna(0)
                    fund_stock_style_cell_all['InnerCode'] = int(fund_stock_style_cell_all['InnerCode'].mode())
                    fund_style_cell.append(fund_stock_style_cell_all)
        out = pd.concat(fund_style_cell)
        out = out.rename(columns={'RatioInNV': 'Ratio'})
        out.InnerCode = out.InnerCode.astype('int')
        out = base_label[['InnerCode', 'SecuCode', 'MainCode']].merge(out)
        out = base_label[['InnerCode', 'SecuCode', 'MainCode']].merge(out[['MainCode', 'style', 'Ratio', 'EndDate']],
                                                                      on='MainCode')
        # out.to_csv("top_10_style_%s.csv"%day, encoding='gbk')
        DbHandleUtil.save('fund_style_squared_up_all_stock', out)
    logger.info("finished exec all_stocks_style_history")
    return 'success'


if __name__ == '__main__':
    # save_data()
    print("V")
