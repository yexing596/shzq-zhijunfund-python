import pandas as pd
from app.utils import *

def get_manager_interval_return(manager_code, manager_type):
    try:
        if manager_type < 100:
            query = """
            select PersonalCode manager_code, interval_return_0, interval_return_1, interval_return_3, interval_return_6,
                interval_return_12, interval_return_24, interval_return_36, interval_return_60, 
                rank_0, rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, 
                rank_all_num_0, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24,
                rank_all_num_36, rank_all_num_60
            from mfm_interval_return_1
            where PersonalCode = %s 
            and EndDate = (select max(EndDate) from mfm_interval_return_1 where PersonalCode = %s and manager_type = %s)
            and manager_type = %s
            """ % (manager_code, manager_code,
                   manager_type, manager_type)
        else:
            query = """
            select manager_code, interval_return_thisyear interval_return_0, interval_return_1, interval_return_3, interval_return_6,
                interval_return_12, interval_return_24, interval_return_36, interval_return_60, 
                rank_thisyear rank_0, rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, 
                rank_all_num_thisyear rank_all_num_0, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24,
                rank_all_num_36, rank_all_num_60
            from mfm_interval_return
            where manager_code = %s 
            and end_date = (select max(end_date) from mfm_interval_return where manager_code = %s and manager_type = %s)
            and manager_type = %s
            """ % (manager_code, manager_code,
                   manager_type, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass