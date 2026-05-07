import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger


def get_latest_factor_date():
    try:
        query = """
        select TradingDay
        from SHZQ_StockFactorValueS
        order by TradingDay desc 
        limit 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        date = data['TradingDay'].iloc[0]
        return date
    finally:
        pass