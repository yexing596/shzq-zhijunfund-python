#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20250529 指数专区--股息增长率


def write_db(df):
    table_name = 'SHZQ_Index_DividendGR'
    n = len(df)
    logger.info(f'SHZQ_Index_DividendGR df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_Index_DividendGR delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_Index_DividendGR new_data write done')
    else:
        logger.info(f'SHZQ_Index_DividendGR no new_data')


def shzq_index_dividendgr():
    logger.info(f'shzq_index_dividendgr ------------------------------------------------')

    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
    select IndexCode IndexInnerCode,TradingDay,DividendRatio/100 DividendRatio from jydb.LC_IndexDerivative 
    where IndexCode in (select DISTINCT IndexInnerCode from jywinnet.SHZQ_IndexType_TracedIndex where IfLatest = 1)
    order by IndexCode,TradingDay desc    
    """
    df = pd.read_sql(sql, engine)
    df["TradingDay"] = pd.to_datetime(df["TradingDay"])
    df["Year"] = df["TradingDay"].dt.year

    max_date_rows = (
        df.sort_values("TradingDay", ascending=False)
        .groupby(["IndexInnerCode", "Year"], as_index=False)
        .first()  # 取每组 TradingDay 最大的行
    )

    max_date_rows["DividendGR"] = (
        max_date_rows.groupby("IndexInnerCode")["DividendRatio"]
        .pct_change()
    )

    result = max_date_rows.dropna(subset=["DividendGR"])

    df = result[["IndexInnerCode", "TradingDay", "Year", "DividendRatio", "DividendGR"]].rename(
        columns={"TradingDay": "EndDate"}
    )

    run_day = str(datetime.date.today())
    logger.info(f'run_day: {run_day}')

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_index_dividendgr()
