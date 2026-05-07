import pandas as pd
from app.utils import *

def get_last_index_sample_date(index_code):
    try:
        query = """
        select max(end_date) end_date
        from shzq_index_sample
        where index_code = '{index_code}'
        """.format(index_code=index_code)
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        date = df['end_date'].iloc[0]
        return date
    finally:
        pass


def get_shzq_index_sample(index_code, date):
    try:
        query = """
        select index_code, end_date, secucode
        from shzq_index_sample
        where index_code = '{index_code}'
        and end_date = (select max(end_date) from shzq_index_sample
        where index_code = '{index_code}' and end_date < '{date}')
        """.format(index_code=index_code, date=date)
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return df
    finally:
        pass
