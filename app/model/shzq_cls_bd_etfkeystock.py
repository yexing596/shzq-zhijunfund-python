#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240320 基金榜单-ETF重仓股票


def write_db(df):
    table_name = 'SHZQ_CLS_BD_ETFKeyStock'
    n = len(df)
    logger.info(f'SHZQ_CLS_BD_ETFKeyStock df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name} '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_CLS_BD_ETFKeyStock old_data delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_CLS_BD_ETFKeyStock new_data write done')
    else:
        logger.info(f'SHZQ_CLS_BD_ETFKeyStock no new_data')


def cls_bd_etfkeystock():
    logger.info(f'cls_bd_etfkeystock ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
        (
        SELECT
            a.InnerCode,
            c.SecuCode,
            c.SecuAbbr,
            a.ReportDate AS EndDate,
            a.SerialNumber,
            CASE
        WHEN a.StockInnerCode < 1000000 THEN
            c1.SecuCode
        ELSE
            c2.SecuCode
        END AS StockCode,
        CASE
    WHEN a.StockInnerCode < 1000000 THEN
        c1.SecuAbbr
    ELSE
        c2.SecuAbbr
    END AS StockAbbr,
     a.SharesHolding,
     a.MarketValue,
     a.RatioInNV
    FROM
        jydb.MF_KeyStockPortfolio a
    JOIN (
        SELECT DISTINCT
            InnerCode,
            max(ReportDate) max_date
        FROM
            jydb.MF_KeyStockPortfolio
        GROUP BY
            InnerCode
    ) a1 ON a.InnerCode = a1.InnerCode
    AND a.ReportDate = a1.max_date
    JOIN SHZQ_ETFTypeChange b ON a.InnerCode = b.InnerCode
    AND b.IfEffected = 1
    AND b.IfLatest = 1
    LEFT JOIN jydb.SecuMain c ON a.InnerCode = c.InnerCode
    LEFT JOIN jydb.SecuMain c1 ON a.StockInnerCode = c1.InnerCode
    LEFT JOIN jydb.HK_SecuMain c2 ON a.StockInnerCode = c2.InnerCode
    WHERE
        a.InvestType in (1,3)
    )
    UNION
        (
            SELECT
                a.InnerCode,
                c.SecuCode,
                c.ChiNameAbbr,
                a.EndDate,
                a.SerialNumber,
                a.SecuCode AS StockCode,
                a.SecuName AS StockAbbr,
                a.SharesHolding,
                a.MarketValue,
                a.RatioInNV
            FROM
                jydb.MF_QDIIPortfolioDetail a
            JOIN (
                SELECT DISTINCT
                    InnerCode,
                    max(EndDate) max_date
                FROM
                    jydb.MF_QDIIPortfolioDetail
                GROUP BY
                    InnerCode
            ) a1 ON a.InnerCode = a1.InnerCode
            AND a.EndDate = a1.max_date
            JOIN SHZQ_ETFTypeChange b ON a.InnerCode = b.InnerCode
            AND b.IfEffected = 1
            AND b.IfLatest = 1
            LEFT JOIN jydb.SecuMain c ON a.InnerCode = c.InnerCode
            WHERE
                a.InvestCategory in (1,3) and a.InvestType = 1
            AND a.SerialNumber <= 10
        )
    """
    df = pd.read_sql(sql, engine)
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_etfkeystock()
