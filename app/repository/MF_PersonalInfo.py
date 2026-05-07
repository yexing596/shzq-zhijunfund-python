import pandas as pd
from app.utils import *


def get_manager_base_info():
    try:
        query = """select PersonalCode, ChineseName, Gender, Education, ExperienceTime, 
        Background, PracticeDate practice_date
        from MF_PersonalInfo"""
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

