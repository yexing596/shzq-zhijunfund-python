from __future__ import division
import pandas as pd
import numpy as np
import pandas.tseries.offsets as offsets
from app.repository.MF_KeyStockPortfolio import get_funds_key_stocks
from app.repository.MF_QDIIPortfolioDetail import get_qd_funds_key_stock
from app.repository.MF_BondPortifolioDetail import get_key_bonds
from app.utils import *
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.repository import MF_AssetAllocation as MAA
from app.repository import MF_QDIIAssetAllocation as MQAA
from app.repository.MF_BondPortifolioStru import get_bond_kinds
from app.repository.MF_BondCreditGrading import get_bond_grading
from app.repository.MF_StockPortfolioDetail import get_stock_details
from app.repository.LC_ExgIndustry import get_industry_port_use


def get_asset_type_by_fund_code(code):
    query = f"""SELECT fi.InnerCode, fi.SecuCode, fat.asset_type
    from fund_information fi
    inner join fund_asset_type fat
    on fi.SecuCode = fat.secucode
    where fi.InnerCode = '{code}'"""
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return df


def get_funds_stock_style_by_code(code):
    try:
        query = """
                select InnerCode, EndDate, Style, Ratio
                from fund_style_squared_up_all_stock
                where InnerCode = %s
                and EndDate >= '2020-06-30'
                """ % code
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.groupby('InnerCode').apply(lambda x: x[x['EndDate'] == x['EndDate'].max()]).reset_index(drop=True)
        data = data.groupby('InnerCode').apply(lambda x: x[x['Ratio'] == x['Ratio'].max()]).reset_index(drop=True)
        return data['Style'].mode()[0]
    finally:
        pass


def get_funds_stock_style_by_code_and_date(code, end_date):
    try:
        query = """
                select InnerCode, EndDate, Style, Ratio
                from fund_style_squared_up_all_stock
                where InnerCode = %s
                
                and EndDate = (select max(EndDate) from fund_style_squared_up_all_stock where InnerCode = %s and 
                EndDate <= '%s')
                """ % (code, code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # data = data.groupby('InnerCode').apply(lambda x: x[x['EndDate'] == x['EndDate'].max()]).reset_index(drop=True)
        data = data.groupby('InnerCode').apply(lambda x: x[x['Ratio'] == x['Ratio'].max()]).reset_index(drop=True)
        return data['Style'].mode()[0]
    finally:
        pass


def get_fund_industry_by_code(code, start_date, end_date):
    try:
        query = """
        select fi.InnerCode, fid.report_date, fid.industry, fid.ratio_nv
        from fund_information fi
        inner join fund_industryallocation fid
        on fi.SecuCode = fid.secucode
        where fi.InnerCode = %s and fid.report_date >= '%s' and fid.report_date <= '%s'
        """ % (code, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.groupby('InnerCode').apply(lambda x: x[x['report_date'] == x['report_date'].max()]).reset_index(
            drop=True)
        data = data.drop_duplicates(subset=['industry'])
        return data
    finally:
        pass


def get_bond_kind_by_code(code, begin_date, end_date):
    try:
        query = """
                select InnerCode, ReportDate, BondType, RatioInNV
                from MF_BondPortifolioStru
                where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
                """ % (code, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data = data.groupby('InnerCode').apply(lambda x: x[x['ReportDate'] == x['ReportDate'].max()]).reset_index(
            drop=True)
        data = data.drop_duplicates(subset=['BondType'])
        return data
    finally:
        pass


def max_stocks_changes_by_code(code, start_date, end_date):
    a_port_data = get_funds_key_stocks([code], start_date, end_date)
    qd_port_data = get_qd_funds_key_stock([code], start_date, end_date)
    port_data = pd.concat([a_port_data, qd_port_data])
    if len(port_data) == 0:
        return pd.DataFrame()
    port_data['ReportDate'] = port_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
    result_data = port_data.pivot_table('RatioInNV', ['SecuCode', 'ChiNameAbbr'], 'ReportDate')
    column_list = result_data.columns.tolist()
    column_list.sort(reverse=True)
    result_data = result_data[column_list]
    result_data['num'] = port_data.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: len(x))
    result_data['num_all'] = len(result_data.columns) - 1
    result_data = result_data.sort_values(result_data.columns[0], ascending=False).reset_index()
    return result_data


def max_bond_changes_by_code(code, start_date, end_date):
    a_port_data = get_key_bonds(code, start_date, end_date)
    qd_port_data = get_qd_funds_key_stock([code], start_date, end_date)
    port_data = pd.concat([a_port_data, qd_port_data])
    if len(port_data) == 0:
        return pd.DataFrame()
    port_data['ReportDate'] = port_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
    result_data = port_data.pivot_table('RatioInNV', ['SecuCode', 'ChiNameAbbr'], 'ReportDate')
    column_list = result_data.columns.tolist()
    column_list.sort(reverse=True)
    result_data = result_data[column_list]
    result_data['num'] = port_data.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: len(x))
    result_data['num_all'] = len(result_data.columns) - 1
    result_data = result_data.sort_values(result_data.columns[0], ascending=False).reset_index()
    return result_data


def managed_size(code, begin_date, end_date):
    a_size_data = MAA.get_funds_size_data(code, begin_date, end_date)
    qd_size_data = MQAA.get_funds_size_data(code, begin_date, end_date)
    size_data = pd.concat([a_size_data, qd_size_data])
    if len(size_data) == 0:
        return pd.DataFrame()
    result = size_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum() / 100000000)
    result = pd.DataFrame(result, columns=['MarketValue']).reset_index().sort_values('ReportDate')
    result['change_rate'] = result['MarketValue'] / result['MarketValue'].shift(1) - 1
    result = result[(result['ReportDate'] >= begin_date) & (result['ReportDate'] <= end_date)]
    if len(result) == 0:
        return pd.DataFrame()
    return result.reset_index(drop=True)


def industry_distribution(code, begin_date, end_date):
    standard = 38
    port_data = pd.DataFrame()
    port_data = port_data.append(get_stock_details(code, begin_date, end_date))
    if len(port_data) == 0:
        return pd.DataFrame()
    industry = get_industry_port_use(standard, port_data['InnerCode'])
    results = pd.merge(port_data, industry)
    results = pd.DataFrame(results[results['ReportDate'] == max(results['ReportDate'])])
    results = results[['fundcode', 'RatioInNV', 'Industry']]
    data = results.groupby(['Industry']).sum().reset_index()
    return data


def industry_distribution_change(code, begin_date, end_date):
    standard = 28
    port_data = pd.DataFrame()
    port_data = port_data.append(get_stock_details(code, begin_date, end_date))
    if len(port_data) == 0:
        return pd.DataFrame()
    industry = get_industry_port_use(standard, port_data['InnerCode'])
    port_data = pd.merge(port_data, industry, on='InnerCode', how='left')
    port_data = port_data.dropna(subset=['MarketValue', 'RatioInNV'], how='any')
    port_data.fillna('其他', inplace=True)
    port_data['MarketValue'] /= 100000000
    data_use = port_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['MarketValue'].sum())
    data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
    size_data = managed_size([code], data_use['ReportDate'].min(), end_date)
    if len(size_data) == 0:
        return pd.DataFrame()
    size_data = size_data[['ReportDate', 'MarketValue']]
    size_data.columns = ['ReportDate', 'size']
    data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
    data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
    data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0).reset_index()
    data_use = data_use[(data_use['ReportDate'] >= begin_date) &
                        (data_use['ReportDate'] <= end_date)]
    if data_use.empty:
        return pd.DataFrame()
    for other in ['其他-港股', '其他-科创板', '其他']:
        industry_change = data_use.iloc[:, 1:].columns
        if other in industry_change:
            industry_change = list(industry_change[~np.isin(industry_change, [other])]) + [other]
        data_use = data_use[['ReportDate'] + list(industry_change)]
    return data_use


def bond_distribution_changes(code, begin_date, end_date, dis_type):
    if dis_type == 'kind':
        port_data = pd.DataFrame()
        port_data = port_data.append(get_bond_kinds(code, begin_date, end_date))
        if len(port_data) == 0:
            return pd.DataFrame()
        port_data['MarketValue'] /= 100000000
        data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
        data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
        size_data = managed_size([code], data_use['ReportDate'].min(), end_date)
        if len(size_data) == 0:
            return pd.DataFrame()
        size_data = size_data[['ReportDate', 'MarketValue']]
        size_data.columns = ['ReportDate', 'size']
        data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
        data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
        data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'BondType', fill_value=0).reset_index()
        data_use = data_use[(data_use['ReportDate'] >= begin_date) & (data_use['ReportDate'] <= end_date)]
    else:
        port_data = pd.DataFrame()
        port_data = port_data.append(get_bond_grading(code, begin_date, end_date))
        if len(port_data) == 0:
            return pd.DataFrame()
        port_data['MarketValue'] /= 100000000
        data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
        data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
        size_data = managed_size(code, data_use['ReportDate'].min(), end_date)
        if len(size_data) == 0:
            return pd.DataFrame()
        size_data = size_data[['ReportDate', 'MarketValue']]
        size_data.columns = ['ReportDate', 'size']
        data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
        data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
        data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'BondType', fill_value=0).reset_index()
        data_use = data_use[(data_use['ReportDate'] >= begin_date) &
                            (data_use['ReportDate'] <= end_date)]
    return data_use


def save_fund_industry_change():
    """
    This is specifically for manager radar chart.
    All managers dubbed type1 (stock) or type2 (bond)
    will have their past 3 years' & 5 years' records of weight changes
    in industry(stock)/bond type saved.
    """
    query = """
                select distinct InnerCode
                from fund_information
                where ListedState in (1, 9)
                """
    fund_list = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_list = fund_list['InnerCode'].tolist()

    def _read_industry_change_raw(code):
        # note: there wouldn't be records on 1-year industry change
        res = pd.DataFrame()
        end_date = (pd.to_datetime('today') - offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
        start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(12)).strftime("%Y-%m-%d")
        # zz for zhongzheng stock classification
        data_stock = industry_distribution_change(code, start_date, end_date)
        try:
            # only the latest 6 records for stocks
            data_stock = data_stock.sort_values('ReportDate', ascending=True).tail(6)
            data_stock = data_stock.set_index('ReportDate').stack().reset_index(name='ratio')
            data_stock = data_stock.rename(columns={'Industry': 'industry'})
            data_stock['if_stock'] = 1
        except:
            data_stock = pd.DataFrame()

        data_bond = bond_distribution_changes(code, start_date, end_date, 'kind')
        try:
            # only the latest 12 records for bonds (quarterly reports)
            data_bond = data_bond.sort_values('ReportDate', ascending=True).tail(12)
            data_bond = data_bond.set_index('ReportDate').stack().reset_index(name='ratio')
            data_bond = data_bond.rename(columns={'BondType': 'industry'})
            data_bond['if_stock'] = 0
        except:
            data_bond = pd.DataFrame()

        data = data_stock.append(data_bond)
        res = res.append(data)
        res['InnerCode'] = code
        return res

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
        temp = list(executor.map(_read_industry_change_raw, fund_list))

    result = pd.concat([df for df in temp])
    # in case some results from *_distribution_changes() contain inf
    result = result.replace([np.inf, -np.inf], np.nan)
    stock_null = result[(result['if_stock'] == 1) & (result.isnull().any(axis=1))]['InnerCode'].unique().tolist()
    bond_null = result[(result['if_stock'] == 0) & (result.isnull().any(axis=1))]['InnerCode'].unique().tolist()
    result = result[~((result['if_stock'] == 1) & (result['InnerCode'].isin(stock_null)))]
    result = result[~((result['if_stock'] == 0) & (result['InnerCode'].isin(bond_null)))]
    DbHandleUtil.save('fund_industry_change', result)
    pass


def save_fund_radar_chart():
    def _read_manager_industry_change():
        """
        It is designed to always return the latest records.
        """
        query = """
                select distinct InnerCode, ReportDate,
                                industry, ratio, if_stock
                from fund_industry_change
                order by InnerCode asc, ReportDate asc
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))


        return data

    data = _read_manager_industry_change()
    res = data.groupby(['InnerCode', 'industry']) \
        .apply(lambda x: x['ratio'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
        .rename('delta').reset_index()
    res = res.dropna()
    res = res.groupby('InnerCode')['delta'].sum().reset_index()
    res = res.sort_values('delta', ascending=False).reset_index(drop=True)
    res['delta_percentile'] = res.index
    res['delta_percentile'] /= res.shape[0]
    res = res[['InnerCode', 'delta_percentile']]
    DbHandleUtil.save('fund_radar_chart', res)
    pass