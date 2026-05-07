import pandas as pd
from app.utils import *

def get_stock_price(stk, s_day, e_day):
    try:
        query = """ select sq.code, sq.date, sq.close, sq.simple_return
                    from stock_daily_quote  sq
                    where sq.code = '%s' and sq.date > '%s' and sq.date <= '%s'     
        """ % (stk, s_day, e_day)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_stock_price_max_updatetime(stock_code):
    try:
        query = """
        select max(date) date, update_time
        from stock_daily_quote
        where update_time = (
        select max(update_time) update_time
        from stock_daily_quote
        where code = '%s')
        and code = '%s'
        group by update_time
        """ % (stock_code, stock_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['update_time'].notnull()]
        return data
    finally:
        pass


def get_stock_price_by_num(stock_code, date, num):
    try:
        query = """
        select sp.* from (
        select date, code, close
        from stock_daily_quote
        where code = '%s'
        and date <= '%s'
        order by date desc 
        ) sp
        limit %s
        """ % (stock_code, date, num)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
