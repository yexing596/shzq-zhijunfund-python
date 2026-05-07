import json

import pandas as pd
import numpy as np
import pickle

from app.resources.ConstantsResource import ConstantsResource
from app.resources.RealTimeValuationResource import RealTimeValuationResource
from app.utils import *
from app.common.log import logger
import statsmodels.api as sm
import matplotlib.pyplot as plt
import os
from statsmodels.graphics import tsaplots
import datetime
import statsmodels.regression.linear_model as linear_model
from app.resources import StockMinData
from app.resources.StockMarketIndex import StockMarketIndex
import time

# %%
from app.utils.RedisUtil import RedisUtil


def get_fund_key_stock_portfolio(fund, start_date, end_date):
    query = """
    SELECT FA.InnerCode, FA.FundTypeCode, KSP.InfoPublDate, KSP.StockInnerCode, SM2.SecuCode, KSP.RatioInNV
    FROM (MF_FundArchives FA
    INNER join MF_KeyStockPortfolio KSP
    on FA.InnerCode = KSP.InnerCode)
    INNER join SecuMain SM
    on FA.InnerCode = SM.InnerCode
    INNER join SecuMain SM2
    on KSP.StockInnerCode = SM2.InnerCode
    WHERE FA.FundTypeCode IN (1101, 1103)
    AND SM.ListedState in (1, 9)
    AND KSP.InfoSource = '基金季度报告'
    AND KSP.InfoPublDate >= '%s'
    AND KSP.InfoPublDate <= '%s'
    AND KSP.InnerCode = %s
    """ % (start_date, end_date, fund)
    query2 = """
    SELECT FA.InnerCode, FA.FundTypeCode, KSP.InfoPublDate, KSP.StockInnerCode, SM2.SecuCode, KSP.RatioInNV
    FROM (MF_FundArchives FA
    INNER join MF_KeyStockPortfolio KSP
    on FA.InnerCode = KSP.InnerCode)
    INNER join SecuMain SM
    on FA.InnerCode = SM.InnerCode
    INNER join HK_SecuMain SM2
    on KSP.StockInnerCode = SM2.InnerCode
    WHERE FA.FundTypeCode IN (1101, 1103)
    AND SM.ListedState in (1, 9)
    AND KSP.InfoSource = '基金季度报告'
    AND KSP.InfoPublDate >= '%s'
    AND KSP.InfoPublDate <= '%s'
    AND KSP.InnerCode = %s
    """ % (start_date, end_date, fund)
    key_stock_portfolio = pd.read_sql(query, DbUtil.get_conn('jydb')).append(
        pd.read_sql(query2, DbUtil.get_conn('jydb')))
    return key_stock_portfolio


def get_fund_stock_portfolio_detail(fund, start_date, end_date):
    query = """
    SELECT FA.InnerCode, FA.FundTypeCode, SPD.InfoPublDate, SPD.StockInnerCode, SM2.SecuCode,
    SPD.RatioInNV as AdjustedRatioInNV FROM (MF_FundArchives FA
    INNER join MF_StockPortfolioDetail SPD
    on FA.InnerCode = SPD.InnerCode)
    INNER join SecuMain SM
    on FA.InnerCode = SM.InnerCode
    INNER join SecuMain SM2
    on SPD.StockInnerCode = SM2.InnerCode
    WHERE FA.FundTypeCode IN (1101, 1103)
    AND FA.Type = 2
    AND SM.ListedState in (1, 9)
    AND SPD.InfoPublDate >= '%s'
    AND SPD.InfoPublDate <= '%s'
    AND SPD.InnerCode = %s
    """ % (start_date, end_date, fund)
    stock_portfolio_detail = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return stock_portfolio_detail


def get_fund_asset_allocation(fund, start_date, end_date):
    """获取基金季度报告中股票投资合计占净值的比例"""
    # 同时抓取股票投资合计及资产净值数据，避免股票投资合计数据缺失
    query = """
    SELECT FA.InnerCode, AA.InfoPublDate, AA.RatioInNV, AA.AssetTypeCode
    FROM MF_FundArchives FA
    inner join MF_AssetAllocation AA
    on FA.InnerCode = AA.InnerCode
    WHERE FA.FundTypeCode IN (1101, 1103)
    AND AA.AssetTypeCode IN (10020, 11001)
    AND AA.InfoSource = '基金季度报告'
    AND AA.InfoPublDate >= '%s'
    AND AA.InfoPublDate <= '%s'
    AND AA.InnerCode = %s
    """ % (start_date, end_date, fund)
    asset_allocation = pd.read_sql(query, DbUtil.get_conn('jydb'))
    ret = list()
    for idx, group in asset_allocation.groupby('InfoPublDate'):
        temp1 = group.copy()
        ret.append(temp1)
        # 核查在某一季报中，该基金是否投资股票
        if not np.isin(10020, group.AssetTypeCode.values):
            temp2 = group.copy()
            temp2.loc[:, ['RatioInNV', 'AssetTypeCode']] = [0, 10020]
            ret.append(temp2)
    if len(ret) == 0:
        return pd.DataFrame()
    asset_allocation = pd.concat(ret, ignore_index=True, sort=False)
    # 仅保留股票投资合计的数据
    asset_allocation = asset_allocation[asset_allocation['AssetTypeCode'] == 10020]
    asset_allocation.drop('AssetTypeCode', axis=1, inplace=True)
    asset_allocation.rename(columns={'RatioInNV': 'EquityRatio'}, inplace=True)
    return asset_allocation


def merge_fund_portfolio_data(fund, start_date, end_date):
    """获取调整后的基金投资组合及占比。在聚源数据库中选取上市的开放式混合型基金和开放式股票型基金，
    通过股票投资合计占净值比例调整十大重仓股票的净值占比，并用中证全债指数填充剩余净值。"""
    ret1 = get_key_portfolio(fund, start_date, end_date)
    if ret1.empty:
        return pd.DataFrame()
    # ret2 = get_detail_portfolio(fund, start_date, end_date)
    # ret = ret1.append(ret2)
    ret1.sort_values(['InfoPublDate', 'StockInnerCode'], inplace=True)
    ret1.reset_index(drop=True, inplace=True)
    return ret1


def get_key_portfolio(fund, start_date, end_date):
    # 根据季报中的重仓股票数据及资产分配数据调整季报股票持仓占比
    key_stock_portfolio = get_fund_key_stock_portfolio(fund, start_date, end_date)
    # 剔除净值占比为0的股票数据
    key_stock_portfolio = key_stock_portfolio[key_stock_portfolio['RatioInNV'] > 0]
    if key_stock_portfolio.empty:
        return pd.DataFrame()
    asset_allocation = get_fund_asset_allocation(fund, start_date, end_date)
    if asset_allocation.empty:
        return pd.DataFrame()
    general_stock_portfolio = pd.merge(key_stock_portfolio, asset_allocation,
                                       on=['InnerCode', 'InfoPublDate'], how='outer')
    # 将无股票投资的基金用任意值标识，避免后续过量删除数据
    general_stock_portfolio.loc[general_stock_portfolio['EquityRatio'] == 0, ['StockInnerCode', 'RatioInNV']] = [3, 1]
    # 去除已知股票投资合计占净值比例，但不知道单只股票占净值比例的数据
    general_stock_portfolio.dropna(inplace=True)
    general_stock_portfolio.sort_values(['InnerCode', 'InfoPublDate'], inplace=True)
    if general_stock_portfolio.empty:
        return pd.DataFrame()
    # 在按上述方式整理数据后，去除剩余数据为债券型的基金
    EquityRatio = general_stock_portfolio['EquityRatio'].sum()
    if EquityRatio == 0:
        return pd.DataFrame()
    top10_ratio = general_stock_portfolio.groupby('InfoPublDate')['RatioInNV'].sum().rename('top10_ratio').reset_index()
    general_stock_portfolio = general_stock_portfolio.merge(top10_ratio, on='InfoPublDate', how='left')
    general_stock_portfolio['AdjustedRatioInNV'] = general_stock_portfolio['RatioInNV'] \
                                                   / general_stock_portfolio['top10_ratio'] * general_stock_portfolio[
                                                       'EquityRatio']
    general_stock_portfolio['bond_index_ratio'] = 1 - general_stock_portfolio['EquityRatio']
    bond_index_ratio = general_stock_portfolio[['InfoPublDate', 'bond_index_ratio']].drop_duplicates().rename(
        columns={'bond_index_ratio': 'AdjustedRatioInNV'})
    bond_index_ratio['StockInnerCode'] = 6455
    ret1 = general_stock_portfolio[['InfoPublDate', 'StockInnerCode', 'SecuCode',
                                    'AdjustedRatioInNV']].append(bond_index_ratio)
    return ret1


def get_detail_portfolio(fund, start_date, end_date):
    # 读取半年报及年报中的股票投资占比数据
    stock_portfolio_detail = get_fund_stock_portfolio_detail(fund, start_date, end_date)
    stock_portfolio_detail = stock_portfolio_detail[stock_portfolio_detail['AdjustedRatioInNV'] > 0]
    if stock_portfolio_detail.empty:
        return pd.DataFrame()
    all_ratio = stock_portfolio_detail.groupby('InfoPublDate')['AdjustedRatioInNV'].sum().rename(
        'all_ratio').reset_index()
    stock_portfolio_detail = stock_portfolio_detail.merge(all_ratio, on='InfoPublDate', how='left')
    stock_portfolio_detail['bond_index_ratio'] = 1 - stock_portfolio_detail['all_ratio']
    bond_index_ratio = stock_portfolio_detail[['InfoPublDate', 'bond_index_ratio']].drop_duplicates().rename(
        columns={'bond_index_ratio': 'AdjustedRatioInNV'})
    bond_index_ratio['StockInnerCode'] = 6455
    ret2 = stock_portfolio_detail[['InfoPublDate', 'StockInnerCode', 'SecuCode',
                                   'AdjustedRatioInNV']].append(bond_index_ratio)
    return ret2


def calculate_fund_tracking_return(ret, start, end):
    """模拟计算多支基金时间序列上的收益率
    通过基金的投资组合占比及各个资产的收益率，加权计算多支基金在时间序列上的模拟收益率。"""
    stock_codes = ret['StockInnerCode'].unique()
    ret = ret.rename(columns={'InfoPublDate': 'TradingDay'})
    # 在全A股市场中选取以上投资组合从这一报告日到下一报告日的收盘价序列
    query = """SELECT InnerCode StockInnerCode, TradingDay, PrevClosePrice, ClosePrice FROM QT_DailyQuote
    WHERE TradingDay >= '%s' AND TradingDay <= '%s' AND InnerCode IN (%s) order by InnerCode, TradingDay asc
    """ % (start, end, ','.join(str(code) for code in stock_codes))
    stock_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # 在港股市场中选取以上投资组合从这一报告日到下一报告日的收盘价序列
    query = """SELECT InnerCode StockInnerCode, TradingDay, PrevClosePrice, ClosePrice FROM QT_HKDailyQuote
    WHERE TradingDay >= '%s' AND TradingDay <= '%s' AND InnerCode IN (%s) order by InnerCode, TradingDay asc
    """ % (start, end, ','.join(str(code) for code in stock_codes))
    HK_stock_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # 在科创板市场中选取以上投资组合从这一报告日到下一报告日的收盘价序列
    query = """SELECT InnerCode StockInnerCode, TradingDay, PrevClosePrice, ClosePrice FROM LC_STIBDailyQuote
    WHERE TradingDay >= '%s' AND TradingDay <= '%s' AND InnerCode IN (%s) order by InnerCode, TradingDay asc
    """ % (start, end, ','.join(str(code) for code in stock_codes))
    kc_stock_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # 在指数数据库中选取上证全债指数从这一报告日到下一报告日的收盘价序列
    query = """SELECT InnerCode StockInnerCode, TradingDay, PrevClosePrice, ClosePrice FROM QT_IndexQuote
    WHERE TradingDay >= '%s' AND TradingDay <= '%s' AND InnerCode = 6455 order by InnerCode, TradingDay asc
    """ % (start, end)
    index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # 合并以上三张表的收盘价序列数据
    stock_data = pd.concat([stock_data, HK_stock_data, kc_stock_data, index_data], ignore_index=True, sort=False)
    stock_data = stock_data.sort_values(['TradingDay', 'StockInnerCode']).reset_index(drop=True)
    # 剔除前一日收盘价为0的数据，避免将0作为除数的错误情况
    stock_data = stock_data[stock_data['PrevClosePrice'] != 0]
    logger.info('price')
    if not stock_data.empty:
        # 计算投资组合中各股票及中证全债指数的收益率序列
        stock_data['ReturnRate'] = stock_data['ClosePrice'] / stock_data['PrevClosePrice'] - 1
        # 将投资组合中的资产占比合并至收益率序列中
        stock_data = stock_data[['StockInnerCode', 'TradingDay', 'ReturnRate']]
        stock_data0 = stock_data.pivot(values='ReturnRate', index='TradingDay', columns='StockInnerCode')
        stock_data['InnerCode'] = stock_data['StockInnerCode']
        stock_data = stock_data.groupby('StockInnerCode').apply(
            lambda x: get_stock_holdings_return(x, ret)).reset_index(drop=True)
        ret_stock_data = ret.merge(stock_data, on=['StockInnerCode', 'TradingDay'], how='outer').sort_values(
            ['StockInnerCode', 'TradingDay']).reset_index(drop=True)
        ret_stock_data['AdjustedRatioInNV'] = ret_stock_data.groupby('StockInnerCode')['AdjustedRatioInNV'].ffill()
        ret_stock_data = stock_data[['StockInnerCode', 'TradingDay']].merge(
            ret_stock_data, on=['StockInnerCode', 'TradingDay'], how='left')
        ret_stock_data = ret_stock_data.dropna(subset=['AdjustedRatioInNV'])
        # 对每一交易日计算基金的模拟收益率
        tracking_return = ret_stock_data.groupby('TradingDay').apply(
            lambda x: (x['ReturnRate'] * x['AdjustedRatioInNV']).sum()).reset_index()
    else:
        tracking_return = pd.DataFrame()
        stock_data0 = pd.DataFrame()
    return tracking_return, stock_data0


def get_stock_holdings_return(one_data, ret):
    date_list = pd.to_datetime(ret['TradingDay'].unique()).sort_values()
    code = one_data['StockInnerCode'].iloc[0]
    stock_ret = ret[ret['StockInnerCode'] == code]
    if stock_ret.empty:
        return pd.DataFrame(columns=one_data.columns)
    start_list = pd.to_datetime(stock_ret['TradingDay'].unique()).sort_values()
    ret_date = pd.DataFrame(start_list, columns=['start'])

    def return_dates(date):
        dates = date_list[date_list > date]
        return dates

    ret_date['end'] = ret_date['start'].apply(lambda x: return_dates(x)[0] if len(return_dates(x)) > 0
    else pd.datetime.today())
    ret_date = dict(ret_date.set_index('start')['end'])
    all_date_list = pd.to_datetime(one_data['TradingDay'].unique())
    list_days = [all_date_list[(all_date_list > start) & (all_date_list <= end)] for start, end in ret_date.items()]
    list_days = np.hstack(list_days)
    stock_data = one_data[one_data['TradingDay'].isin(list_days)]
    return stock_data


def get_funds():
    query = """select distinct InnerCode from MF_FundArchives where FundTypeCode in (1101, 1103) order by InnerCode"""
    funds = pd.read_sql(query, DbUtil.get_conn('jydb'))['InnerCode'].to_list()
    return funds


def get_data_funds():
    query = """select distinct InnerCode from holding_tracking_data"""
    funds = pd.read_sql(query, DbUtil.get_conn())['InnerCode'].to_list()
    return funds


def get_tracking_data_server(request_id, type):
    logger.info('get_funds')
    funds = get_funds()
    start_date, end_date = '2014-07-01', pd.datetime.today().strftime('%Y-%m-%d')
    # funds0 = get_data_funds()
    # funds = np.setdiff1d(funds, funds0)
    for i in range(len(funds)):
        fund = funds[i]
        logger.info(fund)
        # ret是基金持仓公布日期、基金持仓股票、持仓股票调整权重的dataframe,
        # columns=['InfoPublDate', 'StockInnerCode', 'AdjustedRatioInNV']
        ret = merge_fund_portfolio_data(fund, start_date, end_date)
        if ret.empty:
            continue
        logger.info('merge')
        # tracking_return是跟踪收益的dataframe，columns=['TradingDay', 'tracking_return']
        tracking_return, stock_data = calculate_fund_tracking_return(ret, start_date, end_date)
        if tracking_return.empty:
            continue
        tracking_return = tracking_return.rename(columns={0: 'tracking_return'})
        date_list = pd.to_datetime(ret['InfoPublDate'].unique()).sort_values()
        tracking_return['InfoPublDate'] = tracking_return['TradingDay'].apply(lambda x: date_list[date_list <= x].max())
        logger.info('tracking_return')
        query = """select EndDate TradingDay, ComplexNV from zhijunfund.mutual_fund_ret
        where InnerCode = {code} and EndDate >= '{start}' and EndDate <= '{end}'
        """.format(start=start_date, end=end_date, code=str(fund))
        funds_complex_nv = pd.read_sql(query, DbUtil.get_conn())
        tracking_return = tracking_return.merge(funds_complex_nv, on='TradingDay', how='left')
        logger.info('complexNV')
        start_nv = tracking_return.groupby('InfoPublDate').first()['ComplexNV'].rename(
            'Publ_start_nv').reset_index()
        tracking_return = tracking_return.merge(start_nv, on='InfoPublDate', how='left')
        tracking_return = tracking_return.sort_values('TradingDay').reset_index(drop=True)
        tracking_return['Publ_cum_return'] = tracking_return.groupby('InfoPublDate')['tracking_return'].apply(
            lambda x: (1 + x).cumprod())
        tracking_return['Publ_cum_nv'] = tracking_return['Publ_start_nv'] * tracking_return['Publ_cum_return']
        tracking_return['tracking_error_nv'] = tracking_return['Publ_cum_nv'] - tracking_return['ComplexNV']
        tracking_return['tracking_ratio_nv'] = tracking_return['Publ_cum_nv'] / tracking_return['ComplexNV']
        tracking_return['real_return'] = tracking_return['ComplexNV'] / tracking_return['ComplexNV'].shift(1)
        tracking_return['tracking_error_return'] = tracking_return['real_return'] - tracking_return['tracking_return']
        tracking_return['tracking_ratio_return'] = tracking_return['real_return'] / \
                                                   (1 + tracking_return['tracking_return'])
        tracking_return['InnerCode'] = fund
        logger.info('finish {fund} calculate'.format(fund=fund))
        DbHandleUtil.save('holding_tracking_data', tracking_return)
        logger.info('----------finish insert {fund}-------------'.format(fund=fund))
    return 'success'


def get_tracking_data(fund):
    start_date, end_date = '2014-07-01', '2020-08-12'
    logger.info(fund)
    # ret是基金持仓公布日期、基金持仓股票、持仓股票调整权重的dataframe,
    # columns=['InfoPublDate', 'StockInnerCode', 'AdjustedRatioInNV']
    ret = merge_fund_portfolio_data(fund, start_date, end_date)
    # tracking_return是跟踪收益的dataframe，columns=['TradingDay', 'tracking_return']
    tracking_return, stock_data = calculate_fund_tracking_return(ret, start_date, end_date)
    tracking_return = tracking_return.rename(columns={0: 'tracking_return'})
    date_list = pd.to_datetime(ret['InfoPublDate'].unique()).sort_values()
    tracking_return['InfoPublDate'] = tracking_return['TradingDay'].apply(lambda x: date_list[date_list <= x].max())
    logger.info(222222222222222222222)
    query = """select EndDate TradingDay, ComplexNV from zhijunfund.mutual_fund_ret
    where InnerCode = {code} and EndDate >= '{start}' and EndDate <= '{end}'
    """.format(start=start_date, end=end_date, code=str(fund))
    funds_complex_nv = pd.read_sql(query, DbUtil.get_conn())
    tracking_return = tracking_return.merge(funds_complex_nv, on='TradingDay', how='left')
    logger.info(333333333333333333333)
    start_nv = tracking_return.groupby('InfoPublDate').first()['ComplexNV'].rename(
        'Publ_start_nv').reset_index()
    tracking_return = tracking_return.merge(start_nv, on='InfoPublDate', how='left')
    tracking_return = tracking_return.sort_values('TradingDay').reset_index(drop=True)
    tracking_return['Publ_cum_return'] = tracking_return.groupby('InfoPublDate')['tracking_return'].apply(
        lambda x: (1 + x).cumprod())
    logger.info(444444444444444444444)
    tracking_return['Publ_cum_nv'] = tracking_return['Publ_start_nv'] * tracking_return['Publ_cum_return']
    logger.info(555555555555555555555)
    tracking_return['tracking_error'] = tracking_return['Publ_cum_nv'] - tracking_return['ComplexNV']
    tracking_return['tracking_ratio'] = tracking_return['Publ_cum_nv'] / tracking_return['ComplexNV']
    tracking_return['real_return'] = tracking_return['ComplexNV'] / tracking_return['ComplexNV'].shift(1)
    tracking_return['daily_tracking_error'] = tracking_return['real_return'] - tracking_return['tracking_return']
    tracking_return['daily_tracking_ratio'] = tracking_return['real_return'] / \
                                              (1 + tracking_return['tracking_return'])
    # tracking_return.to_csv(r'E:\工作_智君科技\公募基金评测\实施估值\{fund}.csv'.format(fund=fund))
    logger.info(666666666666666666666)
    return tracking_return


def get_factors_returns(index_codes, stock_codes):
    start, end = pd.datetime.today() - pd.offsets.DateOffset(years=2), pd.datetime.today()
    query = """select code, date, LOG(1 + growth_rate) log_return from zhijunfund.index_daily_quote where date >= '{start}'
    and date <= '{end}' and code in ('{codes}')""".format(start=start, end=end, codes="','".join(index_codes))
    index_return = pd.read_sql(query, DbUtil.get_conn())
    query = """select code, date, log_return from zhijunfund.stock_daily_quote where date >= '{start}'
    and date <= '{end}' and code in ('{codes}')""".format(start=start, end=end, codes="','".join(stock_codes))
    stock_return = pd.read_sql(query, DbUtil.get_conn())
    all_return = index_return.append(stock_return).reset_index(drop=True)
    all_return = all_return.pivot_table(values='log_return', index='date', columns='code').sort_index().fillna(0)
    return all_return.reset_index()


# 获取因子回归的各项指标
def error_single_test(fund=90614):
    start_date, end_date = pd.to_datetime('2014-07-01'), pd.to_datetime(datetime.date.today())
    ret = merge_fund_portfolio_data(fund, start_date, end_date)
    # tracking_return是跟踪收益的dataframe，columns=['TradingDay', 'tracking_return']
    tracking_return, stock_data_pivot = calculate_fund_tracking_return(ret, start_date, end_date)
    tracking_return = tracking_return.rename(columns={0: 'tracking_return'})
    # date_list = pd.to_datetime(ret['InfoPublDate'].unique()).sort_values()
    # tracking_return['InfoPublDate'] = tracking_return['TradingDay'].apply(lambda x: date_list[date_list <= x].max())
    logger.info(222222222222222222222)
    query = """select EndDate TradingDay, complex_log_return real_return from zhijunfund.mutual_fund_ret
    where InnerCode = {code} and EndDate >= '{start}' and EndDate <= '{end}'
    """.format(start=start_date, end=end_date, code=str(fund))
    funds_complex_return = pd.read_sql(query, DbUtil.get_conn())
    tracking_return = tracking_return.merge(funds_complex_return, on='TradingDay', how='left')
    tracking_return['tracking_return'] = np.log(tracking_return['tracking_return'] + 1)
    tracking_return['tracking_ratio_return'] = tracking_return['tracking_return'] - tracking_return['real_return']
    logger.info(333333333333333333333)
    industry_index = get_industry_index(fund)
    index_codes = ['000300', industry_index]
    # stock_codes = ret[~ret['SecuCode'].isna()].iloc[-30:]['SecuCode'].unique()
    all_return = get_factors_returns(index_codes, stock_codes=[]).rename(columns={'date': 'TradingDay'})
    # all_return = tracking_return.merge(all_return, on='TradingDay', how='left')
    intervals = [1, 5, 10, 22, 63, 125, 250, 750, 1250]
    end_dates = all_return[all_return['TradingDay'] >= '2017-01-01']['TradingDay'].to_list()
    factor1, factor2 = {}, {}
    factor1_all = pd.DataFrame(columns=['TradingDay'])
    factor2_all = factor1_all.copy()
    for interval in intervals:
        logger.info('----------{interval}----------'.format(interval=interval))
        all_return_interval = all_return.rolling(interval).sum()
        all_return_copy = all_return.copy()
        all_return_copy[index_codes] = all_return_interval.shift(1)
        i_name = '{interval}'.format(interval=interval)
        all_return_interval = all_return_copy.dropna().rename(columns={'000300': '000300_{i}'.format(i=i_name),
                                                                       '801150': '801150_{i}'.format(i=i_name)})
        tracking_return = tracking_return.merge(all_return_interval, on='TradingDay', how='left')
        factor1[i_name], factor2[i_name] = [], []
        for end_date in end_dates:
            # logger.info(end_date)
            tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date]
            if len(tracking_return_end) < 20:
                continue
            tracking_return_end = tracking_return_end.iloc[-20:]
            x1 = tracking_return_end['000300_{i}'.format(i=i_name)].values
            x2 = tracking_return_end['801150_{i}'.format(i=i_name)].values
            y = tracking_return_end['tracking_ratio_return'].values
            x1 = sm.add_constant(x1)
            est1 = sm.OLS(y, x1).fit()
            x2 = sm.add_constant(x2)
            est2 = sm.OLS(y, x2).fit()
            factor1[i_name].append([end_date, est1.rsquared] + est1.params.tolist() + est1.pvalues.tolist())
            factor2[i_name].append([end_date, est2.rsquared] + est2.params.tolist() + est2.pvalues.tolist())
        rename = {0: 'TradingDay', 1: '{i_name}_r2'.format(i_name=i_name), 2: '{i_name}_alpha'.format(i_name=i_name),
                  3: '{i_name}_beta'.format(i_name=i_name), 4: '{i_name}_p0'.format(i_name=i_name),
                  5: '{i_name}_p1'.format(i_name=i_name)}
        factor1_all = factor1_all.merge(pd.DataFrame(factor1[i_name]).rename(columns=rename),
                                        on='TradingDay', how='outer')
        factor2_all = factor2_all.merge(pd.DataFrame(factor2[i_name]).rename(columns=rename),
                                        on='TradingDay', how='outer')
    return factor1_all, factor2_all


def get_industry_index(fund):
    return '801150'


def get_style_index(fund):
    return


def estimate_error_today(fund=90614):
    pass


def merge_fund_top10_data(fund, start_date, end_date):
    """获取调整后的基金投资组合及占比。在聚源数据库中选取上市的开放式混合型基金和开放式股票型基金，
    通过股票投资合计占净值比例调整十大重仓股票的净值占比，并用中证全债指数填充剩余净值。"""
    # 根据季报中的重仓股票数据及资产分配数据调整季报股票持仓占比
    key_stock_portfolio = get_fund_key_stock_portfolio(fund, start_date, end_date)
    # 剔除净值占比为0的股票数据
    key_stock_portfolio = key_stock_portfolio[key_stock_portfolio['RatioInNV'] > 0]
    if key_stock_portfolio.empty:
        return pd.DataFrame()
    asset_allocation = get_fund_asset_allocation(fund, start_date, end_date)
    if asset_allocation.empty:
        return pd.DataFrame()
    general_stock_portfolio = pd.merge(key_stock_portfolio, asset_allocation,
                                       on=['InnerCode', 'InfoPublDate'], how='outer')
    # 将无股票投资的基金用任意值标识，避免后续过量删除数据
    general_stock_portfolio.loc[general_stock_portfolio['EquityRatio'] == 0, ['StockInnerCode', 'RatioInNV']] = [3, 1]
    # 去除已知股票投资合计占净值比例，但不知道单只股票占净值比例的数据
    general_stock_portfolio.dropna(inplace=True)
    general_stock_portfolio.sort_values(['InnerCode', 'InfoPublDate'], inplace=True)
    if general_stock_portfolio.empty:
        return pd.DataFrame()
    # 在按上述方式整理数据后，去除剩余数据为债券型的基金
    EquityRatio = general_stock_portfolio['EquityRatio'].sum()
    if EquityRatio == 0:
        return pd.DataFrame()
    top10_ratio = general_stock_portfolio.groupby('InfoPublDate')['RatioInNV'].sum().rename('top10_ratio').reset_index()
    general_stock_portfolio = general_stock_portfolio.merge(top10_ratio, on='InfoPublDate', how='left')
    general_stock_portfolio['AdjustedRatioInNV'] = general_stock_portfolio['RatioInNV'] \
                                                   / general_stock_portfolio['top10_ratio'] * general_stock_portfolio[
                                                       'EquityRatio']
    general_stock_portfolio['bond_index_ratio'] = 1 - general_stock_portfolio['EquityRatio']
    bond_index_ratio = general_stock_portfolio[['InfoPublDate', 'bond_index_ratio']].drop_duplicates().rename(
        columns={'bond_index_ratio': 'AdjustedRatioInNV'})
    bond_index_ratio['StockInnerCode'] = 6455
    ret = general_stock_portfolio[['InfoPublDate', 'StockInnerCode', 'SecuCode',
                                   'AdjustedRatioInNV']].append(bond_index_ratio)
    return ret


def error_single_test2(fund=90614):
    start_date, end_date = pd.to_datetime('2014-07-01'), pd.to_datetime(datetime.date.today())
    ret = merge_fund_top10_data(fund, start_date, end_date)
    # tracking_return是跟踪收益的dataframe，columns=['TradingDay', 'tracking_return']
    tracking_return, all_return = calculate_fund_tracking_return(ret, start_date, end_date)
    tracking_return = tracking_return.rename(columns={0: 'tracking_return'})
    logger.info(222222222222222222222)
    query = """select EndDate TradingDay, EXP(complex_log_return) - 1 real_return from zhijunfund.mutual_fund_ret
    where InnerCode = {code} and EndDate >= '{start}' and EndDate <= '{end}'
    """.format(start=start_date, end=end_date, code=str(fund))
    funds_complex_return = pd.read_sql(query, DbUtil.get_conn())
    tracking_return = tracking_return.merge(funds_complex_return, on='TradingDay', how='left')
    tracking_return['tracking_ratio_return'] = tracking_return['tracking_return'] / tracking_return['real_return']
    tracking_return = tracking_return.set_index('TradingDay')
    logger.info(333333333333333333333)
    intervals = [1, 5, 10, 22, 63, 125, 250, 500]
    end_dates = all_return[all_return.index >= '2017-01-01'].index.to_list()
    factor1, factor2 = {}, {}
    factor1_all = pd.DataFrame(columns=['TradingDay'])
    factor2_all = factor1_all.copy()
    for interval in intervals:
        logger.info('----------{interval}----------'.format(interval=interval))
        all_return_interval = all_return.rolling(interval).sum().dropna()
        InfoPublDate = ret['InfoPublDate'].unique()
        for publdate in InfoPublDate:
            ret_day = ret[ret['InfoPublDate'] == publdate]
            stock_weight = pd.Series(dict(zip(ret_day['StockInnerCode'], ret_day['AdjustedRatioInNV'])))
            all_return_interval['holding'] = sum(all_return_interval[col] * stock_weight[col]
                                                 for col in stock_weight.index)
            all_return_copy = all_return_interval['holding'].dropna().rename(columns='holding_{i}'.format(i=interval))
            tracking_return.loc[tracking_return.index >= publdate, 'holding_{i}'.format(i=interval)] = all_return_copy
        # for end_date in end_dates:
        #     tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date]
        #     if len(tracking_return_end) < 20:
        #         continue
        #     tracking_return_end = tracking_return_end.iloc[-20:]
        #     x = tracking_return_end['holding_{i}'.format(i=interval)].values
        #     y = tracking_return_end['tracking_ratio_return'].values
        #     x1 = sm.add_constant(x1)
        #     est1 = sm.OLS(y, x1).fit()
        #     x2 = sm.add_constant(x2)
        #     est2 = sm.OLS(y, x2).fit()
        #     factor1[i_name].append([end_date, est1.rsquared] + est1.params.tolist() + est1.pvalues.tolist())
        #     factor2[i_name].append([end_date, est2.rsquared] + est2.params.tolist() + est2.pvalues.tolist())
        # rename = {0: 'TradingDay', 1: '{i_name}_r2'.format(i_name=i_name), 2: '{i_name}_alpha'.format(i_name=i_name),
        #           3: '{i_name}_beta'.format(i_name=i_name), 4: '{i_name}_p0'.format(i_name=i_name),
        #           5: '{i_name}_p1'.format(i_name=i_name)}
        # factor1_all = factor1_all.merge(pd.DataFrame(factor1[i_name]).rename(columns=rename),
        #                                 on='TradingDay', how='outer')
        # factor2_all = factor2_all.merge(pd.DataFrame(factor2[i_name]).rename(columns=rename),
        #                                 on='TradingDay', how='outer')
    return factor1_all, factor2_all


def error_single_test3(fund):
    start_date, end_date = pd.to_datetime('2014-07-01'), pd.to_datetime(datetime.date.today())
    ret = merge_fund_top10_data(fund, start_date, end_date)
    # tracking_return是跟踪收益的dataframe，columns=['TradingDay', 'tracking_return']
    tracking_return, all_return = calculate_fund_tracking_return(ret, start_date, end_date)
    tracking_return = tracking_return.rename(columns={0: 'tracking_return'})
    logger.info(222222222222222222222)
    query = """select EndDate TradingDay, EXP(complex_log_return) - 1 real_return from zhijunfund.mutual_fund_ret
    where InnerCode = {code} and EndDate >= '{start}' and EndDate <= '{end}'
    """.format(start=start_date, end=end_date, code=str(fund))
    funds_complex_return = pd.read_sql(query, DbUtil.get_conn())
    tracking_return = tracking_return.merge(funds_complex_return, on='TradingDay', how='left')
    tracking_return['tracking_ratio_return'] = tracking_return['tracking_return'] / tracking_return['real_return']
    tracking_return = tracking_return.set_index('TradingDay')

    for i in range(30):
        decay_list = get_decay_list(half_decay=i, length=10)
        end_dates = all_return[all_return['TradingDay'] >= '2017-01-01']['TradingDay'].to_list()
        factor = []
        factor_all = pd.DataFrame(columns=['TradingDay'])
        for end_date in end_dates:
            tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date]
            if len(tracking_return_end) < 10:
                continue
            tracking_return_end = tracking_return_end.iloc[-10:]
            x = tracking_return_end['tracking_return'].values
            y = tracking_return_end['real_return'].values
            x = sm.add_constant(x)
            est = linear_model.WLS(y, x, np.sqrt(decay_list)).fit()
            factor.append([end_date, est.rsquared] + est.params.tolist() + est.pvalues.tolist())
        rename = {0: 'TradingDay', 1: 'r2', 2: 'alpha', 3: 'beta', 4: 'p0', 5: 'p1'}
        factor_all = factor_all.merge(pd.DataFrame(factor).rename(columns=rename), on='TradingDay', how='outer')
        tracking_return_new = tracking_return.merge(factor_all, on='TradingDay', how='left')
        tracking_return_new['real_error'] = tracking_return_new['real_return'] - \
                                            tracking_return_new['tracking_return'] * tracking_return_new['beta']
        print(tracking_return_new['real_error'].std())


def get_decay_list(half_decay, length):
    x = np.exp(-np.log(2) / half_decay)
    al = (1 - x ** length) / (1 - x)
    start = 1 / al
    array = np.array([x] * length).cumprod() * start / x
    return array


# def get_stats_data():
#     logger.info('get_funds')
#     funds = get_funds()
#     start_date, end_date = '2014-07-01', '2020-08-12'
#     for i in range(0, 100, len(funds)):
#         sub_funds = funds[i, min(i + 100, len(funds))]
#         query = """select InnerCode, TradingDay, tracking_return, real_return from holding_tracking_data
#         where InnerCode in ('{codes}') and real_return is not null and TradingDay >= '{start}'
#         and TradingDay <= '{end}'""".format(codes=','.join(str(i) for i in sub_funds), start=start_date, end=end_date)
#         tracking_return = pd.read_sql(query, DbUtil.get_conn())
#         end_dates = tracking_return[tracking_return['TradingDay'] >= '2017-01-01']['TradingDay'].to_list()
#         factor = []
#         factor_all = pd.DataFrame(columns=['TradingDay'])
#         for end_date in end_dates:
#             tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date]
#             if len(tracking_return_end) < 15:
#                 continue
#             tracking_return_end = tracking_return_end.iloc[-15:]
#             x = tracking_return_end['tracking_return'].values
#             y = tracking_return_end['real_return'].values
#             x = sm.add_constant(x)
#             est = linear_model.OLS(y, x).fit()
#             factor.append([end_date, est.rsquared] + est.params.tolist() + est.pvalues.tolist())
#         rename = {0: 'TradingDay', 1: 'r2', 2: 'alpha', 3: 'beta', 4: 'p0', 5: 'p1'}
#         factor_all = factor_all.merge(pd.DataFrame(factor).rename(columns=rename), on='TradingDay', how='outer')
#         track_data = tracking_return.merge(factor_all, on='TradingDay', how='left')
#         track_data['real_error'] = track_data['real_return'] - track_data['tracking_return'] * \
#             track_data['beta'].shift(1) - track_data['alpha'].shift(1)
#         track_data['tracking_error'] = track_data['real_return'] - track_data['tracking_return']


def get_track_data(tracking_return):
    end_dates = tracking_return[tracking_return['TradingDay'] >= '2017-01-01']['TradingDay'].to_list()
    factor = []
    factor_all = pd.DataFrame(columns=['TradingDay'])
    factor1 = []
    factor1_all = pd.DataFrame(columns=['TradingDay'])
    for end_date in end_dates:
        tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date].dropna()
        if len(tracking_return_end) < 15:
            continue
        tracking_return_end = tracking_return_end.iloc[-15:]
        x = tracking_return_end['tracking_return'].values
        y = tracking_return_end['real_return'].values
        x = sm.add_constant(x)
        model0 = linear_model.OLS(y, x).fit()
        factor.append([end_date, model0.rsquared] + model0.params.tolist() + model0.pvalues.tolist())
        x1 = tracking_return_end[['tracking_return', '000300']].values
        x1 = sm.add_constant(x1)
        model1 = linear_model.OLS(y, x1).fit()
        factor1.append([end_date, model1.rsquared] + model1.params.tolist() + model1.pvalues.tolist())
    rename = {0: 'TradingDay', 1: 'r2', 2: 'alpha', 3: 'beta', 4: 'p0', 5: 'p1'}
    rename1 = {0: 'TradingDay', 1: 'r2', 2: 'alpha', 3: 'beta1', 4: 'beta2', 5: 'p0', 6: 'p1', 7: 'p2'}
    if len(factor) == 0:
        return pd.DataFrame(columns=['ratio1', 'ratio1_last', 'ratio2', 'ratio2_last', 'ratio3', 'ratio3_last',
                                     'std_M1', 'std_M1_last', 'std_M2', 'std_M2_last', 'std_M3', 'std_M3_last',
                                     'std_M4', 'std_M4_last'])
    factor_all = factor_all.merge(pd.DataFrame(factor).rename(columns=rename), on='TradingDay', how='outer')
    factor1_all = factor1_all.merge(pd.DataFrame(factor1).rename(columns=rename1), on='TradingDay', how='outer')
    track_data = tracking_return.merge(factor_all, on='TradingDay', how='left')
    track_data1 = tracking_return.merge(factor1_all, on='TradingDay', how='left')
    track_data['M1'] = track_data['real_return'] - track_data['tracking_return']
    track_data['M2'] = track_data['real_return'] - track_data['tracking_return'] * \
                       track_data['beta'].shift(1) - track_data['alpha'].shift(1)
    track_data['M3'] = track_data['real_return'] - track_data['tracking_return'] * track_data['beta'].shift(1)
    track_data1['M4'] = track_data1['real_return'] - track_data1['tracking_return'] * track_data1['beta1'].shift(1) - \
                        track_data1['000300'] * track_data1['beta2'].shift(1) - track_data1['alpha'].shift(1)
    # 标准差之比
    track_data = track_data.dropna()
    track_data1 = track_data1.dropna()
    std_M1 = track_data['M1'].std()
    std_M2 = track_data['M2'].std()
    std_M3 = track_data['M3'].std()
    std_M4 = track_data1['M4'].std()
    ratio1 = std_M1 / std_M2
    ratio2 = std_M2 / std_M3
    ratio3 = std_M2 / std_M4
    std_M1_last = track_data.iloc[-30:]['M1'].std()
    std_M2_last = track_data.iloc[-30:]['M2'].std()
    std_M3_last = track_data.iloc[-30:]['M3'].std()
    std_M4_last = track_data1.iloc[-30:]['M4'].std()
    ratio1_last = std_M1_last / std_M2_last
    ratio2_last = std_M2_last / std_M3_last
    ratio3_last = std_M2_last / std_M4_last
    # 大于0.005或大于0.01的个数之比
    ratio = pd.DataFrame(
        [[ratio1, ratio1_last, ratio2, ratio2_last, ratio3, ratio3_last, std_M1, std_M1_last, std_M2, std_M2_last,
          std_M3, std_M3_last, std_M4, std_M4_last]],
        columns=['ratio1', 'ratio1_last', 'ratio2', 'ratio2_last', 'ratio3', 'ratio3_last', 'std_M1', 'std_M1_last',
                 'std_M2', 'std_M2_last', 'std_M3', 'std_M3_last', 'std_M4', 'std_M4_last'])
    return ratio


def get_track_data2(tracking_return):
    end_dates = tracking_return[tracking_return['TradingDay'] >= '2017-01-01']['TradingDay'].to_list()
    factor = []
    factor_all = pd.DataFrame(columns=['TradingDay'])
    factor1 = []
    factor1_all = pd.DataFrame(columns=['TradingDay'])
    for end_date in end_dates:
        tracking_return_end = tracking_return[tracking_return['TradingDay'] <= end_date].dropna()
        if len(tracking_return_end) < 15:
            continue
        tracking_return_end = tracking_return_end.iloc[-15:]
        x = tracking_return_end['tracking_return'].values
        y = tracking_return_end['real_return'].values
        x = sm.add_constant(x)
        model0 = linear_model.OLS(y, x).fit()
        factor.append([end_date, model0.rsquared] + model0.params.tolist() + model0.pvalues.tolist())
        x1 = tracking_return_end[['tracking_return', '000300']].values
        x1 = sm.add_constant(x1)
        model1 = linear_model.OLS(y, x1).fit()
        factor1.append([end_date, model1.rsquared] + model1.params.tolist() + model1.pvalues.tolist())
    rename = {0: 'TradingDay', 1: 'r2_1', 2: 'alpha_1', 3: 'beta_1', 4: 'p0', 5: 'p1'}
    rename1 = {0: 'TradingDay', 1: 'r2_2', 2: 'alpha_2', 3: 'beta1_2', 4: 'beta2_2', 5: 'p0', 6: 'p1', 7: 'p2'}
    if len(factor) == 0:
        return pd.DataFrame(columns=['TradingDay', 'tracking_return', 'real_return', '000300', 'r2_1', 'alpha_1',
                                     'beta_1', 'M1', 'M2', 'M3', 'r2_2', 'alpha_2', 'beta1_2', 'beta2_2', 'M4'])
    factor_all = factor_all.merge(pd.DataFrame(factor).rename(columns=rename), on='TradingDay', how='outer')
    factor1_all = factor1_all.merge(pd.DataFrame(factor1).rename(columns=rename1), on='TradingDay', how='outer')
    track_data = tracking_return.merge(factor_all, on='TradingDay', how='left')
    track_data1 = tracking_return.merge(factor1_all, on='TradingDay', how='left')
    track_data['M1'] = track_data['real_return'] - track_data['tracking_return']
    track_data['M2'] = track_data['real_return'] - track_data['tracking_return'] * \
                       track_data['beta_1'].shift(1) - track_data['alpha_1'].shift(1)
    track_data['M3'] = track_data['real_return'] - track_data['tracking_return'] * track_data['beta_1'].shift(1)
    track_data1['M4'] = track_data1['real_return'] - track_data1['tracking_return'] * track_data1['beta1_2'].shift(1) \
                        - track_data1['000300'] * track_data1['beta2_2'].shift(1) - track_data1['alpha_2'].shift(1)
    # 标准差之比
    track_data = track_data.dropna()
    track_data1 = track_data1.dropna()
    track_all0 = track_data[['TradingDay', 'tracking_return', 'real_return', '000300', 'r2_1', 'alpha_1',
                             'beta_1', 'M1', 'M2', 'M3']]
    track_all1 = track_data1[['TradingDay', 'r2_2', 'alpha_2', 'beta1_2', 'beta2_2', 'M4']]
    track_all = track_all0.merge(track_all1, on='TradingDay', how='left')
    return track_all


def get_stats_data(request_id, type):
    logger.info('get_funds')
    funds = get_funds_new()
    start_date, end_date = pd.datetime.today() - pd.DateOffset(years=2), pd.datetime.today()
    ratios = pd.DataFrame()
    index_codes = ['000300']
    all_return = get_factors_returns(index_codes, stock_codes=[]).rename(columns={'date': 'TradingDay'})
    for i in range(0, len(funds), 100):
        logger.info('---------{i}---------'.format(i=i))
        funds0 = funds[i: min(i + 100, len(funds))]
        query = """select InnerCode, TradingDay, tracking_return, real_return - 1 real_return
        from holding_tracking_data where InnerCode in ({codes}) and real_return is not null and TradingDay >= '{start}'
        and TradingDay <= '{end}'""".format(codes=','.join(str(i) for i in funds0), start=start_date, end=end_date)
        tracking_return = pd.read_sql(query, DbUtil.get_conn())
        tracking_return = tracking_return.merge(all_return, on='TradingDay', how='left')
        for j in range(10):
            logger.info('~~~~~~~~~~{j}~~~~~~~~~~~~'.format(j=j))
            sub_funds0 = funds0[10 * j: 10 * (j + 1)]
            sub_tracking_return = tracking_return[tracking_return['InnerCode'].isin(sub_funds0)]
            # ratios = get_track_data(sub_tracking_return)
            ratio = sub_tracking_return.groupby('InnerCode').apply(get_track_data2)
            ratios = ratios.append(ratio)
        ratios = ratios.reset_index().drop(['level_1'], axis=1).rename(columns={'000300': 'index_return'})
        DbHandleUtil.save('holding_tracking_data2', ratios)
        ratios = pd.DataFrame()
    return 'success'


def get_funds_new():
    query = """select distinct InnerCode from holding_tracking_data where real_return is not null"""
    funds = pd.read_sql(query, DbUtil.get_conn())['InnerCode'].to_list()
    return funds


"""
    if len(track_data[(track_data['real_error'] > 0.005) | (track_data['real_error'] < -0.005)]) == 0:
        ratio21 = \
            (1 + len(track_data[(track_data['tracking_error'] > 0.005) | (track_data['tracking_error'] < -0.005)])) / \
            (1 + len(track_data[(track_data['real_error'] > 0.005) | (track_data['real_error'] < -0.005)]))
        ratio22 = \
            (1 + len(track_data[(track_data['track_error'] > 0.005) | (track_data['track_error'] < -0.005)])) / \
            (1 + len(track_data[(track_data['real_error'] > 0.005) | (track_data['real_error'] < -0.005)]))
    else:
        ratio21 = len(track_data[(track_data['tracking_error'] > 0.005) | (track_data['tracking_error'] < -0.005)]) / \
            len(track_data[(track_data['real_error'] > 0.005) | (track_data['real_error'] < -0.005)])
        ratio22 = len(track_data[(track_data['track_error'] > 0.005) | (track_data['track_error'] < -0.005)]) / \
            len(track_data[(track_data['real_error'] > 0.005) | (track_data['real_error'] < -0.005)])
    if len(track_data[(track_data['real_error'] > 0.01) | (track_data['real_error'] < -0.01)]) == 0:
        ratio31 = \
            (1 + len(track_data[(track_data['tracking_error'] > 0.01) | (track_data['tracking_error'] < -0.01)])) / \
            (1 + len(track_data[(track_data['real_error'] > 0.01) | (track_data['real_error'] < -0.01)]))
        ratio32 = \
            (1 + len(track_data[(track_data['track_error'] > 0.01) | (track_data['track_error'] < -0.01)])) / \
            (1 + len(track_data[(track_data['real_error'] > 0.01) | (track_data['real_error'] < -0.01)]))
    else:
        ratio31 = len(track_data[(track_data['tracking_error'] > 0.01) | (track_data['tracking_error'] < -0.01)]) / \
            len(track_data[(track_data['real_error'] > 0.01) | (track_data['real_error'] < -0.01)])
        ratio32 = len(track_data[(track_data['track_error'] > 0.01) | (track_data['track_error'] < -0.01)]) / \
            len(track_data[(track_data['real_error'] > 0.01) | (track_data['real_error'] < -0.01)])
"""


def get_holding_index(funds):
    query = """select InnerCode, ReportDate, stock_CRn, stock_CRn_std, turnover, turnover_std, holding_time
    from zhijunfund.fund_rating_portfolio_analysis where InnerCode in ({codes}) and ReportDate >= '2014-07-01'
    and ReportDate <= '2020-08-27'""".format(codes=','.join(str(fund) for fund in funds))
    holding_index = pd.read_sql(query, DbUtil.get_conn())
    return holding_index


def get_fund_tracking_holding_scatter():
    # 截面上画出不同模型的统计指标和持仓指标的散点图，
    # 看是否某一种模型在一种持仓风格下表现明显好于另一种模型，
    # 结果来看并没有
    funds_data = pd.read_excel(r'E:\工作_智君科技\公募基金评测\实时估值v3\1600.xlsx')
    funds = funds_data['InnerCode'].unique()
    holding_index = get_holding_index(funds)
    funds_data = funds_data.merge(holding_index, on='InnerCode', how='left')
    factor_list = ['stock_CRn', 'stock_CRn_std', 'turnover', 'turnover_std', 'holding_time']
    for factor in factor_list:
        plt.scatter(funds_data[factor], funds_data['std_M1'])
        plt.scatter(funds_data[factor], funds_data['std_M2'], color='r')
        plt.scatter(funds_data[factor], funds_data['std_M3'], color='g')
        plt.scatter(funds_data[factor], funds_data['std_M4'], color='y')
        plt.show()


def real_time_value(request_id, type, fund_innercode):
    time1 = time.time()
    query = """select InnerCode from zhijunfund.fund_information where SecuCode = (select MainCode
    from zhijunfund.fund_information where InnerCode = {InnerCode})""".format(InnerCode=fund_innercode)
    fund_innercode0 = pd.read_sql(query, DbUtil.get_conn())['InnerCode'][0]
    query = """select alpha_2, beta1_2, beta2_2 from zhijunfund.holding_tracking_data2 where TradingDay = (
    select max(TradingDay) from zhijunfund.holding_tracking_data2 where alpha_2 is not null and beta1_2 is not null
    and beta2_2 is not null and InnerCode = {fund}) and InnerCode = {fund}""".format(fund=fund_innercode0)
    params = pd.read_sql(query, DbUtil.get_conn())
    if params.empty:
        return pd.DataFrame()
    params = params.iloc[0]
    fund_holding = get_holding_now(fund_innercode0)
    if fund_holding.empty:
        return pd.DataFrame()
    fund_holding = fund_holding.set_index('SecuCode')['AdjustedRatioInNV']
    codes = fund_holding.index
    today = pd.datetime.today()
    query = """select TradingDate from QT_TradingDayNew where TradingDate <= '{today}' and TradingDate >= '{last}'
    and IfTradingDay = 1 and SecuMarket = 83""".format(
        today=today.strftime('%Y-%m-%d'), last=(today - pd.offsets.DateOffset(months=1)).strftime('%Y-%m-%d'))
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))['TradingDate'].drop_duplicates().sort_values()
    last = tradingdays.iloc[-2]
    query = """select code, date, close price from zhijunfund.stock_daily_quote where code in ('{codes}')
    and date = '{last}'""".format(codes="','".join(codes), last=last)
    a_stock_data = pd.read_sql(query, DbUtil.get_conn())
    # 在港股市场中选取以上投资组合从这一报告日到下一报告日的收盘价序列
    query = """select SM.SecuCode code, QT.TradingDay date, QT.ClosePrice price from JYDB.QT_HKDailyQuote QT
    inner join JYDB.HK_SecuMain SM on SM.InnerCode = QT.InnerCode where SM.SecuCode in ('{codes}')
    and QT.TradingDay = '{last}'""".format(codes="','".join(codes), last=last)
    hk_stock_data = pd.read_sql(query, DbUtil.get_conn())
    # 在科创板市场中选取以上投资组合从这一报告日到下一报告日的收盘价序列
    query = """select SM.SecuCode code, LC.TradingDay date, LC.ClosePrice price from JYDB.LC_STIBDailyQuote LC
    inner join JYDB.SecuMain SM on SM.InnerCode = LC.InnerCode where SM.SecuCode in ('{codes}')
    and LC.TradingDay = '{last}'""".format(codes="','".join(codes), last=last)
    kc_stock_data = pd.read_sql(query, DbUtil.get_conn())
    stock_data = pd.concat([a_stock_data, hk_stock_data, kc_stock_data])
    stock_data = stock_data.sort_values(['code', 'date']).reset_index(drop=True)
    last_price = stock_data.groupby('code')['price'].last()

    return_all = {}
    for code in codes:
        while True:
            try:
                price_series = StockMinData.get_df_stock_min_price(code).set_index('day')['price'].apply(
                    lambda x: float(x))
                break
            except:
                pass
        if code in last_price.index:
            return_all[code] = dict((price_series / last_price[code] - 1) * fund_holding[code])
    return_series = pd.DataFrame(return_all).dropna().sum(axis=1)
    query = """select close price from zhijunfund.index_daily_quote where code = '000300'
    and date = '{last}'""".format(codes="','".join(codes), last=tradingdays.iloc[-2])
    last_index_price = pd.read_sql(query, DbUtil.get_conn())['price'][0]
    index_price_series = StockMarketIndex.get_df_stock_market_index('sh000300')
    if index_price_series.empty:
        track_series = params['alpha_2'] + params['beta1_2'] * return_series
    else:
        index_return_series = index_price_series.set_index('day')['index'].apply(
            lambda x: float(x)) / last_index_price - 1
        track_series = params['alpha_2'] + params['beta1_2'] * return_series + params['beta2_2'] * index_return_series
    query = """select UnitNV from JYDB.MF_FundNetValueRe where InnerCode = {fund} and TradingDay = (
    select max(TradingDay) from JYDB.MF_FundNetValueRe where InnerCode = {fund})""".format(fund=fund_innercode)
    UnitNV = pd.read_sql(query, DbUtil.get_conn())['UnitNV'].iloc[0]
    track_series = track_series.reset_index().rename(columns={'index': 'time', 0: 'returns'})
    track_series['UnitNV'] = UnitNV * (1 + track_series['returns'])
    track_series = track_series[track_series['time'] != pd.to_datetime(
        pd.datetime(last.year, last.month, last.day, 13, 0))]
    time2 = time.time()
    logger.info('############{time}############'.format(time=time2 - time1))
    return {'track_series': track_series, 'UnitNV': UnitNV}


def get_holding_now(fund):
    # q = """select max(InfoPublDate) max_date from MF_KeyStockPortfolio where InnerCode = {fund} union
    # select max(InfoPublDate) max_date from MF_StockPortfolioDetail where InnerCode = {fund}""".format(fund=fund)
    # max_info_date = pd.read_sql(q, DbUtil.get_conn('jydb'))
    q = """select max(InfoPublDate) max_date from MF_KeyStockPortfolio where InnerCode = {fund}""".format(fund=fund)
    max_info_date = pd.read_sql(q, DbUtil.get_conn('jydb'))
    if len(max_info_date) == 0:
        return pd.DataFrame()
    max_info_date = max_info_date['max_date'].max()
    fund_holding = merge_fund_portfolio_data(fund, max_info_date, max_info_date)
    if fund_holding.empty:
        return pd.DataFrame()
    fund_holding = fund_holding[fund_holding['StockInnerCode'] != 6455][['SecuCode', 'AdjustedRatioInNV']]
    return fund_holding


def get_holding_now_cache(fund):
    redis_client = RedisUtil.get_redis_client()
    key = 'zhijunfund-python:real_time_valuation:get_holding_now_cache:' + str(fund)

    df_bytes_from_redis = redis_client.get(key)

    if df_bytes_from_redis:
        df_from_redis = pickle.loads(df_bytes_from_redis)
        return df_from_redis
    else:
        df = get_holding_now(fund)
        if not df.empty:
            df_bytes = pickle.dumps(df)
            redis_client.set(key, df_bytes, 10 * 3600)
        return df


def get_last_NV_cache(request_id, type, min_time, fund_innercode):
    fund_innercode0 = RealTimeValuationResource.get_innercode_by_innercode_cache(fund_innercode)

    params = RealTimeValuationResource.get_holding_tracking_data2_by_innercode_cache(fund_innercode0)

    if not params:
        return pd.DataFrame()
    fund_holding = get_holding_now_cache(fund_innercode0)
    if fund_holding.empty:
        return pd.DataFrame()
    fund_holding = fund_holding.set_index('SecuCode')['AdjustedRatioInNV']
    codes = fund_holding.index

    stock_now_price = RealTimeValuationResource.get_stock_codes_nv(min_time, list(codes))
    if not stock_now_price:
        return pd.DataFrame()
    return_now = pd.DataFrame(stock_now_price)

    stock_now = fund_holding.reset_index().merge(return_now[[0]].rename(columns={0: 'returns'}),
                                                 left_index=True, right_index=True)

    stock_now['returns'] = stock_now['returns'].apply(lambda x: float(x))
    stock_return_now = (stock_now['AdjustedRatioInNV'] * stock_now['returns']).sum() / 100
    index_now = RealTimeValuationResource.get_stock_index_price(min_time, "sh000300")
    if not index_now:
        return pd.DataFrame()

    today = pd.datetime.today()
    tradingdays = RealTimeValuationResource.get_tradingDate_today_cache(fund_innercode, today)

    last_index_price = RealTimeValuationResource.get_price_today_cache(fund_innercode, codes, tradingdays)

    index_return_now = index_now / last_index_price - 1

    UnitNV = RealTimeValuationResource.get_UnitNV_by_innercode_cache(fund_innercode, tradingdays)

    track_return_now = params['alpha_2'] + params['beta1_2'] * stock_return_now + params['beta2_2'] * index_return_now

    UnitNV_now = UnitNV * (1 + track_return_now)
    UnitNV_change = UnitNV * track_return_now
    date1 = min_time[0:4] + "-" + min_time[4:6] + "-" + min_time[6:8]
    date2 = min_time[8:10] + ":" + min_time[10:12] + ":" + "00"
    time_now = [date1, date2]
    return {'track_return_now': track_return_now, 'UnitNV_now': UnitNV_now,
            'UnitNV_change': UnitNV_change, 'time_now': time_now}


def get_last_NV(request_id, type, fund_innercode):
    query = """select InnerCode from zhijunfund.fund_information where SecuCode = (select MainCode
    from zhijunfund.fund_information where InnerCode = {InnerCode})""".format(InnerCode=fund_innercode)
    fund_innercode0 = pd.read_sql(query, DbUtil.get_conn())['InnerCode'][0]
    query = """select alpha_2, beta1_2, beta2_2 from zhijunfund.holding_tracking_data2 where TradingDay = (
    select max(TradingDay) from zhijunfund.holding_tracking_data2 where alpha_2 is not null and beta1_2 is not null
    and beta2_2 is not null and InnerCode = {fund}) and InnerCode = {fund}""".format(fund=fund_innercode0)
    params = pd.read_sql(query, DbUtil.get_conn())
    if params.empty:
        return pd.DataFrame()
    params = params.iloc[0]
    fund_holding = get_holding_now(fund_innercode0)
    if fund_holding.empty:
        return pd.DataFrame()
    fund_holding = fund_holding.set_index('SecuCode')['AdjustedRatioInNV']
    codes = fund_holding.index
    return_now = pd.DataFrame(StockMarketIndex.get_json_current_stock_price(list(codes))['index_data'])
    stock_now = fund_holding.reset_index().merge(return_now[[0]].rename(columns={0: 'returns'}),
                                                 left_index=True, right_index=True)
    stock_now['returns'] = stock_now['returns'].apply(lambda x: float(x))
    stock_return_now = (stock_now['AdjustedRatioInNV'] * stock_now['returns']).sum() / 100
    index_now = float(StockMarketIndex.get_json_current_stock_market_index(['sh000300'])['index_data'][0][3])
    today = pd.datetime.today()
    query = """select TradingDate from QT_TradingDayNew where TradingDate <= '{today}' and TradingDate >= '{last}'
    and IfTradingDay = 1 and SecuMarket = 83""".format(
        today=today.strftime('%Y-%m-%d'), last=(today - pd.offsets.DateOffset(months=1)).strftime('%Y-%m-%d'))
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))['TradingDate'].drop_duplicates().sort_values()
    query = """select close price from zhijunfund.index_daily_quote where code = '000300'
    and date = '{last}'""".format(codes="','".join(codes), last=tradingdays.iloc[-2])
    last_index_price = pd.read_sql(query, DbUtil.get_conn())['price'][0]
    index_return_now = index_now / last_index_price - 1
    query = """select UnitNV from JYDB.MF_FundNetValueRe where InnerCode = {fund} and TradingDay = (
    select max(TradingDay) from JYDB.MF_FundNetValueRe where InnerCode = {fund})""".format(fund=fund_innercode0)
    UnitNV = pd.read_sql(query, DbUtil.get_conn())['UnitNV'].iloc[0]
    track_return_now = params['alpha_2'] + params['beta1_2'] * stock_return_now + params['beta2_2'] * index_return_now
    UnitNV_now = UnitNV * (1 + track_return_now)
    UnitNV_change = UnitNV * track_return_now
    time_now = [return_now[30].iloc[0], return_now[31].iloc[0]]
    return {'track_return_now': track_return_now, 'UnitNV_now': UnitNV_now,
            'UnitNV_change': UnitNV_change, 'time_now': time_now}


def get_holding_now1(request_id, type, fund_innercode):
    q = """select max(InfoPublDate) max_date from MF_KeyStockPortfolio where InnerCode = {fund}
    """.format(fund=fund_innercode)
    max_info_date = pd.read_sql(q, DbUtil.get_conn('jydb'))
    if len(max_info_date) == 0:
        return pd.DataFrame()
    max_info_date = max_info_date['max_date'].max()
    fund_holding = merge_fund_portfolio_data(fund_innercode, max_info_date, max_info_date)
    if fund_holding.empty:
        return pd.DataFrame()
    fund_holding = fund_holding[fund_holding['StockInnerCode'] != 6455][['SecuCode', 'AdjustedRatioInNV']]
    return fund_holding


def abc(request_id, type, fund_innercode):
    q = """select SM.SecuCode from JYDB.SecuMain SM inner join JYDB.MF_KeyStockPortfolio ksp
    on ksp.StockInnerCode = SM.InnerCode where ksp.InnerCode = {fund} and ksp.ReportDate = '2020-03-31'
    """.format(fund=fund_innercode)
    codes = pd.read_sql(q, DbUtil.get_conn())['SecuCode'].to_list()
    return_now = pd.DataFrame(StockMarketIndex.get_json_current_stock_price(list(codes))['index_data'])
    index_now = float(StockMarketIndex.get_json_current_stock_market_index(['sh000300'])['index_data'][0][3])
    return {'return_now': return_now, 'index_now': index_now}


def cde(request_id, type, fund_innercode):
    q = """select SM.SecuCode from JYDB.SecuMain SM inner join JYDB.MF_KeyStockPortfolio ksp
    on ksp.StockInnerCode = SM.InnerCode where ksp.InnerCode = {fund} and ksp.ReportDate = '2020-03-31'
    """.format(fund=fund_innercode)
    codes = pd.read_sql(q, DbUtil.get_conn())['SecuCode'].to_list()
    price_series = []
    for code in codes:
        while True:
            try:
                price_sery = StockMinData.get_df_stock_min_price(code).set_index('day')['price'].apply(
                    lambda x: float(x))
                break
            except:
                pass
        price_series.append(price_sery)
    return price_series


if __name__ == '__main__':
    pass
