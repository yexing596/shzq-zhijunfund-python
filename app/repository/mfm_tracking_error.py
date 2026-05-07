import pandas as pd
from app.utils import *


def get_manager_tracking_error(code, manager_type):
    try:
        query = """select PersonalCode, EndDate, tracking_error_1,tracking_error_3, 
                        rank_1,rank_all_num_1,rank_3,rank_all_num_3
                    from mfm_tracking_error  
                    where PersonalCode = %s 
                    and (select max(EndDate) from mfm_tracking_error where manager_type=%s) = EndDate
        """ % (code, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfm_tracking_error_rank(col, managers, manager_type):
    try:
        query = """
                select mfm.PersonalCode, mfm.{column} val
                from zhijunfund.mfm_tracking_error mfm inner join
                    (select PersonalCode, max(EndDate) maxEndDate 
                    from zhijunfund.mfm_tracking_error 
                    where PersonalCode in ({codes})
                    group by PersonalCode) maxD 
                on mfm.EndDate = maxD.maxEndDate 
                and mfm.PersonalCode = maxD.PersonalCode
                where mfm.PersonalCode in ({codes}) 
                order by mfm.{column} asc
                """.format(column=col, codes=str(managers)[1:-1])
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
