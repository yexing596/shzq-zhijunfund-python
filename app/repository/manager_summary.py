import pandas as pd
import numpy as np

from app.utils import *

def get_manager_summary(manager_code, end_date):
    try:
        query = """
        select manager_code, report_date, asset_type, asset_style, industry_concentration,
        industry_preference, industry_stability, stock_holdingtime, bond_concentration, bond_preference,
        bond_stability, bond_holdingtime
        from manager_summary
        where manager_code = '{manager_code}'
        and report_date = (select max(report_date) from manager_summary
        where manager_code = '{manager_code}' and report_date <= '{date}')
        """.format(manager_code=manager_code, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass