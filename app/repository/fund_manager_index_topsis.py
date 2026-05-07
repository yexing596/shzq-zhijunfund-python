from app.utils import *
import pandas as pd

def get_manager_index_types(manager_code):
    query = """
    select manager_type
    from fund_manager_index_topsis
    where PersonalCode = %s
    and TradingDay = (
    select max(TradingDay)
    from fund_manager_index_topsis
    where PersonalCode = %s)
    """ % (manager_code, manager_code)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_manager_index_topsis(manager_code, manager_type, start_date, end_date):
    try:
        query = """
        select TradingDay, PersonalCode, manager_index_r
        from fund_manager_index_topsis
        where PersonalCode = %s
        and manager_type = %s
        and TradingDay >= '%s'
        and TradingDay <= '%s'
        order by TradingDay
        """ % (manager_code, manager_type, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_index_subclass(begin):
    try:
        query = """Select PersonalCode, Name ChineseName, manager_type, 
        TradingDay, manager_index_r from fund_manager_index_topsis
        where TradingDay >= '%s'
        order by PersonalCode, manager_type, TradingDay;
        """ % begin
        manager_index = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return manager_index
    finally:
        pass


def get_manager_index_topsis_by_type(begin, end, manager_type):
    try:
        query = """Select PersonalCode, Name, TradingDay, manager_index_r, size
        from fund_manager_index_topsis
        where TradingDay >= '%s' and TradingDay <='%s' and manager_type = %s
        """ % (begin, end, str(manager_type))
        manager_index = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # preemptively filter out outliers (there will also be 1 3-sigma filter for indicators in Topsis_monthly_new)
        # note that for PersonalCode with very few rows, doing 4-sigma filtering might be problematic
        # however, this is solely for calculating indicators for topsis rating and only PersonalCode with
        # at least about 1 year's records will be processed.
        """
        Note: An exception is found in the case of manager luo shifeng (101001993), who has his regular
        daily index data on 2 separate dates marked as anomalies. 
        Outlier removal should ideally be done at the level of fund return series.
        All filters are removed here for now. 20210430
        """
        return manager_index
    finally:
        pass