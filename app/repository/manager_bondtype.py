import pandas as pd
import numpy as np

from app.utils import *

def get_manager_bondtype(manager_code, report_dates):
    try:
        query = """
        select manager_code, report_date, bond_type, ratio_nv
        from manager_bondtype
        where manager_code = %s
        and report_date in %s
        """ % (manager_code, str(tuple(report_dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_manager_last_bondtype(manager_code, date):
    try:
        query = """
        select manager_code, manager_name, report_date, bond_type, ratio_nv, market_value
        from manager_bondtype
        where manager_code = %s
        and report_date = '%s'
        """ % (manager_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass