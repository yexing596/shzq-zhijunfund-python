import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_fund_week_end_date(secucode,start_date,end_date):
    try:
        query = """
        select end_date,weekly_return,year,week
        from mf_weekly_ret
        where end_date >= '%s' and end_date <= '%s'
        and secucode = '%s'
        """ % (start_date,end_date, secucode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


