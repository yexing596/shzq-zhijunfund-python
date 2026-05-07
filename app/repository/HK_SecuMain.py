
import pandas as pd
import numpy as np
from app.utils import *

def get_stock_name_hk(date):
    try:
        query = """
        select SecuCode stock_code, InnerCode stock_innercode, CompanyCode company_code, SecuAbbr stock_abbr
        from HK_SecuMain
        where SecuCategory in (3, 51, 53) 
        and ListedState in (1, 3, 5)
        and ListedDate <= '%s'
        """ % (date)
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass


def get_all_hksecumain_data():
    try:
        query = """
        select SecuCode secucode, InnerCode innercode,CompanyCode company_code,ChiName chiname,ChiNameAbbr chiname_abbr,
        EngName engname,EngNameAbbr engname_abbr,SecuAbbr secu_abbr, ChiSpelling chi_spelling,SecuMarket secumarket,
       SecuCategory secucategory,ListedDate listed_date,ListedSector listed_sector,ListedState listed_state,
       DelistingDate delisting_date,ISIN isin,FormerName formername,TradingUnit tradingunit,TraCurrUnit tracurrunit,
       InsertTime insert_time
        from HK_SecuMain
        """
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass


def get_hk_simple_return_by_period(stock_codes, start, end):
    query ="""
    select sm.SecuCode as code, dq.TradingDay as date, dq.ClosePrice as closeprice, dq.PrevClosePrice as prevcloseprice
    from QT_HKDailyQuote as dq
    inner join HK_SecuMain as sm
    on sm.InnerCode = dq.InnerCode
    where sm.SecuCode in %s
    and dq.TradingDay >= '%s'
    and dq.TradingDay <= '%s'
    """% (str(tuple(stock_codes)).replace(',)', ')'), start, end)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data['simple_return'] = data['closeprice']/data['prevcloseprice'] - 1
    data = data.drop(columns=['closeprice', 'prevcloseprice'], axis=0)
    return data



def get_hkstock_innercode(secucodes):
    try:
        query = """
        select SecuCode secucode, InnerCode innercode from HK_SecuMain where SecuCategory in (3,51,53)
        and ListedSector in (1, 6) 
        and ListedState != 9
        and SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # print()
        return data
    finally:
        pass

def get_hkstock_info():
    try:
        query = """
        select SecuCode secucode, InnerCode innercode
        from HK_SecuMain
        where SecuCategory in (51,3,53)
        and ListedSector in (1, 6) 
        and ListedState != 9
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_secucodes(innercodes):
    try:
        query = """
        select SecuCode secucode, InnerCode innercode
        from HK_SecuMain
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass