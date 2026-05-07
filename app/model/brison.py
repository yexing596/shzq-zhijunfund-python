# -*- coding: utf-8 -*-
"""
Created on Thu Apr  9 08:55:28 2020

@author: 64823
"""

from __future__ import division
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from app.repository import LC_IndexComponentsWeight as LC_index
from app.repository import QT_Performance as QT_p
from app.repository import MF_KeyStockPortfolio as MF_key
from app.repository import LC_ExgIndustry as LC_exg
from app.repository import fund_information as fi
from app.utils import *


def brison_use(data_day):
    if sum(data_day['Wight']) == 0:
        return [{'w_b': 0, 'r_b': 0}]
    else:
        result = [{'w_b': sum(data_day['Weight']),
                   'r_b': sum(data_day['ChangePCT'] * data_day['Weight'] / sum(data_day['Weight']))}]
        return pd.DataFrame(result)


def base_brison(benchmark, industry_data, start, end,):

    index_data = LC_index.get_index_port(benchmark)
    index_data['BeginDate'] = pd.to_datetime('')
    date_list = index_data['EndDate'].drop_duplicates().tolist()
    date_list.sort()
    for i in range(1, len(date_list)):
        index_data.loc[index_data['EndDate'] == date_list[i], 'BeginDate'] = date_list[i-1]
    index_data.dropna(inplace=True)
    index_data = index_data[index_data['BeginDate'] >= '2015']
    index_data = pd.merge(index_data, industry_data, on='InnerCode', how='inner')

    daily_data = QT_p.get_stock_daily(start, end, index_data['InnerCode'])
    
    data_all = pd.merge(daily_data, index_data, on='InnerCode', how='inner')
    data_all = data_all[(data_all['TradingDay'] > data_all['BeginDate']) &
                        (data_all['TradingDay'] <= data_all['EndDate'])]
    
    base_p_r = data_all.groupby(['TradingDay', 'Industry']).apply(brison_use)
    base_p_r.reset_index(inplace=True)
    del base_p_r['level_2']
    base_p_r = base_p_r[base_p_r['TradingDay'] >= start]
    return base_p_r


def fund_brison(fundcode, industry_data, start, end, report_use='quart'):
    if report_use == 'quart':
        database = 'MF_KeyStockPortfolio'
    elif report_use == 'year':
        database = 'MF_StockPortfolioDetail'
    else:
        print('incorrect report_use')
        return
    
    port_data = MF_key.get_fund_port(database, start, end, fundcode)
    port_data['EndDate'] = pd.to_datetime(end, format='%Y-%m-%d')
    date_list = port_data['BeginDate'].drop_duplicates().tolist()
    date_list.sort()
    for i in range(len(date_list)-1):
        port_data.loc[port_data['BeginDate']==date_list[i], 'EndDate'] = date_list[i+1]
    port_data = pd.merge(port_data, industry_data, on='InnerCode', how='inner')
    if len(port_data) == 0:
        return pd.DataFrame()

    daily_data = QT_p.get_stock_daily(start, end, port_data['InnerCode'])
    
    data_all = pd.merge(daily_data, port_data, on='InnerCode', how='inner')
    data_all = data_all[(data_all['TradingDay'] > data_all['BeginDate']) &
                        (data_all['TradingDay'] <= data_all['EndDate'])]
    
    fund_p_r = data_all.groupby(['TradingDay', 'Industry']).apply(brison_use)
    fund_p_r.reset_index(inplace=True)
    del fund_p_r['level_2']
    return fund_p_r


def summary_use(data):

    result = {'r_b': sum(data['w_b_x'] * data['r_b_x']),
              'r_p': sum(data['w_b_y'] * data['r_b_y']),
              'r_a': sum(data['w_b_y'] * data['r_b_x']),
              'r_s': sum(data['w_b_x'] * data['r_b_y'])}
    return pd.DataFrame([result])


def muti_fund_brison_summary(fund_list, industry_data, base_p_r, start, end):
    all_result = pd.DataFrame()
    for fund in fund_list:
        print(fund)
        fund_p_r = fund_brison(fund, industry_data, start, end)
        if len(fund_p_r) == 0:
            print('no_data')
            continue
        base_temp = base_p_r[base_p_r['TradingDay'].isin(fund_p_r['TradingDay'])]
        fund_p_r = pd.merge(base_temp, fund_p_r, on=['TradingDay', 'Industry'], how='outer')
        fund_p_r = fund_p_r.fillna(0)
        fund_p_r.sort_values('TradingDay', inplace=True)
        multi_brison_result = fund_p_r.groupby('TradingDay').apply(summary_use)
        multi_brison_result = (multi_brison_result+1).cumprod()
        multi_brison_result.reset_index(inplace=True)
        del multi_brison_result['level_1']
        multi_brison_result['ability_a'] = multi_brison_result['r_a'] - multi_brison_result['r_b']
        multi_brison_result['ability_s'] = multi_brison_result['r_p'] - multi_brison_result['r_a']
        multi_brison_result['InnerCode'] = fund
        all_result = all_result.append(multi_brison_result.tail(1))
    return all_result


def brison_all(period, fund_list):
    benchmark = '000300'
    start = (datetime.now()-timedelta(period*365)).strftime('%Y-%m-%d')
    end = datetime.now().strftime('%Y-%m-%d')

    industry_data = LC_exg.get_industry(DbUtil.get_conn('jydb'))
    industry_data.columns = ['InnerCode', 'Industry']

    base_p_r = base_brison(benchmark, industry_data, start, end)
    result = muti_fund_brison_summary(fund_list, industry_data, base_p_r, start, end)
    result = result[['InnerCode', 'TradingDay', 'ability_a', 'ability_s']]
    result.columns = ['InnerCode', 'EndDate', 'allocation_effect', 'selection_effect']
    code_data = fi.get_main_code()
    result = pd.merge(result, code_data[['InnerCode', 'MainCode']], on='InnerCode', how='inner')
    del result['InnerCode']
    result = pd.merge(result, code_data, on='MainCode', how='left')
    del result['MainCode'], result['SecuCode']
    result['period'] = period
    # result.to_csv('multi_brison_result.csv')
    return result
