import pandas as pd
from app.utils import *

def get_stock_style(e_day):
    try:
        query = """
        SELECT *
        FROM stock_style
        WHERE EndDate = '%s'
        """ % (e_day)
        daily_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return daily_data
    finally:
        pass