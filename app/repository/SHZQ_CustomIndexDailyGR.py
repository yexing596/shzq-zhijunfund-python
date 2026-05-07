import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from dateutil.relativedelta import relativedelta
import datetime
from app.repository.QT_Trading_DayNew import get_last_tradingday

def get_shzq_custom_index(index_code, start_date):
    try:
        query = """
        select IndexCode index_code, EndDate end_date, BenchDailyGR growth_rate
        from SHZQ_CustomIndexDailyGR
        where IndexCode = %s
        and EndDate >= '%s'
        order by EndDate
        """ % (index_code, start_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_custom_index():
    try:
        query = """
        select index_id index_code, end_date,nv close, growth_rate
        from SHZQ_CustomIndex_NV
        order by index_id,end_date
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_custom_index_by_code(index_code):
    try:
        query = """
        select index_id index_code, end_date,nv close, growth_rate
        from SHZQ_CustomIndex_NV
        where index_id = '%s'
        order by index_id,end_date
        """ % (index_code)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_custom_index_code():
    try:
        query = """
        SELECT index_id index_code FROM jywinnet.`SHZQ_CustomIndex_NV` GROUP BY index_id order by index_id
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_sz_index_code():
    try:
        query = """
        SELECT index_code FROM zhijunfund.`shzq_index_daily_quote` GROUP BY index_code order by index_code
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_custom_component_index_code():
    try:
        query = """
        SELECT DISTINCT secu_code index_code FROM zhijunfund.custom_index_component a
        INNER JOIN
        zhijunfund.custom_index_basic_info b 
        ON a.index_id = b.index_id
        WHERE b.index_type = 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_main_index_code():
    try:
        query = """
        SELECT tt1.index_code ,tt2.InnerCode
        FROM 
        (
        SELECT DISTINCT index_code FROM zhijunfund.index_daily_quote WHERE end_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-%d')
        )tt1
        INNER JOIN
        (
            SELECT t2.InnerCode,t2.SecuCode FROM
            (
                SELECT DISTINCT IndexInnerCode InnerCode FROM jywinnet.`SHZQ_IndexType_TracedIndex` WHERE IfLatest =1 
                UNION 
                SELECT DISTINCT IndexMainInnerCode InnerCode FROM jywinnet.`SHZQ_IndexType_TracedIndex` WHERE IfLatest =1 
            )t1
            JOIN 
            (
                SELECT b.SecuCode,a.IndexCode InnerCode,a.RelaMainIndexCode,a.RelaMainCode FROM jydb.LC_IndexBasicInfo a JOIN jydb.SecuMain b ON a.IndexCode =b.InnerCode
            )t2
            ON t1.InnerCode=t2.InnerCode
        
            UNION 
        
            SELECT t2.InnerCode,t2.SecuCode FROM 
            (
                SELECT DISTINCT IndexInnerCode InnerCode FROM jywinnet.`SHZQ_IndexType_TracedIndex` WHERE IfLatest =1 
                UNION 
                SELECT DISTINCT IndexMainInnerCode InnerCode FROM jywinnet.`SHZQ_IndexType_TracedIndex` WHERE IfLatest =1 
            )t1
            JOIN 
            (
                SELECT b.SecuCode,a.IndexCode InnerCode,a.RelaMainIndexCode,a.RelaMainCode FROM jydb.LC_IndexBasicInfo a JOIN jydb.SecuMain b ON a.IndexCode =b.InnerCode
            )t2
            ON t1.InnerCode=t2.RelaMainCode
        )tt2
        ON tt1.index_code = tt2.SecuCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_code_new():
    try:
        query = """
        SELECT b.SecuCode index_code ,b.InnerCode FROM
        (
        SELECT DISTINCT IndexInnerCode InnerCode FROM jywinnet.`SHZQ_IndexType_TracedIndex`  WHERE IfLatest =1 
        )a
        JOIN jydb.SecuMain b ON a.InnerCode =b.InnerCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_index_indicators_ranking_return_risk():
    try:
        query = """
        -- SELECT CODE index_code,EndDate end_date,period,interval_return,annual_return,volatility,maximum_drawdown,non_sharpe,sharpe,beta FROM index_indicators 
        -- WHERE EndDate = ( SELECT MAX(EndDate) FROM index_indicators )
        
        SELECT a.CODE index_code ,a.EndDate end_date,a.period,IFNULL(b.weekly_return,a.interval_return) AS interval_return,a.annual_return,a.volatility,a.maximum_drawdown,a.non_sharpe,a.sharpe,a.beta
        -- ,b.weekly_return
        FROM
        (
        SELECT CODE,EndDate,period,interval_return,annual_return,volatility,maximum_drawdown,non_sharpe,sharpe,beta FROM index_indicators WHERE EndDate = ( SELECT MAX(EndDate) FROM index_indicators )
        )a
        LEFT JOIN
        (
        SELECT *, '0p25' period FROM index_weekly_ret WHERE end_date =( SELECT MAX(end_date) FROM index_weekly_ret )
        )b
        ON a.CODE = b.index_code AND a.period = b.period
        """
        index_indicators = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    except Exception as e:
        return None
    index_codes = get_index_code_new()

    if index_indicators is None or len(index_indicators) == 0:
        return None

    if index_codes is None or len(index_codes) == 0:
        return None

    tmp = index_indicators.merge(index_codes, on='index_code')
    ret = list()
    ind_lst = tmp.columns.tolist()[3:-1]
    for idx, group_ in tmp.groupby(['period']):
        #print(idx)
        temp = group_.copy()
        for i in ind_lst:
            if i not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'avg_drawdown', 'var',
                         'down_std', 'ex_down_std']:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=False)
            else:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=True)
        temp['rank_all_num'] = len(temp.dropna())
        ret.append(temp)
    out = pd.concat(ret)

    DbHandleUtil.save('index_indicators_ranking_return_risk', out, 'zhijunfund', False)

def get_index_indicators_ranking_earning_probability():
    try:
        query = """
        SELECT secucode index_code,end_date,period,holding_period,probability,earning_avg 
        FROM earning_probability_index 
        WHERE end_date = ( SELECT MAX(end_date) FROM earning_probability_index )
        """
        index_earning_probability = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    except Exception as e:
        return None

    index_codes = get_index_code_new()

    if index_earning_probability is None or len(index_earning_probability) == 0:
        return None

    if index_codes is None or len(index_codes) == 0:
        return None

    tmp = index_earning_probability.merge(index_codes, on='index_code')
    ret = list()
    ind_lst = tmp.columns.tolist()[-3:-1]
    for idx, group_ in tmp.groupby(['period','holding_period']):
        #print(idx)
        temp = group_.copy()
        for i in ind_lst:
            if i not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'avg_drawdown', 'var',
                         'down_std', 'ex_down_std']:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=False)
            else:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=True)
        temp['rank_all_num'] = len(temp.dropna())
        ret.append(temp)
    out = pd.concat(ret)

    DbHandleUtil.save('index_indicators_ranking_earning_probability', out, 'zhijunfund', False)



def get_index_indicators_ranking_effect():
    try:
        query = """
        -- select b.SecuCode index_code,a.* from
        -- (
        SELECT InnerCode,end_date,period,PE_TTM,PE_p,PB_MRQ,PB_p,ERP,ERP_P
        FROM index_invest_cost_effect 
        WHERE end_date = ( SELECT MAX(end_date) FROM index_invest_cost_effect )
        -- ) a
        -- JOIN jydb.SecuMain b ON a.InnerCode =b.InnerCode
        """
        index_invest_cost_effect = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    except Exception as e:
        return None

    index_codes = get_index_code_new()

    if index_invest_cost_effect is None or len(index_invest_cost_effect) == 0:
        return None

    if index_codes is None or len(index_codes) == 0:
        return None

    tmp = index_invest_cost_effect.merge(index_codes, on='InnerCode')
    ret = list()
    ind_lst = tmp.columns.tolist()[3:-1]
    for idx, group_ in tmp.groupby(['period']):
        #print(idx)
        temp = group_.copy()
        for i in ind_lst:
            if i not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'avg_drawdown', 'var',
                         'down_std', 'ex_down_std']:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=False)
            else:
                temp.loc[:, i] = temp.loc[:, i].rank(method='first', ascending=True)
        temp['rank_all_num'] = len(temp.dropna())
        ret.append(temp)
    out = pd.concat(ret)

    DbHandleUtil.save('index_indicators_ranking_earning_effect', out, 'zhijunfund', False)


def get_index_invest_cost_effect_old(index_code,today):

    last_td = get_last_tradingday(today)
    end_date = str(last_td)[:10]

    date_1y = str(last_td - relativedelta(months=12))[:10]
    date_3y = str(last_td - relativedelta(months=36))[:10]
    date_5y = str(last_td - relativedelta(months=60))[:10]
    date_10y = str(last_td - relativedelta(months=120))[:10]

    try:
        query = """
        SELECT '{end_date}' as end_date ,t1.* ,1/PE_TTM-t2.yield ERP,1/PE_TTM PE_TTM_DS,t2.yield
        FROM
        (
            SELECT IndexCode ,'12' AS period ,AVG(PE_TTM) PE_TTM,AVG(PB_MRQ) PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} AND  TradingDay >='{date_1y}'
            GROUP BY IndexCode
            UNION ALL
            SELECT IndexCode ,'36' AS period ,AVG(PE_TTM) PE_TTM,AVG(PB_MRQ) PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode}  AND  TradingDay >='{date_3y}'
            GROUP BY IndexCode
            UNION ALL
            SELECT IndexCode ,'60' AS period ,AVG(PE_TTM) PE_TTM,AVG(PB_MRQ) PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode}  AND  TradingDay >='{date_5y}'
            GROUP BY IndexCode
            UNION ALL
            SELECT IndexCode ,'120' AS period ,AVG(PE_TTM) PE_TTM,AVG(PB_MRQ) PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode}  AND  TradingDay >='{date_10y}'
            GROUP BY IndexCode
            UNION ALL
            SELECT IndexCode,'all' AS period  ,AVG(PE_TTM) PE_TTM,AVG(PB_MRQ) PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode}  
            GROUP BY IndexCode
        )t1
        LEFT JOIN
        (
            SELECT '12' AS period ,AVG(Yield) yield FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_1y}'
            UNION ALL
            SELECT '36' AS period ,AVG(Yield) yield FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_3y}'
            UNION ALL
            SELECT '60' AS period ,AVG(Yield) yield FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_5y}'
            UNION ALL
            SELECT '120' AS period ,AVG(Yield) yield FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_10y}'
            UNION ALL
            SELECT 'all' AS period ,AVG(Yield) yield FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 
        )t2
        ON t1.period = t2.period
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_index_invest_cost_effect(index_code,today):

    query = """
            SELECT MIN(TradingDay) min_date,MAX(TradingDay) max_date FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} and TradingDay <= '{end_date}'
            """.format(end_date=today,IndexCode=index_code)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    if data.empty:
        return None

    min_date = data['min_date'].iloc[0]
    max_date = data['max_date'].iloc[0]

    if min_date is None or max_date is None:
        return None

    #last_td = get_last_tradingday(today)
    #end_date = str(last_td)[:10]
    last_td = pd.to_datetime(max_date)
    end_date = str(last_td)[:10]

    date_1y = str(last_td - relativedelta(months=12))[:10]
    date_3y = str(last_td - relativedelta(months=36))[:10]
    date_5y = str(last_td - relativedelta(months=60))[:10]
    date_10y = str(last_td - relativedelta(months=120))[:10]

    try:
        query_1y = """
        SELECT a.IndexCode InnerCode,a.TradingDay end_date,a.PE_TTM,a.PB_MRQ ,1/a.PE_TTM-b.yield ERP,1/PE_TTM PE_TTM_DS,b.yield,'12' AS period 
        FROM 
        (
        SELECT IndexCode,TradingDay ,PE_TTM,PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} AND TradingDay >='{date_1y}' AND TradingDay <='{end_date}'
        )a 
        LEFT JOIN
        (
        SELECT * FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_1y}' AND EndDate <='{end_date}'
        )b
        ON a.TradingDay = b.EndDate
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)

        query_3y = """
        UNION ALL 
        
        SELECT a.* ,1/a.PE_TTM-b.yield ERP,1/PE_TTM PE_TTM_DS,b.yield,'36' AS period 
        FROM 
        (
        SELECT IndexCode,TradingDay ,PE_TTM,PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} AND TradingDay >='{date_3y}' AND TradingDay <='{end_date}'
        )a 
        LEFT JOIN
        (
        SELECT * FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_3y}' AND EndDate <='{end_date}'
        )b
        ON a.TradingDay = b.EndDate
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)

        query_5y = """
        UNION ALL 
        
        SELECT a.* ,1/a.PE_TTM-b.yield ERP,1/PE_TTM PE_TTM_DS,b.yield,'60' AS period 
        FROM 
        (
        SELECT IndexCode,TradingDay ,PE_TTM,PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} AND TradingDay >='{date_5y}' AND TradingDay <='{end_date}'
        )a 
        LEFT JOIN
        (
        SELECT * FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_5y}' AND EndDate <='{end_date}'
        )b
        ON a.TradingDay = b.EndDate
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)

        query_10y = """
        UNION ALL 
        
        SELECT a.* ,1/a.PE_TTM-b.yield ERP,1/PE_TTM PE_TTM_DS,b.yield,'120' AS period 
        FROM 
        (
        SELECT IndexCode,TradingDay ,PE_TTM,PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode} AND TradingDay >='{date_10y}' AND TradingDay <='{end_date}'
        )a 
        LEFT JOIN
        (
        SELECT * FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10 AND EndDate >='{date_10y}' AND EndDate <='{end_date}'
        )b
        ON a.TradingDay = b.EndDate
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)

        query_all = """
         
        
        SELECT a.IndexCode InnerCode,a.TradingDay end_date,a.PE_TTM,a.PB_MRQ ,1/a.PE_TTM-b.yield ERP,1/PE_TTM PE_TTM_DS,b.yield,'all' AS period 
        FROM 
        (
        SELECT IndexCode,TradingDay ,PE_TTM,PB_MRQ FROM jydb.LC_IndexDerivative WHERE IndexCode = {IndexCode}  AND TradingDay <='{end_date}'
        )a 
        LEFT JOIN
        (
        SELECT * FROM jydb.Bond_CBYieldCurveOpen WHERE CurveCode = 10 AND YieldTypeCode = 1 AND YearsToMaturity=10  AND EndDate <='{end_date}'
        )b
        ON a.TradingDay = b.EndDate
        """.format(end_date=end_date,IndexCode=index_code, date_1y=date_1y, date_3y=date_3y, date_5y=date_5y, date_10y=date_10y)

        if pd.to_datetime(min_date) <= pd.to_datetime(date_10y):
            query = query_1y + query_3y + query_5y + query_10y + " UNION ALL " + query_all
        elif pd.to_datetime(min_date) <= pd.to_datetime(date_5y):
            query = query_1y + query_3y + query_5y + " UNION ALL " + query_all
        elif pd.to_datetime(min_date) <= pd.to_datetime(date_3y):
            query = query_1y + query_3y + " UNION ALL " + query_all
        elif pd.to_datetime(min_date) <= pd.to_datetime(date_1y):
            query = query_1y + " UNION ALL " + query_all
        else:
            query = query_all

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
def get_index_stock_style_by_date(index_code,today):

    last_td = get_last_tradingday(today)
    end_date = str(last_td)[:10]

    try:
        query = """
        SELECT end_date,InnerCode,StockCode,StockTagCode,weight
        ,CASE WHEN weight>50 AND StockTagCode = 10001 THEN '大盘'
        WHEN weight>50 AND StockTagCode = 10002 THEN '中盘'
        WHEN weight>50 AND StockTagCode = 10003 THEN '小盘'
        WHEN weight>50 AND StockTagCode = 10101 THEN '成长'
        WHEN weight>50 AND StockTagCode = 10102 THEN '平衡'
        WHEN weight>50 AND StockTagCode = 10103 THEN '价值'
        ELSE '均衡' END AS style
        FROM 
        (
            SELECT *,row_number() OVER ( PARTITION BY StockCode ORDER BY weight DESC) num 
            FROM 
            (
                SELECT t1.IndexCode InnerCode,t1.EndDate end_date,t3.StockTagCode StockCode,t2.StockTagCode,SUM(Weight) weight
                FROM 
                (
                SELECT IndexCode,InnerCode,EndDate,Weight FROM jydb.LC_IndexComponentsWeight WHERE IndexCode = {IndexCode}  AND
                 EndDate = (SELECT MAX(EndDate) FROM jydb.LC_IndexComponentsWeight WHERE IndexCode = 1 AND EndDate <= '{end_date}')
                )t1
                INNER JOIN
                (
                SELECT InnerCode, StockTagCode FROM jywinnet.SHZQ_StockTagChange
                WHERE StartDate = (SELECT MAX(StartDate) FROM jywinnet.SHZQ_StockTagChange WHERE StartDate <= '{end_date}')
                AND StockTagCode IN (10001, 10002, 10003, 10101, 10102, 10103)
                )t2
                ON t1.InnerCode = t2.InnerCode
                LEFT JOIN jywinnet.SHZQ_StockTag t3
                ON t2.StockTagCode = t3.TagCode
                GROUP BY t1.IndexCode,t1.EndDate , t3.StockTagCode, t2.StockTagCode
            )t
        )tt
        WHERE num = 1

        """.format(end_date=end_date,IndexCode=index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_style_squared_up_by_date(index_code,today):

    last_td = get_last_tradingday(today)
    end_date = str(last_td)[:10]

    query_date = """
            SELECT MAX(EndDate) as EndDate FROM jydb. LC_IndexComponentsWeight WHERE IndexCode = 1 AND EndDate <= '{end_date}'
        """.format(end_date=end_date, IndexCode=index_code)

    latest_df = pd.read_sql(query_date, DbUtil.get_conn('jydb'))
    if len(latest_df) > 0:
        latest_date = latest_df.iloc[0]['EndDate']
        if latest_date is None:
            return pd.DataFrame()
    else:
        return pd.DataFrame()

    try:
        query = """
        SELECT a.*,ifnull(b.Ratio,0) as Ratio
        FROM
        (
            SELECT
            {IndexCode} AS InnerCode 
            ,'{latest_date}' as EndDate
            ,INSERT(TagName,3,0,'-') Style
            FROM jywinnet.SHZQ_StockTag WHERE TagCode IN (10201, 10202, 10203, 10204, 10205, 10206,10207,10208,10209)
        )a
        LEFT JOIN
        (
            SELECT t1.IndexCode InnerCode,t1.EndDate,INSERT(t3.TagName,3,0,'-') Style ,SUM(Weight) Ratio
            FROM 
            (
            SELECT IndexCode,InnerCode,EndDate,Weight FROM jydb.LC_IndexComponentsWeight WHERE IndexCode = {IndexCode}  AND
             EndDate = '{latest_date}'
            )t1
            INNER JOIN
            (
            SELECT InnerCode, StockTagCode FROM jywinnet.SHZQ_StockTagChange
            WHERE StartDate = (SELECT MAX(StartDate) FROM jywinnet.SHZQ_StockTagChange WHERE StartDate <= '{end_date}')
            AND StockTagCode IN (10201, 10202, 10203, 10204, 10205, 10206,10207,10208,10209)
            )t2
            ON t1.InnerCode = t2.InnerCode
            LEFT JOIN jywinnet.SHZQ_StockTag t3
            ON t2.StockTagCode = t3.TagCode
            GROUP BY t1.IndexCode,t1.EndDate , t3.TagName
        )b                      
        ON a.Style=b.Style AND a.InnerCode = b.InnerCode
        """.format(end_date=end_date,IndexCode=index_code,latest_date=latest_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass