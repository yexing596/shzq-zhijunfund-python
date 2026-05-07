import pandas as pd
from app.utils import *


def get_mfweeklyyieldavg(fund):
    query = """SELECT * FROM mf_mfweeklyyieldavg where DATE_SUB(CURDATE(), INTERVAL 6 DAY) <= EndDate and  InnerCode = %s""" % fund
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_mfweeklyyieldavg_by_date(fund, end_date):
    query = """SELECT * FROM mf_mfweeklyyieldavg 
    where DATE_SUB('%s', INTERVAL 6 DAY) <= EndDate and  InnerCode = %s
    EndDate <= '%s'""" % (end_date, fund, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data
