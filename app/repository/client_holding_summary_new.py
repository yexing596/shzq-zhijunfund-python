import pandas as pd
import datetime as dt
from app.utils import *

def get_clients_all_funds():
    try:
        query = """
        select user_id, client_id, SecuCode, InnerCode, EndDate
        from client_holding_summary
        where status = 'active'
        """
        clients_all_funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return clients_all_funds
    finally:
        pass


def get_client_current_holding(user_id, client_id, dividend_reinvest):

    try:
        query = """
        select SecuCode, InnerCode, EndDate, holding_balance, holding_cost
        from client_holding_summary
        where user_id = %s
        and client_id = %s
        and dividend_reinvest = %s
        and status = 'active'
        """ % (user_id, client_id, dividend_reinvest)
        client_current_holding = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_current_holding
    finally:
        pass