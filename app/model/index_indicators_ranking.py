#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime as dt
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from app.repository.QT_TradingDayNew import *


pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


# 20250725 指数专区--指数指标排名


def index_indicators_ranking():
    logger.info(f'index_indicators_ranking ------------------------------------------------')

    today = dt.date.today()
    date = get_last_tradingday_before_date(today)
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
    select b.SecuCode code, a.TradingDay EndDate, a.DividendRatio/100 DividendRatio
    from jydb.LC_IndexDerivative a
    join jydb.SecuMain b on a.IndexCode = b.InnerCode
    join jywinnet.SHZQ_IndexType_TracedIndex c on a.IndexCode = c.IndexInnerCode and c.IfLatest = 1
    where a.TradingDay = '{date}'
    order by b.SecuCode   
    """
    df1 = pd.read_sql(sql, engine)
    df1["EndDate"] = pd.to_datetime(df1["EndDate"])
    df1 = df1.dropna(subset=['DividendRatio'])
    df1['dividend_ratio_rank_num'] = df1['DividendRatio'].rank(ascending=False, method='min')
    df1['dividend_ratio_rank_all_num'] = len(df1)
    df1['period'] = 'daily'
    df1 = df1.drop(['DividendRatio'], axis=1)
    logger.info(df1.count())

    sql = f"""
    SELECT
    b.SecuCode code, a.TradingDay EndDate,
    a.TurnoverRate/100 AS TurnoverRate,
    a.TurnoverRateRW/100 AS TurnoverRateRW,
    a.TurnoverRateRM/100 AS TurnoverRateRM,
    a.TurnoverRateRMThree/100 AS TurnoverRateRMThree,
    a.TurnoverRateRMSix/100 AS TurnoverRateRMSix,
    a.TurnoverRateYTD/100 AS TurnoverRateYTD,
    a.TurnoverRateRY/100 AS TurnoverRateRY
    FROM
    jydb.QT_IndexPerformance a
    join jydb.SecuMain b on a.IndexCode = b.InnerCode
    join jywinnet.SHZQ_IndexType_TracedIndex c on a.IndexCode = c.IndexInnerCode and c.IfLatest = 1
    where a.TradingDay = '{date}'
    order by b.SecuCode     
    """
    df2 = pd.read_sql(sql, engine)
    df2["EndDate"] = pd.to_datetime(df2["EndDate"])
    df2 = df2.dropna()

    period_mapping = {
        'TurnoverRate': 'daily',
        'TurnoverRateRW': '0p25',
        'TurnoverRateRM': '1',
        'TurnoverRateRMThree': '3',
        'TurnoverRateRMSix': '6',
        'TurnoverRateYTD': '0',
        'TurnoverRateRY': '12'
    }

    result_df = pd.DataFrame()

    for original_col, period in period_mapping.items():
        if original_col in df2.columns:
            # 计算当前period的排名
            temp_df = df2[['code', 'EndDate', original_col]].copy()
            temp_df['period'] = period
            temp_df['turnover_rate_rank_num'] = temp_df[original_col].rank(ascending=False, method='min')
            temp_df['turnover_rate_rank_all_num'] = temp_df[original_col].notna().sum()

            # 重命名原始列为value
            temp_df = temp_df.rename(columns={original_col: 'turnover_value'})

            # 合并到结果
            result_df = pd.concat([result_df, temp_df])

    # 4. 重置索引并筛选最终字段
    final_cols = ['code', 'EndDate', 'period', 'turnover_rate_rank_num', 'turnover_rate_rank_all_num']
    result_df = result_df[final_cols].reset_index(drop=True)
    logger.info(result_df.count())

    df = df1.merge(result_df, on=['code', 'EndDate', 'period'], how='outer')

    DbHandleUtil.save('index_indicators_ranking', df, 'zhijunfund', has_jsid=False)


if __name__ == '__main__':
    index_indicators_ranking()
