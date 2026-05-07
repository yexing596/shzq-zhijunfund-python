import pandas as pd
import numpy as np

from app.utils import *

def get_manager_last_bondrating(manager_code, date):
    try:
        query = """
        select manager_code, manager_name, report_date, rating_type, bond_rating, ratio_nv, market_value
        from manager_bondrating
        where manager_code = %s
        and report_date = '%s'
        """ % (manager_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass