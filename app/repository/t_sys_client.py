import pandas as pd
from app.utils import *

def get_all_clients():

    try:
        query = """
        select client_id, create_user
        from t_sys_client
        """
        clients = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return clients
    finally:
        pass