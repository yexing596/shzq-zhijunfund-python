import pandas as pd
import numpy as np

from app.utils import *

def get_last_stock_industry(secucode, port_type):

    query = """
    select max(report_date) report_date
    from fund_industryallocation
    where secucode = '%s'
    and port_type = %s
    """ % (secucode, port_type)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data[data['report_date'].notnull()]

    return data


def get_max_stockindustry_updatetime(secucode, port_type):
    query = """
    select max(update_time) update_time
    from fund_industryallocation
    where secucode = '%s'
    and port_type = %s
    """ % (secucode, port_type)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = max_updatetime[max_updatetime['update_time'].notnull()]
    return max_updatetime


def get_fund_industryallocation_by_manager_and_date(manager_code, date, port_type):
    try:
        query = """
        select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.market_value, fi.port_type
        from manager_funds mf
        left join fund_industryallocation fi on mf.fund_code = fi.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fi.port_type = {port_type}
        and fi.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fi.report_date >= '{date}' 
        """.format(port_type=port_type, manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_max_updatetime_for_manager_by_port_type(table_name, secucodes, update_time, port_type):
    try:
        query = """
        select min(report_date) report_date
        from {table_name}
        where date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        and secucode in {secucodes}
        and update_time > '{update_time}'
        and port_type = {port_type}
        """.format(table_name=table_name, secucodes=str(tuple(secucodes)).replace(',)', ')'),
               update_time=update_time, port_type=port_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[~data['report_date'].isnull()]
        if not data.empty:
            data = data['report_date'].iloc[0]
        else:
            data = np.nan
        return data
    finally:
        pass


def get_max_updatetime_for_fund_industry(secucode, update_time, port_type, standard):
    try:
        query = """
        select distinct report_date
        from fund_industryallocation
        where date_format(report_date,'%c-%e') in ('3-31', '6-30', '9-30', '12-31')
        and secucode = '{secucode}'
        and update_time > '{update_time}'
        and port_type = {port_type}
        and standard = {standard}
        """.format(secucode=secucode, update_time=update_time,
               port_type=port_type, standard=standard)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['report_date'].tolist()
        return data
    finally:
        pass


def get_fund_industryallocation(secucode, report_dates, port_type, standard):
    try:
        query = """
        select secucode, report_date, industry, ratio_nv
        from fund_industryallocation
        where secucode = '%s'
        and report_date in %s
        and port_type = %s
        and standard = %s
        """ % (secucode, str(tuple(report_dates)).replace(',)', ')'), port_type, standard)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_industryallocation_by_funds(port_type, secucodes, date):
    try:
        query = """
        select secucode, report_date, industry, standard, ratio_nv
        from fund_industryallocation
        where secucode in %s
        and port_type = %s
        and report_date = (select max(report_date) report_date
        from fund_industryallocation
        where secucode in %s and port_type = %s
        and report_date <= '%s')
        """ % (str(tuple(secucodes)).replace(',)', ')'), port_type,
               str(tuple(secucodes)).replace(',)', ')'), port_type, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass