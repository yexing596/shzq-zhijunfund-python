import pandas as pd
import numpy as np

from app.utils import *

def get_manager_industryallocation(manager_code, report_dates, standard, port_type):
    try:
        query = """
        select manager_code, report_date, industry, ratio_nv
        from manager_industryallocation
        where manager_code = %s
        and report_date in %s
        and standard = %s
        and port_type = %s
        """ % (manager_code, str(tuple(report_dates)).replace(',)', ')'), standard, port_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_max_updatetime_by_port_type(table_name, manager_code, port_type):

    query = """
    select max(update_time) update_time
    from %s
    where manager_code = %s
    and port_type = %s
    """ % (table_name, manager_code, port_type)

    manager_max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    manager_max_updatetime = manager_max_updatetime[~manager_max_updatetime['update_time'].isnull()]
    return manager_max_updatetime


def get_max_updatetime_for_manager_industry(manager_code, update_time, port_type):
    try:
        query = """
        select distinct report_date
        from manager_industryallocation
        where date_format(report_date,'%c-%e') in ('3-31', '6-30', '9-30', '12-31')
        and manager_code = {manager_code}
        and update_time > '{update_time}'
        and port_type = {port_type}
        """.format(manager_code=manager_code, update_time=update_time,
               port_type=port_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['report_date'].tolist()
        return data
    finally:
        pass


def get_manager_last_industryallocation(manager_code, date, port_type):
    try:
        query = """
        select manager_code, manager_name, report_date, standard, industry, ratio_nv, market_value, port_type
        from manager_industryallocation
        where manager_code = %s
        and report_date = '%s'
        and port_type = %s
        """ % (manager_code, date, port_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass