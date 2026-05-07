import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger


def get_mfund_return_by_period(fund_code, start, end):
    try:
        query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_mfreturn
        WHERE secucode = '%s'
        and end_date >= '%s'
        and end_date < '%s'
        """ % (fund_code, start, end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def get_mfund_ret_by_fund(secucode):
    query = """
    select innercode, secucode, end_date, complex_log_return
    from mf_mfreturn
    where secucode = '%s'
    order by end_date 
    """ % (secucode)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_mfund_ret(secucode, date):
    try:
        query = """
        select innercode, secucode, end_date, complex_log_return
        from mf_mfreturn
        where secucode = '%s'
        and end_date >= '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfund_ret_exclude_start_date(secucode, start_date, end_date):
    try:
        query = """
        select secucode, end_date, complex_log_return
        from mf_mfreturn
        where secucode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date
        """ % (secucode, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfund_begin_netvalue(secucodes, date):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, min(end_date) end_date
    from mf_mfreturn
    where secucode in %s
    and end_date >= '%s'
    group by secucode) dt
    join mf_mfreturn mf
    where mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_mfund_end_netvalue(secucodes):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, max(end_date) end_date
    from mf_mfreturn
    where secucode in %s
    group by secucode) dt
    join mf_mfreturn mf
    where mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_mfund_before_begin_netvalue(secucodes, date):
    query = """
    select mf.secucode, mf.end_date, mf.complexnv
    from 
    (select secucode, max(end_date) end_date
    from mf_mfreturn
    where secucode in %s
    and end_date < '%s'
    group by secucode) dt
    join mf_mfreturn mf
    where mf.secucode = dt.secucode
    and mf.end_date = dt.end_date
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_monetary_min_date_by_updatetime(secucode, date):
    try:
        query = """
        select min(end_date) end_date
        from mf_mfreturn
        where secucode = '%s'
        and update_time > '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_monetary_min_date_by_end_date(secucode, date):
    try:
        query = """
        select min(end_date) end_date
        from mf_mfreturn
        where secucode = '%s'
        and end_date > '%s'
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_monetary_fund_historical_return(fund_codes, start, end):

    query = """
    select secucode SecuCode, end_date TradingDay, complex_log_return log_return
    from mf_mfreturn
    where secucode in %s
    and end_date >= '%s'
    and end_date <= '%s'
    """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
    fund_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_returns = fund_returns.sort_values(by=['SecuCode', 'TradingDay'])
    fund_returns['log_return'] = fund_returns['log_return'].astype('float')

    return fund_returns


def get_last_mf_nv_date_before_date(secucode, date):
    try:
        query = """
        select end_date
        from mf_mfreturn
        where secucode = '%s'
        and end_date < '%s'
        order by end_date desc 
        limit 1
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_daily_growth(secucode, start_date, end_date):
    try:
        query = """
        select end_date TradingDay, complex_log_return as fund_return 
        from mf_mfreturn
        where secucode = '%s'  
        and end_date >= '%s' and end_date <= '%s' order by end_date
        """ % (secucode, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
