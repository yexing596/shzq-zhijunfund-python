import pandas as pd
from app.utils import *


def get_fund_style_label(innercodes):
    query = """
    select fs.InnerCode, fs.Style style_label, fs.Ratio
    from fund_style_squared_up fs
    join 
    (select InnerCode, max(EndDate) EndDate 
    from fund_style_squared_up where InnerCode in %s and EndDate >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
    group by InnerCode) fe
    on fs.InnerCode = fe.InnerCode
    and fs.EndDate = fe.EndDate
    where fs.InnerCode in %s 
    """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.sort_values(by=['InnerCode', 'Ratio'])
    data = data.drop_duplicates(subset=['InnerCode'], keep='last')
    data = data[['InnerCode', 'style_label']]

    return data

def get_stock_fund_style_label(start_time):
    query = """
    select distinct MainCode as maincode,Style as style,EndDate as report_date,Ratio ratio
    from fund_style_squared_up where 
        date_format(EndDate, '%c-%e') in ('3-31', '6-30', '9-30', '12-31') 
        and EndDate >= '{}' 
    """.format(start_time)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_stock_max_update_time():
    query = """
                   select max(report_date) as update_time
                   from fund_stock_style_label where port_type = 1
                   """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = str(max_time['update_time'].tolist()[0])

    if max_updatetime == 'None':
        max_updatetime = '2000-01-01'
    else:
        max_updatetime = max_updatetime.split(' ')[0]
    return max_updatetime

def get_stock_max_update_time_0():
    query = """
                   select max(report_date) as update_time
                   from fund_stock_style_label where port_type =0
                   """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = str(max_time['update_time'].tolist()[0])

    if max_updatetime == 'None':
        max_updatetime = '2000-01-01'
    else:
        max_updatetime = max_updatetime.split(' ')[0]
    return max_updatetime
