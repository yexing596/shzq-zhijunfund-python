#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230518 基金榜单-基金周榜-ETF基金申赎榜
# 更新频率： 每周日中午更新截至周最后一个交易日的数据； 周份额变动取自然周度数据计算；
# 范围：ETF基金，MF_FundArchives.Type=4；

def write_db(df):
    table_name = 'SHZQ_CLS_BD_ETFRedemption'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def cls_bd_etfredemption():
    logger.info(f'cls_bd_etfredemption ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""SELECT
		z.InnerCode,
        z.SecuCode,
        z.MainCode,
        z.ChiNameAbbr,
        DATE_FORMAT(
            z.EstablishmentDate,
            '%%Y-%%m-%%d %%H:%%i:%%s'
        ) EstablishmentDate,
        DATE_FORMAT(
            z.ExpireDate,
            '%%Y-%%m-%%d %%H:%%i:%%s'
        ) ExpireDate,
        DATE_FORMAT(
            z.ListedDate,
            '%%Y-%%m-%%d %%H:%%i:%%s'
        ) ListedDate,
        DATE_FORMAT(
            z.EndDate,
            '%%Y-%%m-%%d %%H:%%i:%%s'
        ) EndDate,
        z.SharesChange,
        z.Company,
        z.TotalAUM
    FROM
        (
            SELECT
                a.InnerCode,
                a.SecuCode,
                a.ChiNameAbbr,
                a.MainCode,
                a.StartDate AS EstablishmentDate,
                a.expire_date AS ExpireDate,
                b.ListedDate,
                c.EndDate,
                (
                    c.FloatShares - d.FloatShares
                ) AS SharesChange,
                a.company AS Company,
                (c.FloatShares * e.UnitNV) AS TotalAUM
            FROM
                zhijunfund.fund_information a
            JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode
            AND b.Type = 4
            JOIN zhijunfund.fund_type b1 ON a.InnerCode = b1.innercode
            AND b1.first_class_code NOT IN (18)
            LEFT JOIN jydb.MF_SharesChange c ON a.InnerCode = c.InnerCode
            AND c.StatPeriod = 996
            AND c.EndDate = (
                SELECT
                    max(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    TradingDate < NOW()
                AND SecuMarket = 83
                AND IfTradingDay = 1
                AND IfWeekEnd = 1
            )
            LEFT JOIN jydb.MF_SharesChange d ON a.InnerCode = d.InnerCode
            AND d.StatPeriod = 996
            AND d.EndDate = (
                SELECT
                    max(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    TradingDate < DATE_SUB(NOW(), INTERVAL 7 DAY)
                AND SecuMarket = 83
                AND IfTradingDay = 1
                AND IfWeekEnd = 1
            )
            LEFT JOIN (
                SELECT
                    t1.InnerCode,
                    t1.UnitNV
                FROM
                    (
                        SELECT
                            a.InnerCode,
                            MAX(a.EndDate) AS EndDate
                        FROM
                            jydb.MF_NetValue a
                        JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode
                        AND b.Type = 4
                        WHERE
                            DATE_FORMAT(a.XGRQ, '%%Y%%m%%d') BETWEEN (
                SELECT
                    DATE_SUB(max(TradingDate),INTERVAL 4 day)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    TradingDate < NOW()
                AND SecuMarket = 83
                AND IfTradingDay = 1
                AND IfWeekEnd = 1
            )
                        AND (
                SELECT
                    max(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    TradingDate < NOW()
                AND SecuMarket = 83
                AND IfTradingDay = 1
                AND IfWeekEnd = 1
            )
                        GROUP BY
                            a.InnerCode
                    ) t2
                JOIN jydb.MF_NetValue t1 ON t1.InnerCode = t2.InnerCode
                AND t1.EndDate = t2.EndDate
            ) e ON a.InnerCode = e.InnerCode
        ) z
    WHERE
        z.SharesChange IS NOT NULL
    """
    df = pd.read_sql(sql, engine)
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_etfredemption()
