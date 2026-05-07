import pandas as pd
from app.utils import *


def get_fund_ability():
    try:
        query = "select max(EndDate) EndDate from fund_rating_fund_ability;"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        end_date = data['EndDate'].iloc[0]
        query = """select InnerCode, SecuCode, market_timing, allocation_effect, 
        selection_effect, defensive, offensive from fund_rating_fund_ability 
        where EndDate = '%s'
        """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
