#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20231114 基金榜单-ETF交易活跃度
# 更新频率： 每日早上9点前更新完截至上一个交易日的数据；如截至计算时点基金还未披露上一个交易日的数据则不计算该基金；
# 范围：ETF基金，MF_FundArchives.Type=4；成立满1年的基金，剔除已终止基金。剔除近1年存在暂停运作的基金

def write_db(df):
    table_name = 'SHZQ_CLS_BD_ETFAvgAmount'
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


def cls_bd_etfavgamount():
    logger.info(f'cls_bd_etfavgamount ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""SELECT
        a.InnerCode,
        a.SecuCode,
        a1.ChiNameAbbr,
        a.MainCode,
        a.EstablishmentDate,
        a.ExpireDate,
        a.ListedDate,
        b1.TypeName AS FundTypeLevel1,
        b2.TypeName AS FundTypeLevel2,
        b3.TypeName AS FundType,
        b.TypeCodeLevel3 AS FundTypeCode,
        a2.InvestAdvisorName,
        c.TradingDay AS EndDate,
        c.UnitNV,
        e.TurnoverValue AS AvgAmount,
        (
            f.TurnoverValueRW / (
                SELECT
                    count(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    SecuMarket = 83
                AND IfTradingDay = 1
                AND TradingDate between (SELECT
            min(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate > (
        SELECT
            STR_TO_DATE(
                (
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ),
                '%%Y-%%m-%%d'
            ) - INTERVAL (
                WEEKDAY(
                    STR_TO_DATE(
                        (
                            SELECT
                                max(TradingDate)
                            FROM
                                jydb.QT_TradingDayNew
                            WHERE
                                TradingDate < CURDATE()
                            AND SecuMarket = 83
                            AND IfTradingDay = 1
                        ),
                        '%%Y-%%m-%%d'
                    )
                ) + 2 + 7
            ) %% 7 + 1 DAY AS LastFriday)
        AND SecuMarket = 83
        AND IfTradingDay = 1) AND
        (SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1)
            )
        ) AS AvgAmount1W,
        (
            g.TurnoverValueRM / (
                SELECT
                    count(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    SecuMarket = 83
                AND IfTradingDay = 1
                AND TradingDate BETWEEN (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 MONTH)
                )
                AND (
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                )
            )
        ) AS AvgAmount1M,
        (
            h.TurnoverValueRY / (
                SELECT
                    count(TradingDate)
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    SecuMarket = 83
                AND IfTradingDay = 1
                AND TradingDate BETWEEN (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 YEAR)
                )
                AND (
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                )
            )
        ) AS AvgAmount1Y,
        (c.UnitNV * d.FloatShares) AS TotalAUM
    FROM
        jydb.MF_FundArchives a
    LEFT JOIN jydb.SecuMain a1 ON a.InnerCode = a1.InnerCode
    LEFT JOIN jydb.MF_InvestAdvisorOutline a2 ON a.InvestAdvisorCode = a2.InvestAdvisorCode
    JOIN jywinnet.SHZQ_ETFTypeChange b ON a.InnerCode = b.innercode
    AND b.IfEffected = 1
    AND b.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b1 ON b.TypeCodeLevel1 = b1.TypeCode
    AND b1.IfLatest = 1
    and b1.IfEffected = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b2 ON b.TypeCodeLevel2 = b2.TypeCode
    AND b2.IfLatest = 1
    and b2.IfEffected = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b3 ON b.TypeCodeLevel3 = b3.TypeCode
    AND b3.IfLatest = 1
    and b3.IfEffected = 1
    LEFT JOIN jydb.MF_FundNetValueRe c ON a.InnerCode = c.InnerCode
    AND c.TradingDay = (
        SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1
    )
    LEFT JOIN jydb.MF_SharesChange d ON a.InnerCode = d.InnerCode
    AND d.StatPeriod = 996
    AND d.EndDate = c.TradingDay
    LEFT JOIN jydb.QT_FundsPerformanceHis e ON a.InnerCode = e.InnerCode
    AND e.TradingDay = c.TradingDay
    LEFT JOIN (select a.InnerCode,sum(a.TurnoverValue) as TurnoverValueRW from jydb.QT_FundsPerformanceHis a
    where a.InnerCode in (select InnerCode from SHZQ_ETFTypeChange) and
    a.TradingDay between (SELECT
            min(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate > (
        SELECT
            STR_TO_DATE(
                (
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ),
                '%%Y-%%m-%%d'
            ) - INTERVAL (
                WEEKDAY(
                    STR_TO_DATE(
                        (
                            SELECT
                                max(TradingDate)
                            FROM
                                jydb.QT_TradingDayNew
                            WHERE
                                TradingDate < CURDATE()
                            AND SecuMarket = 83
                            AND IfTradingDay = 1
                        ),
                        '%%Y-%%m-%%d'
                    )
                ) + 2 + 7
            ) %% 7 + 1 DAY AS LastFriday)
        AND SecuMarket = 83
        AND IfTradingDay = 1) AND
        (SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) group by a.InnerCode) f on a.InnerCode = f.InnerCode
    LEFT JOIN (select a.InnerCode,a.TurnoverValueRM from jydb.QT_FundsPerformanceHis a
    join jydb.MF_FundArchives b on a.InnerCode = b.InnerCode
    where a.TradingDay = (
        SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) and b.ListedDate < (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 MONTH))) g ON a.InnerCode = g.InnerCode
    LEFT JOIN (select a.InnerCode,a.TurnoverValueRY from jydb.QT_FundsPerformanceHis a
    join jydb.MF_FundArchives b on a.InnerCode = b.InnerCode
    where a.TradingDay = (
        SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) and b.ListedDate < (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 year))) h ON a.InnerCode = h.InnerCode
    WHERE a.ListedDate <= c.TradingDay and
        c.UnitNV IS NOT NULL
    """
    df = pd.read_sql(sql, engine)
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_etfavgamount()
