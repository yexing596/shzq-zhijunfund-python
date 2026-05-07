from __future__ import division
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from app.repository import MF_FundNetValueRe as MF_fr
from app.repository import MF_FundManagerNew as MF_fm
from app.repository import MF_ListStatus as MF_ls
from app.utils import *


def manager_test(fund_info_data):
    """
    剔除管理年限过少和基金经理以及被管理年限过少的基金
    """
    listed_data = MF_ls.get_list_status(fund_info_data['InnerCode'])
    fund_info_data = pd.merge(fund_info_data, listed_data, on='InnerCode', how='left')
    fund_info_data.reset_index(drop=True, inplace=True)
    fund_info_data.loc[fund_info_data['ChangeDate'] > fund_info_data['BeginDate'],
                       'BeginDate'] = fund_info_data['ChangeDate']

    del fund_info_data['ChangeDate']
    return fund_info_data


def get_nv_data(data):
    data_all = pd.DataFrame()
    for i in range(len(data)):
        daily_nv = MF_fr.get_daily_index_use_syl(data.iloc[i, 0], (data.iloc[i, 3] - timedelta(10)).strftime('%Y-%m-%d'),
                                           data.iloc[i, 4].strftime('%Y-%m-%d'))
        #added day_count and if clause to filter out funds that don't have daily UnitNV disclosure. syl
        if daily_nv.empty:
            continue
        day_count = (daily_nv['TradingDay'].max() - daily_nv['TradingDay'].min()).days
        if daily_nv.shape[0] < day_count/5:
            pass
        else:
            daily_nv.sort_values('TradingDay', inplace=True)
            daily_nv['NV'].fillna(method='ffill', inplace=True)
            daily_nv.reset_index(drop=True, inplace=True)
            daily_nv['r'] = (daily_nv['r'] - daily_nv['rf'])
            daily_nv = daily_nv[daily_nv['TradingDay'] >= data.iloc[i, 3]]
            data_all = data_all.append(daily_nv)
    return data_all


def cal_index_day(dataday):
    index = np.dot((dataday['NV'] / dataday['NV'].sum()), dataday['r'])
    return float(index)


def cal_manager_index(fund_info_data):
    """
    计算基金经理指数

    Parameters
    ----------
    fund_info_data : daaframe
        DESCRIPTION.基金以及基金经理池

    Returns
    -------
    manager_index : dataframe
        DESCRIPTION.基金经理指数数据

    """

    def cal_myuse(data):
        data_use = get_nv_data(data)
        data_use.dropna(how='any', inplace=True)
        if len(data_use) == 0:
            print('no')
            return
        result = data_use.groupby('TradingDay').apply(cal_index_day)
        result = pd.DataFrame(result, columns=['manager_index_r'])
        result['size'] = data_use.groupby('TradingDay').apply(lambda x: x['NV'].sum())
        result.reset_index(inplace=True)
        print('ok')
        return result

    manager_index = fund_info_data.groupby('PersonalCode').apply(cal_myuse)
    manager_index['PersonalCode'] = manager_index.index
    manager_index['PersonalCode'] = manager_index['PersonalCode'].apply(lambda x: x[0])
    manager_index.reset_index(drop=True, inplace=True)
    temp = fund_info_data[['Name', 'PersonalCode']].drop_duplicates()
    manager_index = pd.merge(manager_index, temp, on='PersonalCode', how='inner')
    # manager_index.to_csv('manager_r.csv', index=False)
    return manager_index


def manager_error_index():
    # 数据加载区间
    sdate = '2015-01-01'
    edate = datetime.now().strftime('%Y-%m-%d')
    #edate = '2020-06-10'

    fund_info_data = MF_fm.get_index_fund(sdate, edate)
    fund_info_data = manager_test(fund_info_data)
    manager_index = cal_manager_index(fund_info_data)
    manager_index['if_fill'] = 0
    manager_index['manager_type'] = 6

    # DbHandleUtil.save('fund_manager_index_test', manager_index)
    return manager_index

if __name__ == '__main__':
    pass