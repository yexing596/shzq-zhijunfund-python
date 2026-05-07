#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 202301107 基金榜单-产品业绩榜(ETF)
# 更新频率： 每日早上9点前更新完截至上一个交易日的数据；如截至计算时点基金还未披露上一个交易日的数据则不计算该基金；
# 范围：ETF基金，MF_FundArchives.Type=4


def write_db(df):
    table_name = 'SHZQ_CLS_BD_FundPerformance_ETF'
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


def cls_bd_fundperformance_etf():
    logger.info(f'cls_bd_fundperformance_etf ------------------------------------------------')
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
        c.NVRDailyGrowthRate / 100 AS NVRDailyGrowthRate,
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
    LEFT JOIN jydb.MF_SharesChange f ON a.InnerCode = f.InnerCode
    AND c.TradingDay = f.EndDate and f.StatPeriod = 996
    WHERE a.ListedDate <= c.TradingDay and 
        c.UnitNV IS NOT NULL
    """
    df = pd.read_sql(sql, engine)

    #2023-07-12:本周收益率
    end_date = df["EndDate"][0]
    friday = end_date.strftime('%Y-%m-%d 00:00:00')
    friday = datetime.datetime.strptime(friday, '%Y-%m-%d 00:00:00')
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

    sql2 = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate
                      from jydb.MF_FundNetValueRe
                      where TradingDay<='{end_date}' and TradingDay>=date_add(DATE_SUB('{end_date}',INTERVAL 1 month), interval 1 day)
                      and NVRDailyGrowthRate is not null and InnerCode in 
                      (select InnerCode from jydb.MF_FundArchives where EstablishmentDate < DATE_SUB('{end_date}',INTERVAL 1 month))
                '''
    df_return_1m = pd.read_sql(sql2, engine)

    sql3 = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate
                      from jydb.MF_FundNetValueRe
                      where TradingDay<='{end_date}' and TradingDay>=date_add(DATE_SUB('{end_date}',INTERVAL 6 month), interval 1 day)
                      and NVRDailyGrowthRate is not null and InnerCode in 
                      (select InnerCode from jydb.MF_FundArchives where EstablishmentDate < DATE_SUB('{end_date}',INTERVAL 6 month))
                '''
    df_return_6m = pd.read_sql(sql3, engine)

    sql4 = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate
                      from jydb.MF_FundNetValueRe
                      where TradingDay<='{end_date}' and TradingDay>=date_add(DATE_SUB('{end_date}',INTERVAL 1 year), interval 1 day)
                      and NVRDailyGrowthRate is not null and InnerCode in 
                      (select InnerCode from jydb.MF_FundArchives where EstablishmentDate < DATE_SUB('{end_date}',INTERVAL 1 year))
                '''
    df_return_1y = pd.read_sql(sql4, engine)

    def compute_1w(s):
        ytd = 1
        for i in s:
            ytd = ytd * (1 + i)
        ytd = ytd - 1
        return ytd

    df_1w = df_return_daily.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_1m = df_return_1m.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_6m = df_return_6m.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_1y = df_return_1y.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_1w.name = 'WeeklyReturn'
    df_1m.name = 'IntervalReturn1'
    df_6m.name = 'IntervalReturn6'
    df_1y.name = 'IntervalReturn12'
    df_1w = df_1w.to_frame()
    df_1m = df_1m.to_frame()
    df_6m = df_6m.to_frame()
    df_1y = df_1y.to_frame()
    logger.info(f'df_1w: {len(df_1w)}')
    df = df.join(df_1w, on='InnerCode')
    df = df.join(df_1m, on='InnerCode')
    df = df.join(df_6m, on='InnerCode')
    df = df.join(df_1y, on='InnerCode')

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_fundperformance_etf()
