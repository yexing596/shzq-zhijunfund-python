import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_yearly_ret_mean_by_type(year, fund_type):
    try:
        query = """
        select year, mean_return
        from mf_yearly_ret_mean
        where year = %s
        and fund_type = '%s'
        """ % (year, fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass