#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from typing import Dict, List, Set
from dateutil.relativedelta import relativedelta
import re


# 20250522 关联指数基金
# 更新频率：每天全量重跑更新
# 范围：需限定基金类型为指数型基金jydb.MF_FundArchives.InvestmentType in (7,8)，且跟踪相应指数的基金


def write_db(df):
    table_name = 'SHZQ_TracedIndex_Fund'
    n = len(df)
    logger.info(f'SHZQ_TracedIndex_Fund df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_TracedIndex_Fund old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_TracedIndex_Fund new_data write done')
    else:
        logger.info(f'SHZQ_TracedIndex_Fund no new_data')


def shzq_tracedindex_fund():
    logger.info(f'shzq_tracedindex_fund ------------------------------------------------')

    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(f"""
    SELECT
	a.TracedIndexCode IndexInnerCode,
	a.InnerCode,
	a.ExecuteDate,
	a.CancelDate,
	a.IfExecuted 
    FROM
        jydb.MF_InvestTargetCriterion a
        JOIN (
        SELECT
            a.InnerCode,
            max( a.TopInvestRatio ) TopInvestRatio 
        FROM
            jydb.MF_InvestTargetCriterion a
            JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode 
            AND b.InvestmentType IN ( 7, 8 ) 
        WHERE
            a.InvestTarget = 90 
            AND a.TracedIndexCode IN ( SELECT DISTINCT IndexInnerCode FROM SHZQ_IndexType_TracedIndex WHERE IfLatest = 1 ) 
        GROUP BY
            a.InnerCode 
        ) b ON a.InnerCode = b.InnerCode 
        AND a.TopInvestRatio = b.TopInvestRatio
        JOIN jydb.MF_FundArchives c ON a.InnerCode = c.InnerCode 
        AND c.InvestmentType IN ( 7, 8 ) 
    WHERE
        a.InvestTarget = 90 
        AND a.TracedIndexCode IN ( SELECT DISTINCT IndexInnerCode FROM SHZQ_IndexType_TracedIndex WHERE IfLatest = 1 ) 
    ORDER BY
        a.InnerCode
    """, engine)

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_tracedindex_fund()
