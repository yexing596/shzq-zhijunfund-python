import pandas as pd
from app.utils import *

def get_third_class_type_category():
    try:
        query = """
        select third_class_type fund_type, third_class_code class_code
        from fund_type_category
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_type_category():
    try:
        query = """
        select first_class_type, first_class_code, second_class_type, second_class_code, 
        third_class_type fund_type, third_class_code class_code
        from fund_type_category
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass





