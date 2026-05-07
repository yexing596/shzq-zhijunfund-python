import pandas as pd
from app.utils import *


def get_good_fund_rev(s_day, e_day, types):
    try:
        query = """select type,TradingDay,chg
        from good_fund_pools_rev
        where TradingDay >= '%s' and TradingDay <= '%s'
        and type in %s
        """ % (s_day, e_day, str(tuple(types)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_benchmark_name(benchmark_code):
    try:
        query = f"""
        select index_name benchmark_name  from custom_index_basic_info
        where index_id = '{benchmark_code}'
        union 
        select ChiNameAbbr benchmark_name from jywinnet.SHZQ_IndexBasicInfo
        where IndexCode = '{benchmark_code}'
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['benchmark_name'].iloc[0]
        return data
    finally:
        pass


def get_benchmark_rev(s_day, e_day, benchmark_code):
    try:
        query = """select index_code type, end_date TradingDay, growth_rate chg
        from index_daily_quote
        where end_date >= '%s' and end_date <= '%s'
        and index_code = '%s'
        """ % (s_day, e_day, benchmark_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass