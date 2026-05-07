import pandas as pd
from app.utils import *


def get_manager_annual_return(code, type):
    try:
        query = """select PersonalCode, EndDate, annual_return_1,annual_return_3, rank_1,rank_all_num_1,rank_3,rank_all_num_3
        from mfm_annual_return_1  where PersonalCode = %s and (select max(EndDate) from mfm_annual_return) = EndDate
        """ % code
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_annual_return_1(code, type):
    try:
        query = """select PersonalCode, EndDate, annual_return_12,annual_return_36,annual_return_60,
                          rank_12,rank_all_num_12,rank_36,rank_all_num_36, rank_60,rank_all_num_60
                    from mfm_annual_return_1  
                    where  manager_type = %s 
                    and PersonalCode = %s 
                    and (select max(EndDate) from mfm_annual_return_1 where manager_type=%s) = EndDate
                """ % (type, code, type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfm_annual_return_rank(col, managers, manager_type):
    try:
        query = """
                select mfm.PersonalCode, mfm.{column} val
                from zhijunfund.mfm_annual_return mfm inner join
                    (select PersonalCode, max(EndDate) maxEndDate 
                    from zhijunfund.mfm_annual_return 
                    where PersonalCode in ({codes})
                    group by PersonalCode) maxD 
                on mfm.EndDate = maxD.maxEndDate 
                and mfm.PersonalCode = maxD.PersonalCode
                where mfm.PersonalCode in ({codes}) 
                and manager_type = {m_t} 
                order by mfm.{column} desc
                """.format(column=col, codes=str(managers)[1:-1], m_t=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfm_annual_return_rank_1(col, managers, manager_type):
    try:
        query = """
                select mfm.PersonalCode, mfm.{column} val
                from zhijunfund.mfm_annual_return_1 mfm inner join
                    (select PersonalCode, max(EndDate) maxEndDate 
                    from zhijunfund.mfm_annual_return_1 
                    where PersonalCode in ({codes})
                    group by PersonalCode) maxD 
                on mfm.EndDate = maxD.maxEndDate 
                and mfm.PersonalCode = maxD.PersonalCode
                where mfm.PersonalCode in ({codes}) 
                and manager_type = {m_t} 
                order by mfm.{column} desc
                """.format(column=col, codes=str(managers)[1:-1], m_t=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_interval_return_latest(manager_type, personal_id):
    try:
        query = """SELECT *
                       FROM mfm_interval_return_1 mir
                       inner join (
                       select manager_type, EndDate MaxDate
                       from mfm_interval_return_1 
                       where PersonalCode = %s
                       order by EndDate desc 
                       limit 1
                       ) ir on mir.manager_type = ir.manager_type and mir.EndDate = ir.MaxDate
                       and mir.manager_type = '%s'
                    """ % (personal_id, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_indicator(manager_code, indicator, start_date, end_date):
    try:
        query = """
        select manager_code, end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_36,
        {indicator}_60, rank_1, rank_3, rank_6, rank_12, rank_36, rank_60, rank_all_num_1, rank_all_num_3,
        rank_all_num_6, rank_all_num_12, rank_all_num_36, rank_all_num_60, manager_type
        from mfm_{indicator}
        where end_date >= '{start_date}'
        and end_date <= '{end_date}'
        and manager_code = {manager_code}
        """.format(manager_code=manager_code, indicator=indicator, start_date=start_date, end_date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass