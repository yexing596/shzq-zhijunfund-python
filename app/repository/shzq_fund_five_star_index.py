import pandas as pd
from app.utils import *




def get_index_crash(star_date,end_date,index_name):

    query = """select  crash from shzq_fund_five_star_index 
    where  report_date >='{}' and report_date <='{}' and index_name ='{}' 
    order by report_date desc limit 1
                """.format(star_date, end_date, index_name)
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data_p.empty:
        data =1000
    else:
        data = data_p['crash'].iloc[0]
    return data

def get_max_time_crash():

    query = """select  max(report_date) report_date from shzq_fund_five_star_index where index_name = '普通股票基金'
                """
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).dropna(axis=0, how='any', thresh=None, subset=None,
                                                                      inplace=False)
    if data_p.empty:
        data ='2015-1-1'
    else:
        data = data_p['report_date'].iloc[0]
    return data

def get_fund_five_star(end_date,third_class_type):
    query = """
    select a.maincode secucode,sum(b.size) size
from(select maincode,secucode
from fund_information where MainCode in (select distinct sh.MainCode maincode
from shzq_fund_five_star_quarterly sh where end_date = '{}' and third_class_type ='{}')
    and  StartDate <= '{}' ) a
join fund_size b on a.secucode = b.secucode
 and  b.report_date = '{}' 
group by a.maincode
                """.format(end_date, third_class_type,end_date,end_date)
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data_p

#获取目录上的基金
def get_fund_all_third_type(end_date):
    query = """
    select sh.secucode,sh.third_class_type,fi.StartDate start_date 
    from shzq_fund_five_star_quarterly sh join fund_information fi on sh.secucode = fi.secucode
                and  sh.end_date = '{}' and sh.if_checked =1
                """.format(str(end_date))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_max_indicator_time(init):
    queryd1 = """
            SELECT distinct end_date,secucode
                FROM zhijunfund.shzq_fund_five_star_quarterly  where if_checked =1 and end_date >'2020-1-1'
     order by end_date 
            """
    data_time = pd.read_sql(queryd1, DbUtil.get_conn('zhijunfund'))


    query = """select  max(end_date) end_date from shzq_five_start_indicator 
                """
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).dropna(axis=0, how='any', thresh=None, subset=None,
                                                                      inplace=False)
    if data_p.empty or init:
        data = data_time
    else:
        data = data_time[data_time['end_date'] > data_p['end_date'].iloc[0]]
    return data


def get_index_name_last_crash(star_date):

    query = """select index_name, crash last_cash from shzq_fund_five_star_index 
    where  report_date <='{}'and index_name in ('普通股票基金','偏股混合基金')
    order by report_date desc limit 2
                """.format(star_date)
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data_p

def get_index_name_all_crash(star_date, end_date):

    query = """select index_name, crash,report_date end_date from shzq_fund_five_star_index 
    where  report_date >='{}'and  report_date <='{}'and index_name in ('普通股票基金','偏股混合基金')
    order by report_date  
                """.format(star_date, end_date)
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data_p

def get_index_interval_return_data(star_date, end_date):

    query = """select index_name, interval_return close,report_date end_date from shzq_fund_five_star_index 
    where  report_date >='{}'and  report_date <='{}'and index_name ='市场市值'
    order by report_date  
                """.format(star_date, end_date)
    data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return data_p