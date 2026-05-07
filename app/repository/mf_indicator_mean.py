import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_indicator_mean_by_date(fund_type, indicator, end_date):
    try:
        query = """
        select fund_type, %s, period
        from mf_indicator_mean
        where fund_type = '%s'
        and end_date = '%s'
        """ % (indicator, fund_type, end_date)
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return df
    finally:
        pass