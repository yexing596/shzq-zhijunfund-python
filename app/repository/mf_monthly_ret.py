import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_fund_monthly_ret(year, month):
    try:
        query = """
        select secucode, year, month, monthly_return
        from mf_monthly_ret
        where year = %s
        and month = %s
        """ % (year, month)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_year_and_month():
    try:
        query = """
        select distinct year, month
        from mf_monthly_ret
        order by year, month
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_year_and_month():
    try:
        query = """
              select distinct year,month from mf_monthly_ret_mean 
              order by year desc,month desc limit 1
               """
        data_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data_time.empty:
            year = 1998
            month = 1

        else:
            year = data_time['year'].iloc[0]
            month = data_time['month'].iloc[0]
        # query = """
        # select distinct year, month
        # from mf_monthly_ret
        # where  year >= {}
        # and month >= {}
        # """.format(year, month)
        query = f"""select distinct year, month from mf_monthly_ret where (year * 100 + month) >= {year * 100 + month}
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass



def get_funds_month_data(secucodes):
    try:
        query = """
        select secucode,end_date, year, month,monthly_return monthly_return
        from mf_monthly_ret
        where secucode in {}
        """.format(str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


