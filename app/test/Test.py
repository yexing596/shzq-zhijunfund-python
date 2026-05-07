from datetime import datetime

import pandas as pd

import app
# print(getattr(app.model, 'scheduled_var'))


# 防止弹出警告
from app.model import real_time_valuation
from app.repository import MF_AssetAllocation
from app.resources.RealTimeValuationResource import RealTimeValuationResource
from app.resources.StockMarketIndex import StockMarketIndex
from app.utils import DbHandleUtil, DbUtil
from app.resources import StockMinData
from app.utils.RedisUtil import RedisUtil

'''
csv_data = pd.read_csv("test.csv", low_memory=False)
csv_df_ = pd.DataFrame(csv_data)600
DbHandleUtil.save('fund_rating_indicators_rank', csv_df_)
print(111)
'''

#print(len(MF_AssetAllocation.get_asset_data('2015-01-01', DbUtil.get_conn('jydb'))))

# print(StockMinData.get_df_stock_min_price('00700'))

'''
start = datetime.now()
# print(StockMinData.get_stock_min_price_async(['00700', '600103', '600519','600519','600519','600519','600519','600519','600519','600519','600519','600519']))
codes = ['00700', '600103', '600519','600519','600519','600519','600519','600519','600519','600519','600519','600519']
for index, item in enumerate(codes):
    print(StockMinData.get_df_stock_min_price(item))
#print(StockMinData.get_df_stock_min_price('00700'))
end = datetime.now()
print((end - start).seconds)
print(StockMarketIndex.get_json_current_stock_price(codes))
'''
# print(real_time_valuation.real_time_value('request_id', 'type', '38118'))
# print(RealTimeValuationResource.get_holding_tracking_data2_by_innercode_cache('38118'))

print(real_time_valuation.get_last_NV_cache('request_id', 'type', '202011041035', '12208'))
print(real_time_valuation.get_last_NV('request_id', 'type', '12208'))