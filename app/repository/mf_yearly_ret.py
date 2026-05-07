import pandas as pd
import numpy as np

from app.utils import *
from app.common.log import logger

def get_fund_yearly_ret(year):
    try:
        query = """
        select secucode, year, yearly_return
        from mf_yearly_ret
        where year = %s
        """ % (year)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_year():
    try:
        query = """
        select distinct year
        from mf_yearly_ret
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_year():
    try:
        query = """
        select distinct year
        from mf_yearly_ret
        where year >= (select max(year) from mf_yearly_ret_mean)
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_five_year_positive_return_funds(year_list, start):
    try:
        query = """
        select sf.secucode
        from 
        (
        select fn.secucode from (
        select secucode, count(secucode) number from (
        select yr.secucode
        from mf_yearly_ret yr
        join fund_information fi 
        on yr.secucode = fi.secucode
        where yr.year in %s
        and yr.yearly_return > 0
        and fi.secucode in (select secucode from fund_type where first_class_type in ('股票型', '混合型'))
        and fi.start_date < '%s'
        and fi.listed_state in (1, 9)) cf
        group by secucode) fn
        join fund_information fi
        on fn.secucode = fi.secucode
        where fn.number = 5
        and fi.secucode = fi.maincode) sf
        join mf_interval_return ir 
        on sf.secucode = ir.secucode
        where ir.end_date = (select max(end_date) from mf_interval_return)
        order by interval_return_60 desc 
        """ % (str(tuple(year_list)), start)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data

    finally:
        pass

