import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.model.sync_manager_assetallocation import get_report_date_to_update
from app.repository.fund_manager_information import *
from app.repository.manager_assetallocation import *
from app.repository.manager_bondrating import *
from app.repository.manager_funds import *
from app.repository.fund_size import *
from app.repository.fund_assetallocation import *
from app.repository.fund_bondrating import *

from app.utils import *
from app.common.log import logger

def sync_manager_bondrating(request_id, type):
    all_managers = get_all_managers()  # manager_code, manager_name

    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # secucode,accession_date,dimission_date,first_class_type
        manager_funds = manager_funds[manager_funds['first_class_type']!='QDII']  # 剔除QDII类型基金
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)  # 基金主代码
        # 获取最近updatetime对应的最小reportdate
        report_dates = get_report_date_to_update(manager_code, main_table='manager_bondrating',
                                                 table1='fund_bondrating', table2='fund_size', fund_list=fund_list)
        if len(report_dates) == 0:
            continue
        report_date = min(report_dates)
        # manager_code,manager_name,size,secucode,report_date
        manager_fund_size = get_manager_size(manager_code, report_date)
        manager_fund_size = manager_fund_size[manager_fund_size['secucode'].isin(fund_list)]
        if manager_fund_size.empty:
            continue
        # report_date,secucode,rating_type,bond_rating,ratio_nv,market_value
        fund_bondrating = get_fund_bondrating_by_manager_and_date(manager_code, report_date)
        fund_bondrating = fund_bondrating.replace({None: np.nan})
        if fund_bondrating.empty:
            continue
        # 合并manager_fund_size,bondrating,mainsecucode
        manager_bondrating = pd.merge(manager_fund_size, fund_bondrating,
                                           on=['secucode', 'report_date'], how='outer')

        manager_bondrating = manager_bondrating.merge(main_secucodes, on='secucode', how='left')

        manager_bondrating.loc[manager_bondrating['secucode'] != manager_bondrating['maincode'],
                                    'market_value'] = 0  # 使非主基金marketvalue为0
        # manager_bondrating = manager_bondrating.groupby(['report_date', 'maincode', 'rating_type', 'bond_rating']) \
        #     [['size', 'ratio_nv', 'market_value']].sum().reset_index()
        manager_size = manager_fund_size.groupby('report_date')['size'].sum(). \
            reset_index().rename(columns={'size': 'manager_size'})  # 计算当期基金经理总管理规模
        ratio_nv = pd.merge(manager_bondrating, manager_size, on='report_date', how='left')
        # 计算各个基金中的每个bond占基金经理总管理规模的比例
        ratio_nv['ratio_nv'] = ratio_nv['ratio_nv'] * ratio_nv['size'] / ratio_nv['manager_size']
        # 每期每个rating_type,每个bond_rating的ratio_nv,market_value
        df = ratio_nv.groupby(['report_date', 'rating_type', 'bond_rating'])[['ratio_nv', 'market_value']].sum().reset_index()
        # 计算比例变动
        last_report_date = get_last_semi_report_date(report_date)
        last_df = get_manager_last_bondrating(manager_code, last_report_date)
        df = df.append(last_df)
        df = df.reset_index(level=0, drop=True)
        df = fill_manager_bondrating_ratio_changes(df, share_name='ratio_nv',
                                              share_change='ratio_change',
                                              asset_name=['rating_type', 'bond_rating'])
        # df['ratio_change'] = df.groupby(['rating_type', 'bond_rating'])['ratio_nv'].apply(lambda x: x - x.shift(1))
        df['manager_code'] = manager_code
        df['manager_name'] = manager_name
        df = df[df['report_date'] != last_report_date]
        df = df.reset_index(drop=True)
        DbHandleUtil.save('manager_bondrating', df, 'zhijunfund', ext_sql="""
                delete from manager_bondrating where manager_code = %s and report_date >= '%s'
                """ % (manager_code, report_date), del_data=False)

    return {'if_success': 'sucess'}


def fill_manager_bondrating_ratio_changes(df, share_name, share_change, asset_name):
    df = df.sort_values(by=asset_name+['report_date'], ascending=[True, True, False])
    df['date_diff'] = df.groupby(asset_name)['report_date'].diff(periods=-1)
    df[share_change] = df.groupby(asset_name)[share_name].diff(periods=-1)
    df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change].isnull(), share_change] = df[share_name]
    df.drop(columns='date_diff', inplace=True)
    return df