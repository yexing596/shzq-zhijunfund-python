import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_index_indicator(indicator, index_code):
    try:
        query = """
        select %s, period
        from index_indicators
        where EndDate = (select max(EndDate) from index_indicators where code = '%s')
        and code = '%s'
        """ % (indicator, index_code, index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_indicator_by_date(index_code, indicator, end_date):
    try:
        query = """
        select code index_code, %s, period
        from index_indicators
        where code = '%s'
        and EndDate = '%s'
        """ % (indicator, index_code, end_date)
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return df
    finally:
        pass


def get_index_indicator_by_date_and_period(index_code, end_date, indicator, period):
    try:
        query = """
        select {indicator}
        from index_indicators
        where code = '{index_code}'
        and EndDate = '{end_date}'
        and period = '{period}' 
        """.format(indicator=indicator, index_code=index_code, end_date=end_date, period=period)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            ind = data[indicator].iloc[0]
        else:
            ind = np.nan
        return ind
    finally:
        pass