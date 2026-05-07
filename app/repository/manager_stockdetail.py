import pandas as pd
import numpy as np

from app.utils import *


def get_manager_last_stockdetail(manager_code, date):
    try:
        query = """
        select manager_code, manager_name, report_date, stock_code, shares, shares_change
        from manager_stockdetail
        where manager_code = %s
        and report_date = '%s'
        """ % (manager_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass