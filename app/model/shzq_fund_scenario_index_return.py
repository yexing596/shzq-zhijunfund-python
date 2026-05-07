#! usr/bin/env python3
# -*- coding:utf-8 -*-

import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *


# pd.set_option('display.max_columns', None)
# pd.set_option('display.max_rows', None)
# pd.set_option('display.width', None)
# pd.set_option('display.max_colwidth', 1000)


def shzq_fund_scenario_index_return():
    logger.info(f'shzq_fund_scenario_index_return ------------------------------------------------')

    query = """
    SELECT secucode SecuCode, start_date StartDate, end_date EndDate, scene_name SceneName, scene_type_code SceneTypeCode
    from zhijunfund.fund_scenarios_return
    where scene_type_code = 201 
    """
    secucode_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    secucode_data['StartDate'] = pd.to_datetime(secucode_data['StartDate'])
    secucode_data['EndDate'] = pd.to_datetime(secucode_data['EndDate'])

    query = """
    SELECT InnerCode, TradingDay, ChangePCT from QT_IndexQuote where InnerCode = 36
    """
    date_changepct_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    date_changepct_data['TradingDay'] = pd.to_datetime(date_changepct_data['TradingDay'])

    secucode_data.sort_values(by=['SecuCode', 'EndDate'], inplace=True)
    secucode_data.reset_index(drop=True, inplace=True)
    secucode_data.drop_duplicates(['SecuCode', 'StartDate', 'EndDate'], inplace=True)
    secucode_data.reset_index(drop=True, inplace=True)

    #获取每个secucode的最新日
    secucode_data.loc[:, 'latest_date'] = \
        secucode_data.groupby(['SecuCode'])['EndDate'].transform(lambda x: x.values[-1])
    secucode_data.loc[:, 'include_latest_date'] = 0
    secucode_data.loc[secucode_data.loc[:, 'EndDate'] == secucode_data.loc[:, 'latest_date'],
                      'include_latest_date'] = 1

    date_changepct_data.loc[:, 'TradingDay'] = date_changepct_data.loc[:, 'TradingDay'].astype(np.datetime64)
    date_changepct_data.loc[:, 'ChangePCT'] = date_changepct_data.loc[:, 'ChangePCT'].astype(np.float64)
    date_changepct_data.sort_values(by=['TradingDay'], inplace=True)
    date_changepct_data.reset_index(drop=True, inplace=True)
    date_changepct_data.loc[:, 'ChangePCT'] *= 0.01
    date_changepct_data.loc[:, '1+ChangePCT'] = 1 + date_changepct_data.loc[:, 'ChangePCT']

    min_date_in_date_changepct_data = date_changepct_data.loc[:, 'TradingDay'].values[0]

    # 连乘
    result_df = pd.DataFrame()
    gb_data = secucode_data.groupby(['SecuCode', 'StartDate', 'EndDate'])
    length_of_gb_data = len(gb_data)
    for index, pack_tuple in enumerate(gb_data):
        (temp_secucode, temp_start_date, temp_end_date), temp_gbdf = pack_tuple
        print(f"\r{index + 1} / {length_of_gb_data} -- secucode={temp_secucode} -- "
              f"from{temp_start_date}to{temp_end_date}", end=r'')
        if temp_gbdf.loc[:, 'StartDate'].values[0] >= min_date_in_date_changepct_data:
            if temp_gbdf.loc[:, 'include_latest_date'].values[0]:
                print(' -- include_latest_date')
                temp_date_range_df = date_changepct_data.loc[
                                     (date_changepct_data.loc[:, 'TradingDay'] >= temp_start_date) &
                                     (date_changepct_data.loc[:, 'TradingDay'] <= temp_end_date), :]
            else:
                temp_date_range_df = date_changepct_data.loc[
                                     (date_changepct_data.loc[:, 'TradingDay'] >= temp_start_date) &
                                     (date_changepct_data.loc[:, 'TradingDay'] < temp_end_date), :]
            temp_gbdf.loc[:, 'IndexIntervalReturn'] = np.prod(temp_date_range_df.loc[:, '1+ChangePCT']) - 1
        else:
            print(' -- StartDate小于最早日期，IndexIntervalReturn置空')
            temp_gbdf.loc[:, 'IndexIntervalReturn'] = np.nan
        result_df = pd.concat([result_df, temp_gbdf])

    result_df['IndexCode'] = '000012'
    result_df['IndexName'] = '国债指数'
    result_df = result_df.drop(columns=['latest_date', 'include_latest_date'])
    print(result_df)

    DbHandleUtil.save('SHZQ_FundScenarioIndexReturn', result_df, 'jywinnet', False, ext_sql=f"""
                                                                    DELETE from SHZQ_FundScenarioIndexReturn""")
    return 'success'


if __name__ == '__main__':
    shzq_fund_scenario_index_return()
