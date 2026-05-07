import pandas as pd
from app.utils import *


def get_trustee_name():
    try:
        query = """
        select mf.InnerCode, li.AbbrChiName trustee_name
        from MF_FundArchives mf 
        join LC_InstiArchive li 
        on mf.TrusteeCode = li.CompanyCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass