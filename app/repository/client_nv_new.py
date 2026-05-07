import pandas as pd
import datetime as dt
from app.utils import *

def get_client_nv(user_id, client_id, dividend_reinvest):
    try:
        query = """
        select user_id, client_id, end_date, daily_return
        from client_nv
        where user_id = %s 
        and client_id = %s
        and dividend_reinvest = %s
        order by end_date 
        """ % (user_id, client_id, dividend_reinvest)
        client_nv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_nv
    finally:
        pass

def get_client_nv_by_date(user_id, client_id, end_date, dividend_reinvest):
    try:
        query = """
        select user_id, client_id, end_date, daily_return
        from client_nv
        where user_id = %s 
        and client_id = %s
        and dividend_reinvest = %s
        and end_date <= '%s'
        order by end_date 
        """ % (user_id, client_id, dividend_reinvest, end_date)
        client_nv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_nv
    finally:
        pass