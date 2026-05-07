# -*- coding: utf-8 -*-
"""
Created on Thu Apr  9 08:55:28 2020

@author: 64823
"""

from __future__ import division
import pandas as pd
import numpy as np
from app.utils import *
from app.repository import MF_AssetAllocation as MF_asset
from app.repository import MF_KeyStockPortfolio as MF_key
from app.repository import LC_ExgIndustry as LC_exg
from app.repository import fund_information as fi
from app.common.log import logger


# label_1
def stock_bond_position(asset_data_input, period_list):
    asset_data = asset_data_input.copy()
    asset_data['quart'] = asset_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    asset_data = asset_data[asset_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del asset_data['quart']

    stock_data = asset_data[asset_data['AssetTypeCode'] == 10020]
    bond_data = asset_data[asset_data['AssetTypeCode'] == 10010]
    asset_data = pd.merge(stock_data, bond_data, on=['InnerCode', 'SecuCode', 'ReportDate'], how='outer')
    asset_data.sort_values('ReportDate', inplace=True)
    asset_data = asset_data.fillna(0)

    def my_use(data):
        result = data[['ReportDate']]
        result['stock_all_in_NV'] = data['RatioInNV_x']
        result['bond_all_in_NV'] = data['RatioInNV_y']
        result['period'] = 0
        result = result.tail(1)
        for period in [x for x in period_list if x < len(data) / 4]:
            stock_list = data['RatioInNV_x'].to_list()
            bond_list = data['RatioInNV_y'].to_list()
            temp = data[['ReportDate']].tail(1)
            temp['stock_all_in_NV'] = np.mean(stock_list[- period * 4:])
            temp['bond_all_in_NV'] = np.mean(bond_list[- period * 4:])
            temp['stock_all_in_NV_std'] = np.std(stock_list[- period * 4:], ddof=1)
            temp['bond_all_in_NV_std'] = np.std(bond_list[- period * 4:], ddof=1)
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = asset_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    # label_data.to_csv('fund_labels/label_asset_allocation.csv', index=False)
    return label_data


# label_3
def portfolio_CRn(port_data_input, industry_data, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    port_data = pd.merge(port_data, industry_data, on='StockInnerCode', how='left')
    port_data.sort_values(['InnerCode', 'ReportDate'], inplace=True)

    label_data1 = port_data.groupby(['InnerCode', 'SecuCode', 'ReportDate']).apply(
        lambda x: x['RatioInNV'].sum() / x['StockInNV'].max())

    label_data1 = pd.DataFrame(label_data1, columns=['stock_CRn']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'stock_CRn']].tail(1)
        result['period'] = 0
        for period in [x for x in period_list if x < len(data) / 4]:
            stock_list = data['stock_CRn'].to_list()
            temp = data[['ReportDate']]
            temp['stock_CRn'] = np.mean(stock_list[- period * 4:])
            temp['stock_CRn_std'] = np.std(stock_list[- period * 4:], ddof=1)
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data1 = label_data1.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data1.reset_index(inplace=True)
    del label_data1['level_2']

    label_data2 = port_data.groupby(['InnerCode', 'SecuCode', 'ReportDate', 'Industry']).apply(
        lambda y: y['RatioInNV'].sum())
    label_data2 = pd.DataFrame(label_data2, columns=['RatioInNV']).reset_index()
    label_data2.sort_values(['InnerCode', 'ReportDate', 'RatioInNV'], inplace=True)
    label_data2 = label_data2.groupby(['InnerCode', 'SecuCode', 'ReportDate']).apply(
        lambda x: x.tail(3)['RatioInNV'].sum() / x['RatioInNV'].sum())
    label_data2 = pd.DataFrame(label_data2, columns=['industry_CRn']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'industry_CRn']].tail(1)
        result['period'] = 0
        for period in [x for x in period_list if x < len(data) / 4]:
            ind_list = data['industry_CRn'].to_list()
            temp = data[['ReportDate']]
            temp['industry_CRn'] = np.mean(ind_list[- period * 4:])
            temp['industry_CRn_std'] = np.std(ind_list[- period * 4:], ddof=1)
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data2 = label_data2.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data2.reset_index(inplace=True)
    del label_data2['level_2']

    label_data = pd.merge(label_data1, label_data2, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='inner')
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    return label_data


# label_5
def portfolio_turnover(port_data_input, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    del port_data['StockInNV']

    next_quart = port_data['ReportDate'].drop_duplicates()
    next_quart.sort_values(inplace=True)
    next_quart.index = next_quart.values
    next_quart = next_quart.shift(1)
    port_next = port_data.copy()
    port_next['ReportDate'] = port_next['ReportDate'].apply(lambda x: next_quart[x])
    port_next.dropna(inplace=True)

    port_data = pd.merge(
        port_data, port_next, on=['InnerCode', 'SecuCode', 'ReportDate', 'StockInnerCode'], how='outer')

    port_data = port_data.fillna(0)

    label_data = port_data.groupby(['InnerCode', 'SecuCode', 'ReportDate']).apply(
        lambda x: sum((x['RatioInNV_x'] - x['RatioInNV_y']).abs()))
    label_data = pd.DataFrame(label_data, columns=['turnover']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'turnover']].tail(1)
        result['period'] = 0
        for period in [x for x in period_list if x < len(data) / 4]:
            turnover_list = data['turnover'].to_list()
            temp = data[['ReportDate']]
            temp['turnover'] = np.mean(turnover_list[- period * 4:])
            temp['turnover_std'] = np.std(turnover_list[- period * 4:], ddof=1)
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = label_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    return label_data


# label_6
def industry_max(port_data_input, industry_data, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    del port_data['StockInNV']

    port_data = pd.merge(port_data, industry_data, on='StockInnerCode', how='left')
    label_data = port_data.groupby(
        ['InnerCode', 'SecuCode', 'ReportDate', 'Industry']).apply(lambda x: sum(x['RatioInNV']))
    label_data = pd.DataFrame(label_data, columns=['RatioInNV']).reset_index()
    label_data.sort_values(['InnerCode', 'ReportDate', 'RatioInNV'], inplace=True)

    def my_use2(data):
        len_temp = len(data)
        data_list = ([np.nan] * (3 - len_temp) + data['Industry'].to_list() +
                     [np.nan] * (3 - len_temp) + data['RatioInNV'].to_list())
        data_columns = ['industry_3', 'industry_2', 'industry_1',
                        'industry_in_NV_3', 'industry_in_NV_2', 'industry_in_NV_1']
        return pd.DataFrame(data_list, index=data_columns).T

    def my_use(data):
        date_list = data['ReportDate'].drop_duplicates().to_list()
        date_list.sort()
        result = data[['ReportDate', 'Industry', 'RatioInNV']]
        result = my_use2(result[result['ReportDate'] == date_list[-1]].tail(3))
        result['ReportDate'] = date_list[-1]
        result['period'] = 0
        for period in [x for x in period_list if x < len(date_list) / 4]:
            temp = data[
                (data['ReportDate'] <= date_list[-1]) & (data['ReportDate'] >= date_list[- (period * 4)])]
            temp = temp.groupby('Industry').apply(lambda x: x['RatioInNV'].sum() / (period * 4))
            temp = pd.DataFrame(temp.sort_values(), columns=['RatioInNV']).reset_index().tail(3)
            temp = my_use2(temp)
            temp['ReportDate'] = date_list[-1]
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = label_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    return label_data


# label_7
def stock_max(port_data_input, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    # del port_data['StockInNV']
    port_data.sort_values(['InnerCode', 'ReportDate', 'RatioInNV'], inplace=True)

    def my_use2(data):
        len_temp = len(data)
        data_list = ([np.nan] * (3 - len_temp) + data['StockCode'].to_list() +
                     [np.nan] * (3 - len_temp) + data['RatioInNV'].to_list())
        data_columns = ['stock_3', 'stock_2', 'stock_1',
                        'stock_in_NV_3', 'stock_in_NV_2', 'stock_in_NV_1']
        return pd.DataFrame(data_list, index=data_columns).T

    def my_use(data):
        date_list = data['ReportDate'].drop_duplicates().to_list()
        date_list.sort()
        result = data[['ReportDate', 'StockCode', 'RatioInNV']]
        result = my_use2(result[result['ReportDate'] == date_list[-1]].tail(3))
        result['ReportDate'] = date_list[-1]
        result['period'] = 0
        for period in [x for x in period_list if x < len(date_list) / 4]:
            temp = data[
                (data['ReportDate'] <= date_list[-1]) & (data['ReportDate'] >= date_list[-(period * 4)])]
            temp = temp.groupby('StockCode').apply(lambda x: x['RatioInNV'].sum() / (period * 4))
            if len(temp) == 0:
                return
            temp = pd.DataFrame(temp.sort_values(), columns=['RatioInNV']).reset_index().tail(3)
            temp = my_use2(temp)
            temp['ReportDate'] = date_list[-1]
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = port_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    return label_data


# label_8
def holding_time(port_data_input, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    del port_data['StockInNV']
    port_data.sort_values(['InnerCode', 'ReportDate'], inplace=True)

    def my_use2(data, period):
        result = {'RatioInNV': data['RatioInNV'].sum(), 'holding_time': len(data) / 4}
        return pd.DataFrame([result])

    def my_use(data):
        date_list = data['ReportDate'].drop_duplicates().to_list()
        date_list.sort()
        result = pd.DataFrame()
        for period in [x for x in period_list if x < len(date_list) / 4]:
            temp = data[
                (data['ReportDate'] <= date_list[-1]) & (data['ReportDate'] >= date_list[-(period * 4)])]
            temp = temp.groupby('StockInnerCode').apply(lambda x: my_use2(x, period))
            temp.sort_values('RatioInNV', inplace=True)
            temp = temp.tail(3)['holding_time'].mean()
            temp = pd.DataFrame([date_list[-1], temp], index=['ReportDate', 'holding_time']).T
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = port_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data[label_data['ReportDate'] == label_data['ReportDate'].max()]
    return label_data


def main():
    start = '2015-01-01'

    period_list = [1, 3, 5]
    # jy_con = DbUtil.get_conn('jydb')
    asset_data = MF_asset.get_asset_data(start)
    port_data = MF_key.get_port_data(start)
    port_data_stocks = MF_key.get_port_stocks(start)
    industry_data = LC_exg.get_industry_1()
    logger.info('fetching data finish')
    # labels
    label_data = stock_bond_position(asset_data, period_list)
    temp = portfolio_CRn(port_data, industry_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('portfolio_CRn finish')
    temp = portfolio_turnover(port_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('portfolio_turnover finish')
    temp = industry_max(port_data, industry_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('industry_max finish')
    temp = stock_max(port_data_stocks, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('stock_max finish')
    temp = holding_time(port_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('holding_time finish')
    label_data = label_data[label_data['stock_CRn'] <= 1]
    code_data = fi.get_main_code()
    label_data = pd.merge(label_data, code_data[['InnerCode', 'MainCode']], on='InnerCode', how='inner')
    del label_data['SecuCode'], label_data['InnerCode']
    label_data = pd.merge(label_data, code_data, on='MainCode', how='left')

    del label_data['MainCode']
    del label_data['Duration']
    DbHandleUtil.save('fund_rating_portfolio_analysis', label_data, 'zhijunfund')
    return "success"


if __name__ == '__main__':
    # data_all = main()
    print("V")
