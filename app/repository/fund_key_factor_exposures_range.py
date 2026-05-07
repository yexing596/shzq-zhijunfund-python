import pandas as pd
from app.utils import *
from app.common.log import logger

def get_key_factor_exposures_range(date):
    try:
        query = """
        select end_date, value_type, beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from fund_key_factor_exposures_range
        where end_date <= '%s'
        and value_type in ('max', 'min')
        order by end_date desc limit 2
        """ % (date)
        factor_exposures_range = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return factor_exposures_range
    finally:
        pass