import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.model.sync_manager_industryallocation import get_manager_report_date_to_update
from app.repository.fund_manager_information import *
from app.repository.manager_funds import *
from app.repository.fund_sectorallocation import *
from app.repository.manager_sectorallocation import *

from app.utils import *
from app.common.log import logger

def sync_manager_sectorallocation(request_id, type):
    all_managers = get_all_managers()
    port_types = [0, 1]
    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # secucode,accession_date,dimission_date,first_class_type
        manager_funds = manager_funds[manager_funds['first_class_type'] != 'QDII']  # 剔除一级分类为QDII的基金
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)
        for port_type in port_types:
            # 获取fund_sectorallocation，fund_size这两张表的(对应'manager_sectorallocation'最大更新时间的)最小report_date
            report_dates = get_manager_report_date_to_update(manager_code, main_table='manager_sectorallocation',
                                            table1='fund_sectorallocation', table2='fund_size', fund_list=fund_list,
                                            port_type=port_type)
            if len(report_dates) == 0:
                continue
            report_date = min(report_dates)
            # manager_fund_size中有manager_code,manager_name,size,secucode,report_date
            manager_fund_size = get_manager_size(manager_code, report_date)
            manager_fund_size = manager_fund_size[manager_fund_size['secucode'].isin(fund_list)]
            if manager_fund_size.empty:
                continue
            # fund_sectorallocation中有report_date,secucode,sector,ratio_nv,market_value
            fund_sectorallocation = get_fund_sectorallocation_by_manager_and_date(manager_code,
                                                                                  report_date, port_type)
            fund_sectorallocation = fund_sectorallocation.replace({None: np.nan})
            fund_sectorallocation = fund_sectorallocation[fund_sectorallocation['secucode'].isin(fund_list)]
            if fund_sectorallocation.empty:
                continue
            manager_sectorallocation = pd.merge(manager_fund_size, fund_sectorallocation,
                                        on=['secucode', 'report_date'], how='outer')  # 此处用outer合并，每只股票对应基金规模
            manager_sectorallocation = manager_sectorallocation.merge(main_secucodes, on='secucode', how='left')
            # 将非主基金的市场价值设为0
            manager_sectorallocation.loc[manager_sectorallocation['secucode'] != manager_sectorallocation['maincode'],
                                 'market_value'] = 0
            # manager_industryallocation = manager_industryallocation.groupby(['report_date', 'maincode',
            #             'standard', 'industry'])[['size', 'ratio_nv', 'market_value']].sum().reset_index()
            manager_size = manager_fund_size.groupby('report_date')['size'].sum(). \
                reset_index().rename(columns={'size': 'manager_size'})
            # 计算资产比例
            ratio_nv = pd.merge(manager_sectorallocation, manager_size, on='report_date', how='left')
            ratio_nv['ratio_nv'] = ratio_nv['ratio_nv'] * ratio_nv['size'] / ratio_nv['manager_size']
            # 该经理每季度末，各个资产分类的总资产规模占比和市值
            df = ratio_nv.groupby(['report_date', 'sector', 'port_type'])[['ratio_nv', 'market_value']].sum().reset_index()
            # df = pd.merge(ratio_asset, market_value, on=['report_date', 'asset_type'], how='left')
            # 加入各个资产分类每个季度末的变动率
            if not df.empty:
                if port_type == 0:
                    last_report_date = get_last_report_date(report_date)
                else:
                    last_report_date = get_last_semi_report_date(report_date)
                last_df = get_manager_last_sectorallocation(manager_code, last_report_date, port_type)
                df = df.append(last_df)
                df = df.reset_index(level=0, drop=True)
                df = fill_manager_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                    asset_name='sector', port_type=port_type)
                df['manager_code'] = manager_code
                df['manager_name'] = manager_name
                df = df[df['report_date'] != last_report_date]
                df = df.reset_index(drop=True)
                DbHandleUtil.save('manager_sectorallocation', df, 'zhijunfund', ext_sql="""
                                delete from manager_sectorallocation where manager_code = %s and report_date >= '%s'
                                and port_type = %s
                                """ % (manager_code, report_date, port_type), del_data=False)

    return {'if_success': 'success'}


