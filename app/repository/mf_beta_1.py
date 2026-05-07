import pandas as pd
from app.utils import *


def get_beta_1():
    query = """SELECT * FROM mf_beta_1 where EndDate = (select max(EndDate) from mf_beta_1)"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data