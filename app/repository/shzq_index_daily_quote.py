import pandas as pd
from app.utils import *


def get_last_shzq_index_close(index_code, date):
    query = """
    select index_code, end_date, close
    from shzq_index_daily_quote
    where index_code = '{index_code}'
    and end_date < '{date}'
    order by end_date desc 
    limit 1
    """.format(index_code=index_code, date=date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        close = 1000
    else:
        close = data['close'].iloc[0]
    return close


def get_last_shzq_index_date(index_code, date):
    query = """
    select index_code, end_date
    from shzq_index_daily_quote
    where index_code = '{index_code}'
    and end_date < '{date}'
    order by end_date desc 
    limit 1
    """.format(index_code=index_code, date=date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if not data.empty:
        date = data['end_date'].iloc[0]
    else:
        date = None
    return date


def get_shzq_index_price(index_code, start_date, end_date):
    query = """
    SELECT end_date, close
    FROM shzq_index_daily_quote
    WHERE index_code = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def get_min_shzq_index_date_by_updatetime(index_code, date):
    try:
        query = """
        select min(end_date) end_date
        from shzq_index_daily_quote
        where index_code = '%s'
        and update_time > '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_shzq_index_ret(index_code, date):
    try:
        query = """
        select index_code, end_date, LOG(growth_rate + 1) index_log_return
        from shzq_index_daily_quote
        where index_code = '%s'
        and end_date >= '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_min_benchmark_date_by_updatetime(index_code, date):
    try:
        query = """
        SELECT min(mf.EndDate) end_date
        FROM MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode =sc.InnerCode
        WHERE sc.SecuCode = '%s'
        AND UpdataTime > '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass

def get_benchmark_ret(index_code, date):
    try:
        query = """
        
        SELECT sc.SecuCode as index_code, mf.EndDate end_date, log(mf.DailyBenchGR/100+1) index_log_return
        FROM MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode =sc.InnerCode
        WHERE sc.SecuCode = '%s'
        AND mf.EndDate >= '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass