import pandas as pd
from app.utils import *

def get_all_users():

    try:
        query = """
        select id
        from t_sys_user
        """
        users = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return users
    finally:
        pass