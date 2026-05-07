import pandas as pd
from app.utils import *
import datetime
from dateutil.relativedelta import relativedelta

def get_LatestWeeklyYield(fund, e_day):
    query = """select M.InnerCode, M.EndDate, M.LatestWeeklyYield
    from MF_MFNetValue M
    where M.InnerCode = %s and M.EndDate >= '%s'""" % (fund, e_day)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data

def get_LatestWeeklyYield_by_period(fund,s_day, e_day):
    query = """select M.InnerCode, M.EndDate as end_date, LOG(1+M.LatestWeeklyYield) as fund_return
    from MF_MFNetValue M
    where M.InnerCode = %s and M.EndDate >= '%s' and M.EndDate <= '%s'
    """ % (fund,s_day, e_day)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data

def get_monetary_fund_weeklyyield(innercode):
    try:
        query = """
        select InnerCode innercode, EndDate end_date, DailyProfit daily_profit, 
        LatestWeeklyYield latest_weeklyyield, InvolvedDays involved_days
        from MF_MFNetValue
        where InnerCode = %s
        order by EndDate
        """ % (innercode)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_last_weeklyyield_date(innercode, date):
    try:
        query = """
        select max(EndDate) end_date
        from MF_MFNetValue
        where InnerCode = %s
        and EndDate < (
        select min(EndDate) end_date
        from MF_MFNetValue
        where InnerCode = %s
        and UpdateTime > '%s')
        """ % (innercode, innercode, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_weeklyyield_by_date(innercode, date):
    try:
        query = """
        select InnerCode innercode, EndDate end_date, DailyProfit daily_profit, 
        LatestWeeklyYield latest_weeklyyield, InvolvedDays involved_days
        from MF_MFNetValue
        where InnerCode = %s
        and EndDate >= (
        select min(EndDate) end_date
        from MF_MFNetValue
        where InnerCode = %s
        and UpdateTime > '%s')
        order by EndDate
        """ % (innercode, innercode, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_data_by_jsid(jsid):

    query1 = """
    select innercode, jsid from MF_MFNetValue where jsid>{jsid}  order by jsid  limit 500
    """.format(jsid=jsid)
    data1 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return data1
