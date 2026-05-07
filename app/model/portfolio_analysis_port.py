# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述
@author: Administrator
"""
from __future__ import division
import pandas as pd
import numpy as np
from datetime import datetime
from cvxopt import matrix
from cvxopt.solvers import qp
from app.repository import fund_information as fi
from app.repository import MF_AssetAllocation as MF_Asset
from app.repository import QT_IndexQuote as QT_index
from app.repository import MF_FundNetValueRe as MF_fnv
from app.repository import MF_InvestIndustry as MF_ii
from app.repository import MF_StockPortfolioDetail as MF_spd
from app.repository import LC_ExgIndustry as LC_ei
from app.repository import MF_KeyStockPortfolio as MF_ksp
from app.repository import MF_BondPortifolioDetail as MF_bpd
from app.repository import MF_FundPortifolioDetail as MF_fpd
from app.repository import MF_BondPortifolioStru as MF_bps
from app.repository import MF_BondCreditGrading as MF_bcg
from app.repository import fund_type
from app.repository import MF_QDIIAssetAllocation as MF_qdiiaa
from app.repository import MF_QDIIPortfolioDetail as MF_qdiiport
from app.repository import MF_IncomeStatementNew as MF_isn
from app.repository.fund_change_new import convert_codes
from app.repository import mf_return, mf_mfreturn
# from app.model.fund_manager_review_v15 import get_stock_return, get_stock_ratio, get_kcshares_industry, \
#     get_hshares_industry, get_astock_industry
from app.repository.fund_information import get_fund_secucodes
from app.utils import *
from app.common.log import logger


def get_asset_type():
    asset_code_list = [10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090, 10099]
    asset_name_list = ['股票', '基金', '固定收益', '固定收益', '贵金属', '金融衍生品',
                       '买入返售金融资产', '银行存款', '其他资产', '总资产']
    return pd.DataFrame({'AssetTypeCode': asset_code_list,
                         'AssetType': asset_name_list})


def fof_stock_use(fund_port, data_base, rating_type):
    """

    Parameters
    ----------
    fund_port
    data_base
    rating_type

    Returns
    -------

    """
    port_data = data_base.industry_analysis_use(fund_port, rating_type)
    port_data = pd.merge(port_data, fund_port, on=['fund_code', 'ReportDate'], how='inner')
    port_data['RatioInNV'] = port_data['temp_ratio'] * port_data['RatioInNV']
    del port_data['temp_ratio']
    del port_data['fund_code']
    return port_data


def single_fund_port(fund, begin_date, end_date, data_base, rating_type=0):
    """
    获取所选时段内
    Parameters
    ----------
    fund
    begin_date
    end_date
    data_base: 数据源，为repository目录下的表单，参考本代码开头的import列表
    rating_type

    Returns
    -------

    """
    fund_port = MF_fpd.get_fund_port(fund, begin_date, end_date)  # 获取基金的基金持仓
    if len(fund_port) != 0:
        fund_port = fof_stock_use(fund_port, data_base, rating_type)
    else:
        fund_port = pd.DataFrame()
    port_data = data_base.industry_analysis_use2(fund, begin_date, end_date, rating_type)
    port_data = port_data.append(fund_port)

    return port_data


def get_main_inner_code(fund_codes):
    """
    根据基金的InnerCode list获取MainCode对应的InnerCode list，以及
    Parameters
    ----------
    fund_codes

    Returns
    -------
    result: MainCode对应的InnerCode的list
    data_use: 原始Innercode和MainCode对应的InnerCode的dataframe
    """
    data_use = fi.get_inner_code_portfolio_use(fund_codes)
    # data_use中temp_code为原始InnerCode, InnerCode为MainCode对应的InnerCode
    temp = [x for x in fund_codes if x not in data_use.temp_code.tolist()]
    data_use = data_use.append(pd.DataFrame({'temp_code': temp, 'InnerCode': temp}))
    data_use.index = data_use.temp_code
    result = data_use.loc[fund_codes, 'InnerCode'].to_list()
    result = [int(x) for x in result]
    return result, data_use


# 组合时段接口
def asset_for_portfolio_time_period(request_id, type, fund_codes):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    converted_codes = convert_codes(fund_codes)
    fund_types = fund_type.get_first_class_fund_type(fund_codes)
    non_qdii_codes = fund_types[fund_types['first_class_type'] != 'QDII']['InnerCode'].tolist()
    qdii_codes = fund_types[fund_types['first_class_type'] == 'QDII']['InnerCode'].tolist()
    end_date = datetime.now().strftime('%Y-%m-%d')
    if len(non_qdii_codes) > 0:
        asset_data = pd.DataFrame(columns=['InnerCode', 'ReportDate', 'AssetTypeCode', 'MarketValue', 'RatioInTotalAsset'])
        for code in non_qdii_codes:
            hist_codes = converted_codes[converted_codes['InnerCode']==code]
            if not hist_codes.empty:
                codes = [code] + hist_codes['LastInnerCode'].tolist()
            else:
                codes = [code]
            temp = MF_Asset.get_every_asset_data(codes, '2010-01-01', end_date)
            temp['InnerCode'] = code
            asset_data = asset_data.append(temp)
        if not asset_data.empty:
            data_test = asset_data.groupby('ReportDate').apply(lambda x: x['InnerCode'].nunique())
            #data_test = data_test.loc[data_test == len(non_qdii_codes)]
            date_list = data_test.index.to_list()
            date_list.sort(reverse=True)
            date_list = [x.strftime('%Y-%m-%d') for x in date_list]
            date_list = date_list[0:20]
        else:
            date_list = []
        return date_list
    if len(qdii_codes) > 0:
        qdii_asset_data = pd.DataFrame(columns=['InnerCode', 'ReportDate', 'AssetTypeCode', 'MarketValue', 'RatioInTotalAsset'])
        for code in qdii_codes:
            hist_codes = converted_codes[converted_codes['InnerCode'] == code]
            if not hist_codes.empty:
                codes = [code] + hist_codes['LastInnerCode'].tolist()
            else:
                codes = [code]
            temp = MF_qdiiaa.get_every_qdii_asset_data(codes, '2010-01-01', end_date)
            qdii_asset_data = qdii_asset_data.append(temp)
        if not qdii_asset_data.empty:
            data_test_qdii = qdii_asset_data.groupby('ReportDate').apply(lambda x: x['InnerCode'].nunique())
            #data_test_qdii = data_test_qdii.loc[data_test_qdii == len(qdii_codes)]
            date_list = data_test_qdii.index.to_list()
            date_list.sort(reverse=True)
            date_list = [x.strftime('%Y-%m-%d') for x in date_list]
            date_list = date_list[0:20]
        else:
            date_list = []
        return date_list


def asset_for_portfolio_half_year_time_period(request_id, type, fund_codes):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    end_date = datetime.now().strftime('%Y-%m-%d')
    converted_codes = convert_codes(fund_codes)
    if not converted_codes.empty:
        fund_codes = fund_codes + converted_codes['LastInnerCode'].tolist()
    temp = MF_isn.get_half_year_report_dates(fund_codes, '2010-01-01', end_date)
    half_year_report_dates = temp.groupby('EndDate').apply(lambda x: x['InnerCode'].nunique())
    if not half_year_report_dates.empty:
        # half_year_report_dates = half_year_report_dates.loc[half_year_report_dates == len(fund_codes)]
        date_list = half_year_report_dates.index.to_list()
        date_list.sort(reverse=True)
        date_list = [x.strftime('%Y-%m-%d') for x in date_list]
        date_list = date_list[0:10]
    else:
        date_list = []
    return date_list


def get_last_report_date(end_date):
    date = pd.to_datetime(end_date)
    quarter = date.quarter
    if quarter == 1:
        return datetime(date.year - 1, 12, 31).strftime('%Y-%m-%d')
    elif quarter == 2:
        return datetime(date.year, 3, 31).strftime('%Y-%m-%d')
    elif quarter == 3:
        return datetime(date.year, 6, 30).strftime('%Y-%m-%d')
    else:
        return datetime(date.year, 9, 30).strftime('%Y-%m-%d')


# 大类资产分布接口
def asset_for_portfolio(request_id, type, fund_codes, w_list, end_date):

    fund_codes, codes_all = get_main_inner_code(fund_codes)
    converted_codes = convert_codes(fund_codes)
    sub_port = len(w_list)
    portfolio = pd.DataFrame({'InnerCode': fund_codes})
    for i in np.arange(sub_port):
        portfolio[i] = w_list[i]
    fund_types = fund_type.get_first_class_fund_type(fund_codes)
    portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')
    non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII']
    non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()
    qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII']['InnerCode'].tolist()

    asset_all = pd.DataFrame()
    if len(non_qdii_codes) > 0:
        for code in set(non_qdii_codes):
            logger.info(code)
            hist_codes = converted_codes[converted_codes['InnerCode'] == code]
            if not hist_codes.empty:
                codes = [code] + hist_codes['LastInnerCode'].tolist()
            else:
                codes = [code]
            temp = MF_Asset.get_every_asset_data(codes, end_date, end_date)
            if temp.empty:
                last_report_date = get_last_report_date(end_date)
                temp = MF_Asset.get_every_asset_data(codes, last_report_date, last_report_date)
            temp['InnerCode'] = code
            logger.info(temp)
            asset_all = asset_all.append(temp)

    asset_types_all = get_asset_type()
    result_all = dict({})
    if not asset_all.empty:
        asset_all = pd.merge(asset_all, asset_types_all, on='AssetTypeCode', how='left')
        for i in np.arange(sub_port):
            sub_result = pd.merge(asset_all, non_qdii_portfolio[['InnerCode', i]], on='InnerCode', how='left')
            sub_result = sub_result[sub_result['AssetType'] != '总资产']
            sub_result['ratio_in_total'] = sub_result['RatioInNV'] * sub_result[i]
            sub_result = sub_result.drop([i, 'RatioInTotalAsset', 'RatioInNV'], axis=1)
            sub_result = sub_result.groupby('AssetType')['ratio_in_total'].sum()
            sub_result = sub_result.reset_index()

            if len(qdii_codes) > 0:
                qdii_weight_sum = portfolio[portfolio['first_class_type'] == 'QDII'][i].sum()
                qdii_weights = pd.DataFrame({'AssetType': ['QDII'],
                                             'ratio_in_total': [qdii_weight_sum]
                                             })
                sub_result = sub_result.append(qdii_weights)

            sub_result = sub_result.fillna(0)
            sub_result = sub_result.sort_values(by='ratio_in_total', ascending=False)
            result_all[int(i)] = sub_result
    elif asset_all.empty and len(qdii_codes) > 0:
        for i in np.arange(sub_port):
            qdii_weight_sum = portfolio[portfolio['first_class_type'] == 'QDII'][i].sum()
            qdii_weights = pd.DataFrame({'AssetType': ['QDII'],
                                         'ratio_in_total': [qdii_weight_sum]
                                         })
            result_all[int(i)] = qdii_weights

    return result_all


# 大类资产分布变化接口
def asset_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, date_list):
#    date_list = asset_for_portfolio_time_period(request_id, type, fund_codes)
    if len(date_list) == 0:
        return pd.DataFrame()
    dates = pd.Series(pd.to_datetime(date_list))
    dates = sorted(dates[dates >= begin_date])
    if len(dates) == 0:
        return pd.DataFrame()
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    converted_codes = convert_codes(fund_codes)
    sub_port = len(w_list)

    portfolio = pd.DataFrame({'InnerCode': fund_codes})
    for i in np.arange(sub_port):
        portfolio[i] = w_list[i]

    fund_types = fund_type.get_first_class_fund_type(fund_codes)
    portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')
    non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII']
    non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()
    qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII']['InnerCode'].tolist()

    asset_all = pd.DataFrame()
    temp_dates = pd.DataFrame()
    if len(non_qdii_codes) > 0:
        for code in set(non_qdii_codes):
            hist_codes = converted_codes[converted_codes['InnerCode']==code]
            if not hist_codes.empty:
                codes = [code] + hist_codes['LastInnerCode'].tolist()
            else:
                codes = [code]
            temp = MF_Asset.get_every_asset_data(codes, begin_date, end_date)
            temp['InnerCode'] = code
            asset_all = asset_all.append(temp)
            temp_date = pd.DataFrame({'InnerCode': np.repeat(code, len(dates)), 'ReportDate': dates})
            temp_dates = temp_dates.append(temp_date)
        asset_all = asset_all.pivot_table(values='RatioInNV', index=['InnerCode', 'ReportDate'],
                              columns='AssetTypeCode').reset_index().rename_axis(None, axis=1)
        asset_all = pd.merge(asset_all, temp_dates, on=['InnerCode', 'ReportDate'], how='right')

        asset_all = asset_all.sort_values(by=['InnerCode', 'ReportDate']).set_index(['InnerCode', 'ReportDate'])
        asset_all = asset_all.fillna(0)
        # asset_all = asset_all.groupby('InnerCode').ffill()
        asset_all = asset_all.reset_index()
        asset_all = pd.melt(asset_all, id_vars=['ReportDate', 'InnerCode'], value_name='RatioInNV',
                            var_name='AssetTypeCode')

    asset_types_all = get_asset_type()
    result_all = dict({})
    if not asset_all.empty:
        asset_all = pd.merge(asset_all, asset_types_all, on='AssetTypeCode', how='left')
        for i in np.arange(sub_port):
            sub_result = pd.merge(asset_all, non_qdii_portfolio[['InnerCode', i]], on='InnerCode', how='left')
            sub_result = sub_result[sub_result['AssetType'] != '总资产']
            sub_result['RatioInNV'] = sub_result['RatioInNV'] * sub_result[i]
            sub_result = sub_result.drop(i, axis=1)
            sub_result = sub_result.groupby(['ReportDate', 'AssetType'])['RatioInNV'].sum()
            sub_result = sub_result.reset_index()

            sub_result = sub_result.pivot_table(index='ReportDate', values='RatioInNV',
                                                columns='AssetType').reset_index()

            if len(qdii_codes) > 0:
                qdii_weight_sum = portfolio[portfolio['first_class_type'] == 'QDII'][i].sum()
                qdii_weights = pd.DataFrame({'ReportDate': dates,
                                             'QDII': np.repeat(qdii_weight_sum, len(dates)).tolist()
                                             })
                sub_result = pd.merge(sub_result, qdii_weights, on='ReportDate', how='left')
                asset_types = ['股票', '固定收益', '基金', '金融衍生品', '买入返售金融资产',
                               '银行存款', '贵金属', 'QDII', '其他资产']
            else:
                asset_types = ['股票', '固定收益', '基金', '金融衍生品', '买入返售金融资产',
                               '银行存款', '贵金属', '其他资产']

            sub_result = sub_result.fillna(0)

            column_diff = np.setdiff1d(asset_types, sub_result.columns.tolist()).tolist()
            if len(column_diff) > 0:
                for col in column_diff:
                    sub_result[col] = 0
            sub_result = sub_result[['ReportDate'] + asset_types]
            result_all[int(i)] = sub_result

    elif asset_all.empty and len(qdii_codes) > 0:
        for i in np.arange(sub_port):
            qdii_weight_sum = portfolio[portfolio['first_class_type'] == 'QDII'][i].sum()
            qdii_weights = pd.DataFrame({'ReportDate': dates,
                                         'QDII': np.repeat(qdii_weight_sum, len(dates)).tolist()
                                         })
            sub_result = qdii_weights
            result_all[int(i)] = sub_result

    return result_all


# 行业分布
def industry_for_portfolio(request_id, type, fund_codes, w_list, end_date, industry_standard):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    if industry_standard == 'zjh':
        port_all = pd.DataFrame()
        for code in set(fund_codes):
            temp = single_fund_port(code, end_date, end_date, MF_ii)
            port_all = port_all.append(temp)
        if len(port_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            port_data = pd.merge(port_all, temp, on='InnerCode', how='inner')
            port_data['RatioInNV'] *= port_data['weight']
            port_data = port_data[port_data['RatioInNV'] != 0]
            if not port_data.empty:
                data_use = port_data.groupby(['Industry']).apply(lambda x: x['RatioInNV'].sum())
                data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
                result[i] = data_use.sort_values('ratio_in_nv', ascending=False)
            else:
                result[i] = pd.DataFrame()
            i += 1
    else:
        standard = 38 if industry_standard == 'sw' else 28 if industry_standard == 'zz' else 37 if industry_standard == 'zx' else 'bk'
        port_all = pd.DataFrame()
        for code in set(fund_codes):
            temp = single_fund_port(code, end_date, end_date, MF_spd)
            port_all = port_all.append(temp)
        if len(port_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        industry = LC_ei.get_industry_port_use(standard, port_all['StockInnerCode'])
        industry.columns = ['StockInnerCode', 'Industry']
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            port_data = pd.merge(port_all, temp, on='InnerCode', how='inner')
            port_data['RatioInNV'] *= port_data['weight']
            port_data = pd.merge(port_data, industry, on='StockInnerCode', how='left')
            port_data = port_data[port_data['RatioInNV'] != 0]
            if not port_data.empty:
                port_data['RatioInNV'] = port_data['RatioInNV'].fillna(0)
                port_data['Industry'] = port_data['Industry'].fillna('其他')
                data_use = port_data.groupby(['Industry']).apply(lambda x: x['RatioInNV'].sum())
                data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
                result[i] = data_use.sort_values('ratio_in_nv', ascending=False)
            else:
                result[i] = pd.DataFrame()
            i += 1
    return result


# 行业分布变化
def industry_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, industry_standard):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    if industry_standard == 'zjh':
        port_all = pd.DataFrame()
        for code in set(fund_codes):
            temp = single_fund_port(code, begin_date, end_date, MF_ii)
            port_all = port_all.append(temp)
        if len(port_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            port_data = pd.merge(port_all, temp, on='InnerCode', how='inner')
            port_data['RatioInNV'] *= port_data['weight']
            port_data = port_data[port_data['RatioInNV'] != 0]
            if not port_data.empty:
                data_use = port_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['RatioInNV'].sum())
                data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
                data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0).reset_index()
                data_use = data_use.sort_values('ReportDate')
            else:
                data_use = pd.DataFrame()
            result[i] = data_use
            i += 1
    else:
        standard = 38 if industry_standard == 'sw' else 28 if industry_standard == 'zz' else 37 if industry_standard == 'zx' else 'bk'
        port_all = pd.DataFrame()
        for code in set(fund_codes):
            temp = single_fund_port(code, begin_date, end_date, MF_spd)
            port_all = port_all.append(temp)
        if len(port_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        industry = LC_ei.get_industry_port_use(standard, port_all['StockInnerCode'])
        industry.columns = ['StockInnerCode', 'Industry']
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            port_data = pd.merge(port_all, temp, on='InnerCode', how='inner')
            port_data['RatioInNV'] *= port_data['weight']
            port_data = pd.merge(port_data, industry, on='StockInnerCode', how='left')
            port_data = port_data[port_data['RatioInNV'] != 0]
            if not port_data.empty:
                port_data['RatioInNV'] = port_data['RatioInNV'].fillna(0)
                port_data['Industry'] = port_data['Industry'].fillna('其他')
                data_use = port_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['RatioInNV'].sum())
                data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
                data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0).reset_index()
                data_use = data_use.sort_values('ReportDate')
                if industry_standard == 'zz':
                    for other in ['其他-港股', '其他-科创板', '其他']:
                        industry_change = data_use.iloc[:, 1:].columns
                        if other in industry_change:
                            industry_change = list(industry_change[~np.isin(industry_change, [other])]) + [other]
                        data_use = data_use[['ReportDate'] + list(industry_change)]
            else:
                data_use = pd.DataFrame()

            result[i] = data_use
            i += 1

    return result


# 十大重仓股
# def max_stocks_for_portfolio(request_id, type, fund_codes, w_list, end_date):
#     """
#
#     Parameters
#     ----------
#     request_id
#     type
#     fund_codes
#     w_list
#     end_date
#
#     Returns
#     -------
#
#     """
#     fund_codes, codes_all = get_main_inner_code(fund_codes)  # 获取MainCode对应的InnerCode，以及InnerCode的对应关系
#     sub_port = len(w_list)
#
#     portfolio = pd.DataFrame({'InnerCode': fund_codes})
#     for i in np.arange(sub_port):
#         portfolio[i] = w_list[i]  # portfolio第1列为InnerCode，其余列为子组合基金对应的权重
#     # 以下模块获取组合中的QDII和非QDII基金
#     fund_types = fund_type.get_first_class_fund_type(fund_codes)  # 根据InnerCode获取基金类型
#     portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')  # 将组合权重与基金类型合并
#     non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII']  # 得到组合中的非QDII基金
#     non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()  # 得到组合中的非QDII基金的InnerCode
#     qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII']['InnerCode'].tolist()  # 得到组合中的QDII基金
#     qdii_portfolio = portfolio[portfolio['first_class_type'] == 'QDII']  # 得到组合中的QDII基金的InnerCode
#     # 以下模块获取非QDII基金的前十大重仓股票
#     port_all = pd.DataFrame()
#     if len(non_qdii_codes) > 0:
#         for code in non_qdii_codes:
#             temp = single_fund_port(code, end_date, end_date, MF_ksp)  # 获取单只基金在end_date的前十大重仓股票
#             port_all = port_all.append(temp)  # port_all中InnerCode为基金代码，StockInnerCode为前十大重仓股InnerCode
#
#     if len(qdii_codes) > 0:
#         qdii_keys_stocks, qdii_chinames = get_key_stocks_for_qdii_portfolio(qdii_codes, end_date)
#
#     result_all = dict({})
#     funds_hold_top10_all = dict({})
#
#
#     if not port_all.empty:
#         stock_data = LC_ei.get_stock_name(port_all['StockInnerCode'])
#         # 根据非QDII基金前十大重仓股中所有股票的InnerCode获取证券简称，支持SecuMain和HK_SecuMain
#         qdii_keys_stocks, qdii_chinames = get_key_stocks_for_qdii_portfolio(qdii_codes, end_date)
#         for i in np.arange(sub_port):
#             data_use = calculate_top10_stocks_for_non_qdii_portfolio(port_all, non_qdii_portfolio, stock_data, i)
#             if len(qdii_codes) > 0:
#                 sub_qdii_keys_stocks = calculate_top10_stocks_for_qdii_portfolio(qdii_keys_stocks, qdii_portfolio,
#                                                                                  qdii_chinames, i)
#                 # 以下模块将QDII基金和非QDII基金的前十大重仓股合起来，确定最终的前十大重仓股
#                 data_use = data_use.append(sub_qdii_keys_stocks)
#                 data_use = data_use.groupby(['ChiNameAbbr'])['ratio_in_nv'].sum()
#                 data_use = data_use.reset_index()
#                 data_use = data_use[data_use['ratio_in_nv'] != 0]
#                 data_use = data_use.sort_values('ratio_in_nv', ascending=False)
#             data_use = data_use.iloc[0:10].reset_index(level=0, drop=True)
#             top10_stocks = data_use['SecuCode'].tolist()
#             funds_hold_top10 = sub_port_data[sub_port_data['SecuCode'].isin(top10_stocks)]
#             fund_num = funds_hold_top10.groupby('SecuCode')['InnerCode'].count().reset_index()
#             fund_num = fund_num.rename(columns={'InnerCode': 'fund_num'})
#             funds_hold_top10 = funds_hold_top10[['InnerCode', 'SecuCode']].reset_index(level=0, drop=True)
#             funds_hold_top10 = pd.merge(funds_hold_top10, codes_all, on='InnerCode', how='left')
#             data_use = pd.merge(data_use, fund_num, on='SecuCode', how='left')
#             if not data_use.empty:
#                 result_all[int(i)] = data_use
#                 funds_hold_top10_all[int(i)] = funds_hold_top10
#             else:
#                 result_all[int(i)] = pd.DataFrame()
#                 funds_hold_top10_all[int(i)] = pd.DataFrame()
#     elif port_all.empty and len(qdii_codes) > 0:
# #        qdii_keys_stocks = MF_qdiiport.get_qdii_key_stock(qdii_codes, end_date)
#         qdii_keys_stocks = MF_qdiiport.get_qd_funds_key_stock(qdii_codes, end_date, end_date)
#         qdii_keys_stocks = qdii_keys_stocks[['fundcode', 'SecuCode', 'ChiNameAbbr', 'RatioInNV', 'InnerCode']]
#         qdii_keys_stocks = qdii_keys_stocks.rename(columns={'fundcode': 'InnerCode',
#                                                             'ChiNameAbbr': 'SecuName',
#                                                             'InnerCode': 'StockInnerCode'})
#
#         qdii_keys_stocks1 = qdii_keys_stocks[~qdii_keys_stocks['StockInnerCode'].isnull()]
#         qdii_keys_stocks2 = qdii_keys_stocks[qdii_keys_stocks['StockInnerCode'].isnull()]
#         qdii_chinames1 = qdii_keys_stocks1.drop_duplicates(subset=['StockInnerCode'], keep='first')
#         qdii_chinames = qdii_chinames1.append(qdii_keys_stocks2)
#         for i in np.arange(sub_port):
#             sub_qdii_keys_stocks = pd.merge(qdii_keys_stocks, qdii_portfolio[['InnerCode', i]],
#                                             on='InnerCode', how='left')
#             sub_qdii_keys_stocks['ratio_in_nv'] = sub_qdii_keys_stocks['RatioInNV'] * sub_qdii_keys_stocks[i]
#             sub_qdii_keys_stocks = sub_qdii_keys_stocks[sub_qdii_keys_stocks['ratio_in_nv'] != 0]
#
#
#             if not sub_qdii_keys_stocks.empty:
#                 sub_qdii_keys_stocks = sub_qdii_keys_stocks.drop(['RatioInNV', i], axis=1)
#                 sub_qdii_keys_stocks_all = sub_qdii_keys_stocks.copy()
#                 sub_qdii_keys_stocks1 = sub_qdii_keys_stocks[~sub_qdii_keys_stocks['StockInnerCode'].isnull()]
#                 sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1.groupby(['StockInnerCode']) \
#                     ['ratio_in_nv'].sum().reset_index()
#                 sub_qdii_keys_stocks1 = pd.merge(sub_qdii_keys_stocks1, qdii_chinames,
#                                                  on='StockInnerCode', how='left')
#                 sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1.rename(columns={'SecuName': 'ChiNameAbbr'})
#                 sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1[['ChiNameAbbr', 'ratio_in_nv']]
#                 sub_qdii_keys_stocks2 = sub_qdii_keys_stocks[sub_qdii_keys_stocks['StockInnerCode'].isnull()]
#
#                 sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2.groupby(['SecuCode']) \
#                     ['ratio_in_nv'].sum().reset_index()
#                 sub_qdii_keys_stocks2 = pd.merge(sub_qdii_keys_stocks2, qdii_chinames, on='SecuCode',
#                                                  how='left')
#                 sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2.rename(columns={'SecuName': 'ChiNameAbbr'})
#                 sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2[['ChiNameAbbr', 'ratio_in_nv']]
#                 sub_qdii_keys_stocks = sub_qdii_keys_stocks1.append(sub_qdii_keys_stocks2)
#                 sub_qdii_keys_stocks = sub_qdii_keys_stocks.sort_values(by='ratio_in_nv', ascending=False)
#
#                 data_use = sub_qdii_keys_stocks.iloc[0: 10].reset_index(level=0, drop=True)
#                 top10_stocks = data_use['SecuCode'].tolist()
#                 funds_hold_top10 = sub_qdii_keys_stocks_all[sub_qdii_keys_stocks_all['SecuCode'].isin(top10_stocks)]
#                 fund_num = funds_hold_top10.groupby('SecuCode')['InnerCode'].count().reset_index()
#                 fund_num = fund_num.rename(columns={'InnerCode': 'fund_num'})
#                 funds_hold_top10 = funds_hold_top10[['InnerCode', 'SecuCode']].reset_index(level=0, drop=True)
#                 funds_hold_top10 = pd.merge(funds_hold_top10, codes_all, on='InnerCode', how='left')
#                 data_use = pd.merge(data_use, fund_num, on='SecuCode', how='left')
#             else:
#                 data_use = pd.DataFrame()
#                 funds_hold_top10 = pd.DataFrame()
#             result_all[int(i)] = data_use
#             funds_hold_top10_all[int(i)] = funds_hold_top10
#     result = {'result_all': result_all,
#               'funds_hold_top10_all': funds_hold_top10_all}
#     return result


# def calculate_top10_stocks_for_non_qdii_portfolio(port_all, non_qdii_portfolio, stock_data, i):
#     sub_port_data = pd.merge(port_all, non_qdii_portfolio[['InnerCode', i]], on='InnerCode', how='inner')
#     # 将非QDII基金的前十大重仓股的df与非QDII基金在组合中的权重df根据基金InnerCode进行合并，得到sub_port_data
#     # sub_port_data的InnerCode为基金InnerCode, ReportDate为季报日期，StockInnerCode为前十重仓股InnerCode，
#     # RatioInNV为前十大重仓股在基金中的权重，i为基金在组合中的权重
#     sub_port_data['RatioInNV'] *= sub_port_data[i]  # 计算前十大重仓股在基金组合中的权重
#     sub_port_data = pd.merge(sub_port_data, stock_data, on='StockInnerCode', how='inner')  # 合并股票代码和简称
#     data_use = sub_port_data.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: x['RatioInNV'].sum())
#     # 计算前十大重仓股在组合中的权重
#     data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
#     data_use = data_use.sort_values('ratio_in_nv', ascending=False)  # 按权重从大到小排序
#
#     return data_use


# def get_key_stocks_for_qdii_portfolio(qdii_codes, end_date):
#     qdii_keys_stocks = MF_qdiiport.get_qd_funds_key_stock(qdii_codes, end_date, end_date)
#     # 获取QDII基金的前十大重仓股
#     qdii_keys_stocks = qdii_keys_stocks[['fundcode', 'SecuCode', 'ChiNameAbbr', 'RatioInNV', 'InnerCode']]
#     qdii_keys_stocks = qdii_keys_stocks.rename(columns={'fundcode': 'InnerCode',
#
#                                                         'InnerCode': 'StockInnerCode'
#                                                         })
#     qdii_keys_stocks1 = qdii_keys_stocks[~qdii_keys_stocks['StockInnerCode'].isnull()]
#     # 前十大重仓股有InnerCode的股票
#     qdii_keys_stocks2 = qdii_keys_stocks[qdii_keys_stocks['StockInnerCode'].isnull()]
#     # 前十大重仓股没有InnerCode的股票
#     qdii_chinames1 = qdii_keys_stocks1.drop_duplicates(subset=['StockInnerCode'], keep='first')
#     # 有StockInnerCode的股票的中文简称
#     qdii_chinames = qdii_chinames1.append(qdii_keys_stocks2)  # QDII前十大重仓股的信息
#
#     return qdii_keys_stocks, qdii_chinames


# def calculate_top10_stocks_for_qdii_portfolio(qdii_keys_stocks, qdii_portfolio, qdii_chinames, i):
#     sub_qdii_keys_stocks = pd.merge(qdii_keys_stocks, qdii_portfolio[['InnerCode', i]],
#                                     on='InnerCode', how='left')
#     # 将QDII基金的前十大重仓股的df与QDII基金在组合中的权重df根据基金InnerCode进行合并，得到sub_qdii_keys_stocks
#     sub_qdii_keys_stocks['ratio_in_nv'] = sub_qdii_keys_stocks['RatioInNV'] * sub_qdii_keys_stocks[i]
#     # 计算QDII基金的前十大重仓股在基金组合中的权重
#     sub_qdii_keys_stocks = sub_qdii_keys_stocks[sub_qdii_keys_stocks['ratio_in_nv'] != 0]
#     sub_qdii_keys_stocks = sub_qdii_keys_stocks.drop(['RatioInNV', i], axis=1)
#     if not sub_qdii_keys_stocks.empty:
#         # 以下模块计算有StockInnerCode的QDII股票的中文简称和在基金组合中的权重
#         sub_qdii_keys_stocks1 = sub_qdii_keys_stocks[~sub_qdii_keys_stocks['StockInnerCode'].isnull()]
#         sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1.groupby(['StockInnerCode']) \
#             ['ratio_in_nv'].sum().reset_index()
#         sub_qdii_keys_stocks1 = pd.merge(sub_qdii_keys_stocks1, qdii_chinames,
#                                          on='StockInnerCode', how='left')
#         sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1.rename(columns={'SecuName': 'ChiNameAbbr'})
#         sub_qdii_keys_stocks1 = sub_qdii_keys_stocks1[['ChiNameAbbr', 'ratio_in_nv']]
#         # 以下模块计算没有StockInnerCode的QDII股票的中文简称和在基金组合中的权重
#         sub_qdii_keys_stocks2 = sub_qdii_keys_stocks[sub_qdii_keys_stocks['StockInnerCode'].isnull()]
#         sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2.groupby(['SecuCode']) \
#             ['ratio_in_nv'].sum().reset_index()
#         sub_qdii_keys_stocks2 = pd.merge(sub_qdii_keys_stocks2, qdii_chinames, on='SecuCode',
#                                          how='left')
#         sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2.rename(columns={'SecuName': 'ChiNameAbbr'})
#         sub_qdii_keys_stocks2 = sub_qdii_keys_stocks2[['ChiNameAbbr', 'ratio_in_nv']]
#         sub_qdii_keys_stocks = sub_qdii_keys_stocks1.append(sub_qdii_keys_stocks2)
#     else:
#         sub_qdii_keys_stocks = pd.DataFrame(columns=['ChiNameAbbr', 'ratio_in_nv'])
#
#     return sub_qdii_keys_stocks


def get_key_stocks_for_portfolio(fund_codes, portfolio, end_date):

    # 以下模块获取组合中的QDII和非QDII基金
    fund_types = fund_type.get_first_class_fund_type(fund_codes)  # 根据InnerCode获取基金类型
    portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')  # 将组合权重与基金类型合并
    non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII基金']  # 得到组合中的非QDII基金
    non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()  # 得到组合中的非QDII基金的InnerCode
    qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII基金']['InnerCode'].tolist()  # 得到组合中的QDII基金
    qdii_portfolio = portfolio[portfolio['first_class_type'] == 'QDII基金']  # 得到组合中的QDII基金的InnerCode

    non_qdii_key_stocks = pd.DataFrame()
    if len(non_qdii_codes) > 0:
        for code in non_qdii_codes:
            temp = single_fund_port(code, end_date, end_date, MF_ksp)  # 获取单只基金在end_date的前十大重仓股票
            temp = temp.groupby(['InnerCode', 'ReportDate', 'StockInnerCode'])['RatioInNV'].sum().reset_index()
            temp = temp.iloc[0:10]
            non_qdii_key_stocks = non_qdii_key_stocks.append(
                temp)  # port_all中InnerCode为基金代码，StockInnerCode为前十大重仓股InnerCode
    if not non_qdii_key_stocks.empty:
        stock_data = LC_ei.get_stock_name(non_qdii_key_stocks['StockInnerCode'])
        non_qdii_key_stocks = pd.merge(non_qdii_key_stocks, stock_data, on='StockInnerCode', how='left')
        non_qdii_key_stocks = non_qdii_key_stocks.drop('ReportDate', axis=1)

    if len(qdii_codes) > 0:
        qdii_key_stocks = get_key_assets_for_qdii_portfolio(qdii_codes, end_date, asset_type='stock')
    else:
        qdii_key_stocks = pd.DataFrame()

    key_stocks = non_qdii_key_stocks.append(qdii_key_stocks)
    if key_stocks.empty:
        key_stocks = pd.DataFrame(columns=['InnerCode', 'StockInnerCode', 'RatioInNV', 'SecuCode', 'ChiNameAbbr'])
    key_stocks = key_stocks.sort_values(by=['InnerCode', 'SecuCode'])

    return key_stocks


def get_top_assets_for_portfolio(key_assets, portfolio, i, codes_all, top_num):
    sub_port_data = pd.merge(key_assets, portfolio[['InnerCode', i]], on='InnerCode', how='inner')
    # 将基金的前十大重仓股的df与基金在组合中的权重df根据基金InnerCode进行合并，得到sub_port_data
    # sub_port_data的InnerCode为基金InnerCode, ReportDate为季报日期，StockInnerCode为前十重仓股InnerCode，
    # RatioInNV为前十大重仓股在基金中的权重，i为基金在组合中的权重
    sub_port_data['RatioInNV'] *= sub_port_data[i]  # 计算前十大重仓股在基金组合中的权重

    data_use = sub_port_data.groupby(['SecuCode', 'StockInnerCode', 'ChiNameAbbr']).apply(lambda x: x['RatioInNV'].sum())
    # 计算前十大重仓股在组合中的权重
    data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
    data_use = data_use.sort_values('ratio_in_nv', ascending=False)  # 按权重从大到小排序

    if data_use.empty:
        data_use = pd.DataFrame(columns=['SecuCode', 'StockInnerCode', 'ChiNameAbbr', 'ratio_in_nv', 'fund_num'])
        funds_hold_top = pd.DataFrame(columns=['InnerCode', 'SecuCode', 'temp_code'])
        return data_use, funds_hold_top
    data_use = data_use.iloc[0:top_num].reset_index(level=0, drop=True)
    top_assets = data_use['SecuCode'].tolist()
    funds_hold_top = key_assets[key_assets['SecuCode'].isin(top_assets)]
    fund_num = funds_hold_top.groupby('SecuCode')['InnerCode'].count().reset_index()
    fund_num = fund_num.rename(columns={'InnerCode': 'fund_num'})
    funds_hold_top = funds_hold_top[['InnerCode', 'SecuCode']].reset_index(level=0, drop=True)

    funds_hold_top = pd.merge(funds_hold_top, codes_all, on='InnerCode', how='left')
    data_use = pd.merge(data_use, fund_num, on='SecuCode', how='left')

    return data_use, funds_hold_top


def max_stocks_for_portfolio(request_id, type, fund_codes, w_list, end_date):

    fund_info = get_fund_secucodes(fund_codes)
    fund_codes, codes_all = get_main_inner_code(fund_codes)  # 获取MainCode对应的InnerCode，以及InnerCode的对应关系
    sub_port = len(w_list)
    portfolio = pd.DataFrame({'InnerCode': fund_codes})
    for i in np.arange(sub_port):
        portfolio[i] = w_list[i]  # portfolio第1列为InnerCode，其余列为子组合基金对应的权重

    key_stocks = get_key_stocks_for_portfolio(fund_codes, portfolio, end_date)

    result_all = dict({})
    funds_hold_top_assets = dict({})

    for i in np.arange(sub_port):
        data_use, funds_hold_top = get_top_assets_for_portfolio(key_stocks, portfolio, i,
                                                                  codes_all, top_num=10)
        funds_hold_top = funds_hold_top.drop('InnerCode', axis=1)
        funds_hold_top = pd.merge(funds_hold_top, fund_info[['InnerCode', 'SecuAbbr']],
                                    left_on='temp_code', right_on='InnerCode', how='left')
        funds_hold_top = funds_hold_top.drop_duplicates(subset=['SecuCode', 'InnerCode'], keep='first')
        if not data_use.empty:
            result_all[int(i)] = data_use
            funds_hold_top_assets[int(i)] = funds_hold_top
        else:
            result_all[int(i)] = pd.DataFrame()
            funds_hold_top_assets[int(i)] = pd.DataFrame()

    for i in np.arange(sub_port):
        data_use_by_port = result_all[int(i)]

        if not data_use_by_port.empty:
            all_ratio = data_use_by_port['ratio_in_nv'].sum()
            stock_return = get_stock_return(data_use_by_port['StockInnerCode'].to_list())
            data_use_by_port = data_use_by_port.merge(stock_return[['InnerCode', 'return_12']],
                                                      left_on='StockInnerCode', right_on='InnerCode', how='left')

            # 取PE
            stock_ratio = get_stock_ratio(data_use_by_port['StockInnerCode'].to_list())
            data_use_by_port = data_use_by_port.merge(stock_ratio[['InnerCode', 'PE']],
                                                      on='InnerCode', how='left')

            # 取行业
            kcstock_industry = get_kcshares_industry(data_use_by_port['StockInnerCode'].to_list(), 'sw')
            hstock_industry = get_hshares_industry(data_use_by_port['StockInnerCode'].to_list(), 'sw')
            astock_industry = get_astock_industry(data_use_by_port['StockInnerCode'].to_list(), 'sw')
            stock_industry = pd.concat([astock_industry, kcstock_industry, hstock_industry])
            data_use_by_port = data_use_by_port.merge(stock_industry, on='InnerCode', how='left')

            data_use_by_port = data_use_by_port.drop(['StockInnerCode', 'InnerCode'], axis=1)
            data_use0 = pd.DataFrame([['--', '--', all_ratio, '--', '--', '--', '--']],
                                     columns=data_use_by_port.columns)
            data_use_by_port = data_use_by_port.append(data_use0)

            result_all[int(i)] = data_use_by_port

    result = {'result_all': result_all,
              'funds_hold_top10_all': funds_hold_top_assets}

    return result


def get_key_assets_for_qdii_portfolio(qdii_codes, end_date, asset_type):
    if asset_type == 'stock':
        qdii_keys_assets = MF_qdiiport.get_qd_funds_key_stock(qdii_codes, end_date, end_date)
        qdii_keys_assets = qdii_keys_assets[['fundcode', 'SecuCode', 'ChiNameAbbr', 'RatioInNV', 'InnerCode']]
        qdii_keys_assets = qdii_keys_assets.rename(columns={'fundcode': 'InnerCode',

                                                            'InnerCode': 'StockInnerCode'
                                                            })
        # qdii_keys_assets1 = qdii_keys_assets[~qdii_keys_assets['StockInnerCode'].isnull()]
        # # 前十大重仓股有InnerCode的股票
        # qdii_keys_assets2 = qdii_keys_assets[qdii_keys_assets['StockInnerCode'].isnull()]
        # # 前十大重仓股没有InnerCode的股票
        # qdii_chinames1 = qdii_keys_assets1.drop_duplicates(subset=['StockInnerCode'], keep='first')
        # # 有StockInnerCode的股票的中文简称
        # qdii_chinames = qdii_chinames1.append(qdii_keys_assets2)  # QDII前十大重仓股的信息
    elif asset_type == 'bond':
        qdii_keys_assets = MF_qdiiport.get_qdii_key_bond(qdii_codes, end_date)
        qdii_keys_assets = qdii_keys_assets.rename(columns={'SecuName': 'ChiNameAbbr'})

    # 获取QDII基金的前十大重仓股


    return qdii_keys_assets


def get_key_bonds_for_portfolio(fund_codes, portfolio, end_date):
    # 以下模块获取组合中的QDII和非QDII基金
    fund_types = fund_type.get_first_class_fund_type(fund_codes)  # 根据InnerCode获取基金类型
    portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')  # 将组合权重与基金类型合并
    non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII基金']  # 得到组合中的非QDII基金
    non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()  # 得到组合中的非QDII基金的InnerCode
    qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII基金']['InnerCode'].tolist()  # 得到组合中的QDII基金
    qdii_portfolio = portfolio[portfolio['first_class_type'] == 'QDII基金']  # 得到组合中的QDII基金的InnerCode

    non_qdii_key_bonds = pd.DataFrame()
    if len(non_qdii_codes) > 0:
        for code in non_qdii_codes:
            temp = single_fund_port(code, end_date, end_date, MF_bpd)
            non_qdii_key_bonds = non_qdii_key_bonds.append(temp)

    if not non_qdii_key_bonds.empty:
        bond_data = LC_ei.get_stock_name(non_qdii_key_bonds['StockInnerCode'])
        non_qdii_key_bonds = pd.merge(non_qdii_key_bonds, bond_data, on='StockInnerCode', how='left')
        non_qdii_key_bonds = non_qdii_key_bonds.drop('ReportDate', axis=1)
        
    if len(qdii_codes) > 0:
        qdii_key_bonds = get_key_assets_for_qdii_portfolio(qdii_codes, end_date, asset_type='bond')
    else:
        qdii_key_bonds = pd.DataFrame()

    key_bonds = non_qdii_key_bonds.append(qdii_key_bonds)
    if key_bonds.empty:
        key_bonds = pd.DataFrame(columns=['InnerCode', 'StockInnerCode', 'RatioInNV', 'SecuCode', 'ChiNameAbbr'])
    key_bonds = key_bonds.sort_values(by=['InnerCode', 'SecuCode'])
    
    return key_bonds


# 五大重仓债券
# def max_bonds_for_portfolio(request_id, type, fund_codes, w_list, end_date):
#     fund_codes, codes_all = get_main_inner_code(fund_codes)
#     sub_port = len(w_list)
#
#     portfolio = pd.DataFrame({'InnerCode': fund_codes})
#     for i in np.arange(sub_port):
#         portfolio[i] = w_list[i]
#
#     fund_types = fund_type.get_first_class_fund_type(fund_codes)
#     portfolio = pd.merge(portfolio, fund_types, on='InnerCode', how='left')
#     non_qdii_portfolio = portfolio[portfolio['first_class_type'] != 'QDII']
#     non_qdii_codes = non_qdii_portfolio['InnerCode'].tolist()
#     qdii_codes = portfolio[portfolio['first_class_type'] == 'QDII']['InnerCode'].tolist()
#     qdii_portfolio = portfolio[portfolio['first_class_type'] == 'QDII']
#
#     port_all = pd.DataFrame()
#     if len(non_qdii_codes) > 0:
#         for code in non_qdii_codes:
#             temp = single_fund_port(code, end_date, end_date, MF_bpd)
#             port_all = port_all.append(temp)
#
#     result_all = dict({})
#     funds_hold_top5_all = dict({})
#     if not port_all.empty:
#         stock_data = LC_ei.get_stock_name(port_all['StockInnerCode'])
#         for i in np.arange(sub_port):
#             sub_port_data = pd.merge(port_all, non_qdii_portfolio[['InnerCode', i]], on='InnerCode', how='inner')
#             sub_port_data['RatioInNV'] *= sub_port_data[i]
#             sub_port_data = pd.merge(sub_port_data, stock_data, on='StockInnerCode', how='inner')
#             data_use = sub_port_data.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: x['RatioInNV'].sum())
#             data_use = pd.DataFrame(data_use, columns=['ratio_in_nv']).reset_index()
#             data_use = data_use.sort_values('ratio_in_nv', ascending=False)
#             if len(qdii_codes) > 0:
#                 qdii_keys_bonds = MF_qdiiport.get_qdii_key_bond(qdii_codes, end_date)
#                 sub_qdii_keys_bonds = pd.merge(qdii_keys_bonds, qdii_portfolio[['InnerCode', i]],
#                                                on='InnerCode', how='left')
#                 sub_qdii_keys_bonds['ratio_in_nv'] = sub_qdii_keys_bonds['RatioInNV'] * sub_qdii_keys_bonds[i]
#                 sub_qdii_keys_bonds = sub_qdii_keys_bonds[sub_qdii_keys_bonds['ratio_in_nv'] != 0]
#                 if not sub_qdii_keys_bonds.empty:
#                     sub_qdii_keys_bonds = sub_qdii_keys_bonds.drop(['RatioInNV', i], axis=1)
#                     sub_qdii_keys_bonds = sub_qdii_keys_bonds.groupby(['SecuCode', 'SecuName']) \
#                         ['ratio_in_nv'].sum().reset_index()
#                     sub_qdii_keys_bonds = sub_qdii_keys_bonds.rename(columns={'SecuName': 'ChiNameAbbr'})
#                 else:
#                     sub_qdii_keys_bonds = pd.DataFrame(columns=['SecuCode', 'ChiNameAbbr', 'ratio_in_nv'])
#
#                 data_use = data_use.append(sub_qdii_keys_bonds)
#                 data_use = data_use[data_use['ratio_in_nv'] != 0]
#                 data_use = data_use.sort_values('ratio_in_nv', ascending=False)
#             data_use = data_use.iloc[0:5].reset_index(level=0, drop=True)
#             top5_bonds = data_use['SecuCode'].tolist()
#             funds_hold_top5 = sub_port_data[sub_port_data['SecuCode'].isin(top5_bonds)]
#             fund_num = funds_hold_top5.groupby('SecuCode')['InnerCode'].count().reset_index()
#             fund_num = fund_num.rename(columns={'InnerCode': 'fund_num'})
#             funds_hold_top5 = funds_hold_top5[['InnerCode', 'SecuCode']].reset_index(level=0, drop=True)
#             funds_hold_top5 = pd.merge(funds_hold_top5, codes_all, on='InnerCode', how='left')
#             data_use = pd.merge(data_use, fund_num, on='SecuCode', how='left')
#             if not data_use.empty:
#                 result_all[int(i)] = data_use
#                 funds_hold_top5_all[int(i)] = funds_hold_top5
#             else:
#                 result_all[int(i)] = pd.DataFrame()
#                 funds_hold_top5_all[int(i)] = pd.DataFrame()
#     elif port_all.empty and len(qdii_codes) > 0:
#         qdii_keys_bonds = MF_qdiiport.get_qdii_key_bond(qdii_codes, end_date)
#         for i in np.arange(sub_port):
#             sub_qdii_keys_bonds = pd.merge(qdii_keys_bonds, qdii_portfolio[['InnerCode', i]],
#                                             on='InnerCode', how='left')
#             sub_qdii_keys_bonds['ratio_in_nv'] = sub_qdii_keys_bonds['RatioInNV'] * sub_qdii_keys_bonds[i]
#             sub_qdii_keys_bonds = sub_qdii_keys_bonds[sub_qdii_keys_bonds['ratio_in_nv'] != 0]
#             if not sub_qdii_keys_bonds.empty:
#
#                 sub_qdii_keys_bonds = sub_qdii_keys_bonds.drop(['RatioInNV', i], axis=1)
#                 sub_qdii_keys_bonds_all = sub_qdii_keys_bonds.copy()
#                 sub_qdii_keys_bonds = sub_qdii_keys_bonds.groupby(['SecuCode', 'SecuName']) \
#                     ['ratio_in_nv'].sum().reset_index()
#                 sub_qdii_keys_bonds = sub_qdii_keys_bonds.rename(columns={'SecuName': 'ChiNameAbbr'})
#                 sub_qdii_keys_bonds = sub_qdii_keys_bonds.sort_values(by='ratio_in_nv', ascending=False)
#                 data_use = sub_qdii_keys_bonds.iloc[0: 5].reset_index(level=0, drop=True)
#
#                 top5_bonds = data_use['SecuCode'].tolist()
#                 funds_hold_top5 = sub_qdii_keys_bonds_all[sub_qdii_keys_bonds_all['SecuCode'].isin(top5_bonds)]
#                 fund_num = funds_hold_top5.groupby('SecuCode')['InnerCode'].count().reset_index()
#                 fund_num = fund_num.rename(columns={'InnerCode': 'fund_num'})
#                 funds_hold_top5 = funds_hold_top5[['InnerCode', 'SecuCode']].reset_index(level=0, drop=True)
#                 funds_hold_top5 = pd.merge(funds_hold_top5, codes_all, on='InnerCode', how='left')
#                 data_use = pd.merge(data_use, fund_num, on='SecuCode', how='left')
#
#             else:
#                 data_use = pd.DataFrame()
#                 funds_hold_top5 = pd.DataFrame()
#             result_all[int(i)] = data_use
#             funds_hold_top5_all[int(i)] = funds_hold_top5
#     result = {'result_all': result_all,
#               'funds_hold_top5_all': funds_hold_top5_all}
#     return result


# 五大重仓债券
def max_bonds_for_portfolio(request_id, type, fund_codes, w_list, end_date):
    fund_info = get_fund_secucodes(fund_codes)
    fund_codes, codes_all = get_main_inner_code(fund_codes)  # 获取MainCode对应的InnerCode，以及InnerCode的对应关系
    sub_port = len(w_list)
    portfolio = pd.DataFrame({'InnerCode': fund_codes})
    for i in np.arange(sub_port):
        portfolio[i] = w_list[i]  # portfolio第1列为InnerCode，其余列为子组合基金对应的权重

    key_bonds = get_key_bonds_for_portfolio(fund_codes, portfolio, end_date)

    result_all = dict({})
    funds_hold_top_assets = dict({})

    for i in np.arange(sub_port):
        data_use, funds_hold_top = get_top_assets_for_portfolio(key_bonds, portfolio, i,
                                                                  codes_all, top_num=5)
        funds_hold_top = funds_hold_top.drop('InnerCode', axis=1)
        funds_hold_top = pd.merge(funds_hold_top, fund_info[['InnerCode', 'SecuAbbr']],
                                    left_on='temp_code', right_on='InnerCode', how='left')
        funds_hold_top = funds_hold_top.drop_duplicates(subset=['SecuCode', 'InnerCode'], keep='first')
        if not data_use.empty:
            result_all[int(i)] = data_use
            funds_hold_top_assets[int(i)] = funds_hold_top
        else:
            result_all[int(i)] = pd.DataFrame()
            funds_hold_top_assets[int(i)] = pd.DataFrame()

    for i in np.arange(sub_port):
        data_use_by_port = result_all[int(i)]
        if not data_use_by_port.empty:
            data_use_by_port = data_use_by_port.drop(['StockInnerCode'], axis=1)
            all_ratio = data_use_by_port['ratio_in_nv'].sum()
            data_use0 = pd.DataFrame([['--', '--', all_ratio, '--']],
                                     columns=data_use_by_port.columns)
            data_use_by_port = data_use_by_port.append(data_use0)

            result_all[int(i)] = data_use_by_port

    result = {'result_all': result_all,
              'funds_hold_top5_all': funds_hold_top_assets}

    return result

    
# 债券资产分布
def bonds_distribution_for_portfolio(
        request_id, type, fund_codes, w_list, end_date, dis_type, rating_type=0):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    asset_all = pd.DataFrame()
    if dis_type == 'kind':
        for code in set(fund_codes):
            temp = single_fund_port(code, end_date, end_date, MF_bps)
            asset_all = asset_all.append(temp)
        if len(asset_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            asset_data = pd.merge(asset_all, temp, on='InnerCode', how='inner')
            asset_data['RatioInNV'] = asset_data['RatioInNV'] * asset_data['weight']
            asset_data = asset_data[asset_data['RatioInNV'] != 0]
            if not asset_data.empty:
                asset_data = asset_data.groupby('BondType').apply(lambda x: x['RatioInNV'].sum())
                asset_data = pd.DataFrame(asset_data, columns=['ratio_in_total']).reset_index()
                asset_data = asset_data.sort_values(by='ratio_in_total', ascending=False)
            else:
                asset_data = pd.DataFrame()
            result[i] = asset_data
            i += 1
        return result
    else:
        for code in set(fund_codes):
            temp = single_fund_port(code, end_date, end_date, MF_bcg, rating_type)
            asset_all = asset_all.append(temp)
        if len(asset_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            asset_data = pd.merge(asset_all, temp, on='InnerCode', how='inner')
            asset_data['RatioInNV'] = asset_data['RatioInNV'] * asset_data['weight']
            asset_data = asset_data[asset_data['RatioInNV'] != 0]
            if not asset_data.empty:
                asset_data = asset_data.groupby('BondType').apply(lambda x: x['RatioInNV'].sum())
                asset_data = pd.DataFrame(asset_data, columns=['ratio_in_total']).reset_index()
                asset_data = asset_data.sort_values(by='ratio_in_total', ascending=False)
            else:
                asset_data = pd.DataFrame()
            result[i] = asset_data
            i += 1
        return result


# 债券资产分布变化
def bonds_distribution_for_portfolio_change(
        request_id, type, fund_codes, w_list, begin_date, end_date, dis_type, rating_type=0):
    fund_codes, codes_all = get_main_inner_code(fund_codes)
    asset_all = pd.DataFrame()
    if dis_type == 'kind':
        for code in set(fund_codes):
            temp = single_fund_port(code, begin_date, end_date, MF_bps)
            asset_all = asset_all.append(temp)
        if len(asset_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            asset_data = pd.merge(asset_all, temp, on='InnerCode', how='inner')
            asset_data['RatioInNV'] = asset_data['RatioInNV'] * asset_data['weight']
            asset_data = asset_data[asset_data['RatioInNV'] != 0]
            if not asset_data.empty:
                asset_data = asset_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['RatioInNV'].sum())
                asset_data = pd.DataFrame(asset_data, columns=['ratio_in_total']).reset_index().sort_values('ReportDate')
                asset_data = asset_data.pivot_table('ratio_in_total', 'ReportDate', 'BondType', fill_value=0)
                asset_data.reset_index(inplace=True)
            else:
                asset_data = pd.DataFrame()
            result[i] = asset_data
            i += 1
        return result
    else:
        for code in set(fund_codes):
            temp = single_fund_port(code, begin_date, end_date, MF_bcg, rating_type)
            asset_all = asset_all.append(temp)
        if len(asset_all) == 0:
            return pd.DataFrame()
        result = dict({})
        i = 0
        for weight in w_list:
            temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
            asset_data = pd.merge(asset_all, temp, on='InnerCode', how='inner')
            asset_data['RatioInNV'] = asset_data['RatioInNV'] * asset_data['weight']
            asset_data = asset_data[asset_data['RatioInNV'] != 0]
            if not asset_data.empty:
                asset_data = asset_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['RatioInNV'].sum())
                asset_data = pd.DataFrame(asset_data, columns=['ratio_in_total']).reset_index().sort_values('ReportDate')
                asset_data = asset_data.pivot_table('ratio_in_total', 'ReportDate', 'BondType', fill_value=0)
                asset_data.reset_index(inplace=True)
            else:
                asset_data = pd.DataFrame()
            result[i] = asset_data
            i += 1
        return result


def get_monthly_return(data, frequency):
    data_use = data.copy()
    data_use.index = data_use.TradingDay
    del data_use['TradingDay']
    result = data_use.resample(frequency).apply(
        lambda x: (x + 1).cumprod().iloc[-1] - 1 if len(x) > 0 else np.nan)

    return result.dropna()


def cal_cvx_optimal(port_ret, factor):
    """
    minimize    (1/2)*x'*P*x + q'*x
    subject to  G*x <= h
                A*x = b.

    q is an n x 1 dense 'd' matrix.
    G is an m x n dense or sparse 'd' matrix.
    h is an m x 1 dense 'd' matrix.
    A is a p x n dense or sparse 'd' matrix.
    b is a p x 1 dense 'd' matrix or None.
    """
    n = factor.shape[1]

    g = matrix(0.0, (n, n))
    g[::n + 1] = -1.0
    h = matrix(0.0, (n, 1))

    a = matrix(1.0, (1, n))
    b = matrix(1.0)

    f = matrix(factor.values)
    p = f.T * f
    q = -(matrix(port_ret.values).T * f).T
    res = qp(p, q, g, h, a, b)
    #    print(res['x'])
    x = np.array(res['x']).reshape(-1)
    r_square = 1 - sum((port_ret.values - np.dot(x, factor.T))**2) / sum((port_ret - port_ret.mean())**2)
    return x, r_square


# 组合风格分析
def portfolio_style_analysis(request_id, type, fund_codes, w_list, begin_date, end_date):
    funds = fi.get_fund_secucodes(fund_codes)
    fund_secucodes = funds['SecuCode'].tolist()
    # fund_return = MF_fnv.get_nv_portfolio_analysis_use(fund_codes, begin_date, end_date)

    fund_returns = mf_return.get_funds_returns(fund_secucodes, begin_date, end_date)
    non_monetary_codes = fund_returns.SecuCode.unique().tolist()
    monetary_codes = np.setdiff1d(fund_secucodes, non_monetary_codes)
    if len(monetary_codes) > 0:
        monetary_returns = mf_mfreturn.get_monetary_fund_historical_return(fund_codes=monetary_codes, start=begin_date,
                                                                           end=end_date)
        fund_returns = fund_returns.append(monetary_returns)
    fund_returns = fund_returns.sort_values(by=['SecuCode', 'TradingDay'])
    fund_return = fund_returns.dropna()
    fund_return['fund_return'] = np.exp(fund_return['log_return']) - 1

    if len(fund_return) == 0:
        return pd.DataFrame()
    index_codes = ['399372', '399373', '399374', '399375', '399376',
                   '399377', 'H11015', 'H11002', 'H11004']
    index_data = QT_index.get_index_portfolio_analysis_use(index_codes, begin_date, end_date)
    index_data = index_data.pivot_table('r_m', 'TradingDay', 'SecuCode').reset_index()
    result = dict({})
    i = 0
    for weight in w_list:
        temp = pd.DataFrame({'InnerCode': fund_codes, 'weight': weight})
        temp = temp.merge(funds[['InnerCode', 'SecuCode']], on='InnerCode', how='left')
        data_use = pd.merge(fund_return, temp, on='SecuCode', how='inner')
        data_use = data_use.groupby('TradingDay').apply(lambda x: (x['fund_return'] * x['weight']).sum())
        data_use = pd.DataFrame(data_use, columns=['portfolio']).reset_index()
        data_use = pd.merge(data_use, index_data, on='TradingDay', how='inner').sort_values('TradingDay')
        data_use = get_monthly_return(data_use, 'W')
        weight_p, r_square = cal_cvx_optimal(data_use['portfolio'], data_use[index_codes])
        data_use = pd.DataFrame({'index_code': index_codes + ['R_square'],
                                 'weight_p': list(weight_p) + [r_square]})
        result[i] = data_use
        i += 1
    return result


# ============================压力测试============================
# 压力测试资产类别
# 【a股，港股，国债，企业债，金融债，可转债】--【a股，港股，国债，信用债，信用债，可转债】
def get_asset_type_stress_use(code_list):
    query = """select InnerCode asset, 'a股' asset_name from SecuMain 
    where InnerCode in %s""" % str(tuple(code_list)).replace(',)', ')')
    a_share = pd.read_sql(query, DbUtil.get_conn('jydb'))
    query = """select InnerCode asset, '港股' asset_name from HK_SecuMain 
        where InnerCode in %s""" % str(tuple(code_list)).replace(',)', ')')
    hk_share = pd.read_sql(query, DbUtil.get_conn('jydb'))
    bond_asset = pd.DataFrame({'asset': ['国债', '企业债', '金融债', '可转债'],
                               'asset_name': ['国债', '信用债', '信用债', '可转债']})
    return a_share.append(hk_share).append(bond_asset)


def stress_test(request_id, type, fund_code):
    fund_code, codes_all = get_main_inner_code([fund_code])[0]
    date = MF_Asset.get_max_date(fund_code, 'MF_AssetAllocation')
    stock_data = single_fund_port(fund_code, date, date, MF_ksp)
    stock_data2 = single_fund_port(fund_code, date, date, MF_spd)
    if stock_data['ReportDate'].max() == stock_data2['ReportDate'].max():
        stock_data = stock_data2
    stock_data = stock_data.groupby('StockInnerCode').apply(lambda x: x['RatioInNV'].sum())
    stock_data = pd.DataFrame(stock_data, columns=['ratio_in_nv']).reset_index()
    stock_data.columns = ['asset', 'ratio_in_nv']

    bond_data = single_fund_port(fund_code, date, date, MF_bps)
    bond_data = bond_data.groupby('BondType').apply(lambda x: x['RatioInNV'].sum())
    bond_data = pd.DataFrame(bond_data, columns=['ratio_in_nv']).reset_index()
    bond_data.columns = ['asset', 'ratio_in_nv']

    port_data = stock_data.append(bond_data)
    port_data = pd.merge(port_data, get_asset_type_stress_use(port_data['asset']), on='asset', how='inner')

    # 获取各类资产的 beta
    def get_beta(asset_list):
        data = pd.DataFrame({'asset': [2242, '国债', '企业债'],
                             'beta': [1, 0.9, 0.8]})  # 应该从beta数据库读取
        return data

    port_data = pd.merge(port_data, get_beta(port_data['asset']), on='asset', how='inner')

    port_beta = port_data.groupby('asset_name').apply(lambda x: (x['ratio_in_nv'] * x['beta']).sum())

    # 根据不同市场情景计算可能的收益 例如假设沪深300跌30% 则组合
    # r_p = -(port_beta[‘a股’] + port_beta['可转债']) * 0.3

    return port_beta


#%%
def get_stock_return(codes):
    # A股
    query = """select InnerCode, TradingDay, ChangePCTR12M / 100 return_12 from QT_Performance 
    where InnerCode in ({codes})
    and TradingDay >= '{start}'
    """.format(codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
    astock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not astock_return.empty:
        astock_return = astock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
        astock_return = astock_return.reset_index(drop=True)
    else:
        astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    # 科创板
    query = """select InnerCode, TradingDay, ChangePCTRY / 100 return_12 from LC_STIBPerformance LC
    where InnerCode in ({codes})
    and TradingDay >= '{start}'
    """.format(codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
    kcstock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not kcstock_return.empty:
        kcstock_return = kcstock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
        kcstock_return = kcstock_return.reset_index(drop=True)
    else:
        kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    # 港股
    query = """select InnerCode, TradingDay, ClosePrice, PrevClosePrice from QT_HKBefRehDQuote
    where InnerCode in ({codes}) and TradingDay >= '{start}'""".format(
        codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(years=1))
    hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not hk.empty:
        start = hk.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].min()]).reset_index(drop=True)
        end = hk.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()]).reset_index(drop=True)
        all_data = start[['InnerCode', 'TradingDay', 'PrevClosePrice']].merge(
            end[['InnerCode', 'ClosePrice']], on='InnerCode', how='outer')
        all_data = all_data.dropna()
        all_data['return_12'] = all_data['ClosePrice'] / all_data['PrevClosePrice'] - 1
        hkstock_return = all_data[['InnerCode', 'TradingDay', 'return_12']]
    else:
        hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    return pd.concat([astock_return, kcstock_return, hkstock_return])


def get_astock_industry(codes, industry_standard):
    if industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zjh':
        standard = 22
    else:            # industry_standard == 'sw'
        standard = 38
    query = """
    SELECT SM.InnerCode, LCEI.FirstIndustryName as Industry
    FROM SecuMain SM
    JOIN LC_ExgIndustry LCEI ON SM.CompanyCode = LCEI.CompanyCode
    WHERE SM.InnerCode in %s
    AND SM.SecuCategory = 1
    AND LCEI.Standard = %s
    AND LCEI.CancelDate is NULL
    """ % (str(tuple(codes)).replace(',)', ')'), standard)
    ashares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return ashares_industry


def get_kcshares_industry(codes, industry_standard):
    if industry_standard == 'zz':
        query = """
        select InnerCode, '其他-科创板' as Industry
        from SecuMain
        where InnerCode in ({InnerCode})
        and ListedSector = 7
        """.format(InnerCode=str(codes)[1:-1])
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 38
        else:                             # industry_standard == 'zjh':
            standard = 22
        query = """
        SELECT SM.InnerCode, LCSE.FirstIndustryName as Industry
        FROM SecuMain SM
        JOIN LC_STIBExgIndustry LCSE
        ON SM.CompanyCode = LCSE.CompanyCode
        WHERE SM.InnerCode in (%s)
        AND SM.ListedSector = 7
        AND LCSE.Standard = %s
        AND LCSE.CancelDate is NULL
        """ % (str(codes)[1:-1], standard)
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return kcshares_industry


def get_hshares_industry3(codes, industry_standard):
    if industry_standard == 'zz':
        query = """
        select InnerCode, '其他-港股' as IndustryName
        from HK_SecuMain
        where InnerCode in ({InnerCode})
        """.format(InnerCode=str(codes)[1:-1])
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 38
        else:                          # industry_standard == 'zjh':
            standard = 22
        query = """
        select HKSM.InnerCode, HKEI2.FirstIndustryName IndustryName
        from HK_SecuMain HKSM join HK_ExgIndustry HKEI
        on HKSM.CompanyCode = HKEI.CompanyCode
        AND HKEI.CancelDate is NULL
        and HKEI.Standard = %s
        join CT_IndustryType HKEI2
        on HKEI.IndustryNum = HKEI2.IndustryNum
        and HKEI2.IfEffected = 1
        and HKSM.InnerCode in %s
        """ % (standard, str(tuple(codes)).replace(',)', ')'))
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return hshares_industry3


# 一级代码行业名称
def get_industry_name(IndustryCodes, standard):
    query = """
    SELECT IndustryCode, IndustryName
    from HK_IndustryCategory
    where IndustryCode in ('%s')
    and Standard = %s
    """ % ("','".join(str(code) for code in IndustryCodes), standard)
    industry_name = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return industry_name


# 取三级代码，将三级代码转换成一级代码，申万三级代码的前三个字符就是一级代码
def get_hshares_industry(codes, industry_standard):
    hshares_industry3 = get_hshares_industry3(codes, industry_standard)
    if industry_standard in ['sw', 'zjh']:
        if industry_standard == 'sw':
            # hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:3] + '000')
            # stock_industry = hshares_industry3[hshares_industry3['Industry3Code'] == hshares_industry3['IndustryCode']]
            stock_industry = hshares_industry3.rename(columns={'IndustryName': 'Industry'})[
                ['InnerCode', 'Industry']].reset_index(drop=True)
        else:                  # industry_standard == 'zjh'
            standard = 22
            hshares_industry3 = hshares_industry3.rename(columns={'IndustryName': 'Industry3Name'})
            hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:1])
            IndustryCodes = hshares_industry3['IndustryCode'].unique()
            Industries = get_industry_name(IndustryCodes, standard)
            stock_industry = hshares_industry3.merge(Industries, on='IndustryCode', how='left')
            stock_industry = stock_industry[['InnerCode', 'IndustryName']]
            stock_industry = stock_industry.rename(columns={'IndustryName': 'Industry'})
    else:       # industry_standard == 'zz':
        stock_industry = hshares_industry3.rename(columns={'IndustryName': 'Industry'})
    return stock_industry


# PE
def get_stock_ratio(codes):
    query = """select InnerCode, TradingDay, PE from LC_DIndicesForValuation
    where InnerCode in ({codes}) and TradingDay >= '{start}'""".format(
        codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
    stock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not stock_ratio.empty:
        stock_ratio = stock_ratio.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
        stock_ratio = stock_ratio.reset_index(drop=True)
    else:
        stock_ratio = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    query = """select InnerCode, TradingDay, PETTM PE from LC_STIBDIndiForValue 
    where InnerCode in ({codes}) and TradingDay >= '{start}'""".format(
        codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
    kcstock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not kcstock_ratio.empty:
        kcstock_ratio = kcstock_ratio.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
        kcstock_ratio = kcstock_ratio.reset_index(drop=True)
    else:
        kcstock_ratio = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    query = """select InnerCode, TradingDay, PETTM PE from QT_HKDailyQuoteIndex
    where InnerCode in ({codes}) and TradingDay >= '{start}'""".format(
        codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
    hstock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not hstock_ratio.empty:
        hstock_ratio = hstock_ratio.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
        hstock_ratio = hstock_ratio.reset_index(drop=True)
    else:
        hstock_ratio = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    return pd.concat([stock_ratio, kcstock_ratio, hstock_ratio])



if __name__ == '__main__':
    request_id = '1111111111'
    type = 'asset_for_portfolio_time_period'
    fund_codes = [160081, 161653, 245435, 299938, 6999]
    fund_codes = [398278, 38118]
    fund_codes = [38118, 24007, 278761]
#    fund_codes = [50487, 50579, 102799]
#    fund_codes = [55793, 65135, 102799]
    w_list = [[0.2, 0.5, 0.3]]
    # w_list = [[0.2, 0.2, 0.2, 0.2, 0.2]]
#    fund_codes = [44626,52235,2941,11265,65135]
#    w_list = [[0.2,0.2,0.2,0.2,0.2],[0.3,0.1,0.2,0.3,0.1]]
    '''
    date_list = ["2020-03-31","2019-12-31","2019-09-30","2019-06-30","2019-03-31","2018-12-31","2018-09-30",
                 "2018-06-30","2018-03-31","2017-12-31","2017-09-30","2017-06-30","2017-03-31","2016-12-31",
                 "2016-09-30","2016-06-30","2016-03-31","2015-12-31","2015-09-30","2015-06-30"]
    '''
    date_list = ['2021-09-30', '2021-06-30', '2021-03-31', '2020-12-31', '2020-09-30', '2020-06-30', '2020-03-31',
                 '2019-12-31', '2019-09-30', '2019-06-30', '2019-03-31', '2018-12-31', '2018-09-30', '2018-06-30',
                 '2018-03-31', '2017-12-31', '2017-09-30', '2017-06-30', '2017-03-31', '2016-12-31']

    begin_date = '2016-12-31'
    end_date = '2021-09-30'
    # date_list = ['2021-03-31', '2021-06-30']
    industry_standard = 'zjh'
    dis_type='kind'
    # n = portfolio_style_analysis(request_id, type, fund_codes, w_list, begin_date, end_date)
#    result1 = asset_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, date_list)
    df = asset_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, date_list)
#    result2 = asset_for_portfolio(request_id, type, fund_codes, w_list, end_date='2020-03-31')

#    max_stocks = max_stocks_for_portfolio(request_id, type, fund_codes, w_list, end_date)
#     fund_codes = [29579, 277185, 184515, 266113, 203147, 341662]
#     w_list = [[0.2, 0.2, 0.2, 0.2, 0.2], [0.3, 0.3, 0.1, 0.2, 0.1]]
#    fund_codes = [44626,52235,2941,11265,29579,6223]
#    w_list = [[0.2,0.1,0,0,0,0.7],[0.3,0.1,0.2,0.3,0.1,0]]
#    fund_codes = [6272, 13651, 2944]
#    fund_codes = [6177, 6272, 6976, 20509, 100839, 117689, 11978, 14191, 204254]
#    w_list = [[0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2], [0, 0, 0, 0.2, 0, 0, 0, 0, 0.8]]
#    w_list = [[0.2, 0, 0.8], [0.5, 0.5, 0], [0, 1, 0]]
#     begin_date = '2019-12-14'
#     end_date = '2020-09-30'
 #   fund_codes = [20540, 184515, 10885, 130618, 165424, 75502, 151976, 60565]
#    w_list = [[0.1792, 0.1783, 0.1497, 0.1416, 0.1274, 0.1232, 0.0999, 0.0008]]
#    date_list = asset_for_portfolio_time_period(request_id, type, fund_codes)
#    industry = industry_for_portfolio(request_id, type, fund_codes, w_list, end_date='2018-12-31', industry_standard='zz')
#    industry_change = industry_for_portfolio_change(request_id, type, fund_codes, w_list,
#                                            begin_date, end_date, industry_standard='zz')
#    fund_codes = [307321, 308173]
#    w_list = [[0.2, 0.8]]
#     index_code = '000300'
#     start_date = pd.to_datetime('2020-07-01')
#     end_date = pd.to_datetime('2020-08-06')
#     date_list = asset_for_portfolio_half_year_time_period(request_id, type, fund_codes)
    #date_list = asset_for_portfolio_time_period(request_id, type, fund_codes)
#    bonds_dist = bonds_distribution_for_portfolio_change(request_id, type, fund_codes, w_list,
#                                                         begin_date, end_date, dis_type='kind', rating_type=0)
#    result1 = asset_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, date_list)
#    result2 = asset_for_portfolio(request_id, type, fund_codes, w_list, end_date='2020-03-31')
#    max_bonds = max_bonds_for_portfolio(request_id, type, fund_codes, w_list, end_date)
    #max_stocks = max_stocks_for_portfolio(request_id, type, fund_codes, w_list, end_date)
#     industry_change = industry_for_portfolio_change(request_id, type,
#                                                     fund_codes, w_list, begin_date, end_date, industry_standard='zz')
    #test = asset_for_portfolio_time_period(request_id, type, fund_codes)
#    a = max_bonds_for_portfolio(request_id, type, fund_codes, w_list, end_date)
#     df = asset_for_portfolio_change(request_id, type, fund_codes, w_list, begin_date, end_date, date_list)
    # query = """
    # select distinct innercode
    # from MF_AssetAllocation where ReportDate = '2021-03-31'
    # """
    # a = pd.read_sql(query, DbUtil.get_conn('jydb'))
    #
    # query = """
    #     select distinct aa.innercode
    #     from MF_AssetAllocation aa
    #     join zhijunfund.fund_information fi
    #     where aa.ReportDate = '2021-06-30'
    #     and fi.listed_state in (1, 9)
    #     and fi.innercode = aa.innercode
    #     """
    # b = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # c = np.setdiff1d(a['innercode'], b['innercode'])
    # c = list(c)
    #
    # query = """
    # select *
    # from fund_information
    # where innercode in %s
    # """ % (str(tuple(c)))
    # d = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))