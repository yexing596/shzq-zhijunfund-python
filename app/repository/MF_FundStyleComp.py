import pandas as pd
from app.utils import *


def get_fundstyle(fund, date):
    try:
        query = """
        select InnerCode, StartDate, EndDate, FundStyleTypeCode, FundStyleTypeName, FundStyleName
        from MF_FundStyleComp where InnerCode = %s and (EndDate > '%s' or EndDate is null) and StartDate < '%s'
        """ % (fund, date, date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass
