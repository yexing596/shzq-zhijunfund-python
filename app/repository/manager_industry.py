import pandas as pd
from app.utils import *

def get_saved_manager_codes():
    try:
        query = "select distinct manager_code from manager_industry;"
        code_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return code_data
    finally:
        pass

def get_manager_industry_alloc(manager_codes):
    codes_str = ','.join(['\'' + str(code) + '\'' for code in manager_codes])
    query = f"""
        SELECT manager_code, report_date, industry_name, nv, ratio_in_nv, ratio_in_stock, market_value
        FROM manager_industry
        WHERE manager_code in ({codes_str})
        AND standard = 28 AND port_type = 1 AND (manager_code, report_date) in(
        SELECT manager_code, MAX(report_date) FROM manager_industry
        WHERE manager_code in ({codes_str}) AND standard = 28 AND port_type = 1
        GROUP BY manager_code)
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data