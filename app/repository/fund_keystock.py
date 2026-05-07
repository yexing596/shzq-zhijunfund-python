import pandas as pd
import numpy as np
from app.utils.tuck import codeverter

from app.utils import *

def get_last_keystock(secucode):

    query = """
    select max(report_date) report_date
    from fund_keystock
    where secucode = '%s'
    """ % (secucode)

    last_keystock = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_keystock


def get_fund_keystocks_by_date(secucodes, date):
    query = """
    select secucode, stock_innercode, report_date, stock_code, ratio_nv
    from fund_keystock
    where secucode in %s
    and report_date = '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)

    keystocks = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return keystocks


def get_fund_keystock_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fk.report_date, fk.secucode, fk.stock_code, fk.stock_abbr, fk.shares, fk.shares_change,
        fk.changes, fk.ratio_nv, fk.market_value, fk.industry
        from manager_funds mf
        left join fund_keystock fk on mf.fund_code = fk.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fk.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fk.report_date >= '{date}' 
        
        union 
        
        select qk.report_date, qk.secucode, qk.stock_code, qk.stock_abbr, qk.shares, qk.shares_change,
        qk.changes, qk.ratio_nv, qk.market_value, qk.industry
        from manager_funds mf
        left join qdii_keystock qk on mf.fund_code = qk.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and qk.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and qk.report_date >= '{date}' 
        """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_fund_keystock_ratio(secucodes, date):
    try:
        query = """
        select secucode, report_date, sum(ratio_nv) ratio_nv
        from fund_keystock
        where secucode in %s
        and report_date >= '%s'
        group by secucode, report_date
        """ % (str(tuple(secucodes)).replace(',)', ')'), date)

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass


def get_fund_keystocks_since_date(secucodes, date):
    try:
        query = """
        select secucode, report_date, stock_code, ratio_nv
        from fund_keystock
        where secucode in {secucodes}
        and report_date >= '{date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=date)

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass

def read_fund_keystocks(fund_code, current_date):
    query = f"""
            select distinct report_date, stock_code, 
                            stock_abbr, shares
            from zhijunfund.fund_keystock
            where secucode = '{fund_code}'
            and report_date <= '{current_date}'
            """
    data_key = pd.read_sql(query, DbUtil.get_conn())
    return data_key


@codeverter(mode='s2i', col_name='stock_code', secu_type='stock')
def read_fund_keystock_for_valuation(fund_list, homogeneous=False, **kwargs):
    current_date = kwargs.get('date', pd.to_datetime('today').strftime("%Y-%m-%d"))
    _w = kwargs.get('weights')
    query = f"""
            select distinct secucode, report_date, 
                            stock_code, market_value
            from zhijunfund.fund_keystock
            where secucode in {str(tuple(fund_list)).replace(',)', ')')}
            and report_date <= '{current_date}'
            and report_date > (select date('{current_date}') - interval 1 year)
            """
    data = pd.read_sql(query, DbUtil.get_conn())
    if homogeneous:
        data = data[data['report_date'] == current_date].reset_index(drop=True)
    else:
        data = data.groupby('secucode') \
            .apply(lambda x: x[x['report_date'] == x['report_date'].max()]).reset_index(drop=True)

    return data


def get_fund_keystocks_by_code_and_date(secucode, date):
    query = """
    select stock_code, report_date, ratio_nv
    from fund_keystock
    where secucode = '%s'
    and report_date = '%s'
    """ % (secucode, date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_keystocks_by_one_date(date):
    query = """
    select secucode, report_date, stock_code, ratio_nv
    from fund_keystock
    where report_date = '%s'
    """ % (date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_keystocks_since_one_date(date):
    try:
        query = """
        select secucode, report_date, stock_code, ratio_nv
        from fund_keystock
        where report_date >= '{date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(date=date)

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass
