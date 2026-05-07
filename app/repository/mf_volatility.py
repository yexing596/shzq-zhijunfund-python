import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_non_monetary_fund_risk(risk_names, rank_queries):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_volatility
        where end_date = 
            (select max(end_date) from mf_volatility) 
        and fund_type not in ('货币市场基金', '短期理财债券基金', '保本型')
        """.format(risk_names=','.join(risk_names), rank_names=','.join(rank_queries))
        risk_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return risk_rank
    finally:
        pass

def get_non_monetary_fund_risk_day(risk_names, rank_queries, baseDate):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_volatility
        where end_date = '{baseDate}'
        and fund_type not in ('货币市场基金', '短期理财债券基金', '保本型')
        """.format(risk_names=','.join(risk_names), rank_names=','.join(rank_queries), baseDate=baseDate)
        risk_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return risk_rank
    finally:
        pass

def get_non_monetary_fund_risk_day_test(risk_names, rank_queries, baseDate):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_volatility
        where end_date = '{baseDate}'
        and fund_type not in ('货币市场基金', '短期理财债券基金', '保本型')
        """.format(risk_names=','.join(risk_names), rank_names=','.join(rank_queries), baseDate=baseDate)
        risk_rank = pd.read_sql(query, DbUtil.get_conn('tmp'))
        return risk_rank
    finally:
        pass

def get_mf_rerun_log_day( baseDate):
    try:
        query = """select * from mf_rerun_log
        where end_date = '{baseDate}'
        """.format(baseDate=baseDate)
        risk_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return risk_rank
    finally:
        pass