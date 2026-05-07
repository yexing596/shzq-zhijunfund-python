import pandas as pd
from app.utils import *

def get_finance_indicators_lfp_hk(stock_codes, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, BasicEPS,MainIncomePS,NetAssetPS,OperCashFlowPS,OperatingRevenueGR1Y,NetProfitGR1Y, NetAssetPS1Y
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and CompanyCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_interval_finance_indicators_lfp_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, BasicEPS,MainIncomePS,NetAssetPS,OperCashFlowPS,OperatingRevenueGR1Y,NetProfitGR1Y, NetAssetPS1Y
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_data
    finally:
        pass


def get_finance_DividendPS_lfp_hk(stock_codes, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, DividendPS
        FROM HK_MainIndex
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

def get_interval_finance_DividendPS_lfp_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, DividendPS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_data['temp'] = daily_data.EndDate.apply(lambda s: str(s)[5:10])
        daily_data = daily_data[daily_data['temp'] == '12-31']
        return daily_data
    finally:
        pass


def get_finance_indicators_yearend_EPS_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, BasicEPS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_OperCashFlowYOY_hk(stock_codes, e_day):
    try:
        query = """
        SELECT t3.CompanyCode, t3.EndDate, t3.NetOperateCashFlowYOY
        FROM (SELECT
                t1.*
                ,CASE
                    WHEN t2.OperCashFlowPS IS NULL THEN NULL
                    ELSE (t1.OperCashFlowPS - t2.OperCashFlowPS) / (t2.OperCashFlowPS * 1.00)
                END AS NetOperateCashFlowYOY
            FROM
                HK_MainIndex t1
                LEFT JOIN HK_MainIndex t2
                ON SUBSTRING(t1.EndDate, 6, 10) = SUBSTRING(t2.EndDate, 6, 10)
                AND SUBSTRING(t1.EndDate, 1, 4) - 1 = SUBSTRING(t2.EndDate, 1, 4)
                AND t1.CompanyCode = t2.CompanyCode) t3
        WHERE EndDate >= '%s' and CompanyCode in %s
        """ % (e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass


def get_interval_finance_indicators_yearend_OperCashFlowYOY_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT t3.CompanyCode, t3.EndDate, t3.NetOperateCashFlowYOY
        FROM (SELECT
                t1.*
                ,CASE
                    WHEN t2.OperCashFlowPS IS NULL THEN NULL
                    ELSE (t1.OperCashFlowPS - t2.OperCashFlowPS) / (t2.OperCashFlowPS * 1.00)
                END AS NetOperateCashFlowYOY
            FROM
                HK_MainIndex t1
                LEFT JOIN HK_MainIndex t2
                ON SUBSTRING(t1.EndDate, 6, 10) = SUBSTRING(t2.EndDate, 6, 10)
                AND SUBSTRING(t1.EndDate, 1, 4) - 1 = SUBSTRING(t2.EndDate, 1, 4)
                AND t1.CompanyCode = t2.CompanyCode) t3
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass



def get_finance_indicators_yearend_EPS_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, BasicEPS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_MainIncomePS_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, MainIncomePS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass

def get_finance_indicators_yearend_NetAssetPS_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, NetAssetPS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass


def get_finance_indicators_yearend_OperCashFlowPS_hk(stock_codes, s_day, e_day):
    try:
        query = """
        SELECT CompanyCode, EndDate, OperCashFlowPS
        FROM HK_MainIndex
        WHERE EndDate >= '%s' and  EndDate <= '%s' and CompanyCode in %s and MONTH(EndDate) = 12
        """ % (s_day, e_day, str(tuple(stock_codes.unique())).replace(',)', ')'))
        daily_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_date
    finally:
        pass