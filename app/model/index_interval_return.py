#! usr/bin/env python3
# -*- coding:utf-8 -*-

import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def write_db(df, EndDate):
    table_name = 'index_interval_return'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('zhijunfund')

        sql_del = f'''
        delete from index_interval_return where end_date = '{EndDate}'
        '''
        with engine.connect() as conn:
            conn.execute(sql_del)

        df.to_sql(table_name, engine, if_exists='append', index=False)

        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no data')


def index_interval_return():
    logger.info(f'index_interval_return ------------------------------------------------')

    engine = DbUtil.get_engine('zhijunfund')

    EndDate = pd.read_sql("""
    SELECT max( EndDate ) FROM index_indicators    
    """, engine).iloc[0, 0]

    df = pd.read_sql(f"""
    SELECT
        a.code AS secucode,
        a.EndDate AS end_date,
        a.interval_return AS interval_return_week,
        b.interval_return AS interval_return_1,
        c.interval_return AS interval_return_3,
        d.interval_return AS interval_return_6,
        l.interval_return AS interval_return_thisyear,
        e.interval_return AS interval_return_12,
        f.interval_return AS interval_return_24,
        g.interval_return AS interval_return_36,
        h.interval_return AS interval_return_60,
        i.interval_return AS interval_return_84,
        j.interval_return AS interval_return_120,
        k.interval_return AS interval_return_all 
    FROM
        index_indicators a
        LEFT JOIN index_indicators b ON a.CODE = b.CODE 
        AND b.EndDate = '{EndDate}'
        AND b.period = '1'
        LEFT JOIN index_indicators c ON a.CODE = c.CODE 
        AND c.EndDate = '{EndDate}'
        AND c.period = '3'
        LEFT JOIN index_indicators d ON a.CODE = d.CODE 
        AND d.EndDate = '{EndDate}'
        AND d.period = '6'
        LEFT JOIN index_indicators e ON a.CODE = e.CODE 
        AND e.EndDate = '{EndDate}'
        AND e.period = '12'
        LEFT JOIN index_indicators f ON a.CODE = f.CODE 
        AND f.EndDate = '{EndDate}'
        AND f.period = '24'
        LEFT JOIN index_indicators g ON a.CODE = g.CODE 
        AND g.EndDate = '{EndDate}' 
        AND g.period = '36'
        LEFT JOIN index_indicators h ON a.CODE = h.CODE 
        AND h.EndDate = '{EndDate}'
        AND h.period = '60'
        LEFT JOIN index_indicators i ON a.CODE = i.CODE 
        AND i.EndDate = '{EndDate}'
        AND i.period = '84'
        LEFT JOIN index_indicators j ON a.CODE = j.CODE 
        AND j.EndDate = '{EndDate}'
        AND j.period = '120'
        LEFT JOIN index_indicators k ON a.CODE = k.CODE 
        AND k.EndDate = '{EndDate}' 
        AND k.period = 'all'
        LEFT JOIN index_indicators l ON a.CODE = l.CODE 
        AND l.EndDate = '{EndDate}'
        AND l.period = '0' 
    WHERE
        a.EndDate = '{EndDate}'
        AND a.period = '0p25'
    """, engine)

    try:
        write_db(df, EndDate)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    index_interval_return()
