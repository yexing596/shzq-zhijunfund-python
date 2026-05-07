#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Apr 10 10:57:54 2020

@author: yunongwu
"""

import pandas as pd
from app.utils import *
from app.common.log import logger

# =============================================================================
#                            日期的获取
# ============================================================================= 
def get_last_tradingday(date):
    """
    获取小于等于某一天的最后一个工作日

    Parameters
    ----------
    date : str或datetime
        日期

    Returns
    -------
    last_tradingday : datetime
        小于等于某一天的最后一个工作日

    """
       
    query = """
    SELECT TradingDate TradingDay
    FROM JYDB.QT_TradingDayNew
    WHERE SecuMarket = 83
    AND TradingDate <= '%s'
    ORDER BY TradingDate DESC
    limit 1
    """ % (date)
    
    last_tradingday = pd.read_sql(query, DbUtil.get_conn())
    if last_tradingday.empty:
        return None
    last_tradingday = last_tradingday['TradingDay'].iloc[0]

    return last_tradingday


def get_pre_tradingday(start, day_num):
    """
    获取最近一个有指数价格的日期之前N天的日期

    Parameters
    ----------
    day_num : int
        天数

    Returns
    -------
    pre_tradingday : datetime
        最近一个有指数价格的日期之前N天的日期

    """
    
    query = """
    SELECT TradingDate date
    FROM JYDB.QT_TradingDayNew
         WHERE TradingDate <= '%s'
         AND IfTradingDay = 1
         AND SecuMarket = 83
         ORDER BY TradingDate DESC
         limit %s  
    """ % (start, day_num)
                

    pre_tradingday = pd.read_sql(query, DbUtil.get_conn())
    if pre_tradingday.empty:
        return None
    pre_tradingday = pre_tradingday.date.tolist()[-1]
    
    return pre_tradingday
                        

def get_max_listed_date(codes, asset_type):
    """
    获取N个资产里最后一个上市的资产的上市日期

    Parameters
    ----------
    codes : list
        资产证券代码
    asset_type : str
        资产类型

    Returns
    -------
    max_listeddate : datetime
        N个资产里最后一个上市的资产的上市日期

    """
    
    if asset_type == 'fund':
        secucategory = 8
    elif asset_type == 'index':
        secucategory = 4
    
    query = """
    SELECT max(MFA.StartDate) StartDate
    FROM JYDB.SecuMain SM
    JOIN JYDB.MF_FundArchives MFA
    ON SM.InnerCode = MFA.InnerCode
    WHERE SM.SecuCode in %s
    AND SM.ListedState = 1
    AND SecuCategory = %s
    """ % (str(tuple(codes)).replace(',)', ')'), secucategory)
            
    max_listeddate = pd.read_sql(query, DbUtil.get_conn())
    if max_listeddate.empty:
        return None
    max_listeddate = max_listeddate.StartDate.tolist()[0]
        
    return max_listeddate


def get_listed_date(codes, asset_type):
    """
    获取N个资产里最后一个上市的资产的上市日期

    Parameters
    ----------
    codes : list
        资产证券代码
    asset_type : str
        资产类型

    Returns
    -------
    max_listeddate : datetime
        N个资产里最后一个上市的资产的上市日期

    """
    
    if asset_type == 'fund':
        secucategory = 8
    elif asset_type == 'index':
        secucategory = 4
    
    query = """
    SELECT SM.SecuCode, MFA.StartDate 
    FROM JYDB.SecuMain SM
    JOIN JYDB.MF_FundArchives MFA
    ON SM.InnerCode = MFA.InnerCode
    WHERE SM.SecuCode in %s
    AND SM.ListedState = 1
    AND SecuCategory = %s
    """ % (str(tuple(codes)).replace(',)', ')'), secucategory)
            
    listeddate = pd.read_sql(query, DbUtil.get_conn())
    listeddate = listeddate.sort_values(by='SecuCode')
    
    return listeddate
    

# =============================================================================
#                            基金、指数历史收益率
# =============================================================================     
def get_fund_historical_nvs(fund_codes, start, end):
    """
    获取基金的历史收益率数据

    Parameters
    ----------
    fund_codes : list
        基金证券代码
    start : str或datetime
        起始日期
    end : str或datetime
        结束日期

    Returns
    -------
    fund_returns : dataframe
        基金收益率

    """
    
    query = """
    SELECT SM.SecuCode, NV.TradingDay, NV.UnitNVRestored UnitNV
    FROM JYDB.MF_FundNetValueRe NV
    JOIN JYDB.SecuMain SM
    ON SM.InnerCode = NV.InnerCode
    WHERE SM.SecuCode in %s 
    AND SM.SecuCategory = 8
    AND SM.ListedState = 1
    AND NV.TradingDay >= '%s'
    AND NV.TradingDay <= '%s'
    """ % (str(tuple(fund_codes)).replace(',)', ')'), start, end)
        
    fund_nvs = pd.read_sql(query, DbUtil.get_conn())
  
    fund_nvs = fund_nvs.sort_values(by=['SecuCode', 'TradingDay'])
    fund_nvs['UnitNV'] = fund_nvs['UnitNV'].astype('float')
        
    return fund_nvs


def get_index_price_from_daily_quote(index_code, start_date, end_date):

    query = """
    SELECT code, date TradingDay, close
    FROM zhijunfund.index_daily_quote
    WHERE code = '%s'
    AND date >= '%s'
    AND date <= '%s'
    """ % (index_code, start_date, end_date)
        
    index_price_period = pd.read_sql(query, DbUtil.get_conn())

    index_price_period = index_price_period.sort_values(by='TradingDay')
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    index_price_period['close'] = index_price_period['close'].astype('float')

    return index_price_period


def get_index_historical_return(index_codes, start, end):
    """
    获取指数的历史收益率数据

    Parameters
    ----------
    index_codes : list
        指数证券代码
    start : str或datetime
        起始日期
    end : str或datetime
        结束日期

    Returns
    -------
    index_codes : dataframe
        指数收益率

    """
    
    query = """
    SELECT SecuCode, TradingDay, log_return
    FROM zhijunfund.index_daily_quote
    WHERE SecuCode in %s        
    AND TradingDay >= '%s'
    AND TradingDay <= '%s'
    """ % (str(tuple(index_codes)).replace(',)', ')'), start, end)
        
    index_codes = pd.read_sql(query, DbUtil.get_conn())

    index_codes = index_codes.sort_values(by=['SecuCode', 'TradingDay'])
    index_codes['log_return'] = index_codes['log_return'].astype('float')
    
    return index_codes


# =============================================================================
#                                   基金类型
# =============================================================================                
def get_fund_type(fund_codes):
    
    query = """                       
    SELECT SM.SecuCode, MFA.FundType, MFA.InvestStyle
    FROM JYDB.MF_FundArchives MFA
    JOIN JYDB.SecuMain SM
    ON SM.InnerCode = MFA.InnerCode
    WHERE SM.SecuCategory in (8, 13)
    AND SM.ListedState = 1
    AND SM.SecuCode in %s
    """ % (str(tuple(fund_codes)).replace(',)', ')'))
        
    fund_type = pd.read_sql(query, DbUtil.get_conn())
    fund_type = fund_type.sort_values(by='SecuCode')
    
    return fund_type


def get_fund_chiname(fund_codes):
    query = """                       
    SELECT SecuCode, SecuAbbr SecuAbbr
    FROM JYDB.SecuMain
    WHERE SecuCategory in (8, 13)
    AND ListedState = 1
    AND SecuCode in %s
    """ % (str(tuple(fund_codes)).replace(',)', ')'))
    
    fund_chinames = pd.read_sql(query, DbUtil.get_conn())
    fund_chinames = fund_chinames.sort_values(by='SecuCode')
    
    return fund_chinames


def get_fund_info(fund_codes):
    query = """                       
        SELECT SM.SecuCode, SM.SecuAbbr SecuAbbr, MFA.FundType
        FROM JYDB.SecuMain SM
        JOIN JYDB.MF_FundArchives MFA
        ON SM.InnerCode = MFA.InnerCode
        WHERE SM.SecuCategory in (8, 13)
        AND SM.ListedState = 1
        AND SM.SecuCode in %s
        """ % (str(tuple(fund_codes)).replace(',)', ')'))

    fund_infos = pd.read_sql(query, DbUtil.get_conn())
    fund_infos = fund_infos.sort_values(by='SecuCode')

    return fund_infos


