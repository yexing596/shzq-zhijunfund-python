import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_manager_indicator_mean(indicator, manager_type):
    try:
        query = """
        select {indicator}, period
        from mfm_indicator_mean
        where end_date = (select max(end_date) from mfm_indicator_mean where manager_type = {managers_type})
        and manager_type = {managers_type}
        """.format(indicator=indicator, managers_type=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_indicator_mean_by_date(indicator, manager_type, date):
    try:
        query = """
        select {indicator}, period
        from mfm_indicator_mean
        where end_date = '{end_date}'
        and manager_type = {managers_type}
        """.format(indicator=indicator, end_date=date, managers_type=manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

