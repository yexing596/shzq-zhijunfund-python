import pandas as pd
from app.utils import *


def get_managers_maximum_drawdown(manager_codes):
    try:
        query = """
        select PersonalCode manager_code, maximum_drawdown_0, maximum_drawdown_1, maximum_drawdown_3, maximum_drawdown_6,
            maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
        from mfm_maximum_drawdown_1
        where PersonalCode in %s 
        and EndDate = (select max(EndDate) from mfm_maximum_drawdown_1 where PersonalCode in %s)
        and manager_type < 100
        """ % (str(tuple(manager_codes)).replace(',)', ')'), str(tuple(manager_codes)).replace(',)', ')'))

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data

    finally:
        pass


def get_managers_maximum_drawdown_syl(manager_code):
    try:
        query = f"""
        select PersonalCode, manager_type,
            maximum_drawdown_12, maximum_drawdown_36,maximum_drawdown_60,
            rank_12, rank_36, rank_60, rank_all_num_12, rank_all_num_36, rank_all_num_60
        from mfm_maximum_drawdown_1
        where PersonalCode = {manager_code} 
        and EndDate = (select max(EndDate) from mfm_maximum_drawdown_1 where PersonalCode = {manager_code}
                        and manager_type in (101010, 101020, 102010, 102020, 111010, 111020, 111030,
                                            111040, 112010, 112020, 121040, 121050, 121060, 121020, 121030, 122010, 122020))
            """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data

    finally:
        pass


def get_manager_maximum_drawdown(manager_code, manager_type):
    try:
        if manager_type < 100:
            query = """
            select PersonalCode manager_code, -maximum_drawdown_0 as maximum_drawdown_0, -maximum_drawdown_1 as maximum_drawdown_1,
                -maximum_drawdown_3 as maximum_drawdown_3, -maximum_drawdown_6 as maximum_drawdown_6,
                -maximum_drawdown_12 as maximum_drawdown_12, -maximum_drawdown_24 as maximum_drawdown_24,
                -maximum_drawdown_36 as maximum_drawdown_36, -maximum_drawdown_60 as maximum_drawdown_60, 
                rank_0, rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, 
                rank_all_num_0, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24,
                rank_all_num_36, rank_all_num_60
            from mfm_maximum_drawdown_1
            where PersonalCode = %s 
            and EndDate = (select max(EndDate) from mfm_maximum_drawdown_1 where PersonalCode = %s and manager_type = %s)
            and manager_type = %s
            """ % (manager_code, manager_code,
                   manager_type, manager_type)
        else:
            query = """
            select manager_code, -maximum_drawdown_thisyear maximum_drawdown_0, -maximum_drawdown_1 as maximum_drawdown_1,
                -maximum_drawdown_3 as maximum_drawdown_3, -maximum_drawdown_6 as maximum_drawdown_6,
                -maximum_drawdown_12 as maximum_drawdown_12, -maximum_drawdown_24 as maximum_drawdown_24, 
                -maximum_drawdown_36 as maximum_drawdown_36, -maximum_drawdown_60 as maximum_drawdown_60, 
                rank_thisyear rank_0, rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, 
                rank_all_num_thisyear rank_all_num_0, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24,
                rank_all_num_36, rank_all_num_60
            from mfm_maximum_drawdown
            where manager_code = %s 
            and end_date = (select max(end_date) from mfm_maximum_drawdown where manager_code = %s and manager_type = %s)
            and manager_type = %s
            """ % (manager_code, manager_code,
                   manager_type, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
