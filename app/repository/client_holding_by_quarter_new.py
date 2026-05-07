import pandas as pd
import datetime as dt
from app.utils import *

def get_client_holding_by_quarter(user_id, client_id, date):
    try:
        query = """
        select secucode, amount
        from client_holding_by_quarter
        where user_id = %s 
        and client_id = %s
        and end_date = '%s'
        """ % (user_id, client_id, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_first_client_holding_quarter(user_id, client_id):
    try:
        query = """
        select min(end_date) end_date
        from client_holding_by_quarter
        where user_id = %s 
        and client_id = %s 
        """ % (user_id, client_id)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_client_holding_quarters(user_id, client_id, dividend_reinvest):
    try:
        query = """
        select end_date
        from client_holding_by_quarter
        where user_id = %s 
        and client_id = %s 
        and dividend_reinvest = %s
        order by end_date
        """ % (user_id, client_id, dividend_reinvest)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
