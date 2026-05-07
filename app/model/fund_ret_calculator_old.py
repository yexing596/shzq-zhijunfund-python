#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Sep 25 10:54:59 2019

@author: yunongwu
"""

import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from app.repository.fund_change_new import get_all_hist_convert
from app.repository.fund_information import get_main_code

#%%
# 全市场基金获取，非货币市场基金基金和短期理财债券基金基金
#######################################################################################################################
def get_funds():
    query = """
    SELECT FI.InnerCode, FI.SecuCode
    FROM fund_information FI
    RIGHT JOIN fund_type FT
    ON FI.InnerCode = FT.InnerCode
    WHERE FT.third_class_type not in ('货币市场基金', '短期理财债券基金')
    """
    funds = pd.read_sql(query, DbUtil.get_conn())
    return funds


def get_period_tradingdays(start_date, end_date, if_hk=1):
    if if_hk:
        SecuMarket = [83, 72]
    else:
        SecuMarket = [83]
    query = """
    SELECT distinct TradingDate as EndDate
    FROM QT_TradingDayNew
    WHERE IfTradingDay = 1
    AND SecuMarket in ({SecuMarket})
    AND TradingDate >= '{start_date}'
    AND TradingDate <= '{end_date}'
    order by TradingDate asc
    """.format(SecuMarket=','.join(str(m) for m in SecuMarket),
               start_date=start_date, end_date=end_date)
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return tradingdays


#%%
# 获取单位净值，累计单位净值，复权单位净值数据
def get_funds_total_nv(InnerCodes):
    query1 = """
    SELECT InnerCode, TradingDay, UnitNV, GrowthRateFactor, UnitNVRestored as ComplexNV
    FROM MF_FundNetValueRe
    WHERE InnerCode in ({InnerCodes})
    """.format(InnerCodes=','.join(str(i) for i in InnerCodes))
    funds_nv = pd.read_sql(query1, DbUtil.get_conn('jydb'))

    query2 = """
    SELECT InnerCode, EndDate as TradingDay,
           UnitNV, AccumulatedUnitNV as AccuUnitNV
    FROM MF_NetValue
    WHERE InnerCode in ({InnerCodes})
    """.format(InnerCodes=','.join(str(i) for i in InnerCodes))
    funds_anv = pd.read_sql(query2, DbUtil.get_conn('jydb'))
    if (len(funds_nv) == 0) & (len(funds_anv) == 0):
        return pd.DataFrame(columns=['InnerCode', 'TradingDay', 'UnitNV', 'GrowthRateFactor', 'ComplexNV', 'AccuUnitNV'])
    funds_nv = funds_nv.merge(funds_anv, on=['InnerCode', 'TradingDay', 'UnitNV'], how='outer')
    funds_nv = funds_nv.groupby('InnerCode').apply(
        lambda fund_nv: fund_nv.sort_values(by='TradingDay', ascending=True))
    funds_nv = funds_nv.reset_index(drop=True)
    funds_nv.loc[funds_nv['ComplexNV'].isna(), 'ComplexNV'] = funds_nv['UnitNV']
    funds_nv.loc[funds_nv['AccuUnitNV'].isna(), 'AccuUnitNV'] = funds_nv['UnitNV']
    
    return funds_nv


#%%
# mutual_fund_ret
def get_funds_original_returns(funds_nv):
    return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    nv_list = ['UnitNV', 'AccuUnitNV', 'ComplexNV']
    funds_nv[return_list] = funds_nv.groupby('InnerCode')[nv_list].apply(lambda x: np.log(x / x.shift(1)))
    return funds_nv


#%%
# mutual_fund_weekly_ret
def get_funds_weekly_returns(fund_original_nv):
    return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    return_weekly_list = ['unitnv_weekly_return', 'accuunitnv_weekly_return', 'complex_weekly_return']
    fund_weekly_nv = fund_original_nv.copy()
    fund_weekly_nv['calendar'] = fund_weekly_nv['TradingDay'].apply(lambda x: x.to_pydatetime().isocalendar()[:2])
    fund_weekly_return = fund_weekly_nv.groupby(['InnerCode', 'calendar']).agg(
        dict(zip(return_list + ['TradingDay'], ['sum'] * 3 + ['last'])))
    fund_weekly_return = fund_weekly_return.rename(columns=dict(zip(return_list, return_weekly_list)))
    fund_weekly_return = fund_weekly_return.reset_index()
    fund_weekly_return['year'] = fund_weekly_return['calendar'].apply(lambda x: x[0])
    fund_weekly_return['week'] = fund_weekly_return['calendar'].apply(lambda x: x[1])
    fund_weekly_return = fund_weekly_return.merge(
        fund_original_nv[['InnerCode', 'TradingDay', 'UnitNV', 'AccuUnitNV', 'ComplexNV']],
        on=['InnerCode', 'TradingDay'], how='left')
    return fund_weekly_return


#%%
# mutual_fund_monthly_ret
def get_funds_monthly_returns(fund_original_nv):
    return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    return_monthly_list = ['unitnv_monthly_return', 'accuunitnv_monthly_return', 'complex_monthly_return']
    fund_monthly_nv = fund_original_nv.copy()
    fund_monthly_nv['year'], fund_monthly_nv['month'] = \
        fund_monthly_nv['TradingDay'].apply(lambda x: x.year), \
        fund_monthly_nv['TradingDay'].apply(lambda x: x.month)
    fund_monthly_return = fund_monthly_nv.groupby(['InnerCode', 'year', 'month']).agg(
        dict(zip(return_list + ['TradingDay'], ['sum'] * 3 + ['last'])))
    fund_monthly_return = fund_monthly_return.reset_index()
    fund_monthly_day = fund_monthly_nv.groupby('InnerCode').resample('M', on='TradingDay')[
        ['TradingDay', 'year', 'month']].last()
    fund_monthly_day = fund_monthly_day.drop('TradingDay', axis=1).reset_index()
    fund_monthly_return = fund_monthly_return.rename(columns=dict(zip(return_list + ['TradingDay'],
                                                                      return_monthly_list + ['real'])))
    fund_monthly_return = fund_monthly_day.merge(fund_monthly_return, on=['InnerCode', 'year', 'month'], how='left')
    fund_monthly_return.loc[fund_monthly_return['real'].isna(), 'real'] = fund_monthly_return['TradingDay']
    fund_monthly_return = fund_monthly_return.drop('TradingDay', axis=1).rename(columns={'real': 'TradingDay'})
    fund_monthly_return = fund_monthly_return.merge(
        fund_original_nv[['InnerCode', 'TradingDay', 'UnitNV', 'AccuUnitNV', 'ComplexNV']],
        on=['InnerCode', 'TradingDay'], how='left')
    return fund_monthly_return


######################################################################################################################
def get_funds_new_nv():
    query = """
    select calculate_start.InnerCode, FNV.TradingDay, FNV.UnitNV,
           FNV.UnitNVRestored as ComplexNV, MNV.AccumulatedUnitNV as AccuUnitNV
    from JYDB.MF_FundNetValueRe FNV join JYDB.MF_NetValue MNV join (
    select InnerCode, max(EndDate) as maxEndDate from zhijunfund.mutual_fund_ret
    group by InnerCode) calculate_start
    on calculate_start.InnerCode = FNV.InnerCode and FNV.InnerCode = MNV.InnerCode
    and FNV.TradingDay = MNV.EndDate and FNV.TradingDay >= calculate_start.maxEndDate
    """
    funds_nv = pd.read_sql(query, DbUtil.get_conn())
    return funds_nv


######################################################################################################################
# 计算周、月收益率所需
def get_nv_date(InnerCodes, nv_type):
    if nv_type == 'Complex':
        nv_table = 'MF_FundNetValueRe'
        date_type = 'TradingDay'
    else:
        nv_table = 'MF_NetValue'
        date_type = 'EndDate'
    query = """
    SELECT InnerCode, max({date_type}) as {nv_type}MaxEndDate,
           min({date_type}) as {nv_type}MinEndDate
    FROM JYDB.{nv_table}
    WHERE InnerCode in ({InnerCodes})
    GROUP BY InnerCode
    ORDER BY InnerCode asc
    """.format(InnerCodes=','.join(str(i) for i in InnerCodes),
               nv_table=nv_table, nv_type=nv_type, date_type=date_type)
    nv_EndDate = pd.read_sql(query, DbUtil.get_conn())
    return nv_EndDate


def get_nv_dates(InnerCodes):
    complex_date = get_nv_date(InnerCodes, 'Complex')
    cumnv_date = get_nv_date(InnerCodes, 'Cum')
    logger.info('get_nv_dates')
    total_date = complex_date.merge(cumnv_date, on='InnerCode', how='left')
    total_date = total_date.set_index('InnerCode')
    total_maxEndDate = total_date[['ComplexMaxEndDate', 'CumMaxEndDate']].max(axis=1)
    total_minEndDate = total_date[['ComplexMinEndDate', 'CumMinEndDate']].min(axis=1)
    total_maxEndDate = total_maxEndDate.rename('NV_MaxEndDate').reset_index()
    total_minEndDate = total_minEndDate.rename('NV_MinEndDate').reset_index()
    total_EndDate = total_maxEndDate.merge(total_minEndDate, on='InnerCode', how='outer')
    return total_EndDate


def get_ret_max_date(InnerCodes, ret_type):
    """
    获取三张return表的最大日期
    :param InnerCodes:
    :param ret_type:
    :return:
    """
    logger.info('get{ret_type}_ret_max_date'.format(ret_type=ret_type))
    query = """
    SELECT InnerCode, max(EndDate) as ret_EndDate
    FROM mutual_fund{ret_type}_ret
    WHERE InnerCode in ({InnerCodes})
    GROUP BY InnerCode
    ORDER BY InnerCode asc
    """.format(InnerCodes=','.join(str(i) for i in InnerCodes),
               ret_type=ret_type)
    ret_date = pd.read_sql(query, DbUtil.get_conn())
    return ret_date


def get_funds_update(InnerCodes):
    nv_EndDate = get_nv_dates(InnerCodes)
    InnerCodes_filter = {}
    for ret_type in ['weekly', 'monthly']:
        ret_date = get_ret_max_date(InnerCodes, '_' + ret_type)
        nv_ret_EndDate = nv_EndDate.merge(ret_date, on='InnerCode', how='left')
        # 第一次出现净值数据
        InnerCodes1 = nv_ret_EndDate[nv_ret_EndDate['ret_EndDate'].isna()]
        if ret_type == 'weekly':
            InnerCodes1['NV_MinLast'] = InnerCodes1['NV_MinEndDate'].apply(
                lambda date: date + pd.Timedelta(days=7 - date.isocalendar()[2]))
        else:
            InnerCodes1['NV_MinLast'] = InnerCodes1['NV_MinEndDate'].apply(lambda d: d + pd.offsets.MonthEnd())
        InnerCodes1 = InnerCodes1[InnerCodes1['NV_MaxEndDate'] >= InnerCodes1['NV_MinLast']]
        InnerCodes1 = InnerCodes1['InnerCode'].to_list()
        # 已有收益率数据
        InnerCodes2 = nv_ret_EndDate[~nv_ret_EndDate['ret_EndDate'].isna()]
        if ret_type == 'weekly':
            InnerCodes2['retLast'] = InnerCodes2['ret_EndDate'].apply(
                lambda date: date + pd.Timedelta(days=7 - date.isocalendar()[2]))
        else:
            InnerCodes2['retLast'] = InnerCodes2['ret_EndDate'].apply(lambda d: d + pd.offsets.MonthEnd())
        InnerCodes2 = InnerCodes2[InnerCodes2['NV_MaxEndDate'] >= InnerCodes2['retLast']]
        InnerCodes2 = InnerCodes2['InnerCode'].to_list()
        InnerCodes_filter[ret_type] = InnerCodes1 + InnerCodes2
    return InnerCodes_filter


#####################################################################################################################
#%%
def calculate_funds_original_nv_old(request_id, type, sub_length=50):
    funds = get_funds()
    InnerCodes = funds['InnerCode'].unique()
    nv_EndDate = get_nv_dates(InnerCodes)
    ret_date = get_ret_max_date(InnerCodes, '')
    nv_ret_EndDate = nv_EndDate.merge(ret_date, on='InnerCode', how='left')
    # 还没有收益率数据
    InnerCodes1 = nv_ret_EndDate[nv_ret_EndDate['ret_EndDate'].isna()]
    InnerCodes1 = InnerCodes1['InnerCode'].to_list()
    n = len(InnerCodes1)
    k = int(n / sub_length)
    for i in range(k + 1):
        logger.info(i)
        sub_InnerCodes1 = InnerCodes1[sub_length * i: sub_length * (i + 1)] \
            if i < k else InnerCodes1[sub_length * i: n]
        if len(sub_InnerCodes1) == 0:
            break
        sub_funds_nv = get_funds_total_nv(sub_InnerCodes1)
        if sub_funds_nv.empty:
            continue
        sub_funds_original_nv = get_funds_original_returns(sub_funds_nv)
        sub_funds_original_nv = sub_funds_original_nv.rename(columns={'TradingDay': 'EndDate'})
        sub_funds_original_nv = sub_funds_original_nv.merge(funds, on='InnerCode', how='left')
        DbHandleUtil.save('mutual_fund_ret', sub_funds_original_nv)
    # 已有收益率数据
    funds_nv_new = get_funds_new_nv()
    if funds_nv_new.empty:
        return {'success': 'success'}
    funds_original_nv_new = get_funds_original_returns(funds_nv_new)
    funds_original_nv_new = funds_original_nv_new.dropna()
    funds_original_nv_new = funds_original_nv_new.rename(columns={'TradingDay': 'EndDate'})
    funds_original_nv_new = funds_original_nv_new.merge(funds, on='InnerCode', how='left')
    DbHandleUtil.save('mutual_fund_ret', funds_original_nv_new)
    return {'success': 'success'}


def calculate_funds_period_nv(request_id, type, sub_length=50):
    weekly_columns = ['InnerCode', 'unitnv_weekly_return', 'accuunitnv_weekly_return', 'complex_weekly_return',
                      'EndDate', 'year', 'week', 'UnitNV', 'AccuUnitNV', 'ComplexNV', 'SecuCode']
    monthly_columns = ['InnerCode', 'unitnv_monthly_return', 'accuunitnv_monthly_return', 'complex_monthly_return',
                       'EndDate', 'year', 'month', 'UnitNV', 'AccuUnitNV', 'ComplexNV', 'SecuCode']
    funds = get_funds()
    InnerCodes = funds['InnerCode'].unique()
    codes = get_funds_update(InnerCodes)                      # 下面的codes实际上是InnerCodes，实际上是方便书写
    codes_all = np.array(codes['weekly'])[np.isin(codes['weekly'], codes['monthly'])]
    codes_weekly = np.array(codes['weekly'])[~np.isin(codes['weekly'], codes_all)]
    codes_monthly = np.array(codes['weekly'])[~np.isin(codes['weekly'], codes_all)]
    codes['weekly'], codes['monthly'], codes['all'] = list(codes_weekly), list(codes_monthly), list(codes_all)
    for ret_type in ['all', 'weekly', 'monthly']:
        codes_type = codes[ret_type]
        n = len(codes_type)
        k = int(n / sub_length)
        for i in range(k + 1):
            logger.info(i)
            sub_codes = codes_type[sub_length * i: sub_length * (i + 1)] if i < k else codes_type[sub_length * i: n]
            if len(sub_codes) == 0:
                break
            sub_funds_nv = get_funds_total_nv(sub_codes)
            if sub_funds_nv.empty:
                continue
            sub_funds_original_nv = get_funds_original_returns(sub_funds_nv)
            if ret_type in ['all', 'weekly']:
                # weekly
                logger.info('weekly')
                sub_funds_weekly_return = get_funds_weekly_returns(sub_funds_original_nv)
                sub_funds_weekly_return = sub_funds_weekly_return.rename(columns={'TradingDay': 'EndDate'})
                sub_funds_weekly_return = sub_funds_weekly_return.merge(funds, on='InnerCode', how='left')
                sub_funds_weekly_return = sub_funds_weekly_return[weekly_columns]
                DbHandleUtil.save('mutual_fund_weekly_ret', sub_funds_weekly_return)
            if ret_type in ['all', 'monthly']:
                # monthly
                logger.info('monthly')
                sub_funds_monthly_return = get_funds_monthly_returns(sub_funds_original_nv)
                sub_funds_monthly_return = sub_funds_monthly_return.rename(columns={'TradingDay': 'EndDate'})
                sub_funds_monthly_return = sub_funds_monthly_return.merge(funds, on='InnerCode', how='left')
                sub_funds_monthly_return = sub_funds_monthly_return[monthly_columns]
                DbHandleUtil.save('mutual_fund_monthly_ret', sub_funds_monthly_return)
    return {'success': 'success'}


def change_convert_fund_codes(sub_funds_original_nv, hist_converts):
    hist_convert_nv_0 = sub_funds_original_nv[sub_funds_original_nv['InnerCode'].isin(
        hist_converts['LastInnerCode'].tolist())]
    hist_convert_nv = hist_convert_nv_0.copy()
    non_convert_nv = sub_funds_original_nv[~sub_funds_original_nv['InnerCode'].isin(
        hist_converts['LastInnerCode'].tolist())]
    hist_convert_nv = pd.merge(hist_convert_nv, hist_converts[['LastInnerCode', 'SecuCode_new']],
                               left_on='InnerCode', right_on='LastInnerCode', how='left')
    hist_convert_nv = hist_convert_nv.drop(['SecuCode', 'LastInnerCode'], axis=1)
    hist_convert_nv = hist_convert_nv.rename(columns={'SecuCode_new': 'SecuCode'})
    sub_funds_original_nv = non_convert_nv.append(hist_convert_nv)
    sub_funds_original_nv = sub_funds_original_nv.append(hist_convert_nv_0)
    sub_funds_original_nv = sub_funds_original_nv.drop_duplicates(subset=['SecuCode', 'EndDate'], keep='first')
    sub_funds_original_nv = sub_funds_original_nv.sort_values(by=['SecuCode', 'EndDate'])
    return sub_funds_original_nv


def fill_na_return_by_unitnv(x):
    x.loc[x['unitnv_log_return'].isnull(), 'unitnv_log_return'] = np.log(x['UnitNV'] / x['UnitNV'].shift(1))
    x.loc[x['accuunitnv_log_return'].isnull(), 'accuunitnv_log_return'] = np.log(x['AccuUnitNV'] / x['AccuUnitNV'].shift(1))
    x.loc[x['complex_log_return'].isnull(), 'complex_log_return'] = np.log(
        x['UnitNV']*x['GrowthRateFactor']*(x['GrowthRateFactor'].shift(1))/x['ComplexNV'].shift(1)
    )

    return x


def fill_convert_na_return(sub_funds_original_nv, hist_converts):
    hist_convert_nv = sub_funds_original_nv[sub_funds_original_nv['InnerCode'].isin(
        hist_converts['LastInnerCode'].tolist() + hist_converts['InnerCode'].tolist())]
    non_convert_nv = sub_funds_original_nv[~sub_funds_original_nv['InnerCode'].isin(
        hist_converts['LastInnerCode'].tolist() + hist_converts['InnerCode'].tolist())]
    hist_convert_nv = hist_convert_nv.sort_values(by=['SecuCode', 'EndDate']).reset_index(level=0, drop=True)
    hist_convert_nv = hist_convert_nv.groupby('SecuCode').apply(lambda x: fill_na_return_by_unitnv(x))
    sub_funds_original_nv = non_convert_nv.append(hist_convert_nv)
    sub_funds_original_nv = sub_funds_original_nv.sort_values(by=['SecuCode', 'EndDate'])
    return sub_funds_original_nv


def calculate_funds_original_nv(request_id, type, sub_length=50):
    log_returns = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    funds = get_funds()
    InnerCodes = list(funds['InnerCode'].unique())
    n = len(InnerCodes)
    logger.info(n)
    k = int(n / sub_length)
    hist_converts = get_all_hist_convert()   # 获取所有历史上的转型基金
    fund_secucodes = get_main_code()
    hist_converts = pd.merge(hist_converts, fund_secucodes[['InnerCode', 'SecuCode']], on='InnerCode', how='left')
    hist_converts = hist_converts.rename(columns={'SecuCode': 'SecuCode_new'})
#    fund_secucodes = fund_secucodes.rename(columns={'SecuCode': 'SecuCode_new'})
    for i in range(k+1):
        logger.info(i)
        sub_InnerCodes = InnerCodes[sub_length * i: sub_length * (i + 1)] \
            if i < k else InnerCodes[sub_length * i: n]
        # sub_InnerCodes = [54050]
        sub_converts = hist_converts[hist_converts['InnerCode'].isin(sub_InnerCodes)].append(
            hist_converts[hist_converts['LastInnerCode'].isin(sub_InnerCodes)])
        sub_converts = sub_converts['InnerCode'].tolist() + sub_converts['LastInnerCode'].tolist()
        sub_InnerCodes = list(sub_InnerCodes) + sub_converts
        sub_InnerCodes = list(set(sub_InnerCodes).intersection(set(InnerCodes)))

        if len(sub_InnerCodes) == 0:
            break
        sub_funds_nv = get_funds_total_nv(sub_InnerCodes)
        if sub_funds_nv.empty:
            continue
        days = get_period_tradingdays(sub_funds_nv['TradingDay'].min(), sub_funds_nv['TradingDay'].max(), if_hk=0)
        sub_funds_nv_tradingdays = sub_funds_nv[sub_funds_nv['TradingDay'].isin(days['EndDate'])]
        if sub_funds_nv_tradingdays.empty:
            continue
        sub_funds_nv_tradingdays = sub_funds_nv_tradingdays.groupby('InnerCode').apply(
            lambda x: x.sort_values('TradingDay')).reset_index(drop=True)
        sub_funds_original_nv = get_funds_original_returns(sub_funds_nv_tradingdays)
        # sub_funds_original_nv = sub_funds_nv_tradingdays.merge(sub_funds_original_nv[['InnerCode', 'TradingDay'] + log_returns],
        #                                            on=['InnerCode', 'TradingDay'], how='left')
        sub_funds_original_nv = sub_funds_original_nv.rename(columns={'TradingDay': 'EndDate'})
        sub_funds_original_nv = sub_funds_original_nv.merge(fund_secucodes[['InnerCode', 'SecuCode']],
                                                            on='InnerCode', how='left')
        sub_funds_original_nv = change_convert_fund_codes(sub_funds_original_nv, hist_converts)
        sub_funds_original_nv = fill_convert_na_return(sub_funds_original_nv, hist_converts)
        sub_funds_original_nv = sub_funds_original_nv.drop('GrowthRateFactor', axis=1)
        DbHandleUtil.save('mutual_fund_ret', sub_funds_original_nv)
    return {'success': 'success'}


def get_daily_return_new(request_id, type, sub_length=50):
    start_date, end_date = '2010-01-01', pd.datetime.today().strftime('%Y-%m-%d')
    tradingdays = get_period_tradingdays(start_date, end_date, if_hk=0)
    funds = get_funds()
    # InnerCodes = funds['InnerCode'].unique()
    # query = """select InnerCode, first_class_type from fund_type where InnerCode in ({codes})""".format(
    #     codes=','.join(str(code) for code in InnerCodes))
    # first_class_type = pd.read_sql(query, DbUtil.get_conn())
    fund_secucodes = funds['SecuCode'].unique().tolist()
    query = """select SecuCode, first_class_type from zhijunfund.fund_type 
    where SecuCode in %s""" % (str(tuple(fund_secucodes)).replace(',)', ')'))
    first_class_type = pd.read_sql(query, DbUtil.get_conn())
    n = len(fund_secucodes)
    logger.info('start')
    for i in range(0, n, sub_length):
        sub_codes = fund_secucodes[i: min(i + sub_length, n)]
        query = """select InnerCode, SecuCode, EndDate, unitnv, accuunitnv, complexnv, unitnv_log_return,
        accuunitnv_log_return, complex_log_return from zhijunfund.mutual_fund_ret where EndDate >= '%s'
        and EndDate <= '%s' and SecuCode in %s order by SecuCode, EndDate asc
        """ % (start_date, end_date, str(tuple(sub_codes)).replace(',)', ')'))
        rets_origin = pd.read_sql(query, DbUtil.get_conn())
        if rets_origin.empty:
            continue
        rets_new = rets_origin.groupby('SecuCode').apply(
            lambda x: get_fund_new_return(x, tradingdays)).reset_index(drop=True)
        rets_new = rets_new.merge(first_class_type, on='SecuCode', how='left')
        DbHandleUtil.save('mutual_fund_ret_new', rets_new)
        logger.info('------{i}--------'.format(i=i))
    return 'success'


def get_fund_new_return(ret_origin, tradingdays):
    columns = ret_origin.columns
    # fund, min_date = ret_origin['InnerCode'].iloc[0], ret_origin['EndDate'].iloc[0]
    ret_origin = tradingdays.merge(ret_origin, on='EndDate', how='left').sort_values('EndDate').reset_index(drop=True)
    ret_origin.loc[ret_origin['SecuCode'].isna(), 'count'] = 1
    loc_row = (ret_origin['SecuCode'].shift(1).isna()) & (~ret_origin['SecuCode'].isna())
    ret_origin.loc[loc_row, 'unitnv_log_return'] = np.nan
    ret_origin.loc[loc_row, 'accuunitnv_log_return'] = np.nan
    ret_origin.loc[loc_row, 'complex_log_return'] = np.nan
    ret_origin = ret_origin[ret_origin['count'].isna()][columns]
    return ret_origin


if __name__ == '__main__':
    result = calculate_funds_original_nv(request_id='111', type='111', sub_length=50)




