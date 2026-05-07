import pandas as pd
from app.utils import *


def get_company_fund_num(code):
    try:
        query = """
        select InvestAdvisorCode, EndDate, first_class_type, fund_number,rank_num,all_num
        from fund_number_by_company
        where InvestAdvisorCode = %s and first_class_type in ('全部类型','非货币理财','股票型','混合型','债券型')
        and EndDate = (select max(EndDate) from fund_number_by_company)
        """ % code
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass


def get_company_fund_num_by_date(code, end_date):
    try:
        query = """
        select count(distinct MainCode) number from fund_information 
        where company_code = %s and StartDate <= '%s' and (expire_date >= '%s' or expire_date is null)
        """ % (code, end_date, end_date)
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return funds_by_company
    finally:
        pass

if __name__ == '__main__':
    ss = get_company_fund_num(5735)