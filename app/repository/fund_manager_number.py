import pandas as pd
from app.utils import *


def get_fund_manager_number(code):
    try:
        query = """
        select InvestAdvisorCode, EndDate, first_class_type, manager_number,rank_num,all_num
        from fund_manager_number
        where InvestAdvisorCode = %s and first_class_type = '全部类型'
        and EndDate = (select max(EndDate) from fund_manager_number)
        """ % code
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass


def get_fund_manager_number_by_date(company_code, end_date):
    try:
        query = """
        select InvestAdvisorCode, EndDate, first_class_type, manager_number,rank_num,all_num
        from fund_manager_number
        where InvestAdvisorCode = %s and first_class_type = '全部类型'
        and EndDate = (select max(EndDate) from fund_manager_number
        where EndDate <= '%s')
        """ % (company_code, end_date)
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass

if __name__ == '__main__':
    ss = get_fund_manager_number(5735)