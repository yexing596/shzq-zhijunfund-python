import pandas as pd
from app.utils import *

# 业绩基准
def get_fund_benchmark_return(fund):
    try:
        query = """
        SELECT InnerCode, EndDate, DailyBenchGR
        FROM JYDB.MF_BenchmarkGrowthRate
        WHERE InnerCode = %s
        ORDER BY EndDate
        """ % fund
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if len(fund_benchmark_return) == 0:
            return []
        fund_benchmark_return['DailyBenchGR'] = fund_benchmark_return['DailyBenchGR'] / 100
        # fund_benchmark_return['benchmark_return'] = np.log(fund_benchmark_return['DailyBenchGR'] + 1)
        fund_benchmark_return = fund_benchmark_return.dropna()
        return fund_benchmark_return
    finally:
        pass
def get_fund_benchmark_daily_return(secucode):
    try:
        query = """
        SELECT sc.SecuCode secucode, mf.EndDate end_date, log(mf.DailyBenchGR/100+1) complex_log_return
        FROM MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode =sc.InnerCode
        WHERE sc.SecuCode = {}
        ORDER BY mf.EndDate
        """ .format(secucode)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if len(fund_benchmark_return) == 0:
            return []
        fund_benchmark_return = fund_benchmark_return.dropna()
        return fund_benchmark_return
    finally:
        pass

 ##跟基金分析列表一样，然后关联MF_BenchmarkGrowthRate
def get_fund_benchmark_code():
    try:
        query = """
        SELECT SecuCode  FROM zhijunfund.`fund_information` WHERE SecuCode NOT LIKE "%J%"
        """
        fund_benchmark_code = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if len(fund_benchmark_code) == 0:
            return []
        fund_benchmark_code = fund_benchmark_code.dropna()
        return fund_benchmark_code
    finally:
        pass

def get_fund_benchmark_daily_return_new(secucode):
    try:
        query = """
        SELECT sc.SecuCode as index_code, mf.EndDate end_date, log(mf.DailyBenchGR/100+1) index_log_return
        FROM MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode =sc.InnerCode
        WHERE sc.SecuCode = {}
        ORDER BY mf.EndDate
        """ .format(secucode)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_benchmark_return = fund_benchmark_return.dropna()
        return fund_benchmark_return
    finally:
        pass

def get_benchmark_daily_return(innercode,start,end):
    try:
        query = """      
            SELECT end_date,InnerCode,index_return_s,index_return FROM
            (
                SELECT t1.end_date,index_return_s,index_return,t2.InnerCode
                ,ROW_NUMBER() over (PARTITION BY t1.end_date  ORDER BY t3.orig_startdate DESC) AS num
                FROM
                (
                    SELECT 
                    EndDate end_date
                    ,InnerCode
                    ,DailyBenchGR/100 index_return_s
                    ,LOG(DailyBenchGR/100+1) index_return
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
                WHERE t2.InnerCode = {Innercode}
                AND t1.end_date >= '{start}'
                AND t1.end_date <= '{end}'
                ORDER BY t1.end_date
            )a
            WHERE num = 1
        """ .format(Innercode=innercode, start=start, end=end)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_benchmark_return
    finally:
        pass

def get_benchmark_daily_return_s(innercode,start,end):
    try:
        query = """
        SELECT t1.end_date,t2.InnerCode,t2.index_return_s,t2.index_return FROM
        (       
            SELECT TradingDate end_date
            FROM jydb.QT_TradingDayNew
            WHERE TradingDate >= '{start}'
            AND TradingDate <= '{end}'
            AND IfTradingDay = 1
            AND SecuMarket = 83    
        )t1
        LEFT JOIN
        (
            SELECT 
            EndDate end_date
            ,InnerCode
            ,DailyBenchGR/100 index_return_s
            ,LOG(DailyBenchGR/100+1) index_return
            FROM jydb.MF_BenchmarkGrowthRate 
            WHERE Innercode = {Innercode}
                AND EndDate >= '{start}'
                AND EndDate <= '{end}'
        )t2
        ON t1.end_date = t2.end_date
        ORDER BY t1.end_date
        """ .format(Innercode=innercode, start=start, end=end)
        fund_benchmark_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_benchmark_return
    finally:
        pass