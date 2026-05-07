import pandas as pd
from app.utils import *

def get_jql():
    query = """SELECT * FROM fund_manager_jql where (select max(EndDate) from fund_manager_jql)= EndDate"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # data = data[data['EndDate']=='2020-08-26']
    # data.to_excel("labels.xls",encoding='gbk')
    return data