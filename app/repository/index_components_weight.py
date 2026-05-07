import pandas as pd
import numpy as np

from app.utils import *


def get_max_updata_time(index_code):
    try:
        query = """
        select max(update_time) update_time
        from index_components_weight
        where index_code = '{}' 
        """.format(index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        max_updatetime = str(data['update_time'].tolist()[0])
        if max_updatetime == 'None':
            max_updatetime = '1969-12-30'
        return max_updatetime
    finally:
        pass