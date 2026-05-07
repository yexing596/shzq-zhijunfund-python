import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.model.sync_manager_assetallocation import get_report_date_to_update
from app.repository.fund_manager_information import *
from app.repository.manager_assetallocation import *
from app.repository.manager_bondtype import *
from app.repository.manager_funds import *
from app.repository.fund_size import *
from app.repository.fund_assetallocation import *
from app.repository.fund_bondtype import *

from app.utils import *
from app.common.log import logger

def sync_manager_bondtype(request_id, type):
    all_managers = get_all_managers()  # manager_code, manager_name

    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # secucode,accession_date,dimission_date,first_class_type
        manager_funds = manager_funds[manager_funds['first_class_type']!='QDII']
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)  # 基金主代码
        # 获取最近更新的最小report_date
        report_dates = get_report_date_to_update(manager_code, main_table='manager_bondtype',
                                                 table1='fund_bondtype', table2='fund_size', fund_list=fund_list)
        if len(report_dates) == 0:
            continue
        report_date = min(report_dates)
        # manager_code,manager_name,size,secucode,report_date
        manager_fund_size = get_manager_size(manager_code, report_date)
        manager_fund_size = manager_fund_size[manager_fund_size['secucode'].isin(fund_list)]
        if manager_fund_size.empty:
            continue
        #  report_date,secucode,bond_type,ratio_nv,market_value
        fund_bondtype = get_fund_bondtype_by_manager_and_date(manager_code, report_date)
        fund_bondtype = fund_bondtype.replace({None: np.nan})
        if fund_bondtype.empty:
            continue
        # 合并manager_fund_size,fund_bondtype,main_secucode
        manager_bondtype = pd.merge(manager_fund_size, fund_bondtype,
                                           on=['secucode', 'report_date'], how='outer')

        manager_bondtype = manager_bondtype.merge(main_secucodes, on='secucode', how='left')

        manager_bondtype.loc[manager_bondtype['secucode'] != manager_bondtype['maincode'],
                                    'market_value'] = 0  # 使非主基金market_value为0
        # manager_bondtype = manager_bondtype.groupby(['report_date', 'maincode', 'bond_type']) \
        #     [['size', 'ratio_nv', 'market_value']].sum().reset_index()
        manager_size = manager_fund_size.groupby('report_date')['size'].sum(). \
            reset_index().rename(columns={'size': 'manager_size'})  # 计算每期基金经理总管理规模
        ratio_nv = pd.merge(manager_bondtype, manager_size, on='report_date', how='left')
        # 计算债券占总管理规模的比例
        ratio_nv['ratio_nv'] = ratio_nv['ratio_nv'] * ratio_nv['size'] / ratio_nv['manager_size']
        # 每期每个bond_type的ratio_nv,market_value
        df = ratio_nv.groupby(['report_date', 'bond_type'])[['ratio_nv', 'market_value']].sum().reset_index()
        # df = pd.merge(ratio_asset, market_value, on=['report_date', 'asset_type'], how='left')
        # 计算比例变动
        last_report_date = get_last_report_date(report_date)
        last_df = get_manager_last_bondtype(manager_code, last_report_date)
        df = df.append(last_df)
        df = df.reset_index(level=0, drop=True)
        df = fill_manager_asset_ratio_changes(df, share_name='ratio_nv',
                                                share_change='ratio_change',
                                                asset_name='bond_type')
        # df['ratio_change'] = df.groupby('bond_type')['ratio_nv'].apply(lambda x: x - x.shift(1))
        df['manager_code'] = manager_code
        df['manager_name'] = manager_name
        df = df[df['report_date'] != last_report_date]
        df = df.reset_index(drop=True)
        DbHandleUtil.save('manager_bondtype', df, 'zhijunfund', ext_sql="""
                delete from manager_bondtype where manager_code = %s and report_date >= '%s'
                """ % (manager_code, report_date), del_data=False)

    return {'if_success': 'success'}