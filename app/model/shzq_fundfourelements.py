#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


def write_db(df_new, df_change, df_change_innercode):
    table_name = 'SHZQ_FundFourElements'
    n_new = len(df_new)
    n_change = len(df_change)
    logger.info(f'df_new_db: {n_new}')
    logger.info(f'df_change_db: {n_change}')
    if n_new > 0:
        # 插入新数据
        engine = DbUtil.get_engine('jywinnet')
        df_new.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')

    elif n_change > 0:
        # 更新旧数据有效字段为0
        engine = DbUtil.get_engine('jywinnet')
        sql_update = f'''update {table_name} set IfEffected = 0 where InnerCode in {tuple(df_change_innercode)}'''
        with engine.connect() as conn:
            conn.execute(sql_update)
        logger.info(f'old_data change done: {n_change}')

        # 插入新数据
        df_change.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'change_data write done')

    else:
        logger.info(f'no new/change_data')


def fundfourelements():
    logger.info(f'fundfourelements ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = """SELECT DISTINCT
    a.InnerCode,
    STR_TO_DATE(DATE_FORMAT(DATE_SUB(NOW(),INTERVAL 1 day),'%%Y-%%m-%%d'),'%%Y-%%m-%%d') as EndDate,
    CASE
    WHEN a.SecondCategoryName LIKE '%%货币%%' THEN
        '货币型'
    WHEN a.SecondCategoryName LIKE '%%股票%%' THEN
        '股票型'
    WHEN a.SecondCategoryName LIKE '%%混合%%' THEN
        '混合型'
    WHEN a.SecondCategoryName LIKE '%%债券%%' THEN
        '债券型'
    WHEN a.SecondCategoryName LIKE '%%商品%%' THEN
        '商品型'
    WHEN a.SecondCategoryName LIKE '%%其他%%' THEN
        '其他基金'
    WHEN a.SecondCategoryName LIKE '%%FOF%%' THEN
        'FOF'
    WHEN a.SecondCategoryName LIKE '%%REITs%%' THEN
        'REITs'
    WHEN a.SecondCategoryName LIKE '%%同业存单%%' THEN
        '同业存单'
    ELSE
        NULL
    END AS InvestType,
     CASE
    WHEN b.TypeCode = 53 THEN
        b.DataValue
    WHEN c.TypeCode = 51
    AND b.TypeCode IS NULL
    AND c.DataCode = 30 THEN
        c.DataValue
    WHEN c.TypeCode = 51
    AND b.TypeCode IS NULL
    AND c.DataCode = 90 THEN
        c.DataValue / 3
    WHEN c.TypeCode = 51
    AND b.TypeCode IS NULL
    AND c.DataCode = 365 THEN
        c.DataValue / 12
    ELSE
        '不限'
    END AS InvestTerm,
     '浮动盈亏' AS InvestReturn
    FROM
        SHZQ_FundRiskLevelLatest a
    LEFT JOIN jydb.MF_FundArchivesAttach b ON a.InnerCode = b.InnerCode
    AND b.TypeCode IN (53)
    AND (
        b.EndDate IS NULL
        OR b.EndDate > DATE_SUB(NOW(),INTERVAL 1 day)
    )
    LEFT JOIN jydb.MF_FundArchivesAttach c ON a.InnerCode = c.InnerCode
    AND c.TypeCode IN (51)
    AND (
        c.EndDate IS NULL
        OR c.EndDate > DATE_SUB(NOW(),INTERVAL 1 day))
    """
    df = pd.read_sql(sql, engine)
    df_old = pd.read_sql("""select InnerCode,InvestType,InvestTerm from SHZQ_FundFourElements where IfEffected = 1""", engine)
    df_new = df[~df["InnerCode"].isin(df_old["InnerCode"])]
    df_change = df[df["InnerCode"].isin(df_old["InnerCode"])].merge(df_old, on='InnerCode', suffixes=('_df', '_df_old'))
    df_change = df_change[(df_change["InvestType_df"] != df_change["InvestType_df_old"]) | (df_change["InvestTerm_df"] != df_change["InvestTerm_df_old"])]
    df_change = df_change.rename(columns={'InvestType_df': 'InvestType', 'InvestTerm_df': 'InvestTerm'})
    df_change.drop(columns={'InvestType_df_old', 'InvestTerm_df_old'}, inplace=True)
    df_change_innercode = df_change["InnerCode"].tolist()

    try:
        write_db(df_new, df_change, df_change_innercode)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    fundfourelements()