#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from app.model.shzq_etf_size_share import get_etf_fund
from app.model.shzq_etf_size_share import get_trading_day_last

# 20240223 ETF指标基本指标-基金列表（日频）


def write_db(df):
    table_name = 'SHZQ_ETF_IndicatorResult'
    n = len(df)
    logger.info(f'SHZQ_ETF_IndicatorResult df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_ETF_IndicatorResult delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_ETF_IndicatorResult new_data write done')
    else:
        logger.info(f'SHZQ_ETF_IndicatorResult no new_data')


def etf_indicator_result():
    logger.info(f'etf_indicator_result ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
        SELECT
        b.InnerCode,
        aa.SecuCode,
        c.EndDate,
        aa.ChiNameAbbr,
        b.TypeCodeLevel1,
        b.TypeCodeLevel2,
        b.TypeCodeLevel3,
        b.IndustryCodeLevel1,
        b.IndustryCodeLevel2,
        b.IndustryCodeLevel3,
        b.RegionCode,
        b1.TypeName AS FundTypeLevel1,
        b2.TypeName AS FundTypeLevel2,
        b3.TypeName AS FundTypeLevel3,
        b11.TypeName AS IndustryTypeLevel1,
        b22.TypeName AS IndustryTypeLevel2,
        b33.TypeName AS IndustryTypeLevel3,
        b4.TypeName AS Region,
        CASE
    WHEN b.TypeCodeLevel3 = 101001010 THEN
        1
    ELSE
        0
    END AS IfChecked,
     c.UnitNV,
     c.AccumulatedUnitNV,
     (c.UnitNV * ff.FloatShares) AS TotalAUM,
     a.NVRDailyGrowthRate,
     a.WeeklyReturn,
     a.IntervalReturn1,
     a.IntervalReturn6,
     a.IntervalReturn12,
     d.SharesChange,
     d.SharesChange1W,
     d.SharesChange1M,
     d.SharesChange6M,
     d.SharesChange1Y,
     e.AvgAmount,
     e.AvgAmount1W,
     e.AvgAmount1M,
     (
        g.TurnoverValueR6M / (
            SELECT
                count(TradingDate)
            FROM
                jydb.QT_TradingDayNew
            WHERE
                SecuMarket = 83
            AND IfTradingDay = 1
            AND TradingDate BETWEEN (
                SELECT
                    DATE_SUB(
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
                        INTERVAL 6 MONTH
                    )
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
    ) AS AvgAmount6M,
     e.AvgAmount1Y,
     h1.AvgAmount3Y,
     h2.AvgAmount5Y,
     h3.AvgAmount10Y,
     f.DiscountRatio,
     f.DiscountRatio1W,
     f.DiscountRatio1M,
     f.DiscountRatio6M,
     f.DiscountRatio1Y,
     i1.DiscountRatio3Y,
     i2.DiscountRatio5Y,
     i3.DiscountRatio10Y
    FROM
        jywinnet.SHZQ_ETFTypeChange b
		left join jydb.SecuMain aa on b.InnerCode = aa.InnerCode
    left JOIN jywinnet.SHZQ_CLS_BD_FundPerformance_ETF a ON a.InnerCode = b.innercode
    and a.EndDate = (
            SELECT
                max(EndDate)
            FROM
                jywinnet.SHZQ_CLS_BD_FundPerformance_ETF
        )
    LEFT JOIN jywinnet.SHZQ_ETFType b1 ON b.TypeCodeLevel1 = b1.TypeCode
    AND b1.IfEffected = 1
    AND b1.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b2 ON b.TypeCodeLevel2 = b2.TypeCode
    AND b2.IfEffected = 1
    AND b2.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b3 ON b.TypeCodeLevel3 = b3.TypeCode
    AND b3.IfEffected = 1
    AND b3.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b11 ON b.IndustryCodeLevel1 = b11.TypeCode
    AND b11.IfEffected = 1
    AND b11.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b22 ON b.IndustryCodeLevel2 = b22.TypeCode
    AND b22.IfEffected = 1
    AND b22.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b33 ON b.IndustryCodeLevel3 = b33.TypeCode
    AND b33.IfEffected = 1
    AND b33.IfLatest = 1
    LEFT JOIN jywinnet.SHZQ_ETFType b4 ON b.RegionCode = b4.TypeCode
    AND b4.IfEffected = 1
    AND b4.IfLatest = 1
    LEFT JOIN (SELECT t.InnerCode,t.EndDate,t.UnitNV,t.AccumulatedUnitNV
    FROM jydb.MF_NetValue t
    JOIN (
        SELECT InnerCode, MAX(EndDate) AS max_enddate
        FROM jydb.MF_NetValue
        GROUP BY InnerCode
    ) m ON t.InnerCode = m.InnerCode AND t.EndDate = m.max_enddate) c ON b.InnerCode = c.InnerCode	
	LEFT JOIN jydb.MF_SharesChange ff ON b.InnerCode = ff.InnerCode
    AND c.EndDate = ff.EndDate and ff.StatPeriod = 996
    LEFT JOIN jywinnet.SHZQ_CLS_BD_ETFRedemption_D d ON b.InnerCode = d.InnerCode
    AND a.EndDate = d.EndDate
    LEFT JOIN jywinnet.SHZQ_CLS_BD_ETFAvgAmount e ON b.InnerCode = e.InnerCode
    AND a.EndDate = e.EndDate
    LEFT JOIN jywinnet.SHZQ_CLS_BD_ETFDiscountRatio f ON b.InnerCode = f.InnerCode
    AND a.EndDate = f.EndDate
    LEFT JOIN (
        SELECT
            a.InnerCode,
            sum(a.TurnoverValue) AS TurnoverValueR6M
        FROM
            jydb.QT_FundsPerformanceHis a
        JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode
        WHERE
            a.TradingDay BETWEEN (
                SELECT
                    DATE_SUB(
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
                        INTERVAL 6 MONTH
                    )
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
        AND b.ListedDate < (
            SELECT
                DATE_SUB(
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
                    INTERVAL 6 MONTH
                )
        )
        GROUP BY
            a.InnerCode
    ) g ON b.InnerCode = g.InnerCode
    left join ( SELECT
        a.InnerCode,
        sum( a.TurnoverValue )/(
            SELECT
                count( TradingDate ) 
            FROM
                jydb.QT_TradingDayNew 
            WHERE
                SecuMarket = 83 
                AND IfTradingDay = 1 
                AND TradingDate BETWEEN (
                SELECT
                    DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 3 YEAR ) 
                ) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            ) AS AvgAmount3Y 
        FROM
            jydb.QT_FundsPerformanceHis a
            JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode 
        WHERE
            a.TradingDay BETWEEN (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 3 YEAR )) 
            AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            AND b.ListedDate < (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 3 YEAR )) 
    GROUP BY
        a.InnerCode) h1 on b.InnerCode = h1.InnerCode
    left join ( SELECT
        a.InnerCode,
        sum( a.TurnoverValue )/(
            SELECT
                count( TradingDate ) 
            FROM
                jydb.QT_TradingDayNew 
            WHERE
                SecuMarket = 83 
                AND IfTradingDay = 1 
                AND TradingDate BETWEEN (
                SELECT
                    DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 5 YEAR ) 
                ) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            ) AS AvgAmount5Y 
        FROM
            jydb.QT_FundsPerformanceHis a
            JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode 
        WHERE
            a.TradingDay BETWEEN (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 5 YEAR )) 
            AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            AND b.ListedDate < (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 5 YEAR )) 
    GROUP BY
        a.InnerCode) h2 on b.InnerCode = h2.InnerCode
    left join ( SELECT
        a.InnerCode,
        sum( a.TurnoverValue )/(
            SELECT
                count( TradingDate ) 
            FROM
                jydb.QT_TradingDayNew 
            WHERE
                SecuMarket = 83 
                AND IfTradingDay = 1 
                AND TradingDate BETWEEN (
                SELECT
                    DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 10 YEAR ) 
                ) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            ) AS AvgAmount10Y 
        FROM
            jydb.QT_FundsPerformanceHis a
            JOIN jydb.MF_FundArchives b ON a.InnerCode = b.InnerCode 
        WHERE
            a.TradingDay BETWEEN (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 10 YEAR )) 
            AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
            AND b.ListedDate < (
            SELECT
            DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 10 YEAR )) 
    GROUP BY
        a.InnerCode) h3 on b.InnerCode = h3.InnerCode
    left join ( SELECT
        z.InnerCode,
        avg( z.DiscountRatio ) AS DiscountRatio3Y 
        FROM
            (
            SELECT
                a.InnerCode,
                (( b.ClosePrice - a.IOPV )/ a.IOPV ) AS DiscountRatio 
            FROM
                jydb.MF_ETFPRList a
                JOIN jydb.QT_FundsPerformanceHis b ON a.InnerCode = b.InnerCode 
                AND a.TradingDay = b.TradingDay
                JOIN jydb.MF_FundArchives c ON a.InnerCode = c.InnerCode 
            WHERE
                a.TradingDay BETWEEN (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 3 YEAR )) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
                AND c.ListedDate < (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 3 YEAR )) 
            ORDER BY
                a.InnerCode,
                a.TradingDay DESC 
            ) z 
    GROUP BY
        z.InnerCode) i1 on b.InnerCode = i1.InnerCode
    left join ( SELECT
        z.InnerCode,
        avg( z.DiscountRatio ) AS DiscountRatio5Y 
        FROM
            (
            SELECT
                a.InnerCode,
                (( b.ClosePrice - a.IOPV )/ a.IOPV ) AS DiscountRatio 
            FROM
                jydb.MF_ETFPRList a
                JOIN jydb.QT_FundsPerformanceHis b ON a.InnerCode = b.InnerCode 
                AND a.TradingDay = b.TradingDay
                JOIN jydb.MF_FundArchives c ON a.InnerCode = c.InnerCode 
            WHERE
                a.TradingDay BETWEEN (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 5 YEAR )) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
                AND c.ListedDate < (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 5 YEAR )) 
            ORDER BY
                a.InnerCode,
                a.TradingDay DESC 
            ) z 
    GROUP BY
        z.InnerCode) i2 on b.InnerCode = i2.InnerCode
    left join ( SELECT
        z.InnerCode,
        avg( z.DiscountRatio ) AS DiscountRatio10Y 
        FROM
            (
            SELECT
                a.InnerCode,
                (( b.ClosePrice - a.IOPV )/ a.IOPV ) AS DiscountRatio 
            FROM
                jydb.MF_ETFPRList a
                JOIN jydb.QT_FundsPerformanceHis b ON a.InnerCode = b.InnerCode 
                AND a.TradingDay = b.TradingDay
                JOIN jydb.MF_FundArchives c ON a.InnerCode = c.InnerCode 
            WHERE
                a.TradingDay BETWEEN (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 10 YEAR )) 
                AND ( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ) 
                AND c.ListedDate < (
                SELECT
                DATE_SUB(( SELECT max( TradingDate ) FROM jydb.QT_TradingDayNew WHERE TradingDate < CURDATE() AND SecuMarket = 83 AND IfTradingDay = 1 ), INTERVAL 10 YEAR )) 
            ORDER BY
                a.InnerCode,
                a.TradingDay DESC 
            ) z 
    GROUP BY
        z.InnerCode) i3 on b.InnerCode = i3.InnerCode
    WHERE
        b.IfLatest = 1 and b.IfEffected = 1;
    """
    df = pd.read_sql(sql, engine)

    run_day = str(datetime.date.today())
    logger.info(f'run_day: {run_day}')

    end_date = get_trading_day_last(engine, run_day)
    logger.info(f'end_date: {end_date}')

    df_listed = get_etf_fund(engine, end_date)
    df = df[df['InnerCode'].isin(df_listed['InnerCode'])]
    logger.info(f'df_eft: {len(df)}')

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    etf_indicator_result()
