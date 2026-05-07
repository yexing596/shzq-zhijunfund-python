import pandas as pd
from app.utils import *


def get_manager_maximum_drawdown(code,type):
    try:
        query = """select PersonalCode, EndDate, maximum_drawdown_1,maximum_drawdown_3, rank_1,rank_all_num_1,rank_3,rank_all_num_3
        from mfm_maximum_drawdown_1  where PersonalCode = %s 
        and (select max(EndDate) from mfm_maximum_drawdown_1) = EndDate
        and manager_type < 100
        """ % code
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_manager_maximum_drawdown_1(code, type):
    try:
        query = """select PersonalCode, EndDate, maximum_drawdown_12,maximum_drawdown_36, 
                          rank_12,rank_all_num_12,rank_36,rank_all_num_36
                    from mfm_maximum_drawdown_1  
                    where manager_type = %s 
                    and PersonalCode = %s 
                    and (select max(EndDate) from mfm_maximum_drawdown_1 where manager_type=%s) = EndDate
                """ % (type, code, type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfm_maximum_drawdown_rank(col, managers, manager_type):
    try:
        query = """
                select mfm.PersonalCode, mfm.{column} val
                from zhijunfund.mfm_maximum_drawdown mfm inner join
                    (select PersonalCode, max(EndDate) maxEndDate 
                    from zhijunfund.mfm_maximum_drawdown 
                    where PersonalCode in ({codes})
                    group by PersonalCode) maxD 
                on mfm.EndDate = maxD.maxEndDate 
                and mfm.PersonalCode = maxD.PersonalCode
                where mfm.PersonalCode in ({codes}) 
                and manager_type = {m_t} 
                order by mfm.{column} asc
                """.format(column=col, codes=str(managers)[1:-1], m_t=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfm_maximum_drawdown_rank_1(col, managers, manager_type):
    try:
        query = """
                select mfm.PersonalCode, mfm.{column} val
                from zhijunfund.mfm_maximum_drawdown_1 mfm inner join
                    (select PersonalCode, max(EndDate) maxEndDate 
                    from zhijunfund.mfm_maximum_drawdown_1 
                    where PersonalCode in ({codes})
                    group by PersonalCode) maxD 
                on mfm.EndDate = maxD.maxEndDate 
                and mfm.PersonalCode = maxD.PersonalCode
                where mfm.PersonalCode in ({codes}) 
                and manager_type = {m_t} 
                order by mfm.{column} asc
                """.format(column=col, codes=str(managers)[1:-1], m_t=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
