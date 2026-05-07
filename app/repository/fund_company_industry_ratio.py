import pandas as pd
from app.utils import *

def get_company_industry(code):
    try:
        query = """
        select InvestAdvisorCode, EndDate,Industry, ratio
        from fund_company_industry_ratio
        where InvestAdvisorCode = %s and EndDate = (select max(EndDate) from fund_company_industry_ratio)
        """ % code
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return funds_by_company
    finally:
        pass