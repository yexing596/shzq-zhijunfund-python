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
    table_name = 'pf_strategy_type_change'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('priv_fund')
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no data')


def map_type(row):
    if row['type'] == '主观多头':
        return pd.Series({
            'asset_type_code': 10,
            'asset_type_code_name': '权益类',
            'type_code_level1': 1010,
            'type_code_level1_name': '股票多头',
            'type_code_level2': 101010,
            'type_code_level2_name': '主观选股'
        })
    elif row['type'] == '量化多头':
        return pd.Series({
            'asset_type_code': 10,
            'asset_type_code_name': '权益类',
            'type_code_level1': 1010,
            'type_code_level1_name': '股票多头',
            'type_code_level2': 101011,
            'type_code_level2_name': '量化选股'
        })
    elif row['type'] == '定向增发':
        return pd.Series({
            'asset_type_code': 10,
            'asset_type_code_name': '权益类',
            'type_code_level1': 1010,
            'type_code_level1_name': '股票多头',
            'type_code_level2': 101012,
            'type_code_level2_name': '事件驱动'
        })
    elif row['type'] == '多空策略':
        return pd.Series({
            'asset_type_code': 10,
            'asset_type_code_name': '权益类',
            'type_code_level1': 1011,
            'type_code_level1_name': '股票多空',
            'type_code_level2': 101110,
            'type_code_level2_name': '股票多空'
        })
    elif row['type'] == '股票市场中性':
        return pd.Series({
            'asset_type_code': 10,
            'asset_type_code_name': '权益类',
            'type_code_level1': 1012,
            'type_code_level1_name': '股票市场中性',
            'type_code_level2': 101210,
            'type_code_level2_name': '股票市场中性'
        })
    elif row['type'] in (['主观CTA', '量化CTA']):
        return pd.Series({
            'asset_type_code': 11,
            'asset_type_code_name': '期货和衍生品类',
            'type_code_level1': 1110,
            'type_code_level1_name': '裸头寸衍生品',
            'type_code_level2': 111010,
            'type_code_level2_name': '管理期货'
        })
    elif row['type'] == '套利策略':
        return pd.Series({
            'asset_type_code': 11,
            'asset_type_code_name': '期货和衍生品类',
            'type_code_level1': 1111,
            'type_code_level1_name': '套利策略',
            'type_code_level2': None,
            'type_code_level2_name': None
        })
    elif row['type'] == '债券策略':
        return pd.Series({
            'asset_type_code': 12,
            'asset_type_code_name': '固定收益类',
            'type_code_level1': None,
            'type_code_level1_name': None,
            'type_code_level2': None,
            'type_code_level2_name': None
        })
    elif row['type'] == '宏观策略':
        return pd.Series({
            'asset_type_code': 13,
            'asset_type_code_name': '混合类',
            'type_code_level1': 1310,
            'type_code_level1_name': '宏观策略',
            'type_code_level2': 131010,
            'type_code_level2_name': '宏观策略'
        })
    elif row['type'] == '多策略':
        return pd.Series({
            'asset_type_code': 13,
            'asset_type_code_name': '混合类',
            'type_code_level1': 1311,
            'type_code_level1_name': '多策略',
            'type_code_level2': 131110,
            'type_code_level2_name': '多策略'
        })
    elif row['type'] in (['FOF', 'TOF', 'MOM']):
        return pd.Series({
            'asset_type_code': 14,
            'asset_type_code_name': '私募证券投资母基金',
            'type_code_level1': 1410,
            'type_code_level1_name': '组合基金',
            'type_code_level2': 141010,
            'type_code_level2_name': '组合基金'
        })
    elif row['type'] == '固定收益及现金类':
        return pd.Series({
            'asset_type_code': 16,
            'asset_type_code_name': '现金管理类',
            'type_code_level1': 1610,
            'type_code_level1_name': '现金管理策略',
            'type_code_level2': 161010,
            'type_code_level2_name': '现金管理策略'
        })
    elif row['type'] == '其他':
        return pd.Series({
            'asset_type_code': 15,
            'asset_type_code_name': '其他策略',
            'type_code_level1': 1510,
            'type_code_level1_name': '其他策略',
            'type_code_level2': 151010,
            'type_code_level2_name': '其他策略'
        })
    else:
        return pd.Series({
            'asset_type_code': None,
            'asset_type_code_name': None,
            'type_code_level1': None,
            'type_code_level1_name': None,
            'type_code_level2': None,
            'type_code_level2_name': None
        })


def pf_strategy_type_change():
    logger.info(f'pf_strategy_type_change_dx ------------------------------------------------')

    engine = DbUtil.get_engine('zyyx')
    df = pd.read_sql("""
    select a.* from
    (SELECT DISTINCT
    b.innercode,
    DATE_FORMAT( a.effectdate, '%%Y-%%m-%%d' ) start_date,
    CASE
        WHEN ( a.enddate IS NULL OR a.enddate = '99991231' ) THEN
        NULL ELSE DATE_FORMAT( a.enddate, '%%Y-%%m-%%d' ) 
    END AS end_date,
    a.ivsm_polcy type,
    CASE
        WHEN ( a.enddate IS NULL OR a.enddate = '99991231' ) THEN
        1 ELSE 0 
    END AS if_effected 
    FROM
    zyyx.t_fund_info_dx a
    JOIN zyyx.t_fund_code_dx b ON a.prod_code = b.prod_code 
    WHERE
    a.ivsm_polcy IS NOT NULL) a
	where a.innercode not in (select distinct innercode from priv_fund.pf_strategy_type_change)
	""", engine)

    if not df.empty:
        # 应用函数并合并结果
        df = df.join(df.apply(map_type, axis=1))
        df = df.drop('type', axis=1).reset_index(drop=True)
        logger.info(df)

        try:
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    pf_strategy_type_change()
