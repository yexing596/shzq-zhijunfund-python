import numpy as np
import pandas as pd
import datetime as dt
from app.model.basic_func import *
from app.model.sync_manager_assetallocation import get_report_date_to_update
from app.repository.fund_manager_information import *
from app.repository.manager_assetallocation import *
from app.repository.manager_keybond import get_manager_last_keybond
from app.repository.manager_funds import *
from app.repository.fund_assetallocation import *
from app.repository.fund_keybond import *

from app.utils import *
from app.common.log import logger


def count_manager_funds(manager_funds, date_list):
    df = list()
    manager_funds['dimission_date'] = manager_funds['dimission_date'].fillna(pd.to_datetime(dt.date.today()))
    for report_date in date_list:
        total_number = manager_funds[(manager_funds['accession_date'] <= report_date) &
                        (manager_funds['dimission_date'] >= report_date)]['maincode'].nunique()
        total_number = pd.DataFrame({'report_date': [report_date], 'total_number': [total_number]})
        df.append(total_number)
    df = pd.concat(df, ignore_index=True, sort=False)
    return df


def sync_manager_keybond(request_id, type):
    all_managers = get_all_managers()

    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # secucode,accession_date,dimission_date,first_class_type
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)  # 获取经理所管基金的maincode
        manager_funds = manager_funds.merge(main_secucodes, on='secucode', how='left')
        report_dates = get_report_date_to_update(manager_code, main_table='manager_keybond',
                                                 table1='fund_keybond', table2='fund_size', fund_list=fund_list)
        # 剔除nan的report_date
        if len(report_dates) == 0:
            continue
        report_date = min(report_dates)
        # manager_code,manager_name,size,secucode,report_date
        manager_fund_size = get_manager_size(manager_code, report_date)

        if manager_fund_size.empty:
            continue
        # report_date,secucode,bond_code,bond_abbr,volume,volume_change,changes,ratio_nv,market_value
        fund_keybond = get_fund_keybond_by_manager_and_date(manager_code, report_date)
        fund_keybond = fund_keybond.replace({None: np.nan})
        fund_info = fund_keybond[['report_date', 'bond_code', 'bond_abbr']]
        fund_info = fund_info.drop_duplicates(subset=['report_date', 'bond_code'], keep='first')  # 获取债券简称
        if fund_keybond.empty:
            continue
        manager_bonds = pd.merge(manager_fund_size, fund_keybond,
                                    on=['secucode', 'report_date'], how='outer')  # 此处用outer合并，每只债券对应基金规模

        manager_bonds = manager_bonds.merge(main_secucodes, on='secucode', how='left')  # 合并后增加maincode信息
        manager_bonds.loc[manager_bonds['secucode'] != manager_bonds['maincode'],
                                ['volume', 'volume_change', 'market_value']] = 0
        # maincode相同的基金持仓相同，计算只需包含1只；无需把ratio_nv变为0，因为之后ratio_nv要经过size调整，
        # 而maincode相同的基金规模是不同的。

        manager_size = manager_fund_size.groupby('report_date')['size'].sum().\
            reset_index().rename(columns={'size': 'manager_size'})  # 计算每个report_date经理的总规模
        manager_bonds = pd.merge(manager_bonds, manager_size, on='report_date', how='left')
        manager_bonds['ratio_nv'] = manager_bonds['ratio_nv'] * manager_bonds['size'] / manager_bonds['manager_size']
        # 对每只债券的ratio_nv根据基金占经理总规模的比重进行调整
        manager_bonds['fund_number'] = 1
        manager_bonds.loc[manager_bonds['volume']==0, 'fund_number'] = 0
        date_list = pd.to_datetime(manager_bonds['report_date'].unique().tolist())
        total_number = count_manager_funds(manager_funds, date_list)  # 获得每个report_date对应的maincode数量
        manager_bonds_sum = manager_bonds.groupby(['report_date', 'bond_code']) \
            [['volume', 'volume_change', 'ratio_nv', 'market_value', 'fund_number']].sum().reset_index()
        # 计算各个report_date下，债券在经理层面下的持仓合计

        manager_bonds_sum = manager_bonds_sum.sort_values(by=['report_date', 'market_value'], ascending=[True, False])
        manager_keybond = manager_bonds_sum.groupby('report_date').apply(
            lambda x: x.iloc[0:5]).reset_index(level=0, drop=True)
        # 获取基金经理在各个report_date下的前五大重仓债
        manager_keybond = manager_keybond.merge(fund_info, on=['report_date', 'bond_code'], how='left')
        # 合并债券的简称、行业信息
        manager_keybond = manager_keybond.merge(total_number, on='report_date', how='left')  # 合并date对应的maincode数量
        last_report_date = get_last_report_date(report_date)
        last_df = get_manager_last_keybond(manager_code, last_report_date)
        manager_keybond = manager_keybond.append(last_df)
        manager_keybond = manager_keybond.reset_index(level=0, drop=True)

        # 计算shares_change给changes赋值
        manager_keybond = fill_manager_shares_changes(manager_keybond, share_name='volume',
                                                       share_change='volume_change', asset_name='bond_code',
                                                       port_type=0)
        # manager_keybond.loc[manager_keybond['volume_change'] > 0, 'changes'] = '增持'
        # manager_keybond.loc[manager_keybond['volume_change'] == 0, 'changes'] = '不变'
        # manager_keybond.loc[manager_keybond['volume_change'] < 0, 'changes'] = '减持'
        # manager_keybond.loc[manager_keybond['volume_change'].isnull(), 'changes'] = '新进'

        manager_keybond['manager_code'] = manager_code
        manager_keybond['manager_name'] = manager_name
        manager_keybond = manager_keybond[manager_keybond['report_date'] != last_report_date]
        manager_keybond = manager_keybond.reset_index(drop=True)
        DbHandleUtil.save('manager_keybond', manager_keybond, 'zhijunfund', ext_sql="""
                delete from manager_keybond where manager_code = %s and report_date >= '%s'
                """ % (manager_code, report_date), del_data=False)