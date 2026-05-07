import pandas as pd
import numpy as np

from app.utils import *

def get_last_qdii_stockdetail(secucode):

    query = """
    select report_date, stock_code, shares
    from qdii_stockdetail
    where secucode = '%s'
    and report_date = (
    select max(report_date)
    from qdii_stockdetail
    where secucode = '%s')
    """ % (secucode, secucode)

    last_qdii_stockdetail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_qdii_stockdetail


def get_qdii_stock_details(secucodes, start_date, end_date):

    query = """
    SELECT secucode, report_date, stock_code, shares, market_value, ratio_nv, stock_abbr
    FROM qdii_stockdetail
    WHERE secucode in %s
    AND report_date >= '%s' AND report_date <= '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), start_date, end_date)
    stock_detail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return stock_detail


def get_qdii_stock_details_all_dates(secucodes):

    query = """
    SELECT secucode, report_date, stock_code, shares, market_value, ratio_nv, stock_abbr
    FROM qdii_stockdetail
    WHERE secucode in %s
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    stock_detail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return stock_detail