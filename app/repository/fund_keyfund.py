import pandas as pd
import numpy as np

from app.utils import *

def get_funds_keyfund(secucodes, date):
    query = """
    select report_date, fund_code, ratio_nv
    from fund_keyfund
    where secucode in %s
    and report_date = '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)

    keyfund = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return keyfund