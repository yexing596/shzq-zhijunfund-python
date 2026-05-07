import pandas as pd
import numpy as np

from app.utils import *

def get_last_keybond(secucode):

    query = """
    select max(report_date) report_date
    from fund_keybond
    where secucode = '%s'
    """ % (secucode)

    fund_keybond = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_keybond


def get_fund_keybond(secucodes, date):
    query = """
    select report_date, bond_code, bond_abbr, market_value
    from fund_keybond
    where secucode in %s
    and report_date = '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)

    keybond= pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return keybond


def get_fund_keybond_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fk.report_date, fk.secucode, fk.bond_code, fk.bond_abbr, fk.volume, fk.volume_change,
        fk.changes, fk.ratio_nv, fk.market_value
        from manager_funds mf
        left join fund_keybond fk on mf.fund_code = fk.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fk.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fk.report_date >= '{date}'
        and fk.if_in_convertible_term = 0 

        union all

        select qk.report_date, qk.secucode, qk.bond_code, qk.bond_abbr, qk.volume, qk.volume_change,
        qk.changes, qk.ratio_nv, qk.market_value
        from manager_funds mf
        left join qdii_keybond qk on mf.fund_code = qk.secucode 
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

def get_all_keyboond_by_date(secucodes, start_date):
    query = """
    select secucode, report_date, bond_code, bond_abbr, ratio_nv
    from fund_keybond
    where report_date >= '%s'
    and secucode in %s
    """ % (start_date, (str(tuple(secucodes)).replace(',)', ')')))
    main_fund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    query = """
    select secucode, report_date, bond_code, bond_abbr, ratio_nv
    from qdii_keybond
    where report_date >= '%s'
    and secucode in %s
    """ % (start_date, (str(tuple(secucodes)).replace(',)', ')')))
    qdii_fund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    all_keybonds = main_fund.append(qdii_fund)
    return all_keybonds
