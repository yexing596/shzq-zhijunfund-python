import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.utils import *
from app.common.log import logger
import datetime
from app.repository.SHZQ_MarketScene import get_scenarios_by_type,get_fund_max_update_time
from app.repository.fund_type import get_second_class_fund_type_by_date
from app.repository.mf_return import get_funds_returns
from app.repository.index_daily_quote import get_index_log_rate_by_period



def sync_fund_scenarios_return():
    pd.options.display.max_columns = None
    # inde_code
    yesterday = (datetime.date.today() + datetime.timedelta(days=-1)).strftime("%Y-%m-%d")
    logger.info(yesterday)
    # bigsm
    bigsm_index_codes = {'000852': '中证1000', '000903': '中证100',  '000985': '中证全指'}
    bigsm_index_data = get_index_log_rate_by_period(list(bigsm_index_codes.keys()))

    # 价值成长
    cz_index_codes = {'399371': '国证价值', '399370': '国证成长', '000985': '中证全指'}
    cz_index_data = get_index_log_rate_by_period(list(cz_index_codes.keys()))
    # 牛熊市
    index_codes = {'000300': '沪深300', '000016': '上证50', '000905': '中证500', '000985': '中证全指',
                   'H11001': '中证全债指数',  'Y00050JJ': '中债-10年期国债指数'}
    index_data = get_index_log_rate_by_period(list(index_codes.keys()))

    # 债券类
    # bond_type_sec = ['封闭式债券基金', 'QDII债券基金', '主动投资债券基金', '指数投资债券基金', '债券分级子基金', '短期理财债券基金']
    bond_type_sec = ['1210', '1220', '1230', '1430', '1630']
    bond_secucodes = get_second_class_fund_type_by_date(bond_type_sec)
    bond_secucode_lis = bond_secucodes['secucode'].tolist()
    # 股票
    # stook_type_sec = ['其他基金','主动投资股票基金','指数投资股票基金', '股票分级子基金', '主动投资混合基金', '指数投资混合基金',
    #                   '保本型基金', 'QDII分级子基金', '其他QDII基金', 'FOF', '封闭式股票基金', '封闭式混合基金']
    stook_type_sec = ['1010', '1020', '1030', '1110', '1120', '1130', '1410', '1420', '1440', '1450', '1520', '1530', '1540',
                      '1610','1620', '1710']
    stook_secucodes = get_second_class_fund_type_by_date(stook_type_sec)
    stook_secucodes_lis = stook_secucodes['secucode'].tolist()

    #获取所有基金的mf_return
    stock_mf_return = get_funds_returns(stook_secucodes_lis, '2000-1-1', yesterday)
    bond_mf_return = get_funds_returns(bond_secucode_lis, '2000-1-1', yesterday)

    stock_time = get_fund_max_update_time()
    logger.info(stock_time)
    for x in stock_time:
        logger.info(x[0])
        if x[0] == 101:
            scene_type_code = 101
            index_code_return = index_codes
            mf_returns = stock_mf_return
            index_data_return = index_data
        elif x[0] == 102:
            scene_type_code = 102
            index_code_return = bigsm_index_codes
            mf_returns = stock_mf_return
            index_data_return = bigsm_index_data
        elif x[0] == 103:
            scene_type_code = 103
            index_code_return = cz_index_codes
            mf_returns = stock_mf_return
            index_data_return = cz_index_data
        elif x[0] == 201:
            scene_type_code = 201
            index_code_return = index_codes
            mf_returns = bond_mf_return
            index_data_return = index_data
        data_times_list = get_scenarios_by_type(scene_type_code, x[1]).values.tolist()
        logger.info(data_times_list)
        for dt in data_times_list:
            logger.info(dt)
            start_date = dt[1]
            end_date = dt[2]
            scene_name = dt[0]
            if start_date == pd.to_datetime('2008-11-07 00:00:00') and scene_type_code == 103:
                start_date = pd.to_datetime('2010-1-05 00:00:00')
                logger.info(start_date)
            datas = mf_returns[(mf_returns['TradingDay'] >= start_date) &
                                    (mf_returns['TradingDay'] <= end_date)]
            datas_gr = datas[datas[['SecuCode', 'TradingDay']].groupby('SecuCode')['TradingDay'].transform('min').eq(
                datas['TradingDay'])]
            datas_gr = datas_gr.drop(labels='log_return', axis=1)
            datas = datas.dropna(axis=0)
            datas_sum = datas[['SecuCode', 'log_return']].groupby('SecuCode').apply(lambda x:(np.exp(sum(x['log_return']))-1)).reset_index()
            datas_sum = datas_sum.rename(columns={0:'interval_return'})

            data = datas_gr.merge(datas_sum, on='SecuCode', how='left')
            data['end_date'] = end_date
            data['scene_name'] = scene_name
            data['scene_type_code'] = scene_type_code
            data = data.rename(columns={'TradingDay': 'start_date', 'SecuCode': 'secucode'})
            data = data.dropna(axis=0)
            DbHandleUtil.save('fund_scenarios_return', data, 'zhijunfund', ext_sql=None,
                              del_data=False)

            tims_dats = list(set(data['start_date'].tolist()))

            data['index_code'] = str(list(index_code_return.keys())).replace('[', '').replace(']', '').replace("'",
                                                                                                         "").replace(
                " ", "")
            data['index_code'] = data['index_code'].str.split(',')
            data = data.drop(labels='interval_return', axis=1)
            df = data.explode('index_code').reset_index()
            df = df.drop(labels='index', axis=1)
            index_name = pd.DataFrame({'index_code': list(index_code_return.keys()),
                                       'index_name':list(index_code_return.values())})
            df = df.merge(index_name, on='index_code', how='left')
            index_return_data = pd.DataFrame()
            for ind in tims_dats:
                df_index_re = index_data_return[(index_data_return['end_date'] >= ind) & (index_data_return['end_date'] <= end_date)]
                df_index_re = df_index_re.dropna(axis=0)
                df_index_retyr = df_index_re.groupby('index_code').apply(
                    lambda x: (np.exp(sum(x['index_log_return'])) - 1)).reset_index()
                df_index_re = df_index_retyr.rename(columns={0: 'index_interval_return'})
                df_index_re['start_date'] = ind
                index_return_data = index_return_data.append(df_index_re)
            df = df.merge(index_return_data, on=['start_date', 'index_code'], how='left')
            # if scene_type_code == 103:
            #     df.loc[(df['end_date'] == '2011-01-05 00:00:00') & (df['index_code'].isin(['399371', '399370'])),
            #            'start_date'] = '2010-01-05 00:00:00'

            logger.info(df)
            df1 = df.dropna(axis=0)
            DbHandleUtil.save('fund_scenarios_index_return', df1, 'zhijunfund', ext_sql=None,
                              del_data=False)


if __name__ == "__main__":
    sync_fund_scenarios_return()
