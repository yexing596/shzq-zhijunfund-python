import pandas as pd
from app.utils import *

def get_last_factor_model_date():
    try:
        query = """
        SELECT TradingDay
        FROM index_risk_forecast
        WHERE SecuCode = '000300'
        ORDER BY TradingDay DESC
        limit 1
        """
        last_factor_model_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        last_factor_model_date = last_factor_model_date.TradingDay.iloc[0]
        return last_factor_model_date
    finally:
        pass