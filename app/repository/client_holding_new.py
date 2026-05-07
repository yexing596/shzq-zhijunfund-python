import pandas as pd
import datetime as dt
from app.utils import *

def get_client_current_holding(user_id, dividend_reinvest):

    try:
        query = """
        select * 
        from client_holding
        where user_id = %s
        and dividend_reinvest = %s
        and status = 'active'
        """ % (user_id, dividend_reinvest)
        client_holdings_by_user = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_holdings_by_user

    finally:
        pass


def get_client_current_holding_by_fund(innercode):

    try:
        query = """
        select *
        from client_holding
        where InnerCode = %s
        and status = 'active'
        """ % (innercode)
        holding_by_fund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return holding_by_fund

    finally:
        pass


def get_client_holding_old(user_id, client_id, InnerCode):
    today = str(dt.datetime.today().date())
    try:
        query = """
        select user_id, client_id, SecuCode, InnerCode, TradingDay, EndDate, UnitNV, CostNV, amount,
        holding_balance, holding_cost, holding_profit, holding_return, holding_period, growth_rate, 
        last_day_return, dividend_reinvest, status, update_time
        from client_holding
        where user_id = %s
        and client_id = %s
        and InnerCode = %s
        and status = 'active'
        and update_time < '%s'
        """ % (user_id, client_id, InnerCode, today)

        client_holding_old = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return client_holding_old
    finally:
        pass