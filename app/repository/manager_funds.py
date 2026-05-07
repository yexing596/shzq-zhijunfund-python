import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_manager_funds_all():

    try:
        query = """
        select MFI.*, FT.first_class_type
        from (
        select MF.manager_code, MF.fund_code, MF.accession_date, MF.dimission_date, FI.company_code
        from manager_funds MF
        left join fund_information FI
        on MF.fund_code = FI.secucode
        where post_name = 1) MFI
        left join fund_type FT 
        on MFI.fund_code = FT.secucode
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_funds(manager_code):
    try:
        query = """
        select mf.fund_code secucode, mf.accession_date, mf.dimission_date, ft.first_class_type
        from manager_funds mf
        join fund_type ft
        on mf.fund_code = ft.secucode 
        where mf.post_name = 1
        and mf.manager_code = %s
        """ % (manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_size(manager_code, date):
    try:
        query = """
                select mf.manager_code, mf.manager_name, fs.size,  
                mf.fund_code secucode, fs.report_date report_date
                from manager_funds mf
                left join fund_size fs on mf.fund_code  = fs.secucode 
                where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
                and fs.report_date between mf.accession_date 
                and if(mf.dimission_date is null, current_date(), mf.dimission_date)
                and mf.manager_code = {manager_code} and mf.post_name = 1
                and fs.report_date >= '{date}'
                """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_funds_by_manager_code(manager_code):
    try:
        query = """select mf.manager_code, mf.manager_name, mf.fund_code, mf.accession_date, mf.dimission_date, fs.report_date, fs.size
        from manager_funds mf join fund_size fs
        on mf.fund_code = fs.secucode
        where mf.post_name = 1 and fs.report_date >= mf.accession_date and (fs.report_date <= mf.dimission_date or mf.dimission_date is null)
        and mf.manager_code = {manager_code} 
        and fs.report_date between mf.accession_date and nullif(current_date, mf.dimission_date)
        order by mf.manager_code""".format(manager_code=manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_managers(secucodes):
    try:
        query = """
        select manager_code PersonalCode, fund_code SecuCode
        from manager_funds
        where fund_code in %s
        and post_name = 1
        and incumbent = 1
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_changes(secucodes, s_day):
    try:
        query = """
        select manager_code, fund_code SecuCode, accession_date, dimission_date
        from manager_funds
        where fund_code in %s
        and (accession_date > '%s' or dimission_date > '%s') 
        and post_name = 1
        order by fund_code, accession_date
        """ % (str(tuple(secucodes)).replace(',)', ')'), s_day, s_day)
        fund_pool = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_pool
    finally:
        pass


def get_fund_manager_hist(secucodes):
    try:
        query = """
        select manager_code, fund_code SecuCode, accession_date, dimission_date
        from manager_funds
        where fund_code in %s 
        and post_name = 1
        order by fund_code, accession_date
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_fund_pool(personal_id):
    try:
        query = """select mf.fund_code SecuCode, mf.accession_date BeginDate, mf.dimission_date EndDate, 
        mf.performance Performance, mf.management_time ManagementTime, fi.ChiNameAbbr, fi.InnerCode
        from manager_funds mf inner join fund_information fi on mf.fund_code = fi.SecuCode
        where mf.manager_code = %s and mf.post_name = 1""" % personal_id
        fund_pool = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_pool
    finally:
        pass


def get_funds_all():
    try:
        query = """select distinct MF.manager_code PersonalCode, MF.fund_code SecuCode, fi.maincode,
        MF.accession_date AccessionDate, MF.dimission_date DimissionDate, MF.performance Performance, 
        MF.management_time ManagementTime, fi.company, fi.size, fi.company_code, frc.company_simple, 
        ft.third_class_type first_class_type, fi.ChiNameAbbr, fi.StartDate, fi.expire_date
        from manager_funds MF inner join fund_information fi on MF.fund_code = fi.SecuCode
        inner join fund_rating_company frc on frc.company_code = fi.company_code
        left join fund_type_orig ft on ft.secucode = MF.fund_code 
        where MF.post_name = 1;
        """
        fund_pool = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_pool
    finally:
        pass


def get_manager_code_name(secucode, date):
    try:
        query = """
        select manager_code,manager_name
        from manager_funds
        where fund_code='{}' and accession_date <'{}' and(dimission_date >'{}' or dimission_date is null)  
        and post_name =1
        """.format(secucode, date, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).values.tolist()
        return data
    finally:
        pass


def get_fund_managers_by_date(fund_secucode, end_date):
    try:
        query = """
        select manager_code, manager_name
        from manager_funds
        where fund_code = '%s'
        and accession_date <= '%s'
        and (dimission_date >= '%s' or dimission_date is null)
        and post_name = 1
        """ % (fund_secucode, end_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_managers_by_all_date(fund_secucode, end_date):
    try:
        query = """
        select a.manager_code, a.manager_name, a.dimission_date
        from manager_funds a
		left join 
		(SELECT PersonalCode,max(EmploymentAll) EmploymentAll FROM jydb.MF_ManagerExperience group by PersonalCode) b
		on a.manager_code = b.PersonalCode
        where a.fund_code = '%s'
        and a.accession_date <= '%s'
        and a.post_name = 1
        order by b.EmploymentAll desc
        """ % (fund_secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass



def get_funds_under_management_by_date(manager_code, end_date):
    try:
        query = """
        select mf.fund_code, fi.maincode, fi.main_secucode, mf.accession_date, mf.dimission_date
        from manager_funds mf
        join fund_information fi
        on mf.fund_code = fi.secucode
        where mf.manager_code = %s 
        and mf.post_name = 1
        and mf.accession_date <= '%s'
        and (mf.dimission_date >= '%s' or mf.dimission_date is null)
        """ % (manager_code, end_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_total_funds_by_date(manager_code, end_date):
    try:
        query = """
        select mf.fund_code, fi.maincode, mf.accession_date, mf.dimission_date,fi.main_secucode
        from manager_funds mf
        join fund_information fi
        on mf.fund_code = fi.secucode
        where mf.manager_code = %s 
        and mf.post_name = 1
        and mf.accession_date <= '%s'
        """ % (manager_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_manager_type_date(date):
    try:
        query = """
        select f.secucode,m.manager_code,m.manager_name,f.start_date,ft.third_class_type fund_type,
        m.accession_date manager_accession_date ,f.main_secucode main_secucode
    from manager_funds m
    join (SELECT secucode,StartDate start_date,main_secucode
          FROM fund_information
          where  ListedState not in (5,9)  and  StartDate <='{}'
          and (expire_date <= '{}' or expire_date is null)) f on
    f.secucode = m.fund_code
    and m.incumbent =1 and  m.post_name =1
    join fund_type ft on ft.secucode= m.fund_code
        """.format(date, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_manager_max_date():
    try:
        query = """
                 select max(end_date) end_date
                from manager_fund_max_rank
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            data = []
        else:
            data = data['end_date'].tolist()[0]
        return data
    finally:
        pass