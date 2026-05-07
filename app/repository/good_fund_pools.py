import pandas as pd
from app.utils import *


def get_good_fund_pool():
    try:
        query = """select Pub_day,InnerCode,fund_type
        from good_fund_pools
        where Pub_day = (select max(Pub_day) from good_fund_pools)
        """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_good_fund_all():
    query = """select *
        from good_fund_pools
        where Pub_day = (select max(Pub_day) from good_fund_pools)
        """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_all_good_fund_pool():
    try:
        query = """select Pub_day, InnerCode, SecuCode, fund_type
        from good_fund_pools
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_pub_dates(start, end):
    try:
        query = """
        select distinct Pub_day
        from good_fund_pools
        where Pub_day >= '%s'
        and Pub_day <= '%s'
        """ % (start, end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_good_fund_date():
    try:
        query = """
        select max(Pub_day) end_date
        from good_fund_pools
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[~data['end_date'].isnull()]
        return data
    finally:
        pass


def get_good_funds():
    try:
        query = """
        select InnerCode, MainCode, SecuCode, ChiName, Pub_day 
        from good_fund_pools
        order by Pub_day"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass



if __name__ == '__main__':
    query = """select *
    from good_fund_pools
    where Pub_day = (select max(Pub_day) from good_fund_pools)
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data.to_excel("good_funds.xls",encoding='gbk')