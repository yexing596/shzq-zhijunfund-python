import pandas as pd
import numpy as np

from app.utils import *


def get_fund_bondrating_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fbr.report_date, fbr.secucode, fbr.rating_type, fbr.bond_rating, fbr.ratio_nv, fbr.market_value
        from manager_funds mf
        left join fund_bondrating fbr on mf.fund_code = fbr.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fbr.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fbr.report_date >= '{date}' 
        """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass