import pandas as pd
from app.utils import *


def get_manager_total_exp():
    try:
        query = """
                select distinct PersonalCode, EmploymentAll/12 years 
                from MF_ManagerExperience where Incumbent=1
                """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_info_manager():
    query = """select mfm.PersonalCode manager_code, fi.ChineseName manager_name, mfm.InvestAdvisorCode company_code, mfm.BeginDate begin_date,
               mfm.EndDate end_date, mfm.EmploymentCompany employment_company, mfm.EmploymentAverage employment_average,
               mfm.EmploymentAll employment_all, mfm.Incumbent incumbent
                from MF_ManagerExperience mfm join zhijunfund.fund_manager_information fi
                on mfm.personalcode = fi.PersonalCode"""
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data
