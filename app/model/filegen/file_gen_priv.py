import datetime
import numpy as np
import polars as pl
import time

from flask import current_app

from app.common.log import logger

def save_pf_yearly_ret_parquet(uri, path):
    query = "select innercode, date as end_date,`year`,yearly_return_log as complex_log_return," \
            "yearly_return as complex_return ,complexnv,lag(complexnv, 1, NULL) over(PARTITION BY innercode ORDER BY date) AS complexnv_pre  from pf_yearly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("innercode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "pf_yearly_ret.snappy.parquet", compression='snappy')

def save_pf_quarterly_ret_parquet(uri, path):
    query = "select innercode, date as end_date,`year`,`quarter` as wm, quarterly_return_log as complex_log_return," \
            "quarterly_return as complex_return ,complexnv,lag(complexnv, 1, NULL) over(PARTITION BY innercode ORDER BY date) AS complexnv_pre  from pf_quarterly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("innercode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "pf_quarterly_ret.snappy.parquet", compression='snappy')


def save_pf_monthly_ret_parquet(uri, path):
    query = "select innercode, date as end_date,`year`,`month` as wm, monthly_return_log as complex_log_return ,complexnv ,lag(complexnv, 1, NULL) over(PARTITION BY innercode ORDER BY date) AS complexnv_pre from pf_monthly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("innercode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "pf_monthly_ret.snappy.parquet", compression='snappy')


def save_pf_weekly_ret_parquet(uri, path):
    query = "select innercode, date as end_date,`year`,`week` as wm,weekly_return_log  as complex_log_return," \
            " weekly_return as complex_return ,complexnv,lag(complexnv, 1, NULL) over(PARTITION BY innercode ORDER BY date) AS complexnv_pre from pf_weekly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("innercode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "pf_weekly_ret.snappy.parquet", compression='snappy')



def save_parquet_priv(request_id):
    logger.info('[taskId:%s] save_parquet' % (request_id))
    path = current_app.config.get('FILE_SAVE_PATH')
    url = current_app.config.get('SQLALCHEMY_BINDS')
    uri = url['priv_fund'].replace("+mysqldb", "").replace("?charset=utf8", "")
    #uri_jydb = url['jydb'].replace("+mysqldb", "").replace("?charset=utf8", "")


    start_dt = time.time()
    save_pf_yearly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_pf_yearly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_pf_quarterly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_pf_quarterly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_pf_monthly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_pf_monthly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_pf_weekly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_pf_weekly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(path + 'end_time.txt', 'w', encoding='utf-8') as f:
        f.write(now)

if __name__ == '__main__':
    path = r'D:/'
    uri = 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/priv_fund?charset=utf8'.replace("+mysqldb", "").replace("?charset=utf8", "")

    start_dt = time.time()
    save_pf_yearly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_pf_yearly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    import polars as pl
    pf_yearly_ret_df = pl.read_parquet(path+'/mf_weekly_ret.snappy.parquet')
    print(pf_yearly_ret_df)
    logger.info('结束')