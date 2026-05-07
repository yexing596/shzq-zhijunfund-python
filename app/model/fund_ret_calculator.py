#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Sep 25 10:54:59 2019

@author: yunongwu
"""
import calendar
import pandas as pd
import numpy as np
import datetime as dt
from dateutil.relativedelta import relativedelta
from functools import reduce
from app.utils import *
from app.common.log import logger
from app.model.basic_func import *
from app.model.fund_indicators_calculator import *
from app.repository.fund_change_new import get_all_hist_convert, get_all_hist_innercodes
from app.repository.fund_information import *
from app.repository.fund_type import *
from app.repository.mf_return import *
from app.repository.mf_monthly_ret import *
from app.repository.mf_quarterly_ret import *
from app.repository.mf_yearly_ret import *
from app.repository.mf_mfreturn import *
from app.repository.QT_TradingDayNew import get_period_tradingdays, get_trading_days
from app.repository.MF_FundNetValueRe import *
from app.repository.MF_NetValue import get_accuunit_nvs_by_fund, get_accuunit_nvs_by_date, get_last_accuunitnv_date
from app.repository.fund_hist_type import *
from app.repository.fund_type import get_funds_types
#%%
# 全市场基金获取，非货币市场基金基金和短期理财债券基金基金
#######################################################################################################################

#%%
# 获取单位净值，累计单位净值，复权单位净值数据
#%%
# mutual_fund_ret
def get_funds_complexnv_returns(funds_nv):
    return_list = ['unitnv_log_return', 'complex_log_return']
    nv_list = ['unitnv', 'complexnv']
    funds_nv['unitnv'].fillna(value=np.nan, inplace=True)
    funds_nv['complexnv'].fillna(value=np.nan, inplace=True)
    funds_nv[return_list] = funds_nv.groupby('innercode')[nv_list].apply(lambda x: np.log(x / x.shift(1)))
    return funds_nv


def get_funds_accuunitnv_returns(funds_nv):
    funds_nv['accuunitnv'].fillna(value=np.nan, inplace=True)
    funds_nv['accuunitnv_log_return'] = funds_nv.groupby('innercode')['accuunitnv'].apply(
        lambda x: np.log(x / x.shift(1)))
    return funds_nv


def get_mf_fundnetvaluere(innercode):
    query1 = """
    SELECT InnerCode innercode, TradingDay end_date, UnitNVRestored complexnv
    FROM MF_FundNetValueRe
    WHERE InnerCode = {innercode}
    """.format(innercode=innercode)
    funds_nv = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    return funds_nv


#%%
# mutual_fund_weekly_ret
def get_funds_weekly_returns(df):
    weekly_columns = ['secucode', 'end_date', 'year', 'week', 'weekly_return']
    return_list = ['complex_log_return']
    return_weekly_list = ['weekly_return']
    fund_weekly_nv = df.copy()
    fund_weekly_nv['calendar'] = fund_weekly_nv['end_date'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    fund_weekly_return = fund_weekly_nv.groupby(['secucode', 'calendar']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_weekly_return = fund_weekly_return.rename(columns=dict(zip(return_list, return_weekly_list)))
    fund_weekly_return = fund_weekly_return.reset_index()
    fund_weekly_return['year'] = fund_weekly_return['calendar'].apply(lambda x: x[0])
    fund_weekly_return['week'] = fund_weekly_return['calendar'].apply(lambda x: x[1])
    fund_weekly_return['end_date'] = pd.to_datetime(fund_weekly_return['end_date'])
    fund_weekly_return['weekly_return'] = np.exp(fund_weekly_return['weekly_return']) - 1
    fund_weekly_return = fund_weekly_return[weekly_columns]
    return fund_weekly_return


#%%
# mutual_fund_monthly_ret
def get_funds_monthly_returns(df):
    monthly_columns = ['secucode', 'end_date', 'year', 'month', 'monthly_return']
    return_list = ['complex_log_return']
    return_monthly_list = ['monthly_return']
    fund_monthly_nv = df.copy()
    fund_monthly_nv['year'], fund_monthly_nv['month'] = \
        fund_monthly_nv['end_date'].apply(lambda x: x.year), \
        fund_monthly_nv['end_date'].apply(lambda x: x.month)
    fund_monthly_return = fund_monthly_nv.groupby(['secucode', 'year', 'month']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_monthly_return = fund_monthly_return.reset_index()
    fund_monthly_day = fund_monthly_nv.groupby('secucode').resample('M', on='end_date')[
        ['end_date', 'year', 'month']].last()
    fund_monthly_day = fund_monthly_day.drop('end_date', axis=1).reset_index()
    fund_monthly_return = fund_monthly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_monthly_list + ['real'])))
    fund_monthly_return = fund_monthly_day.merge(fund_monthly_return, on=['secucode', 'year', 'month'], how='left')
    fund_monthly_return.loc[fund_monthly_return['real'].isna(), 'real'] = fund_monthly_return['end_date']
    fund_monthly_return = fund_monthly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_monthly_return['year'] = fund_monthly_return['end_date'].apply(lambda x: x.year)
    fund_monthly_return['month'] = fund_monthly_return['end_date'].apply(lambda x: x.month)
    fund_monthly_return['end_date'] = pd.to_datetime(fund_monthly_return['end_date'])
    fund_monthly_return['monthly_return'] = np.exp(fund_monthly_return['monthly_return']) - 1
    fund_monthly_return = fund_monthly_return[monthly_columns]
    return fund_monthly_return


def get_funds_quarterly_returns(df):
    quarterly_columns = ['secucode', 'end_date', 'year', 'quarter', 'quarterly_return']
    return_list = ['complex_log_return']
    return_quarterly_list = ['quarterly_return']
    fund_quarterly_nv = df.copy()
    fund_quarterly_nv['year'], fund_quarterly_nv['quarter'] = \
        fund_quarterly_nv['end_date'].apply(lambda x: x.year), \
        fund_quarterly_nv['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return = fund_quarterly_nv.groupby(['secucode', 'year', 'quarter']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_quarterly_return = fund_quarterly_return.reset_index()
    fund_quarterly_day = fund_quarterly_nv.groupby('secucode').resample('Q', on='end_date')[
        ['end_date', 'year', 'quarter']].last()
    fund_quarterly_day = fund_quarterly_day.drop('end_date', axis=1).reset_index()
    fund_quarterly_return = fund_quarterly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_quarterly_list + ['real'])))
    fund_quarterly_return = fund_quarterly_day.merge(fund_quarterly_return,
                                                     on=['secucode', 'year', 'quarter'], how='left')
    fund_quarterly_return.loc[fund_quarterly_return['real'].isna(), 'real'] = fund_quarterly_return['end_date']
    fund_quarterly_return = fund_quarterly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_quarterly_return['year'] = fund_quarterly_return['end_date'].apply(lambda x: x.year)
    fund_quarterly_return['quarter'] = fund_quarterly_return['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return['end_date'] = pd.to_datetime(fund_quarterly_return['end_date'])
    fund_quarterly_return['quarterly_return'] = np.exp(fund_quarterly_return['quarterly_return']) - 1
    fund_quarterly_return = fund_quarterly_return[quarterly_columns]
    return fund_quarterly_return


def get_funds_yearly_returns(df):
    yearly_columns = ['secucode', 'end_date', 'year', 'yearly_return']
    return_list = ['complex_log_return']
    return_yearly_list = ['yearly_return']
    fund_yearly_nv = df.copy()
    fund_yearly_nv['year'] = fund_yearly_nv['end_date'].apply(lambda x: x.year)
    fund_yearly_return = fund_yearly_nv.groupby(['secucode', 'year']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_yearly_return = fund_yearly_return.reset_index()
    fund_yearly_day = fund_yearly_nv.groupby('secucode').resample('Y', on='end_date')[
        ['end_date', 'year']].last()
    fund_yearly_day = fund_yearly_day.drop('end_date', axis=1).reset_index()
    fund_yearly_return = fund_yearly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_yearly_list + ['real'])))
    fund_yearly_return = fund_yearly_day.merge(fund_yearly_return, on=['secucode', 'year'], how='left')
    fund_yearly_return.loc[fund_yearly_return['real'].isna(), 'real'] = fund_yearly_return['end_date']
    fund_yearly_return = fund_yearly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_yearly_return['year'] = fund_yearly_return['end_date'].apply(lambda x: x.year)
    fund_yearly_return['end_date'] = pd.to_datetime(fund_yearly_return['end_date'])
    fund_yearly_return['yearly_return'] = np.exp(fund_yearly_return['yearly_return']) - 1
    fund_yearly_return = fund_yearly_return[yearly_columns]
    return fund_yearly_return


######################################################################################################################
# 计算周、月收益率所需

# def get_nv_date(innercodes, nv_type):
#
#     query = """
#     SELECT InnerCode, max(TradingDay) as ComplexMaxEndDate,
#            min(TradingDay) as ComplexMinEndDate
#     FROM JYDB.MF_FundNetValueRe
#     WHERE InnerCode in ({innercodes})
#     """.format(innercodes=','.join(str(i) for i in innercodes))
#
#     nv_EndDate = pd.read_sql(query, DbUtil.get_conn())
#     return nv_EndDate
#
#
# def get_nv_dates(InnerCodes):
#     total_date = get_nv_date(InnerCodes, 'Complex')
#     # cumnv_date = get_nv_date(InnerCodes, 'Cum')
#     logger.info('get_nv_dates')
#     # total_date = complex_date.merge(cumnv_date, on='innercode', how='left')
#     total_date = total_date.set_index('innercode')
#     total_maxend_date = total_date[['ComplexMaxend_date', 'CumMaxend_date']].max(axis=1)
#     total_minend_date = total_date[['ComplexMinend_date', 'CumMinend_date']].min(axis=1)
#     total_maxend_date = total_maxend_date.rename('NV_Maxend_date').reset_index()
#     total_minend_date = total_minend_date.rename('NV_Minend_date').reset_index()
#     total_end_date = total_maxend_date.merge(total_minend_date, on='innercode', how='outer')
#     return total_end_date
#
#
# def get_funds_update(InnerCodes):
#     nv_end_date = get_nv_dates(InnerCodes)
#     InnerCodes_filter = {}
#     for ret_type in ['weekly', 'monthly']:
#         ret_date = get_ret_max_date(InnerCodes, '_' + ret_type)
#         nv_ret_end_date = nv_end_date.merge(ret_date, on='innercode', how='left')
#         # 第一次出现净值数据
#         InnerCodes1 = nv_ret_end_date[nv_ret_end_date['ret_end_date'].isna()]
#         if ret_type == 'weekly':
#             InnerCodes1['NV_MinLast'] = InnerCodes1['NV_Minend_date'].apply(
#                 lambda date: date + pd.Timedelta(days=7 - date.isocalendar()[2]))
#         else:
#             InnerCodes1['NV_MinLast'] = InnerCodes1['NV_Minend_date'].apply(lambda d: d + pd.offsets.MonthEnd())
#         InnerCodes1 = InnerCodes1[InnerCodes1['NV_Maxend_date'] >= InnerCodes1['NV_MinLast']]
#         InnerCodes1 = InnerCodes1['innercode'].to_list()
#         # 已有收益率数据
#         InnerCodes2 = nv_ret_end_date[~nv_ret_end_date['ret_end_date'].isna()]
#         if ret_type == 'weekly':
#             InnerCodes2['retLast'] = InnerCodes2['ret_end_date'].apply(
#                 lambda date: date + pd.Timedelta(days=7 - date.isocalendar()[2]))
#         else:
#             InnerCodes2['retLast'] = InnerCodes2['ret_end_date'].apply(lambda d: d + pd.offsets.MonthEnd())
#         InnerCodes2 = InnerCodes2[InnerCodes2['NV_Maxend_date'] >= InnerCodes2['retLast']]
#         InnerCodes2 = InnerCodes2['innercode'].to_list()
#         InnerCodes_filter[ret_type] = InnerCodes1 + InnerCodes2
#     return InnerCodes_filter


#####################################################################################################################
#%%

def fill_na_return_by_unitnv(x):
    x.loc[x['unitnv_log_return'].isnull(), 'unitnv_log_return'] = np.log(x['unitnv'] / x['unitnv'].shift(1))
    # x.loc[x['accuunitnv_log_return'].isnull(), 'accuunitnv_log_return'] = np.log(x['accuunitnv'] / x['accuunitnv'].shift(1))
    x['growth_rate_factor'] = x['growth_rate_factor'].fillna(1)
    x.loc[x['complex_log_return'].isnull(), 'complex_log_return'] = np.log(
        x['unitnv']*x['growth_rate_factor']*(x['growth_rate_factor'].shift(1))/x['complexnv'].shift(1)
    )
    x = x.drop('growth_rate_factor', axis=1)
    return x


def get_fund_new_return(ret_origin, tradingdays):
    columns = ret_origin.columns
    ret_origin = tradingdays.merge(ret_origin, on='end_date', how='left').sort_values('end_date').reset_index(drop=True)
    ret_origin.loc[ret_origin['secucode'].isna(), 'count'] = 1
    loc_row = (ret_origin['secucode'].shift(1).isna()) & (~ret_origin['secucode'].isna())
    ret_origin.loc[loc_row, 'unitnv_log_return'] = np.nan
    ret_origin.loc[loc_row, 'complex_log_return'] = np.nan
    ret_origin = ret_origin[ret_origin['count'].isna()][columns]
    return ret_origin


def update_fund_complex_return(hist_innercodes, secucode, fund_type):
    if fund_type not in ['货币市场基金', '短期理财债券基金']:
        max_updatetime = get_max_updatetime(secucode, table_name='mf_return')
    else:
        max_updatetime = get_max_updatetime(secucode, table_name='mf_mfreturn')
    if max_updatetime.empty:
        df = get_complex_nvs_by_fund(hist_innercodes)
        if df.empty:
            return None
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
            df = df[df['end_date'].isin(days['end_date'])]
        if df.empty:
            return None
        df = df.sort_values('end_date').reset_index(drop=True)
        # max_jsid = df['jsid'].max()
        df = get_funds_complexnv_returns(df)
        df = fill_na_return_by_unitnv(df)
        df['secucode'] = secucode
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            DbHandleUtil.save('mf_return', df, 'zhijunfund')
        else:
            df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
            DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund')
        # df2 = pd.DataFrame({'secucode': [secucode], 'max_jsid': [max_jsid]})
        # DbHandleUtil.save('mf_return_jsid', df2, 'zhijunfund')
    else:
        max_updatetime = max_updatetime['update_time'].iloc[0]
        last_date = get_last_complexnv_date(hist_innercodes, max_updatetime)
        df = get_complex_nvs_by_date(hist_innercodes, max_updatetime)
        # df, last_date = get_complex_nvs_by_date2(hist_innercodes, max_jsid)
        if df.empty:
            return None
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
            df = df[df['end_date'].isin(days['end_date'])]
        if df.empty:
            return None
        # new_jsid = df['jsid'].max()
        df = df.sort_values('end_date').reset_index(drop=True)
        df = get_funds_complexnv_returns(df)
        df = fill_na_return_by_unitnv(df)
        # df2 = pd.DataFrame({'secucode': [secucode], 'max_jsid': [new_jsid]})
        # DbHandleUtil.save('mf_return_jsid', df2, 'zhijunfund')
        if not last_date.empty:
            last_date = last_date['end_date'].iloc[0]
            df = df[df['end_date'] != last_date]
            df['secucode'] = secucode
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                DbHandleUtil.save('mf_return', df, 'zhijunfund',
                                  ext_sql="""delete from mf_return
                                             where secucode = '%s'
                                             and end_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
            else:
                df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
                DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund',
                                  ext_sql="""delete from mf_mfreturn
                                             where secucode = '%s'
                                             and end_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
        else:
            df['secucode'] = secucode
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                DbHandleUtil.save('mf_return', df, 'zhijunfund',
                                  ext_sql="""delete from mf_return
                                             where secucode = '%s'
                                             """ % (secucode), del_data=True)
            else:
                df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
                DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund',
                                  ext_sql="""delete from mf_mfreturn
                                             where secucode = '%s'
                                             """ % (secucode), del_data=True)


def calculate_fund_complex_return(request_id, type, secucodes=None):
    if secucodes:
        funds = get_fund_innercodes(secucodes)
        codes = funds['SecuCode'].tolist()
        if len(codes) > 0:
            fund_types = get_funds_types(codes)
            funds = pd.merge(funds, fund_types, on='SecuCode', how='left')
            funds = funds.dropna(subset=['SecuCode'])
            if len(funds) == 0:
                return {'if_success': 'no update'}
        else:
            return {'if_success': 'no update'}
    else:
        # funds = get_non_monetary_funds()
        funds = get_funds_with_type()
        hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    logger.info('number of funds to update: %s' % (len(funds)))
    funds = funds.dropna()
    funds = funds.reset_index(level=0, drop=True)
    secucodes = funds['SecuCode'].tolist()
    innercodes = funds['InnerCode'].tolist()
    fund_types = funds['third_class_type'].tolist()
    for i in np.arange(len(funds)):
        secucode = secucodes[i]
        logger.info(secucode)
        innercode = innercodes[i]
        fund_type = fund_types[i]
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            if secucodes:
                hist_innercodes = get_all_hist_innercodes(innercode)
                hist_innercodes = hist_innercodes['innercode'].tolist()
            else:
                hist_innercodes = get_hist_innercodes(hist_converts, innercode)
        else:
            hist_innercodes = [innercode]
        if len(hist_innercodes) == 0:
            continue
        result = update_fund_complex_return(hist_innercodes, secucode, fund_type)

    return {'if_success': 'success'}


def calculate_fund_accuunit_return(request_id, type, secucodes=None):
    if secucodes:
        funds = get_non_monetary_funds_by_codes(secucodes)
    else:
        funds = get_non_monetary_funds()
    if funds.empty:
        return {'if_success': 'no update'}
    funds = funds.dropna()
    logger.info('number of funds to update: %s' % (len(funds)))
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        hist_innercodes = get_hist_innercodes(hist_converts, innercode)
        if len(hist_innercodes) == 0:
            continue
        max_updatetime = get_max_updatetime(secucode, table_name='mf_accuunit_return')
        if max_updatetime.empty:
            df = get_accuunit_nvs_by_fund(hist_innercodes)
            if df.empty:
                continue
            days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
            df = df[df['end_date'].isin(days['end_date'])]
            if df.empty:
                continue
            df = df.sort_values('end_date').reset_index(drop=True)
            df = get_funds_accuunitnv_returns(df)
            df.loc[df['accuunitnv_log_return'].isnull(), 'accuunitnv_log_return'] = \
                np.log(df['accuunitnv'] / df['accuunitnv'].shift(1))
            df['secucode'] = secucode
            df = df[['innercode', 'secucode', 'end_date', 'accuunitnv', 'accuunitnv_log_return']]
            DbHandleUtil.save('mf_accuunit_return', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_accuunitnv_date(hist_innercodes, max_updatetime)
            df = get_accuunit_nvs_by_date(hist_innercodes, max_updatetime)
            if df.empty:
                continue
            days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
            df = df[df['end_date'].isin(days['end_date'])]
            if df.empty:
                continue
            df = df.sort_values('end_date').reset_index(drop=True)
            df = get_funds_accuunitnv_returns(df)
            df.loc[df['accuunitnv_log_return'].isnull(), 'accuunitnv_log_return'] = \
                np.log(df['accuunitnv'] / df['accuunitnv'].shift(1))
            if not last_date.empty:
                last_date = last_date['end_date'].iloc[0]
                df = df[df['end_date'] != last_date]
                df['secucode'] = secucode
                df = df[['innercode', 'secucode', 'end_date', 'accuunitnv', 'accuunitnv_log_return']]
                DbHandleUtil.save('mf_accuunit_return', df, 'zhijunfund',
                                  ext_sql="""delete from mf_accuunit_return 
                                             where secucode = '%s' 
                                             and end_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
            else:
                df['secucode'] = secucode
                df = df[['innercode', 'secucode', 'end_date', 'accuunitnv', 'accuunitnv_log_return']]
                DbHandleUtil.save('mf_accuunit_return', df, 'zhijunfund',
                                  ext_sql="""delete from mf_accuunit_return 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=True)

    return {'if_success': 'success'}


def calculate_fund_complex_return_orig(request_id, type):
    funds = get_non_monetary_funds()
    start_date, end_date = '1990-01-01', pd.datetime.today().strftime('%Y-%m-%d')
    tradingdays = get_period_tradingdays(start_date, end_date, if_hk=0)
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        max_updatetime = get_max_updatetime(secucode, table_name='mf_return_orig')
        if max_updatetime.empty:
            df = get_fund_ret_by_fund(secucode)
            if df.empty:
                continue
            df = get_fund_new_return(df, tradingdays)
            DbHandleUtil.save('mf_return_orig', df)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_date(secucode, max_updatetime)
            df = get_fund_ret_by_date(secucode, max_updatetime)
            if df.empty:
                continue
            if not last_date.empty:
                df = get_fund_new_return(df, tradingdays)
                last_date = last_date['end_date'].iloc[0]
                df = df[df['end_date'] != last_date]
                DbHandleUtil.save('mf_return_orig', df, 'zhijunfund',
                                  ext_sql="""delete from mf_return_orig 
                                             where secucode = '%s' 
                                             and end_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
            else:
                df = get_fund_new_return(df, tradingdays)
                DbHandleUtil.save('mf_return_orig', df, 'zhijunfund',
                                  ext_sql="""delete from mf_return_orig 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}


def get_period_return_max_updatetime(secucode):
    max_updatetime1, date1 = get_max_ret_updatetime(secucode, table_name='mf_weekly_ret')
    # mf_weekly_ret中该基金最大的update_time和对应的end_date
    max_updatetime2, date2 = get_max_ret_updatetime(secucode, table_name='mf_monthly_ret')
    max_updatetime3, date3 = get_max_ret_updatetime(secucode, table_name='mf_quarterly_ret')
    max_updatetime4, date4 = get_max_ret_updatetime(secucode, table_name='mf_yearly_ret')

    max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
    if None in max_updatetimes:
        max_updatetime = None
    else:
        max_updatetime = min(max_updatetimes)

    return max_updatetime, date1, date2, date3, date4


def get_start_date(min_date):
    min_date = min_date['end_date'].iloc[0]
    calendar = dt.date(min_date.year, min_date.month, min_date.day).isocalendar()
    week_start = pd.to_datetime(dt.datetime.strptime(f'{calendar[0]}-{calendar[1]}-1', "%G-%V-%u").date())
    month_start = pd.to_datetime(dt.datetime(min_date.year, min_date.month, 1, 0, 0))
    quarter_start = pd.to_datetime(dt.datetime(min_date.year, min_date.quarter, 1, 0, 0))
    year_start = pd.to_datetime(dt.datetime(min_date.year, 1, 1, 0, 0))
    start_date = min(week_start, month_start, quarter_start, year_start)
    return start_date, week_start, month_start, quarter_start, year_start


def calculate_funds_period_return_old(request_id, type, secucodes=None):

    # funds = get_non_monetary_funds()
    if secucodes:
        funds = get_funds_with_type_by_codes(secucodes)
    else:
        funds = get_funds_with_type()
    if funds.empty:
        return {'if_success': 'no update'}
    logger.info('number of funds to update period return: %s' % (len(funds)))
    for i in np.arange(len(funds)):
        secucode = funds['SecuCode'].iloc[i]
        fund_type = funds['third_class_type'].iloc[i]
        logger.info(secucode)
        max_updatetime1, date1 = get_max_ret_updatetime(secucode, table_name='mf_weekly_ret')
        # mf_weekly_ret中该基金最大的update_time和对应的end_date
        max_updatetime2, date2 = get_max_ret_updatetime(secucode, table_name='mf_monthly_ret')
        max_updatetime3, date3 = get_max_ret_updatetime(secucode, table_name='mf_quarterly_ret')
        max_updatetime4, date4 = get_max_ret_updatetime(secucode, table_name='mf_yearly_ret')
        max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
        if None in max_updatetimes:
            max_updatetime = None
        else:
            max_updatetime = min(max_updatetimes)

        if max_updatetime is None:
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                df = get_fund_ret_by_fund(secucode)
            else:
                df = get_mfund_ret_by_fund(secucode)
            if df.empty:
                continue
            week_start = date1
            month_start = date2
            quarter_start = date3
            year_start = date4
        else:
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                min_date = get_min_date_by_updatetime(secucode, max_updatetime)
            else:
                min_date = get_monetary_min_date_by_updatetime(secucode, max_updatetime)
            if min_date.empty:
                continue
            start_date, week_start, month_start, quarter_start, year_start = get_start_date(min_date)
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                df = get_fund_ret(secucode, start_date)
            else:
                df = get_mfund_ret(secucode, start_date)
            if df.empty:
                continue

        weekly_return = get_funds_weekly_returns(df)
        if week_start is not None:
            weekly_return = weekly_return[weekly_return['end_date'] > week_start]
            DbHandleUtil.save('mf_weekly_ret', weekly_return, 'zhijunfund',
                              ext_sql="""delete from mf_weekly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, week_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_weekly_ret', weekly_return, 'zhijunfund')

        monthly_return = get_funds_monthly_returns(df)
        if month_start is not None:
            monthly_return = monthly_return[monthly_return['end_date'] > month_start]
            DbHandleUtil.save('mf_monthly_ret', monthly_return, 'zhijunfund',
                              ext_sql="""delete from mf_monthly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, month_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_monthly_ret', monthly_return, 'zhijunfund')

        quarterly_return = get_funds_quarterly_returns(df)
        if quarter_start is not None:
            quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
            DbHandleUtil.save('mf_quarterly_ret', quarterly_return, 'zhijunfund',
                              ext_sql="""delete from mf_quarterly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, quarter_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_quarterly_ret', quarterly_return, 'zhijunfund')

        yearly_return = get_funds_yearly_returns(df)
        if year_start is not None:
            yearly_return = yearly_return[yearly_return['end_date'] > year_start]
            DbHandleUtil.save('mf_yearly_ret', yearly_return, 'zhijunfund',
                              ext_sql="""delete from mf_yearly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, year_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_yearly_ret', yearly_return, 'zhijunfund')

    return {'if_success': 'success'}

def calculate_funds_period_return(request_id, type, secucodes=None):
    today = dt.datetime.today()
    edate = str(today)[:10]
    tradingDay_1 = get_last_tradingday(edate)
    tradingDay_2 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 2)
    tradingDay_3 = QT_TradingDayNew.get_pre_tradingday(tradingDay_1, 3)

    # funds = get_non_monetary_funds()
    if secucodes:
        funds = get_funds_with_type_by_codes(secucodes)
    else:
        funds = get_funds_with_type()
    if funds.empty:
        return {'if_success': 'no update'}
    logger.info('number of funds to update period return: %s' % (len(funds)))
    for i in np.arange(len(funds)):
        secucode = funds['SecuCode'].iloc[i]
        fund_type = funds['third_class_type'].iloc[i]
        first_class_code = funds['first_class_code'].iloc[i]
        logger.info(secucode)
        max_updatetime1, date1 = get_max_ret_updatetime(secucode, table_name='mf_weekly_ret')
        # mf_weekly_ret中该基金最大的update_time和对应的end_date
        max_updatetime2, date2 = get_max_ret_updatetime(secucode, table_name='mf_monthly_ret')
        max_updatetime3, date3 = get_max_ret_updatetime(secucode, table_name='mf_quarterly_ret')
        max_updatetime4, date4 = get_max_ret_updatetime(secucode, table_name='mf_yearly_ret')
        max_updatetimes = [max_updatetime1, max_updatetime2, max_updatetime3, max_updatetime4]
        max_end_dates = [date1, date2, date3, date4]
        if None in max_updatetimes:
            max_updatetime = None
        else:
            max_updatetime = min(max_updatetimes)
            max_end_date = min(max_end_dates)

        if max_updatetime is None:
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                df = get_fund_ret_by_fund(secucode)
            else:
                df = get_mfund_ret_by_fund(secucode)
            if df.empty:
                continue
            week_start = date1
            month_start = date2
            quarter_start = date3
            year_start = date4
        else:
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                #min_date = get_min_date_by_updatetime(secucode, max_updatetime)
                min_date = get_min_date_by_end_date(secucode, max_end_date)
            else:
                #min_date = get_monetary_min_date_by_updatetime(secucode, max_updatetime)
                min_date = get_monetary_min_date_by_end_date(secucode, max_end_date)
            if min_date.empty:
                continue
            start_date, week_start, month_start, quarter_start, year_start = get_start_date(min_date)
            if fund_type not in ['货币市场基金', '短期理财债券基金']:
                df = get_fund_ret(secucode, start_date)
            else:
                df = get_mfund_ret(secucode, start_date)
            if df.empty:
                continue

        if first_class_code == 15:
            # FOF基金如果T-3当天有数据，则截取开始日期到tradingDay_3，否则跳过
            if len(df[df["end_date"] == tradingDay_3]) == 0:
                continue
            else:
                df = df[df["end_date"] <= tradingDay_3]
        elif first_class_code == 14:
            # QDII基金如果T-2当天有数据，则截取开始日期到tradingDay_2，否则跳过
            if len(df[df["end_date"] == tradingDay_2]) == 0:
                continue
            else:
                df = df[df["end_date"] <= tradingDay_2]
        else:
            # 其他类型计算T - 1个交易日的数据
            if len(df[df["end_date"] == tradingDay_1]) == 0:
                continue
            else:
                df = df[df["end_date"] <= tradingDay_1]



        weekly_return = get_funds_weekly_returns(df)
        if week_start is not None:
            weekly_return = weekly_return[weekly_return['end_date'] >= week_start]
            DbHandleUtil.save('mf_weekly_ret', weekly_return, 'zhijunfund',
                              ext_sql="""delete from mf_weekly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, week_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_weekly_ret', weekly_return, 'zhijunfund')

        monthly_return = get_funds_monthly_returns(df)
        if month_start is not None:
            monthly_return = monthly_return[monthly_return['end_date'] > month_start]
            DbHandleUtil.save('mf_monthly_ret', monthly_return, 'zhijunfund',
                              ext_sql="""delete from mf_monthly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, month_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_monthly_ret', monthly_return, 'zhijunfund')

        quarterly_return = get_funds_quarterly_returns(df)
        if quarter_start is not None:
            quarterly_return = quarterly_return[quarterly_return['end_date'] > quarter_start]
            DbHandleUtil.save('mf_quarterly_ret', quarterly_return, 'zhijunfund',
                              ext_sql="""delete from mf_quarterly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, quarter_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_quarterly_ret', quarterly_return, 'zhijunfund')

        yearly_return = get_funds_yearly_returns(df)
        if year_start is not None:
            yearly_return = yearly_return[yearly_return['end_date'] > year_start]
            DbHandleUtil.save('mf_yearly_ret', yearly_return, 'zhijunfund',
                              ext_sql="""delete from mf_yearly_ret 
                                        where secucode = '%s' 
                                        and end_date >= '%s'""" % (secucode, year_start),
                                        del_data=True)
        else:
            DbHandleUtil.save('mf_yearly_ret', yearly_return, 'zhijunfund')

    return {'if_success': 'success'}

def get_complex_log_return(funds_nv):
    funds_nv['complex_log_return'] = funds_nv.groupby('innercode')['complexnv'].apply(lambda x: np.log(x / x.shift(1)))
    return funds_nv


def calculate_monthly_ret_ranking(init=False, dateDF=pd.DataFrame()):

    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    innercodes = hist_converts['innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    secucodes = get_fund_secucodes(innercodes)
    secucodes = secucodes.rename(columns={'InnerCode': 'innercode', 'SecuCode': 'secucode'})
    hist_converts = hist_converts.merge(secucodes[['innercode', 'secucode']], on='innercode', how='left')
    hist_converts['change_year'] = hist_converts['start_date'].dt.year
    hist_converts['change_month'] = hist_converts['start_date'].dt.month
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    # fund_types = get_fund_first_type()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    # fund_types = fund_types.rename(columns={'first_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_monthly_ret_ranking')

    if dateDF.empty:
        if len(table_num) == 0 or init:
            months = get_year_and_month()
        else:
            months = get_latest_year_and_month()
        year_list = months['year'].tolist()
        month_list = months['month'].tolist()
    else:
        months = dateDF
        year_list = months['year'].tolist()
        month_list = months['month'].tolist()

    for i in np.arange(len(months)):
        year = year_list[i]
        month = month_list[i]
        month_end = pd.to_datetime(dt.datetime(year, month, calendar.monthrange(year, month)[1]))
        monthly_ret = get_fund_monthly_ret(year, month)
        monthly_ret = monthly_ret.dropna()
        monthly_ret = monthly_ret[~monthly_ret['secucode'].isin(hist_secucodes)]
        if monthly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= month_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        monthly_ret = pd.merge(monthly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        monthly_ret = pd.merge(monthly_ret, hist_converts[['secucode', 'change_year', 'change_month']], on='secucode', how='left')
        # monthly_ret = pd.merge(monthly_ret, fund_types, on='secucode', how='left')
        monthly_ret_non_rank = monthly_ret[(monthly_ret['year'] == monthly_ret['change_year'])
                                       & (monthly_ret['month'] == monthly_ret['change_month'])]
        non_rank_codes = monthly_ret_non_rank['secucode'].tolist()
        monthly_ret_rank = monthly_ret[~monthly_ret['secucode'].isin(non_rank_codes)]
        monthly_ret_non_rank = monthly_ret_non_rank[['secucode', 'year', 'month', 'fund_type']]

        monthly_ret_rank['rank_num'] = monthly_ret_rank.groupby('fund_type')['monthly_return'].rank(
                                method='min', ascending=False)
        all_num = monthly_ret_rank.groupby('fund_type')['monthly_return'].\
            apply(lambda x: len(x)).reset_index()
        all_num = all_num.rename(columns={'monthly_return': 'rank_all_num'})
        monthly_ret_rank = pd.merge(monthly_ret_rank, all_num, on='fund_type', how='left')
        monthly_ret_rank = monthly_ret_rank[['secucode', 'year', 'month', 'rank_num', 'rank_all_num', 'fund_type']]
        monthly_ret_rank = monthly_ret_rank.dropna(subset=['fund_type'])
        monthly_ret_rank = monthly_ret_rank.append(monthly_ret_non_rank)

        DbHandleUtil.save('mf_monthly_ret_ranking', monthly_ret_rank, 'zhijunfund',
                          ext_sql="""delete from mf_monthly_ret_ranking 
                                             where year = %s 
                                             and month = %s
                                             """ % (year, month), del_data=False)

    return {'if_success': 'success'}


def calculate_quarterly_ret_ranking(init=False, dateDF=pd.DataFrame()):
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    innercodes = hist_converts['innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    secucodes = get_fund_secucodes(innercodes)
    secucodes = secucodes.rename(columns={'InnerCode': 'innercode', 'SecuCode': 'secucode'})
    hist_converts = hist_converts.merge(secucodes[['innercode', 'secucode']], on='innercode', how='left')
    hist_converts['change_year'] = hist_converts['start_date'].dt.year
    hist_converts['change_quarter'] = hist_converts['start_date'].dt.quarter
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    # fund_types = fund_types.rename(columns={'first_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_quarterly_ret_ranking')

    if dateDF.empty:
        if len(table_num) == 0 or init:
            quarters = get_year_and_quarter()
        else:
            quarters = get_latest_year_and_quarter()
        year_list = quarters['year'].tolist()
        quarter_list = quarters['quarter'].tolist()
    else:
        quarters = dateDF
        year_list = quarters['year'].tolist()
        quarter_list = quarters['quarter'].tolist()

    for i in np.arange(len(quarters)):
        year = year_list[i]
        quarter = quarter_list[i]
        if quarter == 1:
            quarter_end = dt.datetime(year, 3, 31).strftime('%Y-%m-%d')
        elif quarter == 2:
            quarter_end = dt.datetime(year, 6, 30).strftime('%Y-%m-%d')
        elif quarter == 3:
            quarter_end = dt.datetime(year, 9, 30).strftime('%Y-%m-%d')
        else:
            quarter_end = dt.datetime(year, 12, 31).strftime('%Y-%m-%d')
        quarterly_ret = get_fund_quarterly_ret(year, quarter)
        quarterly_ret = quarterly_ret.dropna()
        quarterly_ret = quarterly_ret[~quarterly_ret['secucode'].isin(hist_secucodes)]
        if quarterly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= quarter_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        quarterly_ret = pd.merge(quarterly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        # quarterly_ret = pd.merge(quarterly_ret, fund_types, on='secucode', how='left')
        quarterly_ret = pd.merge(quarterly_ret, hist_converts[['secucode', 'change_year', 'change_quarter']], on='secucode',
                               how='left')

        quarterly_ret_non_rank = quarterly_ret[(quarterly_ret['year'] == quarterly_ret['change_year'])
                                           & (quarterly_ret['quarter'] == quarterly_ret['change_quarter'])]
        non_rank_codes = quarterly_ret_non_rank['secucode'].tolist()
        quarterly_ret_rank = quarterly_ret[~quarterly_ret['secucode'].isin(non_rank_codes)]
        quarterly_ret_non_rank = quarterly_ret_non_rank[['secucode', 'year', 'quarter', 'fund_type']]
        quarterly_ret_rank['rank_num'] = quarterly_ret_rank.groupby('fund_type')['quarterly_return'].rank(
                                method='min', ascending=False)
        all_num = quarterly_ret_rank.groupby('fund_type')['quarterly_return'].\
            apply(lambda x: len(x)).reset_index()
        all_num = all_num.rename(columns={'quarterly_return': 'rank_all_num'})
        quarterly_ret_rank = pd.merge(quarterly_ret_rank, all_num, on='fund_type', how='left')
        quarterly_ret_rank = quarterly_ret_rank[['secucode', 'year', 'quarter', 'rank_num', 'rank_all_num', 'fund_type']]
        quarterly_ret_rank = quarterly_ret_rank.dropna(subset=['fund_type'])
        quarterly_ret_rank = quarterly_ret_rank.append(quarterly_ret_non_rank)
        DbHandleUtil.save('mf_quarterly_ret_ranking', quarterly_ret_rank, 'zhijunfund',
                          ext_sql="""delete from mf_quarterly_ret_ranking 
                                     where year = %s 
                                     and quarter = %s
                                     """ % (year, quarter), del_data=False)

    return {'if_success': 'success'}


def calculate_yearly_ret_ranking(init=False, dateDF=pd.DataFrame()):
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    innercodes = hist_converts['innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    secucodes = get_fund_secucodes(innercodes)
    secucodes = secucodes.rename(columns={'InnerCode': 'innercode', 'SecuCode': 'secucode'})
    hist_converts = hist_converts.merge(secucodes[['innercode', 'secucode']], on='innercode', how='left')
    hist_converts['change_year'] = hist_converts['start_date'].dt.year
    # hist_converts['change_quarter'] = hist_converts['start_date'].dt.quarter
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    # fund_types = fund_types.rename(columns={'first_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_yearly_ret_ranking')

    if dateDF.empty:
        if len(table_num) == 0 or init:
            years = get_year()
        else:
            years = get_latest_year()
        year_list = years['year'].tolist()
    else:
        years = dateDF
        year_list = years['year'].tolist()

    for i in np.arange(len(years)):
        year = year_list[i]
        year_end = dt.datetime(year, 12, 31)
        yearly_ret = get_fund_yearly_ret(year)
        yearly_ret = yearly_ret.dropna()
        yearly_ret = yearly_ret[~yearly_ret['secucode'].isin(hist_secucodes)]
        if yearly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= year_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        yearly_ret = pd.merge(yearly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        # yearly_ret = pd.merge(yearly_ret, fund_types, on='secucode', how='left')
        yearly_ret = pd.merge(yearly_ret, hist_converts[['secucode', 'change_year']],
                              on='secucode', how='left')

        yearly_ret_non_rank = yearly_ret[yearly_ret['year'] == yearly_ret['change_year']]
        non_rank_codes = yearly_ret_non_rank['secucode'].tolist()
        yearly_ret_rank = yearly_ret[~yearly_ret['secucode'].isin(non_rank_codes)]
        yearly_ret_non_rank = yearly_ret_non_rank[['secucode', 'year', 'fund_type']]
        yearly_ret_rank['rank_num'] = yearly_ret_rank.groupby('fund_type')['yearly_return'].rank(
                                method='min', ascending=False)
        all_num = yearly_ret_rank.groupby('fund_type')['yearly_return'].\
            apply(lambda x: len(x)).reset_index()
        all_num = all_num.rename(columns={'yearly_return': 'rank_all_num'})
        yearly_ret_rank = pd.merge(yearly_ret_rank, all_num, on='fund_type', how='left')
        yearly_ret_rank = yearly_ret_rank[['secucode', 'year', 'rank_num', 'rank_all_num', 'fund_type']]
        yearly_ret_rank = yearly_ret_rank.dropna(subset=['fund_type'])
        yearly_ret_rank = yearly_ret_rank.append(yearly_ret_non_rank)
        DbHandleUtil.save('mf_yearly_ret_ranking', yearly_ret_rank, 'zhijunfund',
                          ext_sql="""delete from mf_yearly_ret_ranking 
                                     where year = %s 
                                     """ % (year), del_data=False)

    return {'if_success': 'success'}


def calculate_period_return_ranking(request_id, type, init=False):
    monthly_ret_ranking = calculate_monthly_ret_ranking(init)
    quarterly_ret_ranking = calculate_quarterly_ret_ranking(init)
    yearly_ret_ranking = calculate_yearly_ret_ranking(init)
    return {'if_success': 'success'}

def calculate_period_return_mean_and_ranking_weekend(request_id, type, init=False):

    today = dt.datetime.now()

    month_start = pd.to_datetime(dt.datetime(today.year, today.month, 1, 0, 0))
    last_day = calendar.monthrange(today.year, today.month)[1]
    month_end = pd.to_datetime(dt.datetime(today.year, today.month, last_day, 0, 0))

    # 获取重跑数据的日期
    start = month_start
    while start <= month_end:
        if start.weekday() + 1 == 6:
            tradingDateList = get_trading_days(month_start, start)
            if len(tradingDateList["TradingDay"]) >= 5:
                computeDate = start
                break
        start += relativedelta(days=1)

    year = computeDate.year
    month = computeDate.month
    quarter = computeDate.quarter
    day = computeDate.day

    if day == today.day and month == today.month and year == today.year:
        logger.info("现在重跑：" + str(today))
        # 获取上个月的年，月，季
        last_month = today.replace(month=today.month - 1)
        last_month = pd.to_datetime(last_month)
        last_month_year = last_month.year
        last_month_month = last_month.month
        last_month_quarter = last_month.quarter
        dateDict = {'year': [last_month_year], 'month': [last_month_month], 'quarter': [last_month_quarter]}
        dateDF = pd.DataFrame(dateDict)

        #重算月度收益均值和排名
        calculate_monthly_ret_ranking(init, dateDF)
        calculate_monthly_ret_mean(init, dateDF)

        if last_month_quarter != quarter:
            # 重算季度收益均值和排名
            calculate_quarterly_ret_ranking(init, dateDF)
            calculate_quarterly_ret_mean(init, dateDF)
        if last_month_year != year:
            # 重算年度收益均值和排名
            calculate_yearly_ret_ranking(init, dateDF)
            calculate_yearly_ret_mean(init, dateDF)
        return {'if_success': 'success'}
    else:
        logger.info("没到计算日期")


def calculate_all_periods_interval_return(lastday, fund_ret, periods, this_year_first_day, week_first_day, start_date):
    res = list()
    for p in periods:
        # print(p)
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = start_date + relativedelta(days=1)
        else:
            s_time = lastday - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'complex_log_return']]
        if len(fund) >= 1:
            day_11 = fund.end_date.tolist()[-1]
        else:
            day_11 = np.nan
        # if p in ['week', 1, 'all']:
        #     p1 = 0  # 如果时间区间是近1周或者近1月，只要有1个数据点就计算
        # elif p == 'thisyear':
        #     p1 = int((dt.datetime.today() - this_year_first_day).days / 31)
        #     # 如果时间区间是今年以来，需满足数据点的个数大于今年以来足月份数中80%的交易日
        # else:
        #     p1 = p
        # ret = list()
        if start_date < s_time and len(fund) >= 1:
            interval_return_ = calculate_interval_return(fund['complex_log_return'])
            df = pd.DataFrame({'end_date': [day_11], 'interval_return_' + str(p): [interval_return_]})
            res.append(df)
        else:
            df = pd.DataFrame({'end_date': [day_11], 'interval_return_' + str(p): [np.nan]})
            res.append(df)
    result = reduce(lambda left, right: pd.merge(left, right, on=['end_date'], how='outer'), res)
    # result = pd.DataFrame(res)
    # result.columns = ['end_date', 'interval_return', 'period']
    return result


def calculate_no_convert_funds_return(funds_no_convert, end_dates):
    # today = dt.datetime.today()
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    # edate = str(today)[:10]
    result = list()
    for end_date in end_dates:
        logger.info('end date: %s' % end_date)
        this_year_first_day = find_first_day(str(end_date)[:10])
        week_first_day = find_week_first_day(end_date)
        out = list()
        secucodes = funds_no_convert[funds_no_convert['end_date'] == end_date]['secucode'].tolist()
        if len(secucodes) == 0:
            continue
        fund_end_nv = get_fund_end_netvalue(secucodes)
        mfund_end_nv = get_mfund_end_netvalue(secucodes)
        for p in periods:
            logger.info('period: %s' % p)
            if p == 'thisyear':
                s_time = this_year_first_day
            elif p == 'week':
                s_time = week_first_day + relativedelta(days=1)
            elif p == 'all':
                s_time = pd.to_datetime('1990-01-01')
            else:
                s_time = end_date - relativedelta(months=p) + relativedelta(days=1)
            # if p not in ['week', 1, 'all']:
            if p != 'all':
                sub_secucodes = funds_no_convert[(funds_no_convert['end_date'] == end_date)
                                             & (funds_no_convert['start_date'] < s_time)]['secucode'].tolist()
            else:
                sub_secucodes = secucodes
            if len(sub_secucodes) == 0:
                fund_before_begin_nv = pd.DataFrame()
                mfund_before_begin_nv = pd.DataFrame()
            else:
                if p != 'all':
                    fund_before_begin_nv = get_fund_before_begin_netvalue(sub_secucodes, s_time)
                    mfund_before_begin_nv = get_mfund_before_begin_netvalue(sub_secucodes, s_time)
                else:
                    fund_before_begin_nv = get_fund_begin_netvalue(sub_secucodes, s_time)
                    mfund_before_begin_nv = get_mfund_begin_netvalue(sub_secucodes, s_time)
            # code_list = fund_before_begin_nv.append(mfund_before_begin_nv)['secucode'].tolist()
            # else:
            #     code_list = secucodes
            # if len(code_list) > 0:
            #     fund_begin_nv = get_fund_begin_netvalue(code_list, s_time)
            #     mfund_begin_nv = get_mfund_begin_netvalue(code_list, s_time)
            # else:
            #     fund_begin_nv = pd.DataFrame()
            #     mfund_begin_nv = pd.DataFrame()
            fund_nvs = fund_before_begin_nv.append(fund_end_nv)
            fund_nvs = fund_nvs.append(mfund_before_begin_nv)
            fund_nvs = fund_nvs.append(mfund_end_nv)
            fund_nvs = fund_nvs.sort_values(by=['secucode', 'end_date'])
            fund_nvs = fund_nvs.drop_duplicates(subset=['secucode', 'end_date'], keep='first')
            fund_nvs['interval_return_'+str(p)] = fund_nvs.groupby('secucode')['complexnv'].apply(lambda x: x/x.shift(1) - 1)
            fund_nvs = fund_nvs.dropna()
            fund_nvs = fund_nvs.drop('complexnv', axis=1)
            out.append(fund_nvs)
        interval_returns = reduce(lambda left, right: pd.merge(left, right,
                                            on=['secucode', 'end_date'], how='outer'), out)
        result.append(interval_returns)
    result = pd.concat(result, ignore_index=True, sort=False)
    return result


def calculate_convert_funds_return(funds_convert, end_dates):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    # edate = str(today)[:10]
    result = list()
    for end_date in end_dates:
        this_year_first_day = find_first_day(str(end_date)[:10])

    # week_first_day = find_week_first_day(end_date)
        out = list()
        funds = funds_convert[funds_convert['end_date'] == end_date]
        if funds.empty:
            continue
        fund_secucodes = funds['secucode'].tolist()
        first_class_types = funds['fund_type'].tolist()
        start_dates = funds['start_date'].tolist()
        for i in np.arange(len(funds)):
            secucode = fund_secucodes[i]
            start_date = start_dates[i]
            logger.info(secucode)
            first_class_type = first_class_types[i]
            if first_class_type not in ['货币市场基金', '短期理财债券基金']:
                fund_ret = get_fund_ret_by_fund(secucode)  # 获取基金在起始日期和截止日期之间的日收益率
            else:
                fund_ret = get_mfund_ret_by_fund(secucode)
            if len(fund_ret) <= 1:
                continue
            lastday = fund_ret.end_date.tolist()[-1]
            # if (end_date - lastday).days >= 15:
            #     continue
            this_week_first_day = find_week_first_day(lastday)
            interval_returns = calculate_all_periods_interval_return(lastday, fund_ret, periods,
                                                this_year_first_day, this_week_first_day, start_date)
            interval_returns['secucode'] = secucode

            out.append(interval_returns)
        logger.info(out)
        if out == []:
            return pd.DataFrame()
        out = pd.concat(out, ignore_index=True, sort=False)
        result.append(out)
    result = pd.concat(result, ignore_index=True, sort=False)
    return result


def calculate_fund_interval_return(request_id, type, secucodes=None):
    if secucodes:
        funds = get_funds_to_update_interval_return_by_codes(secucodes)
    else:
        funds = get_funds_to_update_interval_return()
    logger.info('number of funds to update: %s' % len(funds))
    if len(funds) == 0:
        return {'no update'}
    end_dates = sorted(pd.to_datetime(funds['end_date'].unique().tolist()))
    sdate, edate = '1990-01-01', pd.datetime.today().strftime('%Y-%m-%d')
    # tradingdays = get_trading_days(sdate, edate)
    fund_codes = funds['secucode'].tolist()
    hist_converts = get_all_hist_convert()
    convert_innercodes = hist_converts['innercode'].tolist()
    fund_innercodes = get_fund_innercodes(fund_codes)
    fund_types = get_funds_types(fund_codes)
    fund_innercodes = fund_innercodes.rename(columns={'SecuCode': 'secucode', 'InnerCode': 'innercode'})
    funds = funds.rename(columns={'SecuCode': 'secucode'})
    fund_types = fund_types.rename(columns={'SecuCode': 'secucode', 'third_class_type': 'fund_type'})
    funds = pd.merge(funds, fund_innercodes, on='secucode', how='left')
    fund_all = pd.merge(funds, fund_types, on='secucode', how='left')

    funds_no_convert = fund_all[~fund_all['innercode'].isin(convert_innercodes)]
    funds_convert = fund_all[fund_all['innercode'].isin(convert_innercodes)]

    codes_no_convert = funds_no_convert['secucode'].tolist()
    if len(codes_no_convert) > 0:
        interval_returns_no_convert = calculate_no_convert_funds_return(funds_no_convert, end_dates)
    else:
        interval_returns_no_convert = pd.DataFrame()
    if len(funds_convert) > 0:
        interval_returns_convert = calculate_convert_funds_return(funds_convert, end_dates)
    else:
        interval_returns_convert = pd.DataFrame()
    interval_returns = interval_returns_no_convert.append(interval_returns_convert)
    if len(interval_returns) > 0:
        interval_returns = pd.merge(interval_returns, fund_types[['secucode', 'fund_type']],
                                    on='secucode', how='left')
        # interval_returns = interval_returns.rename(columns={'first_class_type': 'fund_type'})
        DbHandleUtil.save('mf_interval_return_latest', interval_returns, 'zhijunfund')
    return {'if_success': 'success'}


def update_fund_hist_complex_return(hist_innercodes, secucode, fund_type):
    df = get_complex_nvs_by_fund(hist_innercodes)
    if df.empty:
        return None
    if fund_type not in ['货币市场基金', '短期理财债券基金']:
        days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
        df = df[df['end_date'].isin(days['end_date'])]
    if df.empty:
        return None
    df = df.sort_values('end_date').reset_index(drop=True)
    df = get_funds_complexnv_returns(df)
    df = fill_na_return_by_unitnv(df)
    df['secucode'] = secucode
    if fund_type not in ['货币市场基金', '短期理财债券基金']:
        DbHandleUtil.save('mf_return', df, 'zhijunfund',
                          ext_sql="""delete from mf_return
                                     where secucode = '%s'
                                     """ % (secucode), del_data=True)
    else:
        df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
        DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund',
                          ext_sql="""delete from mf_mfreturn
                          where secucode = '%s'
                          """ % (secucode), del_data=True)


def update_fund_hist_accuunit_return(hist_innercodes, secucode):
    df = get_accuunit_nvs_by_fund(hist_innercodes)
    if df.empty:
        return None
    days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
    df = df[df['end_date'].isin(days['end_date'])]
    if df.empty:
        return None
    df = df.sort_values('end_date').reset_index(drop=True)
    df = get_funds_accuunitnv_returns(df)
    df.loc[df['accuunitnv_log_return'].isnull(), 'accuunitnv_log_return'] = \
        np.log(df['accuunitnv'] / df['accuunitnv'].shift(1))
    df['secucode'] = secucode
    df = df[['innercode', 'secucode', 'end_date', 'accuunitnv', 'accuunitnv_log_return']]
    DbHandleUtil.save('mf_accuunit_return', df, 'zhijunfund',
                          ext_sql="""delete from mf_accuunit_return
                          where secucode = '%s'
                          """ % (secucode), del_data=True)


def update_fund_hist_complex_return_orig(tradingdays, secucode):
    df = get_fund_ret_by_fund(secucode)
    if df.empty:
        return None
    df = get_fund_new_return(df, tradingdays)
    DbHandleUtil.save('mf_return_orig', df)


def update_fund_period_return(secucode, fund_type):
    logger.info(secucode)
    if fund_type not in ['货币市场基金', '短期理财债券基金']:
        df = get_fund_ret_by_fund(secucode)
    else:
        df = get_mfund_ret_by_fund(secucode)
    if df.empty:
        return None
    weekly_return = get_funds_weekly_returns(df)
    DbHandleUtil.save('mf_weekly_ret', weekly_return, 'zhijunfund', ext_sql="""
    delete from mf_weekly_ret where secucode = '%s'""", del_data=True)

    monthly_return = get_funds_monthly_returns(df)
    DbHandleUtil.save('mf_monthly_ret', monthly_return, 'zhijunfund', ext_sql="""
    delete from mf_monthly_ret where secucode = '%s'""", del_data=True)

    quarterly_return = get_funds_quarterly_returns(df)
    DbHandleUtil.save('mf_quarterly_ret', quarterly_return, 'zhijunfund', ext_sql="""
    delete from mf_quarterly_ret where secucode = '%s'""", del_data=True)

    yearly_return = get_funds_yearly_returns(df)
    DbHandleUtil.save('mf_yearly_ret', yearly_return, 'zhijunfund', ext_sql="""
    delete from mf_yearly_ret where secucode = '%s'""", del_data=True)


def update_fund_interval_return(secucodes):
    query = """
        select max(end_date) end_date, secucode
        from mf_return
        where secucode in %s
        group by secucode 
        """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
            select max(end_date) end_date, secucode
            from mf_mfreturn
            where secucode in %s
            group by secucode 
            """ % (str(tuple(secucodes)).replace(',)', ')'))
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = data.append(data1)
    if funds.empty:
        return None
    sdate, edate = '1990-01-01', pd.datetime.today().strftime('%Y-%m-%d')
    tradingdays = get_trading_days(sdate, edate)
    end_dates = sorted(pd.to_datetime(funds['end_date'].unique().tolist()))
    fund_codes = funds['secucode'].tolist()
    hist_converts = get_all_hist_convert()
    convert_innercodes = hist_converts['innercode'].tolist()
    fund_innercodes = get_fund_innercodes(fund_codes)
    fund_types = get_funds_types(fund_codes)
    fund_innercodes = fund_innercodes.rename(columns={'SecuCode': 'secucode', 'InnerCode': 'innercode'})
    funds = funds.rename(columns={'SecuCode': 'secucode'})
    fund_types = fund_types.rename(columns={'SecuCode': 'secucode', 'third_class_type': 'fund_type'})
    funds = pd.merge(funds, fund_innercodes, on='secucode', how='left')
    fund_all = pd.merge(funds, fund_types, on='secucode', how='left')

    funds_no_convert = fund_all[~fund_all['innercode'].isin(convert_innercodes)]
    funds_convert = fund_all[fund_all['innercode'].isin(convert_innercodes)]

    codes_no_convert = funds_no_convert['secucode'].tolist()
    if len(codes_no_convert) > 0:
        interval_returns_no_convert = calculate_no_convert_funds_return(funds_no_convert, end_dates)
    else:
        interval_returns_no_convert = pd.DataFrame()
    if len(funds_convert) > 0:
        interval_returns_convert = calculate_convert_funds_return(funds_convert, end_dates)
    else:
        interval_returns_convert = pd.DataFrame()
    interval_returns = interval_returns_no_convert.append(interval_returns_convert)
    if len(interval_returns) > 0:
        interval_returns = pd.merge(interval_returns, fund_types[['secucode', 'fund_type']],
                                    on='secucode', how='left')
        # interval_returns = interval_returns.rename(columns={'first_class_type': 'fund_type'})
        # logger.info(interval_returns.head(10))
        DbHandleUtil.save('mf_interval_return_latest', interval_returns, 'zhijunfund')
    return {'if_success': 'success'}


def update_specific_funds_return(request_id, type, secucodes=None):
    if secucodes:
        funds = get_fund_innercodes(secucodes)
        codes = funds['SecuCode'].tolist()
        if len(codes) > 0:
            fund_types = get_funds_types(codes)
            funds = pd.merge(funds, fund_types, on='SecuCode', how='left')
        else:
            return {'if_success': 'no update'}
    else:
        funds = get_funds_with_type()
        hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    secucodes = funds['SecuCode'].tolist()
    innercodes = funds['InnerCode'].tolist()
    fund_types = funds['third_class_type'].tolist()
    start_date, end_date = '1990-01-01', pd.datetime.today().strftime('%Y-%m-%d')
    tradingdays = get_period_tradingdays(start_date, end_date, if_hk=0)
    for i in np.arange(len(funds)):
        secucode = secucodes[i]
        logger.info(secucode)
        innercode = innercodes[i]
        fund_type = fund_types[i]
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            if secucodes:
                hist_innercodes = get_all_hist_innercodes(innercode)
                hist_innercodes = hist_innercodes['innercode'].tolist()
            else:
                hist_innercodes = get_hist_innercodes(hist_converts, innercode)
        else:
            hist_innercodes = [innercode]
        update_fund_hist_complex_return(hist_innercodes, secucode, fund_type)

        # if fund_type not in ['货币市场基金', '短期理财债券基金']:
        #     update_fund_hist_accuunit_return(hist_innercodes, secucode)
        #     update_fund_hist_complex_return_orig(tradingdays, secucode)
        update_fund_period_return(secucode, fund_type)
    update_fund_interval_return(secucodes)


def calculate_hist_monetary_fund_complex_return():
    funds = get_funds_with_type()
    funds = funds[funds['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
    funds = funds.reset_index(level=0, drop=True)
    secucodes = funds['SecuCode'].tolist()
    innercodes = funds['InnerCode'].tolist()
    for i in np.arange(len(funds)):
        secucode = secucodes[i]
        logger.info('number of fund: %s' % (i))
        logger.info(secucode)
        innercode = innercodes[i]
        hist_innercodes = [innercode]
        df = get_complex_nvs_by_fund(hist_innercodes)
        if not df.empty:
            df = get_funds_complexnv_returns(df)
            df = df.sort_values('end_date').reset_index(drop=True)
            df = fill_na_return_by_unitnv(df)
            df['secucode'] = secucode
            df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
            DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund',
                              ext_sql="""delete from mf_mfreturn
                                         where secucode = '%s'
                                        """ % (secucode), del_data=False)

    return {'if_success': 'success'}


def calculate_hist_fund_complex_return():
    funds = get_funds_with_type()
    hist_converts = get_all_hist_convert()
    funds = funds.dropna()
    funds = funds.reset_index(level=0, drop=True)
    secucodes = funds['SecuCode'].tolist()
    innercodes = funds['InnerCode'].tolist()
    fund_types = funds['third_class_type'].tolist()
    for i in np.arange(len(funds)):
        secucode = secucodes[i]
        logger.info(secucode)
        innercode = innercodes[i]
        fund_type = fund_types[i]
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            if secucodes:
                hist_innercodes = get_all_hist_innercodes(innercode)
                hist_innercodes = hist_innercodes['innercode'].tolist()
            else:
                hist_innercodes = get_hist_innercodes(hist_converts, innercode)
        else:
            hist_innercodes = [innercode]
        if len(hist_innercodes) == 0:
            continue
        df = get_complex_nvs_by_fund(hist_innercodes)
        if df.empty:
            continue
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            days = get_period_tradingdays(df['end_date'].min(), df['end_date'].max(), if_hk=0)
            df = df[df['end_date'].isin(days['end_date'])]
        if df.empty:
            continue
        df = df.sort_values('end_date').reset_index(drop=True)
        df = get_funds_complexnv_returns(df)
        df = fill_na_return_by_unitnv(df)
        df['secucode'] = secucode
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            DbHandleUtil.save('mf_return', df, 'zhijunfund', ext_sql="""delete from mf_return
                            where secucode = '%s'
                            """ % (secucode), del_data=False)
        else:
            df = df[['innercode', 'secucode', 'end_date', 'complexnv', 'complex_log_return']]
            DbHandleUtil.save('mf_mfreturn', df, 'zhijunfund', ext_sql="""delete from mf_mfreturn
                                         where secucode = '%s'
                                        """ % (secucode), del_data=False)
        # result = update_fund_complex_return(hist_innercodes, secucode, fund_type)
    return {'if_success': 'success'}


def calculate_monthly_ret_mean(init, dateDF=pd.DataFrame()):
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_monthly_ret_mean')
    if dateDF.empty:
        if len(table_num) == 0 or init:
            months = get_year_and_month()
        else:
            months = get_latest_year_and_month()
        year_list = months['year'].tolist()
        month_list = months['month'].tolist()
    else:
        months = dateDF
        year_list = months['year'].tolist()
        month_list = months['month'].tolist()

    for i in np.arange(len(months)):
        year = year_list[i]
        month = month_list[i]
        month_end = pd.to_datetime(dt.datetime(year, month, calendar.monthrange(year, month)[1]))
        monthly_ret = get_fund_monthly_ret(year, month)
        monthly_ret = monthly_ret.dropna()
        monthly_ret = monthly_ret[~monthly_ret['secucode'].isin(hist_secucodes)]
        if monthly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= month_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        monthly_ret = pd.merge(monthly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        monthly_ret_mean = monthly_ret.groupby('fund_type')['monthly_return'].mean().reset_index()
        monthly_ret_mean['year'] = year
        monthly_ret_mean['month'] = month
        monthly_ret_mean = monthly_ret_mean.rename(columns={'monthly_return': 'mean_return'})
        DbHandleUtil.save('mf_monthly_ret_mean', monthly_ret_mean, 'zhijunfund',
                          ext_sql="""delete from mf_monthly_ret_mean 
                                             where year = %s 
                                             and month = %s
                                             """ % (year, month), del_data=False)

    return {'if_success': 'success'}


def calculate_quarterly_ret_mean(init=False, dateDF=pd.DataFrame()):
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_quarterly_ret_mean')

    if dateDF.empty:
        if len(table_num) == 0 or init:
            quarters = get_year_and_quarter()
        else:
            quarters = get_latest_year_and_quarter()
        year_list = quarters['year'].tolist()
        quarter_list = quarters['quarter'].tolist()
    else:
        quarters = dateDF
        year_list = quarters['year'].tolist()
        quarter_list = quarters['quarter'].tolist()

    for i in np.arange(len(quarters)):
        year = year_list[i]
        quarter = quarter_list[i]
        if quarter == 1:
            quarter_end = dt.datetime(year, 3, 31).strftime('%Y-%m-%d')
        elif quarter == 2:
            quarter_end = dt.datetime(year, 6, 30).strftime('%Y-%m-%d')
        elif quarter == 3:
            quarter_end = dt.datetime(year, 9, 30).strftime('%Y-%m-%d')
        else:
            quarter_end = dt.datetime(year, 12, 31).strftime('%Y-%m-%d')
        quarterly_ret = get_fund_quarterly_ret(year, quarter)
        quarterly_ret = quarterly_ret.dropna()
        quarterly_ret = quarterly_ret[~quarterly_ret['secucode'].isin(hist_secucodes)]
        if quarterly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= quarter_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        quarterly_ret = pd.merge(quarterly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        quarterly_ret_mean = quarterly_ret.groupby('fund_type')['quarterly_return'].mean().reset_index()
        quarterly_ret_mean['year'] = year
        quarterly_ret_mean['quarter'] = quarter
        quarterly_ret_mean = quarterly_ret_mean.rename(columns={'quarterly_return': 'mean_return'})
        DbHandleUtil.save('mf_quarterly_ret_mean', quarterly_ret_mean, 'zhijunfund',
                          ext_sql="""delete from mf_quarterly_ret_mean 
                                             where year = %s 
                                             and quarter = %s
                                             """ % (year, quarter), del_data=False)

    return {'if_success': 'success'}


def calculate_yearly_ret_mean(init, dateDF=pd.DataFrame()):
    hist_converts = get_all_hist_convert()  # 获取所有历史上的转型基金
    hist_innercodes = hist_converts['last_innercode'].tolist()
    hist_secucodes = get_fund_secucodes(hist_innercodes)
    hist_secucodes = hist_secucodes['SecuCode'].tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types[['secucode', 'start_date', 'third_class_type']]
    fund_types = fund_types.rename(columns={'third_class_type': 'fund_type'})
    table_num = if_table_empty(table_name='mf_yearly_ret_mean')

    if dateDF.empty:
        if len(table_num) == 0 or init:
            years = get_year()
        else:
            years = get_latest_year()
        year_list = years['year'].tolist()
    else:
        years = dateDF
        year_list = years['year'].tolist()

    for i in np.arange(len(years)):
        year = year_list[i]
        year_end = dt.datetime(year, 12, 31)
        yearly_ret = get_fund_yearly_ret(year)
        yearly_ret = yearly_ret.dropna()
        yearly_ret = yearly_ret[~yearly_ret['secucode'].isin(hist_secucodes)]
        if yearly_ret.empty:
            continue
        fund_types_temp = fund_types[fund_types['start_date'] <= year_end]
        fund_types_temp = fund_types_temp.sort_values(by=['secucode', 'start_date'])
        fund_types_temp = fund_types_temp.drop_duplicates(subset='secucode', keep='last')
        yearly_ret = pd.merge(yearly_ret, fund_types_temp[['secucode', 'fund_type']], on='secucode', how='left')
        yearly_ret_mean = yearly_ret.groupby('fund_type')['yearly_return'].mean().reset_index()
        yearly_ret_mean['year'] = year
        yearly_ret_mean = yearly_ret_mean.rename(columns={'yearly_return': 'mean_return'})
        DbHandleUtil.save('mf_yearly_ret_mean', yearly_ret_mean, 'zhijunfund',
                          ext_sql="""delete from mf_yearly_ret_mean 
                                             where year = %s 
                                             """ % (year), del_data=False)

    return {'if_success': 'success'}


def calculate_period_return_mean(request_id, type, init=False):
    monthly_ret_mean = calculate_monthly_ret_mean(init)
    quarterly_ret_mean = calculate_quarterly_ret_mean(init)
    yearly_ret_mean = calculate_yearly_ret_mean(init)
    return {'if_success': 'success'}

def calculate_hist_period_return_mean():
    calculate_period_return_mean('request_id', 'type', init=True)

def calculate_hist_period_return_ranking():
    calculate_period_return_ranking('request_id', 'type', init=True)

if __name__ == '__main__':
    request_id = 111
    type = 222
    secucodes = ['000751']
    # df = calculate_fund_interval_return(request_id, type, secucodes=['000751'])
    #calculate_funds_period_return("request_id", "type", secucodes=['016080'])
    # dateDict = {'year': [2023], 'month': [10], 'quarter': [2]}
    # dateDF = pd.DataFrame(dateDict)
    # calculate_monthly_ret_ranking(False,dateDF)
    # calculate_quarterly_ret_ranking(False,dateDF)
    # calculate_yearly_ret_ranking(False,dateDF)
    # monthly_ret_mean = calculate_monthly_ret_mean(False)
    # quarterly_ret_mean = calculate_quarterly_ret_mean(False)
    # yearly_ret_mean = calculate_yearly_ret_mean(False)

    #calculate_period_return_mean_and_ranking_weekend(request_id, type)
    print('开始ranking')
    calculate_period_return_ranking(request_id, type, init=True)
    print('开始mean')
    calculate_period_return_mean(request_id, type, init=True)
    print('V')
