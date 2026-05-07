import pandas as pd
from app.utils import *


def get_IssueState():
    try:
        query = "select InnerCode, IssueState from MF_IssueAndListing;"
        code_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return code_data
    finally:
        pass