import pandas as pd
from app.utils import *


def get_interval_rev_1():
    query = """SELECT * FROM mf_interval_return_1 where EndDate = (select max(EndDate) from mf_interval_return_1)"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_interval_quick_selcect(fund_list):
    query = """SELECT InnerCode, EndDate, interval_return_36 FROM mf_interval_return_1 
    where EndDate = (select max(EndDate) from mf_interval_return_1) and InnerCode IN %s""" % str(tuple(fund_list))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_interval_rev(fund):
    # get secucode
    query = f"""
            select secucode
            from zhijunfund.fund_information
            where innercode = {fund}
            """
    secucode = pd.read_sql(query, DbUtil.get_conn()).iloc[0]['secucode']

    query = """SELECT * 
    FROM zhijunfund.mf_interval_return
    where end_date = (select max(end_date) 
        from zhijunfund.mf_interval_return
        where secucode = '%s') 
    and secucode = '%s'""" % (secucode, secucode)
    data = pd.read_sql(query, DbUtil.get_conn())
    return data


def get_fund_interval_return(secucode):
    query = """SELECT secucode SecuCode, end_date EndDate, interval_return_week interval_return_0p25, 
                interval_return_thisyear interval_return_0, interval_return_1, interval_return_3,    
                interval_return_6, interval_return_12, interval_return_36, interval_return_60, 
                rank_week rank_0p25, rank_thisyear rank_0, rank_1, rank_3, rank_6, rank_12, rank_36, 
                rank_60, rank_all_num_week rank_all_num_0p25, rank_all_num_thisyear rank_all_num_0, rank_all_num_1, 
                rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_36, rank_all_num_60, fund_type
                FROM mf_interval_return
                where secucode = '%s'
                order by end_date desc 
                limit 1
            """ % (secucode)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data
