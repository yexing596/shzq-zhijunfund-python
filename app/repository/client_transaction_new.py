import pandas as pd
from app.utils import *

def get_client_transaction(user_id, client_id, code, dividend_reinvest):
    try:
        query = """
        select secuCode, innercode, tradingDay, transaction, amount
        from client_transaction
        where secuCode = '%s'
        and create_user = %s
        and client_id = %s
        and status = 'new'
        and dividend_reinvest = %s
        """ % (code, user_id, client_id, dividend_reinvest)
        fund_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_transaction = fund_transaction.sort_values(by='tradingDay')
        return fund_transaction
    finally:
        pass


def get_client_transaction_by_date(user_id, client_id, code, date):
    try:
        query = """
        select secuCode, innercode, tradingDay, transaction, amount
        from client_transaction
        where innercode = %s
        and create_user = %s
        and client_id = %s
        and tradingDay = '%s'
        and status = 'new'
        """ % (code, user_id, client_id, date)
        fund_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_transaction
    finally:
        pass


def get_client_transaction_all(user_id, client_id, dividend_reinvest):
    try:
        query = """
        select secuCode, innercode, tradingDay, transaction, amount, costNV, TransactionFee, dividend_reinvest, reinvest_shares
        from client_transaction
        where create_user = %s
        and client_id = %s
        and status = 'new'
        and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest)
        fund_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_transaction
    finally:
        pass


def get_hist_client_transaction(user_id, client_id, SecuCode, TradingDay, dividend_reinvest):
    try:
        query = """
        select * 
        from client_transaction
        where create_user = %s
        and client_id = %s
        and secuCode = '%s'
        and tradingDay <= '%s'
        and status = 'new'
        and dividend_reinvest = %s
        """ % (user_id, client_id, SecuCode, TradingDay, dividend_reinvest)

        client_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return client_transaction
    finally:
        pass


def get_client_all_transaction(user_id, client_id, TradingDay, dividend_reinvest):
    try:
        query = """
        select * 
        from zhijunfund.client_transaction
        where create_user = %s
        and client_id = %s
        and tradingDay <= '%s'
        and status = 'new'
        and dividend_reinvest = %s
        """ % (user_id, client_id, TradingDay, dividend_reinvest)

        client_all_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return client_all_transaction
    finally:
        pass


def get_first_transaction_date(user_id, client_id):
    try:
        query = """
        select min(tradingDay) tradingDay
        from client_transaction
        where create_user = %s
        and client_id = %s
        and status = 'new'
        """ % (user_id, client_id)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass