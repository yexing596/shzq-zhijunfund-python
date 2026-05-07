
import pandas as pd
from app.utils import *

def get_saved_fund_codes():
    try:
        query = "select distinct secucode from fund_industry;"
        code_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return code_data
    finally:
        pass

def get_saved_report_dates(secucode):
    query = f"""
    SELECT distinct report_date
    FROM fund_industry
    WHERE secucode = '{secucode}'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data['report_date'].to_list()

def get_fund_with_industry_data():
    query = f"""
                SELECT DISTINCT secucode FROM fund_industry 
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data