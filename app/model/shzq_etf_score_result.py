#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240226 ETF指标深度分析-基金列表（周频）


def write_db(df):
    table_name = 'SHZQ_ETF_ScoreResult'
    n = len(df)
    logger.info(f'SHZQ_ETF_ScoreResult df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_ETF_ScoreResult old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_ETF_ScoreResult new_data write done')
    else:
        logger.info(f'SHZQ_ETF_ScoreResult no new_data')


def etf_score_result():
    logger.info(f'etf_score_result ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
    SELECT
        a.InnerCode,
        c.SecuCode,
        a.EndDate,
        c.ChiNameAbbr,
        a.FundType,
        b.FinalScore,
        b.TrackingAbility,
        b.TradeLiquidity,
        b.NetAssetAbility,
        b.CostAbility,
        b.OverReturnAbility,
        a.NetAsset,
        a.TotalFee,
        a.TrackingError1Y,
        a.AvgTurnover1Y,
        a.OverReturn1Y,
        a.InformationRatio1Y,
        a.CalmarRatio1Y,
        a.OverProbability1Y,
        a.OverReturn2Y,
        a.InformationRatio2Y,
        a.CalmarRatio2Y,
        a.OverProbability2Y
    FROM
        jywinnet.SHZQ_ETF_Indicator a
    JOIN jywinnet.SHZQ_ETF_Score b ON a.InnerCode = b.InnerCode 
    AND a.EndDate = b.EndDate
    LEFT JOIN jydb.SecuMain c ON a.InnerCode = c.InnerCode
    WHERE
        a.EndDate = (
            SELECT
                max(EndDate)
            FROM
                SHZQ_ETF_Indicator
        )
    """
    df = pd.read_sql(sql, engine)
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    etf_score_result()
