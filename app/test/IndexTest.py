#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/19 3:21 下午
from app.resources.GoldPrice import GoldPrice
from app.resources.StockMarketIndex import StockMarketIndex

# sh000905 中证500
# print(StockMarketIndex.get_df_stock_market_index("sh000905"))

# sh000906 中证800
# print(StockMarketIndex.get_df_stock_market_index("sh000906"))

# sh000852 中证1000
# print(StockMarketIndex.get_df_stock_market_index("sh000852"))

# sh000001 上证指数
# print(StockMarketIndex.get_df_stock_market_index("sh000001"))

# sh000300 沪深300

# AU99.99 黄金指数
# print(GoldPrice.get_json_au9999_price())

# 中国股指
# print(StockMarketIndex.get_json_current_stock_market_index(['s_sh000001', 's_sz399001', 's_sz399006', 's_sh000300']))

# 美国股指
# print(StockMarketIndex.get_json_current_stock_market_index(['int_dji', 'int_nasdaq', 'int_sp500']))

# 亚太股指
# print(StockMarketIndex.get_json_current_stock_market_index(['int_hangseng', 'b_TWSE', 'int_nikkei', 'b_FSSTI', 'b_AS30','znb_NKY', 'b_NZSE50FG']))

# 欧洲股指
# print(StockMarketIndex.get_json_current_stock_market_index(['int_ftse', 'b_UKX', 'b_DAX', 'b_CAC', 'b_FTSEMIB']))

# 股票实时涨跌幅
print(StockMarketIndex.get_json_current_stock_price(['600809', '00700']))

# 股票昨收价格
print(StockMarketIndex.get_json_current_stock_close_price(['600809', '00700']))
