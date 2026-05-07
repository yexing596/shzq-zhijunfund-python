# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
1、对基金大类资产配置取同类均值
@author: Administrator
"""

import pandas as pd
import numpy as np
import datetime as dt
from dateutil.relativedelta import relativedelta
from app.repository.MF_AssetAllocation import get_assets_total_lfp
from app.repository.fund_type import get_first_type_lfp
from app.repository.MFE_FundTypeChangeNew import get_funds_with_type_by_date
from app.utils import *
from app.common.log import logger

# def get_fund_assetallocation_by_date(date):
#     try:
#         query = """
#         select secucode SecuCode, report_date EndDate, asset_type_code AssetTypeCode, ratio_asset Ratio
#         from fund_assetallocation
#         where report_date = '%s'
#         """ % (date)
#         data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         return data
#     finally:
#         pass


# def save_data():
#     today = pd.to_datetime(dt.date.today())
#     start = pd.to_datetime('2008-12-31')
#     date_list = list(pd.date_range(start,
#                                    today + relativedelta(months=-1) + pd.offsets.QuarterBegin(1), freq='Q'))
#     for j in np.arange(len(date_list)):
#         date = date_list[j]





def save_data(date):
    # 基金池
    fund_pool = get_funds_with_type_by_date(date)
    # fund_pool = fund_pool.query("ListedState==1")
    # fund_pool.drop_duplicates(inplace=True)
    # fund_pool.drop_duplicates(subset=['MainCode'], inplace=True)

    ss = get_assets_total_lfp(fund_pool.InnerCode, date)
    # 求同类均值
    ss = ss.merge(fund_pool[['InnerCode', 'fund_type']])
    ratio_sum = ss[['fund_type', 'AssetTypeCode', 'RatioInNV']].groupby(['fund_type', 'AssetTypeCode'])[
        'RatioInNV'].sum().reset_index()
    tt = ss.groupby('fund_type')['InnerCode'].apply(lambda x: len(x.drop_duplicates())).reset_index()
    tt = tt.rename(columns={'InnerCode': 'counts'})
    # tt = fund_pool[['InnerCode', 'fund_type']].groupby('fund_type').count().reset_index().rename(
    #     columns={'InnerCode': 'counts'})
    ratio_sum = ratio_sum.merge(tt, on='fund_type')
    ratio_sum['RatioInNV_mean'] = ratio_sum['RatioInNV'] / ratio_sum['counts']
    out = ratio_sum[['fund_type', 'AssetTypeCode', 'RatioInNV_mean']]
    out.columns = ['fund_type', 'AssetTypeCode', 'Ratio']
    out['EndDate'] = date
    DbHandleUtil.save('fund_asset_mean', out,
                          ext_sql="""delete from fund_asset_mean 
                                             where EndDate = '{}'
                                             """.format(date),
                      del_data=False)
    # out.to_csv('test.csv',encoding='gbk')
    return "Success"


def exec_save_data():
    year = range(2015, 2024)
    date = ['-03-31', '-06-30', '-09-30', '-12-31']
    date_lst = list()
    for i in year:
        for d in date:
            logger.info(str(i)+d)
            if str(i)+d <= '2023-06-30':
                date_lst.append(str(i)+d)
                save_data(str(i)+d)


if __name__ == '__main__':
    # exec_save_data()
    print("V")

