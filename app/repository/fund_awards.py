import pandas as pd
import numpy as np

from app.utils import *

def get_fund_awards():
    try:
        query = """
        select * from fund_awards
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_jinniu_funds():
    try:
        query = """
        select fa.fund_code secucode from (
        select 
        fund_code
        from fund_awards
        where
        appraisal_org_code = 16666
        and year = (select max(year)
        from fund_awards
            where
        appraisal_org_code = 16666)) fa
        join fund_information fi 
        on fa.fund_code = fi.secucode
        where fi.listed_state in (1, 9)
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass