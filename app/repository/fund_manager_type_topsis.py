import pandas as pd
from app.utils import *

def get_latest_manager_type(PersonalCode):
    try:
        query = """
        select PersonalCode, manager_type
        from fund_manager_type_topsis
        where PersonalCode = %s
        order by TradingDay desc 
        limit 1
        """ % (PersonalCode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data

    finally:
        pass

def get_current_manager_type(inner_code):
    query = f"""
        SELECT *
        FROM JYDB.MF_FundManagerNew fm JOIN zhijunfund.fund_manager_type_topsis fmt
        ON fm.PersonalCode = fmt.PersonalCode
        WHERE fm.InnerCode = {inner_code} AND fm.PostName = 1 AND fm.Incumbent = 1
        AND TradingDay =
        (SELECT MAX(TradingDay)
        FROM JYDB.MF_FundManagerNew fm JOIN zhijunfund.fund_manager_type_topsis fmt
        ON fm.PersonalCode = fmt.PersonalCode
        WHERE fm.InnerCode = {inner_code})
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_current_manager_type_by_codes(inner_codes):
    codes_str = ','.join(['\'' + str(code) + '\'' for code in inner_codes])
    query = f"""
        SELECT *
        FROM JYDB.MF_FundManagerNew fm JOIN zhijunfund.fund_manager_type_topsis fmt
        ON fm.PersonalCode = fmt.PersonalCode
        WHERE fm.InnerCode in ({codes_str}) AND fm.PostName = 1 AND fm.Incumbent = 1
        AND TradingDay =
        (SELECT MAX(TradingDay) FROM fund_manager_type_topsis)
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    manager_types = data.groupby('InnerCode').apply(lambda x: x["manager_type"].to_list()).rename("manager_codes")
    manager_types = pd.DataFrame(manager_types)
    manager_types["manager_codes"] = manager_types["manager_codes"].apply(lambda x: list(set(x))) #去重
    manager_types.reset_index(inplace=True)
    return manager_types


def get_all_listed_managers():
    query = f"""
        SELECT DISTINCT PersonalCode, Name, manager_type, TradingDay
        FROM zhijunfund.fund_manager_type_topsis
        WHERE TradingDay =
        (SELECT MAX(TradingDay) FROM zhijunfund.fund_manager_type_topsis)
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data


def get_manager_type_by_date(PersonalCode, end_date):
    try:
        query = """
        select PersonalCode, manager_type
        from fund_manager_type_topsis
        where PersonalCode = %s
        and TradingDay <= '%s'
        order by TradingDay desc 
        limit 1
        """ % (PersonalCode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data

    finally:
        pass
