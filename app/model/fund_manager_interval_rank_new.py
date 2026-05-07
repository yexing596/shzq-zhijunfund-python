# -*- coding: utf-8 -*-
"""
Created on Fri Mar  5 16:02:01 2021
For fund manager composite index analysis in different market scenarios
@author: shau
"""
from __future__ import division
from app.utils import *
import pandas as pd
import numpy as np
import datetime as dt
from pandas.tseries.offsets import DateOffset
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.common.log import logger
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository import QT_TradingDayNew
from datetime import datetime
from multiprocessing import cpu_count
from sqlalchemy import create_engine



# 写入数据库
def insertData(tb, df):
    try:
        # 先删除记录
        engine = create_engine('mysql+pymysql://zhijun:shzq-123@10.2.1.169:3306/test_ye?charset=utf8')
        df.to_sql(tb, engine, if_exists='append', index=False,chunksize=10000)

    except Exception as e:
        print(e)
        #print("insertData" + tb + dic)
        input()

def getFundManagerInfo(tradingDay_3,tradingDay_2,tradingDay_1):
    try:
        query = """
        SELECT * FROM 
        (
            SELECT 
            a.InnerCode as inner_code
            ,a.SecuCode as secu_code
            ,a.ChiNameAbbr as chi_name_abbr
            ,a.manager
            ,a.Duration as duration
            -- ,a.StartDate as start_date
            ,IFNULL(aa.StartDate,a.StartDate) AS start_date
            ,b.third_class_code
            ,b.third_class_type
            ,c.manager_code
            ,c.manager_name
            ,c.accession_date
            ,c.management_time
            ,c.performance
            ,CASE b.first_class_code 
              WHEN 15 THEN d.end_date
              WHEN 14 THEN e.end_date
              ELSE f.end_date END
              AS end_date
            ,CASE b.first_class_code 
              WHEN 15 THEN d.complexnv
              WHEN 14 THEN e.complexnv
              ELSE f.complexnv END
              AS complexnv_last
            FROM
            (
            SELECT InnerCode,SecuCode,ChiNameAbbr,manager,Duration,StartDate FROM `fund_information` WHERE ListedState = 1  AND expire_date IS NULL  
            )a
            LEFT JOIN 
            (
             SELECT * FROM fund_change_new t1 WHERE NOT EXISTS (SELECT * FROM fund_change_new t2 WHERE t1.InnerCode = t2.InnerCode AND t1.StartDate<t2.StartDate) 
             )aa
            ON a.InnerCode = aa.InnerCode
            INNER JOIN
            (
            SELECT innercode,secucode,listed_state,first_class_code,third_class_code,third_class_type FROM `fund_type_orig` 
            -- WHERE third_class_code = 101010
            )b
            ON a.SecuCode = b.secucode
            LEFT JOIN
            (
              --  SELECT * FROM (
              --  SELECT fund_code,manager_code,manager_name,accession_date,management_time,performance
              --  ,ROW_NUMBER() over (PARTITION BY fund_code ORDER BY management_time DESC) AS num1
              --   FROM `manager_funds` WHERE incumbent = 1 
              --   )tt WHERE num1 =1
              SELECT fund_code,manager_code,manager_name,accession_date,management_time,performance FROM `manager_funds` WHERE incumbent = 1 and post_name = 1
            )c
            ON a.SecuCode = c.fund_code 
            LEFT JOIN 
            (
            SELECT end_date,secucode,complexnv FROM `mf_return` WHERE end_date = '{0}' 
            )d
            ON a.SecuCode = d.secucode
            LEFT JOIN 
            (
            SELECT end_date,secucode,complexnv FROM `mf_return` WHERE end_date = '{1}'  
            )e
            ON a.SecuCode = e.secucode
            LEFT JOIN 
            (
            SELECT end_date,secucode,complexnv FROM `mf_return` WHERE end_date = '{2}'  
            union all
            SELECT end_date,secucode,complexnv FROM `mf_mfreturn` WHERE end_date = '{2}' 
            )f
            ON a.SecuCode = f.secucode            
        )aa
        where complexnv_last IS NOT NULL -- AND start_date <=  accession_date
        """.format(tradingDay_3,tradingDay_2,tradingDay_1)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def getReturn(tradingDay,secucodes):
    try:
        query = """
                    SELECT end_date as begin_date,secucode,complexnv FROM `mf_return` WHERE end_date = '{0}' and  secucode in ({1})
                """.format(tradingDay , ','.join(str(secucode) for secucode in secucodes))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def getMfReturn(tradingDay,secucodes):
    try:

        query = """
                   SELECT end_date as begin_date,secucode,complexnv FROM `mf_mfreturn` WHERE end_date = '{0}' and  secucode in ({1})
                """.format(tradingDay , ','.join(str(secucode) for secucode in secucodes))

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def getFundManagerRank(request_id, type):

    # 获取最近一个交易日，FOF类型减3，QD类型减2天，其他类型减一天
    # 当天的日期
    today = dt.datetime.today()
    todayString = str(today)[:10]
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(todayString, 4)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(todayString, 3)
    tradingDay_1 = get_last_tradingday(todayString)
    fundAll = getFundManagerInfo(tradingDay_3, tradingDay_2, tradingDay_1)

    print(fundAll.shape)
    res = []

    def calFundRank(row):
        try:
            #如果待比较的基金转型基金时间大于基金经理任职时间，则不参与排名
            if row["start_date"] > row["accession_date"]:
                return
            #if row["secu_code"] != "540009":
            #    return
            # 只比较同类基金以及startDate在当前之前的基金
            type = row["third_class_code"]
            accessionDate = row["accession_date"]
            fundInfo = fundAll[(fundAll["third_class_code"] == type) & (fundAll["start_date"] <= accessionDate)]
            # 去除待比较基金的其他基金经理的记录
            fundInfo.drop(fundInfo[(fundInfo["secu_code"] == row["secu_code"]) & (fundInfo["manager_name"] != row["manager_name"])].index, inplace= True)
            # 去重，其他基金都只保留一条记录，根据secuCode
            fundInfo.drop_duplicates(subset=['secu_code'], inplace=True)

            print(fundInfo.shape)

            # 获取任职日期前一个交易日净值数据
            lastTradingDayAccession = get_last_tradingday(accessionDate)

            key = 1 if row["third_class_type"] not in ['货币市场基金', '短期理财债券基金'] else 2

            secuCodes = fundInfo["secu_code"].tolist()
            if key == 1:
                returnAll = getReturn(lastTradingDayAccession, secuCodes)
            else:
                returnAll = getMfReturn(lastTradingDayAccession, secuCodes)

            data = pd.merge(fundInfo, returnAll, left_on="secu_code", right_on="secucode", how="left")

            # 待比较基金的第一天净值如果为null，赋值1
            if np.isnan(data[data["secu_code"] == row["secu_code"]]["complexnv"].values.tolist()[0]):
                data.loc[data["secu_code"] == row["secu_code"], "complexnv"] = 1
                data.loc[data["secu_code"] == row["secu_code"], "begin_date"] = lastTradingDayAccession

            # 删除期初净值或者管理时长为null 的值
            data = data.dropna(subset=["complexnv","management_time"])

            data["complexnv_last"] = data["complexnv_last"].astype(float)
            data["complexnv"] = data["complexnv"].astype(float)
            # 区间收益
            data["ratio_interval"] = round(data["complexnv_last"] / data["complexnv"] - 1, 6)
            # 年化区间收益

            data["ratio_interval_annual"] = round(
                pow(data["complexnv_last"] / data["complexnv"], 365 / row["management_time"]) - 1, 6)

            #待比较基金，取performance
            if row["management_time"] > 0:
                data.loc[data["secu_code"] == row["secu_code"], "ratio_interval"] = row["performance"]
                data.loc[data["secu_code"] == row["secu_code"], "ratio_interval_annual"] = round(pow(row["performance"]+1, 365/ row["management_time"]) - 1, 6)

            data.loc[data["ratio_interval_annual"] > 100, "ratio_interval_annual"] = 100
            data.loc[data["ratio_interval_annual"] < -100, "ratio_interval_annual"] = -100

            data['rankn'] = data.ratio_interval.rank(method='min', ascending=False).astype(int)
            data['rank_all'] = len(data['rankn'])
            rankResult = data[data["secu_code"] == row["secu_code"]]
            rankResult["update_date"] = dt.datetime.today()
            del rankResult["secucode"]

            #insertData("fund_manager_rank", rankResult)

            #res.append(data)
            return rankResult
        except Exception as e:
            print(e)
            print("error:"+row["secu_code"])

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
        temp = list(executor.map(calFundRank, [ row for index, row in fundAll.iterrows()]))

    result = pd.concat([df for df in temp])
    result["num"] = result.groupby("secu_code")["management_time"].rank(method= 'first', ascending= False).astype(int)
    #print("v")
    DbHandleUtil.save('fund_manager_rank', result, 'zhijunfund', False, ext_sql="""DELETE FROM fund_manager_rank""")



if __name__ == '__main__':
    pd.set_option('display.max_columns', None)  # 展示所有列
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    result = getFundManagerRank("request_id", "type")

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")



