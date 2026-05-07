import pandas as pd
from app.utils import *

def get_fund_change():
    try:
        query = "select InnerCode, LastInnerCode from fund_change;"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_change_by_code(innercode):
    try:
        query = """
        select InnerCode, StartDate
        from fund_change
        where InnerCode = %s 
        """ % (innercode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass