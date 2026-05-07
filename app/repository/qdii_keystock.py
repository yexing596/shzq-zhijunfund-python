import pandas as pd
import numpy as np

from app.utils import *

def get_last_qdii_keystock(secucode):

    query = """
    select report_date, stock_code, shares
    from qdii_keystock
    where secucode = '%s'
    and report_date = (
    select max(report_date)
    from qdii_keystock
    where secucode = '%s')
    """ % (secucode, secucode)

    last_qdii_keystock = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_qdii_keystock


def get_qdii_keystocks(secucodes, date):
    query = """
    select report_date, stock_code, stock_abbr, market_value
    from qdii_keystock
    where secucode in %s
    and report_date = '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)

    keystocks = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return keystocks


def get_qdii_keystock_ratio(secucodes, date):
    try:
        query = """
        select secucode, report_date, sum(ratio_nv) ratio_nv
        from qdii_keystock
        where secucode in %s
        and report_date >= '%s'
        group by secucode, report_date
        """ % (str(tuple(secucodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass