# -*- coding: utf-8 -*-
"""
Created on Thu Apr  9 08:55:28 2020

@author: 64823
"""

from __future__ import division
import pandas as pd
import numpy as np
from datetime import datetime

from app.common.log import logger
from app.utils import *
from app.repository import MF_AssetAllocation as MF_asset
from app.repository import MF_KeyStockPortfolio as MF_key
from app.repository import LC_ExgIndustry as LC_exg


# label_1
def stock_bond_position(asset_data, period_list):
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
        for period in [x for x in period_list if x < len(data)/4]:
            stock_list = data['RatioInNV_x'].to_list()
            bond_list = data['RatioInNV_y'].to_list()
            temp = data[['ReportDate']]
            temp['stock_all_in_NV'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.mean(stock_list[x-period*4:x]), range(period*4, len(stock_list)+1)))
            temp['bond_all_in_NV'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.mean(bond_list[x-period*4:x]), range(period*4, len(bond_list)+1)))
            temp['stock_all_in_NV_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(stock_list[x - period * 4:x], ddof=1), range(period * 4, len(stock_list) + 1)))
            temp['bond_all_in_NV_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(bond_list[x - period * 4:x], ddof=1), range(period * 4, len(bond_list) + 1)))
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = asset_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data.dropna(how='all', thresh=5)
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
        lambda x: x['RatioInNV'].sum()/x['StockInNV'].max())

    label_data1 = pd.DataFrame(label_data1, columns=['stock_CRn']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'stock_CRn']]
        result['period'] = 0
        for period in [x for x in period_list if x < len(data)/4]:
            stock_list = data['stock_CRn'].to_list()
            temp = data[['ReportDate']]
            temp['stock_CRn'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.mean(stock_list[x-period*4:x]), range(period*4, len(stock_list)+1)))
            temp['stock_CRn_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(stock_list[x - period * 4:x], ddof=1), range(period * 4, len(stock_list) + 1)))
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
        lambda x: x.tail(3)['RatioInNV'].sum()/x['RatioInNV'].sum())
    label_data2 = pd.DataFrame(label_data2, columns=['industry_CRn']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'industry_CRn']]
        result['period'] = 0
        for period in [x for x in period_list if x < len(data)/4]:
            ind_list = data['industry_CRn'].to_list()
            temp = data[['ReportDate']]
            temp['industry_CRn'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.mean(ind_list[x-period*4:x]), range(period*4, len(ind_list)+1)))
            temp['industry_CRn_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(ind_list[x - period * 4:x], ddof=1), range(period * 4, len(ind_list) + 1)))
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data2 = label_data2.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data2.reset_index(inplace=True)
    del label_data2['level_2']

    label_data = pd.merge(label_data1, label_data2, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='inner')
    label_data = label_data.dropna(how='all', thresh=5)
    # label_data.to_csv('fund_labels/portfolio_CRn.csv', index=False)
    return label_data


'''
# label_2
def holder_structure(holder_data, period_list):
    holder_data['quart'] = holder_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    holder_data = holder_data[holder_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del holder_data['quart']
    holder_data.sort_values('ReportDate', inplace=True)

    def my_use(data):
        result = data[['ReportDate']]
        result['ins_holder_ratio'] = data['ins_holder_ratio']
        result['ind_holder_ratio'] = data['ind_holder_ratio']
        result['period'] = 0
        for period in [x for x in period_list if x < len(data)/2]:
            ins_list = data['ins_holder_ratio'].to_list()
            ind_list = data['ind_holder_ratio'].to_list()
            temp = data[['ReportDate']]
            temp['ins_holder_ratio'] = [np.nan]*(period*2-1) + list(map(
                lambda x: np.mean(ins_list[x-period*2:x]), range(period*2, len(ins_list)+1)))
            temp['ind_holder_ratio'] = [np.nan]*(period*2-1) + list(map(
                lambda x: np.mean(ind_list[x-period*2:x]), range(period*2, len(ind_list)+1)))
            temp['ins_holder_std'] = [np.nan]*(period*2-1) + list(map(
                lambda x: np.std(ins_list[x - period * 2:x], ddof=1), range(period * 2, len(ins_list) + 1)))
            temp['ind_holder_std'] = [np.nan]*(period*2-1) + list(map(
                lambda x: np.std(ind_list[x - period * 2:x], ddof=1), range(period * 2, len(ind_list) + 1)))
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = holder_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    # return label_data
    
    
def cal_next_quart_return(stock_return, date_list):
    date_list.sort()
    date_list += [datetime.now()]

    def my_use(data):
        result = []
        for i in range(len(date_list[:-1])):
            temp = data[(data['TradingDay'] >= date_list[i]) & (data['TradingDay'] <= date_list[i+1])]
            if len(temp) == 0:
                continue
            else:
                result += [{'ReportDate': date_list[i],
                            'NextRe': temp['ClosePrice'].iloc[-1] / temp['ClosePrice'].iloc[0] - 1}]
        return pd.DataFrame(result)
    stock_return.sort_values(['StockInnerCode', 'TradingDay'], inplace=True)
    next_return = stock_return.groupby('StockInnerCode').apply(my_use)
    next_return.reset_index(inplace=True)
    del next_return['level_1']
    return next_return
    
    
# label_4
def portfolio_return(port_data, stock_return, period_list):
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    del port_data['StockInNV']

    next_return = cal_next_quart_return(stock_return, port_data['ReportDate'].drop_duplicates().tolist())
    port_data = pd.merge(port_data, next_return, on=['StockInnerCode', 'ReportDate'], how='left')
    port_data['NextRe'] = port_data['NextRe'].fillna(0)
    next_return = port_data.groupby(['InnerCode', 'SecuCode', 'ReportDate']).apply(lambda x:
                                                                                   sum(x['NextRe']*x['RatioInNV']))
    next_return = pd.DataFrame(next_return, columns=['next_return']).reset_index()
    next_return['next_return'] = np.log(next_return['next_return'] + 1)

    def my_use(data):
        result = data[['ReportDate', 'next_return']]
        result['period'] = 0
        for period in [x for x in period_list if x < len(data)/4]:
            stock_list = data['next_return'].to_list()
            temp = data[['ReportDate']]
            temp['next_return'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.sum(stock_list[x-period*4:x]), range(period*4, len(stock_list)+1)))
            temp['next_return_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(stock_list[x - period * 4:x], ddof=1), range(period * 4, len(stock_list) + 1)))
            temp['period'] = period
            result = result.append(temp)
        return result

    label_data = next_return.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    # return label_data
'''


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
        lambda x: sum((x['RatioInNV_x']-x['RatioInNV_y']).abs()))
    label_data = pd.DataFrame(label_data, columns=['turnover']).reset_index()

    def my_use(data):
        result = data[['ReportDate', 'turnover']]
        result['period'] = 0
        for period in [x for x in period_list if x < len(data)/4]:
            turnover_list = data['turnover'].to_list()
            temp = data[['ReportDate']]
            temp['turnover'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.mean(turnover_list[x-period*4:x]), range(period*4, len(turnover_list)+1)))
            temp['turnover_std'] = [np.nan]*(period*4-1) + list(map(
                lambda x: np.std(turnover_list[x - period * 4:x], ddof=1), range(period * 4, len(turnover_list) + 1)))
            temp['period'] = period
            result = result.append(temp)
        return result
    label_data = label_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    # label_data.to_csv('fund_labels/portfolio_turnover.csv', index=False)
    label_data = label_data.dropna(how='all', thresh=5)
    return label_data


# label_6
def industry_max(port_data_input, industry_data, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
    del port_data['StockInNV']
    port_data.sort_values(['InnerCode', 'ReportDate', 'RatioInNV'], inplace=True)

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
        result = data[['ReportDate', 'Industry', 'RatioInNV']].groupby('ReportDate').apply(
            lambda x: my_use2(x.tail(3)))
        result.reset_index(inplace=True)
        del result['level_1']
        result['period'] = 0
        for period in [x for x in period_list if x < len(date_list)/4]:
            result_temp = pd.DataFrame()
            for i in range(period*4 - 1, len(date_list)):
                temp = data[(data['ReportDate'] <= date_list[i]) & (data['ReportDate'] >= date_list[i-(period*4-1)])]
                temp = temp.groupby('Industry').apply(lambda x: x['RatioInNV'].sum()/(period*4))
                temp = pd.DataFrame(temp.sort_values(), columns=['RatioInNV']).reset_index().tail(3)
                temp = my_use2(temp)
                temp['ReportDate'] = date_list[i]
                result_temp = result_temp.append(temp)
            result_temp['period'] = period
            result = result.append(result_temp)
        return result

    label_data = label_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data.dropna(how='all', thresh=5)
    # label_data.to_csv('fund_labels/portfolio_max_industry.csv', index=False)
    return label_data


# label_7
def stock_max(port_data_input, period_list):
    port_data = port_data_input.copy()
    port_data['quart'] = port_data['ReportDate'].apply(lambda x: x.strftime("%Y-%m-%d")[5:])
    port_data = port_data[port_data['quart'].isin(['03-31', '06-30', '09-30', '12-31'])]
    del port_data['quart']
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
        result = data[['ReportDate', 'StockCode', 'RatioInNV']].groupby('ReportDate').apply(
            lambda x: my_use2(x.tail(3)))
        result.reset_index(inplace=True)
        del result['level_1']
        result['period'] = 0
        for period in [x for x in period_list if x < len(date_list)/4]:
            result_temp = pd.DataFrame()
            for i in range(period*4 - 1, len(date_list)):
                temp = data[(data['ReportDate'] <= date_list[i]) & (data['ReportDate'] >= date_list[i-(period*4-1)])]
                temp = temp.groupby('StockCode').apply(lambda x: x['RatioInNV'].sum()/(period*4))
                if len(temp) == 0:
                    return
                temp = pd.DataFrame(temp.sort_values(), columns=['RatioInNV']).reset_index().tail(3)
                temp = my_use2(temp)
                temp['ReportDate'] = date_list[i]
                result_temp = result_temp.append(temp)
            result_temp['period'] = period
            result = result.append(result_temp)
        return result

    label_data = port_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data.dropna(how='all', thresh=5)
    # label_data.to_csv('fund_labels/portfolio_max_stock.csv', index=False)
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
        result = {'RatioInNV': data['RatioInNV'].sum(), 'holding_time': len(data)/4}
        return pd.DataFrame([result])

    def my_use(data):
        date_list = data['ReportDate'].drop_duplicates().to_list()
        date_list.sort()
        result = pd.DataFrame()
        for period in [x for x in period_list if x < len(date_list)/4]:
            result_temp = pd.DataFrame()
            for i in range(period*4 - 1, len(date_list)):
                temp = data[(data['ReportDate'] <= date_list[i]) & (data['ReportDate'] >= date_list[i-(period*4-1)])]
                temp = temp.groupby('StockInnerCode').apply(lambda x: my_use2(x, period))
                temp.sort_values('RatioInNV', inplace=True)
                temp = temp.tail(3)['holding_time'].mean()
                temp = pd.DataFrame([date_list[i], temp], index=['ReportDate', 'holding_time']).T
                result_temp = result_temp.append(temp)
            result_temp['period'] = period
            result = result.append(result_temp)
        return result

    label_data = port_data.groupby(['InnerCode', 'SecuCode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_2']
    label_data = label_data.dropna(how='all', thresh=5)
    # label_data.to_csv('fund_labels/portfolio_holding_time.csv', index=False)
    return label_data


def save_data():

    benchmark = '000300'
    start = '2010-01-01'

    period_list = [1, 3, 5]
    jy_con = DbUtil.get_conn('jydb')
    asset_data = MF_asset.get_asset_data(start, jy_con)
    port_data = MF_key.get_port_data(start, jy_con)
    port_data_stocks = MF_key.get_port_stocks(start, jy_con)
    industry_data = LC_exg.get_industry_1(jy_con)

    # labels
    label_data = stock_bond_position(asset_data, period_list)
    temp = portfolio_CRn(port_data, industry_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    temp = portfolio_turnover(port_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    temp = industry_max(port_data, industry_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    temp = stock_max(port_data_stocks, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    temp = holding_time(port_data, period_list)
    label_data = pd.merge(label_data, temp, on=['InnerCode', 'SecuCode', 'ReportDate', 'period'], how='left')
    logger.info('start save data')
    label_data = label_data[label_data['stock_CRn'] <= 1]
    label_data = label_data[label_data['holding_time'] <= 5]
    DbHandleUtil.save('fund_rating_portfolio_analysis', label_data)
    logger.info('end save data')
    return {'if_success': 'success'}


if __name__ == '__main__':
    data_r = save_data()
