import pandas as pd
from app.utils import *


def get_managers_annual_return_syl(manager_code):

    try:
        query = f"""
        select PersonalCode, manager_type, 
            annual_return_12, annual_return_36,annual_return_60, rank_12, rank_36, rank_all_num_12,
            rank_all_num_36, rank_60, rank_all_num_60
        from mfm_annual_return_1
        where PersonalCode = {manager_code} 
        and EndDate = (select max(EndDate) from mfm_annual_return_1 
                        where PersonalCode = {manager_code}
                        and manager_type in (101010, 101020, 102010, 102020, 111010, 111020, 111030,
                                            111040, 112010, 112020, 121040, 121050, 121060, 121020, 121030, 122010, 122020))
            """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data

    finally:
        pass