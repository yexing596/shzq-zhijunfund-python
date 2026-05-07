import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.repository.fund_manager_information import *
from app.repository.manager_industryallocation import *
from app.repository.manager_funds import *
from app.repository.fund_assetallocation import *
from app.repository.fund_industryallocation import *

from app.utils import *
from app.common.log import logger

def get_manager_report_date_to_update(manager_code, main_table, table1, table2, fund_list, port_type):
    max_updatetime = get_manager_max_updatetime_by_port_type(table_name=main_table, manager_code=manager_code,
                                                             port_type=port_type)
    if not max_updatetime.empty:
        manager_max_updatetime = max_updatetime['update_time'].iloc[0]
    else:
        manager_max_updatetime = pd.to_datetime('1990-01-01')
    report_date1 = get_max_updatetime_for_manager_by_port_type(table_name=table1, secucodes=fund_list,
                                                  update_time=manager_max_updatetime, port_type=port_type)
    report_date2 = get_max_updatetime_for_manager(table_name=table2,
                                                  secucodes=fund_list, update_time=manager_max_updatetime)
    report_dates = [report_date1, report_date2]
    report_dates = [report_dates_ for report_dates_ in report_dates if report_dates_ == report_dates_]

    return report_dates


def sync_manager_industryallocation(request_id, type, history_date=None):
    all_managers = get_all_managers()
    port_types = [0, 1]
    for i in np.arange(len(all_managers)):
        manager_code = all_managers['manager_code'].iloc[i]
        manager_name = all_managers['manager_name'].iloc[i]
        logger.info(manager_name)
        manager_funds = get_manager_funds(manager_code)  # secucode,accession_date,dimission_date,first_class_type
        manager_funds = manager_funds[manager_funds['first_class_type'] != 'QDII基金']  # 剔除一级分类为QDII的基金
        if manager_funds.empty:
            continue
        fund_list = manager_funds['secucode'].tolist()
        main_secucodes = get_main_secucodes(fund_list)
        for port_type in port_types:
            report_dates = get_manager_report_date_to_update(manager_code, main_table='manager_industryallocation',
                                table1='fund_industryallocation', table2='fund_size', fund_list=fund_list,
                                port_type=port_type)
            if len(report_dates) == 0:
                continue
            report_date = min(report_dates)
            if history_date is not None:
                report_date = history_date
            else:
                return report_date
            # manager_fund_size中有manager_code,manager_name,size,secucode,report_date
            manager_fund_size = get_manager_size(manager_code, report_date)
            manager_fund_size = manager_fund_size[manager_fund_size['secucode'].isin(fund_list)]
            if manager_fund_size.empty:
                continue
            # fund_industryallocation中有report_date,secucode,standard,industry,ratio_nv,market_value
            fund_industryallocation = get_fund_industryallocation_by_manager_and_date(manager_code,
                                                                                      report_date, port_type)
            fund_industryallocation = fund_industryallocation.replace({None: np.nan})
            fund_industryallocation = fund_industryallocation[fund_industryallocation['secucode'].isin(fund_list)]
            if fund_industryallocation.empty:
                continue
            manager_industryallocation = pd.merge(manager_fund_size, fund_industryallocation,
                                        on=['secucode', 'report_date'], how='outer')  # 此处用outer合并，每只股票对应基金规模
            manager_industryallocation = manager_industryallocation.merge(main_secucodes, on='secucode', how='left')
            # 将非主基金的市场价值设为0
            manager_industryallocation.loc[manager_industryallocation['secucode'] != manager_industryallocation['maincode'],
                                 'market_value'] = 0
            # manager_industryallocation = manager_industryallocation.groupby(['report_date', 'maincode',
            #             'standard', 'industry'])[['size', 'ratio_nv', 'market_value']].sum().reset_index()
            manager_size = manager_fund_size.groupby('report_date')['size'].sum(). \
                reset_index().rename(columns={'size': 'manager_size'})
            # 计算资产比例
            ratio_nv = pd.merge(manager_industryallocation, manager_size, on='report_date', how='left')
            ratio_nv['ratio_nv'] = ratio_nv['ratio_nv'] * ratio_nv['size'] / ratio_nv['manager_size']
            # 该经理每季度末，各个资产分类的总资产规模占比和市值
            df = ratio_nv.groupby(['report_date', 'standard', 'industry', 'port_type'])\
                            [['ratio_nv', 'market_value']].sum().reset_index()

            if not df.empty:
                if port_type == 0:
                    last_report_date = get_last_report_date(report_date)
                else:
                    last_report_date = get_last_semi_report_date(report_date)
                last_df = get_manager_last_industryallocation(manager_code, last_report_date, port_type)
                df = df.append(last_df)
                df = df.reset_index(level=0, drop=True)
                df = df.groupby(['standard']).apply(lambda x: fill_manager_ratio_changes(x,
                            share_name='ratio_nv', share_change='ratio_change', asset_name='industry',
                            port_type=port_type))
                df['manager_code'] = manager_code
                df['manager_name'] = manager_name
                df = df[df['report_date'] != last_report_date]
                df = df.reset_index(drop=True)
                DbHandleUtil.save('manager_industryallocation', df, 'zhijunfund', ext_sql="""
                                delete from manager_industryallocation where manager_code = %s and report_date >= '%s'
                                and port_type = %s
                                """ % (manager_code, report_date, port_type), del_data=False)

    return {'if_success': 'success'}


def sync_manager_industryallocation_hist(request_id, type):
    history_date = pd.to_datetime('2025-06-30')
    sync_manager_industryallocation("request_id", "type", history_date)


if __name__ == '__main__':
    df = sync_manager_industryallocation_hist("request_id", "type")
    logger.info(df)