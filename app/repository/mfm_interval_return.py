import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_manager_indicator(indicator):

    try:
        query = """
        select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, manager_type
        from mfm_{indicator}
        where end_date = (select max(end_date) from mfm_{indicator} where manager_type in (101, 102, 103))
        and manager_type in (101, 102, 103)
        """.format(indicator=indicator)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_indicator_by_type(indicator, manager_code, manager_type):
    try:
        query = """
        select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, {indicator}_all, 
        rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, rank_84, rank_120, rank_week, rank_thisyear, 
        rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24, rank_all_num_36, 
        rank_all_num_60, rank_all_num_84, rank_all_num_120, rank_all_num_week, rank_all_num_thisyear, manager_type
        from mfm_{indicator}
        where end_date = (
        select max(end_date) from mfm_{indicator} where manager_type = {managers_type} and manager_code = {personal_id})
        and manager_code = {personal_id}
        and manager_type = {managers_type}
        """.format(indicator=indicator, managers_type=manager_type, personal_id=manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_managers_subclass_interval_return(manager_code, manager_type):
    try:
        query = """
        select manager_code, interval_return_thisyear interval_return_0, interval_return_1, interval_return_3, interval_return_6,
            interval_return_12, interval_return_24, interval_return_36, interval_return_60, 
            rank_0, rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, 
            rank_all_num_0, rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24,
            rank_all_num_36, rank_all_num_60
        from mfm_interval_return
        where manager_code = %s 
        and end_date = (select max(end_date) from mfm_interval_return where manager_code = %s and manager_type = %s)
        and manager_type = %s
        """ % (manager_code, manager_code,
               manager_type, manager_type)

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data

    finally:
        pass


def get_manager_indicator_by_type_and_date(indicator, manager_code, manager_type, end_date):
    try:
        query = """
        select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, {indicator}_all, 
        rank_1, rank_3, rank_6, rank_12, rank_24, rank_36, rank_60, rank_84, rank_120, rank_week, rank_thisyear, 
        rank_all_num_1, rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_24, rank_all_num_36, 
        rank_all_num_60, rank_all_num_84, rank_all_num_120, rank_all_num_week, rank_all_num_thisyear, manager_type
        from mfm_{indicator}
        where end_date = (
        select max(end_date) from mfm_{indicator} where manager_type = {managers_type} and manager_code = {personal_id}
        and end_date <= '{end_date}')
        and manager_code = {personal_id}
        and manager_type = {managers_type}
        """.format(indicator=indicator, managers_type=manager_type, personal_id=manager_code, end_date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

