import numpy as np
import pandas as pd
import datetime as dt
from app.model.basic_func import *
from app.model.sync_manager_assetallocation import get_report_date_to_update
from app.repository.fund_manager_information import *
from app.repository.manager_assetallocation import *
from app.repository.manager_keystock import get_manager_last_keystock
from app.repository.manager_funds import *
from app.repository.fund_assetallocation import *
from app.repository.fund_keystock import *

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


def sync_manager_keystock(request_id, type):
    all_managers = get_all_managers()

    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)  # 获取经理所管基金的maincode
        manager_funds = manager_funds.merge(main_secucodes, on='secucode', how='left')
        report_dates = get_report_date_to_update(manager_code, main_table='manager_keystock',
                                                 table1='fund_keystock', table2='fund_size', fund_list=fund_list)
        # 剔除nan的report_date
        if len(report_dates) == 0:
            continue
        report_date = min(report_dates)
        # manager_fund_size中有manager_code,manager_name,size,secucode,report_date
        manager_fund_size = get_manager_size(manager_code, report_date)

        if manager_fund_size.empty:
            continue
        # fund_keystock中有report_date,secucode,stock_code,stock_abbr,shares,shares_change,changes,ratio_nv,market_value,industry
        fund_keystock = get_fund_keystock_by_manager_and_date(manager_code, report_date)
        fund_keystock = fund_keystock.replace({None: np.nan})
        fund_info = fund_keystock[['report_date', 'stock_code', 'stock_abbr', 'industry']]
        fund_info = fund_info.drop_duplicates(subset=['report_date', 'stock_code'], keep='first')  # 获取股票简称、行业
        if fund_keystock.empty:
            continue
        manager_stocks = pd.merge(manager_fund_size, fund_keystock,
                                    on=['secucode', 'report_date'], how='outer')  # 此处用outer合并，每只股票对应基金规模

        manager_stocks = manager_stocks.merge(main_secucodes, on='secucode', how='left')  # 合并后增加maincode信息
        manager_stocks.loc[manager_stocks['secucode'] != manager_stocks['maincode'],
                                ['shares', 'shares_change', 'market_value']] = 0
        # maincode相同的基金持仓相同，计算只需包含1只；无需把ratio_nv变为0，因为之后ratio_nv要经过size调整，
        # 而maincode相同的基金规模是不同的。

        manager_size = manager_fund_size.groupby('report_date')['size'].sum().\
            reset_index().rename(columns={'size': 'manager_size'})  # 计算每个report_date经理的总规模
        manager_stocks = pd.merge(manager_stocks, manager_size, on='report_date', how='left')
        manager_stocks['ratio_nv'] = manager_stocks['ratio_nv'] * manager_stocks['size'] / manager_stocks['manager_size']
        # 对每只股票的ratio_nv根据基金占经理总规模的比重进行调整
        manager_stocks['fund_number'] = 1
        manager_stocks.loc[manager_stocks['shares']==0, 'fund_number'] = 0
        date_list = pd.to_datetime(manager_stocks['report_date'].unique().tolist())
        total_number = count_manager_funds(manager_funds, date_list)  # 获得每个report_date对应的maincode数量
        manager_stocks_sum = manager_stocks.groupby(['report_date', 'stock_code']) \
            [['shares', 'ratio_nv', 'market_value', 'fund_number']].sum().reset_index()
        # 计算各个report_date下，股票在经理层面下的持仓合计

        manager_stocks_sum = manager_stocks_sum.sort_values(by=['report_date', 'market_value'], ascending=[True, False])
        manager_keystock = manager_stocks_sum.groupby('report_date').apply(
            lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
        # 获取基金经理在各个report_date下的前十大重仓股
        manager_keystock = manager_keystock.merge(fund_info, on=['report_date', 'stock_code'], how='left')
        # 合并股票的简称、行业信息
        manager_keystock = manager_keystock.merge(total_number, on='report_date', how='left')  # 合并date对应的maincode数量
        # 计算shares_change给changes赋值

        last_report_date = get_last_report_date(report_date)
        last_df = get_manager_last_keystock(manager_code, last_report_date)
        manager_keystock = manager_keystock.append(last_df)
        manager_keystock = manager_keystock.reset_index(level=0, drop=True)

        manager_keystock = fill_manager_shares_changes(manager_keystock, share_name='shares',
                                        share_change='shares_change', asset_name='stock_code', port_type=0)
        # manager_keystock.loc[manager_keystock['shares_change'] > 0, 'changes'] = '增持'
        # manager_keystock.loc[manager_keystock['shares_change'] == 0, 'changes'] = '不变'
        # manager_keystock.loc[manager_keystock['shares_change'] < 0, 'changes'] = '减持'
        # manager_keystock.loc[manager_keystock['shares_change'].isnull(), 'changes'] = '新进'

        manager_keystock['manager_code'] = manager_code
        manager_keystock['manager_name'] = manager_name
        manager_keystock = manager_keystock[manager_keystock['report_date'] != last_report_date]
        manager_keystock = manager_keystock.reset_index(drop=True)
        DbHandleUtil.save('manager_keystock', manager_keystock, 'zhijunfund', ext_sql="""
                delete from manager_keystock where manager_code = %s and report_date >= '%s'
                """ % (manager_code, report_date), del_data=False)