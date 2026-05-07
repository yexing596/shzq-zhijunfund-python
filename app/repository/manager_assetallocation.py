import pandas as pd
import numpy as np

from app.utils import *

def get_manager_max_updatetime(table_name, manager_code):

    query = """
    select max(update_time) update_time
    from %s
    where manager_code = %s
    """ % (table_name, manager_code)

    manager_max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    manager_max_updatetime = manager_max_updatetime[~manager_max_updatetime['update_time'].isnull()]
    return manager_max_updatetime


def get_max_updatetime_for_manager_data(table_name, manager_code, update_time):
    try:
        query = """
        select distinct report_date
        from {table_name}
        where date_format(report_date,'%c-%e') in ('3-31', '6-30', '9-30', '12-31')
        and manager_code = {manager_code}
        and update_time > '{update_time}'
        """.format(table_name=table_name, manager_code=manager_code,
               update_time=update_time)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['report_date'].tolist()
        return data
    finally:
        pass


def get_manager_last_assetallocation(manager_code, date):
    try:
        query = """
        select manager_code, manager_name, report_date, asset_type, ratio_asset, market_value
        from manager_assetallocation
        where manager_code = %s
        and report_date = '%s'
        """ % (manager_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass