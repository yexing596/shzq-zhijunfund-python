import pandas as pd
from app.utils import *


def get_company_size(code):
    try:
        query = """
        select InvestAdvisorCode, EndDate, first_class_type, NV,rank_num,all_num
        from fund_company_size
        where InvestAdvisorCode = %s and first_class_type in ('全部类型','非货币理财')
        """ % code
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass


def get_company_size_all_type_latest(code):
    try:
        query = """
        select InvestAdvisorCode, EndDate, first_class_type, NV,rank_num,all_num
        from fund_company_size
        where InvestAdvisorCode = %s
        and EndDate = (
        select max(EndDate)
        from fund_company_size
        where InvestAdvisorCode = %s
        )
        """ % (code, code)
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass


def get_company_size_all_type_by_date(code, end_date):
    try:
        query = """
        select InvestAdvisorCode, EndDate, label, NV,rank_num,all_num
        from fund_company_size_by_label
        where InvestAdvisorCode = %s
        and EndDate = (
        select max(EndDate)
        from fund_company_size
        where InvestAdvisorCode = %s
        and EndDate <= '%s'
        )
        """ % (code, code, end_date)
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds_by_company = funds_by_company.sort_values(by='EndDate')
        return funds_by_company
    finally:
        pass


if __name__ == '__main__':
    ss = get_company_size(5735)
