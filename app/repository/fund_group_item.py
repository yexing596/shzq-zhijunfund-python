import pandas as pd
from app.utils import *

def get_portfolio_weight(port_id):

    query = """
    select group_id, secuCode, weight
    from fund_group_item
    where group_id in %s
    """ % (str(tuple(port_id)).replace(',)', ')'))

    portfolio_weight = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return portfolio_weight





