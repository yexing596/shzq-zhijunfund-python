import pandas as pd
from app.utils import *


def get_key_factor_mean_stock_percentile(date, fund_type):
    try:
        query = """
        select end_date, value_type, beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from fund_key_factor_stock_percentile_range
        where end_date <= '%s'
        and value_type = 'mean'
        and third_class_type = '%s'
        order by end_date desc limit 1
        """ % (date, fund_type)
        factor_exposure_range = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return factor_exposure_range
    finally:
        pass