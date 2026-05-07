import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from time import sleep
import datetime as dt

def get_max_ret_updatetime_priv(innercode, table_name):
    query = """
    select end_date, update_time
    from %s
    where update_time = (
    select max(update_time)
    from %s
    where innercode = %s)
    and innercode = %s
    order by end_date desc
    limit 1
    """ % (table_name, table_name, innercode, innercode)
    max_time = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    max_time = max_time[max_time['update_time'].notnull()]
    if not max_time.empty:
        max_updatetime = max_time['update_time'].iloc[0]
        end_date = max_time['end_date'].iloc[0]
    else:
        max_updatetime = None
        end_date = None
    return max_updatetime, end_date
def get_funds_priv():
    query = """
    SELECT fund_id FROM t_fund_info  where fund_id = 65 -- where fund_id = 301082
    -- in (SELECT DISTINCT innercode FROM priv_fund.`pf_weekly_ret_copy`) and fund_id >=580428
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    funds = funds[~funds['fund_id'].isnull()]
    return funds

def get_funds_priv_info(id,source):
    if source == 1:#id <100000000:
        query = """
        SELECT * FROM t_fund_info  where fund_id = {id} 
        """.format(id=id)
    elif source == 2:
        query = """
                SELECT a.*,b.innercode as fund_id,CONVERT(IFNULL(a.effectdate,"1990-01-01"),DATE) AS foundation_date FROM zyyx.t_fund_info_dx a
                INNER JOIN zyyx.t_fund_code_dx b
                ON a.prod_code= b.prod_code
                WHERE b.innercode = {id} 
                """.format(id=id)
    elif source == 3:
        query = """
        SELECT *,inception_date as foundation_date FROM priv_fund.pf_fund_info  where inner_code = {id} 
        """.format(id=id)
    funds = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    funds = funds[~funds['fund_id'].isnull()]
    return funds


def get_funds_priv_tmp():
    query = """
    SELECT fund_id FROM t_fund_info  where fund_id <= 2000-- where fund_id = 301082
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    funds = funds[~funds['fund_id'].isnull()]
    return funds
def get_priv_funds_weekly_return(innercodes, start, end):
    query = """
            SELECT * FROM priv_fund.pf_weekly_ret  where innerCode in ({innercodes}) 
            """.format(innercodes=','.join(str(innercode) for innercode in innercodes))

    start_sql = ""
    if start is not None:
        start_sql = " and date >= '{start}'".format(start=start)

    end_sql = ""
    if end is not None:
        end_sql = " and date <= '{end}'" .format(end=end)

    query = query + start_sql + end_sql + "order by date"
    while True:
        try:
            funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
            #funds_return = funds_return[~funds_return['fund_id'].isnull()]
            return funds_return
        except Exception as e:
            print(f"数据库连接失败: {e}")
            #if retries == 0:  # 如果已经尝试了足够的次数
            #    raise Exception("重试耗尽，仍无法连接到数据库") from e
            #retries -= 1  # 减少剩余尝试次数
            sleep(60)  # 等待一段时间后重试

def get_priv_funds_index_weekly_return(innercode, start, end):
    query = """
            SELECT * FROM priv_fund.pf_index_weekly_quote  where index_code = '{innercode}'
            """.format(innercode=innercode)

    start_sql = ""
    if start is not None:
        start_sql = " and end_date >= '{start}'".format(start=start)

    end_sql = ""
    if end is not None:
        end_sql = " and end_date <= '{end}'" .format(end=end)

    query = query + start_sql + end_sql + "order by end_date"
    while True:
        try:
            funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
            #funds_return = funds_return[~funds_return['fund_id'].isnull()]
            return funds_return
        except Exception as e:
            print(f"数据库连接失败: {e}")
            #if retries == 0:  # 如果已经尝试了足够的次数
            #    raise Exception("重试耗尽，仍无法连接到数据库") from e
            #retries -= 1  # 减少剩余尝试次数
            sleep(60)  # 等待一段时间后重试

def get_priv_funds_sub_return(code, end):
    query = """
            SELECT a.* 
            ,interval_return_week
            ,interval_return_1
            ,interval_return_3
            ,interval_return_6
            ,interval_return_thisyear
            ,interval_return_12
            ,interval_return_24
            ,interval_return_36
            ,interval_return_60
            ,interval_return_84
            ,interval_return_120
            ,interval_return_all
            FROM  
            (
                SELECT index_code,end_date,innercode FROM pf_index_sample WHERE index_code = '{code}'
                AND end_date = (SELECT MAX(end_date) FROM pf_index_sample WHERE index_code = '{code}' AND end_date<='{end}')
            )a
            LEFT JOIN 
            (
                -- SELECT innercode,complexnv,weekly_return FROM pf_weekly_ret WHERE source =3 AND DATE = 'end'
                SELECT *
                FROM pf_interval_return
                WHERE source =3 AND end_date = '{end}' AND category = 1 
            )b 
            ON a.innercode = b.innercode
            """.format(code=code,end=end)

    while True:
        try:
            funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
            #funds_return = funds_return[~funds_return['fund_id'].isnull()]
            return funds_return
        except Exception as e:
            print(f"数据库连接失败: {e}")
            #if retries == 0:  # 如果已经尝试了足够的次数
            #    raise Exception("重试耗尽，仍无法连接到数据库") from e
            #retries -= 1  # 减少剩余尝试次数
            sleep(60)  # 等待一段时间后重试


def get_priv_funds_sub_return_exclude():
    try:
        query =  """
            SELECT distinct innercode  FROM pf_weekly_ret where source = 3 and abs(weekly_return)>=1
            """
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        innercode_exclude = data["innercode"].tolist()
        return innercode_exclude
    except Exception as e:
        return []

def get_priv_funds_sub_return_yearly(code, end):
    year = end[:4]
    query = """
            SELECT a.* ,b.*
            FROM  
            (
                SELECT index_code,end_date,innercode FROM pf_index_sample WHERE index_code = '{code}'
                AND end_date = (SELECT MAX(end_date) FROM pf_index_sample WHERE index_code = '{code}' AND end_date<='{end}')
            )a
            LEFT JOIN 
            (
                SELECT innercode,complexnv,yearly_return FROM pf_yearly_ret WHERE source =3 AND year = {year}
            )b 
            ON a.innercode = b.innercode
            WHERE yearly_return IS NOT NULL
            """.format(code=code,end=end,year=year)

    while True:
        try:
            funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
            #funds_return = funds_return[~funds_return['fund_id'].isnull()]
            return funds_return
        except Exception as e:
            print(f"数据库连接失败: {e}")
            #if retries == 0:  # 如果已经尝试了足够的次数
            #    raise Exception("重试耗尽，仍无法连接到数据库") from e
            #retries -= 1  # 减少剩余尝试次数
            sleep(60)  # 等待一段时间后重试

def get_fund_class_index_return(category,class_type,start_date, end_date, source=3):
    if source == 2:
        source = 3
    query = """
            SELECT * FROM pf_class_index  where category = {category} 
            AND class_type = '{class_type}'
            AND date >= '{start}'
            AND date <= '{end}'
            AND source = {source}
            """.format(category=category,class_type=class_type,start=start_date,end=end_date,source=source)

    funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    #funds_return = funds_return[~funds_return['fund_id'].isnull()]
    return funds_return

def get_pivot_index_return_pri(edate):
    year_1 = int(str(edate)[:4]) - 1
    query = """
            SELECT a.*
              ,b.interval_return_year_1
              ,b.interval_return_year_2
              ,b.interval_return_year_3
              ,b.interval_return_year_4
              ,b.interval_return_year_5
              FROM
              (
                  SELECT 
                  CODE
                  ,end_date
                  ,MAX(CASE WHEN period = 'week' THEN interval_return END) AS interval_return_week
                  ,MAX(CASE WHEN period = '1' THEN interval_return END) AS interval_return_1
                  ,MAX(CASE WHEN period = '3' THEN interval_return END) AS interval_return_3
                  ,MAX(CASE WHEN period = '6' THEN interval_return END) AS interval_return_6
                  ,MAX(CASE WHEN period = 'thisyear' THEN interval_return END) AS interval_return_thisyear
                  ,MAX(CASE WHEN period = '12' THEN interval_return END) AS interval_return_12
                  ,MAX(CASE WHEN period = '24' THEN interval_return END) AS interval_return_24
                  ,MAX(CASE WHEN period = '36' THEN interval_return END) AS interval_return_36
                  ,MAX(CASE WHEN period = '60' THEN interval_return END) AS interval_return_60
                  ,MAX(CASE WHEN period = '84' THEN interval_return END) AS interval_return_84
                  ,MAX(CASE WHEN period = '120' THEN interval_return END) AS interval_return_120
                  ,MAX(CASE WHEN period = 'all' THEN interval_return END) AS interval_return_all
                  FROM `pf_index_indicators` WHERE end_date = '{edate}' AND is_annual=0
                  GROUP BY CODE,end_date
              )a
              LEFT JOIN
              (
                  SELECT 
                  CODE
                  ,MAX(CASE WHEN YEAR = {year_1} THEN interval_return END) AS interval_return_year_1
                  ,MAX(CASE WHEN YEAR = {year_2} THEN interval_return END) AS interval_return_year_2
                  ,MAX(CASE WHEN YEAR = {year_3} THEN interval_return END) AS interval_return_year_3
                  ,MAX(CASE WHEN YEAR = {year_4} THEN interval_return END) AS interval_return_year_4
                  ,MAX(CASE WHEN YEAR = {year_5} THEN interval_return END) AS interval_return_year_5
                  FROM `pf_index_indicators` WHERE is_annual=1 AND period = 'year'
                  GROUP BY CODE
              )b
              ON a.code = b.code
            """.format(edate=edate,year_1=year_1,year_2=year_1-1,year_3=year_1-2,year_4=year_1-3,year_5=year_1-4)

    ret = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return ret

def get_priv_funds_monthly_return(innercodes, start, end):
    query = """
                SELECT * FROM pf_monthly_ret  where innerCode in ({innercodes}) 
                """.format(innercodes=','.join(str(innercode) for innercode in innercodes))

    start_sql = ""
    if start is not None:
        start_sql = " and date >= '{start}'".format(start=start)

    end_sql = ""
    if end is not None:
        start_sql = " and date <= '{end}'".format(end=end)

    query = query + start_sql + end_sql

    funds_return = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return funds_return

def get_funds_by_codes_priv(fund_secucodes):
    query = """
    SELECT fund_id FROM t_fund_info
    WHERE fund_id in %s
    """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    funds = funds[~funds['fund_id'].isnull()]
    return funds

def get_fund_priv_yearly_return(start_id,end_id):
    query = """
        SELECT * FROM
        (
            SELECT 
            a.innercode
            -- ,a.date
            ,STR_TO_DATE(CONCAT(YEAR(a.date),'-12-31'),'%Y-%m-%d') as date
            ,b.end_date
            ,a.year_t AS YEAR
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS yearly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS yearly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_yearly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_yearly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
		SELECT t1.innercode, t2.date,t2.year_t ,t3.week_total FROM
		(
			SELECT fund_id innercode
			,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
			,LAST_DAY(MAX(statistic_date)) end_date
			FROM zyyx.t_fund_nv_data_zyyx
			-- WHERE fund_id <=100 
			WHERE fund_id >= {start_id} and fund_id < {end_id}
			GROUP BY fund_id
		)t1
		LEFT JOIN
		(
			  SELECT DATE, year_t  FROM
			  (  
			   SELECT LAST_DAY(TradingDate) DATE
			   ,YEAR(TradingDate) year_t
			   ,row_number() OVER (PARTITION BY YEAR(TradingDate)  ORDER BY TradingDate DESC ) num
		           FROM jydb.QT_TradingDayNew
			   WHERE TradingDate >= '1990-01-01'
			   AND TradingDate <= '2024-04-19'
			   AND IfTradingDay = 1
			   AND SecuMarket = 83
			   ORDER BY TradingDate 
			  )t1 WHERE num =1
		)t2  
		ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '2024-04-19'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t
		)t3
		ON t2.year_t = t3.year_t 
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY fund_id, YEAR(statistic_date)  ORDER BY fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx
                    -- WHERE fund_id <=100
                    WHERE fund_id >= {start_id} and fund_id < {end_id}
                    ORDER BY fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year 
            LEFT JOIN
            (
		SELECT innercode,YEAR(DATE) YEAR,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret  
		-- WHERE innercode <=100
		WHERE innercode >= {start_id} and innercode < {end_id}
		GROUP BY innercode,YEAR(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year 
        )tt
        WHERE complexnv IS NOT NULL
        """.format(start_id=start_id, end_id=end_id)

    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_yearly_return_update(start_date,end_date):
    query = """
        SELECT * FROM
        (
            SELECT 
            a.innercode
            -- ,a.date
            ,STR_TO_DATE(CONCAT(YEAR(a.date),'-12-31'),'%Y-%m-%d') as date
            ,b.end_date
            ,a.year_t AS YEAR
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS yearly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS yearly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_yearly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_yearly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
		SELECT t1.innercode, t2.date,t2.year_t ,t3.week_total FROM
		(
			SELECT a.fund_id innercode
			,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
			,LAST_DAY(MAX(statistic_date)) end_date
			FROM zyyx.t_fund_nv_data_zyyx a
			INNER JOIN
            (
                SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
            )b
            ON a.fund_id = b.fund_id
			GROUP BY a.fund_id
		)t1
		LEFT JOIN
		(
			  SELECT DATE, year_t  FROM
			  (  
			   SELECT LAST_DAY(TradingDate) DATE
			   ,YEAR(TradingDate) year_t
			   ,row_number() OVER (PARTITION BY YEAR(TradingDate)  ORDER BY TradingDate DESC ) num
		           FROM jydb.QT_TradingDayNew
			   WHERE TradingDate >= '1990-01-01'
			   AND TradingDate <= '{end_date}'
			   AND IfTradingDay = 1
			   AND SecuMarket = 83
			   ORDER BY TradingDate 
			  )t1 WHERE num =1
		)t2  
		ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '{end_date}'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t
		)t3
		ON t2.year_t = t3.year_t 
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year 
            LEFT JOIN
            (
                SELECT innercode,YEAR(DATE) YEAR,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                -- WHERE innercode <=100
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                )b
                ON a.innercode = b.fund_id
                GROUP BY innercode,YEAR(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year 
        )tt
        WHERE complexnv IS NOT NULL
        """.format(start_date=start_date, end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_yearly_return_update_batch(start_date,end_date,start_id,end_id):
    query = """
        SELECT * FROM
        (
            SELECT 
            a.innercode
            -- ,a.date
            ,STR_TO_DATE(CONCAT(YEAR(a.date),'-12-31'),'%Y-%m-%d') as date
            ,b.end_date
            ,a.year_t AS YEAR
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS yearly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS yearly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_yearly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_yearly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
		SELECT t1.innercode, t2.date,t2.year_t ,t3.week_total FROM
		(
			SELECT a.fund_id innercode
			,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
			,LAST_DAY(MAX(statistic_date)) end_date
			FROM zyyx.t_fund_nv_data_zyyx a
			INNER JOIN
            (
                SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
            )b
            ON a.fund_id = b.fund_id
			GROUP BY a.fund_id
		)t1
		LEFT JOIN
		(
			  SELECT DATE, year_t  FROM
			  (  
			   SELECT LAST_DAY(TradingDate) DATE
			   ,YEAR(TradingDate) year_t
			   ,row_number() OVER (PARTITION BY YEAR(TradingDate)  ORDER BY TradingDate DESC ) num
		           FROM jydb.QT_TradingDayNew
			   WHERE TradingDate >= '1990-01-01'
			   AND TradingDate <= '{end_date}'
			   AND IfTradingDay = 1
			   AND SecuMarket = 83
			   ORDER BY TradingDate 
			  )t1 WHERE num =1
		)t2  
		ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '{end_date}'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t
		)t3
		ON t2.year_t = t3.year_t 
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year 
            LEFT JOIN
            (
                SELECT innercode,YEAR(DATE) YEAR,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                -- WHERE innercode <=100
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                )b
                ON a.innercode = b.fund_id
                GROUP BY innercode,YEAR(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year 
        )tt
        WHERE complexnv IS NOT NULL
        """.format(start_date=start_date, end_date=end_date, start_id=start_id, end_id=end_id)

    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_yearly_return_dx(end_date):
    query = """
        SELECT * FROM
        (
            SELECT 
            a.innercode
            -- ,a.date
            ,STR_TO_DATE(CONCAT(YEAR(a.date),'-12-31'),'%Y-%m-%d') as date
            ,b.end_date
            ,a.year_t AS YEAR
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS yearly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS yearly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_yearly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_yearly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            ,2 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t3.week_total FROM
                (
                    SELECT innercode
                    ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(price_date)) end_date
                    FROM priv_fund.pf_nav_re_dx
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       ,YEAR(TradingDate) year_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
                LEFT JOIN
                (
                    SELECT year_t,COUNT(DISTINCT WEEK) week_total  FROM
                    (  
                        SELECT TradingDate DATE
                        ,YEARWEEK(TradingDate,1) year_week
                        ,YEAR(TradingDate) year_t
                        ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                        ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                        FROM jydb.QT_TradingDayNew
                        WHERE TradingDate >= '1990-01-01'
                        AND TradingDate <= '{end_date}'
                        AND IfTradingDay = 1
                        AND SecuMarket = 83
                        ORDER BY TradingDate 
                    )t1 WHERE num =1
                    GROUP BY year_t
                )t3
                ON t2.year_t = t3.year_t 
                ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEAR(price_date) start_year
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEAR(price_date)  ORDER BY innercode,price_date DESC) num
                    FROM 
                    priv_fund.pf_nav_re_dx 
                    ORDER BY innercode,price_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year 
            LEFT JOIN
            (
                SELECT a.innercode,YEAR(DATE) YEAR,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                -- WHERE innercode <=100
                INNER JOIN
                (
                    SELECT DISTINCT innercode FROM priv_fund.pf_nav_re_dx
                )b
                ON a.innercode = b.innercode
                GROUP BY innercode,YEAR(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year 
        )tt
        WHERE complexnv IS NOT NULL
        """.format(end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_yearly_return_pj(end_date):
    query = """
        SELECT * FROM
        (
            SELECT 
            a.innercode
            -- ,a.date
            ,STR_TO_DATE(CONCAT(YEAR(a.date),'-12-31'),'%Y-%m-%d') as date
            ,b.end_date
            ,a.year_t AS YEAR
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS yearly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS yearly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_yearly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_yearly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            ,3 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t3.week_total FROM
                (
                    SELECT innercode
                    ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(price_date)) end_date
                    FROM priv_fund.pf_nav_re a
                    WHERE innercode IS NOT NULL
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       ,YEAR(TradingDate) year_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON (t2.date >=t1.start_date AND t2.date <=t1.end_date) or (t2.date >=t1.start_date AND t2.date >=t1.end_date)
                LEFT JOIN
                (
                    SELECT year_t,COUNT(DISTINCT WEEK) week_total  FROM
                    (  
                        SELECT TradingDate DATE
                        ,YEARWEEK(TradingDate,1) year_week
                        ,YEAR(TradingDate) year_t
                        ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                        ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                        FROM jydb.QT_TradingDayNew
                        WHERE TradingDate >= '1990-01-01'
                        AND TradingDate <= '{end_date}'
                        AND IfTradingDay = 1
                        AND SecuMarket = 83
                        ORDER BY TradingDate 
                    )t1 WHERE num =1
                    GROUP BY year_t
                )t3
                ON t2.year_t = t3.year_t 
                ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEAR(price_date) start_year
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEAR(price_date)  ORDER BY innercode,price_date DESC) num
                    FROM priv_fund.pf_nav_re
                    WHERE innercode IS NOT NULL
                    ORDER BY innercode,price_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year 
            LEFT JOIN
            (
                SELECT a.innercode,YEAR(DATE) YEAR,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                INNER JOIN
                (
                    SELECT DISTINCT innercode FROM priv_fund.pf_nav_re WHERE innercode IS NOT NULL 
                )b
                ON a.innercode = b.innercode
                GROUP BY innercode,YEAR(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year 
        )tt
        WHERE complexnv IS NOT NULL
        """.format(end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data


def get_fund_priv_quarterly_return(start_id,end_id):
    query = """
        SELECT * FROM
            (
                SELECT 
                a.innercode
                -- ,a.date
                ,LAST_DAY(MAKEDATE(EXTRACT(YEAR FROM a.date),1) + INTERVAL QUARTER(a.date)*3-1 MONTH) AS date
                ,b.end_date
                ,a.year_t AS YEAR
                ,a.quarter_t AS QUARTER
                ,b.complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS quarterly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS quarterly_return_log
                ,b.unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_quarterly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_quarterly_return_log
                ,c.week week_num
                ,a.week_total
                ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
                FROM
                (
            SELECT t1.innercode, t2.date,t2.year_t ,t2.quarter_t ,t3.week_total FROM
            (
                SELECT fund_id innercode
                ,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
                ,LAST_DAY(MAX(statistic_date)) end_date
                FROM zyyx.t_fund_nv_data_zyyx
                -- WHERE fund_id <=100 
                WHERE fund_id >= {start_id} and fund_id < {end_id}
                GROUP BY fund_id
            )t1
            LEFT JOIN
            (
                  SELECT DATE, year_t,quarter_t  FROM
                  (  
                   SELECT LAST_DAY(TradingDate) DATE
                   ,YEAR(TradingDate) year_t
                   ,QUARTER(TradingDate) quarter_t
                   ,row_number() OVER (PARTITION BY YEAR(TradingDate),QUARTER(TradingDate)  ORDER BY TradingDate DESC ) num
                       FROM jydb.QT_TradingDayNew
                   WHERE TradingDate >= '1990-01-01'
                   AND TradingDate <= '2024-04-19'
                   AND IfTradingDay = 1
                   AND SecuMarket = 83
                   ORDER BY TradingDate 
                  )t1 WHERE num =1
            )t2  
            ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
            LEFT JOIN
            (
                SELECT year_t,quarter_t,COUNT(DISTINCT WEEK) week_total  FROM
                (  
                    SELECT TradingDate DATE
                    ,YEARWEEK(TradingDate,1) year_week
                    ,YEAR(TradingDate) year_t
                    ,QUARTER(TradingDate) quarter_t
                    ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                    ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                    FROM jydb.QT_TradingDayNew
                    WHERE TradingDate >= '1990-01-01'
                    AND TradingDate <= '2024-04-19'
                    AND IfTradingDay = 1
                    AND SecuMarket = 83
                    ORDER BY TradingDate 
                )t1 WHERE num =1
                GROUP BY year_t,quarter_t
            )t3
            ON t2.year_t = t3.year_t AND t2.quarter_t = t3.quarter_t
            ORDER BY t1.innercode, t2.date
                )a
                LEFT JOIN
                (
                    SELECT * FROM
                    (
                        SELECT fund_id innercode
                        ,statistic_date end_date
                        ,YEAR(statistic_date) start_year
                        ,QUARTER(statistic_date) start_quarter
                        ,nav AS unitnv
                        ,swanav AS complexnv
                        ,row_number() OVER (PARTITION BY fund_id, YEAR(statistic_date),QUARTER(statistic_date)  ORDER BY fund_id,statistic_date DESC) num
                        FROM zyyx.t_fund_nv_data_zyyx
                        -- WHERE fund_id <=100
                        WHERE fund_id >= {start_id} and fund_id < {end_id}
                        ORDER BY fund_id,statistic_date
                    )t1
                    WHERE num = 1
                )b
                ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.quarter_t = b.start_quarter
                LEFT JOIN
                (
            SELECT innercode,YEAR(DATE) YEAR,QUARTER(DATE) QUARTER,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret  
            -- WHERE innercode <=100
            WHERE innercode >= {start_id} and innercode < {end_id}
            GROUP BY innercode,YEAR(DATE),QUARTER(DATE)
                )c
                ON a.innercode = c.innercode AND a.year_t = c.year AND a.quarter_t = c.quarter
            )tt
            WHERE complexnv IS NOT NULL 

            """.format(start_id=start_id, end_id=end_id)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_quarterly_return_update(start_date,end_date):
    query = """
        SELECT * FROM
            (
                SELECT 
                a.innercode
                -- ,a.date
                ,LAST_DAY(MAKEDATE(EXTRACT(YEAR FROM a.date),1) + INTERVAL QUARTER(a.date)*3-1 MONTH) AS date
                ,b.end_date
                ,a.year_t AS YEAR
                ,a.quarter_t AS QUARTER
                ,b.complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS quarterly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS quarterly_return_log
                ,b.unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_quarterly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_quarterly_return_log
                ,c.week week_num
                ,a.week_total
                ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
                FROM
                (
            SELECT t1.innercode, t2.date,t2.year_t ,t2.quarter_t ,t3.week_total FROM
            (
                SELECT a.fund_id innercode
                ,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
                ,LAST_DAY(MAX(statistic_date)) end_date
                FROM zyyx.t_fund_nv_data_zyyx a
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                )b
                ON a.fund_id = b.fund_id
                GROUP BY a.fund_id
            )t1
            LEFT JOIN
            (
                  SELECT DATE, year_t,quarter_t  FROM
                  (  
                   SELECT LAST_DAY(TradingDate) DATE
                   ,YEAR(TradingDate) year_t
                   ,QUARTER(TradingDate) quarter_t
                   ,row_number() OVER (PARTITION BY YEAR(TradingDate),QUARTER(TradingDate)  ORDER BY TradingDate DESC ) num
                       FROM jydb.QT_TradingDayNew
                   WHERE TradingDate >= '1990-01-01'
                   AND TradingDate <= '{end_date}'
                   AND IfTradingDay = 1
                   AND SecuMarket = 83
                   ORDER BY TradingDate 
                  )t1 WHERE num =1
            )t2  
            ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
            LEFT JOIN
            (
                SELECT year_t,quarter_t,COUNT(DISTINCT WEEK) week_total  FROM
                (  
                    SELECT TradingDate DATE
                    ,YEARWEEK(TradingDate,1) year_week
                    ,YEAR(TradingDate) year_t
                    ,QUARTER(TradingDate) quarter_t
                    ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                    ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                    FROM jydb.QT_TradingDayNew
                    WHERE TradingDate >= '1990-01-01'
                    AND TradingDate <= '{end_date}'
                    AND IfTradingDay = 1
                    AND SecuMarket = 83
                    ORDER BY TradingDate 
                )t1 WHERE num =1
                GROUP BY year_t,quarter_t
            )t3
            ON t2.year_t = t3.year_t AND t2.quarter_t = t3.quarter_t
            ORDER BY t1.innercode, t2.date
                )a
                LEFT JOIN
                (
                    SELECT * FROM
                    (
                        SELECT a.fund_id innercode
                        ,statistic_date end_date
                        ,YEAR(statistic_date) start_year
                        ,QUARTER(statistic_date) start_quarter
                        ,nav AS unitnv
                        ,swanav AS complexnv
                        ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date),QUARTER(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                        FROM zyyx.t_fund_nv_data_zyyx a
                        INNER JOIN
                        (
                            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                        )b
                        ON a.fund_id = b.fund_id
                        ORDER BY a.fund_id,statistic_date
                    )t1
                    WHERE num = 1
                )b
                ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.quarter_t = b.start_quarter
                LEFT JOIN
                (
                    SELECT innercode,YEAR(DATE) YEAR,QUARTER(DATE) QUARTER,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                    INNER JOIN
                    (
                        SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.innercode = b.fund_id
                    GROUP BY innercode,YEAR(DATE),QUARTER(DATE)
                )c
                ON a.innercode = c.innercode AND a.year_t = c.year AND a.quarter_t = c.quarter
            )tt
            WHERE complexnv IS NOT NULL 

            """.format(start_date=start_date, end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_quarterly_return_update_batch(start_date,end_date,start_id,end_id):
    query = """
        SELECT * FROM
            (
                SELECT 
                a.innercode
                -- ,a.date
                ,LAST_DAY(MAKEDATE(EXTRACT(YEAR FROM a.date),1) + INTERVAL QUARTER(a.date)*3-1 MONTH) AS date
                ,b.end_date
                ,a.year_t AS YEAR
                ,a.quarter_t AS QUARTER
                ,b.complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS quarterly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS quarterly_return_log
                ,b.unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_quarterly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_quarterly_return_log
                ,c.week week_num
                ,a.week_total
                ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
                FROM
                (
            SELECT t1.innercode, t2.date,t2.year_t ,t2.quarter_t ,t3.week_total FROM
            (
                SELECT a.fund_id innercode
                ,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
                ,LAST_DAY(MAX(statistic_date)) end_date
                FROM zyyx.t_fund_nv_data_zyyx a
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                )b
                ON a.fund_id = b.fund_id
                GROUP BY a.fund_id
            )t1
            LEFT JOIN
            (
                  SELECT DATE, year_t,quarter_t  FROM
                  (  
                   SELECT LAST_DAY(TradingDate) DATE
                   ,YEAR(TradingDate) year_t
                   ,QUARTER(TradingDate) quarter_t
                   ,row_number() OVER (PARTITION BY YEAR(TradingDate),QUARTER(TradingDate)  ORDER BY TradingDate DESC ) num
                       FROM jydb.QT_TradingDayNew
                   WHERE TradingDate >= '1990-01-01'
                   AND TradingDate <= '{end_date}'
                   AND IfTradingDay = 1
                   AND SecuMarket = 83
                   ORDER BY TradingDate 
                  )t1 WHERE num =1
            )t2  
            ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
            LEFT JOIN
            (
                SELECT year_t,quarter_t,COUNT(DISTINCT WEEK) week_total  FROM
                (  
                    SELECT TradingDate DATE
                    ,YEARWEEK(TradingDate,1) year_week
                    ,YEAR(TradingDate) year_t
                    ,QUARTER(TradingDate) quarter_t
                    ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                    ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                    FROM jydb.QT_TradingDayNew
                    WHERE TradingDate >= '1990-01-01'
                    AND TradingDate <= '{end_date}'
                    AND IfTradingDay = 1
                    AND SecuMarket = 83
                    ORDER BY TradingDate 
                )t1 WHERE num =1
                GROUP BY year_t,quarter_t
            )t3
            ON t2.year_t = t3.year_t AND t2.quarter_t = t3.quarter_t
            ORDER BY t1.innercode, t2.date
                )a
                LEFT JOIN
                (
                    SELECT * FROM
                    (
                        SELECT a.fund_id innercode
                        ,statistic_date end_date
                        ,YEAR(statistic_date) start_year
                        ,QUARTER(statistic_date) start_quarter
                        ,nav AS unitnv
                        ,swanav AS complexnv
                        ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date),QUARTER(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                        FROM zyyx.t_fund_nv_data_zyyx a
                        INNER JOIN
                        (
                            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                        )b
                        ON a.fund_id = b.fund_id
                        ORDER BY a.fund_id,statistic_date
                    )t1
                    WHERE num = 1
                )b
                ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.quarter_t = b.start_quarter
                LEFT JOIN
                (
                    SELECT innercode,YEAR(DATE) YEAR,QUARTER(DATE) QUARTER,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                    INNER JOIN
                    (
                        SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.innercode = b.fund_id
                    GROUP BY innercode,YEAR(DATE),QUARTER(DATE)
                )c
                ON a.innercode = c.innercode AND a.year_t = c.year AND a.quarter_t = c.quarter
            )tt
            WHERE complexnv IS NOT NULL 

            """.format(start_date=start_date, end_date=end_date, start_id=start_id, end_id=end_id)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_quarterly_return_dx(end_date):
    query = """
        SELECT * FROM
            (
                SELECT 
                a.innercode
                -- ,a.date
                ,LAST_DAY(MAKEDATE(EXTRACT(YEAR FROM a.date),1) + INTERVAL QUARTER(a.date)*3-1 MONTH) AS date
                ,b.end_date
                ,a.year_t AS YEAR
                ,a.quarter_t AS QUARTER
                ,b.complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS quarterly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS quarterly_return_log
                ,b.unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_quarterly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_quarterly_return_log
                ,c.week week_num
                ,a.week_total
                ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
                ,2 AS source
                FROM
                (
                    SELECT t1.innercode, t2.date,t2.year_t ,t2.quarter_t ,t3.week_total FROM
                    (
                        SELECT innercode
                        ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                        ,LAST_DAY(MAX(price_date)) end_date
                        FROM priv_fund.pf_nav_re_dx
                        GROUP BY innercode
                    )t1
                    LEFT JOIN
                    (
                          SELECT DATE, year_t,quarter_t  FROM
                          (  
                           SELECT LAST_DAY(TradingDate) DATE
                           ,YEAR(TradingDate) year_t
                           ,QUARTER(TradingDate) quarter_t
                           ,row_number() OVER (PARTITION BY YEAR(TradingDate),QUARTER(TradingDate)  ORDER BY TradingDate DESC ) num
                               FROM jydb.QT_TradingDayNew
                           WHERE TradingDate >= '1990-01-01'
                           AND TradingDate <= '{end_date}'
                           AND IfTradingDay = 1
                           AND SecuMarket = 83
                           ORDER BY TradingDate 
                          )t1 WHERE num =1
                    )t2  
                    ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
                    LEFT JOIN
                    (
                        SELECT year_t,quarter_t,COUNT(DISTINCT WEEK) week_total  FROM
                        (  
                            SELECT TradingDate DATE
                            ,YEARWEEK(TradingDate,1) year_week
                            ,YEAR(TradingDate) year_t
                            ,QUARTER(TradingDate) quarter_t
                            ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                            ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                            FROM jydb.QT_TradingDayNew
                            WHERE TradingDate >= '1990-01-01'
                            AND TradingDate <= '{end_date}'
                            AND IfTradingDay = 1
                            AND SecuMarket = 83
                            ORDER BY TradingDate 
                        )t1 WHERE num =1
                        GROUP BY year_t,quarter_t
                    )t3
                    ON t2.year_t = t3.year_t AND t2.quarter_t = t3.quarter_t
                    ORDER BY t1.innercode, t2.date
                )a
                LEFT JOIN
                (
                    SELECT * FROM
                    (
                        SELECT innercode
                        ,price_date end_date
                        ,YEAR(price_date) start_year
                        ,QUARTER(price_date) start_quarter
                        ,nav AS unitnv
                        ,nav_restored AS complexnv
                        ,row_number() OVER (PARTITION BY innercode, YEAR(price_date),QUARTER(price_date)  ORDER BY innercode,price_date DESC) num
                        FROM 
                        priv_fund.pf_nav_re_dx 
                        ORDER BY innercode,price_date
                    )t1
                    WHERE num = 1
                )b
                ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.quarter_t = b.start_quarter
                LEFT JOIN
                (
                    SELECT a.innercode,YEAR(DATE) YEAR,QUARTER(DATE) QUARTER,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                    INNER JOIN
                    (
                        SELECT DISTINCT innercode FROM priv_fund.pf_nav_re_dx 
                    )b
                    ON a.innercode = b.innercode
                    GROUP BY innercode,YEAR(DATE),QUARTER(DATE)
                )c
                ON a.innercode = c.innercode AND a.year_t = c.year AND a.quarter_t = c.quarter
            )tt
            WHERE complexnv IS NOT NULL 

            """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_quarterly_return_pj(end_date):
    query = """
        SELECT * FROM
            (
                SELECT 
                a.innercode
                -- ,a.date
                ,LAST_DAY(MAKEDATE(EXTRACT(YEAR FROM a.date),1) + INTERVAL QUARTER(a.date)*3-1 MONTH) AS date
                ,b.end_date
                ,a.year_t AS YEAR
                ,a.quarter_t AS QUARTER
                ,b.complexnv 
                ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS quarterly_return
                ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS quarterly_return_log
                ,b.unitnv
                ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_quarterly_return
                ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_quarterly_return_log
                ,c.week week_num
                ,a.week_total
                ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
                ,3 AS source
                FROM
                (
                    SELECT t1.innercode, t2.date,t2.year_t ,t2.quarter_t ,t3.week_total FROM
                    (
                        SELECT innercode
                        ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                        ,LAST_DAY(MAX(price_date)) end_date
                        FROM priv_fund.pf_nav_re a
                        WHERE innercode IS NOT NULL
                        GROUP BY innercode
                    )t1
                    LEFT JOIN
                    (
                          SELECT DATE, year_t,quarter_t  FROM
                          (  
                           SELECT LAST_DAY(TradingDate) DATE
                           ,YEAR(TradingDate) year_t
                           ,QUARTER(TradingDate) quarter_t
                           ,row_number() OVER (PARTITION BY YEAR(TradingDate),QUARTER(TradingDate)  ORDER BY TradingDate DESC ) num
                               FROM jydb.QT_TradingDayNew
                           WHERE TradingDate >= '1990-01-01'
                           AND TradingDate <= '{end_date}'
                           AND IfTradingDay = 1
                           AND SecuMarket = 83
                           ORDER BY TradingDate 
                          )t1 WHERE num =1
                    )t2  
                    ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
                    LEFT JOIN
                    (
                        SELECT year_t,quarter_t,COUNT(DISTINCT WEEK) week_total  FROM
                        (  
                            SELECT TradingDate DATE
                            ,YEARWEEK(TradingDate,1) year_week
                            ,YEAR(TradingDate) year_t
                            ,QUARTER(TradingDate) quarter_t
                            ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                            ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                            FROM jydb.QT_TradingDayNew
                            WHERE TradingDate >= '1990-01-01'
                            AND TradingDate <= '{end_date}'
                            AND IfTradingDay = 1
                            AND SecuMarket = 83
                            ORDER BY TradingDate 
                        )t1 WHERE num =1
                        GROUP BY year_t,quarter_t
                    )t3
                    ON t2.year_t = t3.year_t AND t2.quarter_t = t3.quarter_t
                    ORDER BY t1.innercode, t2.date
                )a
                LEFT JOIN
                (
                    SELECT * FROM
                    (
                        SELECT innercode
                        ,price_date end_date
                        ,YEAR(price_date) start_year
                        ,QUARTER(price_date) start_quarter
                        ,nav AS unitnv
                        ,nav_restored AS complexnv
                        ,row_number() OVER (PARTITION BY innercode, YEAR(price_date),QUARTER(price_date)  ORDER BY innercode,price_date DESC) num
                        FROM priv_fund.pf_nav_re
                        WHERE innercode IS NOT NULL
                        ORDER BY innercode,price_date
                    )t1
                    WHERE num = 1
                )b
                ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.quarter_t = b.start_quarter
                LEFT JOIN
                (
                    SELECT a.innercode,YEAR(DATE) YEAR,QUARTER(DATE) QUARTER,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                    INNER JOIN
                    (
                        SELECT DISTINCT innercode FROM priv_fund.pf_nav_re WHERE innercode IS NOT NULL 
                    )b
                    ON a.innercode = b.innercode
                    GROUP BY innercode,YEAR(DATE),QUARTER(DATE)
                )c
                ON a.innercode = c.innercode AND a.year_t = c.year AND a.quarter_t = c.quarter
            )tt
            WHERE complexnv IS NOT NULL 

            """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_monthly_return(start_id,end_id):

        query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_t AS YEAR
            ,a.month_t AS MONTH
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS monthly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS monthly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_monthly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_monthly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
		SELECT t1.innercode, t2.date,t2.year_t ,t2.month_t,t3.week_total FROM
		(
			SELECT fund_id innercode
			,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
			,LAST_DAY(MAX(statistic_date)) end_date
			FROM zyyx.t_fund_nv_data_zyyx
			-- WHERE fund_id <=100 
			WHERE fund_id >= {start_id} and fund_id < {end_id}
			GROUP BY fund_id
		)t1
		LEFT JOIN
		(
			  SELECT DATE, year_t,month_t  FROM
			  (  
			   SELECT LAST_DAY(TradingDate) DATE
			   -- ,YEARWEEK(TradingDate,1) year_week
			   ,YEAR(TradingDate) year_t
			   ,MONTH(TradingDate) month_t
			   ,row_number() OVER (PARTITION BY YEAR(TradingDate),MONTH(TradingDate)  ORDER BY TradingDate DESC ) num
		           FROM jydb.QT_TradingDayNew
			   WHERE TradingDate >= '1990-01-01'
			   AND TradingDate <= '2024-04-19'
			   AND IfTradingDay = 1
			   AND SecuMarket = 83
			   ORDER BY TradingDate 
			  )t1 WHERE num =1
		)t2  
		ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,month_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MONTH(TradingDate) month_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '2024-04-19'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t,month_t
		)t3
		ON t2.year_t = t3.year_t AND t2.month_t = t3.month_t
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,MONTH(statistic_date) start_month 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY fund_id, YEAR(statistic_date),MONTH(statistic_date)  ORDER BY fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx
                    -- WHERE fund_id <=100
                    WHERE fund_id >= {start_id} and fund_id < {end_id}
                    ORDER BY fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.month_t = b.start_month
            LEFT JOIN
            (
		SELECT innercode,YEAR(DATE) YEAR,MONTH(DATE) MONTH,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret  
		-- WHERE innercode <=100
		WHERE innercode >= {start_id} and innercode < {end_id}
		GROUP BY innercode,YEAR(DATE),MONTH(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year AND a.month_t = c.month
        )tt
        WHERE complexnv IS NOT NULL       
        
        
        """ .format(start_id=start_id, end_id=end_id)
        data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

        return data
def get_fund_priv_monthly_return_update(start_date, end_date):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_t AS YEAR
            ,a.month_t AS MONTH
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS monthly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS monthly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_monthly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_monthly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t2.month_t,t3.week_total FROM
                (
                    SELECT a.fund_id innercode
                    ,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(statistic_date)) end_date
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.fund_id = b.fund_id
                    GROUP BY a.fund_id
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t,month_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       -- ,YEARWEEK(TradingDate,1) year_week
                       ,YEAR(TradingDate) year_t
                       ,MONTH(TradingDate) month_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate),MONTH(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,month_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MONTH(TradingDate) month_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '{end_date}'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t,month_t
		)t3
		ON t2.year_t = t3.year_t AND t2.month_t = t3.month_t
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,MONTH(statistic_date) start_month 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date),MONTH(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.month_t = b.start_month
            LEFT JOIN
            (
                SELECT innercode,YEAR(DATE) YEAR,MONTH(DATE) MONTH,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                )b
                ON a.innercode = b.fund_id
                GROUP BY innercode,YEAR(DATE),MONTH(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year AND a.month_t = c.month
        )tt
        WHERE complexnv IS NOT NULL       


        """.format(start_date=start_date, end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_monthly_return_update_batch(start_date, end_date,start_id,end_id):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_t AS YEAR
            ,a.month_t AS MONTH
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS monthly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS monthly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_monthly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_monthly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t2.month_t,t3.week_total FROM
                (
                    SELECT a.fund_id innercode
                    ,DATE_FORMAT(MIN(statistic_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(statistic_date)) end_date
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.fund_id = b.fund_id
                    GROUP BY a.fund_id
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t,month_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       -- ,YEARWEEK(TradingDate,1) year_week
                       ,YEAR(TradingDate) year_t
                       ,MONTH(TradingDate) month_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate),MONTH(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
		LEFT JOIN
		(
			SELECT year_t,month_t,COUNT(DISTINCT WEEK) week_total  FROM
			(  
				SELECT TradingDate DATE
				,YEARWEEK(TradingDate,1) year_week
				,YEAR(TradingDate) year_t
				,MONTH(TradingDate) month_t
				,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
				,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
				FROM jydb.QT_TradingDayNew
				WHERE TradingDate >= '1990-01-01'
				AND TradingDate <= '{end_date}'
				AND IfTradingDay = 1
				AND SecuMarket = 83
				ORDER BY TradingDate 
			)t1 WHERE num =1
			GROUP BY year_t,month_t
		)t3
		ON t2.year_t = t3.year_t AND t2.month_t = t3.month_t
		ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEAR(statistic_date) start_year
                    ,MONTH(statistic_date) start_month 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEAR(statistic_date),MONTH(statistic_date)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.month_t = b.start_month
            LEFT JOIN
            (
                SELECT innercode,YEAR(DATE) YEAR,MONTH(DATE) MONTH,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                INNER JOIN
                (
                    SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                )b
                ON a.innercode = b.fund_id
                GROUP BY innercode,YEAR(DATE),MONTH(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year AND a.month_t = c.month
        )tt
        WHERE complexnv IS NOT NULL       


        """.format(start_date=start_date, end_date=end_date, start_id=start_id, end_id=end_id)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_monthly_return_dx(end_date):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_t AS YEAR
            ,a.month_t AS MONTH
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS monthly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS monthly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_monthly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_monthly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            ,2 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t2.month_t,t3.week_total FROM
                (
                    SELECT innercode
                    ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(price_date)) end_date
                    FROM priv_fund.pf_nav_re_dx
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t,month_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       -- ,YEARWEEK(TradingDate,1) year_week
                       ,YEAR(TradingDate) year_t
                       ,MONTH(TradingDate) month_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate),MONTH(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
                LEFT JOIN
                (
                    SELECT year_t,month_t,COUNT(DISTINCT WEEK) week_total  FROM
                    (  
                        SELECT TradingDate DATE
                        ,YEARWEEK(TradingDate,1) year_week
                        ,YEAR(TradingDate) year_t
                        ,MONTH(TradingDate) month_t
                        ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                        ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                        FROM jydb.QT_TradingDayNew
                        WHERE TradingDate >= '1990-01-01'
                        AND TradingDate <= '{end_date}'
                        AND IfTradingDay = 1
                        AND SecuMarket = 83
                        ORDER BY TradingDate 
                    )t1 WHERE num =1
                    GROUP BY year_t,month_t
                )t3
                ON t2.year_t = t3.year_t AND t2.month_t = t3.month_t
                ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEAR(price_date) start_year
                    ,MONTH(price_date) start_month 
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEAR(price_date),MONTH(price_date)  ORDER BY innercode,price_date DESC) num
                    FROM 
                    priv_fund.pf_nav_re_dx 
                    ORDER BY innercode,price_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.month_t = b.start_month
            LEFT JOIN
            (
                SELECT a.innercode,YEAR(DATE) YEAR,MONTH(DATE) MONTH,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                INNER JOIN
                (
                    SELECT DISTINCT innercode FROM priv_fund.pf_nav_re_dx 
                )b
                ON a.innercode = b.innercode
                GROUP BY innercode,YEAR(DATE),MONTH(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year AND a.month_t = c.month
        )tt
        WHERE complexnv IS NOT NULL       


        """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_monthly_return_pj(end_date):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_t AS YEAR
            ,a.month_t AS MONTH
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS monthly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS monthly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_monthly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_monthly_return_log
            ,c.week week_num
            ,a.week_total
            ,GREATEST(1-c.week/a.week_total,0) AS week_miss_rate
            ,3 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_t ,t2.month_t,t3.week_total FROM
                (
                    SELECT innercode
                    ,DATE_FORMAT(MIN(price_date), '%Y-%m-01') start_date
                    ,LAST_DAY(MAX(price_date)) end_date
                    FROM priv_fund.pf_nav_re
                    WHERE innercode IS NOT NULL
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_t,month_t  FROM
                      (  
                       SELECT LAST_DAY(TradingDate) DATE
                       -- ,YEARWEEK(TradingDate,1) year_week
                       ,YEAR(TradingDate) year_t
                       ,MONTH(TradingDate) month_t
                       ,row_number() OVER (PARTITION BY YEAR(TradingDate),MONTH(TradingDate)  ORDER BY TradingDate DESC ) num
                           FROM jydb.QT_TradingDayNew
                       WHERE TradingDate >= '1990-01-01'
                       AND TradingDate <= '{end_date}'
                       AND IfTradingDay = 1
                       AND SecuMarket = 83
                       ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date 
                LEFT JOIN
                (
                    SELECT year_t,month_t,COUNT(DISTINCT WEEK) week_total  FROM
                    (  
                        SELECT TradingDate DATE
                        ,YEARWEEK(TradingDate,1) year_week
                        ,YEAR(TradingDate) year_t
                        ,MONTH(TradingDate) month_t
                        ,MOD(YEARWEEK(TradingDate,1) ,100) AS WEEK
                        ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                        FROM jydb.QT_TradingDayNew
                        WHERE TradingDate >= '1990-01-01'
                        AND TradingDate <= '{end_date}'
                        AND IfTradingDay = 1
                        AND SecuMarket = 83
                        ORDER BY TradingDate 
                    )t1 WHERE num =1
                    GROUP BY year_t,month_t
                )t3
                ON t2.year_t = t3.year_t AND t2.month_t = t3.month_t
                ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEAR(price_date) start_year
                    ,MONTH(price_date) start_month 
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEAR(price_date),MONTH(price_date)  ORDER BY innercode,price_date DESC) num
                    FROM priv_fund.pf_nav_re
                    WHERE innercode IS NOT NULL
                    ORDER BY innercode,price_date
                )t1
                WHERE num = 1
            )b
            ON a.innercode = b.innercode AND a.year_t = b.start_year AND a.month_t = b.start_month
            LEFT JOIN
            (
                SELECT a.innercode,YEAR(DATE) YEAR,MONTH(DATE) MONTH,COUNT(weekly_return) AS WEEK  FROM priv_fund.pf_weekly_ret a 
                INNER JOIN
                (
                    SELECT DISTINCT innercode FROM priv_fund.pf_nav_re WHERE innercode IS NOT NULL 
                )b
                ON a.innercode = b.innercode
                GROUP BY innercode,YEAR(DATE),MONTH(DATE)
            )c
            ON a.innercode = c.innercode AND a.year_t = c.year AND a.month_t = c.month
        )tt
        WHERE complexnv IS NOT NULL       


        """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_weekly_return(start_id, end_id):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_week DIV 100 AS YEAR
            ,MOD(a.year_week,100) AS WEEK
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS weekly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS weekly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_weekly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_weekly_return_log
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_week FROM
                (
                    SELECT fund_id innercode
                    ,DATE_SUB(MIN(statistic_date), INTERVAL 8 DAY) start_date
                    ,DATE_ADD(MAX(statistic_date), INTERVAL 8 DAY) end_date
                    FROM zyyx.t_fund_nv_data_zyyx
                    -- WHERE fund_id =65 
                    WHERE fund_id >= {start_id} and fund_id < {end_id}
                    GROUP BY fund_id
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_week  FROM
                      (  
                       SELECT TradingDate DATE
                       ,YEARWEEK(TradingDate,1) year_week
                       -- ,YEAR(TradingDate) year_t
                       -- ,WEEK(TradingDate,3) week_t
                       ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                     FROM jydb.QT_TradingDayNew
                     WHERE TradingDate >= '1990-01-01'
                     AND TradingDate <= '2024-04-19'
                     AND IfTradingDay = 1
                     AND SecuMarket = 83
                     ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT fund_id innercode
                    ,statistic_date end_date
                    ,YEARWEEK(statistic_date,1) year_week
                    -- ,YEAR(statistic_date) start_year
                    -- ,quarter(statistic_date) start_quarter
                    -- ,Month(statistic_date) start_month 
                    -- ,WEEK(statistic_date,3) start_week 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY fund_id, YEARWEEK(statistic_date,1)  ORDER BY fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx
                    -- WHERE fund_id =65
                    WHERE fund_id >= {start_id} and fund_id < {end_id}
                    ORDER BY fund_id,statistic_date
                )t1
                WHERE num = 1
                -- group by innercode,start_year,start_week
            )b
            ON a.innercode = b.innercode and a.year_week = b.year_week 
        )tt
        WHERE complexnv IS NOT NULL  

        """.format(start_id=start_id, end_id=end_id)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_weekly_return_update(start_date, end_date):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_week DIV 100 AS YEAR
            ,MOD(a.year_week,100) AS WEEK
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS weekly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS weekly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_weekly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_weekly_return_log
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_week FROM
                (
                    SELECT a.fund_id innercode
                    ,DATE_SUB(MIN(statistic_date), INTERVAL 8 DAY) start_date
                    ,DATE_ADD(MAX(statistic_date), INTERVAL 8 DAY) end_date
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.fund_id = b.fund_id
                    GROUP BY a.fund_id
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_week  FROM
                      (  
                       SELECT TradingDate DATE
                       ,YEARWEEK(TradingDate,1) year_week
                       -- ,YEAR(TradingDate) year_t
                       -- ,WEEK(TradingDate,3) week_t
                       ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                     FROM jydb.QT_TradingDayNew
                     WHERE TradingDate >= '1990-01-01'
                     AND TradingDate <= '{end_date}'
                     AND IfTradingDay = 1
                     AND SecuMarket = 83
                     ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEARWEEK(statistic_date,1) year_week
                    -- ,YEAR(statistic_date) start_year
                    -- ,quarter(statistic_date) start_quarter
                    -- ,Month(statistic_date) start_month 
                    -- ,WEEK(statistic_date,3) start_week 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEARWEEK(statistic_date,1)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}'
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
                -- group by innercode,start_year,start_week
            )b
            ON a.innercode = b.innercode and a.year_week = b.year_week 
        )tt
        WHERE complexnv IS NOT NULL  

        """.format(start_date=start_date, end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_priv_weekly_return_update_batch(start_date, end_date,start_id,end_id):
    query = """

        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_week DIV 100 AS YEAR
            ,MOD(a.year_week,100) AS WEEK
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS weekly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS weekly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_weekly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_weekly_return_log
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_week FROM
                (
                    SELECT a.fund_id innercode
                    ,DATE_SUB(MIN(statistic_date), INTERVAL 8 DAY) start_date
                    ,DATE_ADD(MAX(statistic_date), INTERVAL 8 DAY) end_date
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.fund_id = b.fund_id
                    GROUP BY a.fund_id
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_week  FROM
                      (  
                       SELECT TradingDate DATE
                       ,YEARWEEK(TradingDate,1) year_week
                       -- ,YEAR(TradingDate) year_t
                       -- ,WEEK(TradingDate,3) week_t
                       ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                     FROM jydb.QT_TradingDayNew
                     WHERE TradingDate >= '1990-01-01'
                     AND TradingDate <= '{end_date}'
                     AND IfTradingDay = 1
                     AND SecuMarket = 83
                     ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT a.fund_id innercode
                    ,statistic_date end_date
                    ,YEARWEEK(statistic_date,1) year_week
                    -- ,YEAR(statistic_date) start_year
                    -- ,quarter(statistic_date) start_quarter
                    -- ,Month(statistic_date) start_month 
                    -- ,WEEK(statistic_date,3) start_week 
                    ,nav AS unitnv
                    ,swanav AS complexnv
                    ,row_number() OVER (PARTITION BY a.fund_id, YEARWEEK(statistic_date,1)  ORDER BY a.fund_id,statistic_date DESC) num
                    FROM zyyx.t_fund_nv_data_zyyx a
                    INNER JOIN
                    (
			            SELECT DISTINCT fund_id FROM zyyx.t_fund_nv_data_zyyx WHERE  update_time >= '{start_date}' and fund_id >= {start_id} and fund_id < {end_id}
                    )b
                    ON a.fund_id = b.fund_id
                    ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
                -- group by innercode,start_year,start_week
            )b
            ON a.innercode = b.innercode and a.year_week = b.year_week 
        )tt
        WHERE complexnv IS NOT NULL  

        """.format(start_date=start_date, end_date=end_date, start_id=start_id, end_id=end_id)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
#代销私募
def get_fund_priv_weekly_return_dx(end_date):
    query = """
        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_week DIV 100 AS YEAR
            ,MOD(a.year_week,100) AS WEEK
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS weekly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS weekly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_weekly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_weekly_return_log
            ,2 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_week FROM
                (
                    SELECT innercode
                    ,DATE_SUB(MIN(price_date), INTERVAL 8 DAY) start_date
                    ,DATE_ADD(MAX(price_date), INTERVAL 8 DAY) end_date
                    FROM priv_fund.pf_nav_re_dx
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_week  FROM
                      (  
                       SELECT TradingDate DATE
                       ,YEARWEEK(TradingDate,1) year_week
                       -- ,YEAR(TradingDate) year_t
                       -- ,WEEK(TradingDate,3) week_t
                       ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                     FROM jydb.QT_TradingDayNew
                     WHERE TradingDate >= '1990-01-01'
                     AND TradingDate <= '{end_date}'
                     AND IfTradingDay = 1
                     AND SecuMarket = 83
                     ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEARWEEK(price_date,1) year_week
                    -- ,YEAR(statistic_date) start_year
                    -- ,quarter(statistic_date) start_quarter
                    -- ,Month(statistic_date) start_month 
                    -- ,WEEK(statistic_date,3) start_week 
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEARWEEK(price_date,1)  ORDER BY innercode,price_date DESC) num
                    FROM 
                    priv_fund.pf_nav_re_dx 
                    order by innercode,price_date
                    
                    -- (
                    --     SELECT b.innercode AS fund_id ,DATE_FORMAT(a.jzrq, '%Y-%m-%d') AS statistic_date ,a.dwjz AS nav ,IFNULL(a.fqjz,IFNULL(a.ljjz,a.dwjz)) AS swanav,a.update_time FROM zyyx.t_fund_nv_dx a
                    --     INNER JOIN zyyx.t_fund_code_dx b
                    --     on a.cpdm= b.prod_code
		            -- )a
                    -- ORDER BY a.fund_id,statistic_date
                )t1
                WHERE num = 1
                -- group by innercode,start_year,start_week
            )b
            ON a.innercode = b.innercode and a.year_week = b.year_week 
        )tt
        WHERE complexnv IS NOT NULL  

        """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data

def get_fund_priv_weekly_return_pj(end_date):
    query = """
        SELECT * FROM
        (
            SELECT a.innercode,a.date,b.end_date
            ,a.year_week DIV 100 AS YEAR
            ,MOD(a.year_week,100) AS WEEK
            ,b.complexnv 
            ,ROUND(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode  ORDER BY DATE) -1,6) AS weekly_return
            ,ROUND(LOG(complexnv/lag(complexnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS weekly_return_log
            ,b.unitnv
            ,ROUND(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE) -1,6) AS unitnv_weekly_return
            ,ROUND(LOG(unitnv/lag(unitnv,1,0) OVER (PARTITION BY a.innercode ORDER BY DATE)),6)  AS unitnv_weekly_return_log
            ,3 AS source
            FROM
            (
                SELECT t1.innercode, t2.date,t2.year_week FROM
                (
                    SELECT innercode
                    ,DATE_SUB(MIN(price_date), INTERVAL 8 DAY) start_date
                    ,DATE_ADD(MAX(price_date), INTERVAL 8 DAY) end_date
                    FROM priv_fund.pf_nav_re
                    WHERE innercode is not null
                    GROUP BY innercode
                )t1
                LEFT JOIN
                (
                      SELECT DATE, year_week  FROM
                      (  
                       SELECT TradingDate DATE
                       ,YEARWEEK(TradingDate,1) year_week
                       -- ,YEAR(TradingDate) year_t
                       -- ,WEEK(TradingDate,3) week_t
                       ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                     FROM jydb.QT_TradingDayNew
                     WHERE TradingDate >= '1990-01-01'
                     AND TradingDate <= '{end_date}'
                     AND IfTradingDay = 1
                     AND SecuMarket = 83
                     ORDER BY TradingDate 
                      )t1 WHERE num =1
                )t2  
                ON t2.date >=t1.start_date AND t2.date <=t1.end_date ORDER BY t1.innercode, t2.date
            )a
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT innercode
                    ,price_date end_date
                    ,YEARWEEK(price_date,1) year_week
                    -- ,YEAR(statistic_date) start_year
                    -- ,quarter(statistic_date) start_quarter
                    -- ,Month(statistic_date) start_month 
                    -- ,WEEK(statistic_date,3) start_week 
                    ,nav AS unitnv
                    ,nav_restored AS complexnv
                    ,row_number() OVER (PARTITION BY innercode, YEARWEEK(price_date,1)  ORDER BY innercode,price_date DESC) num
                    FROM priv_fund.pf_nav_re
                    WHERE innercode is not null
                    ORDER BY innercode,price_date
                )t1
                WHERE num = 1
                -- group by innercode,start_year,start_week
            )b
            ON a.innercode = b.innercode and a.year_week = b.year_week 
        )tt
        WHERE complexnv IS NOT NULL  

        """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    return data
def get_fund_ret_by_fund_priv(innercode):
    query = """
    -- select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
    select * from
    (
        select fund_id as innercode,statistic_date as end_date,swanav complexnv ,nav unitnv
        from t_fund_nv_data_zyyx
        where fund_id = {innercode}
        
        UNION ALL
        
        select innercode,price_date as end_date,nav_restored complexnv ,nav unitnv
        from priv_fund.pf_nav_re_dx
        where innercode = {innercode}
        -- SELECT b.innercode,DATE_FORMAT(a.jzrq, '%Y-%m-%d') AS end_date,IFNULL(a.fqjz,IFNULL(a.ljjz,a.dwjz)) AS complexnv ,a.dwjz AS unitnv  FROM zyyx.t_fund_nv_dx a
        -- INNER JOIN zyyx.t_fund_code_dx b
        -- ON a.cpdm= b.prod_code
        -- WHERE b.innercode = {innercode}
        -- AND a.jzrq IS NOT NULL
    )a
    order by end_date
    """.format(innercode = innercode)
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    if len(data) > 0:
        data['complexnv'] = data['complexnv'].astype(float)
        #data['complex_log_return'] = np.log(data['complexnv'] / data['complexnv'].shift(1))
        data['unitnv'] = data['unitnv'].astype(float)
        #data['unitnv_complex_log_return'] = np.log(data['unitnv'] / data['unitnv'].shift(1))
    return data


def get_funds_nav_priv_pj():
    query = """
        SELECT 
        b.inner_code innercode
        ,a.FUND_ID
        ,a.PRICE_DATE price_date
        ,a.NAV nav
        ,a.CUMULATIVE_NAV_WITHDRAWAL cumulative_nav_withdrawal
        -- ,IFNULL(c.DISTRIBUTION,0) t1
        -- ,IFNULL(d.DISTRIBUTION,1) t2
        -- ,(a.NAV+IFNULL(c.DISTRIBUTION,0))/a.NAV*IFNULL(d.DISTRIBUTION,1) factor
        ,(a.NAV*IFNULL(d.DISTRIBUTION,1)+IFNULL(c.DISTRIBUTION,0))/a.NAV factor
        ,a.CREATETIME createtime
        ,a.UPDATETIME updatetime
        FROM ppw.`NAV` a
        LEFT JOIN priv_fund.pf_fund_info b
        ON a.FUND_ID = b.fund_id
        LEFT JOIN 
        (
          SELECT fund_id,distribute_date,distribute_type,distribution FROM priv_fund.distribution WHERE distribute_type = 1 -- 分红
        )c
        ON a.FUND_ID = c.fund_id AND a.PRICE_DATE = c.distribute_date
        LEFT JOIN 
        (
          SELECT fund_id,distribute_date,distribute_type,distribution FROM priv_fund.distribution WHERE distribute_type = 2 -- 拆分
        )d
        ON a.FUND_ID = d.fund_id AND a.PRICE_DATE = d.distribute_date
        WHERE a.ISVALID = 1 
        and a.NAV > 0 and a.CUMULATIVE_NAV_WITHDRAWAL>0
        -- ORDER BY b.inner_code,a.PRICE_DATE
        ORDER BY a.FUND_ID,a.PRICE_DATE
    """
    data = pd.read_sql(query, DbUtil.get_conn('ppw'))

    if len(data) > 0:

        data['growth_rate_factor'] = data.groupby('FUND_ID')['factor'].cumprod()
        data['nav_restored'] = data['nav'] * data['growth_rate_factor']
        #data['nav_growth_rate'] = data.groupby('FUND_ID')['nav'].apply(lambda x: x/x.shift(1) - 1)
        data['nav_growth_rate'] = data.groupby('FUND_ID')['cumulative_nav_withdrawal'].apply(lambda x: x/x.shift(1) - 1)
        data['nav_r_growth_rate'] = data.groupby('FUND_ID')['nav_restored'].apply(lambda x: x/x.shift(1) - 1)

        #data['complexnv'] = data['complexnv'].astype(float)
    return data

def get_funds_nav_priv_dx():
    query = """
        SELECT 
        t2.innercode
        ,t1.cpdm AS fund_id
        ,DATE_FORMAT(t1.jzrq, '%Y-%m-%d') AS price_date 
        ,t1.dwjz AS nav 
        ,t1.ljjz AS cumulative_nav_withdrawal
        ,factor AS factor
        ,growth_rate_factor AS growth_rate_factor
        ,t1.fqjz_new AS nav_restored
        ,t1.create_time AS createtime
        ,t1.update_time AS updatetime
        FROM
        (
        SELECT 
        id,cpdm,cpfl,jzrq,dwjz,ljjz,fqjz,create_time,update_time,bus_date
        -- ,lag(growth_rate_factor,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) as growth_rate_factor_lag
        ,ROUND(growth_rate_factor/lag(growth_rate_factor,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) ,9) AS factor
        ,growth_rate_factor
        ,fqjz AS fqjz_new
        FROM
        (
            SELECT *
            ,fqjz/dwjz AS growth_rate_factor
            FROM zyyx.t_fund_nv_dx 
            WHERE fqjz IS NOT NULL AND fqjz>0 AND dwjz>0
            ORDER BY cpdm,jzrq
        )a
        
        UNION ALL
        
        SELECT *
        ,dwjz*growth_rate_factor AS fqjz_new
        FROM
        (
            SELECT 
            *
            -- ,ROUND(factor * (lag(factor,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) ),9) AS growth_rate_factor
            ,ROUND(EXP(SUM(LN(factor)) over (PARTITION BY cpdm ORDER BY jzrq)),9) growth_rate_factor
            FROM
            (
                SELECT *
                -- ,lag(ljjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) AS ljjz_lag
                -- ,lag(dwjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) AS dwjz_lag
                -- ,ljjz - lag(ljjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) as ljjz_diff
                -- ,dwjz - lag(dwjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) AS dwjz_diff
                -- ,ljjz - lag(ljjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) - (dwjz - lag(dwjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq)) as bonus
                ,1+(ljjz - lag(ljjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq) - (dwjz - lag(dwjz,1,1) OVER (PARTITION BY cpdm  ORDER BY jzrq)))/dwjz AS factor
                FROM zyyx.t_fund_nv_dx WHERE (fqjz IS NULL OR fqjz=0) AND ljjz IS NOT NULL  AND ljjz>0 AND dwjz>0
                AND cpdm NOT IN (SELECT DISTINCT cpdm FROM zyyx.t_fund_nv_dx WHERE fqjz IS NOT NULL AND fqjz>0 AND dwjz>0)
            )a
        )b
        UNION ALL
        SELECT *
        ,1 AS factor
        ,1 AS growth_rate_factor
        ,dwjz AS fqjz_new
        FROM zyyx.t_fund_nv_dx WHERE (fqjz IS NULL OR fqjz=0) AND (ljjz IS NULL OR ljjz=0) AND dwjz IS NOT NULL AND dwjz>0
        AND cpdm NOT IN (SELECT DISTINCT cpdm FROM zyyx.t_fund_nv_dx WHERE fqjz IS NOT NULL AND fqjz>0 AND dwjz>0)
        AND cpdm NOT IN (SELECT DISTINCT cpdm FROM zyyx.t_fund_nv_dx WHERE (fqjz IS NULL OR fqjz=0) AND ljjz IS NOT NULL  AND ljjz>0 AND dwjz>0)
        )t1
        INNER JOIN zyyx.t_fund_code_dx t2
        ON t1.cpdm= t2.prod_code
    """
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))

    if len(data) > 0:

        #data['growth_rate_factor'] = data.groupby('FUND_ID')['factor'].cumprod()
        #data['nav_restored'] = data['nav'] * data['growth_rate_factor']
        data['nav_growth_rate'] = data.groupby('fund_id')['nav'].apply(lambda x: x/x.shift(1) - 1)
        data['nav_r_growth_rate'] = data.groupby('fund_id')['nav_restored'].apply(lambda x: x/x.shift(1) - 1)

        #data['complexnv'] = data['complexnv'].astype(float)
    return data

def get_min_date_by_updatetime_priv(innercode, date):
    try:
        query = """
        select min(statistic_date) end_date
        from t_fund_nv_data_zyyx
        where fund_id = %s
        and update_time > '%s'
        """ % (innercode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zyyx'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_fund_ret_priv(innercode, date):
    try:
        query = """
        -- select innercode, secucode, end_date, unitnv, complexnv, unitnv_log_return, complex_log_return
        select fund_id as innercode,statistic_date as end_date,swanav complexnv,nav unitnv
        from t_fund_nv_data_zyyx
        where fund_id = %s
        and statistic_date >= '%s'
        order by statistic_date 
        """ % (innercode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zyyx'))
        if len(data) > 0:
            data['complexnv'] = data['complexnv'].astype(float)
            data['complex_log_return'] = np.log(data['complexnv'] / data['complexnv'].shift(1))
            data['unitnv'] = data['unitnv'].astype(float)
            data['unitnv_complex_log_return'] = np.log(data['unitnv'] / data['unitnv'].shift(1))
        return data
    finally:
        pass

def fund_pool_rank_priv_pj(sday):
    try:
        query = """
        select b.register_number secucode, a.InnerCode innercode, c.type_code_level1 first_class_code, c.type_code_level2 second_class_code, 
        c.type_code_level3 third_class_code, c.type_code_level1_name first_class_type, c.type_code_level2_name second_class_type, c.type_code_level3_name third_class_type, g.start_date start_date
        ,CASE WHEN ISNULL(f.innercode) THEN 0 ELSE 1 END is_sample
	    ,IFNULL(CASE WHEN c.type_code_level3 IN (10101310,10101311,10101312) THEN c.type_code_level3_name ELSE c.type_code_level2_name END,"") class_type
	    ,h.num
	    ,IFNULL(i.type_code,"") vol_code
	    ,IFNULL(j.type_name,"") vol_type
	    ,a.source source
        from priv_fund.pf_weekly_ret a
        left join priv_fund.pf_fund_info b
        on a.innercode = b.inner_code
        left join 
        (
            SELECT * FROM priv_fund.pf_strategy_type_change a WHERE 
             (end_date > '{date}' OR end_date IS NULL)
            AND start_date <= '{date}'
            AND NOT EXISTS 
                (
                    SELECT * FROM priv_fund.pf_strategy_type_change b WHERE 
                    a.innercode = b.innercode 
                    AND b.start_date > a.start_date 
                    AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                    AND b.start_date <= '{date}'
                )
        )c
        on a.innercode = c.innercode
        LEFT JOIN
        (
	        SELECT * FROM priv_fund.pf_sample WHERE if_effected =1
        )f
        ON a.innercode = f.innercode
        LEFT JOIN
        (
	        -- SELECT innercode,MIN(DATE) start_date,YEARWEEK(MIN(DATE),1) start_year_week FROM pf_weekly_ret  GROUP BY innercode
	        SELECT 
            innercode
            ,start_date
            ,YEARWEEK(start_date,1) start_year_week 
            FROM
            (
                SELECT 
                a.inner_code innercode
                -- ,a.inception_date,a.performance_start_date ,b.start_date 
                ,IFNULL(a.inception_date,b.start_date) AS start_date
                FROM priv_fund.`pf_fund_info` a
                LEFT JOIN
                (          
                SELECT innercode,MIN(DATE) start_date FROM priv_fund.pf_weekly_ret  GROUP BY innercode
                )b
                ON a.inner_code = b.innercode
            )t
        )g
        ON a.innercode = g.innercode
        LEFT JOIN
        (
              SELECT year_week_t,row_number() OVER ( ORDER BY year_week_t DESC) num  FROM
              (  
                 SELECT TradingDate,YEARWEEK(TradingDate,1) year_week_t
                 FROM jydb.QT_TradingDayNew
                 WHERE TradingDate >= '1990-01-01'
                 AND TradingDate <= '{date}'
                 AND IfTradingDay = 1
                 AND SecuMarket = 83
                 ORDER BY TradingDate 
              )a GROUP BY year_week_t
        )h
        ON g.start_year_week=h.year_week_t
        LEFT JOIN
	    (
                SELECT * FROM priv_fund.pf_vol_type_change a WHERE 
                 (end_date > '{date}' OR end_date IS NULL)
                AND start_date <= '{date}' 
                AND NOT EXISTS 
                    (
                        SELECT * FROM priv_fund.pf_vol_type_change b WHERE 
                        a.innercode = b.innercode 
                        AND b.start_date > a.start_date 
                        AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                        AND b.start_date <= '{date}'
                    )
         )i
         ON a.innercode = i.innercode
         LEFT JOIN
         (
                SELECT type_code, type_name FROM priv_fund.pf_type WHERE category = 2 AND LEVEL = 1 
         )j
         ON i.type_code = j.type_code
        where a.date='{date}'
        and weekly_return is not null 
        and a.source =3
        -- and j.type_name = "中等波动"
        -- and a.innercode in (48795)-- (258,656,1139,1238,1262,1307,1769,1695,2185,2291,591274)
        -- and a.innercode >= 100000000
        """.format(date=sday)
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return fund_info_data
    except Exception as e:
        print(e)
        return None


def fund_pool_rank_priv(sday):
    try:
        query = """
        select b.prod_code secucode, a.InnerCode innercode, c.type_code_level1 first_class_code, c.type_code_level2 second_class_code, 
        c.type_code_level3 third_class_code, c.type_code_level1_name  first_class_type, c.type_code_level2_name  second_class_type, c.type_code_level3_name third_class_type, g.start_date start_date
        ,CASE WHEN ISNULL(f.innercode) THEN 0 ELSE 1 END is_sample
	    -- ,IFNULL(CASE WHEN c.type_code_level2 IN (102100,102101,102102) THEN c.type_code_level2_name ELSE c.type_code_level1_name END,"") class_type
	    ,IFNULL(CASE WHEN c.type_code_level3 IN (10101310,10101311,10101312) THEN c.type_code_level3_name ELSE c.type_code_level2_name END,"") class_type
	    ,h.num
	    ,IFNULL(i.type_code,"") vol_code
	    ,IFNULL(j.type_name,"") vol_type
	    ,a.source source
        from priv_fund.pf_weekly_ret a
        left join zyyx.t_fund_code_dx b1
        on a.innercode = b1.innercode
        left join zyyx.t_fund_info_dx b
        on b1.prod_code = b.prod_code
        left join 
        (
            SELECT * FROM priv_fund.pf_strategy_type_change a WHERE 
             (end_date > '{date}' OR end_date IS NULL)
            AND start_date <= '{date}'
            AND NOT EXISTS 
                (
                    SELECT * FROM priv_fund.pf_strategy_type_change b WHERE 
                    a.innercode = b.innercode 
                    AND b.start_date > a.start_date 
                    AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                    AND b.start_date <= '{date}'
                )
        )c
        on a.innercode = c.innercode
        LEFT JOIN
        (
	        SELECT * FROM priv_fund.pf_sample WHERE if_effected =1
        )f
        ON a.innercode = f.innercode
        LEFT JOIN
        (
	        SELECT innercode,MIN(DATE) start_date,YEARWEEK(MIN(DATE),1) start_year_week FROM priv_fund.pf_weekly_ret  GROUP BY innercode
        )g
        ON a.innercode = g.innercode
        LEFT JOIN
        (
              SELECT year_week_t,row_number() OVER ( ORDER BY year_week_t DESC) num  FROM
              (  
                 SELECT TradingDate,YEARWEEK(TradingDate,1) year_week_t
                 FROM jydb.QT_TradingDayNew
                 WHERE TradingDate >= '1990-01-01'
                 AND TradingDate <= '{date}'
                 AND IfTradingDay = 1
                 AND SecuMarket = 83
                 ORDER BY TradingDate 
              )a GROUP BY year_week_t
        )h
        ON g.start_year_week=h.year_week_t
        LEFT JOIN
	    (
                SELECT * FROM priv_fund.pf_vol_type_change a WHERE 
                 (end_date > '{date}' OR end_date IS NULL)
                AND start_date <= '{date}' 
                AND NOT EXISTS 
                    (
                        SELECT * FROM priv_fund.pf_vol_type_change b WHERE 
                        a.innercode = b.innercode 
                        AND b.start_date > a.start_date 
                        AND (b.end_date > '{date}' OR b.end_date IS NULL) 
                        AND b.start_date <= '{date}'
                    )
         )i
         ON a.innercode = i.innercode
         LEFT JOIN
         (
                SELECT type_code, type_name FROM priv_fund.pf_type WHERE category = 2 AND LEVEL = 1 
         )j
         ON i.type_code = j.type_code
        where a.date='{date}'
        and weekly_return is not null 
        and a.source in (2)
        -- and j.type_name = "中等波动"
        -- and a.innercode in (48795)-- (258,656,1139,1238,1262,1307,1769,1695,2185,2291,591274)
        -- and a.innercode >= 100000000
        """.format(date=sday)
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return fund_info_data
    except Exception as e:
        print(e)
        return None

def fund_index_pool_rank_priv(edate):
    try:
        query = """
        SELECT a.index_code,b.base_date,a.sample_size FROM `pf_index_weekly_quote` a
        LEFT JOIN pf_index_category b
        ON a.index_code = b.index_code
        WHERE b.base_date IS NOT NULL
        AND  a.end_date = '{edate}'
        """.format(edate=edate)
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return fund_info_data
    except Exception as e:
        return None

def fund_index_pool_rank_priv_yearly(year):
    start = str(year)+'-01-01'
    end = str(year)+'-12-31'
    try:
        query = """
        SELECT a.index_code,b.base_date,a.sample_size FROM
         (
         SELECT *
         ,ROW_NUMBER() OVER (PARTITION BY index_code  ORDER BY end_date DESC) rank1
         FROM pf_index_weekly_quote 
         WHERE end_date>='{start}' AND end_date<='{end}'
         )a
        LEFT JOIN pf_index_category b
        ON a.index_code = b.index_code
        WHERE b.base_date IS NOT NULL AND a.rank1=1
        """.format(start=start,end=end)
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return fund_info_data
    except Exception as e:
        return None

def get_class_type_category(category,source=3):
    try:
        if category == 1 and source in [1,2]:
            query = """
            SELECT type_name fund_type, type_code class_code  FROM pf_type WHERE category = 1 AND level = 1 
            union all 
            SELECT type_name fund_type, type_code class_code  FROM pf_type WHERE category = 1 AND level = 2 AND type_code IN (102100,102101,102102) 
            """
        elif category == 2:
            query = """
            SELECT type_name fund_type, type_code class_code  FROM pf_type WHERE category = 2 AND level = 1 
            """
        elif category == 1 and source == 3:
            query = """
            SELECT type_name fund_type, type_code class_code  FROM pf_type WHERE category = 3 AND level = 2 
            union all 
            SELECT type_name fund_type, type_code class_code  FROM pf_type WHERE category = 3 AND level = 3 AND type_code IN (10101310,10101311,10101312) 
            """.format(category=category)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass

def get_last_weekend(end_date,num):
    try:
        weekday = pd.to_datetime(end_date).weekday()
        last_day_of_week = pd.to_datetime(end_date) + dt.timedelta(days=6 - weekday)
        end_date = last_day_of_week.strftime('%Y-%m-%d')

        query = """
                SELECT date, year_week  FROM
                  (  
                   SELECT TradingDate date
                   ,YEARWEEK(TradingDate,1) year_week
                   ,row_number() OVER (PARTITION BY YEARWEEK(TradingDate,1)  ORDER BY TradingDate DESC ) num
                 FROM jydb.QT_TradingDayNew
                 WHERE TradingDate >= '1990-01-01'
                 AND TradingDate < '{end_date}'
                 AND IfTradingDay = 1
                 AND SecuMarket = 83
                 ORDER BY TradingDate 
                  )t1 WHERE num =1
                  order by  date desc
        """.format(end_date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        res = []
        if len(data)>0:
            data = data.head(num)
            res = data['date'].tolist()
        return res
    finally:
        pass

def get_fund_indicator_by_type_date_category(indicator, fund_type, baseDate, category, source):

    try:
        # query = """
        # select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36,
        # {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        # from mf_{indicator}
        # where end_date = '{baseDate}'
        # and fund_type = '{fund_type}'
        # """.format(indicator=indicator, baseDate = baseDate,fund_type=fund_type)
        if indicator not in ['interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return']:
            query = """
            select a.end_date
            , CASE WHEN ISNULL(a.rank_1) and b.week_miss_rate_1 > 0.08 THEN NULL ELSE a.{indicator}_1 END {indicator}_1
            , CASE WHEN ISNULL(a.rank_3) and b.week_miss_rate_3 > 0.08 THEN NULL ELSE a.{indicator}_3 END {indicator}_3
            , CASE WHEN ISNULL(a.rank_6) and b.week_miss_rate_6 > 0.08 THEN NULL ELSE a.{indicator}_6 END {indicator}_6
            , CASE WHEN ISNULL(a.rank_12) and b.week_miss_rate_12 > 0.08 THEN NULL ELSE a.{indicator}_12 END {indicator}_12
            , CASE WHEN ISNULL(a.rank_24) and b.week_miss_rate_24 > 0.08 THEN NULL ELSE a.{indicator}_24 END {indicator}_24
            , CASE WHEN ISNULL(a.rank_36) and b.week_miss_rate_36 > 0.08 THEN NULL ELSE a.{indicator}_36 END {indicator}_36
            , CASE WHEN ISNULL(a.rank_60) and b.week_miss_rate_60 > 0.08 THEN NULL ELSE a.{indicator}_60 END {indicator}_60
            , CASE WHEN ISNULL(a.rank_84) and b.week_miss_rate_84 > 0.08 THEN NULL ELSE a.{indicator}_84 END {indicator}_84
            , CASE WHEN ISNULL(a.rank_120) and b.week_miss_rate_120 > 0.08 THEN NULL ELSE a.{indicator}_120 END {indicator}_120
            , CASE WHEN ISNULL(a.rank_week) and b.week_miss_rate_week > 0.08 THEN NULL ELSE a.{indicator}_week END {indicator}_week
            , CASE WHEN ISNULL(a.rank_thisyear) and b.week_miss_rate_thisyear > 0.08 THEN NULL ELSE a.{indicator}_thisyear END {indicator}_thisyear
            , a.fund_type
            , a.source
            from pf_{indicator} a
            left join pf_week_miss_rate b 
            on a.innercode = b.innercode and a.end_date = b.end_date
            where a.end_date = '{baseDate}'
            and a.fund_type = '{fund_type}'
            and a.category = '{category}'
            and a.source = {source}
            -- and a.is_sample = 1
            """.format(indicator=indicator, baseDate=baseDate, fund_type=fund_type, category=category, source=source)
        else:
            query = """
            select end_date
            , CASE WHEN ISNULL(rank_1) THEN NULL ELSE {indicator}_1 END {indicator}_1
            , CASE WHEN ISNULL(rank_3) THEN NULL ELSE {indicator}_3 END {indicator}_3
            , CASE WHEN ISNULL(rank_6) THEN NULL ELSE {indicator}_6 END {indicator}_6
            , CASE WHEN ISNULL(rank_12) THEN NULL ELSE {indicator}_12 END {indicator}_12
            , CASE WHEN ISNULL(rank_24) THEN NULL ELSE {indicator}_24 END {indicator}_24
            , CASE WHEN ISNULL(rank_36) THEN NULL ELSE {indicator}_36 END {indicator}_36
            , CASE WHEN ISNULL(rank_60) THEN NULL ELSE {indicator}_60 END {indicator}_60
            , CASE WHEN ISNULL(rank_84) THEN NULL ELSE {indicator}_84 END {indicator}_84
            , CASE WHEN ISNULL(rank_120) THEN NULL ELSE {indicator}_120 END {indicator}_120
            , CASE WHEN ISNULL(rank_week) THEN NULL ELSE {indicator}_week END {indicator}_week
            , CASE WHEN ISNULL(rank_thisyear) THEN NULL ELSE {indicator}_thisyear END {indicator}_thisyear
            , fund_type
            , source
            from pf_{indicator}
            where end_date = '{baseDate}'
            and fund_type = '{fund_type}'
            and category = '{category}'
            and source = {source}
            -- and is_sample = 1
            """.format(indicator=indicator, baseDate=baseDate, fund_type=fund_type, category=category, source=source)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_priv_fund_return_day(return_names, rank_queries ,baseDate, category,source):
    try:
        query = """select innercode, end_date, category ,source, {risk_names}, {rank_names} from pf_interval_return
        where end_date = '{baseDate}'
        and category = {category}
        and source = {source}
        """.format(risk_names=','.join(return_names), rank_names=','.join(rank_queries), baseDate=baseDate, category = category,source =source)
        return_rank = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return return_rank
    finally:
        pass

def get_priv_fund_risk_day(risk_names, rank_queries, baseDate, category, source):
    try:
        query = """select innercode, end_date, category, source, {risk_names}, {rank_names} from pf_volatility
        where end_date = '{baseDate}'
        and category = {category}
        and source = {source}
        """.format(risk_names=','.join(risk_names), rank_names=','.join(rank_queries), baseDate=baseDate, category=category, source=source)
        risk_rank = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return risk_rank
    finally:
        pass

def get_max_updatetime_priv(table_name):
    query = """
    select max(update_time) update_time
    from %s
    """ % (table_name)
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    data = data[data['update_time'].notnull()]
    if not data.empty:
        data = data['update_time'].iloc[0]
    else:
        data = np.nan
    return data

def get_max_id_priv():
    query = """
    select max(fund_id) fund_id
    from t_fund_nv_data_zyyx
    """
    data = pd.read_sql(query, DbUtil.get_conn('zyyx'))
    data = data[data['fund_id'].notnull()]
    if not data.empty:
        data = data['fund_id'].iloc[0]
    else:
        data = np.nan
    return data

def save_fund_estimate_value(date_pre,date):
    try:
        query = """
                SELECT 
                t1.fundInnerCode
                ,'{date}' AS end_date
                -- ,t1.end_date 
                ,t1.return1
                ,t2.return2
                ,t3.return3
                ,t1.return1+t2.return2+t3.return3 AS ret
                FROM
                (
                    SELECT fundInnerCode,end_date,IFNULL(offsetValue+bondWeight*bondAvgReturn,0) AS return1 FROM
                    (
                    SELECT fundInnerCode,end_date,offsetValue/100 as offsetValue,bondWeight,bondAvgReturn/100 as bondAvgReturn FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                    )a
                    GROUP BY fundInnerCode,end_date
                )t1
                LEFT JOIN
                (
                    SELECT fundInnerCode,end_date,SUM(stockweight * ChangePCT) AS return2
                    FROM
                    (
                        SELECT a.*
                        ,IFNULL(b.PrevClosePrice,IFNULL(c.PrevClosePrice,IFNULL(d.PrevClosePrice,0))) AS PrevClosePrice
                        ,IFNULL(b.ClosePrice,IFNULL(c.ClosePrice,IFNULL(d.ClosePrice,0))) AS ClosePrice
                        ,b.ChangePCT AS ChangePCT_a_1
                        ,c.ChangePCT AS ChangePCT_a_2
                        ,d.ChangePCT_LOG AS ChangePCT_h_1
                        ,e.ChangePCT_LOG AS ChangePCT_h_2
                        ,IFNULL(b.ChangePCT,IFNULL(c.ChangePCT,EXP(IFNULL(d.ChangePCT_LOG,0)+IFNULL(e.ChangePCT_LOG,0))-1)) AS ChangePCT
                        
                         FROM 
                        (
                        SELECT fundInnerCode,end_date,stockcode1 AS stockcode,stockweight1 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode2 AS stockcode,stockweight2 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode3 AS stockcode,stockweight3 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode4 AS stockcode,stockweight4 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode5 AS stockcode,stockweight5 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode6 AS stockcode,stockweight6 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode7 AS stockcode,stockweight7 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode8 AS stockcode,stockweight8 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode9 AS stockcode,stockweight9 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        UNION ALL
                        SELECT fundInnerCode,end_date,stockcode10 AS stockcode,stockweight10 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        )a
                        LEFT JOIN
                        (
                            SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT/100 AS ChangePCT FROM jydb.QT_Performance 
                            -- UNION ALL
                            -- SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT  FROM jydb.LC_STIBPerformance
                            -- UNION ALL
                            -- SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT  FROM `QT_HKDailyQuote`
                        )b
                        ON a.stockcode = b.InnerCode AND b.TradingDay = '{date}'
                        LEFT JOIN
                        (
                            SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT/100 AS ChangePCT  FROM jydb.LC_STIBPerformance
                        )c
                        ON a.stockcode = c.InnerCode AND c.TradingDay = '{date}'
                        LEFT JOIN
                        (	
                            SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT,LOG(ClosePrice/PrevClosePrice) ChangePCT_log  FROM jydb.QT_HKDailyQuote
                        )d
                        ON a.stockcode = d.InnerCode AND d.TradingDay = '{date}'
                        LEFT JOIN
                        (
                            SELECT 
                            fundInnerCode
                            ,stockcode
                            ,SUM(IFNULL(b.ChangePCT_log,0)) AS ChangePCT_log
                             FROM 
                            (
                                SELECT fundInnerCode,end_date,stockcode1 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode2 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode3 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode4 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode5 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode6 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode7 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode8 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode9 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                                UNION ALL
                                SELECT fundInnerCode,end_date,stockcode10 AS stockcode FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            )a
                            INNER JOIN
                            (	
                                SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT,LOG(ClosePrice/PrevClosePrice) ChangePCT_log FROM jydb.QT_HKDailyQuote
                            )b
                            ON a.stockcode = b.InnerCode 
                            WHERE b.TradingDay > '{date_pre}' AND b.TradingDay < '{date}'
                            GROUP BY fundInnerCode,stockcode
                        )e
                        ON a.fundInnerCode = e.fundInnerCode AND a.stockcode = e.stockcode
                    )aa
                    GROUP BY fundInnerCode,end_date
                )t2
                ON t1.fundInnerCode = t2.fundInnerCode AND t1.end_date = t2.end_date 
                LEFT JOIN
                (
                    SELECT fundInnerCode,end_date,SUM(stockweight * ChangePCT) AS return3
                    FROM
                    (
                        SELECT a.*
                        ,IFNULL(b.ChangePCT,0) AS ChangePCT
                        FROM 
                        (
                            SELECT fundInnerCode,end_date,'415412'  AS stockcode,industryweight1 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5386'    AS stockcode,industryweight2 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32616'   AS stockcode,industryweight3 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32619'   AS stockcode,industryweight4 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5395'    AS stockcode,industryweight5 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5388'    AS stockcode,industryweight6 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5387'    AS stockcode,industryweight7 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5385'    AS stockcode,industryweight8 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5394'    AS stockcode,industryweight9 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5378'    AS stockcode,industryweight10 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32623'   AS stockcode,industryweight11 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32617'   AS stockcode,industryweight12 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5397'    AS stockcode,industryweight13 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32620'   AS stockcode,industryweight14 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32622'   AS stockcode,industryweight15 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32621'   AS stockcode,industryweight16 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5377'    AS stockcode,industryweight17 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32624'   AS stockcode,industryweight18 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'415384'  AS stockcode,industryweight19 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32618'   AS stockcode,industryweight20 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5389'    AS stockcode,industryweight21 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5391'    AS stockcode,industryweight22 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'415401'  AS stockcode,industryweight23 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32626'   AS stockcode,industryweight24 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5382'    AS stockcode,industryweight25 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5379'    AS stockcode,industryweight26 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5390'    AS stockcode,industryweight27 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5392'    AS stockcode,industryweight28 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'5375'    AS stockcode,industryweight29 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'415355'  AS stockcode,industryweight30 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                            UNION ALL
                            SELECT fundInnerCode,end_date,'32625'   AS stockcode,industryweight31 AS stockweight FROM jywinnet.sgp_fund_Estimate_Value WHERE end_date = '{date_pre}'
                        )a
                        LEFT JOIN
                        (
                            SELECT InnerCode,TradingDay,PrevClosePrice,ClosePrice,ChangePCT/100 AS ChangePCT FROM jydb.QT_SYWGIndexQuote WHERE TradingDay = '{date}'
                        )b
                        ON a.stockcode =b.InnerCode
                    )aa
                    GROUP BY fundInnerCode,end_date
                )t3
                ON t1.fundInnerCode = t3.fundInnerCode AND t1.end_date = t3.end_date 
        """.format(date=date, date_pre=date_pre)
        res = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return res
    finally:
        pass

if __name__ == '__main__':
    get_fund_priv_yearly_return_update("2024-04-12", "2024-06-21")
    get_fund_priv_monthly_return_update("2024-04-12", "2024-06-21")
    get_fund_priv_quarterly_return_update("2024-04-12", "2024-06-21")