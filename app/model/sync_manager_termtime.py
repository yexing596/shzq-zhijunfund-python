import numpy as np
import pandas as pd
import datetime as dt
from dateutil.relativedelta import relativedelta
from app.model.manager_platform_port import combine_overlapping_datetime

from app.utils import *
from app.common.log import logger


def calculate_management_time(df, end_date):
    end_date = pd.to_datetime(end_date)
    funds_all_new = df.copy()
    funds_all_new['dimission_date_temp'] = funds_all_new['dimission_date']
    funds_all_new = funds_all_new[funds_all_new['accession_date'] < end_date]
    funds_all_new['dimission_date_temp'] = funds_all_new['dimission_date_temp'].fillna(end_date)
    funds_all_new.loc[funds_all_new['dimission_date_temp'] > pd.to_datetime(end_date), 'dimission_date_temp'] = end_date
    managers_experience = funds_all_new.groupby('manager_code')[['accession_date', 'dimission_date_temp']].\
        apply(combine_overlapping_datetime)
    managers_experience = managers_experience.reset_index(level=0)
    management_time = managers_experience.groupby('manager_code').apply(lambda x:
                            (x['dimission_date_temp'] - x['accession_date']).sum().days).reset_index()
    management_time = management_time.rename(columns={0: 'management_time'})

    return management_time


def get_manager_funds():
    try:
        query = """
        select manager_code, manager_name, accession_date, dimission_date, fund_code secucode
        from manager_funds
        where post_name = 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_max_enddate():
    try:
        query = """
        select max(end_date) end_date
        from manager_termtime
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[~data['end_date'].isnull()]
        return data
    finally:
        pass


def sync_manager_termtime(request_id, type):
    max_date = get_max_enddate()
    today = pd.to_datetime(dt.date.today())
    if max_date.empty:
        start = pd.to_datetime('2018-12-31')
    else:
        start = max_date['end_date'].iloc[0]
    date_list = list(pd.date_range(start, today + relativedelta(months=-1) + pd.offsets.QuarterBegin(1), freq='Q'))
    funds_all = get_manager_funds()
    manager_info = funds_all.drop_duplicates(subset=['manager_code', 'manager_name'], keep='first')
    manager_info = manager_info[['manager_code', 'manager_name']]
    for date in date_list:
        logger.info(date)
        management_time = calculate_management_time(funds_all, date)
        management_time = management_time.merge(manager_info, on='manager_code', how='left')
        management_time['end_date'] = date
        DbHandleUtil.save('manager_termtime', management_time, 'zhijunfund')

    return {'if success': 'success'}