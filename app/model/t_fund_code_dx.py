#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def write_db(df):
    table_name = 't_fund_code_dx'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('zyyx')
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no data')


def t_fund_code_dx():
    logger.info(f't_fund_code_dx ------------------------------------------------')

    engine = DbUtil.get_engine('zyyx')

    df_new = pd.read_sql(f"""
    select DISTINCT prod_code from t_fund_info_dx
    union
    select DISTINCT cpdm prod_code from t_fund_nv_dx
    """, engine)

    df_old = pd.read_sql(f"""
    select DISTINCT prod_code from t_fund_code_dx
    """, engine)

    max_innercode = pd.read_sql(f"""
    select max(innercode) innercode from t_fund_code_dx
    """, engine)['innercode'][0]

    df_new = df_new[~df_new['prod_code'].isin(df_old['prod_code'])].reset_index(drop=True)

    innercode_mapping = {}

    innercode_counter = max_innercode + 1
    for prod_code in df_new['prod_code']:
        innercode_mapping[prod_code] = innercode_counter
        innercode_counter += 1

    df_new['innercode'] = df_new['prod_code'].map(innercode_mapping)

    try:
        write_db(df_new)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    t_fund_code_dx()
