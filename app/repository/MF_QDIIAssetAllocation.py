import pandas as pd
import numpy as np
from app.utils import *


def get_every_qdii_asset_data(fund, begin, end):
    asset_codes = '(10, 30, 10015, 40, 50, 10089, 10075, 10090)'
    try:
        query = """select InnerCode, EndDate ReportDate, AssetType, MarketValue, RatioInTotalAsset 
        from MF_QDIIAssetAllocation 
        where InnerCode in %s and EndDate >= '%s' and EndDate <= '%s'
        and AssetType in %s order by EndDate
        """ % (str(tuple(fund)).replace(',)', ')'), begin, end, asset_codes)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_qd_assets_dates(funds, begin, end):
    query = """select InnerCode, EndDate ReportDate from MF_QDIIAssetAllocation
    where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s'
    and AssetType = 10099 order by InnerCode, EndDate
    """ % (','.join(str(fund) for fund in funds), begin, end)
    dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    dates['temp'] = dates['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = dates[dates['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates[['InnerCode', 'ReportDate']]
    return dates


def get_asset_dateList(funds, dateList):
    query = """select InnerCode, EndDate ReportDate from MF_QDIIAssetAllocation
    where InnerCode in (%s) and EndDate in ('%s') and AssetType = 10099 order by EndDate
    """ % (','.join(str(fund) for fund in funds), "','".join(date.strftime('%Y-%m-%d') for date in dateList))
    dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    dates['temp'] = dates['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = dates[['InnerCode', 'ReportDate']]
    return dates


def get_qd_assets_total(funds, begin, end):
    try:
        query = """select InnerCode, EndDate ReportDate, AssetType, MarketValue, RatioInTotalAsset
        from MF_QDIIAssetAllocation
        where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s'
        and AssetType = 10099 order by EndDate
        """ % (','.join(str(fund) for fund in funds), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_funds_size_data(funds, begin, end):
    try:
        query = """select InnerCode, EndDate ReportDate, AssetType, MarketValue, RatioInTotalAsset
        from MF_QDIIAssetAllocation
        where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s'
        and AssetType = 11001 order by EndDate
        """ % (','.join(str(fund) for fund in funds), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_qdii_assetallocation_by_date(innercodes, dates):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, AssetType asset_type_code, AssetName asset_type,
        MarketValue market_value, RatioInNV/100 ratio_nv, RatioInTotalAsset/100 ratio_asset
        from MF_QDIIAssetAllocation
        where InnerCode in %s
        and EndDate in %s
        and AssetType in (10, 30, 10015, 40, 50, 10089, 10075, 10090)
        """ % (str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_qdii_assetallocation_by_fund(innercodes):
    try:
        query = """
        select EndDate report_date, InfoPublDate info_date, AssetType asset_type_code, AssetName asset_type,
        MarketValue market_value, RatioInNV/100 ratio_nv, RatioInTotalAsset/100 ratio_asset
        from MF_QDIIAssetAllocation
        where InnerCode in %s
        and AssetType in (10, 30, 10015, 40, 50, 10089, 10075, 10090)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_updated_dates(innercodes, date):
    try:
        query = """
        select distinct EndDate report_date
        from MF_QDIIAssetAllocation
        where InnerCode in %s
        and UpdateTime > '%s'
        and AssetType in (10, 30, 10015, 40, 50, 10089, 10075, 10090)
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass

