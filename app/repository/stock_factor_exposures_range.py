import pandas as pd
from app.utils import *

def get_stock_exposures_range(date):
    try:
        query = """
        select end_date, value_type, beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from stock_factor_exposures_range
        where end_date <= '%s'
        and value_type in ('max', 'min', 'mean')
        order by end_date desc limit 3
        """ % (date)
        stock_exposures_range = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return stock_exposures_range
    finally:
        pass