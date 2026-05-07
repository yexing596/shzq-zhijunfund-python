import datetime
import numpy as np
import polars as pl
import time

from flask import current_app

from app.common.log import logger


def save_mf_return_parquet(uri, path):
    # query = "select secucode,end_date,(exp(complex_log_return)-1)as complex_return, complex_log_return from mf_return"
    query = """
    select secucode,end_date,(exp(complex_log_return)-1)as complex_return, complex_log_return,complexnv,lag(complexnv, 1, NULL) over(PARTITION BY secucode ORDER BY end_date) AS complexnv_pre  from mf_return
UNION ALL 
select secucode,end_date,(exp(complex_log_return)-1)as complex_return, complex_log_return,complexnv,lag(complexnv, 1, NULL) over(PARTITION BY secucode ORDER BY end_date) AS complexnv_pre  from mf_mfreturn 
    """
    df = pl.read_sql(
        query, uri
    )
    # df = df.with_columns(
    #     [
    #         pl.col('secucode').alias("secucode"),
    #         pl.col('end_date').alias("end_date"),
    #         pl.col('complex_return').fill_null(np.nan).alias("complex_return"),
    #         pl.col('complex_log_return').fill_null(np.nan).alias("complex_log_return"),
    #     ]
    # )
    df = df.sort(
        [pl.col("secucode"), pl.col("end_date")],
        reverse=[False, False],
    )
    logger.info('read mf_return finish')
    df.write_parquet(path + "mf_return.snappy.parquet", compression='snappy')

def save_mf_convert_parquet(uri, path):
    query = """
        SELECT tt1.*,IF(tt2.innercode IS NULL,0,1) is_convert
        FROM
        (
        SELECT fi.SecuCode secucode, fi.InnerCode innercode 
        FROM fund_information fi 
        JOIN fund_type_orig ft 
        ON fi.SecuCode = ft.secucode
        WHERE fi.ListedState IN (1, 9)
        )tt1
        LEFT JOIN
        (
        SELECT InnerCode innercode FROM zhijunfund.fund_change_new WHERE IfJoin IN (1, 2)
        UNION 
        SELECT LastInnerCode innercode FROM zhijunfund.fund_change_new WHERE IfJoin IN (1, 2)	
        )tt2	
        ON tt1.innercode = tt2.innercode

    """
    df = pl.read_sql(
        query, uri
    )

    logger.info('read mf_convert finish')
    df.write_parquet(path + "mf_convert.snappy.parquet", compression='snappy')

def save_index_daily_quote_parquet(uri, path):
    query = """ 
                SELECT end_date,a.index_code,growth_rate,LOG(growth_rate+1) growth_rate_log ,CLOSE complexnv,preclose complexnv_pre 
                FROM index_daily_quote a
                INNER JOIN
                (
                SELECT index_code  FROM zhijunfund.`benchmark_index`
                UNION ALL 
                SELECT index_id index_code FROM zhijunfund.custom_index_basic_info
                )b
                ON a.index_code = b.index_code
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "index_daily_quote.snappy.parquet", compression='snappy')

def save_benchmark_daily_quote_parquet(uri, path):
    #query = "select end_date,index_code,growth_rate,log(growth_rate+1) growth_rate_log from index_daily_quote"
    # query = """
    #     SELECT mf.EndDate end_date,sc.SecuCode as index_code,mf.DailyBenchGR/100 growth_rate, log(mf.DailyBenchGR/100+1) growth_rate_log
    #     FROM jydb.MF_BenchmarkGrowthRate mf join jydb.SecuMain sc on mf.InnerCode =sc.InnerCode
    #     """

    query = """
          SELECT end_date,Secucode AS index_code,growth_rate,growth_rate_log 
            FROM
            (
                SELECT t1.end_date,t2.InnerCode,t4.Secucode,growth_rate,growth_rate_log
                ,ROW_NUMBER() over (PARTITION BY t1.end_date,t2.InnerCode  ORDER BY t3.orig_startdate DESC) AS num
                FROM
                (
                    SELECT 
                    EndDate end_date
                    ,InnerCode
                    ,DailyBenchGR/100 growth_rate
                    ,LOG(DailyBenchGR/100+1) growth_rate_log
                    FROM jydb.MF_BenchmarkGrowthRate 
                )t1
                LEFT JOIN
                (
                    SELECT InnerCode , LastInnerCode FROM zhijunfund.fund_change_new WHERE IfJoin IN (1, 2)
                    UNION 
                    SELECT InnerCode ,InnerCode LastInnerCode FROM zhijunfund.fund_information 	
                )t2
                ON t1.InnerCode = t2.LastInnerCode
                LEFT JOIN zhijunfund.fund_information t3
                ON t2.LastInnerCode = t3.InnerCode
                LEFT JOIN zhijunfund.fund_information t4
                ON t2.InnerCode = t4.InnerCode
                -- WHERE t2.InnerCode = 403425
            )a
            WHERE num = 1
          """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "benchmark_daily_quote.snappy.parquet", compression='snappy')

def save_end_date_parquet(uri, path):
    query = """
    select TradingDate end_date from QT_TradingDayNew  where 
    SecuMarket = 83
    AND IfTradingDay = 1
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("end_date")],
        reverse=[False],
    )
    # df = df.drop('index_code').drop('growth_rate_log').drop('growth_rate')
    df.write_parquet(path + "end_date.snappy.parquet", compression='snappy')

def save_end_date_all_parquet(uri,path):
    query = """
        select distinct end_date from mf_return  
        """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("end_date")],
        reverse=[False],
    )
    df.write_parquet(path + "end_date_all.snappy.parquet", compression='snappy')

def save_index_weekly_ret_parquet(uri, path):
    query = """
        SELECT a.index_code,end_date,`year`,`week` AS wm, weekly_return AS growth_rate, LOG(weekly_return+1) growth_rate_log  
        FROM index_weekly_ret a
        INNER JOIN
        (
        SELECT index_code  FROM zhijunfund.`benchmark_index`
        UNION ALL 
        SELECT index_id index_code FROM zhijunfund.custom_index_basic_info
        )b
        ON a.index_code = b.index_code  
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "index_weekly_ret.snappy.parquet", compression='snappy')

def save_benchmark_weekly_ret_parquet(uri, path):
    query = "select index_code,end_date,`year`,`week` as wm, weekly_return as growth_rate, log(weekly_return+1) growth_rate_log  from benchmark_weekly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "benchmark_weekly_ret.snappy.parquet", compression='snappy')



def save_index_yearly_ret_parquet(uri, path):
    query = """
        SELECT a.index_code,end_date,`year`, yearly_return AS growth_rate, LOG(yearly_return+1) growth_rate_log  
        FROM index_yearly_ret a
        INNER JOIN
        (
        SELECT index_code  FROM zhijunfund.`benchmark_index`
        UNION ALL 
        SELECT index_id index_code FROM zhijunfund.custom_index_basic_info
        )b
        ON a.index_code = b.index_code    
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "index_yearly_ret.snappy.parquet", compression='snappy')

def save_benchmark_yearly_ret_parquet(uri, path):
    query = "select index_code,end_date,`year`, yearly_return as growth_rate, log(yearly_return+1) growth_rate_log  from benchmark_yearly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "benchmark_yearly_ret.snappy.parquet", compression='snappy')

def save_index_quarterly_ret_parquet(uri, path):
    query = """
    SELECT a.index_code,end_date,`year`,`quarter` AS wm,quarterly_return AS growth_rate, LOG(quarterly_return+1) growth_rate_log 
    FROM index_quarterly_ret a
    INNER JOIN
    (
    SELECT index_code  FROM zhijunfund.`benchmark_index`
    UNION ALL 
    SELECT index_id index_code FROM zhijunfund.custom_index_basic_info
    )b
    ON a.index_code = b.index_code   
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "index_quarterly_ret.snappy.parquet", compression='snappy')

def save_benchmark_quarterly_ret_parquet(uri, path):
    query = "select index_code,end_date,`year`,`quarter` as wm,quarterly_return as growth_rate, log(quarterly_return+1) growth_rate_log from benchmark_quarterly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "benchmark_quarterly_ret.snappy.parquet", compression='snappy')


def save_index_monthly_ret_parquet(uri, path):
    query = """
        SELECT a.index_code,end_date,`year`,`month` AS wm,monthly_return AS growth_rate, LOG(monthly_return+1) growth_rate_log 
        FROM index_monthly_ret a
        INNER JOIN
        (
        SELECT index_code  FROM zhijunfund.`benchmark_index`
        UNION ALL 
        SELECT index_id index_code FROM zhijunfund.custom_index_basic_info
        )b
        ON a.index_code = b.index_code    
    """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "index_monthly_ret.snappy.parquet", compression='snappy')

def save_benchmark_monthly_ret_parquet(uri, path):
    query = "select index_code,end_date,`year`,`month` as wm,monthly_return as growth_rate, log(monthly_return+1) growth_rate_log from benchmark_monthly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("index_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "benchmark_monthly_ret.snappy.parquet", compression='snappy')

def save_mf_yearly_ret_parquet(uri, path):
    query = "select secucode,end_date,`year`,log(yearly_return+1) as complex_log_return," \
            " yearly_return as complex_return from mf_yearly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("secucode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "mf_yearly_ret.snappy.parquet", compression='snappy')

def save_mf_quarterly_ret_parquet(uri, path):
    query = "select secucode,end_date,`year`,`quarter` as wm, log(quarterly_return+1) as complex_log_return," \
            "quarterly_return as complex_return  from mf_quarterly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("secucode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "mf_quarterly_ret.snappy.parquet", compression='snappy')


def save_mf_monthly_ret_parquet(uri, path):
    query = "select secucode,end_date,`year`,`month` as wm, log(monthly_return+1) as complex_log_return ,monthly_return as complex_return from mf_monthly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("secucode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "mf_monthly_ret.snappy.parquet", compression='snappy')


def save_mf_weekly_ret_parquet(uri, path):
    query = "select secucode,end_date,`year`,`week` as wm,log(weekly_return+1)  as complex_log_return," \
            " weekly_return as complex_return  from mf_weekly_ret"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("secucode"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "mf_weekly_ret.snappy.parquet", compression='snappy')

def save_interest_parquet(uri, path):
    query = """
            SELECT *,POW(1+rate,1/250)-1 AS rate_daily ,POW(1+rate,1/52)-1 AS rate_weekly ,POW(1+rate,1/12)-1 AS rate_monthly FROM
            (
            SELECT 'deposit_1Y' AS interest_code ,InfoPublDate AS end_date,TimeDeposit1Y AS rate FROM jydb.Bond_RMBInterestRate 
            UNION 
            SELECT 'gb_10Y' AS interest_code , EndDate AS end_date,Yield AS rate FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity =10 
            UNION ALL
            SELECT 'gb_1Y' AS interest_code , EndDate AS end_date,Yield AS rate FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity =1 
            UNION ALL
            SELECT 'GC007' AS interest_code , EndDate AS end_date, GC007*0.01 AS rate FROM jydb.Bond_BaseRateReference WHERE GC007 IS NOT NULL 
            UNION ALL
            SELECT 'FR007' AS interest_code , EndDate AS end_date, FR007*0.01 AS rate FROM jydb.Bond_BaseRateReference WHERE FR007 IS NOT NULL  
            )a
            ORDER BY interest_code,end_date
            """
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("interest_code"), pl.col("end_date")],
        reverse=[False, False],
    )

    df.write_parquet(path + "mf_interest_ret.snappy.parquet", compression='snappy')

def save_stock_parquet(uri, path):
    query = "select code,date EndDate,close from stock_daily_quote"
    df = pl.read_sql(
        query, uri
    )
    df = df.sort(
        [pl.col("code"), pl.col("EndDate")],
        reverse=[False, False],
    )

    df.write_parquet(path + "stock_daily_quote.snappy.parquet", compression='snappy')

def save_stock_hk_parquet(uri_jydb, path):

    query = "select InnerCode code,TradingDay EndDate,ClosePrice close from QT_HKBefRehDQuote"
    df = pl.read_sql(
        query, uri_jydb
    )
    df = df.sort(
        [pl.col("code"), pl.col("EndDate")],
        reverse=[False, False],
    )

    df.write_parquet(path + "stock_hk_daily_quote.snappy.parquet", compression='snappy')


def save_parquet(request_id):
    logger.info('[taskId:%s] save_parquet' % (request_id))
    path = current_app.config.get('FILE_SAVE_PATH')
    url = current_app.config.get('SQLALCHEMY_BINDS')
    uri = url['zhijunfund'].replace("+mysqldb", "").replace("?charset=utf8", "")
    uri_jydb = url['jydb'].replace("+mysqldb", "").replace("?charset=utf8", "")
    start_dt = time.time()
    save_mf_return_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_return_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_mf_convert_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_convert_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_index_daily_quote_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_index_daily_quote_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_benchmark_daily_quote_parquet(uri_jydb, path)
    end_dt = time.time()
    logger.info('save_benchmark_daily_quote_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_end_date_parquet(uri_jydb, path)
    # save_end_date_all_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_end_date_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_index_weekly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_index_weekly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_benchmark_weekly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_benchmark_weekly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_index_monthly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_index_monthly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_benchmark_monthly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_benchmark_monthly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_index_yearly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_index_yearly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_benchmark_yearly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_benchmark_yearly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_mf_yearly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_yearly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_mf_monthly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_monthly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_mf_weekly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_weekly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_index_quarterly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_index_quarterly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_benchmark_quarterly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_benchmark_quarterly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_mf_quarterly_ret_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_mf_quarterly_ret_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_stock_parquet(uri, path)
    end_dt = time.time()
    logger.info('save_stock_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_stock_hk_parquet(uri_jydb, path)
    end_dt = time.time()
    logger.info('save_stock_hk_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    start_dt = time.time()
    save_interest_parquet(uri_jydb, path)
    end_dt = time.time()
    logger.info('save_interest_parquet 运行时间:%s毫秒' % ((end_dt - start_dt) * 1000))

    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(path + 'end_time.txt', 'w', encoding='utf-8') as f:
        f.write(now)

