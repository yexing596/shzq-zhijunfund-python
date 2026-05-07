import pandas as pd
import numpy as np

from app.utils import *

def get_last_bondtype(secucode):

    query = """
    select max(report_date)
    from fund_bondtype
    where secucode = '%s'
    """ % (secucode)

    fund_keybond = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_keybond


def get_fund_bondtype(secucodes, date):
    query = """
    select report_date, secucode, bond_type, market_value
    from fund_keybond
    where secucode in %s
    and report_date = '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)

    keybond= pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return keybond


def get_fund_bondtype_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fbt.report_date, fbt.secucode, fbt.bond_type, fbt.ratio_nv, fbt.market_value
        from manager_funds mf
        left join fund_bondtype fbt on mf.fund_code = fbt.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fbt.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fbt.report_date >= '{date}' 

        """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_max_updatetime_for_fund_data(table_name, secucode, update_time):
    try:
        query = """
        select distinct report_date
        from {table_name}
        where date_format(report_date,'%c-%e') in ('3-31', '6-30', '9-30', '12-31')
        and secucode = '{secucode}'
        and update_time > '{update_time}'
        """.format(table_name=table_name, secucode=secucode,
               update_time=update_time)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['report_date'].tolist()
        return data
    finally:
        pass



def get_fund_bondtype_by_dates(secucode, report_dates):
    try:
        query = """
        select secucode, report_date, bond_type, ratio_nv
        from fund_bondtype
        where secucode = '%s'
        and report_date in %s
        """ % (secucode, str(tuple(report_dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_bond_ratio_nv(code_list, today, eday):
    query = f"""select fb.secucode, fb.report_date, fb.bond_type, fb.ratio_nv, ft.first_class_code, ft.second_class_code
                from fund_bondtype fb inner join fund_type ft
                on fb.secucode =  ft.secucode
                where fb.report_date <= '{today}'
                and fb.report_date > '{eday}'
                and fb.secucode in {str(tuple(code_list)).replace(',)', ')')}
                order by fb.secucode asc, fb.report_date asc
                """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data