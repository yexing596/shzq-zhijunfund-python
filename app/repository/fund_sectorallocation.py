import pandas as pd
import numpy as np

from app.utils import *

def get_last_stock_sector(secucode, port_type):

    query = """
    select max(report_date) report_date
    from fund_industryallocation
    where secucode = '%s'
    and port_type = %s
    """ % (secucode, port_type)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data[data['report_date'].notnull()]

    return data


def get_max_stocksector_updatetime(secucode, port_type):
    query = """
    select max(update_time) update_time
    from fund_sectorallocation
    where secucode = '%s'
    and port_type = %s
    """ % (secucode, port_type)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data[data['update_time'].notnull()]

    return data


def get_fund_sectorallocation_by_manager_and_date(manager_code, date, port_type):
    try:
        query = """
        select fs.report_date, fs.secucode, fs.sector, fs.ratio_nv, fs.market_value, fs.port_type
        from manager_funds mf
        left join fund_sectorallocation fs on mf.fund_code = fs.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fs.port_type = {port_type}
        and fs.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fs.report_date >= '{date}' 
        """.format(port_type=port_type, manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass