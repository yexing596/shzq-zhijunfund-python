import calendar
import math

import pandas as pd
import numpy as np
import datetime as dt
from dateutil.relativedelta import relativedelta
from functools import reduce
from datetime import datetime


from app.repository.fund_information_priv import *
from app.utils import *
from app.common.log import logger
from app.model.basic_func import *

def get_last_trading_date_weekly(start,end):
    # 获取当前日期
    today = dt.datetime.today()

    # 计算本周的第一天（默认为周一）
    first_day_of_week = (today - dt.timedelta(days=today.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)

    #如果最近日期end在本周一以前，补齐end那一周天数,或者本周有净值，当天为周六或者周日
    #if pd.to_datetime(end) < first_day_of_week or (pd.to_datetime(end) > first_day_of_week and today.weekday() >= 5):
    weekday = pd.to_datetime(end).weekday()
    last_day_of_week = pd.to_datetime(end) + dt.timedelta(days=6 - weekday)
    end = last_day_of_week.strftime('%Y-%m-%d')

    query = """
    SELECT TradingDate date
    FROM QT_TradingDayNew
         WHERE TradingDate >= '%s'
         AND TradingDate <= '%s'
         AND IfTradingDay = 1
         AND SecuMarket = 83
         ORDER BY TradingDate 
    """ % (start, end)

    pre_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if pre_tradingday.empty:
        return None

    pre_tradingday['calendar'] = pre_tradingday['date'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    res = pre_tradingday.groupby(['calendar']).agg(
        dict(zip(['date'], ['last'])))
    res = res.reset_index()
    res['year'] = res['calendar'].apply(lambda x: x[0])
    res['week'] = res['calendar'].apply(lambda x: x[1])
    res['date'] = pd.to_datetime(res['date'])
    return res

def get_last_trading_date_monthly(start,end):

    query = """
    SELECT TradingDate date
    FROM QT_TradingDayNew
         WHERE TradingDate >= '%s'
         AND TradingDate <= '%s'
         AND IfTradingDay = 1
         AND SecuMarket = 83
         ORDER BY TradingDate 
    """ % (start, end)

    pre_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if pre_tradingday.empty:
        return None

    fund_monthly_nv = pre_tradingday.copy()
    fund_monthly_nv['year'], fund_monthly_nv['month'] = \
        fund_monthly_nv['date'].apply(lambda x: x.year), \
            fund_monthly_nv['date'].apply(lambda x: x.month)
    fund_monthly_return = fund_monthly_nv.groupby(['year', 'month']).agg(
        dict(zip(['date'], ['last'])))
    fund_monthly_return = fund_monthly_return.reset_index()
    #fund_monthly_day = fund_monthly_nv.groupby('innercode').resample('M', on='end_date')[
    #    ['end_date', 'year', 'month']].last()
    #fund_monthly_day = fund_monthly_day.drop('end_date', axis=1).reset_index()

    fund_monthly_return['year'] = fund_monthly_return['date'].apply(lambda x: x.year)
    fund_monthly_return['month'] = fund_monthly_return['date'].apply(lambda x: x.month)

    return fund_monthly_return
def get_start_date(min_date):
    min_date = min_date['end_date'].iloc[0]
    calendar = dt.date(min_date.year, min_date.month, min_date.day).isocalendar()
    week_start = pd.to_datetime(dt.datetime.strptime(f'{calendar[0]}-{calendar[1]}-1', "%G-%V-%u").date())
    month_start = pd.to_datetime(dt.datetime(min_date.year, min_date.month, 1, 0, 0))
    quarter_start = pd.to_datetime(dt.datetime(min_date.year, min_date.quarter, 1, 0, 0))
    year_start = pd.to_datetime(dt.datetime(min_date.year, 1, 1, 0, 0))
    start_date = min(week_start, month_start, quarter_start, year_start)
    return start_date, week_start, month_start, quarter_start, year_start

def get_funds_weekly_returns(df):
    weekly_columns = ['innercode', 'date', 'end_date', 'year', 'week', 'complexnv', 'weekly_return', 'weekly_return_log','unitnv','unitnv_weekly_return','unitnv_weekly_return_log']
    return_list = ['complexnv', 'unitnv']
    return_weekly_list = ['complexnv', 'unitnv']
    fund_weekly_nv = df.copy()
    fund_weekly_nv['calendar'] = fund_weekly_nv['end_date'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    fund_weekly_return = fund_weekly_nv.groupby(['innercode', 'calendar']).agg(
        dict(zip(return_list + ['end_date'], ['last'] + ['last'] + ['last'])))
    fund_weekly_return = fund_weekly_return.rename(columns=dict(zip(return_list, return_weekly_list)))
    fund_weekly_return = fund_weekly_return.reset_index()
    fund_weekly_return['year'] = fund_weekly_return['calendar'].apply(lambda x: x[0])
    fund_weekly_return['week'] = fund_weekly_return['calendar'].apply(lambda x: x[1])
    fund_weekly_return['end_date'] = pd.to_datetime(fund_weekly_return['end_date'])
    #fund_weekly_return['weekly_return_log'] = fund_weekly_return['weekly_return']
    #fund_weekly_return['weekly_return'] = np.exp(fund_weekly_return['weekly_return_log']) - 1

    #统一到每周最后一个交易日
    date_st=get_last_trading_date_weekly(df['end_date'].min()- relativedelta(days=10), df['end_date'].max()+ relativedelta(days=10))
    if date_st is None or len(date_st) == 0:
        fund_weekly_return['date'] = np.nan
        return fund_weekly_return[weekly_columns]
    fund_weekly_return = date_st[['date', 'year', 'week']].merge(fund_weekly_return, on=['year', 'week'],how='left')
    fund_weekly_return['weekly_return_log'] = np.log(fund_weekly_return['complexnv'] / fund_weekly_return['complexnv'].shift(1))#.fillna(0)
    fund_weekly_return['weekly_return'] = (fund_weekly_return['complexnv'] / fund_weekly_return['complexnv'].shift(1) - 1)#.fillna(0)
    fund_weekly_return['unitnv_weekly_return_log'] = np.log(fund_weekly_return['unitnv'] / fund_weekly_return['unitnv'].shift(1))#.fillna(0)
    fund_weekly_return['unitnv_weekly_return'] = (fund_weekly_return['unitnv'] / fund_weekly_return['unitnv'].shift(1) - 1)#.fillna(0)
    fund_weekly_return = fund_weekly_return[weekly_columns]
    fund_weekly_return=fund_weekly_return[fund_weekly_return["complexnv"].notnull()]
    return fund_weekly_return

def get_index_weekly_returns(df):
    weekly_columns = ['date', 'end_date', 'year', 'week', 'close', 'weekly_return', 'weekly_return_log']
    return_list = ['close', 'log_return']
    return_weekly_list = ['close', 'weekly_return']
    fund_weekly_nv = df.copy()
    fund_weekly_nv['calendar'] = fund_weekly_nv['end_date'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    fund_weekly_return = fund_weekly_nv.groupby(['calendar']).agg(
        dict(zip(return_list + ['end_date'], ['last'] + ['sum'] + ['last'])))
    fund_weekly_return = fund_weekly_return.rename(columns=dict(zip(return_list, return_weekly_list)))
    fund_weekly_return = fund_weekly_return.reset_index()
    fund_weekly_return['year'] = fund_weekly_return['calendar'].apply(lambda x: x[0])
    fund_weekly_return['week'] = fund_weekly_return['calendar'].apply(lambda x: x[1])
    fund_weekly_return['end_date'] = pd.to_datetime(fund_weekly_return['end_date'])
    #fund_weekly_return['weekly_return_log'] = fund_weekly_return['weekly_return']
    #fund_weekly_return['weekly_return'] = np.exp(fund_weekly_return['weekly_return_log']) - 1

    #统一到每周最后一个交易日
    date_st=get_last_trading_date_weekly(df['end_date'].min()- relativedelta(days=10), df['end_date'].max()+ relativedelta(days=10))
    if date_st is None or len(date_st) == 0:
        fund_weekly_return['date'] = np.nan
        return fund_weekly_return[weekly_columns]
    fund_weekly_return = fund_weekly_return.merge(date_st[['date', 'year', 'week']], on=['year', 'week']) #how='left'

    fund_weekly_return['weekly_return_log'] = np.log(fund_weekly_return['close'] / fund_weekly_return['close'].shift(1)).fillna(0)
    fund_weekly_return['weekly_return'] = (fund_weekly_return['close'] / fund_weekly_return['close'].shift(1)-1).fillna(0)
    fund_weekly_return = fund_weekly_return[weekly_columns]
    return fund_weekly_return

def get_index_monthly_returns(df):
    monthly_columns = ['end_date', 'year', 'month', 'monthly_return']
    return_list = ['log_return']
    return_monthly_list = ['monthly_return_log']
    index_monthly_ret = df.copy()
    index_monthly_ret['year'], index_monthly_ret['month'] = \
        index_monthly_ret['end_date'].apply(lambda x: x.year), \
        index_monthly_ret['end_date'].apply(lambda x: x.month)
    index_monthly_return = index_monthly_ret.groupby(['year', 'month']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    index_monthly_return = index_monthly_return.reset_index()
    #index_monthly_day = index_monthly_ret.resample('M', on='end_date')[
    #    ['end_date', 'year', 'month']].last()
    #index_monthly_day = index_monthly_day.drop('end_date', axis=1).reset_index()
    #index_monthly_return = index_monthly_return.rename(columns=dict(zip(return_list + ['end_date'],
    #                                                                    return_monthly_list + ['real'])))
    index_monthly_return = index_monthly_return.rename(columns=dict(zip(return_list, return_monthly_list)))
    #index_monthly_return = index_monthly_day.merge(index_monthly_return, on=['year', 'month'], how='left')
    #index_monthly_return.loc[index_monthly_return['real'].isna(), 'real'] = index_monthly_return['end_date']
    #index_monthly_return = index_monthly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    index_monthly_return['year'] = index_monthly_return['end_date'].apply(lambda x: x.year)
    index_monthly_return['month'] = index_monthly_return['end_date'].apply(lambda x: x.month)
    index_monthly_return['end_date'] = pd.to_datetime(index_monthly_return['end_date'])
    index_monthly_return['monthly_return'] = np.exp(index_monthly_return['monthly_return_log']) - 1
    index_monthly_return = index_monthly_return[monthly_columns]
    return index_monthly_return
def get_funds_monthly_returns(df):
    monthly_columns = ['innercode', 'date', 'end_date', 'year', 'month', 'complexnv', 'monthly_return', 'monthly_return_log','unitnv','unitnv_monthly_return','unitnv_monthly_return_log']
    return_list = ['complexnv', 'unitnv']
    return_monthly_list = ['complexnv', 'unitnv']
    fund_monthly_nv = df.copy()
    fund_monthly_nv['year'], fund_monthly_nv['month'] = \
        fund_monthly_nv['end_date'].apply(lambda x: x.year), \
        fund_monthly_nv['end_date'].apply(lambda x: x.month)
    fund_monthly_return = fund_monthly_nv.groupby(['innercode', 'year', 'month']).agg(
        dict(zip(return_list + ['end_date'], ['last'] + ['last'] + ['last'])))
    fund_monthly_return = fund_monthly_return.reset_index()
    fund_monthly_day = fund_monthly_nv.groupby('innercode').resample('M', on='end_date')[
        ['end_date', 'year', 'month']].last()
    fund_monthly_day = fund_monthly_day.drop('end_date', axis=1).reset_index()
    fund_monthly_return = fund_monthly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_monthly_list + ['real'])))
    fund_monthly_return = fund_monthly_day.merge(fund_monthly_return, on=['innercode', 'year', 'month'], how='left')
    fund_monthly_return.loc[fund_monthly_return['real'].isna(), 'real'] = fund_monthly_return['end_date']
    fund_monthly_return = fund_monthly_return.rename(columns={'end_date': 'date', 'real': 'end_date'})
    #fund_monthly_return = fund_monthly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_monthly_return['year'] = fund_monthly_return['end_date'].apply(lambda x: x.year)
    fund_monthly_return['month'] = fund_monthly_return['end_date'].apply(lambda x: x.month)
    fund_monthly_return['end_date'] = pd.to_datetime(fund_monthly_return['end_date'])

    fund_monthly_return['monthly_return_log'] = np.log(fund_monthly_return['complexnv'] / fund_monthly_return['complexnv'].shift(1))  # .fillna(0)
    fund_monthly_return['monthly_return'] = (fund_monthly_return['complexnv'] / fund_monthly_return['complexnv'].shift(1) - 1)  # .fillna(0)
    fund_monthly_return['unitnv_monthly_return_log'] = np.log(fund_monthly_return['unitnv'] / fund_monthly_return['unitnv'].shift(1))  # .fillna(0)
    fund_monthly_return['unitnv_monthly_return'] = (fund_monthly_return['unitnv'] / fund_monthly_return['unitnv'].shift(1) - 1)  # .fillna(0)

    fund_monthly_return = fund_monthly_return[monthly_columns]
    fund_monthly_return = fund_monthly_return[fund_monthly_return["complexnv"].notnull()]
    return fund_monthly_return

def get_funds_quarterly_returns(df):
    quarterly_columns = ['innercode', 'date', 'end_date', 'year', 'quarter', 'complexnv', 'quarterly_return', 'quarterly_return_log','unitnv','unitnv_quarterly_return','unitnv_quarterly_return_log']
    return_list = ['complexnv', 'unitnv']
    return_quarterly_list = ['complexnv', 'unitnv']
    fund_quarterly_nv = df.copy()
    fund_quarterly_nv['year'], fund_quarterly_nv['quarter'] = \
        fund_quarterly_nv['end_date'].apply(lambda x: x.year), \
        fund_quarterly_nv['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return = fund_quarterly_nv.groupby(['innercode', 'year', 'quarter']).agg(
        dict(zip(return_list + ['end_date'], ['last'] + ['last'] + ['last'])))
    fund_quarterly_return = fund_quarterly_return.reset_index()
    fund_quarterly_day = fund_quarterly_nv.groupby('innercode').resample('Q', on='end_date')[
        ['end_date', 'year', 'quarter']].last()
    fund_quarterly_day = fund_quarterly_day.drop('end_date', axis=1).reset_index()
    fund_quarterly_return = fund_quarterly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_quarterly_list + ['real'])))
    fund_quarterly_return = fund_quarterly_day.merge(fund_quarterly_return,
                                                     on=['innercode', 'year', 'quarter'], how='left')
    fund_quarterly_return.loc[fund_quarterly_return['real'].isna(), 'real'] = fund_quarterly_return['end_date']
    fund_quarterly_return = fund_quarterly_return.rename(columns={'end_date': 'date', 'real': 'end_date'})
    #fund_quarterly_return = fund_quarterly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_quarterly_return['year'] = fund_quarterly_return['end_date'].apply(lambda x: x.year)
    fund_quarterly_return['quarter'] = fund_quarterly_return['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return['end_date'] = pd.to_datetime(fund_quarterly_return['end_date'])

    fund_quarterly_return['quarterly_return_log'] = np.log(fund_quarterly_return['complexnv'] / fund_quarterly_return['complexnv'].shift(1))  # .fillna(0)
    fund_quarterly_return['quarterly_return'] = (fund_quarterly_return['complexnv'] / fund_quarterly_return['complexnv'].shift(1) - 1)  # .fillna(0)
    fund_quarterly_return['unitnv_quarterly_return_log'] = np.log(fund_quarterly_return['unitnv'] / fund_quarterly_return['unitnv'].shift(1))  # .fillna(0)
    fund_quarterly_return['unitnv_quarterly_return'] = (fund_quarterly_return['unitnv'] / fund_quarterly_return['unitnv'].shift(1) - 1)  # .fillna(0)

    fund_quarterly_return = fund_quarterly_return[quarterly_columns]
    fund_quarterly_return = fund_quarterly_return[fund_quarterly_return["complexnv"].notnull()]

    #fund_quarterly_return['quarterly_return_log'] = fund_quarterly_return['quarterly_return']
    #fund_quarterly_return['quarterly_return'] = np.exp(fund_quarterly_return['quarterly_return_log']) - 1
    #fund_quarterly_return = fund_quarterly_return[quarterly_columns]
    return fund_quarterly_return


def get_funds_yearly_returns(df):
    yearly_columns = ['innercode', 'date', 'end_date', 'year', 'complexnv', 'yearly_return', 'yearly_return_log','unitnv','unitnv_yearly_return','unitnv_yearly_return_log']
    return_list = ['complexnv','unitnv']
    return_yearly_list = ['complexnv','unitnv']
    fund_yearly_nv = df.copy()
    fund_yearly_nv['year'] = fund_yearly_nv['end_date'].apply(lambda x: x.year)
    fund_yearly_return = fund_yearly_nv.groupby(['innercode', 'year']).agg(
        dict(zip(return_list + ['end_date'], ['last'] + ['last'] + ['last'])))
    fund_yearly_return = fund_yearly_return.reset_index()
    fund_yearly_day = fund_yearly_nv.groupby('innercode').resample('Y', on='end_date')[
        ['end_date', 'year']].last()
    fund_yearly_day = fund_yearly_day.drop('end_date', axis=1).reset_index()
    fund_yearly_return = fund_yearly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_yearly_list + ['real'])))
    fund_yearly_return = fund_yearly_day.merge(fund_yearly_return, on=['innercode', 'year'], how='left')
    fund_yearly_return.loc[fund_yearly_return['real'].isna(), 'real'] = fund_yearly_return['end_date']
    fund_yearly_return = fund_yearly_return.rename(columns={'end_date': 'date', 'real': 'end_date'})
    #fund_yearly_return = fund_yearly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_yearly_return['year'] = fund_yearly_return['end_date'].apply(lambda x: x.year)
    fund_yearly_return['end_date'] = pd.to_datetime(fund_yearly_return['end_date'])

    fund_yearly_return['yearly_return_log'] = np.log(fund_yearly_return['complexnv'] / fund_yearly_return['complexnv'].shift(1))  # .fillna(0)
    fund_yearly_return['yearly_return'] = (fund_yearly_return['complexnv'] / fund_yearly_return['complexnv'].shift(1) - 1)  # .fillna(0)
    fund_yearly_return['unitnv_yearly_return_log'] = np.log(fund_yearly_return['unitnv'] / fund_yearly_return['unitnv'].shift(1))  # .fillna(0)
    fund_yearly_return['unitnv_yearly_return'] = (fund_yearly_return['unitnv'] / fund_yearly_return['unitnv'].shift(1) - 1)  # .fillna(0)

    fund_yearly_return = fund_yearly_return[yearly_columns]
    fund_yearly_return = fund_yearly_return[fund_yearly_return["complexnv"].notnull()]

    #fund_yearly_return['yearly_return_log'] = fund_yearly_return['yearly_return']
    #fund_yearly_return['yearly_return'] = np.exp(fund_yearly_return['yearly_return_log']) - 1
    #fund_yearly_return = fund_yearly_return[yearly_columns]
    return fund_yearly_return


def calculate_funds_period_return_priv(request_id, type, innercodes=None):

    # funds = get_non_monetary_funds()
    if innercodes:
        funds = get_funds_by_codes_priv(innercodes)
    else:
        funds = get_funds_priv()
    if funds.empty:
        return {'if_success': 'no update'}
    logger.info('number of funds to update period return: %s' % (len(funds)))
    for i in np.arange(len(funds)):
        innercode = funds['fund_id'].iloc[i]
        logger.info(innercode)
        max_updatetime1, date1 = get_max_ret_updatetime_priv(innercode, table_name='pf_weekly_ret')
        # mf_weekly_ret中该基金最大的update_time和对应的end_date
        max_updatetime2, date2 = get_max_ret_updatetime_priv(innercode, table_name='pf_monthly_ret')
        max_updatetime3, date3 = get_max_ret_updatetime_priv(innercode, table_name='pf_quarterly_ret')
        max_updatetime4, date4 = get_max_ret_updatetime_priv(innercode, table_name='pf_yearly_ret')
        max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
        if None in max_updatetimes:
            max_updatetime = None
        else:
            max_updatetime = min(max_updatetimes)
            min_date = min([date1, date2, date3, date4])

        if max_updatetime is None:

            df = get_fund_ret_by_fund_priv(innercode)
            if df.empty:
                continue
            week_start = date1
            month_start = date2
            quarter_start = date3
            year_start = date4
        else:
            #补数据的时候 max_updatetime 条件要调整，因为差距过大,否则会漏数据，等正常跑数据后，可以注释
            max_updatetime = min([max_updatetime,min_date])
            min_date = get_min_date_by_updatetime_priv(innercode, max_updatetime)

            if min_date.empty:
                continue
            start_date, week_start, month_start, quarter_start, year_start = get_start_date(min_date)

            df = get_fund_ret_priv(innercode, start_date)

            if df.empty:
                continue

        weekly_return = get_funds_weekly_returns(df)
        weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        if week_start is not None:
            weekly_return = weekly_return[weekly_return['end_date'] > week_start]
            DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',
                              ext_sql="""delete from pf_weekly_ret
                                        where innercode = '%s'
                                        and end_date > '%s'""" % (innercode, week_start),
                                        del_data=True,has_jsid=False)
        else:
            DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',False)

        monthly_return = get_funds_monthly_returns(df)
        monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        if month_start is not None :
            monthly_return = monthly_return[monthly_return['end_date'] > month_start]
            DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',
                              ext_sql="""delete from pf_monthly_ret
                                        where innercode = '%s'
                                        and end_date > '%s'""" % (innercode, month_start),
                                        del_data=True,has_jsid=False)
        else:
            DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False)

        quarterly_return = get_funds_quarterly_returns(df)
        quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        if quarter_start is not None:
            quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
            DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',
                              ext_sql="""delete from pf_quarterly_ret 
                                        where innercode = '%s' 
                                        and end_date > '%s'""" % (innercode, quarter_start),
                                        del_data=True,has_jsid=False)
        else:
            DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',False)

        yearly_return = get_funds_yearly_returns(df)
        yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        if year_start is not None:
            yearly_return = yearly_return[yearly_return['end_date'] > year_start]
            DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',
                              ext_sql="""delete from pf_yearly_ret 
                                        where innercode = '%s' 
                                        and end_date > '%s'""" % (innercode, year_start),
                                        del_data=True,has_jsid=False)
        else:
            DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',False)

    return {'if_success': 'success'}

def calculate_funds_period_return_priv_new(request_id, type, innercodes=None):
    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):

        start_id = i * interval
        end_id = (i + 1) * interval

        start = datetime.now()  # 程序开始时间,单位为秒
        print("start_time:", start)
        logger.info("计算：" + str(start_id) +"-----"+ str(end_id))

        weekly_return = get_fund_priv_weekly_return(start_id,end_id)

        end = datetime.now()
        print("end_time:", end)
        run_time = end - start  # 程序的运行时间
        print("逻辑处理run_time:", run_time)

        if weekly_return is None or len(weekly_return) == 0:
            continue
        weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',False)
        # if week_start is not None:
        #     weekly_return = weekly_return[weekly_return['end_date'] > week_start]
        #     DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',
        #                       ext_sql="""delete from pf_weekly_ret
        #                                 where innercode = '%s'
        #                                 and end_date > '%s'""" % (innercode, week_start),
        #                                 del_data=True)
        # else:
        #     DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund')

        # monthly_return = get_funds_monthly_returns(df)
        # monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        # if month_start is not None :
        #     monthly_return = monthly_return[monthly_return['end_date'] > month_start]
        #     DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',
        #                       ext_sql="""delete from pf_monthly_ret
        #                                 where innercode = '%s'
        #                                 and end_date > '%s'""" % (innercode, month_start),
        #                                 del_data=True)
        # else:
        #     DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund')
        #
        # quarterly_return = get_funds_quarterly_returns(df)
        # quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        # if quarter_start is not None:
        #     quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
        #     DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',
        #                       ext_sql="""delete from pf_quarterly_ret
        #                                 where innercode = '%s'
        #                                 and end_date > '%s'""" % (innercode, quarter_start),
        #                                 del_data=True)
        # else:
        #     DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund')
        #
        # yearly_return = get_funds_yearly_returns(df)
        # yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        # if year_start is not None:
        #     yearly_return = yearly_return[yearly_return['end_date'] > year_start]
        #     DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',
        #                       ext_sql="""delete from pf_yearly_ret
        #                                 where innercode = '%s'
        #                                 and end_date > '%s'""" % (innercode, year_start),
        #                                 del_data=True)
        # else:
        #     DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund')

    return {'if_success': 'success'}
def calculate_funds_period_return_priv_update(request_id,type,start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_weekly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_update")
    logger.info("计算开始：")

    weekly_return = get_fund_priv_weekly_return_update(start_date,end_date)

    if weekly_return is None or len(weekly_return) == 0:
        logger.info("没有更新数据，跳过")
        return
    weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

    logger.info("入库开始：")

    DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',False)

    return {'if_success': 'success'}
def calculate_funds_period_return_priv_update_batch(request_id,type,start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_weekly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_update")

    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id/interval)):

        start_id = i * interval
        end_id = (i + 1) * interval

        logger.info("计算开始：" + str(start_id) + "-----" + str(end_id))

        weekly_return = get_fund_priv_weekly_return_update_batch(start_date,end_date,start_id,end_id)

        if weekly_return is None or len(weekly_return) == 0:
            logger.info("没有更新数据，跳过")
            continue
        weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

        logger.info("入库开始：" + str(start_id) + "-----" + str(end_id))

        DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund',False)

    return {'if_success': 'success'}

def calculate_funds_period_return_priv_year(request_id, type, innercodes=None):
    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):

        start_id = i * interval
        end_id = (i + 1) * interval

        start = datetime.now()  # 程序开始时间,单位为秒
        print("start_time:", start)
        logger.info("计算：" + str(start_id) +"-----"+ str(end_id))

        yearly_return = get_fund_priv_yearly_return(start_id,end_id)

        end = datetime.now()
        print("end_time:", end)
        run_time = end - start  # 程序的运行时间
        print("逻辑处理run_time:", run_time)

        if yearly_return is None or len(yearly_return) == 0:
            continue
        yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',False)
    return {'if_success': 'success'}
def calculate_funds_period_return_priv_year_update(request_id, type, start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_yearly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() # + relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_year_update")
    logger.info("计算开始：")

    yearly_return = get_fund_priv_yearly_return_update(start_date,end_date)

    if yearly_return is None or len(yearly_return) == 0:
        logger.info("没有更新数据，跳过")
        return
    yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

    logger.info("入库开始：")

    DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',False)

    return {'if_success': 'success'}
def calculate_funds_period_return_priv_year_update_batch(request_id, type, start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_yearly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() # + relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_year_update")

    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):
        start_id = i * interval
        end_id = (i + 1) * interval

        logger.info("计算开始：" + str(start_id) + "-----" + str(end_id))

        yearly_return = get_fund_priv_yearly_return_update_batch(start_date,end_date,start_id,end_id)

        if yearly_return is None or len(yearly_return) == 0:
            logger.info("没有更新数据，跳过")
            continue
        yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

        logger.info("入库开始：" + str(start_id) + "-----" + str(end_id))

        DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund',False)

    return {'if_success': 'success'}

def calculate_funds_period_return_priv_quarter(request_id, type, innercodes=None):
    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):

        start_id = i * interval
        end_id = (i + 1) * interval

        start = datetime.now()  # 程序开始时间,单位为秒
        print("start_time:", start)
        logger.info("计算：" + str(start_id) +"-----"+ str(end_id))

        quarterly_return = get_fund_priv_quarterly_return(start_id,end_id)

        end = datetime.now()
        print("end_time:", end)
        run_time = end - start  # 程序的运行时间
        print("逻辑处理run_time:", run_time)

        if quarterly_return is None or len(quarterly_return) == 0:
            continue
        quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',False)
    return {'if_success': 'success'}
def calculate_funds_period_return_priv_quarter_update(request_id, type, start_date=None,end_date=None):

    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_quarterly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_quarter_update")


    logger.info("计算开始：")

    quarterly_return = get_fund_priv_quarterly_return_update(start_date,end_date)

    if quarterly_return is None or len(quarterly_return) == 0:
        logger.info("没有更新数据，跳过")
        return
    quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

    logger.info("入库开始：")

    DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',False)

    return {'if_success': 'success'}
def calculate_funds_period_return_priv_quarter_update_batch(request_id, type, start_date=None,end_date=None):

    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_quarterly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_quarter_update")

    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):
        start_id = i * interval
        end_id = (i + 1) * interval

        logger.info("计算开始：" + str(start_id) + "-----" + str(end_id))

        quarterly_return = get_fund_priv_quarterly_return_update_batch(start_date,end_date,start_id,end_id)

        if quarterly_return is None or len(quarterly_return) == 0:
            logger.info("没有更新数据，跳过")
            continue
        quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

        logger.info("入库开始：" + str(start_id) + "-----" + str(end_id))

        DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund',False)
    return {'if_success': 'success'}

def calculate_funds_period_return_priv_month(request_id, type, innercodes=None):
    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):

        start_id = i * interval
        end_id = (i + 1) * interval

        start = datetime.now()  # 程序开始时间,单位为秒
        print("start_time:", start)
        logger.info("计算：" + str(start_id) +"-----"+ str(end_id))

        monthly_return = get_fund_priv_monthly_return(start_id,end_id)

        end = datetime.now()
        print("end_time:", end)
        run_time = end - start  # 程序的运行时间
        print("逻辑处理run_time:", run_time)

        if monthly_return is None or len(monthly_return) == 0:
            continue
        monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
        DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False)
    return {'if_success': 'success'}
def calculate_funds_period_return_priv_month_update(request_id, type, start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_monthly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_month_update")
    logger.info("计算开始")

    monthly_return = get_fund_priv_monthly_return_update(start_date,end_date)

    if monthly_return is None or len(monthly_return) == 0:
        logger.info("没有更新数据")
        return
    monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

    logger.info("入库开始")

    DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False)

    return {'if_success': 'success'}
def calculate_funds_period_return_priv_month_update_batch(request_id, type, start_date=None,end_date=None):
    if start_date is None:
        start_date = pd.to_datetime(get_max_updatetime_priv("pf_monthly_ret")) - relativedelta(days=10)
        if start_date == np.nan:
            start_date = dt.datetime.today() - relativedelta(days=10)
    start_date = str(start_date)[:10]

    if end_date is None:
        end_date = dt.datetime.today() #+ relativedelta(days=10)
    end_date = str(end_date)[:10]

    logger.info("calculate_funds_period_return_priv_month_update")

    max_id = get_max_id_priv()
    interval = 10000
    for i in range(0, math.ceil(max_id / interval)):
        start_id = i * interval
        end_id = (i + 1) * interval

        logger.info("计算开始：" + str(start_id) + "-----" + str(end_id))

        monthly_return = get_fund_priv_monthly_return_update_batch(start_date,end_date,start_id,end_id)

        if monthly_return is None or len(monthly_return) == 0:
            logger.info("没有更新数据，跳过")
            continue
        monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)

        logger.info("入库开始：" + str(start_id) + "-----" + str(end_id))

        DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False)

    return {'if_success': 'success'}

##私募代销库，每次都全量刷新
def calculate_funds_period_return_priv_dx(request_id, type, end_date=dt.datetime.today()):

    logger.info("calculate_funds_period_return_priv_dx")

    logger.info("计算开始：weekly_return_dx")
    weekly_return = get_fund_priv_weekly_return_dx(end_date)
    if weekly_return is None or len(weekly_return) == 0:
        logger.info("没有更新数据，跳过")
    weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：weekly_return_dx")
    DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund', False,ext_sql="""delete from pf_weekly_ret where source = 2 """)

    logger.info("计算开始：monthly_return_dx")
    monthly_return = get_fund_priv_monthly_return_dx(end_date)
    if monthly_return is None or len(monthly_return) == 0:
        logger.info("没有更新数据，跳过")
    monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：monthly_return_dx")
    DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False,ext_sql="""delete from pf_monthly_ret where source = 2 """)


    logger.info("计算开始：quarterly_return_dx")
    quarterly_return = get_fund_priv_quarterly_return_dx(end_date)
    if quarterly_return is None or len(quarterly_return) == 0:
        logger.info("没有更新数据，跳过")
    quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：quarterly_return_dx")
    DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund', False,ext_sql="""delete from pf_quarterly_ret where source = 2 """)


    logger.info("计算开始：yearly_return_dx")
    yearly_return = get_fund_priv_yearly_return_dx(end_date)
    if yearly_return is None or len(yearly_return) == 0:
        logger.info("没有更新数据，跳过")
    yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：yearly_return_dx")
    DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund', False,ext_sql="""delete from pf_yearly_ret where source = 2 """)
    return {'if_success': 'success'}


def calculate_funds_nav_priv_pj(request_id, type, end_date=dt.datetime.today()):
    logger.info("calculate_funds_nav_priv_pj")
    data = get_funds_nav_priv_pj()

    logger.info("入库开始：pf_nav_re")
    DbHandleUtil.save('pf_nav_re', data, 'priv_fund', False,ext_sql="""truncate pf_nav_re """)

    return {'if_success': 'success'}

def calculate_funds_nav_priv_dx(request_id, type, end_date=dt.datetime.today()):
    logger.info("calculate_funds_nav_priv_dx")
    data = get_funds_nav_priv_dx()

    logger.info("入库开始：pf_nav_re_dx")
    DbHandleUtil.save('pf_nav_re_dx', data, 'priv_fund', False,ext_sql="""truncate pf_nav_re_dx """)

    return {'if_success': 'success'}

def calculate_funds_period_return_priv_pj(request_id, type, end_date=dt.datetime.today()):

    logger.info("calculate_funds_period_return_priv_pj")

    logger.info("计算开始：weekly_return_pj")
    weekly_return = get_fund_priv_weekly_return_pj(end_date)
    if weekly_return is None or len(weekly_return) == 0:
        logger.info("没有更新数据，跳过")
    weekly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：weekly_return_pj")
    DbHandleUtil.save('pf_weekly_ret', weekly_return, 'priv_fund', False,ext_sql="""delete from pf_weekly_ret where source = 3 """)

    logger.info("计算开始：monthly_return_pj")
    monthly_return = get_fund_priv_monthly_return_pj(end_date)
    if monthly_return is None or len(monthly_return) == 0:
        logger.info("没有更新数据，跳过")
    monthly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：monthly_return_pj")
    DbHandleUtil.save('pf_monthly_ret', monthly_return, 'priv_fund',False,ext_sql="""delete from pf_monthly_ret where source = 3 """)


    logger.info("计算开始：quarterly_return_pj")
    quarterly_return = get_fund_priv_quarterly_return_pj(end_date)
    if quarterly_return is None or len(quarterly_return) == 0:
        logger.info("没有更新数据，跳过")
    quarterly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：quarterly_return_pj")
    DbHandleUtil.save('pf_quarterly_ret', quarterly_return, 'priv_fund', False,ext_sql="""delete from pf_quarterly_ret where source = 3 """)


    logger.info("计算开始：yearly_return_pj")
    yearly_return = get_fund_priv_yearly_return_pj(end_date)
    if yearly_return is None or len(yearly_return) == 0:
        logger.info("没有更新数据，跳过")
    yearly_return.replace([np.inf, -np.inf], np.nan, inplace=True)
    logger.info("入库开始：yearly_return_pj")
    DbHandleUtil.save('pf_yearly_ret', yearly_return, 'priv_fund', False,ext_sql="""delete from pf_yearly_ret where source = 3 """)
    return {'if_success': 'success'}

"""
endIsNow： 当且仅当end为None前提下才有效 True 当期日期 False 公布收益最后日期
"""
def calculate_funds_nv_miss_rate(request_id, type, innercodes, endIsNow = True, end = None, start = None ,period = 0):
    #获取基金统计区间，默认有净值以来，到当前时间
    label = False
    if end is None and endIsNow:
        end = dt.datetime.today().strftime('%Y-%m-%d')
        label = True

    #计算净值表里面周数和月数
    fundWeek = get_priv_funds_weekly_return(innercodes, start, end)
    #fundWeekNum = fundWeek.groupby(["innercode"])['week'].count().reset_index()
    #fundWeekNum = fundWeek.groupby(["innercode"]).agg(
    #    dict(zip(['end_date', 'week'], ['first', 'count']))).reset_index()
    d = {
        'start_date': ('date', 'first'),
        'end_date': ('date', 'last'),
        'week': ('week', 'count')
    }
    fundWeekNum = fundWeek.groupby(["innercode"]).agg(
        **d
    ).reset_index()

    fundMonth = get_priv_funds_monthly_return(innercodes, start, end)
    fundMonthNum = fundMonth.groupby(["innercode"])['month'].count().reset_index()
    stat = pd.merge(fundWeekNum, fundMonthNum, on="innercode", how='left')

    if label:
        stat["end_date"] = end

    #计算交易日表中总的周数和月数
    #stat["weekTotal"] = get_last_trading_date_weekly(start, end).shape[0]
    #stat["monthTotal"] = get_last_trading_date_monthly(start, end).shape[0]

    #stat['week_total'] = stat[['start_date', 'end_date']].apply(lambda x: print(str(x['start_date'])+"---"+str(x['end_date'])), axis=1)

    if (period == 0 or period ==1) and len(fundWeek) > 0:
        stat['week_total'] = stat[['start_date', 'end_date']].apply(lambda x: get_last_trading_date_weekly(x['start_date'], x['end_date']).shape[0], axis=1)
        if stat["week_total"] is not None or stat["week_total"] != 0:
            stat["week_miss_rate"] = 1 - stat["week"] / stat["week_total"]
            stat["week_miss_rate"] = stat["week_miss_rate"].apply(lambda x: 0 if x < 0 else x)
        else:
            stat["week_miss_rate"] = np.nan
    else :
        stat["week_miss_rate"] = np.nan

    if (period == 0 or period == 2) and len(fundMonth) > 0:
        stat['month_total'] = stat[['start_date', 'end_date']].apply(lambda x: get_last_trading_date_monthly(x['start_date'], x['end_date']).shape[0], axis=1)
        if stat["month_total"] is not None or stat["month_total"] != 0:
            stat["month_miss_rate"] = 1 - stat["month"] / stat["month_total"]
            stat["month_miss_rate"] = stat["month_miss_rate"].apply(lambda x: 0 if x < 0 else x)
        else:
            stat["month_miss_rate"] = np.nan
    else:
        stat["month_miss_rate"] = np.nan

    #DbHandleUtil.save('pf_miss_rate_tmp', stat, 'priv_fund')
    return stat

def calculate_funds_nv_miss_rate_new():


    query = """
        SELECT 
        a.innercode
        ,a.start_date
        ,a.end_date
        ,a.week 
        ,b.month
        ,c.week_total
        ,d.month_total 
        ,GREATEST(1-WEEK/week_total,0) AS week_miss_rate
        ,GREATEST(1-MONTH/month_total,0) AS month_miss_rate
        FROM
        (
            SELECT a.* FROM	
                (
                SELECT innercode
                ,MIN(DATE) start_date
                ,MAX(DATE) end_date
                ,COUNT(weekly_return) WEEK 
                ,YEARWEEK(MIN(DATE),1) start_year_week
                ,YEAR(MIN(DATE)) start_year
                ,MONTH(MIN(DATE)) start_month
                -- ,WEEK(MIN(DATE),6) start_week 
                FROM pf_weekly_ret  
                WHERE -- innerCode =65
                date <= '2024-03-31'
                GROUP BY innercode
                )a
            left join  zyyx.t_fund_info b
            on a.innercode = b.fund_id
            where b.end_date>'2024-03-31' or b.end_date is null
        )a
        INNER JOIN
        (
            SELECT innercode,MIN(DATE) start_date,MAX(DATE) end_date,COUNT(monthly_return) MONTH FROM pf_monthly_ret  
            WHERE -- innerCode =65
            date <= '2024-03-31'
            GROUP BY innercode
        )b
        ON a.innercode =b.innercode
        LEFT JOIN
        (
            SELECT 
            YEARWEEK(TradingDate,1) year_week
            ,row_number() OVER ( ORDER BY YEARWEEK(TradingDate,1) DESC) week_total  
            FROM jydb.QT_TradingDayNew
            WHERE TradingDate >= '1990-01-01'
            AND TradingDate <= '2024-03-31'
            AND IfTradingDay = 1
            AND SecuMarket = 83
            GROUP BY YEARWEEK(TradingDate,1)
		
        )c
        ON a.start_year_week=c.year_week 
        LEFT JOIN
        (
              SELECT year_t,month_t,row_number() OVER ( ORDER BY year_t DESC,month_t DESC) month_total  
              FROM
              (  
                 SELECT TradingDate,YEAR(TradingDate) year_t,MONTH(TradingDate) month_t
                 FROM jydb.QT_TradingDayNew
                 WHERE TradingDate >= '1990-01-01'
                 AND TradingDate <= '2024-03-31'
                 AND IfTradingDay = 1
                 AND SecuMarket = 83
                 ORDER BY TradingDate 
              )a 
              GROUP BY year_t,month_t
        )d
        ON a.start_year=d.year_t AND a.start_month=d.month_t
        
        
    """#.format(start_id=start_id, end_id=end_id)
    stat = pd.read_sql(query, DbUtil.get_conn('priv_fund'))



    DbHandleUtil.save('pf_miss_rate_tmp', stat, 'priv_fund')
    return {'if_success': 'success'}

def get_third_class_type_category():
    try:
        query = """
        SELECT type_code class_code, type_name fund_type, level from pf_type where category = 1 and type_code <> 102
        """
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


if __name__ == '__main__':
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    #calculate_funds_period_return_priv('request_id', 'type') #效率低，可用于增量更新
    #calculate_funds_period_return_priv_new('request_id', 'type')
    #print("start year")
    #calculate_funds_period_return_priv_year('request_id', 'type')
    #print("start quarter")
    #calculate_funds_period_return_priv_quarter('request_id', 'type')
    #print("start month")
    #calculate_funds_period_return_priv_month('request_id', 'type')
    #print("start weekly")
    #calculate_funds_period_return_priv_new('request_id', 'type')

    #calculate_funds_period_return_priv_update("request_id", "type", start_date="2024-04-12")
    #calculate_funds_period_return_priv_year_update('request_id', 'type', start_date="2024-04-12",end_date="2024-06-21")
    #calculate_funds_period_return_priv_quarter_update('request_id', 'type' ,start_date="2024-04-12",end_date="2024-06-21")
    #calculate_funds_period_return_priv_month_update('request_id', 'type' ,start_date="2024-04-12",end_date="2024-06-21")
    #calculate_funds_period_return_priv_dx("request_id", "type", end_date=dt.datetime.today())


    #calculate_funds_nv_miss_rate()
    #calculate_funds_nv_miss_rate_new()

    calculate_funds_nav_priv_pj('request_id', 'type', end_date=dt.datetime.today())
    calculate_funds_period_return_priv_pj("request_id", "type", end_date=dt.datetime.today())

    # calculate_funds_nav_priv_dx('request_id', 'type', end_date=dt.datetime.today())
    # calculate_funds_period_return_priv_dx("request_id", "type", end_date=dt.datetime.today())

    #get_last_trading_date_weekly('2005-07-07', '2025-04-19')
    #get_last_trading_date_monthly('2024-01-01', '2024-05-09')
    #innercodes = [301082, 61, 245003]
    #innercodes = [188716]
    #innercodes = get_funds_priv_tmp()["fund_id"].to_list()
    #ret=calculate_funds_nv_miss_rate("request_id", "type", innercodes, False,end=None,start="2016-08-29",period=1)
    #df = get_fund_ret_by_fund_priv(65)
    #ret = get_funds_monthly_returns(df)
    #print(ret)
    #for date in ['2017-07-07 00:00:00','2007-11-25','2009-09-25 00:00:00','2010-01-08 00:00:00']:
    #    ret=get_last_trading_date_weekly(date, '2024-04-19').shape[0]
    #    print(ret)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")