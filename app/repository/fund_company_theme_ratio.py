import pandas as pd
from app.utils import *

def get_company_theme(code):
    try:
        query = """
        select InvestAdvisorCode, theme_label, ratio, interval_return_12,ir_12_rank
        from fund_company_theme_ratio
        where InvestAdvisorCode = %s
        """ % code
        funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return funds_by_company
    finally:
        pass