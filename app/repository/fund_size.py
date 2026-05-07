import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
from app.utils import *

def get_last_fundsize(secucode):

    query = """
    select secucode, report_date, size
    from fund_size
    where secucode = '%s'
    and report_date = (
    select max(report_date)
    from fund_size
    where secucode = '%s')
    """ % (secucode, secucode)

    last_fundsize = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_fundsize


def get_funds_historical_size(secucodes, date):
    try:
        query = """
        select secucode, report_date, size 
        from fund_size
        where secucode in %s
        and report_date > '%s'
        """ % (str(tuple(secucodes)).replace(',)', ')'), date)
        fund_sizes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_sizes = fund_sizes.sort_values(by=['secucode', 'report_date'])
        return fund_sizes
    finally:
        pass


def get_code_list(i, day):
    query = f"""select fs.secucode,fs.report_date,ft.maincode,fs.size
                 from fund_type ft inner join fund_size fs 
                 on fs.secucode = ft.secucode
                 where ft.second_class_code = {i}
                 and ft.listed_state = 1
                 """
    data_list = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    target_list = data_list['maincode'].unique().tolist()
    total_list = []
    for i in target_list:
        temp = data_list[data_list['maincode'] == i]
        temp = temp[temp['report_date'] <= day]
        size = temp[temp['report_date'] == temp['report_date'].max()]['size'].sum()
        if size >= 100000000:
            n = temp['secucode'].unique().tolist()
            total_list = total_list+n

    query = f"""select secucode, start_date
                from fund_information
                where secucode in {str(tuple(total_list)).replace(',)', ')')}
                     """
    time_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    today = pd.to_datetime(day)-relativedelta(years=3)
    df = time_data[time_data['start_date'] <= today]
    final_list = df['secucode'].unique().tolist()
    return final_list


def get_size(today):
    try:
        query = """select secucode, size, report_date
                   from fund_size 
                   where report_date <= '%s'
                   """ % today
        code_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        code_data = code_data.loc[code_data.reset_index().groupby('secucode')['report_date'].idxmax()]

        return code_data
    finally:
        pass

def get_code_list_by_first_class(i, day):
    query = f"""select fs.secucode,fs.report_date,ft.maincode,fs.size
                 from fund_type ft inner join fund_size fs 
                 on fs.secucode = ft.secucode
                 where ft.first_class_code in {str(tuple(i)).replace(',)', ')')}
                 and ft.listed_state = 1
                 """
    data_list = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    target_list = data_list['maincode'].unique().tolist()
    total_list = []
    for i in target_list:
        temp = data_list[data_list['maincode'] == i]
        temp = temp[temp['report_date'] <= day]
        size = temp[temp['report_date'] == temp['report_date'].max()]['size'].sum()
        if size >= 100000000:
            n = temp['secucode'].unique().tolist()
            total_list = total_list+n

    query = f"""select secucode, start_date
                from fund_information
                where secucode in {str(tuple(total_list)).replace(',)', ')')}
                     """
    time_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    today = pd.to_datetime(day)-relativedelta(years=3)
    df = time_data[time_data['start_date'] <= today]
    final_list = df['secucode'].unique().tolist()

    return final_list


def get_last_funds_size(secucodes):
    query = """
        select fs.secucode, fs.report_date, fs.size
        from fund_size fs 
        join (select secucode, max(report_date) report_date from fund_size where secucode in %s group by secucode) rd 
        on fs.secucode = rd.secucode
        and fs.report_date = rd.report_date
        """ % (str(tuple(secucodes)).replace(',)', ')'))

    last_funds_size = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_funds_size


def get_last_funds_size_by_date(secucodes, end_date):
    query = """
        select fs.secu_code secucode, fs.report_date, fs.size, fs.label
        from fund_size_change fs 
        join (select secu_code, max(report_date) report_date from fund_size_change where secu_code in %s 
        and report_date <= '%s' group by secu_code) rd 
        on fs.secu_code = rd.secu_code
        and fs.report_date = rd.report_date
        """ % (str(tuple(secucodes)).replace(',)', ')'), end_date)

    last_funds_size = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_funds_size



