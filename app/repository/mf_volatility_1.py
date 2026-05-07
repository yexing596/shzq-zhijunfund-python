import pandas as pd
from app.utils import *


def get_volatility_1():
    query = """SELECT * FROM mf_volatility_1 where EndDate = (select max(EndDate) from mf_volatility_1)"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_volatility_quick_selcect(fund_list):
    query = """SELECT InnerCode, EndDate, volatility_36 FROM mf_volatility_1 
    where EndDate = (select max(EndDate) from mf_volatility_1) and InnerCode IN %s""" % str(tuple(fund_list))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data
