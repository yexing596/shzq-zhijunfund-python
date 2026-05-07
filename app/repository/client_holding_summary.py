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


def get_clients_of_fund(InnerCode):
    try:
        query = """
        select user_id, client_id, SecuCode, InnerCode, EndDate
        from client_holding_summary
        where InnerCode = %s
        and status = 'active'
        """ % (InnerCode)
        clients_of_fund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return clients_of_fund
    finally:
        pass


def get_client_holding_summary_old(user_id, client_id, InnerCode):
    today = str(dt.datetime.today().date())
    try:
        query = """
        select user_id, client_id, SecuCode, InnerCode, TradingDay, EndDate, UnitNV, CostNV, amount,
        holding_balance, holding_cost, holding_profit, holding_return, holding_period, growth_rate, 
        last_day_return, dividend_reinvest, status, update_time
        from client_holding_summary
        where user_id = %s
        and client_id = %s
        and InnerCode = %s
        and status = 'active'
        and update_time < '%s'
        """ % (user_id, client_id, InnerCode, today)

        client_holding_summary_old = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return client_holding_summary_old
    finally:
        pass


def get_client_current_holding(user_id, client_id):

    try:
        query = """
        select SecuCode, InnerCode, EndDate, holding_balance, holding_cost
        from client_holding_summary
        where user_id = %s
        and client_id = %s
        and status = 'active'
        """ % (user_id, client_id)
        client_current_holding = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_current_holding
    finally:
        pass