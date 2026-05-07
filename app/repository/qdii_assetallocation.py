import pandas as pd
import numpy as np

from app.utils import *

def get_last_qdiiassetallocation(secucode):

    query = """
    select max(report_date) report_date
    from qdii_assetallocation
    where secucode = '%s'
    """ % (secucode)

    last_qdiiassetallocation = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_qdiiassetallocation


def get_qdii_equity_assetallocations(secucodes, date):
    try:
        query = """
        select secucode, report_date, ratio_nv equity_ratio
        from qdii_assetallocation
        where secucode in %s 
        and report_date >= '%s'
        and asset_type_code = 10
        """ % (str(tuple(secucodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass