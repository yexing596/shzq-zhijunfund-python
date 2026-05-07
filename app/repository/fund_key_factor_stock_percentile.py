import pandas as pd
from app.utils import *


def get_historical_fund_key_factor_stock_percentile(fund_maincode, start_date, end_date):

    try:
        query = """
        select *
        from fund_key_factor_stock_percentile
        where maincode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        """ % (fund_maincode, start_date, end_date)
        hist_factor_percentile = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        hist_factor_percentile = hist_factor_percentile.sort_values(by='end_date')
        return hist_factor_percentile
    finally:
        pass


def get_last_fund_key_factor_stock_percentile(fund_maincode, start_date, end_date):
    try:
        query = """
        select beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from fund_key_factor_stock_percentile
        where maincode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date desc
        limit 1
        """ % (fund_maincode, start_date, end_date)
        last_factor_percentile = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return last_factor_percentile
    finally:
        pass