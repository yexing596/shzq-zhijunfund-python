import pandas as pd
from app.utils import *




def get_manager_funds():
    try:
        query = """select mf.manager_code, mf.manager_name, mf.fund_code, mf.accession_date, mf.dimission_date, fs.report_date,fs.size
        from manager_funds mf join fund_size fs
        on mf.fund_code = fs.secucode
        where mf.post_name = 1 and fs.report_date >= mf.accession_date and (fs.report_date <= mf.dimission_date or mf.dimission_date is null)
        order by manager_code"""
        #fs.report_date between mf.accession_date and nullif(current_date, mf.dimission_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass


def get_manager_size():
    try:
        query = """select manager_code, manager_name, report_date, size, size_change, new_size, cleanup_size, update_time
            from manager_size order by manager_code limit 1"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


# def latest_manager_size():
#     query = """ select distinct mf.manager_code
#             from manager_funds mf join fund_size fs
#             on mf.fund_code = fs.secucode
#             and mf.update_time > (select max(update_time) from manager_size ms) and fs.update_time > (select max(update_time) from manager_size ms)
#             where mf.post_name = 1 order by mf.manager_code"""#and fs.report_date > mf.accession_date and (fs.report_date <= mf.dimission_date or mf.dimission_date is null)
#
#     data = pd.read_sql(query, DbUtil.get_conn('funddata'))
#     return data


def latest_manager_size():
    query = """ select distinct mf.manager_code
            from manager_funds mf join fund_size fs
            on mf.fund_code = fs.secucode
            and fs.update_time > (select max(update_time) from manager_size ms)
            and fs.report_date > mf.accession_date and (fs.report_date <= mf.dimission_date or mf.dimission_date is null)
            where mf.post_name = 1 order by mf.manager_code"""#and fs.report_date > mf.accession_date and (fs.report_date <= mf.dimission_date or mf.dimission_date is null)

    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data




