import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fund_type_category():
    try:
        query = """
        select sft.*, ft.FundTypeName first_class_type
        from (
        select tft.*, ft.FundTypeName second_class_type, ft.FNodeCode first_class_code
        from (
        select FundTypeCode third_class_code, FundTypeName third_class_type, FNodeCode second_class_code
        from MFE_FundTypeII 
        where Level = 3) tft
        join MFE_FundTypeII ft
        on tft.second_class_code = ft.FundTypeCode
        ) sft
        join MFE_FundTypeII ft
        on sft.first_class_code = ft.FundTypeCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass
