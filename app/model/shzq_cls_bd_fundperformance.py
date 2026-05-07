#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230511 基金榜单-基金周榜-产品业绩榜
# 更新频率： 每日早上9点前更新完截至上一个交易日的数据；如截至计算时点基金还未披露上一个交易日的数据则不计算该基金；
# 范围：成立满1年的基金，剔除已终止基金、封闭式基金、FOF基金、QDII基金；剔除上一季度末披露的基金份额为0或为空的基金；剔除近1年存在净值异常波动的基金、剔除近1年存在暂停运作的基金。


def write_db(df):
    table_name = 'SHZQ_CLS_BD_FundPerformance'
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


def cls_bd_fundperformance():
    logger.info(f'cls_bd_fundperformance ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""SELECT
        zz.*
    FROM
        (
            (
                SELECT
                    z.InnerCode,
                    z.SecuCode,
                    z.ChiNameAbbr,
                    z.MainCode,
                    DATE_FORMAT(
                        z.EstablishmentDate,
                        '%%Y-%%m-%%d %%H:%%i:%%s'
                    ) EstablishmentDate,
                    DATE_FORMAT(
                        z.ExpireDate,
                        '%%Y-%%m-%%d %%H:%%i:%%s'
                    ) ExpireDate,
                    z.FundTypeLevel1,
                    z.FundTypeLevel2,
                    z.FundType,
                    z.FundTypeCode,
                    z.ManagerName,
                    DATE_FORMAT(
                        z.EndDate,
                        '%%Y-%%m-%%d %%H:%%i:%%s'
                    ) EndDate,
                    z.UnitNV,
                    z.NVRDailyGrowthRate,
                    z.IntervalReturn1,
                    z.IntervalReturn6,
                    z.IntervalReturn12,
                    DATE_FORMAT(
                        z.ReportDate,
                        '%%Y-%%m-%%d %%H:%%i:%%s'
                    ) ReportDate,
                    z.NetAssetsValue
                FROM
                    (
                        SELECT
                            a.InnerCode,
                            a.SecuCode,
                            a1.ChiNameAbbr,
                            a.MainCode,
                            a.EstablishmentDate,
                            a.ExpireDate,
                            b.first_class_type AS FundTypeLevel1,
                            b.second_class_type AS FundTypeLevel2,
                            b.third_class_type AS FundType,
                            b.third_class_code AS FundTypeCode,
                            g.ManagerName,
                            c.TradingDay AS EndDate,
                            c.UnitNV,
                            c.NVRDailyGrowthRate / 100 AS NVRDailyGrowthRate,
                            e.interval_return_1 AS IntervalReturn1,
                            e.interval_return_6 AS IntervalReturn6,
                            e.interval_return_12 AS IntervalReturn12,
                            f.EndDate AS ReportDate,
                            f.NetAssetsValue
                        FROM
                            jydb.MF_FundArchives a
                        LEFT JOIN jydb.SecuMain a1 ON a.InnerCode = a1.InnerCode
                        JOIN zhijunfund.fund_type b ON a.InnerCode = b.innercode
                        AND b.first_class_code NOT IN (18, 14, 15, 16, 13)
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
                        LEFT JOIN zhijunfund.mf_interval_return e ON a.SecuCode = e.secucode
                        AND e.end_date = (
                                SELECT
                                    max(TradingDate)
                                FROM
                                    jydb.QT_TradingDayNew
                                WHERE
                                    TradingDate < CURDATE()
                                AND SecuMarket = 83
                                AND IfTradingDay = 1
                            )
                        LEFT JOIN (SELECT t1.InnerCode, t2.EndDate, t2.NetAssetsValue
                            FROM (SELECT InnerCode, MAX(EndDate) AS maxEndDate
                            FROM jydb.MF_MainFinancialIndexQ
                            GROUP BY InnerCode) AS t1
                            INNER JOIN jydb.MF_MainFinancialIndexQ AS t2
                            ON t1.InnerCode = t2.InnerCode AND t1.maxEndDate = t2.EndDate) f
                            ON a.InnerCode = f.InnerCode
                        LEFT JOIN (
                            SELECT
                                InnerCode,
                                GROUP_CONCAT(`Name` SEPARATOR '、') AS ManagerName
                            FROM
                                jydb.MF_FundManagerNew
                            WHERE
                                PostName = 1
                            AND AccessionDate <= (
                                SELECT
                                    max(TradingDate)
                                FROM
                                    jydb.QT_TradingDayNew
                                WHERE
                                    TradingDate < CURDATE()
                                AND SecuMarket = 83
                                AND IfTradingDay = 1
                            )
                            AND (
                                DimissionDate > (
                                    SELECT
                                        max(TradingDate)
                                    FROM
                                        jydb.QT_TradingDayNew
                                    WHERE
                                        TradingDate < CURDATE()
                                    AND SecuMarket = 83
                                    AND IfTradingDay = 1
                                )
                                OR DimissionDate IS NULL
                            )
                            GROUP BY
                                InnerCode
                        ) g ON a.InnerCode = g.InnerCode
                    ) z
                WHERE
                    z.UnitNV IS NOT NULL
                AND (
                    z.NetAssetsValue <> 0
                    OR z.NetAssetsValue IS NOT NULL
                )
                AND z.EstablishmentDate <= DATE_SUB(z.EndDate, INTERVAL 1 YEAR)
            )
        ) zz
    WHERE
        zz.InnerCode NOT IN (
            SELECT DISTINCT
                InnerCode
            FROM
                SHZQ_FundNavAbnormal
            WHERE
                IfEffected = 1
            AND TradingDay BETWEEN (
                SELECT
                    DATE_SUB(
                        max(TradingDate),
                        INTERVAL 1 YEAR
                    )
                FROM
                    jydb.QT_TradingDayNew
                WHERE
                    TradingDate < CURDATE()
                AND SecuMarket = 83
                AND IfTradingDay = 1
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
    AND zz.InnerCode NOT IN (
        SELECT DISTINCT
            InnerCode
        FROM
            jydb.MF_ListStatus t1
        WHERE
            t1.ChangeType = 71
        AND t1.ChangeDate <= (
            SELECT
                max(TradingDate)
            FROM
                jydb.QT_TradingDayNew
            WHERE
                TradingDate < CURDATE()
            AND SecuMarket = 83
            AND IfTradingDay = 1
        )
        AND NOT EXISTS (
		SELECT
			1
		FROM
			jydb.MF_ListStatus t2
		WHERE
			t2.InnerCode = t1.InnerCode
		AND t2.ChangeType = 72
		AND t2.ChangeDate > (
        SELECT MAX(t3.ChangeDate)
        FROM jydb.MF_ListStatus t3
        WHERE t3.InnerCode = t1.InnerCode
          AND t3.ChangeType = 71
          AND t3.ChangeDate <= (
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
		AND t2.ChangeDate <= (
			SELECT
				DATE_SUB(
					max(TradingDate),
					INTERVAL 1 YEAR
				)
			FROM
				jydb.QT_TradingDayNew
			WHERE
				TradingDate < CURDATE()
			AND SecuMarket = 83
			AND IfTradingDay = 1
            )
        )
    )
    """
    df = pd.read_sql(sql, engine)

    #2023-07-12:本周收益率
    end_date = df["EndDate"][0]
    friday = datetime.datetime.strptime(end_date, '%Y-%m-%d 00:00:00')
    friday = friday - datetime.timedelta(days=friday.weekday())
    friday = friday.strftime('%Y-%m-%d 00:00:00')
    logger.info(f'friday: {friday}')

    sql1 = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate
                  from jydb.MF_FundNetValueRe
                  where TradingDay<='{end_date}' and TradingDay>='{friday}' 
                        and NVRDailyGrowthRate is not null 
            '''
    df_return_daily = pd.read_sql(sql1, engine)
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    def compute_1w(s):
        ytd = 1
        for i in s:
            ytd = ytd * (1 + i)
        ytd = ytd - 1
        return ytd

    df_1w = df_return_daily.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_1w.name = 'WeeklyReturn'
    df_1w = df_1w.to_frame()
    logger.info(f'df_1w: {len(df_1w)}')
    df = df.join(df_1w, on='InnerCode')

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_fundperformance()
