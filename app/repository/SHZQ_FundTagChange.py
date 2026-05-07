import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fundtag(fund_innercode, end_date):
    try:
        query = """
        select FT.FundTagName
        from MFE_FundTag FT join (
        select FC.FundTag
        from SHZQ_FundTagChange FC
        where InnerCode = {innercode}
        and StartDate < '{date}'
        and EndDate > '{date}'
        and FundTag in (101810, 101811, 101812, 101813, 101814, 101815, 101816, 101817, 101818)) FG 
        on FT.FundTagCode = FG.FundTag 
        """.format(innercode=fund_innercode, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


# 获取产品属性标签
# 20251104 从SHZQ_FundTagChange同步1213开头的标签取消，改为从SHZQ_PubFundTagChange同步
def get_shzq_fundtag_cpsx():
    try:
        query = """
            (
                SELECT a.FundTagName AS label, a.FundTagCode AS label_code, b.InnerCode, c.SecuCode 
                FROM (
                    SELECT * FROM jywinnet.MFE_FundTag 
                    WHERE FNodeCode IN (1018, 1019, 1020, 1021, 1022, 1023)
                ) a
                INNER JOIN (
                    SELECT * FROM jywinnet.SHZQ_FundTagChange 
                    WHERE ifeffected = 1
                ) b ON a.FundTagCode = b.FundTag
                INNER JOIN (
                    select InnerCode, SecuCode from zhijunfund.fund_information
                    union  
                    select aa.InnerCode, bb.SecuCode from jydb.HK_RMFArchives aa inner join jydb.HK_SecuMain bb
                    on aa.InnerCode =bb.InnerCode
                ) c ON b.innercode = c.innercode
            )
            
            union all
            
            (
                SELECT d.FundTagName AS label, d.FundTagCode AS label_code, d.InnerCode, c.SecuCode 
                FROM (
                    SELECT a.InnerCode, b.FundTagName, b.FundTagCode 
                    FROM jywinnet.SHZQ_PubFundTagChange a 
                    INNER JOIN jywinnet.MFE_FundTag b on b.FundTagCode = a.FundTag
                    WHERE a.ifeffected = 1
                ) d
                INNER JOIN (
                    select InnerCode, SecuCode from zhijunfund.fund_information
                    union  
                    select aa.InnerCode, bb.SecuCode from jydb.HK_RMFArchives aa inner join jydb.HK_SecuMain bb
                    on aa.InnerCode =bb.InnerCode
                ) c ON d.innercode = c.innercode
            )
            
            union all
            
            (
             SELECT a.FundTagItem AS label, a.FundTagCode AS label_code, a.InnerCode, c.SecuCode 
             FROM 
             (select InnerCode, FundTagCode, FundTagItem from jywinnet.SHZQ_FundTagChangeText WHERE ifeffected = 1) a 
            INNER JOIN zhijunfund.fund_information c ON a.innercode = c.innercode
            )
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

##获取产品属性标签历史
def get_shzq_hist_fundtag_cpsx():
    try:
        query = """
            SELECT 
            LEFT(c.SecuCode,6) AS secucode, b.StartDate AS start_date, b.EndDate AS end_date,
            a.FundTagName AS label
            FROM 
            (
            SELECT FundTagName,FundTagCode FROM jywinnet.MFE_FundTag 
            WHERE FNodeCode IN (1018)
            ) a
            INNER JOIN 
            (
            SELECT innercode,StartDate,EndDate,FundTag FROM jywinnet.SHZQ_FundTagChange
            )b 
            ON a.FundTagCode = b.FundTag
            INNER JOIN zhijunfund.fund_information c
            ON b.innercode = c.innercode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_all_funds_hist_tag():
    try:
        query = """
            SELECT 
            c.SecuCode AS secucode, b.StartDate AS start_date, b.EndDate AS end_date,
            a.FundTagName AS label
            FROM 
            (
            SELECT FundTagName,FundTagCode FROM jywinnet.MFE_FundTag 
            WHERE FNodeCode IN (1018)
            ) a
            INNER JOIN 
            (
            SELECT innercode,StartDate,EndDate,FundTag FROM jywinnet.SHZQ_FundTagChange
            )b 
            ON a.FundTagCode = b.FundTag
            INNER JOIN zhijunfund.fund_information c
            ON b.innercode = c.innercode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

