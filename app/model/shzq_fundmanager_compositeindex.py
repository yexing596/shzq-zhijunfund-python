#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from typing import Dict, List, Set
from dateutil.relativedelta import relativedelta
import re


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    sql = f'''
    select TradingDate 
    from jydb.QT_TradingDayNew 
    where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
    order by TradingDate limit {n}
    '''  # 升序，取最后一个日期
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month < 3:
        report_date = str(year-1) + '-12-31'
    elif month < 6:
        report_date = str(year) + '-03-31'
    elif month < 9:
        report_date = str(year) + '-06-30'
    else:
        report_date = str(year) + '-09-30'

    # 运行日期要求：季度结束后的第17个工作日
    date_target = get_trading_day_nth(report_date, 17)  # %Y-%m-%d
    logger.info(f'SHZQ_FundManagerCompositeIndex date_target: {date_target}')

    if run_day_str >= date_target:
        flag = True

    return flag, run_day_str, report_date


def write_db(df):
    table_name = 'SHZQ_FundManagerCompositeIndex'
    n = len(df)
    logger.info(f'SHZQ_FundManagerCompositeIndex df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_FundManagerCompositeIndex old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_FundManagerCompositeIndex new_data write done')
    else:
        logger.info(f'SHZQ_FundManagerCompositeIndex no new_data')


def read_data(report_date):
    engine = DbUtil.get_engine('jjpj')
    df = pd.read_sql(f"""
    select * from SHZQ_FundManagerCompositeIndex where EndDate = '{report_date}'
    """, engine)
    df['SpliceClass'].replace({'固收类': '固收型', '权益类': '权益型', '偏债混合类': '偏债混合'}, inplace=True)

    return df


def shzq_fundmanager_compositeindex():
    logger.info(f'SHZQ_FundManagerCompositeIndex ------------------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'SHZQ_FundManagerCompositeIndex flag: {flag} run_day: {run_day} report_date: {report_date}')

    if flag:
        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_fundmanager_compositeindex()
