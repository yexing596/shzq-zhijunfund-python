#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/21 4:35 下午
import pandas as pd
from app.resources.GoldPrice import GoldPrice
from app.resources.StockMarketIndex import StockMarketIndex
from app.repository.index_daily_quote import get_index_last_price


def get_gold_price(request_id, type):
    return GoldPrice.get_json_au9999_price()


# def get_current_stock_market_index(request_id, type, index_codes):
#     '''
#     获取指数实时价格
#     ["s_sh000001", "s_sz399001", "s_sz399006", "s_sh000300"]
#     Parameters
#     ----------
#     request_id
#     type
#     index_codes
#
#     Returns
#     -------
#
#     '''
#     return StockMarketIndex.get_json_current_stock_market_index(index_codes)


def get_json_current_stock_price(request_id, type, index_codes):
    '''
    获取股票实时价格
    ["600519", "000568"]
    Parameters
    ----------
    request_id
    type
    index_codes

    Returns
    -------

    '''
    return []
    #return StockMarketIndex.get_json_current_stock_price(index_codes)


def get_current_stock_market_index(request_id, type):
    # index_list_map = {'s_sh000001': '000001', 's_sz399001': '399001', 's_sz399006': '399006', 's_sh000300': '000300',
    #                   'int_dji': '.DJI', 'int_nasdaq': '.IXIC', 'int_sp500': '.GSPC', 'int_hangseng': 'HSI',
    #                   'znb_NKY': '.N225', 'b_TWSE': '.TWII', 'znb_NZSE50FG': '.NZ50', 'znb_UKX': '.FTSE',
    #                   'znb_DAX': '.GDAXI', 'znb_CAC': '.FCHI', 'znb_FTSEMIB': 'FTSEMIB.MI'}
    # index_name_map = {'000001': '上证指数', '399001': '深证成指', '399006': '创业板指', '000300': '沪深300',
    #                   '.DJI': '道琼斯', '.IXIC': '纳斯达克', '.GSPC': '标普指数', 'HSI': '恒生指数',
    #                   '.N225': '日经225', '.TWII': '台湾加权指数', '.NZ50': '新西兰50指数', '.FTSE': '英国富时100',
    #                   '.GDAXI': '德国DAX30', '.FCHI': '法国CAC40', 'FTSEMIB.MI': '意大利富时MIB'}
    # index_codes = pd.Series(index_codes).map(index_list_map).tolist()
    index_codes = ['000001', '399001', '399006', '000688', 'H11001', 'H11006', 'H11008', '000832',
                   'NHAUP', 'NHNFI', 'NHSCR', 'NHCI']
    index_name_map = {'000001': '上证指数', '399001': '深证成指', '399006': '创业板指', '000688': '科创50',
                      'H11001': '中证全债', 'H11006': '中证国债', 'H11008': '中证企业债', '000832': '中证可转债',
                      'NHAUP': '南华黄金价格指数', 'NHNFI': '南华有色金属', 'NHSCR': '南华原油收益率指数', 'NHCI': '南华商品指数'}

    index_data = get_index_last_price(index_codes)
    time = index_data['end_date'].iloc[0].strftime('%Y-%m-%d')
    index_data['index_name'] = index_data.index_code.map(index_name_map)
    index_data = index_data[['index_name', 'close', 'growth', 'growth_rate']]
    index_data = index_data.values.tolist()
    result = {'index_data': index_data,
              'time': time}

    return result

if __name__ == '__main__':
    request_id = 111
    type = 222
    index_codes = ['AUCI', 'AGCI', '931337', '930886', '930775', 'H30069', 'H30226', '930952']
    df = get_current_stock_market_index(request_id, type)
    print(df)


