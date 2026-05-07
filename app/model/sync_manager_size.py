import pandas as pd
import numpy as np
from app.repository.manager_size import *
from app.repository.manager_funds import get_manager_funds_by_manager_code
from app.utils import *
from app.common.log import logger
import time
import datetime
from pandas.tseries.offsets import QuarterEnd
from app.common.log import logger


def sync_manager_size(request_id, type):
    # manager_code,manager_name,report_date,size,size_change,new_size,cleanup_size,update_time
    df_manager_size = get_manager_size()
    if df_manager_size.empty:#整表导入
        # manager_code,manager_name,fund_code,accession_date,dimission_date,report_date,size
        df_manager_fund = get_manager_funds()
        df_manager_fund.sort_values(by=['manager_code', 'report_date'], ascending=['False', 'False'], inplace=True)
        #report_date重设
        report_date = df_manager_fund['report_date'].values
        # 将report_date数据转为季度末数据
        report_date_converted = [QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in report_date]
        df_manager_fund['report_date'] = report_date_converted
        df_copy1 = df_manager_fund
        #calculating the total_size by quarters
        df_copy1['total_size'] = df_copy1.groupby(by=['manager_code', 'report_date'])['size'].transform('sum')
        df_copy1 = df_copy1.drop_duplicates(subset=['manager_code', 'report_date', 'total_size'], keep='first')
        #df_manager_reportdate=df_manager_fund[['manager_code', 'report_date']].drop_duplicates()
        #calculating the date_diff and size_change
        df_copy1['date_diff'] = df_copy1.groupby(['manager_code'])['report_date'].diff(periods=1)
        df_copy1['size_change'] = df_copy1.groupby(['manager_code'])['total_size'].diff(periods=1)
        df_copy1.loc[df_copy1['date_diff'] > '93 days', 'size_change'] = np.nan  # 大于一个季度的，设为nan
        df_copy1 = df_copy1.drop(columns=['manager_name', 'fund_code', 'accession_date', 'dimission_date', 'date_diff', 'size'])
        #accession_date重设,new_size 计算
        df_copy2 = df_manager_fund[['manager_code', 'fund_code', 'report_date', 'accession_date', 'size']]
        accession_date = df_copy2['accession_date'].values
        accession_rforward = tuple([QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in accession_date])
        df_copy2.loc[:, 'accession_rforward'] = accession_rforward
        df_copy2 = df_copy2.drop_duplicates(subset=['manager_code', 'fund_code', 'accession_rforward'], keep='first')
        df_copy2['new_size'] = df_copy2.groupby(by=['manager_code', 'accession_rforward'])['size'].transform('sum')
        df_copy2 = df_copy2.drop(columns=['size', 'accession_rforward'])
        # dimission_date重设,new_size 计算
        df_copy3 = df_manager_fund[['manager_code', 'fund_code', 'dimission_date', 'report_date', 'size']]
        df_copy3.dropna(subset=['dimission_date'], inplace=True, axis=0)
        dimission_date = df_copy3['dimission_date'].values
        dimission_rforward = tuple([QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in dimission_date])
        df_copy3.loc[:, 'dimission_rforward'] = dimission_rforward
        df_copy3 = df_copy3.drop_duplicates(subset=['manager_code', 'fund_code', 'dimission_rforward'], keep='last')
        df_copy3['cleanup_size'] = df_copy3.groupby(by=['manager_code', 'dimission_rforward'])['size'].transform('sum')
        df_copy3 = df_copy3.drop(columns=['size', 'dimission_rforward'])
        # df_copy3.rename(columns={'dimiession_rforward': 'report_date'}, inplace=True)
        ##merge
        df_merged_1 = pd.merge(df_manager_fund, df_copy1, on=['manager_code', 'report_date', 'total_size'], how='left')
        df_merged_2 = pd.merge(df_merged_1, df_copy2, on=['manager_code', 'fund_code', 'report_date', 'accession_date'], how='left')
        df_merged_3 = pd.merge(df_merged_2, df_copy3, on=['manager_code', 'fund_code', 'report_date', 'dimission_date'], how='left')
        df_merged_3 = df_merged_3.drop(columns=['size', 'accession_date', 'dimission_date'])
        df_merged_3 = df_merged_3.rename(columns={'total_size': 'size'})
        df_merged_3 = df_merged_3.drop_duplicates(subset=['manager_code', 'report_date'], keep='first')
        df_merged_3 = df_merged_3[['manager_code', 'manager_name', 'report_date', 'size', 'size_change', 'new_size',
                                   'cleanup_size']]
        DbHandleUtil.save('manager_size', df_merged_3, 'zhijunfund', ext_sql="""delete from manager_size""", del_data=True)
        return {'if_success': 'sucess'}
    else:##########################更新
        df_update = latest_manager_size()
        if not df_update.empty:
            array_update = df_update.values
            array_update = array_update.reshape((-1, array_update.shape[0]))
            for manager_code in array_update[0, :]:
                # 去表里取manager_code相关信息
                df_update_manager = get_manager_funds_by_manager_code(manager_code)
                df_update_manager.sort_values(by=['manager_code', 'report_date'], ascending=['False', 'False'], inplace=True)
                # report_date重设
                report_date = df_update_manager['report_date'].values
                report_date_converted = [QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in
                                         report_date]
                df_update_manager['report_date'] = report_date_converted
    #############重复整表更新方法
                df_copy1 = df_update_manager
                # calculating the total_size by quarters
                df_copy1['total_size'] = df_copy1.groupby(by=['manager_code', 'report_date'])['size'].transform('sum')
                df_copy1 = df_copy1.drop_duplicates(subset=['manager_code', 'report_date', 'total_size'], keep='first')
                # df_manager_reportdate=df_manager_fund[['manager_code', 'report_date']].drop_duplicates()
                # calculating the date_diff and size_change
                df_copy1['date_diff'] = df_copy1.groupby(['manager_code'])['report_date'].diff(periods=1)
                df_copy1['size_change'] = df_copy1.groupby(['manager_code'])['total_size'].diff(periods=1)
                df_copy1.loc[df_copy1['date_diff'] > '93 days', 'size_change'] = np.nan
                df_copy1 = df_copy1.drop(
                    columns=['manager_name', 'fund_code', 'accession_date', 'dimission_date', 'date_diff', 'size'])
                # accession_date重设,new_size 计算
                df_copy2 = df_update_manager[['manager_code', 'fund_code', 'report_date', 'accession_date', 'size']]
                accession_date = df_copy2['accession_date'].values
                accession_rforward = tuple(
                    [QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in accession_date])
                df_copy2.loc[:, 'accession_rforward'] = accession_rforward
                df_copy2 = df_copy2.drop_duplicates(subset=['manager_code', 'fund_code', 'accession_rforward'],
                                                    keep='first')
                df_copy2['new_size'] = df_copy2.groupby(by=['manager_code', 'accession_rforward'])['size'].transform('sum')
                df_copy2 = df_copy2.drop(columns=['size', 'accession_rforward'])
                # dimission_date重设,new_size 计算
                df_copy3 = df_update_manager[['manager_code', 'fund_code', 'dimission_date', 'report_date', 'size']]
                df_copy3.dropna(subset=['dimission_date'], inplace=True, axis=0)
                dimission_date = df_copy3['dimission_date'].values
                dimission_rforward = tuple(
                    [QuarterEnd(n=1, normalize=False, startingMonth=None).rollforward(x) for x in dimission_date])
                df_copy3.loc[:, 'dimission_rforward'] = dimission_rforward
                df_copy3 = df_copy3.drop_duplicates(subset=['manager_code', 'fund_code', 'dimission_rforward'], keep='last')
                df_copy3['cleanup_size'] = df_copy3.groupby(by=['manager_code', 'dimission_rforward'])['size'].transform(
                    'sum')
                df_copy3 = df_copy3.drop(columns=['size', 'dimission_rforward'])
                # df_copy3.rename(columns={'dimiession_rforward': 'report_date'}, inplace=True)
                ##merge
                df_merged_1 = pd.merge(df_update_manager, df_copy1, on=['manager_code', 'report_date', 'total_size'],
                                       how='left')
                df_merged_2 = pd.merge(df_merged_1, df_copy2,
                                       on=['manager_code', 'fund_code', 'report_date', 'accession_date'], how='left')
                df_merged_3 = pd.merge(df_merged_2, df_copy3,
                                       on=['manager_code', 'fund_code', 'report_date', 'dimission_date'], how='left')
                df_merged_3 = df_merged_3.drop(columns=['size', 'accession_date', 'dimission_date'])
                df_merged_3 = df_merged_3.rename(columns={'total_size': 'size'})
                df_merged_3 = df_merged_3.drop_duplicates(subset=['manager_code', 'report_date'], keep='first')
                df_merged_3 = df_merged_3[['manager_code', 'manager_name', 'report_date', 'size', 'size_change', 'new_size',
                                           'cleanup_size']]
                DbHandleUtil.save('manager_size', df_merged_3, 'zhijunfund',
                ext_sql="""delete from manager_size where manager_code = {manager_code}""".format(manager_code=manager_code),
                                  del_data=False)
                logger.info(manager_code)
            return {'if_success': 'sucess'}
        else:
            return {'if_success': '0 new data'}


if __name__ == '__main__':
    print('V')


