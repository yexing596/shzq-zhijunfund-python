import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.repository.fund_manager_information import *
from app.repository.manager_assetallocation import *
from app.repository.manager_funds import *
# from app.repository.fund_size import *
from app.repository.fund_assetallocation import *
from app.repository.qdii_assetallocation import *

from app.utils import *
from app.common.log import logger


def get_report_date_to_update(manager_code, main_table, table1, table2, fund_list):
    max_updatetime = get_manager_max_updatetime(table_name=main_table, manager_code=manager_code)
    # max_updatetime = pd.DataFrame()
    if not max_updatetime.empty:
        manager_max_updatetime = max_updatetime['update_time'].iloc[0]
    else:
        manager_max_updatetime = pd.to_datetime('1990-01-01')
    report_date1 = get_max_updatetime_for_manager(table_name=table1,
                                                  secucodes=fund_list, update_time=manager_max_updatetime)
    report_date2 = get_max_updatetime_for_manager(table_name=table2,
                                                  secucodes=fund_list, update_time=manager_max_updatetime)
    report_dates = [report_date1, report_date2]
    report_dates = [report_dates_ for report_dates_ in report_dates if report_dates_ == report_dates_]

    return report_dates


def sync_manager_assetallocation(request_id, type):
    all_managers = get_all_managers()

    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # 经理旗下基金代码、一级分类、到任离任时间
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)
        report_dates = get_report_date_to_update(manager_code, main_table='manager_assetallocation',
                                                 table1='fund_assetallocation', table2='fund_size', fund_list=fund_list)
        if len(report_dates) == 0:
            continue
        report_date = min(report_dates)
        manager_fund_size = get_manager_size(manager_code, report_date)  # 经理代码、姓名和旗下基金代码、规模、报告期
        if manager_fund_size.empty:
            continue
        # 经理旗下基金（包括QDII）代码、类型、市值、占比、报告期，季度末数据
        fund_assetallocation = get_fund_assetallocation_by_manager_and_date(manager_code, report_date)
        fund_assetallocation = fund_assetallocation.replace({None: np.nan})
        if fund_assetallocation.empty:
            continue
        # 经理代码、姓名和旗下基金代码、规模和基金下资产分类、各类型市值和占比，季度末数据
        manager_assetallocation = pd.merge(manager_fund_size, fund_assetallocation,
                                           on=['secucode', 'report_date'], how='outer')
        # 将基金一级分类为QDII的资产类别改为QDII
        manager_assetallocation = pd.merge(manager_assetallocation,
                    manager_funds[['secucode', 'first_class_type']].drop_duplicates(subset=['secucode'], keep='first'),
                    on='secucode', how='left')
        # manager_assetallocation.loc[manager_assetallocation['first_class_type']=='QDII', 'asset_type'] = 'QDII'
        # 将基金代码非基金主代码的基金市值设为0
        manager_assetallocation = manager_assetallocation.merge(main_secucodes, on='secucode', how='left')
        manager_assetallocation.loc[manager_assetallocation['secucode'] != manager_assetallocation['maincode'],
                                    'market_value'] = 0
        # manager_assetallocation = manager_assetallocation.groupby(['report_date', 'maincode', 'asset_type'])\
        #     [['size', 'ratio_asset', 'market_value']].sum().reset_index()
        # market_value = manager_assetallocation.groupby(['report_date', 'asset_type'])['market_value'].\
        #     sum().reset_index()

        # 每季度末，该基金经理管理资产总规模
        manager_size = manager_fund_size.groupby('report_date')['size'].sum().\
            reset_index().rename(columns={'size': 'manager_size'})
        # 计算各个基金的各个分类占季度末总资产规模的比例
        ratio_asset = pd.merge(manager_assetallocation, manager_size, on='report_date', how='left')
        ratio_asset['ratio_asset'] = ratio_asset['ratio_asset'] * ratio_asset['size']/ratio_asset['manager_size']
        ratio_asset['ratio_nv'] = ratio_asset['ratio_nv'] * ratio_asset['size'] / ratio_asset['manager_size']
        # 该经理每季度末，各个资产分类的总资产规模占比和市值
        df = ratio_asset.groupby(['report_date', 'asset_type'])[['ratio_asset', 'ratio_nv', 'market_value']].sum().reset_index()
        # df = pd.merge(ratio_asset, market_value, on=['report_date', 'asset_type'], how='left')
        # 加入各个资产分类每个季度末的变动率
        last_report_date = get_last_report_date(report_date)
        last_df = get_manager_last_assetallocation(manager_code, last_report_date)
        df = df.append(last_df)
        df = df.reset_index(level=0, drop=True)
        df = fill_manager_asset_ratio_changes(df, share_name='ratio_nv',
                                                                 share_change='ratio_change',
                                                                asset_name='asset_type')
        # df['ratio_change'] = df.groupby('asset_type')['ratio_asset'].apply(lambda x: x - x.shift(1))
        # df.loc[df['ratio_change'].isnull(), 'ratio_change'] = df['ratio_asset']
        df['manager_code'] = manager_code
        df['manager_name'] = manager_name
        df = df[df['report_date'] != last_report_date]
        df = df.reset_index(drop=True)
        DbHandleUtil.save('manager_assetallocation', df, 'zhijunfund', ext_sql="""
        delete from manager_assetallocation where manager_code = %s and report_date >= '%s'
        """ % (manager_code, report_date), del_data=False)

    return {'if_success': 'success'}


if __name__ == '__main__':
    sync_manager_assetallocation("request_id", "type")
