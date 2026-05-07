import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger


def get_manager_sub_index(manager_code):
    try:
        # if manager_type == 101:
        #     splice_class = 1
        # elif manager_type == 102:
        #     splice_class = 2
        # elif manager_type == 103:
        #     splice_class = 3
        query = """
        select distinct TradingDay end_date, NVRDailyGrowthRate manager_return, SpliceClass manager_type
        from SHZQ_FundSpliceNetValue_D
        where PersonalCode = %s
        and ComputeType = 0
        and SpliceClass in (1, 2, 3, 10103100, 10103102, 10103101, 10103103, 
                            10103104, 10103105, 10103106, 10103107, 10103108)
        order by SpliceClass, TradingDay
        """ % (manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass