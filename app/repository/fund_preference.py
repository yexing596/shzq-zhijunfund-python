import pandas as pd
from app.utils import *

def get_fund_max_updatetime(table_name, secucode, freq):

    query = """
    select max(update_time) update_time
    from %s
    where secucode = '%s'
    and freq = %s
    """ % (table_name, secucode, freq)

    fund_max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_max_updatetime = fund_max_updatetime[~fund_max_updatetime['update_time'].isnull()]
    return fund_max_updatetime


def get_fund_preference(secucodes, date, preference_type, freq):
    try:
        query = """
        select secucode SecuCode, report_date, preference, concentration
        from fund_preference
        where secucode in %s
        and preference_type = '%s'
        and report_date >= '%s'
        and freq = %s
        """ % (str(tuple(secucodes)).replace(',)', ')'), preference_type, date, freq)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['SecuCode', 'report_date'])
        return data
    finally:
        pass
