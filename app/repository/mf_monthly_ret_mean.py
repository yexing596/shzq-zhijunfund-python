import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_monthly_ret_mean_by_type(year, month, fund_type):
    try:
        query = """
        select year, month, mean_return
        from mf_monthly_ret_mean
        where year = %s
        and month = %s 
        and fund_type = '%s'
        """ % (year, month, fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass