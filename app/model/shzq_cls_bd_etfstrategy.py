#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20240318 基金榜单-ETF策略调仓指令


def write_db(df):
    table_name = 'SHZQ_CLS_BD_ETFStrategy'
    n = len(df)
    logger.info(f'SHZQ_CLS_BD_ETFStrategy df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_CLS_BD_ETFStrategy old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_CLS_BD_ETFStrategy new_data write done')
    else:
        logger.info(f'SHZQ_CLS_BD_ETFStrategy no new_data')


def cls_bd_etfstrategy():
    logger.info(f'cls_bd_etfstrategy ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""SELECT DISTINCT
	a.PortfolioID AS StrategyID,
	a.PortfolioName AS StrategyName,
	b.InnerCode,
	a.SecuCode,
	a.EndDate,
	b.SecuAbbr,
	a.Weight
    FROM
        ETF_FundPortfolio a
    LEFT JOIN jydb.SecuMain b ON a.SecuCode = b.SecuCode
    AND b.SecuCategory IN (8, 13)
    where a.EndDate = CURDATE()
    """
    df = pd.read_sql(sql, engine)
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_etfstrategy()
