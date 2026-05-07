import pandas as pd
from app.utils import *

def get_all_portfolios():

    query = """
    select id sub_id, create_user, parent_id 
    from fund_group
    where parent_id is not null
    """

    portfolios = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return portfolios


def get_portfolio_id(parent_id):
    query = """
    select id sub_id, create_user, parent_id
    from fund_group
    where parent_id = %s
    """ % parent_id
    portfolio = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return portfolio
