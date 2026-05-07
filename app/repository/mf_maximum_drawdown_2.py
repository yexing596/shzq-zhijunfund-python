import pandas as pd
from app.utils import *


def get_maximum_drawdown(fund):
    query = """SELECT * FROM mf_maximum_drawdown_2 where DATE_SUB(CURDATE(), INTERVAL 6 DAY) <= EndDate and  InnerCode = %s""" % fund
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data
