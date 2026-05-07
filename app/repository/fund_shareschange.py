import pandas as pd
import numpy as np
from app.utils import *


def get_latest_shares(secucodes, date):
    query = """
    select fs.secucode, fs.end_date, fs.end_shares
    from fund_shareschange fs join (
    select secucode, max(end_date) end_date
    from fund_shareschange where secucode in ('{secucodes}')
    and date_format(end_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    and stat_period = 993 
    and end_date <= '{date}'
    and end_date > '{date}' - interval 4 month
    group by secucode
    ) fd
    on fs.secucode = fd.secucode
    and fs.end_date = fd.end_date 
    and fs.stat_period = 993
    where fs.end_shares != 0
    """.format(secucodes="','".join(str(secucode) for secucode in secucodes),
               date=date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data