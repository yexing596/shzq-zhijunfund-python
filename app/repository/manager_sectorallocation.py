import pandas as pd
import numpy as np

from app.utils import *

def get_manager_last_sectorallocation(manager_code, date, port_type):
    try:
        query = """
        select manager_code, manager_name, report_date, sector, ratio_nv, market_value, port_type
        from manager_sectorallocation
        where manager_code = %s
        and report_date = '%s'
        and port_type = %s
        """ % (manager_code, date, port_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass