import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fund_accuunitnvs(secucode, start_date, end_date):
    try:
        query = """
            SELECT secucode SecuCode, end_date EndDate, accuunitnv AccuUnitNV
            FROM mf_accuunit_return WHERE secucode = '{code}' AND end_date >= '{start_date}'
            AND end_date <= '{end_date}' order by end_date desc
            """.format(code=secucode, start_date=start_date, end_date=end_date)
        fund_accuunitnvs = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_accuunitnvs
    finally:
        pass