#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20231122 基金榜单-ETF折溢价率
# 更新频率： 每日早上9点前更新完截至上一个交易日的数据；如截至计算时点基金还未披露上一个交易日的数据则不计算该基金；
# 范围：ETF基金，MF_FundArchives.Type=4；成立满1年的基金，剔除已终止基金。剔除近1年存在暂停运作的基金

def write_db(df):
    table_name = 'SHZQ_CLS_BD_ETFDiscountRatio'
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


def cls_bd_etfdiscountratio():
    logger.info(f'cls_bd_etfdiscountratio ------------------------------------------------')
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
        (d1.ClosePrice - d.IOPV)/d.IOPV as DiscountRatio,
      e.DiscountRatio1W,
      e1.DiscountRatio1M,
      e2.DiscountRatio6M,
      e3.DiscountRatio1Y,
        (f.FloatShares * c.UnitNV) AS TotalAUM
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
    left join jydb.MF_ETFPRList d on a.InnerCode = d.InnerCode and c.TradingDay = d.TradingDay
    left join jydb.QT_FundsPerformanceHis d1 on a.InnerCode = d1.InnerCode and c.TradingDay = d1.TradingDay
    
    left join (select z.InnerCode,avg(z.DiscountRatio) as DiscountRatio1W from (
    select a.InnerCode, ((b.ClosePrice - a.IOPV)/a.IOPV) as DiscountRatio from jydb.MF_ETFPRList a
    join jydb.QT_FundsPerformanceHis b on a.InnerCode = b.InnerCode and a.TradingDay = b.TradingDay
    where a.TradingDay between (SELECT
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
    order by a.InnerCode,a.TradingDay desc) z group by z.InnerCode) e on a.InnerCode = e.InnerCode
    
    left join (select z.InnerCode,avg(z.DiscountRatio) as DiscountRatio1M from (
    select a.InnerCode, ((b.ClosePrice - a.IOPV)/a.IOPV) as DiscountRatio from jydb.MF_ETFPRList a
    join jydb.QT_FundsPerformanceHis b on a.InnerCode = b.InnerCode and a.TradingDay = b.TradingDay
    join jydb.MF_FundArchives c on a.InnerCode = c.InnerCode
    where a.TradingDay between (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 MONTH)) AND
        (SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) and 
        c.ListedDate < (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 MONTH))
    order by a.InnerCode,a.TradingDay desc) z group by z.InnerCode) e1 on a.InnerCode = e1.InnerCode
    
    left join (select z.InnerCode,avg(z.DiscountRatio) as DiscountRatio6M from (
    select a.InnerCode, ((b.ClosePrice - a.IOPV)/a.IOPV) as DiscountRatio from jydb.MF_ETFPRList a
    join jydb.QT_FundsPerformanceHis b on a.InnerCode = b.InnerCode and a.TradingDay = b.TradingDay
    join jydb.MF_FundArchives c on a.InnerCode = c.InnerCode
    where a.TradingDay between (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 6 MONTH)) AND
        (SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) and 
        c.ListedDate < (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 6 MONTH))
    order by a.InnerCode,a.TradingDay desc) z group by z.InnerCode) e2 on a.InnerCode = e2.InnerCode
    
    left join (select z.InnerCode,avg(z.DiscountRatio) as DiscountRatio1Y from (
    select a.InnerCode, ((b.ClosePrice - a.IOPV)/a.IOPV) as DiscountRatio from jydb.MF_ETFPRList a
    join jydb.QT_FundsPerformanceHis b on a.InnerCode = b.InnerCode and a.TradingDay = b.TradingDay
    join jydb.MF_FundArchives c on a.InnerCode = c.InnerCode
    where a.TradingDay between (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 year)) AND
        (SELECT
            max(TradingDate)
        FROM
            jydb.QT_TradingDayNew
        WHERE
            TradingDate < CURDATE()
        AND SecuMarket = 83
        AND IfTradingDay = 1) and 
        c.ListedDate < (
                    SELECT DATE_SUB((
                    SELECT
                        max(TradingDate)
                    FROM
                        jydb.QT_TradingDayNew
                    WHERE
                        TradingDate < CURDATE()
                    AND SecuMarket = 83
                    AND IfTradingDay = 1
                ), INTERVAL 1 year))
    order by a.InnerCode,a.TradingDay desc) z group by z.InnerCode) e3 on a.InnerCode = e3.InnerCode
    
    LEFT JOIN jydb.MF_SharesChange f ON a.InnerCode = f.InnerCode
    AND c.TradingDay = f.EndDate and f.StatPeriod = 996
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
    cls_bd_etfdiscountratio()
