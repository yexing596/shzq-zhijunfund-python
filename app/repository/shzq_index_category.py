import pandas as pd
from app.utils import *


def get_shzq_index_category():
    query = """
    select index_code, level, base_date
    from shzq_index_category
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_shzq_indexs_category(index_code):
    query = """
    select index_code, level, base_date
    from shzq_index_category where index_code in {}
    """.format(str(tuple(index_code)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data