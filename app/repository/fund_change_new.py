import pandas as pd
from app.utils import *

def get_hist_innercodes(fund_innercode):
    query = """
    select LastInnerCode InnerCode from fund_change_new where InnerCode = {InnerCode} and IfJoin in (1, 2)
    union (select InnerCode from fund_information where InnerCode = {InnerCode})
    """.format(InnerCode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn())

    return fund_innercodes


def get_all_hist_innercodes(fund_innercode):
    query = """
    select LastInnerCode innercode from fund_change_new where InnerCode = {innercode} and IfJoin in (1, 2)
    union (select InnerCode innercode from fund_information where InnerCode = {innercode})
    """.format(innercode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn())

    return fund_innercodes


def get_last_innercode(fund_innercode):
    query = """
    select InnerCode, LastInnerCode
    from fund_change_new
    where InnerCode = %s
    order by StartDate desc
    limit 1
    """ % (fund_innercode)
    last_innercode = pd.read_sql(query, DbUtil.get_conn())
    return last_innercode


def convert_codes(fund_innercodes):
    query = """
    select InnerCode, LastInnerCode, StartDate
    from fund_change_new
    where InnerCode in %s
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'))
    covert_codes = pd.read_sql(query, DbUtil.get_conn())
    covert_codes = covert_codes.sort_values(by=['InnerCode', 'StartDate'], ascending=[True, False])
    return covert_codes


def get_all_hist_convert():
    query = """
    select InnerCode innercode, LastInnerCode last_innercode, StartDate start_date
    from fund_change_new
    """
    hist_converts = pd.read_sql(query, DbUtil.get_conn())
    return hist_converts

def get_all_hist_convert_last():
    query = """
    select InnerCode innercode, LastInnerCode last_innercode, LastStartDate last_start_date
    from fund_change_new
    """
    hist_converts = pd.read_sql(query, DbUtil.get_conn())
    return hist_converts

def get_current_innercode(fund_innercodes):
    query = """
    select InnerCode innercode, LastInnerCode last_innercode, StartDate start_date
    from fund_change_new
    where last_innercode in %s
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'))
    current_codes = pd.read_sql(query, DbUtil.get_conn())
    return current_codes


def get_fund_change_date(fund_innercode):
    try:
        query = """
        select StartDate
        from fund_change_new
        where InnerCode = %s
        and IfJoin in (1, 2)
        order by StartDate 
        """ % (fund_innercode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass