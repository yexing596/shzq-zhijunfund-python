import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_quarterly_ret_mean_by_type(year, quarter, fund_type):
    try:
        query = """
        select year, quarter, mean_return
        from mf_quarterly_ret_mean
        where year = %s
        and quarter = %s 
        and fund_type = '%s'
        """ % (year, quarter, fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass