import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_fund_quarterly_ret(year, quarter):
    try:
        query = """
        select secucode, year, quarter, quarterly_return
        from mf_quarterly_ret
        where year = %s
        and quarter = %s
        """ % (year, quarter)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_year_and_quarter():
    try:
        query = """
        select distinct year, quarter
        from mf_quarterly_ret
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_year_and_quarter():
    try:
        query = """
                      select distinct year,quarter from mf_quarterly_ret_mean order by year desc,quarter desc limit 1
                       """
        data_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data_time.empty:
            year = data_time['year'].iloc[0]
            quarter = data_time['quarter'].iloc[0]
        else:
            year = 1998
            quarter = 1
        # query = """
        # select distinct year, quarter
        # from mf_quarterly_ret
        # where  year >= {}
        # and quarter >= {}
        # """.format(year, quarter)
        query = f"""select distinct year, quarter from mf_quarterly_ret where (year * 10 + quarter) >= {year * 10 + quarter}
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass




