import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fund_label_category():
    try:
        query = """
        select ft.FundTagName first_label_type, fts.label
        from MFE_FundTag ft
        join (
        select FundTagName label, FNodeCode second_class_code
        from MFE_FundTag
        where FNodeCode in (1310, 1014, 1010, 1018, 1110, 1210, 1211, 1212, 13110, 13112, 13420, 13440, 
        1410, 1411, 1412, 1019)
        and FundTagCode not in (101420, 101417, 131019, 131015, 1342010, 1344010)
        ) fts
        on ft.FundTagCode = fts.second_class_code
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass