import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_sw_return(start_date, end_date):
    try:
        query = """
                      SELECT sin.FactorID index_code,sin.FactorName index_name, 
                      log(sra.FactorGrowthRate+1) growth_log_rate,
                      sra.TradingDay end_date
                      FROM SHZQ_StockFactorInfo sin join SHZQ_StockFactorGrowthRate sra
                      on  sin.FactorID = sra.FactorID
                      and  sin.FactorType =4 and sra.TradingDay >='{}' and sra.TradingDay <='{}'
                      order by sra.TradingDay
                    """.format(start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_last_sw_date_before_date(date):
    try:
        query = """
        SELECT sra.TradingDay end_date
                      FROM SHZQ_StockFactorInfo sin join SHZQ_StockFactorGrowthRate sra
                      on  sin.FactorID = sra.FactorID
                      and  sin.FactorType =4 and sra.TradingDay <'{}'
                      order by sra.TradingDay desc 
                      limit 1
        """.format(date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass



def get_last_barra_date_before_date(date):
    try:
        query = """
        SELECT sra.TradingDay end_date
                      FROM SHZQ_StockFactorInfo sin join SHZQ_StockFactorGrowthRate sra
                      on  sin.FactorID = sra.FactorID
                      and  sin.FactorType = 3 and sra.TradingDay <'{}'
                      order by sra.TradingDay desc 
                      limit 1
        """.format(date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass

def get_barra_return(start_date, end_date):
    try:
        query = """
                      SELECT sin.FactorID index_code,sin.FactorName index_name, 
                      log(sra.FactorGrowthRate+1) growth_log_rate,
                      sra.TradingDay end_date
                      FROM SHZQ_StockFactorInfo sin join SHZQ_StockFactorGrowthRate sra
                      on  sin.FactorID = sra.FactorID
                      and  sin.FactorType =3 and sra.TradingDay >='{}' and sra.TradingDay <='{}'
                      order by sra.TradingDay
                    """.format(start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass