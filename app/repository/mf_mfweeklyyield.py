import pandas as pd
import numpy as np
from app.model.basic_func import *
import time
from app.common.log import logger
import time
from app.utils import *



def get_mf_netvalue():
    try:
        query = """
        select InnerCode innercode, EndDate end_date, DailyProfit daily_profit, 
        LatestWeeklyYield latest_weeklyyield, InvolvedDays involved_days
        from MF_MFNetValue
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_mf_mfweeklyyield():
    try:
        query = """
        select secucode
        from mf_mfweeklyyield
        order by secucode limit 3
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mfweeklyyield_update():
    try:
        query = """
        select InnerCode innercode, EndDate end_date, DailyProfit daily_profit, 
        LatestWeeklyYield latest_weeklyyield, InvolvedDays involved_days
        from MF_MFNetValue
        where UpdateTime >= (select max(update_time) from zhijunfund.mf_mfweeklyyield)
        order by innercode limit 100
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_fund_information():
    query = "select innercode, secucode from fund_information"
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data