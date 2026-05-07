import pandas as pd
from app.utils import *


def get_list_status(code):

    try:
        query = """
            select ls.InnerCode, ls.ChangeDate from MF_ListStatus ls 
            where InnerCode in %s and ChangeType = 11 order by ChangeDate;
            """ % str(tuple(code.unique()))
        list_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        list_data = list_data.drop_duplicates('InnerCode')

        return list_data
    finally:
        pass