import pandas as pd
from app.utils import *


def get_manager_info(code):
    query = """
        SELECT *
        FROM fund_manager_information
        where PersonalCode = %s
        """ % code
    basic_info = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return basic_info


def get_all_fund_managers():
    query = """
    select PersonalCode, company
    from fund_manager_information
    where ListedState = 1
    """

    managers = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return managers


def get_fund_managers():
    query = """
    select PersonalCode
    from fund_manager_information
    """
    managers = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return managers


def get_all_managers():
    try:
        query = """
        select PersonalCode manager_code, ChineseName manager_name, ListedState listed_state
        from fund_manager_information
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_not_hist_code():
    query = """
    SELECT PersonalCode manager_code, ChineseName manager_name
    FROM fund_manager_information where PersonalCode not in (SELECT manager_code
    FROM manager_hist_code)
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return funds
