import pandas as pd
import numpy as np

from app.utils import *

def get_last_qdii_keybond(secucode):

    query = """
    select max(report_date) report_date
    from qdii_keybond
    where secucode = '%s')
    """ % (secucode)

    last_qdii_keybond = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_qdii_keybond