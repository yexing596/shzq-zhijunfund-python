import pandas as pd
from app.utils import *


def get_company_information(company_code):
    try:
        query = """
        select company, start_date
        from fund_company_information
        where company_code = %s
        """ % (company_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_company_info():
    try:
        query = """
                select distinct company_code InvestAdvisorCode, company, 
                company_abbr
                from fund_company_information
                
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_info_data
    finally:
        pass


def advisor_establishment_date():
    try:
        query = """
                select distinct company_code InvestAdvisorCode, company InvestAdvisorName, start_date EstablishmentDate
                from fund_company_information
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass