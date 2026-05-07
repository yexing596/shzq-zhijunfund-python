import pandas as pd
from app.utils import *
from app.common.log import logger

def get_finance_indicators_lfp(stock_codes, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, EPSTTM,OperatingRevenuePSTTM,NetAssetPS,OperCashFlowPSTTM,OperatingRevenueGrowRate,NetProfitGrowRate,NetOperateCashFlowYOY,NetAssetGrowRate
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and CompanyCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_interval_finance_indicators_lfp(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, EPSTTM,OperatingRevenuePSTTM,NetAssetPS,OperCashFlowPSTTM,OperatingRevenueGrowRate,NetProfitGrowRate,NetOperateCashFlowYOY,NetAssetGrowRate
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_finance_DividendPS_lfp(stock_codes, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, DividendPS
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and CompanyCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_data['temp'] = daily_data.EndDate.apply(lambda s: str(s)[5:10])
        daily_data = daily_data[daily_data['temp'] == '12-31']
        daily_data = daily_data.sort_values(by=['CompanyCode', 'EndDate'], ascending=[True, False])
        daily_data = daily_data.groupby('CompanyCode').apply(lambda x: x.iloc[0]).reset_index(level=0, drop=True)
        return daily_data
    finally:
        pass


def get_internal_finance_DividendPS_lfp(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, DividendPS
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_data['temp'] = daily_data.EndDate.apply(lambda s: str(s)[5:10])
        daily_data = daily_data[daily_data['temp'] == '12-31']
        return daily_data
    finally:
        pass


def get_finance_indicators_yoy_lfp(stock_codes, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, EPSTTM,OperatingRevenuePSTTM,NetAssetPS,OperCashFlowPSTTM
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and CompanyCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass

def get_finance_indicators_yearend_EPS(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, EPS
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass


def get_finance_indicators_yearend_EPSTTM(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, EPSTTM
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_NetAssetPS(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, NetAssetPS
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_OperatingRevenuePSTTM(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, OperatingRevenuePSTTM
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_OperCashFlowPSTTM(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, OperCashFlowPSTTM
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_DividendPS(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, DividendPS
        FROM LC_MainIndexNew
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass