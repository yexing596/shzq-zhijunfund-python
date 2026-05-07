import pandas as pd
import numpy as np
import re
import datetime as dt
from datetime import datetime
from dateutil.relativedelta import relativedelta
import re

from app.model.fund_indicators_calculator_custom import cal_all_indicators_custom, get_index_price_custom
from app.model.fund_return_risk import get_risk_earnings_new
from app.repository import MF_FundManagerNew as MF_fn, index_daily_quote
from app.repository import MF_AssetAllocation as MF_Asset
from app.repository import fund_manager_index as fmi
from app.repository import fund_information as fi
from app.repository import QT_IndexQuote as QT_index
from app.repository import MF_FundNetValueRe as MF_fnv
from app.repository import MF_InvestIndustry as MF_ii
from app.repository import MF_StockPortfolioDetail as MF_spd
from app.repository import LC_ExgIndustry as LC_ei
from app.repository import MF_KeyStockPortfolio as MF_ksp
from app.repository import MF_BondPortifolioStru as MF_bps
from app.repository import MF_BondCreditGrading as MF_bcg
from app.repository import MF_BondPortifolioDetail as MF_bpd
from app.repository import MF_QDIIAssetAllocation as MF_QDAsset
from app.repository import MF_QDIIPortfolioDetail as MF_QDpd
from app.repository import MF_QDIIPortfolioIndustry as MF_QDpi
from app.repository import MF_IncomeStatementNew as MF_isn
from app.repository import mfm_annual_return as mar
from app.repository import fund_type as ft
from app.repository.manager_funds import get_fund_pool
from app.repository.mf_return import manager_platform_get_fund_nv
from app.model.product_summary import get_index_price_from_daily_quote, get_index_return
from app.model import fund_company_info as fci
from app.model import fund_return_risk as frr
from app.model.sync_manager_funds import get_manager_funds_performance
# from app.model.fund_manager_profile_remark import combine_overlapping_datetime
from app.repository.mfm_interval_return import *
from app.repository.mfm_indicator_mean import *
from app.repository.index_indicators import get_index_indicator
from app.repository.fund_change_new import get_fund_change_date, convert_codes
from app.repository.index_daily_quote import get_index_data, get_index_growth_rate_by_period, calculate_index_return_by_period
from app.repository.QT_TradingDayNew import *
from app.repository.mf_mfreturn import get_last_mf_nv_date_before_date, get_daily_growth, \
    get_monetary_fund_historical_return, get_mfund_return_by_period
from app.repository.mf_return import get_funds_returns, get_fund_return_by_date_and_period
from app.repository.manager_funds import get_manager_total_funds_by_date
from app.repository.fund_size import get_last_funds_size_by_date
from app.repository.fund_hist_type import get_funds_type_by_date, get_fund_type_by_date, \
    get_fund_hist_types, get_maincode_hist_types
from app.repository.fund_manager_information import get_manager_info
from app.model.fund_manager_review_v15 import get_manager_top10_stock, get_manager_all_stock
import statsmodels.api as sm
from arch.univariate import ZeroMean, EWMAVariance
from app.utils import *
from app.common.log import logger
from app.repository import fund_manager_radar_chart
from app.repository.index_indicators import *
from app.model.fund_indicators_calculator import find_week_first_day, find_first_day
from app.model.indicator_calculator import calculate_interval_return
# %%
def combine_overlapping_datetime(data):
    """
    Combine overlapping time periods.
    Primarily intended for calculating
    management experience lengths of
    various kinds.

    Parameters
    ----------
    data: DataFrame
        with only 2 columns of datetime type
        1st column is start dates
        2nd column is end dates
        column names will be preserved as they were

    Returns
    -------
    DataFrame of the same format as the input
    """

    cols = data.columns.tolist()
    data = data.sort_values(by=cols[0])  # sort asc by start dates
    result = pd.DataFrame()

    while data.shape[0] > 1:
        # If the first 2 periods are overlapped, combine them.
        if data.iloc[1, 0] <= data.iloc[0, 1]:
            begin = data.iloc[0, 0]
            if data.iloc[0, 1] <= data.iloc[1, 1]:
                end = data.iloc[1, 1]
            else:
                end = data.iloc[0, 1]
            row = pd.DataFrame(data={
                cols[0]: [begin],
                cols[1]: [end]
            })
            data = data.iloc[2:]
            data = pd.concat([row, data], ignore_index=True)
        # If the first 2 periods are not overlapped,
        # move the first period to result.
        else:
            result = result.append(data.iloc[0])
            data = data.iloc[1:]

    result = result.append(data.iloc[0])
    result = result.reset_index(drop=True)

    return result


def max_retrace(net_list):
    draw_down_list = (np.maximum.accumulate(net_list) - net_list) / np.maximum.accumulate(net_list)

    return draw_down_list


def get_manager_enddate_nowadays(personal_code, manager_type):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """select max(TradingDay) max_date, min(TradingDay) min_date from fund_manager_index
            where PersonalCode = %s and if_fill = 0
            """ % (personal_code)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select max(TradingDay) max_date, min(TradingDay) min_date
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s 
            and ComputeType = 0
            and SpliceClass in %s
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


# 接口业绩走势时段
def manager_index_curve_time_period(personal_id, manager_type, end_date):
    manager_type = int(manager_type)
    manager_data = get_manager_enddate_nowadays(personal_id, manager_type)
    if len(manager_data) == 0:
        return pd.DataFrame()
    else:
        start_date = manager_data['min_date'].iloc[0]
        # pre_tradingday = get_pre_tradingday(start_date, day_num=1)
        end_date = manager_data['max_date'].iloc[0]
        # tradingdays = get_trading_days(pre_tradingday, end_date)
        end_list = [end_date] * 9
        # year_start = manager_data[manager_data['TradingDay'] <
        #                         pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0))]['TradingDay']
        # year_start = max(start_date, max(year_start))
        year_start = max(start_date, pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0)))
        start_list = [start_date, year_start]
        for i in [3, 6, 12, 36, 60, 84, 120]:
            # period_start = manager_data[manager_data['TradingDay'] <
            #             end_date + relativedelta(months=-i) + relativedelta(days=1)]['TradingDay']
            period_start = end_date + relativedelta(months=-i) + relativedelta(days=1)
            start_list.append(max(start_date, period_start))
            # if len(period_start) != 0:
            # start_list.append(max(start_date, max(period_start)))
            # else:
            #     start_list.append(start_date)
        period_list = ['since_founded', 'year_start', 'three_months', 'six_months',
                       'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years']
        fund_periods = pd.DataFrame({'period_name': period_list,
                                     'start_date': start_list,
                                     'end_date': end_list})
        return fund_periods


# 接口业绩走势
def manager_index_curve(personal_id, manager_type, index_code, begin, end):
    manager_type = int(manager_type)
    if manager_type < 100:
        query = """select b.TradingDate TradingDay, a.manager_index_r, a.if_fill from jydb.QT_TradingDayNew b
        left join fund_manager_index a
        on b.TradingDate = a.TradingDay and a.PersonalCode = '%s' and b.TradingDate between '%s' and '%s'
        where b.IfTradingDay = 1 AND b.SecuMarket = 83 order by b.TradingDate
        """ % (personal_id, begin, end)
        manager_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    else:
        if manager_type == 101:
            splice_class = [1, 10103100]
        elif manager_type == 102:
            splice_class = [2, 10103102]
        elif manager_type == 103:
            splice_class = [3, 10103101]
        elif manager_type == 104:
            splice_class = [10103103]
        elif manager_type == 105:
            splice_class = [10103104]
        elif manager_type == 106:
            splice_class = [10103105]
        elif manager_type == 107:
            splice_class = [10103106]
        elif manager_type == 108:
            splice_class = [10103107]
        elif manager_type == 109:
            splice_class = [10103108]
        else:
            splice_class = [0]
        query = """
        select distinct b.TradingDate TradingDay, a.NVRDailyGrowthRate manager_index_r, a.IsFilled if_fill
        from jydb.QT_TradingDayNew b
        left join SHZQ_FundSpliceNetValue_D a
        on b.TradingDate = a.TradingDay and a.PersonalCode = %s
        and a.ComputeType = 0
        and a.SpliceClass in %s
        where b.IfTradingDay = 1 AND b.SecuMarket = 83 and b.TradingDate between '%s' and '%s'
		order by b.TradingDate
        """ % (personal_id, str(tuple(splice_class)).replace(',)', ')'), begin, end)
        manager_data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    # manager_data = fmi.get_manager_index(personal_id, manager_type)

    begin = pd.to_datetime(begin)
    end = pd.to_datetime(end)
    logger.info('manager_data length: %s' % (len(manager_data)))
    if len(manager_data) == 0 or len(manager_data[manager_data['TradingDay'] >= begin]) == 0:
        return pd.DataFrame()
    # manager_sub = manager_data[manager_data['TradingDay'] < begin]
    # if not manager_sub.empty:
    #     begin = manager_sub['TradingDay'].iloc[-1]
    begin = get_last_tradingday_before_date(manager_data[manager_data['TradingDay'] >= begin]['TradingDay'].min())
    index_data = get_index_data(index_code, manager_data['TradingDay'].min(),
                                manager_data['TradingDay'].max())
    index_data = index_data.rename(columns={'rf': 'r_base'})
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='left')
    # manager_data[['manager_index_r', 'r_base']] = manager_data[['manager_index_r', 'r_base']].fillna(0)
    manager_data = manager_data[(manager_data['TradingDay'] > begin) &
                                (manager_data['TradingDay'] <= end)]
    total_length = len(manager_data)
    logger.info('manager_data length: %s' % (len(manager_data)))
    if manager_data.empty:
        return pd.DataFrame()
    manager_begin = pd.DataFrame({'TradingDay': [begin], 'manager_index_r': [0], 'r_base': [0], 'if_fill': [0]})
    manager_data = manager_data.append(manager_begin)
    manager_data = manager_data.sort_values('TradingDay').reset_index(drop=True)
    manager_data['manager_index'] = (manager_data['manager_index_r'] + 1).cumprod()
    manager_data['base'] = (manager_data['r_base'] + 1).cumprod()
    manager_data['manager_index_drawdown'] = - max_retrace(manager_data['manager_index'].ffill())
    manager_data['base_drawdown'] = - max_retrace(manager_data['base'].ffill())
    manager_data.loc[manager_data['base'].isnull(), 'base_drawdown'] = np.nan
    manager_data['manager_index'] = manager_data['manager_index'] - 1
    manager_data.loc[manager_data['manager_index'].isnull(), 'manager_index_drawdown'] = np.nan
    manager_data['base'] = manager_data['base'] - 1
    missing_rate = len(manager_data[manager_data['manager_index'].isnull()])/total_length
    result = {'manager_data': manager_data, 'missing_rate': missing_rate}
    return result


# 代表基金业绩选择基金接口：
def represent_fund_select(request_id, type, personal_id, end_date, if_main=1):
    end_date = pd.to_datetime(end_date)
    # fund_pool = get_fund_pool(personal_id)
    # fund_pool = fund_pool[fund_pool['EndDate'].isnull()].sort_values('Performance', ascending=False)
    # funds_under_management = get_funds_under_management_by_date(personal_id, end_date)
    # logger.info(funds_under_management)

    funds_under_managements = get_manager_total_funds_by_date(personal_id, end_date)
    funds_under_management = funds_under_managements[(funds_under_managements['dimission_date'].isnull()) |
                                                     (funds_under_managements['dimission_date'] >= end_date)]

    if funds_under_management.empty:
        funds_under_management = funds_under_managements[funds_under_managements['dimission_date'] ==
                                                         funds_under_managements['dimission_date'].max()]
    funds_under_management = funds_under_management.rename(columns={'fund_code': 'secucode'})
    logger.info(funds_under_management)
    if if_main == 1:
        secucodes = funds_under_management['main_secucode'].unique().tolist()
        funds_under_management = funds_under_management[funds_under_management['secucode'] ==
                                                        funds_under_management['main_secucode']]
    else:
        secucodes = funds_under_management['secucode'].tolist()
    if len(secucodes) > 0:
        fund_types = get_funds_type_by_date(secucodes, end_date)
        funds_under_management = funds_under_management.merge(fund_types[['secucode', 'third_class_type']],
                                                              on='secucode', how='left')
        funds_under_management = funds_under_management.rename(columns={'third_class_type': 'fund_type'})
        funds_under_management['dimission_date_temp'] = funds_under_management['dimission_date']
        funds_under_management.loc[
            funds_under_management['dimission_date'] > end_date, 'dimission_date_temp'] = end_date
        funds_under_management['dimission_date_temp'] = funds_under_management['dimission_date_temp'].fillna(end_date)
        funds_under_management = get_manager_funds_performance(funds_under_management)
        funds_under_management['management_time'] = (funds_under_management['dimission_date_temp'] -
                                                     funds_under_management['accession_date']).dt.days
        fund_info = fi.get_fund_innercodes(secucodes)
        fund_info= fund_info.rename(columns={'SecuAbbr': 'ChiNameAbbr'})
        funds_under_management = funds_under_management.merge(fund_info[['SecuCode', 'InnerCode', 'ChiNameAbbr']],
                                                              left_on='secucode', right_on='SecuCode', how='left')
        represent_funds = funds_under_management[funds_under_management['management_time'] >= 90]
        if not represent_funds.empty:
            represent_funds = represent_funds.sort_values(by='performance', ascending=False).reset_index(level=0, drop=True)
        else:
            represent_funds = funds_under_management.sort_values(by='performance', ascending=False).reset_index(level=0, drop=True)
        secucode = represent_funds['secucode'].iloc[0]
        funds_under_management['represent'] = 0
        funds_under_management.loc[funds_under_management['SecuCode'] == secucode, 'represent'] = 1
        funds_under_management = funds_under_management.sort_values(by='performance', ascending=False)
    else:
        funds_under_management = pd.DataFrame(columns=['InnerCode', 'SecuCode', 'ChiNameAbbr', 'represent'])
    # if len(fund_pool) == 0:
    #     return pd.DataFrame()
    # temp = fund_pool[fund_pool['ManagementTime'] >= 60].head(1)
    # if len(temp) != 0:
    #     fund_pool['represent'] = 0
    #     fund_pool.loc[fund_pool['InnerCode'].isin(temp['InnerCode']), 'represent'] = 1
    # else:
    #     fund_pool['represent'] = [1] + [0] * (len(fund_pool) - 1)

    return funds_under_management[['InnerCode', 'SecuCode', 'ChiNameAbbr', 'represent']]


def represent_fund_curve(request_id, type, fund_secucodes, start_date, end_date):
    # fund_pool = get_fund_pool(personal_id)
    # fund_pool = fund_pool[fund_pool['EndDate'].isnull()]
    # fund_pool = fund_pool[fund_pool['InnerCode'].isin(inner_code_list)]
    # secucode_list = fund_pool['SecuCode'].tolist()
    # fund_pool.index = fund_pool.SecuCode
    fund_info = fi.get_fund_innercodes(fund_secucodes)
    last_tradingday = get_last_tradingday_before_date(start_date)
    mf_funds_return = get_monetary_fund_historical_return(fund_secucodes, start_date, end_date)
    # mf_funds_return = mf_funds_return.rename(columns={'TradingDay': 'EndDate'})
    funds_return = get_funds_returns(fund_secucodes, start_date, end_date)
    # funds_return = funds_return.rename(columns={'TradingDay': 'EndDate'})
    funds_return = funds_return.append(mf_funds_return)
    if len(funds_return) == 0:
        return {}
    start = funds_return.groupby('SecuCode')['TradingDay'].min().max()
    end = funds_return.groupby('SecuCode')['TradingDay'].max().min()
    if start >= end:
        return {}
    funds_return = funds_return.merge(fund_info[['SecuCode', 'SecuAbbr']], on='SecuCode', how='left')
    funds_return_pivot = funds_return.pivot_table(values='log_return', index='TradingDay', columns='SecuAbbr')
    df_start = pd.DataFrame(data=0, columns=funds_return_pivot.columns, index=[last_tradingday])
    funds_return_pivot = funds_return_pivot.append(df_start)
    funds_return_pivot = funds_return_pivot.sort_index()
    funds_cum_return_pivot = np.exp(funds_return_pivot.cumsum()) - 1
    funds_cum_return = funds_cum_return_pivot.reset_index().rename(columns={'index': 'TradingDay'})
    # data_use.reset_index(inplace=True)
    return funds_cum_return


# =============== 收益与风险部分 ======================#
def get_monthly_return(data, frequency):
    data_use = data.copy()
    data_use.index = data_use.TradingDay
    result = data_use[['r_base', 'manager_index_r']].resample(frequency).apply(
        lambda x: (x + 1).cumprod().iloc[-1] if len(x) > 0 else np.nan)
    result['r_base'] = result['r_base'] - 1
    result['manager_index_r'] = result['manager_index_r'] - 1
    result['TradingDay'] = data_use['TradingDay'].resample(frequency).last()
    return result.dropna().reset_index(drop=True)


# 收益与分布 时段接口
# 使用manager_index_curve_time_period(personal_id, manager_type)


# 收益及分布
def return_and_distribution(personal_id, manager_type, index_code, begin, end, frequency):
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    manager_data = manager_data[(manager_data['TradingDay'] >= begin) &
                                (manager_data['TradingDay'] <= end)]
    if len(manager_data) == 0:
        return pd.DataFrame()
    index_data = get_index_data(index_code, begin, end)
    # index_data = QT_index.index_price(index_code, begin, end)
    # index_data['r_base'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
    # index_data = index_data[['Tradingday', 'r_base']]
    # index_data.columns = ['TradingDay', 'r_base']
    index_data = index_data.rename(columns={'rf': 'r_base'})
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='outer')
    manager_data = manager_data.fillna(0)
    manager_data = get_monthly_return(manager_data, frequency)

    if not manager_data.empty:
        return_distribution = get_monthly_return_distribution(manager_data)
        return_distribution_by_zero = get_monthly_return_distribution_by_zero(manager_data)
        result = {'manager_and_index_return': manager_data,
                  'return_distribution': return_distribution,
                  'return_distribution_by_zero': return_distribution_by_zero}
    else:
        result = dict({})
    return result


def get_monthly_return_distribution(fund_and_index_monthly_return):
    fund_monthly_return = (100 * fund_and_index_monthly_return['manager_index_r']).tolist()
    index_monthly_return = (100 * fund_and_index_monthly_return['r_base']).tolist()
    returns = fund_monthly_return + index_monthly_return
    num_bin = 8
    bin_range = np.int((np.int(np.abs(np.min(returns)) + np.abs(np.max(returns))) + 1) / num_bin) + 1
    bin_lims = np.array([np.int(np.min(returns)) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
    hist1_num, _ = np.histogram(fund_monthly_return, bins=bin_lims)
    hist2_num, _ = np.histogram(index_monthly_return, bins=bin_lims)
    hist1 = hist1_num / hist1_num.sum()
    hist2 = hist2_num / hist2_num.sum()
    i = 0
    for i in np.arange(num_bin) + 1:
        if hist1[num_bin - i] != 0 or hist2[num_bin - i] != 0:
            break
    if i != 1:
        hist1 = hist1[: - i + 1]
        hist2 = hist2[: - i + 1]
        hist1_num = hist1_num[: - i + 1]
        hist2_num = hist2_num[: - i + 1]
        bin_lims = bin_lims[: - i + 1]
    return_distribution = pd.DataFrame({'fund_return_distribution': list(hist1),
                                        'index_return_distribution': list(hist2),
                                        'fund_return_num': list(hist1_num),
                                        'index_return_num': list(hist2_num)})
    bin_lims = pd.DataFrame({'bin_lims': list(bin_lims / 100)})
    return_distribution = {'return_distribution': return_distribution,
                           'bin_lims': bin_lims}
    return return_distribution


def get_monthly_return_distribution_by_zero(fund_and_index_monthly_return):
    fund_lower_than_zero_num = len(fund_and_index_monthly_return[
                                       fund_and_index_monthly_return['manager_index_r'] <= 0])
    fund_higher_than_zero_num = len(fund_and_index_monthly_return[
                                        fund_and_index_monthly_return['manager_index_r'] > 0])
    index_lower_than_zero_num = len(fund_and_index_monthly_return[
                                        fund_and_index_monthly_return['r_base'] <= 0])
    index_higher_than_zero_num = len(fund_and_index_monthly_return[
                                         fund_and_index_monthly_return['r_base'] > 0])
    total_num = len(fund_and_index_monthly_return)
    fund_lower_than_zero_ratio = fund_lower_than_zero_num / total_num
    fund_higher_than_zero_ratio = fund_higher_than_zero_num / total_num
    index_lower_than_zero_ratio = index_lower_than_zero_num / total_num
    index_higher_than_zero_ratio = index_higher_than_zero_num / total_num
    return_distribution_by_zero = pd.DataFrame({'fund_lower_than_zero_num':
                                                    [fund_lower_than_zero_num],
                                                'fund_higher_than_zero_num':
                                                    [fund_higher_than_zero_num],
                                                'index_lower_than_zero_num':
                                                    [index_lower_than_zero_num],
                                                'index_higher_than_zero_num':
                                                    [index_higher_than_zero_num],
                                                'fund_lower_than_zero_ratio':
                                                    [fund_lower_than_zero_ratio],
                                                'fund_higher_than_zero_ratio':
                                                    [fund_higher_than_zero_ratio],
                                                'index_lower_than_zero_ratio':
                                                    [index_lower_than_zero_ratio],
                                                'index_higher_than_zero_ratio':
                                                    [index_higher_than_zero_ratio]})
    return return_distribution_by_zero


# 区间收益 获取默认截止日期接口
def get_end_date(personal_id, manager_type, end_date):
    manager_type = int(manager_type)
    end_date = fmi.get_max_date(personal_id, manager_type, end_date)
    if pd.isnull(end_date):
        return {}
    end_date = end_date.strftime('%Y-%m-%d')
    return end_date


# 区间收益接口
def manager_interval_return(personal_id, manager_type, index_code, end_date):
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    if type(end_date) == str:
        end_date = pd.to_datetime(end_date)
    manager_data = manager_data[manager_data['TradingDay'] <= end_date]
    if len(manager_data) == 0 or end_date > datetime.today():
        return pd.DataFrame()
    index_data = get_index_data(index_code, manager_data['TradingDay'].min(),
                                manager_data['TradingDay'].max())
    # index_data = QT_index.index_price(index_code, manager_data['TradingDay'].min(), end_date)
    # index_data['r_base'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
    # index_data = index_data[['Tradingday', 'r_base']]
    # index_data.columns = ['TradingDay', 'r_base']
    index_data = index_data.rename(columns={'rf': 'r_base'})
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='inner')
    first_data = pd.DataFrame({'TradingDay': [manager_data['TradingDay'].min() - relativedelta(days=1)],
                               'manager_index_r': [0],
                               'r_base': [0]})
    manager_data = first_data.append(manager_data)
    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years', 'since_founded']
    start_list = [pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0))]
    for i in [1, 3, 6, 12, 36, 60]:
        start_list.append(end_date + relativedelta(months=-i))
    start_list.append(manager_data['TradingDay'].min())
    manager_return_list = []
    base_return_list = []
    for start_date in start_list:
        temp = manager_data[manager_data['TradingDay'] >= start_date]
        temp.loc[temp.index[0], ['manager_index_r', 'r_base']] = 0
        manager_return_list.append((temp['manager_index_r'] + 1).cumprod().iloc[-1] - 1)
        base_return_list.append((temp['r_base'] + 1).cumprod().iloc[-1] - 1)
    result_data = pd.DataFrame({'intervals': start_names,
                                'manager_interval_returns': manager_return_list,
                                'index_interval_returns': base_return_list})
    return {'interval_returns': result_data, 'start': manager_data['TradingDay'].min().strftime('%Y-%m-%d')}


# 区间最大回撤接口
def manager_interval_draw_down(personal_id, manager_type, index_code, end_date):
    end_date = pd.to_datetime(end_date)
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    manager_data = manager_data[manager_data['TradingDay'] <= end_date]
    if len(manager_data) == 0 or end_date > datetime.today():
        return pd.DataFrame()
    index_data = get_index_data(index_code, manager_data['TradingDay'].min(),
                                manager_data['TradingDay'].max())
    index_data = index_data.rename(columns={'rf': 'r_base'})
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='outer')
    manager_data[['manager_index_r', 'r_base']] = manager_data[['manager_index_r', 'r_base']].fillna(0)
    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years', 'five_years', 'since_founded']
    start_list = [pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0))]
    for i in [1, 3, 6, 12, 36, 60]:
        start_list.append(end_date + relativedelta(months=-i) + relativedelta(days=1))
    start_list.append(manager_data['TradingDay'].min())
    manager_return_list = []
    base_return_list = []
    for start_date in start_list:
        temp = manager_data[manager_data['TradingDay'] >= start_date]
        temp_start = pd.DataFrame({'TradingDay': [start_date + relativedelta(days=-1)], 'manager_index_r': [0],
                                   'r_base': [0]})
        temp = temp.append(temp_start)
        temp = temp.sort_values(by='TradingDay').reset_index(level=0, drop=True)
        # temp.loc[temp.index[0], ['manager_index_r', 'r_base']] = 0
        temp['manager_index'] = (temp['manager_index_r'] + 1).cumprod()
        temp['base'] = (temp['r_base'] + 1).cumprod()
        manager_return_list.append(-max_retrace(temp['manager_index']).max())
        base_return_list.append(-max_retrace(temp['base']).max())
    result_data = pd.DataFrame({'intervals': start_names,
                                'manager_max_draw_down': manager_return_list,
                                'base_max_draw_down': base_return_list})
    return {'interval_mdds': result_data, 'start': manager_data['TradingDay'].min().strftime('%Y-%m-%d')}

def return_and_risk_indicators(personal_id, manager_type, index_code, begin, end, frequency,interest_code='deposit_1Y'):
    fund_ret_all = dict()
    start_date_xz = (pd.to_datetime(begin) - dt.timedelta(days=90)).strftime("%Y-%m-%d")
    start_date = begin
    end_date = end
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    manager_data = manager_data[(manager_data['TradingDay'] >= start_date_xz) &
                                (manager_data['TradingDay'] <= end)]
    if len(manager_data) == 0:
        return pd.DataFrame()

    manager_data['log_return'] = np.log(1+manager_data['manager_index_r'])

    fund_ret = manager_data.rename(columns={'log_return': 'fund_return','TradingDay':'end_date'})
    fund_ret['end_date'] = fund_ret['end_date'].apply(lambda x: pd.to_datetime(x))

    fund_ret_all[personal_id] = fund_ret

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    benchmark_index_price = index_daily_quote.get_index_price_from_daily_quote(index_code, start_date_xz, end_date)
    b_mark = get_index_return(benchmark_index_price)
    b_mark = b_mark.rename(columns={'log_return': 'index_return'})
    b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))

    b_mark_fund = b_mark.rename(columns={'index_return': 'fund_return'})
    fund_ret_all[index_code] = b_mark_fund

    ##20240920新增无风险收益计算
    interest_dict = {'deposit_1Y':'一年期定存','gb_10Y':'10年期国债利率','gb_1Y':'1年期国债利率','GC007':'上交所七天回购利率','FR007':'银行间七天回购利率'}
    risk_rate = get_risk_earnings_new(interest_dict[interest_code], start_date_xz, end_date)

    res = list()
    ## 指标计算
    try:
        for custom_code, fund_ret in fund_ret_all.items():
            indicators = cal_all_indicators_custom(fund_ret, b_mark, risk_rate, start_date, end_date,frequency)
            indicators.append(custom_code)
            res.append(indicators)

        result = pd.DataFrame(res)

        result.columns = ['end_date',
                          'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility',
                          'non_volatility',
                          'sharpe',
                          'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                          'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                          'maximum_drawdown_recovery_months_number',
                          'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor',
                          'calmar',
                          'non_calmar',
                          'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                          'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level',
                          'ex_positive_ratio',
                          'ex_positive_level', 'new_high_num', 'new_high_probability',
                          'period_start', 'code']

        # out.append(tmp)
    except Exception as e:
        print(e)
        return None
    return result

# 收益风险指标接口
def return_and_risk_indicators_old(personal_id, manager_type, index_code, begin, end, frequency):
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    manager_data = manager_data[(manager_data['TradingDay'] >= begin) &
                                (manager_data['TradingDay'] <= end)]
    if len(manager_data) == 0:
        return pd.DataFrame()

    index_data = get_index_data(index_code, begin, end)
    # index_data = QT_index.index_price(index_code, begin, end)
    # index_data['r_base'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
    # index_data = index_data[['Tradingday', 'r_base']]
    # index_data.columns = ['TradingDay', 'r_base']
    index_data = index_data.rename(columns={'rf': 'r_base'})
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='right')
    total_length = len(manager_data)
    missing_rate = len(manager_data[manager_data['manager_index_r'].isnull()]) / total_length
    manager_data = manager_data.fillna(0)
    # manager_data.loc[manager_data.index[0], ['manager_index_r', 'r_base']] = 0
    manager_data = manager_data.sort_values('TradingDay')
    manager_indicators = ['asset']
    index_indicators = ['index']
    # 区间收益率
    cum_return1 = (manager_data['manager_index_r'] + 1).cumprod().iloc[-1]
    cum_return2 = (manager_data['r_base'] + 1).cumprod().iloc[-1]
    manager_indicators.append(cum_return1 - 1)
    index_indicators.append(cum_return2 - 1)
    # 年化收益率
    end_date = manager_data['TradingDay'].max()
    start_date = manager_data['TradingDay'].min()

    day_count = (end_date - start_date).days + 1
    manager_annual_return = cum_return1 ** (1 / (day_count / 365)) - 1
    index_annual_return = cum_return2 ** (1 / (day_count / 365)) - 1
    manager_indicators.append(manager_annual_return)
    index_indicators.append(index_annual_return)

    if frequency in ['M', 'W']:
        manager_data = get_monthly_return(manager_data, frequency)
    manager_data = manager_data.sort_values('TradingDay')
    manager_data.index = manager_data.TradingDay
    day_num = 12 if frequency == 'M' else 50 if frequency == 'W' else 252
    manager_volatility = calculate_annualized_volatility(np.log(manager_data['manager_index_r'] + 1), day_num)
    index_volatility = calculate_annualized_volatility(np.log(manager_data['r_base'] + 1), day_num)
    manager_down_std = calculate_downside_volatility(np.log(manager_data['manager_index_r'] + 1), day_num)
    index_down_std = calculate_downside_volatility(np.log(manager_data['r_base'] + 1), day_num)
    manager_tracking_error = calculate_tracking_error(
        np.log(manager_data['manager_index_r'] + 1), np.log(manager_data['r_base'] + 1), day_num)
    # alpha
    manager_alpha, manager_beta = calculate_alpha_and_beta(
        np.log(manager_data['manager_index_r'] + 1), np.log(manager_data['r_base'] + 1), day_num)
    manager_indicators.append(manager_alpha)
    index_indicators.append(0)
    # 夏普比率
    manager_indicators.append((manager_annual_return - 0.03)/manager_volatility)
    index_indicators.append((index_annual_return - 0.03)/index_volatility)
    # 信息比率
    manager_indicators.append((manager_annual_return - index_annual_return)/manager_tracking_error)
    index_indicators.append(np.nan)
    # 索提诺比率
    manager_indicators.append((manager_annual_return - 0.03)/manager_down_std)
    index_indicators.append((index_annual_return - 0.03)/index_down_std)
    # 特雷诺比率
    manager_indicators.append((manager_annual_return - 0.03)/manager_beta)
    index_indicators.append(index_annual_return - 0.03)
    # 詹森指数
    manager_indicators.append(calculate_jensens_alpha(
        np.log(manager_data['manager_index_r'] + 1), np.log(manager_data['r_base'] + 1), day_num))
    index_indicators.append(0)
    # M2
    manager_indicators.append(calculate_m2(
        np.log(manager_data['manager_index_r'] + 1), np.log(manager_data['r_base'] + 1), day_num))
    index_indicators.append(cum_return2 ** (day_num / len(manager_data)) - 1)
    # 胜率
    manager_indicators.append(calculate_winning_rate(
        np.log(manager_data['manager_index_r'] + 1), np.log(manager_data['r_base'] + 1)))
    index_indicators.append(0)
    # 最大回撤
    manager_indicators.append(calculate_maximum_drawdown(pd.concat([pd.Series(0), np.log(manager_data['manager_index_r'] + 1)])))
    index_indicators.append(calculate_maximum_drawdown(pd.concat([pd.Series(0), np.log(manager_data['r_base'] + 1)])))
    # 最大回撤区间月份数
    manager_indicators.append(calculate_maximum_drawdown_month_number(np.log(manager_data['manager_index_r'] + 1)))
    index_indicators.append(calculate_maximum_drawdown_month_number(np.log(manager_data['r_base'] + 1)))
    # 最大回撤修复日期
    manager_indicators.append(calculate_maximum_drawdown_recovery_date(np.log(manager_data['manager_index_r'] + 1)))
    index_indicators.append(calculate_maximum_drawdown_recovery_date(np.log(manager_data['r_base'] + 1)))
    # 最大回撤修复月份数
    manager_indicators.append(
        calculate_maximum_drawdown_recovery_months_number(np.log(manager_data['manager_index_r'] + 1)))
    index_indicators.append(calculate_maximum_drawdown_recovery_months_number(np.log(manager_data['r_base'] + 1)))
    # 年化标准差
    manager_indicators.append(manager_volatility)
    index_indicators.append(index_volatility)
    # beta
    manager_indicators.append(manager_beta)
    index_indicators.append(1)
    # 下行风险
    manager_indicators.append(manager_down_std)
    index_indicators.append(index_down_std)
    # 跟踪误差
    manager_indicators.append(manager_tracking_error)
    index_indicators.append(0)
    # 历史var
    manager_indicators.append(calculate_historical_var(np.log(manager_data['manager_index_r'] + 1)))
    index_indicators.append(calculate_historical_var(np.log(manager_data['r_base'] + 1)))
    # 历史Cvar
    manager_indicators.append(calculate_conditional_var(np.log(manager_data['manager_index_r'] + 1)))
    index_indicators.append(calculate_conditional_var(np.log(manager_data['r_base'] + 1)))
    items_list = ['item', 'interval_return', 'annualized_return', 'alpha', 'sharpe_ratio',
                  'information_ratio', 'sortino_ratio', 'treynor_ratio', 'jensens_alpha',
                  'm2', 'winning_rate', 'maximum_drawdown', 'maximum_drawdown_months_number',
                  'maximum_drawdown_recovery_date', 'maximum_drawdown_recovery_months_number',
                  'annualized_volatility', 'beta', 'downside_volatility',
                  'tracking_error', 'historical_var', 'historical_cvar']
    result_data = pd.DataFrame({'0': manager_indicators, '1': index_indicators}, index=items_list).T
    result_data['maximum_drawdown_recovery_date'] = result_data['maximum_drawdown_recovery_date'].apply(
        lambda x: '' if pd.isnull(x) else x.strftime('%Y-%m-%d'))
    return {'indicators': result_data, 'missing_rate': missing_rate}


def calculate_alpha_and_beta(asset_return, index_return, multiplier):
    if len(asset_return) > 1 and len(index_return) > 1:
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        alpha = model.params[0]
        alpha = multiplier * alpha
        beta = model.params[1]
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta


def calculate_sharpe_ratio(asset_return, multiplier):
    if len(asset_return) > 1:
        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        sharpe_ratio = (annualized_return - 0.03) / annualized_vol
    else:
        sharpe_ratio = np.nan
    return sharpe_ratio


def calculate_information_ratio(asset_return, index_return, multiplier):
    if len(asset_return) > 0 and len(index_return) > 0:
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        information_ratio = (asset_annualized_return
                             - index_annualized_return) / tracking_error
    else:
        information_ratio = np.nan
    return information_ratio


def calculate_sortino_ratio(asset_return, multiplier):
    if not asset_return.empty:
        target_return = 0.03 / multiplier
        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility
    else:
        sortino_ratio = np.nan
    return sortino_ratio


def calculate_treynor_ratio(asset_return, index_return, multiplier):
    if len(asset_return) > 1 and len(index_return) > 1:
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        beta = model.params[1]
        annualized_return = multiplier * asset_return.mean()
        treynor_ratio = (annualized_return - 0.03) / beta
    else:
        treynor_ratio = np.nan
    return treynor_ratio


def calculate_jensens_alpha(asset_return, index_return, multiplier):
    if len(asset_return) > 1 and len(index_return) > 1:
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        beta = model.params[1]
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        jensens_alpha = asset_annualized_return \
                        - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha


def calculate_m2(asset_return, index_return, multiplier):
    if len(asset_return) > 0 and len(index_return) > 0:
        asset_annualized_return = multiplier * asset_return.mean()
        asset_annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        index_annualized_vol = index_return.std(ddof=1) * np.sqrt(multiplier)
        m2 = 0.03 + (asset_annualized_return - 0.03) * index_annualized_vol \
             / asset_annualized_vol
    else:
        m2 = np.nan
    return m2


def calculate_winning_rate(asset_return, index_return):
    if not asset_return.empty:
        return_diff = asset_return - index_return
        winning_rate = len(return_diff[return_diff > 0]) / len(return_diff)
    else:
        winning_rate = np.nan
    return winning_rate


def calculate_maximum_drawdown(asset_return):
    if not asset_return.empty:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = underwater.min()
    else:
        mdd = np.nan
    return mdd


def calculate_maximum_drawdown_month_number(asset_return):
    if len(asset_return) > 1:
        # asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna()
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin()
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        month_diff = valley.month - peak.month
        year_diff = valley.year - peak.year
        period_diff = max(12 * year_diff + month_diff - 1, 0)
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_date(asset_return):
    if len(asset_return) > 1:
        # asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna()
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin()
        try:
            if underwater.min() == 0:
                recovery_date = np.nan
            else:
                recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = np.nan
    else:
        recovery_date = np.nan
    return recovery_date


def calculate_maximum_drawdown_recovery_months_number(asset_return):
    if len(asset_return) > 1:
        # asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna()
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin()
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = None
        if recovery_date is not None:
            month_diff = recovery_date.month - valley.month
            year_diff = recovery_date.year - valley.year
            period_diff = max(12 * year_diff + month_diff - 1, 0)
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_downside_volatility(asset_return, multiplier):
    target_return = 0.03 / multiplier
    if not asset_return.empty:
        downside_return = asset_return - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan
    return downside_volatility


def calculate_historical_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        hist_var = np.quantile(asset_return, cutoff, interpolation='lower')
    else:
        hist_var = np.nan
    return -hist_var


def calculate_conditional_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        var = np.quantile(asset_return, cutoff, interpolation='lower')
        conditional_var = asset_return[asset_return <= var].mean()
    else:
        conditional_var = np.nan
    return -conditional_var


def calculate_annualized_volatility(asset_return, multiplier):
    if not asset_return.empty:
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol


def calculate_tracking_error(asset_return, index_return, multiplier):
    if len(asset_return) > 0 and len(index_return) > 0:
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
    else:
        tracking_error = np.nan
    return tracking_error


def get_manager_interval_return_composite(personal_id, manager_type, index_code):
    manager_type = int(manager_type)
    data = mar.get_interval_return_latest(manager_type, personal_id)
    if len(data) == 0:
        return pd.DataFrame()
    tmp = data[['interval_return_0', 'interval_return_1', 'interval_return_3', 'interval_return_6',
                'interval_return_12', 'interval_return_36']]
    all_kinds_mean = tmp.mean()
    date_today = data['EndDate'].max()

    index_returns = get_index_indicator_by_date(index_code=index_code, indicator='interval_return', end_date=date_today)
    index_returns = index_returns[~index_returns['period'].isin(['0p25', '24', '60', '84', '120'])]
    base_return_list = []
    for i in ['0', '1', '3', '6', '12', '36']:
        base_return_list.append(index_returns[index_returns['period']==i]['interval_return'].iloc[0])
    # index_data = get_index_data(index_code, date_today - relativedelta(years=5), date_today)
    # index_data = index_data[['TradingDay', 'rf']]
    # index_data.columns = ['TradingDay', 'r_base']
    start_names = ['year_start', 'one_month', 'three_months', 'six_months',
                   'one_year', 'three_years']
    # start_list = [pd.to_datetime(datetime(date_today.year, 1, 1, 0, 0))]
    # for i in [1, 3, 6, 12, 36]:
    #     start_list.append(date_today + relativedelta(months=-i))
    # base_return_list = []
    # for start_date in start_list:
    #     temp = index_data[index_data['TradingDay'] >= start_date]
    #     temp.loc[temp.index[0], 'r_base'] = 0
    #     base_return_list.append((temp['r_base'] + 1).cumprod().iloc[-1] - 1)


    manager_data = data[data['PersonalCode'] == int(personal_id)].reset_index(drop=True)
    if len(manager_data) == 0:
        return pd.DataFrame()
    rank = []
    quantile = []
    for p in ['0', '1', '3', '6', '12', '36']:
        p = str(p)
        try:
            t = str(int(manager_data['rank_' + p].values[0])) + '|' + str(
                int(manager_data['rank_all_num_' + p].values[0]))
            ratio = (manager_data['rank_' + p] / manager_data['rank_all_num_' + p]).values[0]
            if ratio < 0.25:
                q = 4
            elif ratio < 0.50:
                q = 3
            elif ratio < 0.75:
                q = 2
            elif ratio <= 1:
                q = 1

        except:
            t = np.nan
            q = 0
        rank.append(t)
        quantile.append(q)
    result = pd.DataFrame({'intervals': start_names,
                           'index_interval_returns': base_return_list,
                           'rank': rank,
                           'quantile': quantile})
    all_kinds_mean.reset_index(drop=True, inplace=True)
    result = pd.concat([result, all_kinds_mean], axis=1)
    result = result.rename(columns={0: 'same type mean'})
    manager_rev = manager_data[['interval_return_0', 'interval_return_1', 'interval_return_3', 'interval_return_6',
                                'interval_return_12', 'interval_return_36']].T
    manager_rev.reset_index(drop=True, inplace=True)
    result = pd.concat([result, manager_rev], axis=1)
    result = result.rename(columns={0: 'manager_interval_returns'})
    result.loc[result['manager_interval_returns'].isnull(), 'index_interval_returns'] = np.nan
    result.loc[result['manager_interval_returns'].isnull(), 'same type mean'] = np.nan
    return result


def get_manager_interval_return_subclass(personal_id, manager_type, index_code, end_date):
    indicator = 'interval_return'
    manager_type = int(manager_type)
    periods = manager_index_curve_time_period(personal_id, manager_type, end_date)
    if periods.empty:
        return pd.DataFrame()
    start_date = periods[periods['period_name'] == 'since_founded']['start_date'].iloc[0]
    # manager_indicator = get_manager_indicator_by_type(indicator, personal_id, manager_type)
    manager_indicator = get_manager_indicator_by_type_and_date(indicator, personal_id, manager_type, end_date)
    manager_indicator = manager_indicator[['end_date', 'interval_return_1', 'interval_return_3', 'interval_return_6',
                                           'interval_return_thisyear', 'interval_return_12', 'interval_return_36',
                                           'interval_return_all',
                                           'rank_1', 'rank_3', 'rank_6', 'rank_thisyear', 'rank_12', 'rank_36',
                                           'rank_all_num_1', 'rank_all_num_3', 'rank_all_num_6',
                                           'rank_all_num_thisyear', 'rank_all_num_12', 'rank_all_num_36']]
    if manager_indicator.empty:
        return pd.DataFrame()
    intervals = ['year_start', 'one_month', 'three_months', 'six_months', 'one_year', 'three_years', 'since_founded']
    date = manager_indicator['end_date'].iloc[0]
    # indicator_mean = get_manager_indicator_mean(indicator, manager_type)
    indicator_mean = get_manager_indicator_mean_by_date(indicator, manager_type, date)
    # index_indicator = get_index_indicator(indicator, index_code)
    index_returns = get_index_indicator_by_date(index_code=index_code, indicator='interval_return', end_date=date)
    if not index_returns.empty:
        index_returns = index_returns[~index_returns['period'].isin(['0p25', '24', '60', '84', '120'])]
        base_return_list = []
        for i in ['0', '1', '3', '6', '12', '36']:
            base_return_list.append(index_returns[index_returns['period'] == i]['interval_return'].iloc[0])
    else:
        index_price = get_index_price_from_daily_quote(index_code, date+relativedelta(months=-37), date)
        index_returns = get_index_return(index_price)
        periods = ['thisyear', 1, 3, 6, 12, 36]
        base_return_list = calculate_index_interval_returns(periods, index_returns, date)
    base_return_all = calculate_index_return_by_period(index_code, start_date, date)
    base_return_list.append(base_return_all)
    returns = []
    rank = []
    quantile = []
    means = []
    for p in ['thisyear', '1', '3', '6', '12', '36', 'all']:
        p = str(p)
        try:
            manager_return = manager_indicator['interval_return_' + p].iloc[0]
            mean = indicator_mean[indicator_mean['period'] == p]
            if not mean.empty and p != 'all':
                mean = mean['interval_return'].iloc[0]
            else:
                mean = np.nan
                t = np.nan
                q = np.nan
                returns.append(manager_return)
                means.append(mean)
                rank.append(t)
                quantile.append(q)
                continue
            if not manager_indicator['rank_' + p].values[0] is None:
                t = str(int(manager_indicator['rank_' + p].values[0])) + '|' + str(
                    int(manager_indicator['rank_all_num_' + p].values[0]))
                ratio = (manager_indicator['rank_' + p] / manager_indicator['rank_all_num_' + p]).values[0]
                if ratio < 0.25:
                    q = 4
                elif ratio < 0.50:
                    q = 3
                elif ratio < 0.75:
                    q = 2
                elif ratio <= 1:
                    q = 1
            else:
                t = np.nan
                q = 0
        except:
            t = np.nan
            q = 0
            mean = np.nan
            manager_return = np.nan
        returns.append(manager_return)
        means.append(mean)
        rank.append(t)
        quantile.append(q)

    result = pd.DataFrame({'intervals': intervals,
                           'index_interval_returns': base_return_list,
                           'manager_interval_returns': returns,
                           'same type mean': means,
                           'rank': rank,
                           'quantile': quantile
                           })
    result.loc[result['manager_interval_returns'].isnull(), 'index_interval_returns'] = np.nan
    result.loc[result['manager_interval_returns'].isnull(), 'same type mean'] = np.nan
    return result


def calculate_index_interval_returns(periods, index_returns, date):
    this_week_first_day = find_week_first_day(date)
    this_year_first_day = find_first_day(date.strftime('%Y-%m-%d'))
    interval_returns = list()
    for p in periods:
        # print(p)
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = index_returns['EndDate'].min()
        else:
            s_time = date - relativedelta(months=p) + relativedelta(days=1)
        tmp_net = index_returns[(index_returns['EndDate'] >= s_time) & (index_returns['EndDate'] <= date)]
        interval_return_ = calculate_interval_return(tmp_net['log_return'])
        interval_returns.append(interval_return_)
    return interval_returns

# 人物概览区间收益接口
def get_manager_interval_return(request_id, type, personal_id, manager_type, index_code, end_date):
    if int(manager_type) == 0:
        return pd.DataFrame()
    manager_type = int(manager_type)
    # if manager_type < 100:
    #     result = get_manager_interval_return_composite(personal_id, manager_type, index_code)
    # else:
    result = get_manager_interval_return_subclass(personal_id, manager_type, index_code, end_date)
    return result


# 风险收益表现
def return_risk_performance(personal_id):
    end_date = pd.to_datetime(datetime.now().strftime('%Y-%m-%d'))
    start_date = end_date + relativedelta(years=-1)
    fund_pool = get_fund_pool(personal_id)
    fund_pool = fund_pool[(fund_pool.EndDate.isnull()) & (fund_pool.BeginDate <= start_date)]
    if len(fund_pool) == 0:
        return pd.DataFrame()
    a_size_data = MF_Asset.get_funds_nv(fund_pool['InnerCode'].to_list(), start_date, end_date)
    qd_size_data = MF_QDAsset.get_funds_size_data(fund_pool['InnerCode'].to_list(), start_date, end_date)
    size_data = pd.concat([a_size_data, qd_size_data[['InnerCode', 'ReportDate', 'MarketValue']]]).groupby(
        'InnerCode').last()
    size_data = size_data.reset_index()
    if len(size_data) == 0:
        return pd.DataFrame()
    period_data = fund_pool['InnerCode'].apply(lambda x: frr.get_period_complex_return(x, start_date, end_date))
    period_data.index = fund_pool.InnerCode[period_data.index]
    complex_return = period_data.apply(np.sum, axis=1)
    period_return = complex_return.apply(lambda x: np.exp(np.sum(x)) - 1, axis=1).reset_index()
    multiplier = len(complex_return.iloc[0])
    period_vol = complex_return.apply(lambda x: x.std(ddof=1) * np.sqrt(multiplier), axis=1).reset_index()
    performance = size_data.merge(period_return, on='InnerCode')
    performance = performance.merge(period_vol, on='InnerCode')
    performance = performance.dropna()
    del performance['ReportDate']
    if len(performance) == 0:
        return pd.DataFrame()
    return performance.rename(columns={'0_x': 'return', '0_y': 'volatility'})


# ===========================持仓汇总接口============================================
# 时段清理
def period_cleaning(fund_data, fund_time):
    code_column = 'fundcode' if 'fundcode' in fund_data.columns else 'InnerCode'
    times1 = fund_time['BeginDate'][fund_data[code_column].iloc[0]]
    times2 = fund_time['EndDate'][fund_data[code_column].iloc[0]]
    try:
        times_data = fund_data[(fund_data['ReportDate'] >= times1) & (fund_data['ReportDate'] <= times2)]
    except:
        times_data = []
        for i in range(len(times1)):
            begin, end = times1.iloc[i], times2.iloc[i]
            times_data.append(fund_data[(fund_data['ReportDate'] >= begin) & (fund_data['ReportDate'] <= end)])
        times_data = pd.concat(times_data)
    return times_data


# 接口管理规模时段
def manager_size_time_period(personal_id):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    calendar_all = pd.date_range(fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
    calendar = calendar_all[calendar_all.is_quarter_end]
    fund_pool['BeginDate'] = fund_pool['BeginDate'].apply(lambda x: min(calendar[calendar >= x]))
    fund_pool['EndDate'] = fund_pool['EndDate'].apply(lambda x: max(calendar[calendar <= x]))
    asset_dates = MF_Asset.get_asset_dateList(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].to_list() +
                                              fund_pool['EndDate'].to_list())
    qd_asset_dates = MF_QDAsset.get_asset_dateList(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].to_list() +
                                                   fund_pool['EndDate'].to_list())
    asset_dates = asset_dates.append(qd_asset_dates)

    def change(fund):
        code = fund.iloc[0]['InnerCode']
        dates = asset_dates[asset_dates['InnerCode'] == code]['ReportDate']
        start, end = fund.iloc[0]['BeginDate'], fund.iloc[0]['EndDate']
        fund['BeginDate'] = dates[dates >= start].min()
        fund['EndDate'] = dates[dates <= end].max()
        return fund

    if asset_dates.empty:
        return pd.DataFrame()
    fund_pool = fund_pool.groupby('InnerCode').apply(change)
    end_list = [fund_pool['EndDate'].max().strftime('%Y-%m-%d')] * 4
    start_list = []
    for i in [1, 2, 3, 5]:
        start_list.append(max(fund_pool['BeginDate'].min(), (fund_pool['BeginDate'].max() + relativedelta(years=-i))))
    fund_periods = pd.DataFrame({
        'period_name': ['one_year', 'two_years',
                        'three_years', 'five_years'],
        'start_date': start_list,
        'end_date': end_list})
    return fund_periods


def fund_size_change(fund_pool, size_data):
    fund_pool['Begin_QuartEnd'] = fund_pool['BeginDate'].apply(
        lambda x: x if x.is_quarter_end else x + pd.offsets.QuarterEnd())
    fund_pool['End_QuartEnd'] = fund_pool['EndDate'].apply(
        lambda x: x if x.is_quarter_end else x + pd.offsets.QuarterEnd())
    transit_funds = get_all_transit_funds()
    fund_pool_b = fund_pool[~fund_pool.InnerCode.isin(transit_funds.InnerCode)]
    fund_pool_e = fund_pool[~fund_pool.InnerCode.isin(transit_funds.LastInnerCode)]
    begin_count = fund_pool_b.groupby('Begin_QuartEnd')['Begin_QuartEnd'].count()
    end_count = fund_pool_e.groupby('End_QuartEnd')['End_QuartEnd'].count()
    begin_value = pd.merge(fund_pool_b, size_data, left_on=['InnerCode', 'Begin_QuartEnd'],
                           right_on=['InnerCode', 'ReportDate'], how='left')

    for i in (np.where(np.isnan(begin_value.MarketValue))[0]):
        temp_sizes = size_data[size_data['InnerCode'] == begin_value.iloc[i]['InnerCode']]
        temp_sizes = temp_sizes.rename(columns={'ReportDate': 'EndDate', 'MarketValue': 'NV'})
        temp_sizes.loc['Null'] = [begin_value.iloc[i]['InnerCode'], begin_value.iloc[i]['Begin_QuartEnd'], np.nan]
        #temp_sizes.loc['Null_1'] = [begin_value.iloc[i]['InnerCode'], begin_value.iloc[i]['Begin_QuartEnd'] + pd.offsets.QuarterEnd(), np.nan]
        fill_sizes = fci.fill_in_founded_size(temp_sizes, begin_value.iloc[i]['Begin_QuartEnd'],
                                              begin_value.iloc[i]['Begin_QuartEnd'] - pd.offsets.QuarterEnd())
        begin_value.loc[i, 'MarketValue'] = fill_sizes['NV']['Null']

    fund_pool_e['End_RepEnd'] = fund_pool_e['End_QuartEnd'] - pd.offsets.QuarterEnd()
    end_value = pd.merge(fund_pool_e, size_data, left_on=['InnerCode', 'End_RepEnd'],
                         right_on=['InnerCode', 'ReportDate'], how='left')
    return begin_count, end_count, begin_value, end_value


def get_all_transit_funds():
    try:
        query = """select InnerCode, LastInnerCode
        from fund_change_new
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


# 接口管理规模图
# def get_manager_size(personal_id):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     end_date = pd.to_datetime(datetime.now().strftime('%Y-%m-%d'))
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(end_date)
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     size_data = MF_Asset.get_funds_nv(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                       fund_pool['EndDate'].max())
#     size_data = size_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time)).reset_index(drop=True)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     begin_count, end_count, begin_value, end_value = fund_size_change(fund_pool, size_data)
#     add = begin_value[['InnerCode', 'Begin_QuartEnd', 'MarketValue']].rename(columns={'Begin_QuartEnd': 'ReportDate'})
#     add = add.dropna()
#     size_data = size_data.append(add)
#     size_data = size_data.drop_duplicates(subset=['InnerCode', 'ReportDate'])
#     result = size_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum())
#     result = pd.DataFrame(result, columns=['MarketValue']).reset_index().sort_values('ReportDate')
#     result = result[result.ReportDate < end_date]
#     begin_valsum = begin_value.groupby('Begin_QuartEnd')['MarketValue'].sum()
#     end_valsum = end_value.groupby('End_QuartEnd')['MarketValue'].sum()
#     results = result.merge(begin_count, left_on='ReportDate', right_on=begin_count.index, how='left')
#     results = results.merge(end_count, left_on='ReportDate', right_on=end_count.index, how='left')
#     results = results.merge(begin_valsum, left_on='ReportDate', right_on=begin_valsum.index, how='left', suffixes=('_all', '_add'))
#     results = results.merge(end_valsum, left_on='ReportDate', right_on=end_valsum.index, how='left')
#     if len(results) == 0:
#         return pd.DataFrame()
#     results['MarketValue'], results['MarketValue_add'], results['MarketValue_all'] = results.MarketValue / 100000000, results.MarketValue_add / 100000000, results.MarketValue_all / 100000000
#     return results.rename(columns={'MarketValue': 'MarketValue_minus'})
def get_manager_size_by_date(personal_id, end_date):
    try:
        query = """
        select report_date, size, size_change, new_size, cleanup_size
        from manager_size
        where manager_code = %s
        and report_date <= '%s'
        order by report_date
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_size(personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    manager_sizes = get_manager_size_by_date(personal_id, end_date)
    if manager_sizes.empty:
        return pd.DataFrame()
    min_date = manager_sizes['report_date'].min()
    max_date = manager_sizes['report_date'].max()
    dates_all = pd.date_range(min_date, max_date + pd.offsets.QuarterBegin(1), freq='Q')
    dates_all = pd.DataFrame(dates_all, columns=['report_date'])
    manager_sizes['new_size'] = manager_sizes['new_size']/100000000
    manager_sizes['cleanup_size'] = manager_sizes['cleanup_size'] / 100000000
    manager_sizes['size'] = manager_sizes['size'] / 100000000
    manager_sizes = manager_sizes.merge(dates_all, on='report_date', how='right')
    manager_sizes = manager_sizes.sort_values(by='report_date')
    manager_sizes = manager_sizes.rename(columns={'report_date': 'ReportDate', 'new_size': 'MarketValue_add',
                                                  'cleanup_size': 'MarketValue_minus', 'size': 'MarketValue_all'})

    return manager_sizes

# 接口管理规模
def manager_size(personal_id, begin_date, end_date):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    a_size_data = MF_Asset.get_funds_size_data(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                               fund_pool['EndDate'].max())
    qd_size_data = MF_QDAsset.get_funds_size_data(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                  fund_pool['EndDate'].max())
    size_data = pd.concat([a_size_data, qd_size_data])
    size_data = size_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
    size_data = size_data.reset_index(drop=True)
    if len(size_data) == 0:
        return pd.DataFrame()
    result = size_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum() / 100000000)
    result = pd.DataFrame(result, columns=['MarketValue']).reset_index().sort_values('ReportDate')
    result['change_rate'] = result['MarketValue'] / result['MarketValue'].shift(1) - 1
    result = result[(result['ReportDate'] >= begin_date) & (result['ReportDate'] <= end_date)]
    if len(result) == 0:
        return pd.DataFrame()
    return result.reset_index(drop=True)


# 接口管理规模表格
# def get_manager_size_chart(request_id, type, personal_id):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     end_date = pd.to_datetime(datetime.now().strftime('%Y-%m-%d'))
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(end_date)
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     size_data = MF_Asset.get_funds_nv(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                       fund_pool['EndDate'].max())
#     size_data = size_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time)).reset_index(drop=True)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     begin_count, end_count, begin_value, end_value = fund_size_change(fund_pool, size_data)
#     add = begin_value[['InnerCode', 'Begin_QuartEnd', 'MarketValue']].rename(columns={'Begin_QuartEnd': 'ReportDate'})
#     add = add.dropna()
#     size_data = size_data.append(add)
#     size_data = size_data.drop_duplicates(subset=['InnerCode', 'ReportDate'])
#     result = size_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum())
#     result = pd.DataFrame(result, columns=['MarketValue']).reset_index().sort_values('ReportDate')
#     result = result[result.ReportDate < end_date]
#     result['change_rate'] = result['MarketValue'] - result['MarketValue'].shift(1)
#     result.loc[0, 'change_rate'] = result.loc[0, 'MarketValue']
#     begin_valsum = begin_value.groupby('Begin_QuartEnd')['MarketValue'].sum()
#     end_valsum = end_value.groupby('End_QuartEnd')['MarketValue'].sum()
#     count_all = begin_count.append(end_count).reset_index()
#     results = result.merge(count_all, left_on='ReportDate', right_on='index', how='left')
#     results = results.merge(begin_valsum, left_on='ReportDate', right_on=begin_valsum.index, how='left')
#     results = results.merge(end_valsum, left_on='ReportDate', right_on=end_valsum.index, how='left')
#     results = results.rename(columns={'MarketValue': 'MarketValue_minus', 'MarketValue_x': 'MarketValue',
#                                       'MarketValue_y': 'MarketValue_add', 'ReportDate': 'Date'})
#     results = results.drop(['index', 0], axis=1)
#     if len(results) == 0:
#         return pd.DataFrame()
#     results['MarketValue'], results['MarketValue_add'], results['MarketValue_minus'], results[
#         'change_rate'] = results.MarketValue / 100000000, results.MarketValue_add / 100000000, \
#         results.MarketValue_minus / 100000000, results['change_rate'] / 100000000
#     results = results.sort_values('Date', ascending=False)
#     return results.drop_duplicates()
def get_manager_size_chart(personal_id, end_date):
    manager_sizes = get_manager_size_by_date(personal_id, end_date)
    manager_sizes['new_size'] = manager_sizes['new_size'] / 100000000
    manager_sizes['cleanup_size'] = manager_sizes['cleanup_size'] / 100000000
    manager_sizes['size'] = manager_sizes['size'] / 100000000
    manager_sizes['size_change'] = manager_sizes['size_change'] / 100000000
    manager_sizes = manager_sizes.rename(columns={'report_date': 'Date', 'new_size': 'MarketValue_add',
                                                  'cleanup_size': 'MarketValue_minus', 'size': 'MarketValue',
                                                  'size_change': 'change_rate'})
    manager_sizes = manager_sizes.sort_values(by='Date', ascending=False)

    return manager_sizes


def get_manager_type_size(manager_type, dates):
    try:
        query = """select TradingDay, Name, size
        from fund_manager_index
        where if_fill = 0 and TradingDay in %s
        """ % (str(tuple(dates.apply(lambda x: x.strftime('%Y-%m-%d')))).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data_mean = data.groupby('TradingDay')['size'].mean().reset_index()
        return data_mean
    finally:
        pass



# 大类资产分布截止时间接口
def asset_distribution_end_date(personal_id, end_date):
    try:
        query = """
        select distinct report_date end_date
        from manager_assetallocation
        where manager_code = %s 
        and report_date <= '%s'
        order by report_date desc
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            return {}
        min_date = data['end_date'].min()
        max_date = data['end_date'].max()
        dates_all = pd.date_range(min_date, max_date + pd.offsets.QuarterBegin(1), freq='Q')
        dates_all = pd.DataFrame(dates_all, columns=['end_date'])
        data = data.merge(dates_all, on='end_date', how='right')
        data = data.sort_values(by='end_date', ascending=False)
        return data
    finally:
        pass
    # fund_pool = get_funds_under_management_by_date(personal_id, end_date)
    # fund_pool['dimission_date'] = fund_pool['dimission_date'].fillna(datetime.now())
    # fund_time = dict(fund_pool.set_index('InnerCode'))
    # a_dates = MF_Asset.get_assets_dates(fund_pool['InnerCode'].to_list(), fund_pool['accession_date'].min(),
    #                                     fund_pool['dimission_date'].max())
    # qd_dates = MF_QDAsset.get_qd_assets_dates(fund_pool['InnerCode'].to_list(), fund_pool['accession_date'].min(),
    #                                           fund_pool['dimission_date'].max())
    # asset_dates = pd.concat([a_dates, qd_dates])
    # asset_dates = asset_dates.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
    # asset_dates = asset_dates.reset_index(drop=True)
    # if asset_dates.empty:
    #     return {}
    # date_list = asset_dates['ReportDate'].drop_duplicates().to_list()
    # date_list.sort(reverse=True)
    # date_list = pd.DataFrame(date_list, columns=['end_date'])
    # return date_list


def get_asset_type():
    asset_code_list = [10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090, 10099]
    asset_name_list = ['股票', '基金', '固定收益', '固定收益', '贵金属', '金融衍生品',
                       '买入返售金融资产', '银行存款', '其他资产', '总资产']
    return pd.DataFrame({'AssetTypeCode': asset_code_list,
                         'AssetType': asset_name_list})


def asset_distribution(personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    query = """
    select asset_type asset, market_value/100000000 MarketValue, ratio_nv ratio_in_all, ratio_change ratio_changes
    from manager_assetallocation
    where manager_code = %s 
    and report_date = '%s'
    """ % (personal_id, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        return pd.DataFrame()
    data.loc[data['asset'] == '债券', 'asset'] = '固定收益'
    data.loc[data['asset'] == '资产支持证券', 'asset'] = '固定收益'
    data = data.groupby('asset')[['ratio_in_all', 'ratio_changes', 'MarketValue']].sum().reset_index()
    return data

# 大类资产分布接口
# def asset_distribution(personal_id, end_date):
#     if type(end_date) == str:
#         end_date = pd.to_datetime(end_date)
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     asset_data = MF_Asset.get_assets_total(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                            fund_pool['EndDate'].max())
#     qd_asset_data = MF_QDAsset.get_qd_assets_total(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                                    fund_pool['EndDate'].max())
#     qd_asset_data['AssetType'] = 'QDII'
#     qd_asset_data['AssetTypeCode'] = '10099'
#     asset_data = pd.merge(asset_data, get_asset_type(), on='AssetTypeCode', how='left')
#     asset_data = pd.concat([asset_data, qd_asset_data])
#     asset_data = asset_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
#     if len(asset_data) == 0:
#         return pd.DataFrame()
#     asset_data = asset_data.groupby(['ReportDate', 'AssetType']).apply(lambda x: x['MarketValue'].sum())
#     asset_data = pd.DataFrame(asset_data, columns=['MarketValue']).reset_index().sort_values('ReportDate')
#     asset_data = asset_data.pivot_table('MarketValue', 'ReportDate', 'AssetType', fill_value=0)
#     asset_name_list = ['股票', '基金', '固定收益', '贵金属', '金融衍生品',
#                        '买入返售金融资产', '银行存款', '其他资产', '总资产', 'QDII']
#     column_list = [x for x in asset_name_list if x in asset_data.columns]
#     asset_data = asset_data[column_list]
#     index_list = asset_data.index.to_list()
#     if end_date not in index_list:
#         return pd.DataFrame()
#     result_data = pd.DataFrame({'asset': column_list,
#                                 'MarketValue': (asset_data.T[end_date] / 100000000).to_list()})
#     if 'QDII' in asset_data.columns:
#         if '总资产' not in asset_data.columns:
#             result_data = result_data.append(pd.DataFrame(
#                 {'asset': '总资产', 'MarketValue': (asset_data.T[end_date] / 100000000).to_list()}))
#             asset_data['总资产'] = asset_data['QDII']
#         else:
#             asset_data['总资产'] = asset_data['总资产'] + asset_data['QDII']
#     for column in column_list:
#         if column != '总资产':
#             asset_data[column] = asset_data[column] / asset_data['总资产']
#     result_data['ratio_in_all'] = asset_data.T[end_date].to_list()
#     if index_list.index(end_date) == 0:
#         result_data['ratio_changes'] = np.nan
#     else:
#         result_data['ratio_changes'] = asset_data.T[index_list[index_list.index(end_date) - 1]].to_list()
#         result_data['ratio_changes'] = result_data['ratio_in_all'] - result_data['ratio_changes']
#     result_data = result_data[result_data['asset'] != '总资产']
#     result_data = result_data[~((result_data['MarketValue'] == 0) & (result_data['ratio_in_all'] == 0)
#                                 & (result_data['ratio_changes'] == 0))]
#     return result_data

def get_manager_asset_date_diff(personal_id, begin_date, end_date):
    begin_date = pd.to_datetime(begin_date)
    end_date = pd.to_datetime(end_date)
    query = """
        select report_date ReportDate, asset_type, ratio_nv
        from manager_assetallocation
        where report_date >= '%s'
        and report_date <= '%s'
        and manager_code = %s 
        """ % (begin_date, end_date, personal_id)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        return pd.DataFrame()
    dates_all = pd.date_range(begin_date, end_date + pd.offsets.QuarterBegin(1), freq='Q')
    dates_all = pd.DataFrame(dates_all, columns=['ReportDate'])
    data = data.groupby(['ReportDate', 'asset_type'])['ratio_nv'].sum().reset_index()
    data = data.pivot_table(index='ReportDate', columns='asset_type', values='ratio_nv').reset_index()
    date_list1 = data['ReportDate'].tolist()
    date_list2 = dates_all['ReportDate'].tolist()
    date_diff = np.setdiff1d(date_list2, date_list1)
    return date_diff

# 大类资产分布变化接口
def asset_distribution_change(personal_id, begin_date, end_date):
    begin_date = pd.to_datetime(begin_date)
    end_date = pd.to_datetime(end_date)
    query = """
    select report_date ReportDate, asset_type, ratio_nv
    from manager_assetallocation
    where report_date >= '%s'
    and report_date <= '%s'
    and manager_code = %s 
    """ % (begin_date, end_date, personal_id)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        return pd.DataFrame()
    dates_all = pd.date_range(begin_date, end_date + pd.offsets.QuarterBegin(1), freq='Q')
    dates_all = pd.DataFrame(dates_all, columns=['ReportDate'])
    data.loc[data['asset_type'] == '债券', 'asset_type'] = '固定收益'
    data.loc[data['asset_type'] == '资产支持证券', 'asset_type'] = '固定收益'
    data = data.groupby(['ReportDate', 'asset_type'])['ratio_nv'].sum().reset_index()
    data = data.pivot_table(index='ReportDate', columns='asset_type', values='ratio_nv').reset_index()
    date_list1 = data['ReportDate'].tolist()
    date_list2 = dates_all['ReportDate'].tolist()
    date_diff = np.setdiff1d(date_list2, date_list1)
    data = data.merge(dates_all, on='ReportDate', how='right')
    data = data.sort_values(by='ReportDate')
    data = data.fillna(0)
    columns = list(set(data.columns) - set(['ReportDate']))
    data.loc[data['ReportDate'].isin(date_diff), columns] = np.nan
    return data
# def asset_distribution_change(personal_id, begin_date, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     asset_data = MF_Asset.get_assets_total(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                            fund_pool['EndDate'].max())
#     qd_asset_data = MF_QDAsset.get_qd_assets_total(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                                    fund_pool['EndDate'].max())
#     qd_asset_data['AssetType'] = 'QDII'
#     qd_asset_data['AssetTypeCode'] = '10099'
#     asset_data = pd.merge(asset_data, get_asset_type(), on='AssetTypeCode', how='inner')
#     asset_data = pd.concat([asset_data, qd_asset_data])
#     asset_data = asset_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
#     if len(asset_data) == 0:
#         return pd.DataFrame()
#     asset_data = asset_data.groupby(['ReportDate', 'AssetType']).apply(lambda x: x['MarketValue'].sum())
#     asset_data = pd.DataFrame(asset_data, columns=['MarketValue']).reset_index().sort_values('ReportDate')
#     asset_data = asset_data[(asset_data['ReportDate'] >= begin_date) &
#                             (asset_data['ReportDate'] <= end_date)]
#     if len(asset_data) == 0:
#         return pd.DataFrame()
#     asset_data = asset_data.pivot_table('MarketValue', 'ReportDate', 'AssetType', fill_value=0)
#     asset_data.reset_index(inplace=True)
#     asset_name_list = ['股票', '基金', '固定收益', '贵金属', '金融衍生品',
#                        '买入返售金融资产', '银行存款', '其他资产', 'QDII']
#     column_list = [x for x in asset_name_list if x in asset_data.columns]
#     if 'QDII' in asset_data.columns:
#         if '总资产' not in asset_data.columns:
#             asset_data['总资产'] = asset_data['QDII']
#         else:
#             asset_data['总资产'] = asset_data['总资产'] + asset_data['QDII']
#     for column in column_list:
#         asset_data[column] = asset_data[column] / asset_data['总资产']
#     asset_data = asset_data[['ReportDate'] + column_list].reset_index(drop=True)
#     return asset_data


# 股票资产分布截止时间接口
def stock_distribution_end_date(personal_id, end_date):
    # if industry_standard == 'zjh':
    #     port_type = 0
    #     standard = 22
    # else:
    #     port_type = 1
    #     standard = 38
    try:
        query = """
        select distinct report_date end_date
        from manager_industryallocation
        where manager_code = %s 
        and port_type = 1
        and standard in (22, 24, 28, 37, 38)
        and report_date <= '%s'
        order by report_date desc
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            return {}
        min_date = data['end_date'].min()
        max_date = data['end_date'].max()
        dates_all = pd.date_range(min_date, max_date + pd.offsets.QuarterBegin(1), freq='Q')
        dates_all = pd.DataFrame(dates_all, columns=['end_date'])
        dates_all['date'] = dates_all['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        dates_all['date'] = dates_all['date'].str[-5:]
        dates_all = dates_all[~dates_all['date'].isin(['09-30', '03-31'])].reset_index(level=0, drop=True)
        data = data.merge(dates_all[['end_date']], on='end_date', how='right')
        data = data.sort_values(by='end_date', ascending=False)
        return data
    finally:
        pass
    # fund_pool = MF_fn.get_fund_pool(personal_id)
    # fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    # fund_time = dict(fund_pool.set_index('InnerCode'))
    # if industry_standard == 'zjh':
    #     funds_data = MF_ii.get_funds_industry(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
    #                                           fund_pool['EndDate'].max())
    #     qd_funds_data = MF_QDpi.get_funds_industry(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
    #                                                fund_pool['EndDate'].max())
    # else:
    #     funds_data = MF_spd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
    #                                                 fund_pool['EndDate'].max())
    #     qd_funds_data = MF_QDpd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
    #                                                     fund_pool['EndDate'].max())
    # funds_data = funds_data.append(qd_funds_data)
    # funds_data = funds_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    # if len(funds_data) == 0:
    #     return pd.DataFrame()
    # date_list = funds_data['ReportDate'].drop_duplicates().to_list()
    # date_list.sort(reverse=True)
    # return pd.DataFrame(date_list, columns=['end_date'])


# 股票风格分布变化截止时间接口
def stock_style_end_date(personal_id, end_date):
    try:
        query = """
        select distinct end_date
        from manager_style_squared_up
        where manager_code = %s 
        and end_date <= '%s'
        order by end_date desc
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            return {}
        min_date = data['end_date'].min()
        max_date = data['end_date'].max()
        dates_all = pd.date_range(min_date, max_date + pd.offsets.QuarterBegin(1), freq='Q')
        dates_all = pd.DataFrame(dates_all, columns=['end_date'])
        dates_all['date'] = dates_all['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        dates_all['date'] = dates_all['date'].str[-5:]
        dates_all = dates_all[~dates_all['date'].isin(['09-30', '03-31'])].reset_index(level=0, drop=True)
        data = data.merge(dates_all[['end_date']], on='end_date', how='right')
        data = data.sort_values(by='end_date', ascending=False)
        return data
    finally:
        pass


# 行业分布变化时段接口
def stock_distribution_time_period(personal_id, industry_standard):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    if industry_standard == 'zjh':
        funds_data = MF_ii.get_funds_industry(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                              fund_pool['EndDate'].max())
        qd_funds_data = MF_QDpi.get_funds_industry(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                   fund_pool['EndDate'].max())
    else:
        funds_data = MF_spd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                    fund_pool['EndDate'].max())
        qd_funds_data = MF_QDpd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                        fund_pool['EndDate'].max())
    funds_data = funds_data.append(qd_funds_data)
    funds_data = funds_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    if len(funds_data) == 0:
        return pd.DataFrame(columns=['period_name', 'start_date', 'end_date'])
    end_list = [funds_data['ReportDate'].max()] * 3
    start_list = []
    for i in [2, 3, 5]:
        start_list.append(max(funds_data['ReportDate'].min(),
                              (funds_data['ReportDate'].max() + relativedelta(years=-i))))
    fund_periods = pd.DataFrame({
        'period_name': ['two_years', 'three_years', 'five_years'],
        'start_date': start_list,
        'end_date': end_list})
    return fund_periods


# 股票资产分布
# 前五大行业分布
def max_industry_distribution(personal_id, end_date, industry_standard):
    end_date = pd.to_datetime(end_date)
    if industry_standard == 'sw':
        standard = 38
    elif industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zx':
        standard = 37
    elif industry_standard == 'zjh':
        standard = 22
    if industry_standard in ('sw', 'zz', 'zx', 'zjh'):
        query = """
        select industry Industry, market_value/100000000 as MarketValue, 
        ratio_nv ratio_in_nv, ratio_change ratio_changes
        from manager_industryallocation
        where manager_code = %s 
        and report_date = '%s'
        and port_type = 1
        and standard = %s
        order by ratio_nv desc
        limit 5
        """ % (personal_id, end_date, standard)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    else:
        query = """
        select sector Industry, market_value/100000000 as MarketValue, 
        ratio_nv ratio_in_nv, ratio_change ratio_changes
        from manager_sectorallocation
        where manager_code = %s 
        and report_date = '%s'
        and port_type = 1
        order by ratio_nv desc
        limit 5
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# def max_industry_distribution(personal_id, end_date, industry_standard):
#     if type(end_date) == str:
#         end_date = pd.to_datetime(end_date)
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     if industry_standard == 'zjh':
#         industry_data = pd.DataFrame()
#         for i in fund_pool.index:
#             industry_data = industry_data.append(MF_ii.get_invest_industry(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#             industry_data = industry_data.append(MF_QDpi.get_invest_industry(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         industry_data['MarketValue'] /= 100000000
#         if len(industry_data) == 0:
#             return pd.DataFrame()
#         data_use = industry_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = size_data[['ReportDate', 'MarketValue']]
#         size_data.columns = ['ReportDate', 'size']
#         data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#         data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#         result_data = data_use[data_use['ReportDate'] == end_date][['Industry', 'MarketValue', 'ratio_in_nv']]
#         result_data.index = result_data.Industry
#         data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0)
#         date_list = data_use.index.to_list()
#         if end_date not in date_list:
#             return pd.DataFrame()
#         if end_date == min(date_list):
#             result_data['ratio_changes'] = np.nan
#         else:
#             result_data['ratio_changes'] = data_use.T[date_list[date_list.index(end_date) - 1]]
#             result_data['ratio_changes'] = result_data['ratio_in_nv'] - result_data['ratio_changes']
#         result_data = result_data.drop(['Industry'], axis=1)
#     else:
#         standard = 38 if industry_standard == 'sw' else 28 if industry_standard == 'zz' else 37 if industry_standard == 'zx' else 'bk'
#         port_data = pd.DataFrame()
#         for i in fund_pool.index:
#             port_data = port_data.append(MF_spd.get_stock_details(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         if len(port_data) == 0:
#             return pd.DataFrame()
#         industry = LC_ei.get_industry_port_use(standard, port_data['InnerCode'])
#         port_data = pd.merge(port_data, industry, on='InnerCode', how='left')
#         qd_port_data = pd.DataFrame()
#         for i in fund_pool.index:
#             qd_port_data = qd_port_data.append(MF_QDpd.get_funds_stock_details(
#                 [fund_pool['InnerCode'][i]], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         qd_port_data['Industry'] = 'QDII'
#         port_data = port_data.append(qd_port_data)
#         port_data = port_data.dropna(subset=['MarketValue', 'RatioInNV'], how='any')
#         port_data.fillna('其他', inplace=True)
#         port_data['MarketValue'] /= 100000000
#         data_use = port_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         data_use = data_use.pivot_table('MarketValue', 'ReportDate', 'Industry', fill_value=0)
#         index_list = data_use.index.to_list()
#         index_list.sort()
#         if end_date not in index_list:
#             return pd.DataFrame()
#         size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
#         result_data = data_use.T[[end_date]]
#         result_data.columns = ['MarketValue']
#         result_data['ratio_in_nv'] = result_data['MarketValue'] / size_data[end_date]
#         if end_date == min(index_list):
#             result_data['ratio_changes'] = np.nan
#         else:
#             result_data['ratio_changes'] = data_use.T[index_list[
#                 index_list.index(end_date) - 1]] / size_data[index_list[index_list.index(end_date) - 1]]
#             result_data['ratio_changes'] = result_data['ratio_in_nv'] - result_data['ratio_changes']
#     result_data = result_data[result_data.index != 'QDII']
#     result_data = result_data.sort_values('MarketValue', ascending=False).head(5).reset_index()
#     result_data = result_data[~((result_data['MarketValue'] == 0) & (result_data['ratio_in_nv'] == 0)
#                                 & (result_data['ratio_changes'] == 0))]
#     return result_data


# 行业分布变化
# def industry_distribution_change(personal_id, begin_date, end_date, industry_standard):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     if industry_standard == 'zjh':
#         industry_data = pd.DataFrame()
#         for i in fund_pool.index:
#             industry_data = industry_data.append(MF_ii.get_invest_industry(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         if len(industry_data) == 0:
#             return pd.DataFrame()
#         industry_data['MarketValue'] /= 100000000
#         data_use = industry_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = size_data[['ReportDate', 'MarketValue']]
#         size_data.columns = ['ReportDate', 'size']
#         data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#         data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#         data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0).reset_index()
#         data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                             (data_use['ReportDate'] <= end_date)]
#         return data_use
#
#     else:
#         standard = 38 if industry_standard == 'sw' else 28 if industry_standard == 'zz' else 37 if industry_standard == 'zx' else 'bk'
#         port_data = pd.DataFrame()
#         for i in fund_pool.index:
#             port_data = port_data.append(MF_spd.get_stock_details(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         if len(port_data) == 0:
#             return pd.DataFrame()
#         industry = LC_ei.get_industry_port_use(standard, port_data['InnerCode'])
#         port_data = pd.merge(port_data, industry, on='InnerCode', how='left')
#         port_data = port_data.dropna(subset=['MarketValue', 'RatioInNV'], how='any')
#         port_data.fillna('其他', inplace=True)
#         port_data['MarketValue'] /= 100000000
#         data_use = port_data.groupby(['ReportDate', 'Industry']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = size_data[['ReportDate', 'MarketValue']]
#         size_data.columns = ['ReportDate', 'size']
#         data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#         data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#         data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'Industry', fill_value=0).reset_index()
#         data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                             (data_use['ReportDate'] <= end_date)]
#         if data_use.empty:
#             return pd.DataFrame()
#         if industry_standard == 'zz':
#             for other in ['其他-港股', '其他-科创板', '其他']:
#                 industry_change = data_use.iloc[:, 1:].columns
#                 if other in industry_change:
#                     industry_change = list(industry_change[~np.isin(industry_change, [other])]) + [other]
#                 data_use = data_use[['ReportDate'] + list(industry_change)]
#         return data_use


def industry_distribution_change(personal_id, begin_date, end_date, industry_standard):
    begin_date = pd.to_datetime(begin_date)
    end_date = pd.to_datetime(end_date)
    if industry_standard == 'sw':
        standard = 38
    elif industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zx':
        standard = 37
    elif industry_standard == 'zjh':
        standard = 22
    if industry_standard in ('sw', 'zz', 'zx', 'zjh'):
        query = """
            select report_date ReportDate, industry, ratio_nv
            from manager_industryallocation
            where manager_code = %s 
            and report_date >= '%s'
            and report_date <= '%s'
            and port_type = 1
            and standard = %s
            """ % (personal_id, begin_date, end_date, standard)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    else:
        query = """
            select report_date ReportDate, sector industry, ratio_nv 
            from manager_sectorallocation
            where manager_code = %s 
            and report_date >= '%s'
            and report_date <= '%s'
            and port_type = 1
            """ % (personal_id, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        return pd.DataFrame()
    dates_all = pd.date_range(begin_date, end_date + pd.offsets.QuarterBegin(1), freq='Q')
    dates_all = pd.DataFrame(dates_all, columns=['ReportDate'])
    dates_all['date'] = dates_all['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
    dates_all['date'] = dates_all['date'].str[-5:]
    dates_all = dates_all[~dates_all['date'].isin(['09-30', '03-31'])].reset_index(level=0, drop=True)
    data = data.pivot_table(values='ratio_nv', index='ReportDate', columns='industry').reset_index()
    data = data.merge(dates_all[['ReportDate']], on='ReportDate', how='right')
    data = data.sort_values(by='ReportDate')
    data = data.fillna(0)
    columns = list(set(data.columns) - set(['ReportDate']))
    date_diff = get_manager_asset_date_diff(personal_id, begin_date, end_date)
    data.loc[data['ReportDate'].isin(date_diff), columns] = np.nan
    return data


def get_stock_weight(port_data, times):
    port_data1 = port_data[port_data['InnerCode'].isna()]
    port_data2 = port_data[~port_data['InnerCode'].isna()]
    if times == 1:
        if port_data1.empty:
            total1 = pd.DataFrame()
        else:
            total1 = port_data1.groupby('SecuCode').apply(lambda x: x['MarketValue'].sum()).reset_index()
            total1 = total1.merge(port_data[['SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['SecuCode'], keep='first'), on='SecuCode', how='left').drop(['SecuCode'], axis=1)
        if port_data2.empty:
            total2 = pd.DataFrame()
        else:
            total2 = port_data2.groupby('InnerCode').apply(lambda x: x['MarketValue'].sum()).reset_index()
            total2 = total2.merge(port_data[['InnerCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['InnerCode'], keep='first'), on='InnerCode', how='left').drop(['InnerCode'], axis=1)
        total = total1.append(total2).set_index('ChiNameAbbr')[0]
        total = total.reset_index().groupby('ChiNameAbbr')[0].sum()
    else:
        if port_data1.empty:
            total1 = pd.DataFrame()
        else:
            total1 = port_data1.groupby(['ReportDate', 'SecuCode']).apply(
                lambda x: x['MarketValue'].sum()).reset_index()
            total1 = total1.merge(port_data[['SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['SecuCode'], keep='first'), on='SecuCode', how='left')
        if port_data2.empty:
            total2 = pd.DataFrame()
        else:
            total2 = port_data2.groupby(['ReportDate', 'InnerCode']).apply(
                lambda x: x['MarketValue'].sum()).reset_index()
            total2 = total2.merge(port_data[['InnerCode', 'SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['InnerCode'], keep='first'), on='InnerCode', how='left').drop(['InnerCode'], axis=1)
        total = total1.append(total2).rename(columns={0: 'MarketValue'})
        total = total.groupby(['ReportDate', 'SecuCode', 'ChiNameAbbr'])['MarketValue'].sum().reset_index()
    return total


# 前十大重仓股票接口
def max_stocks(personal_id, end_date):
    if isinstance(end_date, str):
        end_date = pd.to_datetime(end_date)
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    a_port_data = MF_ksp.get_funds_key_stocks(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                              fund_pool['EndDate'].max())
    qd_port_data = MF_QDpd.get_qd_funds_key_stock(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                  fund_pool['EndDate'].max())
    port_data = pd.concat([a_port_data, qd_port_data])
    port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    if len(port_data) == 0:
        return pd.DataFrame()
    port_data['MarketValue'] /= 100000000
    size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
    if len(size_data) == 0:
        return pd.DataFrame()
    size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
    data_use = port_data[port_data['ReportDate'] == end_date]
    if len(data_use) == 0:
        return pd.DataFrame()
    # data_use['SecuCode'] = data_use['SecuCode'].apply(lambda x: x.replace(' ', ''))
    data_use = get_stock_weight(data_use, 1)
    data_use = pd.DataFrame(data_use / size_data[end_date]).rename(columns={0: 'ratio_in_nv'})
    data_use = data_use.sort_values('ratio_in_nv', ascending=False).reset_index().head(10)
    return data_use


# 前十大重仓股权重变化
def get_manager_keystock_change(personal_id, begin_date, end_date):
    try:
        query = """
        select report_date, stock_code SecuCode, stock_abbr ChiNameAbbr, ratio_nv
        from manager_keystock
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (personal_id, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['report_date', 'ratio_nv'], ascending=[False, False])
        return data
    finally:
        pass


def max_stocks_changes(personal_id, begin_date, end_date):
    port_data = get_manager_keystock_change(personal_id, begin_date, end_date)
    if port_data.empty:
        return pd.DataFrame()
    port_data['report_date'] = port_data['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    report_dates = port_data['report_date'].unique().tolist()
    df = port_data.pivot_table(index=['SecuCode', 'ChiNameAbbr'], values='ratio_nv', columns='report_date')
    columns = sorted(df.columns, reverse=True)
    df = df[columns]
    df = df.sort_values(by=report_dates[0], ascending=False)
    num = df.count(axis=1).reset_index().rename(columns={0: 'num'})
    num['num_all'] = len(report_dates)
    df = df.reset_index().rename_axis(None, axis=1)
    df = df.merge(num, on=['SecuCode', 'ChiNameAbbr'], how='left')
    return df



# def max_stocks_changes(personal_id, begin_date, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     a_port_data = MF_ksp.get_funds_key_stocks(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                               fund_pool['EndDate'].max())
#     qd_port_data = MF_QDpd.get_qd_funds_key_stock(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                                   fund_pool['EndDate'].max())
#     port_data = pd.concat([a_port_data, qd_port_data])
#     port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
#     if len(port_data) == 0:
#         return pd.DataFrame()
#     port_data['MarketValue'] /= 100000000
#     # port_data['SecuCode'] = port_data['SecuCode'].apply(lambda x: x.replace(' ', ''))
#     data_use = get_stock_weight(port_data, 2)
#     size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     size_data = size_data[['ReportDate', 'MarketValue']]
#     size_data.columns = ['ReportDate', 'size']
#     data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#     data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#     data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                         (data_use['ReportDate'] <= end_date)]
#     if len(data_use) == 0:
#         return pd.DataFrame()
#     data_use['ReportDate'] = data_use['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
#     result_data = data_use.pivot_table('ratio_in_nv', ['SecuCode', 'ChiNameAbbr'], 'ReportDate')
#     column_list = result_data.columns.tolist()
#     column_list.sort(reverse=True)
#     result_data = result_data[column_list]
#     result_data['num'] = data_use.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: len(x))
#     result_data['num_all'] = len(result_data.columns) - 1
#     result_data = result_data.sort_values(result_data.columns[0], ascending=False).reset_index()
#     return result_data


# 股票明细时段接口
def stocks_details_time_period(personal_id):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    port_data = MF_spd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                               fund_pool['EndDate'].max())
    qd_port_data = MF_QDpd.get_funds_stock_details(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                   fund_pool['EndDate'].max())
    port_data = port_data.append(qd_port_data)
    port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    if len(port_data) == 0:
        return pd.DataFrame()
    end_list = [port_data['ReportDate'].max()] * 3
    start_list = []
    for i in [2, 3, 5]:
        start_list.append(max(port_data['ReportDate'].min(),
                              (port_data['ReportDate'].max() + relativedelta(years=-i))))
    fund_periods = pd.DataFrame({
        'period_name': ['two_years', 'three_years', 'five_years'],
        'start_date': start_list,
        'end_date': end_list})
    return fund_periods


# 股票明细
def stocks_details(personal_id, begin_date, end_date):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    port_data = MF_spd.get_funds_stock_details(
        fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
    qd_port_data = MF_QDpd.get_funds_stock_details(
        fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
    port_data = port_data.append(qd_port_data)
    port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    port_data['MarketValue'] /= 100000000
    if len(port_data) == 0:
        return pd.DataFrame()
    # port_data['SecuCode'] = port_data['SecuCode'].apply(lambda x: x.replace(' ', ''))
    data_use = get_stock_weight(port_data, 2)
    size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
    if len(size_data) == 0:
        return pd.DataFrame()
    size_data = size_data[['ReportDate', 'MarketValue']]
    size_data.columns = ['ReportDate', 'size']
    data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
    data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
    data_use = data_use[(data_use['ReportDate'] >= begin_date) &
                        (data_use['ReportDate'] <= end_date)]
    if len(data_use) == 0:
        return pd.DataFrame()
    result_data = data_use.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: x['ratio_in_nv'].mean())
    result_data = pd.DataFrame(result_data, columns=['mean_ratio'])
    result_data['num'] = data_use.groupby(['SecuCode', 'ChiNameAbbr']).apply(lambda x: len(x))
    result_data['num_all'] = len(data_use['ReportDate'].unique())
    result_data = result_data.sort_values('mean_ratio', ascending=False).reset_index()
    return result_data


# 股票明细走势图接口
def stocks_details_curves(personal_id, begin_date, end_date, stock_code):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    port_data = MF_spd.get_funds_stock_details(
        fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
    qd_port_data = MF_QDpd.get_funds_stock_details(
        fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
    port_data = port_data.append(qd_port_data)
    port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
    port_data['MarketValue'] /= 100000000
    size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
    if len(size_data) == 0:
        return pd.DataFrame()
    size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
    port_data = port_data[port_data['SecuCode'] == stock_code]
    if len(port_data) == 0:
        return pd.DataFrame()
    data_use = port_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum())
    data_use = pd.DataFrame(data_use, columns=['MarketValue'])
    data_use['size'] = size_data
    data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
    data_use['volume'] = port_data.groupby('ReportDate').apply(lambda x: x['SharesHolding'].sum() / 10000)
    data_use = data_use.reset_index().sort_values('ReportDate')
    data_use = data_use[(data_use['ReportDate'] >= begin_date) &
                        (data_use['ReportDate'] <= end_date)]
    return data_use[['ReportDate', 'ratio_in_nv', 'volume']]


# 债券资产分布截止时间接口
def bond_distribution_end_date(personal_id, dis_type, end_date):
    # if dis_type == 'kind':
    #     table = 'manager_bondtype'
    # else:
    #     table = 'manager_bondrating'
    try:
        query = """
                select distinct report_date end_date
                from manager_assetallocation
                where manager_code = %s 
                and report_date <= '%s'
                order by report_date desc
                """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if len(data) == 0:
            return {}
        min_date = data['end_date'].min()
        max_date = data['end_date'].max()
        dates_all = pd.date_range(min_date, max_date + pd.offsets.QuarterBegin(1), freq='Q')
        dates_all = pd.DataFrame(dates_all, columns=['end_date'])
        if dis_type != 'kind':
            dates_all['date'] = dates_all['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
            dates_all['date'] = dates_all['date'].str[-5:]
            dates_all = dates_all[~dates_all['date'].isin(['09-30', '03-31'])].reset_index(level=0, drop=True)
        data = data.merge(dates_all[['end_date']], on='end_date', how='right')
        data = data.sort_values(by='end_date', ascending=False)
        return data
    finally:
        pass

    # fund_pool = MF_fn.get_fund_pool(personal_id)
    # fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    # if dis_type == 'kind':
    #     port_data = pd.DataFrame()
    #     for i in fund_pool.index:
    #         port_data = port_data.append(MF_bps.get_bond_kinds(
    #             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
    #         port_data = port_data.append(MF_QDpd.get_bond_kinds(
    #             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
    #     date_list = port_data['ReportDate'].drop_duplicates().tolist()
    #     date_list.sort(reverse=True)
    # else:
    #     port_data = pd.DataFrame()
    #     for i in fund_pool.index:
    #         port_data = port_data.append(MF_bcg.get_bond_grading(
    #             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i], 1))
    #         port_data = port_data.append(MF_QDpd.get_bond_grading(
    #             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i], 1))
    #     date_list = port_data['ReportDate'].drop_duplicates().tolist()
    #     date_list.sort(reverse=True)
    # return pd.DataFrame(date_list, columns=['end_date'])


# 债券资产分布时段接口
def bond_distribution_time_period(personal_id, dis_type):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    if dis_type == 'kind':
        port_data = pd.DataFrame()
        for i in fund_pool.index:
            port_data = port_data.append(MF_bps.get_bond_kinds(
                fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
            port_data = port_data.append(MF_QDpd.get_bond_kinds(
                fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
        if len(port_data) == 0:
            return pd.DataFrame()
        end_list = [port_data['ReportDate'].max()] * 4
        start_list = []
        for i in [1, 2, 3, 5]:
            start_list.append(max(port_data['ReportDate'].min(),
                                  (port_data['ReportDate'].max() + relativedelta(years=-i))))
        fund_periods = pd.DataFrame({
            'period_name': ['one_year', 'two_years',
                            'three_years', 'five_years'],
            'start_date': start_list,
            'end_date': end_list})
    else:
        port_data = pd.DataFrame()
        for i in fund_pool.index:
            port_data = port_data.append(MF_bcg.get_bond_grading(
                fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i], 1))
        if len(port_data) == 0:
            return pd.DataFrame()
        end_list = [port_data['ReportDate'].max()] * 3
        start_list = []
        for i in [2, 3, 5]:
            start_list.append(max(port_data['ReportDate'].min(),
                                  (port_data['ReportDate'].max() + relativedelta(years=-i))))
        fund_periods = pd.DataFrame({
            'period_name': ['two_years', 'three_years', 'five_years'],
            'start_date': start_list,
            'end_date': end_list})
    return fund_periods


# 债券分布接口
def bond_distribution(personal_id, end_date, dis_type, rating_type=0):
    if isinstance(end_date, str):
        end_date = pd.to_datetime(end_date)
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    if dis_type == 'kind':
        port_data = pd.DataFrame()
        for i in fund_pool.index:
            port_data = port_data.append(MF_bps.get_bond_kinds(
                fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
            port_data = port_data[port_data['BondType'] != '政策性金融债券']
        if len(port_data) == 0:
            return pd.DataFrame()
        port_data['MarketValue'] /= 100000000
        size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
        if len(size_data) == 0:
            return pd.DataFrame()
        size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
        data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
        data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
        data_use = data_use.pivot_table('MarketValue', 'ReportDate', 'BondType', fill_value=0)
        index_list = data_use.index.to_list()
        index_list.sort()
        if end_date not in index_list:
            return pd.DataFrame()
        result_data = data_use.T[[end_date]]
        result_data.columns = ['MarketValue']
        result_data['ratio_in_nv'] = result_data['MarketValue'] / size_data[end_date]
        if end_date == min(index_list):
            result_data['ratio_changes'] = np.nan
        else:
            result_data['ratio_changes'] = data_use.T[index_list[
                index_list.index(end_date) - 1]] / size_data[index_list[index_list.index(end_date) - 1]]
            result_data['ratio_changes'] = result_data['ratio_in_nv'] - result_data['ratio_changes']
        result_data = result_data.sort_values('MarketValue', ascending=False).reset_index()
    else:
        port_data = pd.DataFrame()
        for i in fund_pool.index:
            port_data = port_data.append(MF_bcg.get_bond_grading(
                fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i], rating_type))
        if len(port_data) == 0:
            return pd.DataFrame()
        port_data['MarketValue'] /= 100000000
        size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
        if len(size_data) == 0:
            return pd.DataFrame()
        size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
        data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
        data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
        data_use = data_use.pivot_table('MarketValue', 'ReportDate', 'BondType', fill_value=0)
        index_list = data_use.index.to_list()
        index_list.sort()
        if end_date not in index_list:
            return pd.DataFrame()
        result_data = data_use.T[[end_date]]
        result_data.columns = ['MarketValue']
        result_data['ratio_in_nv'] = result_data['MarketValue'] / size_data[end_date]
        if end_date == min(index_list):
            result_data['ratio_changes'] = np.nan
        else:
            result_data['ratio_changes'] = data_use.T[index_list[
                index_list.index(end_date) - 1]] / size_data[index_list[index_list.index(end_date) - 1]]
            result_data['ratio_changes'] = result_data['ratio_in_nv'] - result_data['ratio_changes']
        result_data = result_data.sort_values('MarketValue', ascending=False).reset_index()
    result_data = result_data[~((result_data['MarketValue'] == 0) & (result_data['ratio_in_nv'] == 0)
                                & (result_data['ratio_changes'] == 0))]
    return result_data


# 债券分布变化接口
def bond_distribution_changes(personal_id, begin_date, end_date, dis_type, rating_type=0):
    begin_date = pd.to_datetime(begin_date)
    end_date = pd.to_datetime(end_date)
    if dis_type == 'kind':
        query = """
        select report_date ReportDate, bond_type, ratio_nv
        from manager_bondtype
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (personal_id, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            dates_all = pd.date_range(begin_date, end_date + pd.offsets.QuarterBegin(1), freq='Q')
            dates_all = pd.DataFrame(dates_all, columns=['ReportDate'])
            data = data.pivot_table(values='ratio_nv', index='ReportDate', columns='bond_type').reset_index()
            # date_list1 = data['ReportDate'].tolist()
            # date_list2 = dates_all['ReportDate'].tolist()
            # date_diff = np.setdiff1d(date_list2, date_list1)
            data = data.merge(dates_all, on='ReportDate', how='right')
            data = data.sort_values(by='ReportDate')
            data = data.fillna(0)
            columns = list(set(data.columns) - set(['ReportDate']))
            date_diff = get_manager_asset_date_diff(personal_id, begin_date, end_date)
            data.loc[data['ReportDate'].isin(date_diff), columns] = np.nan
        else:
            data = pd.DataFrame()
    else:
        query = """
        select report_date ReportDate, bond_rating, ratio_nv
        from manager_bondrating
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        and rating_type = %s
        """ % (personal_id, begin_date, end_date, rating_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            dates_all = pd.date_range(begin_date, end_date + pd.offsets.QuarterBegin(1), freq='Q')
            dates_all = pd.DataFrame(dates_all, columns=['ReportDate'])
            dates_all['date'] = dates_all['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
            dates_all['date'] = dates_all['date'].str[-5:]
            dates_all = dates_all[~dates_all['date'].isin(['09-30', '03-31'])].reset_index(level=0, drop=True)
            data = data.pivot_table(values='ratio_nv', index='ReportDate', columns='bond_rating').reset_index()
            # date_list1 = data['ReportDate'].tolist()
            # date_list2 = dates_all['ReportDate'].tolist()
            # date_diff = np.setdiff1d(date_list2, date_list1)
            data = data.merge(dates_all[['ReportDate']], on='ReportDate', how='right')
            data = data.sort_values(by='ReportDate')
            data = data.fillna(0)
            columns = list(set(data.columns) - set(['ReportDate']))
            date_diff = get_manager_asset_date_diff(personal_id, begin_date, end_date)
            data.loc[data['ReportDate'].isin(date_diff), columns] = np.nan
        else:
            data = pd.DataFrame()
    return data


# def bond_distribution_changes(personal_id, begin_date, end_date, dis_type, rating_type=0):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     if dis_type == 'kind':
#         port_data = pd.DataFrame()
#         for i in fund_pool.index:
#             port_data = port_data.append(MF_bps.get_bond_kinds(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         if len(port_data) == 0:
#             return pd.DataFrame()
#         port_data['MarketValue'] /= 100000000
#         data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = size_data[['ReportDate', 'MarketValue']]
#         size_data.columns = ['ReportDate', 'size']
#         data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#         data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#         data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'BondType', fill_value=0).reset_index()
#         data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                             (data_use['ReportDate'] <= end_date)]
#     else:
#         port_data = pd.DataFrame()
#         for i in fund_pool.index:
#             port_data = port_data.append(MF_bcg.get_bond_grading(
#                 fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i], rating_type))
#         if len(port_data) == 0:
#             return pd.DataFrame()
#         port_data['MarketValue'] /= 100000000
#         data_use = port_data.groupby(['ReportDate', 'BondType']).apply(lambda x: x['MarketValue'].sum())
#         data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#         size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#         if len(size_data) == 0:
#             return pd.DataFrame()
#         size_data = size_data[['ReportDate', 'MarketValue']]
#         size_data.columns = ['ReportDate', 'size']
#         data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#         data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#         data_use = data_use.pivot_table('ratio_in_nv', 'ReportDate', 'BondType', fill_value=0).reset_index()
#         data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                             (data_use['ReportDate'] <= end_date)]
#     return data_use


# 前五大重仓债券
def max_bonds(personal_id, end_date):
    if type(end_date) == str:
        end_date = pd.to_datetime(end_date)
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
    port_data = pd.DataFrame()
    for i in fund_pool.index:
        port_data = port_data.append(MF_bpd.get_key_bonds(
            fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
        port_data = port_data.append(MF_QDpd.get_key_bonds(
            fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
    if len(port_data) == 0:
        return pd.DataFrame()
    port_data['MarketValue'] /= 100000000
    size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
    if len(size_data) == 0:
        return pd.DataFrame()
    size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
    data_use = port_data[port_data['ReportDate'] == end_date]
    if len(data_use) == 0:
        return pd.DataFrame()
    # data_use['SecuCode'] = data_use['SecuCode'].apply(lambda x: x.replace(' ', ''))
    data_use0 = data_use.groupby('SecuCode').apply(lambda x: x['MarketValue'].sum()).reset_index()
    data_use = data_use0.merge(data_use[['SecuCode', 'ChiNameAbbr']].drop_duplicates(subset=['SecuCode'], keep='first'),
                               on='SecuCode', how='left').drop(['SecuCode'], axis=1).set_index('ChiNameAbbr')
    data_use = pd.DataFrame(data_use / size_data[end_date]).rename(columns={0: 'ratio_in_nv'})
    data_use = data_use.sort_values('ratio_in_nv', ascending=False).reset_index().head(5)
    return data_use


def get_manager_keybond_change(personal_id, begin_date, end_date):
    try:
        query = """
        select report_date, bond_code SecuCode, bond_abbr ChiNameAbbr, ratio_nv
        from manager_keybond
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (personal_id, begin_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['report_date', 'ratio_nv'], ascending=[False, False])
        return data
    finally:
        pass


def max_bonds_changes(personal_id, begin_date, end_date):
    port_data = get_manager_keybond_change(personal_id, begin_date, end_date)
    if port_data.empty:
        return pd.DataFrame()
    port_data['report_date'] = port_data['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    port_data = port_data.replace({None: np.nan})
    report_dates = port_data['report_date'].unique().tolist()
    df = port_data.pivot_table(index=['SecuCode', 'ChiNameAbbr'], values='ratio_nv', columns='report_date')
    columns = sorted(df.columns, reverse=True)
    df = df[columns]
    df = df.sort_values(by=report_dates[0], ascending=False)
    num = df.count(axis=1).reset_index().rename(columns={0: 'num'})
    num['num_all'] = len(report_dates)
    df = df.reset_index().rename_axis(None, axis=1)
    df = df.merge(num, on=['SecuCode', 'ChiNameAbbr'], how='left')
    return df

# 前五大重仓债券权重变化
# def max_bonds_changes(personal_id, begin_date, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(datetime.now())
#     port_data = pd.DataFrame()
#     for i in fund_pool.index:
#         port_data = port_data.append(MF_bpd.get_key_bonds(
#             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         port_data = port_data.append(MF_QDpd.get_key_bonds(
#             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#     if len(port_data) == 0:
#         return pd.DataFrame()
#     port_data['MarketValue'] /= 100000000
#     # port_data['SecuCode'] = port_data['SecuCode'].apply(lambda x: x.replace(' ', ''))
#     data_use = port_data.groupby(['ReportDate', 'SecuCode'])['MarketValue'].sum()
#     data_use = pd.DataFrame(data_use, columns=['MarketValue']).reset_index()
#     size_data = manager_size(personal_id, data_use['ReportDate'].min(), end_date)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     size_data = size_data[['ReportDate', 'MarketValue']]
#     size_data.columns = ['ReportDate', 'size']
#     data_use = pd.merge(data_use, size_data, on='ReportDate', how='inner').sort_values('ReportDate')
#     data_use['ratio_in_nv'] = data_use['MarketValue'] / data_use['size']
#     data_use = data_use[(data_use['ReportDate'] >= begin_date) &
#                         (data_use['ReportDate'] <= end_date)]
#     if len(data_use) == 0:
#         return pd.DataFrame()
#     data_use['ReportDate'] = data_use['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
#     result_data = data_use.pivot_table('ratio_in_nv', 'SecuCode', 'ReportDate')
#     column_list = result_data.columns.tolist()
#     column_list.sort(reverse=True)
#     result_data = result_data[column_list]
#     result_data['num'] = data_use.groupby('SecuCode').apply(lambda x: len(x))
#     result_data['num_all'] = len(result_data.columns) - 1
#     result_data = result_data.sort_values(result_data.columns[0], ascending=False).reset_index()
#     result_data = result_data.merge(port_data[['SecuCode', 'ChiNameAbbr']].drop_duplicates(
#         subset=['SecuCode'], keep='first'), on='SecuCode', how='left')
#     return result_data


# =================================补充===========================
# 基金类型分布时段接口：
def fund_type_distribution_time_period(personal_id):
    hist_funds = MF_fn.get_fund_pool(personal_id)
    hist_funds['EndDate'] = hist_funds['EndDate'].fillna(pd.to_datetime(datetime.now().strftime('%Y-%m-%d')))
    start_date = hist_funds['BeginDate'].min()
    end_date = hist_funds['EndDate'].max()
    end_list = [end_date] * 6
    start_list = [start_date, pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0))]
    for i in [1, 3, 5]:
        start_list.append(max(start_date, end_date + relativedelta(years=-i)))
    period_list = ['since_founded', 'year_start', 'one_year',
                   'three_years', 'five_years']
    fund_periods = pd.DataFrame({'period_name': period_list,
                                 'start_date': start_list,
                                 'end_date': end_list})
    return fund_periods


def create_date_list(start_date, end_date):
    date_list = pd.date_range(start_date, end_date, freq='d')
    dates = pd.DataFrame({'Date': date_list})
    return dates


def get_funds_number_by_dates_and_types(personal_id, period, end_date):
    # hist_funds = MF_fn.get_fund_pool(personal_id)
    hist_funds = get_manager_total_funds_by_date(personal_id, end_date)
    hist_funds['dimission_date'] = hist_funds['dimission_date'].fillna(pd.to_datetime(datetime.now().strftime('%Y-%m-%d')))
    end_date = min(end_date, hist_funds['dimission_date'].max())
    start_date = hist_funds['accession_date'].min()
    if period == 'year_start':
        start_date = max(start_date, pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0)))
    elif period == 'one_year':
        start_date = max(start_date, end_date + relativedelta(years=-1))
    elif period == 'two_years':
        start_date = max(start_date, end_date + relativedelta(years=-2))
    elif period == 'three_years':
        start_date = max(start_date, end_date + relativedelta(years=-3))
    elif period == 'five_years':
        start_date = max(start_date, end_date + relativedelta(years=-5))
    dates = create_date_list(start_date, end_date)
    # fund_list = hist_funds['fund_code'].unique().tolist()
    main_list = hist_funds['maincode'].unique().tolist()
    for fund_code in main_list:
        hist_fund = hist_funds[hist_funds['maincode'] == fund_code]
        sub_date = pd.DataFrame()
        for j in np.arange(len(hist_fund)):
            start = hist_fund['accession_date'].iloc[j]
            end = hist_fund['dimission_date'].iloc[j]
            sub_date_list = pd.DataFrame({'Date': pd.date_range(start, end, freq='d')})
            sub_date = sub_date.append(sub_date_list)
        sub_date = sub_date.drop_duplicates(subset='Date', keep='first')
        sub_date = sub_date.sort_values(by='Date')
        sub_date[fund_code] = 1
        dates = pd.merge(dates, sub_date, on='Date', how='left')
    fund_hist_types = get_maincode_hist_types(main_list)
    fund_hist_types = fund_hist_types.sort_values(by='start_date')
    # fund_types = fi.get_fund_type(innercode_list)

    dates = pd.melt(dates, id_vars='Date', value_name='number', var_name='maincode')
    # dates['InnerCode'] = dates['InnerCode'].apply(lambda x: re.search('\\d+', str(x)).group()).astype(int)
    dates = dates.sort_values(by='Date')
    dates = pd.merge_asof(dates, fund_hist_types, by='maincode',
                          left_on='Date', right_on='start_date', direction='backward')
    # dates = pd.merge(dates, fund_types[['InnerCode', 'first_class_type']], on='InnerCode', how='left')
    number_by_type = dates.groupby(['Date', 'fund_type'])['number'].sum()
    number_by_type = number_by_type.reset_index()
    number_by_type = number_by_type[number_by_type["number"] > 0.0]

    return number_by_type


# 基金类型分布接口
def get_funds_number_by_freq_and_types(personal_id, period, freq, end_date):
    end_date = pd.to_datetime(end_date)
    number_by_type = get_funds_number_by_dates_and_types(personal_id, period, end_date)
    if len(number_by_type) == 0:
        return pd.DataFrame()
    number_by_type['year'] = number_by_type['Date'].dt.year
    if freq == 'month':
        number_by_type['month'] = number_by_type['Date'].dt.month
        number_by_freq = number_by_type.groupby(['year', 'month', 'fund_type'])['number'].max()
        number_by_freq = number_by_freq.reset_index()
        number_by_freq = number_by_freq.pivot_table(values='number',
                                                    columns='fund_type',
                                                    index=['year', 'month']).reset_index().rename_axis(None, axis=1)
    elif freq == 'quarter':
        number_by_type['quarter'] = number_by_type['Date'].dt.quarter
        number_by_freq = number_by_type.groupby(['year', 'quarter', 'fund_type'])['number'].max()
        number_by_freq = number_by_freq.reset_index()
        number_by_freq = number_by_freq.pivot_table(values='number',
                                                    columns='fund_type',
                                                    index=['year', 'quarter']).reset_index().rename_axis(None, axis=1)
    else:
        number_by_freq = number_by_type.groupby(['year', 'fund_type'])['number'].max()
        number_by_freq = number_by_freq.reset_index()
        number_by_freq = number_by_freq.pivot_table(values='number',
                                                    columns='fund_type', index='year').reset_index().rename_axis(
            None, axis=1)

    return number_by_freq


def calculate_fund_interval_return(innercode, start_date, end_date):
    nvs = MF_fnv.get_fund_start_and_end_nv(innercode, start_date, end_date)
    if not nvs.empty:
        interval_return = nvs['UnitNVRestored'].iloc[-1] / nvs['UnitNVRestored'].iloc[0] - 1
    else:
        interval_return = np.nan

    return interval_return


def calculate_fund_interval_returns(innercodes, start_date, end_date):
    interval_returns = list()
    for innercode in innercodes:
        interval_return = calculate_fund_interval_return(innercode, start_date, end_date)
        interval_returns.append(interval_return)
    return interval_returns


def get_return_distribution(interval_returns):
    returns = 100 * np.array(interval_returns)
    num_bin = 4
    bin_range = np.int((np.int(np.abs(np.min(returns)) + np.abs(np.max(returns))) + 1) / num_bin) + 1
    bin_lims = np.array([np.int(np.min(returns)) - 1 + bin_range * i for i in np.arange(num_bin + 1)])
    hist1_num, _ = np.histogram(returns, bins=bin_lims)

    hist1 = hist1_num / hist1_num.sum()
    i = 0
    for i in np.arange(num_bin) + 1:
        if hist1[num_bin - i] != 0:
            break
    if i != 1:
        hist1 = hist1[: - i + 1]

        hist1_num = hist1_num[: - i + 1]

        bin_lims = bin_lims[: - i + 1]
    return_distribution = pd.DataFrame({'fund_return_distribution': list(hist1),
                                        'fund_return_num': list(hist1_num)
                                        })
    bin_lims = pd.DataFrame({'bin_lims': list(bin_lims / 100)})
    return_distribution = {'return_distribution': return_distribution,
                           'bin_lims': bin_lims}
    return return_distribution


def get_return_distribution_by_zero(interval_returns):
    interval_returns = np.array(interval_returns)
    fund_lower_than_zero_num = len(interval_returns[interval_returns <= 0])
    fund_higher_than_zero_num = len(interval_returns[interval_returns > 0])
    total_num = len(interval_returns)
    fund_lower_than_zero_ratio = fund_lower_than_zero_num / total_num
    fund_higher_than_zero_ratio = fund_higher_than_zero_num / total_num

    return_distribution_by_zero = pd.DataFrame({'fund_lower_than_zero_num':
                                                    [fund_lower_than_zero_num],
                                                'fund_higher_than_zero_num':
                                                    [fund_higher_than_zero_num],
                                                'fund_lower_than_zero_ratio':
                                                    [fund_lower_than_zero_ratio],
                                                'fund_higher_than_zero_ratio':
                                                    [fund_higher_than_zero_ratio]
                                                })
    return return_distribution_by_zero


def get_index_vol(index_code, start_date, end_date):
    query = """
    SELECT EndDate, volatility/SQRT(250) volatility_12
    FROM index_indicators
    WHERE code = '{index_code}'
    AND EndDate >= '{start_date}'
    AND EndDate <= '{end_date}'
    AND period = 12
    order by EndDate asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_vol = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_vol = index_vol.reset_index(level=0, drop=True)
    return index_vol


def get_manager_vol(personal_code, manager_type):
    try:
        manager_type = int(manager_type)
        query = """
        select end_date TradingDay, volatility_12/SQRT(250) volatility_12 
        from mfm_volatility 
        where manager_code = %s 
        and manager_type = %s 
        order by end_date
        """ % (personal_code, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


#20240807 改收益波动走势接口为近1年波动率走势
def return_and_volatility(personal_id, manager_type, index_code, begin, end):
    manager_type = int(manager_type)
    manager_data = get_manager_vol(personal_id, manager_type)
    if manager_data.empty:
        return pd.DataFrame()
    index_start_date = '2002-01-01'
    index_vol = get_index_vol(index_code, index_start_date, end)
    if index_vol.empty:
        index_con_vol = pd.DataFrame(columns=['TradingDay', 'base_vol'])
    else:
        index_con_vol = pd.DataFrame({'TradingDay': index_vol['EndDate'],
                                      'base_vol': index_vol['volatility_12']})
        index_con_vol = index_con_vol.reset_index(level=0, drop=True)

    if manager_type in (1, 3, 101, 102):
        high = 0.016559  # 高的占25%  沪深300指数
        low = 0.009303  # 低的占25%  沪深300指数
        threshold = pd.DataFrame({'high': [high],
                                  'low': [low]})
    elif manager_type in (2, 103):
        high = 0.001930  # 高的占25%  中证债券型基金指数
        low = 0.001126  # 低的占25%  中证债券型基金指数
        threshold = pd.DataFrame({'high': [high],
                                  'low': [low]})
    else:
        threshold = pd.DataFrame()
    manager_con_vol = pd.DataFrame({'TradingDay': manager_data['TradingDay'],
                                    'manager_vol': manager_data['volatility_12']})
    manager_data = pd.merge(manager_con_vol, index_con_vol, on='TradingDay', how='outer')
    manager_data = manager_data.sort_values(by='TradingDay')
    manager_data = manager_data[(manager_data['TradingDay'] >= begin) &
                                (manager_data['TradingDay'] <= end)].reset_index(level=0, drop=True)
    total_length = len(manager_data)
    if len(manager_data) == 0:
        return pd.DataFrame()
    else:
        missing_rate = len(manager_data[manager_data['manager_vol'].isnull()]) / total_length
        return {'con_vols': manager_data[['TradingDay', 'manager_vol', 'base_vol']],
                'threshold': threshold,
                'missing_rate': missing_rate}


def forecast_var_by_ewma_for_a_period(log_return):
    index_return = log_return.reset_index(drop=True)
    decay_factor = 0.94
    index_vars = [np.nan]
    # index_vars = np.zeros(len(dates), dtype=[('TradingDay', 'U10'), ('realized_vol', 'f8')])

    for i in np.arange(1, len(index_return)):
        index_return_t = index_return[max(0, i - 1000):i]
        con_vol = fit_ewma(index_return_t, decay_factor)
        realized_vol = con_vol.iloc[-1]
        index_vars.append(realized_vol)
        # index_vars[i] = (date, realized_vol)
    return index_vars


def fit_ewma(x, decay_factor):
    sample = x[~np.isnan(x)]
    ar = ZeroMean(sample)
    ar.volatility = EWMAVariance(decay_factor)
    res = ar.fit(update_freq=0, disp='off')
    con_vol = np.sqrt(res.conditional_volatility)
    return con_vol


# ==============================货币市场基金基金使用===================
# 累计收益率走势接口
def cumulative_return_curve_time_period(fund_code, end_date):
    start_date = '1900-01-01'
    fund_data = MF_fnv.get_daily_growth(fund_code, start_date, end_date)
    change_dates = get_fund_change_date(fund_code)
    change_dates = change_dates['StartDate'].apply(lambda x: x.strftime('%Y-%m-%d')).tolist()
    if len(fund_data) == 0:
        return {}
    else:
        start_date = fund_data['TradingDay'].min()
        end_date = fund_data['TradingDay'].max()
        end_list = [end_date] * 10
        year_start = max(start_date, pd.to_datetime(datetime(end_date.year, 1, 1, 0, 0)))
        start_list = [start_date, year_start]
        for i in [1, 3, 6, 12, 36, 60, 84, 120]:
            period_start = end_date + relativedelta(months=-i) + relativedelta(days=1)
            start_list.append(max(start_date, period_start))
        period_list = ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                       'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years']
        fund_periods = pd.DataFrame({'period_name': period_list,
                                     'start_date': start_list,
                                     'end_date': end_list})
        periods = {'fund_period': fund_periods,
                   'change_dates': change_dates}

        return periods


def get_mf_index_data(fund_code, index_code, begin, end):
    """
    提取特定指数的行情+业绩比较基准
    """
    try:
        if index_code == 'benchmark':
            query = """
                select q.EndDate TradingDay, q.DailyBenchGR/100 rf
                from MF_BenchmarkGrowthRate q where q.InnerCode='%s' and q.EndDate<='%s' and q.EndDate>='%s'
                """ % (fund_code, end, begin)
            index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        else:
            query = """
                select q.close ClosePrice, q.end_date TradingDay, q.preclose PrevClosePrice 
                from index_daily_quote q where q.index_code='%s' and q.end_date<='%s' and q.end_date>='%s'
                """ % (index_code, end, begin)
            index_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            index_data['rf'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
        index_data = index_data[['TradingDay', 'rf']]

        return index_data
    finally:
        pass


def cumulative_return_curve(fund_code, index_code, start_date, end_date):
    fund_secucode = fi.get_fund_secucodes([fund_code])
    secucode = fund_secucode['SecuCode'].iloc[0]
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    start = get_last_mf_nv_date_before_date(secucode, start_date)
    if not start.empty:
        start = start['end_date'].iloc[0]
    else:
        start = start_date
    fund_data = get_daily_growth(secucode, start_date, end_date)
    if len(fund_data) == 0:
        return pd.DataFrame()
    index_data = get_mf_index_data(fund_code, index_code, start_date, end_date)
    index_data['index_return'] = np.log(index_data['rf'] + 1)
    index_data = index_data[['TradingDay', 'index_return']]
    fund_data = pd.merge(fund_data, index_data, on='TradingDay', how='left')
    if start == start_date:
        fund_data.loc[0, 'index_return'] = 0
    fund_data = fund_data.fillna(0)
    fund_data['fund_return'] = np.exp(fund_data['fund_return'].cumsum()) - 1
    fund_data['index_return'] = np.exp(fund_data['index_return'].cumsum()) - 1
    if start != start_date:
        first_data = pd.DataFrame({'TradingDay': [pd.to_datetime(start)],
                                   'fund_return': [0],
                                   'index_return': [0]})
        result = first_data.append(fund_data)
    else:
        result = fund_data
    return result


def get_manager_half_year_report_dates(personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    fund_pool = get_fund_pool(personal_id)
    # fund_pool = fund_pool[(fund_pool['BeginDate'] <= end_date) &
    #                       ((fund_pool['EndDate'] >= end_date) | (fund_pool['EndDate'].isnull()))]
    if fund_pool.empty:
        return pd.DataFrame()
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(end_date)
    fund_pool.loc[fund_pool['EndDate'] > end_date, 'EndDate'] = end_date
    fund_time = dict(fund_pool.set_index('InnerCode'))
    asset_dates = MF_isn.get_half_year_report_dates(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                    fund_pool['EndDate'].max())
    asset_dates = asset_dates.rename(columns={'EndDate': 'ReportDate'})
    asset_dates = asset_dates.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
    asset_dates = asset_dates.reset_index(drop=True)
    if asset_dates.empty:
        return {}
    date_list = asset_dates['ReportDate'].drop_duplicates().to_list()
    date_list.sort(reverse=True)
    date_list = pd.DataFrame(date_list, columns=['end_date'])
    return date_list


# 旗下基金分布
def get_manager_fund_type_distribution(request_id, type, personal_id):
    funds_under_management = MF_fn.get_funds_under_management(personal_id)
    innercodes = funds_under_management['InnerCode'].tolist()
    secucodes = fi.get_fund_secucodes(innercodes)
    codes = secucodes['SecuCode'].tolist()
    fund_types = ft.get_funds_types(codes)
    fund_sizes = fi.get_fund_size_by_codes(codes)
    funds = pd.merge(fund_types[['SecuCode', 'first_class_type']], fund_sizes, on='SecuCode', how='left')
    fund_size_by_type = funds.groupby('first_class_type')['size'].sum().reset_index()
    fund_size_by_type['ratio'] = fund_size_by_type['size']/(fund_size_by_type['size'].sum())
    fund_size_by_type = fund_size_by_type.rename(columns={'first_class_type': 'fund_type'})
    fund_size_by_type = fund_size_by_type.sort_values(by='ratio', ascending=False)
    fund_size_by_type = fund_size_by_type.reset_index(level=0, drop=True)
    fund_type_distribution = fund_size_by_type[['fund_type', 'ratio']]
    return fund_type_distribution


# 股票行业收益归因
def manager_industry_attribution(request_id, type, manager_code, start_date, end_date,
                                 industry_standard, port_type):

    if port_type == 'top10':
        manager_industry_attribution = get_manager_top10_attribution(
            manager_code, start_date, end_date, industry_standard)
    else:
        manager_industry_attribution = get_manager_all_atribution(
            manager_code, start_date, end_date, industry_standard)
    return manager_industry_attribution


def get_manager_top10_attribution(manager_code, start_date, end_date, industry_standard):
    start_date = pd.Timestamp(start_date)
    end_date = pd.Timestamp(end_date)
    last_half_start_date = start_date - pd.offsets.QuarterEnd() * (1 - int(start_date.is_quarter_end))

    date_list = pd.date_range(last_half_start_date,
                              end_date + pd.offsets.QuarterBegin(1), freq='Q')
    if len(date_list) > 0:
        date_list = date_list[:-1]
    manager_portfolios = pd.DataFrame(columns={'ChiNameAbbr': 'ratio_in_nv'})

    for i in np.arange(len(date_list)):
        date = pd.to_datetime(date_list[i])
        logger.info(date)
        portfolio = max_stocks(manager_code, date)
        manager_portfolios.append(portfolio)

    return manager_industry_attribution



def get_manager_all_atribution(request_id, type, manager_code, start_date, end_date, industry_standard):

    return manager_industry_attribution



#2 基金经理
def get_fund_manager_info_new(personal_id, end_date):
    try:
        query = """
        select * from zhijunfund.presave_fund_manager_time_rank
        where PersonalCode = %s and 
        end_date=(select max(end_date) from zhijunfund.presave_fund_manager_time_rank where end_date <= '%s')
        """ % (personal_id, end_date)
        manager_info = pd.read_sql(query, DbUtil.get_conn())
        total_manager = manager_info['total_manager']
        total_manager = total_manager.reset_index(drop=True)
        # 从业年限管理年限排名
        s_1 = ""
        if manager_info['ExperienceTimeRank'].isnull().any():
            s_1 += "该经理从业年限未知，"
        else:
            manager_experience_rank = manager_info['ExperienceTimeRank']
            manager_experience_rank = manager_experience_rank.reset_index(drop=True)
            exp_rank = manager_experience_rank[0] / total_manager[0]
            if exp_rank <= 0.3:
                s_1 += "该基金经理从业年限较长，"
            elif exp_rank >= 0.7:
                s_1 += "该基金经理从业年限较短，"
            else:
                s_1 += '该基金经理从业年限中等，'

        s_2 = ''
        if manager_info['ManagementTimeRank'].isnull().any():
            s_2 += '管理年限未知'
        else:
            management_rank = manager_info['ManagementTimeRank']
            management_rank = management_rank.reset_index(drop=True)
            management_rank = management_rank[0] / total_manager[0]
            if management_rank <= 0.3:
                s_2 += "管理年限较长"
            elif management_rank >= 0.7:
                s_2 += "管理年限较短"
            else:
                s_2 += '管理年限中等'

        # query = f"""
        #                            select period, ex_annual_return_percentile,
        #                                   maximum_drawdown_percentile,
        #                                   sharpe_percentile, down_std_percentile
        #                            from fund_manager_radar_chart
        #                            where PersonalCode = {personal_id}
        #                            and period in (1, 3, 5)
        #                            and TradingDay =
        #                                (
        #                                select max(TradingDay)
        #                                from fund_manager_radar_chart
        #                                where TradingDay <= '%s'
        #                                )
        #                            """ % (end_date)
        # performance_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        tmp = fund_manager_radar_chart.get_ret_risk_percentile_by_date(personal_id, end_date)
        if not tmp[tmp['period'] == 5].empty:
            ret = (tmp.loc[tmp['period'] == 5, 'ex_annual_return_percentile'].iloc[0] +
                   tmp.loc[tmp['period'] == 5, 'sharpe_percentile'].iloc[0]) / 2
            risk = (tmp.loc[tmp['period'] == 5, 'maximum_drawdown_percentile'].iloc[0] +
                    tmp.loc[tmp['period'] == 5, 'down_std_percentile'].iloc[0]) / 2
            manager_r_1 = ""
            if ret > 0.7:
                manager_r_1 += "博取收益能力强，"
            elif ret < 0.3:
                manager_r_1 += "博取收益能力弱，"
            else:
                manager_r_1 += "博取收益能力中等，"
            if risk > 0.7:
                manager_r_1 += "控制风险能力强。"
            elif risk < 0.3:
                manager_r_1 += "控制风险能力弱。"
            else:
                manager_r_1 += "控制风险能力中等。"
        elif not tmp[tmp['period'] == 3].empty:
            ret = (tmp.loc[tmp['period'] == 3, 'ex_annual_return_percentile'].iloc[0] +
                   tmp.loc[tmp['period'] == 3, 'sharpe_percentile'].iloc[0]) / 2
            risk = (tmp.loc[tmp['period'] == 3, 'maximum_drawdown_percentile'].iloc[0] +
                    tmp.loc[tmp['period'] == 3, 'down_std_percentile'].iloc[0]) / 2
            manager_r_1 = ""
            if ret > 0.7:
                manager_r_1 += "博取收益能力强，"
            elif ret < 0.3:
                manager_r_1 += "博取收益能力弱，"
            else:
                manager_r_1 += "博取收益能力中等，"
            if risk > 0.7:
                manager_r_1 += "控制风险能力强。"
            elif risk < 0.3:
                manager_r_1 += "控制风险能力弱。"
            else:
                manager_r_1 += "控制风险能力中等。"
        elif not tmp[tmp['period'] == 1].empty:
            ret = (tmp.loc[tmp['period'] == 1, 'ex_annual_return_percentile'].iloc[0] +
                   tmp.loc[tmp['period'] == 1, 'sharpe_percentile'].iloc[0]) / 2
            risk = (tmp.loc[tmp['period'] == 1, 'maximum_drawdown_percentile'].iloc[0] +
                    tmp.loc[tmp['period'] == 1, 'down_std_percentile'].iloc[0]) / 2
            manager_r_1 = ""
            if ret > 0.7:
                manager_r_1 += "博取收益能力强，"
            elif ret < 0.3:
                manager_r_1 += "博取收益能力弱，"
            else:
                manager_r_1 += "博取收益能力中等，"
            if risk > 0.7:
                manager_r_1 += "控制风险能力强。"
            elif risk < 0.3:
                manager_r_1 += "控制风险能力弱。"
            else:
                manager_r_1 += "控制风险能力中等。"
        else:
            manager_r_1 = ""
        if len(manager_r_1) != 0:
            manager_r_1 =  manager_r_1

        n = [s_1 + s_2 +'。'+manager_r_1]

        return n
    except:
        return ""


def get_manager_basic_info(personal_id):
    try:
        query = """
        select fmi.PersonalCode, fmi.ChineseName chineseName, ct.MS chiEducation, 
        fmi.Gender gender, fmi.Background background, fmi.practice_date
        from fund_manager_information fmi 
        join jydb.CT_SystemConst ct
        on fmi.Education = ct.DM
        where fmi.PersonalCode = %s 
        and ct.LB = 1154
        """ % (personal_id)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_company_by_date(personal_id, end_date):
    try:
        query = """
        select ia.InvestAdvisorName company, me.InvestAdvisorCode company_code, me.PersonalCode,me.EndDate
        from MF_ManagerExperience me 
        join MF_InvestAdvisorOutline ia 
        on me.InvestAdvisorCode = ia.InvestAdvisorCode
        where me.PersonalCode = %s 
        and me.BeginDate < '%s'
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def calculate_managed_funds_performance_by_date(request_id, type, personal_id, end_date):
    total_funds = get_manager_total_funds_by_date(personal_id, end_date)
    secucodes = total_funds['fund_code'].tolist()
    fund_types = get_funds_type_by_date(secucodes, end_date)
    total_funds = total_funds.merge(fund_types[['secucode', 'third_class_type']],
                                    left_on='fund_code', right_on='secucode', how='left')
    total_funds = total_funds.rename(columns={'third_class_type': 'fund_type'})
    total_funds['dimission_date_temp'] = total_funds['dimission_date']
    total_funds['dimission_date_temp'] = total_funds['dimission_date_temp'].fillna(
        pd.to_datetime(end_date))
    total_funds = get_manager_funds_performance(total_funds)
    total_funds.dimission_date = total_funds.dimission_date.astype(str)
    total_funds.dimission_date = total_funds.dimission_date.apply(lambda x: None if x == "NaT" else x)

    return total_funds



def get_employmentAll(manager_code):
    try:
        query = """
        SELECT ROUND(FLOOR(EmploymentAll/12 * 100) / 100,2) as year
        FROM jydb.MF_ManagerExperience 
        WHERE PersonalCode = {PersonalCode} order by UpdateTime desc limit 1
        """.format(PersonalCode=manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if len(data) > 0:
            data = data['year'].iloc[0]
        else:
            data = 0
        return data
    finally:
        pass


def get_funds_under_management_by_date(manager_code, end_date):
    try:
        query = """
        select mf.fund_code, fi.maincode, fi.main_secucode, mf.accession_date, mf.dimission_date,
        fi.StartDate, fi.expire_date
        from manager_funds mf
        join fund_information fi
        on mf.fund_code = fi.secucode
        where mf.manager_code = %s 
        and mf.post_name = 1
        and mf.accession_date <= '%s'
        and (mf.dimission_date >= '%s' or mf.dimission_date is null)
        """ % (manager_code, end_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_information_by_date(request_id, type, personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    basic_info = get_manager_basic_info(personal_id)
    if basic_info.empty:
        return {}
    chineseName = basic_info['chineseName'].iloc[0]
    chiEducation = basic_info['chiEducation'].iloc[0]
    gender = basic_info['gender'].iloc[0]
    background = basic_info['background'].iloc[0]
    practice_date = basic_info['practice_date'].iloc[0]
    company = get_manager_company_by_date(personal_id, end_date)
    companys = company[(company['EndDate'] >= end_date) | (company['EndDate'].isnull())]
    if not companys.empty:
        company_name = companys['company'].iloc[0]
        company_code = companys['company_code'].iloc[0]
    else:
        companyc = company[(company['EndDate'] == company['EndDate'].max())]
        company_name = companyc['company'].iloc[0]
        company_code = companyc['company_code'].iloc[0]
    if not pd.isnull(practice_date):
        practice_year = "%.3f" % max(0, (end_date - practice_date).days/365)
        practice_year = float(re.findall(r"\d{1,}?\.\d{2}", str(practice_year))[0])
    else:
        practice_year = np.nan
    #20240724 统计口径 在管产品为已成立未终止基金
    funds_under_managements = get_funds_under_management_by_date(personal_id, end_date)
    if not funds_under_managements.empty:
        funds_under_management = funds_under_managements[((funds_under_managements['dimission_date'].isnull()) |
                                                         (funds_under_managements['dimission_date'] >= end_date)) &
                                                         (funds_under_managements['StartDate'] <= end_date) &
                                                         ((funds_under_managements['expire_date'] > end_date) |
                                                          (funds_under_managements['expire_date'].isnull()))]
        maincodes = funds_under_management['maincode'].unique().tolist()
        fn_under_management = len(maincodes)
        secucodes = funds_under_management['fund_code'].tolist()
    else:
        secucodes = []
        fn_under_management = 0
    # if funds_under_management.empty:
    #     maincodes = []
    #     funds_under_management = funds_under_managements[funds_under_managements['dimission_date'] ==
    #                                                      funds_under_managements['dimission_date'].max()]
    total_funds = get_manager_total_funds_by_date(personal_id, end_date)
    total_funds['dimission_date'].fillna(end_date, inplace=True)

    # 2025-06-16 修改管理年限
    year_count = get_employmentAll(personal_id)
    #management_periods = combine_overlapping_datetime(total_funds[['accession_date', 'dimission_date']])
    #day_count = (management_periods['dimission_date'] - management_periods[
    #    'accession_date']).sum().days  # total length
    #year_count = "%.3f" % (day_count/365)
    #year_count = float(re.findall(r"\d{1,}?\.\d{2}", str(year_count))[0])

    # if round(day_count / 365, 1) == round(day_count / 365):
    #     year_count = round(day_count / 365)
    # else:
    #     year_count = round(day_count / 365, 1)

    fn_total = len(total_funds[~total_funds['maincode'].str.contains('j', case=False, na=False)]['maincode'].unique())
    if len(secucodes) > 0:
        fund_sizes = get_last_funds_size_by_date(secucodes, end_date)
        total_size = fund_sizes['size'].sum()
        fund_types = get_funds_type_by_date(secucodes, end_date)
        funds_under_management = funds_under_management.merge(fund_types[['secucode', 'third_class_type']],
                                                              left_on='fund_code', right_on='secucode', how='left')
        funds_under_management = funds_under_management.rename(columns={'third_class_type': 'fund_type'})
        funds_under_management['dimission_date_temp'] = funds_under_management['dimission_date']
        funds_under_management.loc[funds_under_management['dimission_date'] > end_date, 'dimission_date_temp'] = end_date
        funds_under_management['dimission_date_temp'] = funds_under_management['dimission_date_temp'].fillna(end_date)
        funds_under_management = get_manager_funds_performance(funds_under_management)
        funds_under_management['management_time'] = (funds_under_management['dimission_date_temp'] -
                                                     funds_under_management['accession_date']).dt.days
        mf_secucodes = fund_types[fund_types['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]['secucode'].tolist()
        nomf_size = total_size - fund_sizes[fund_sizes['secucode'].isin(mf_secucodes)]['size'].sum()
        fund_sizes = fund_sizes.merge(fund_types, on='secucode', how='left')
        major_types = fund_sizes.groupby('label')['size'].sum().reset_index()
        major_types = major_types.sort_values(by='size', ascending=False)
        if not major_types.empty:
            major_type = major_types['label'].iloc[0]
        else:
            major_type = np.nan
        represent_funds = funds_under_management[funds_under_management['management_time'] >= 90]
        if not represent_funds.empty:
            represent_funds = represent_funds.sort_values(by='performance', ascending=False).reset_index(level=0, drop=True)
            secucode = represent_funds['fund_code'].iloc[0]
            fund_type = get_fund_type_by_date(secucode, end_date)
            third_class_type = fund_type['third_class_type'].iloc[0]
            accession_date = represent_funds['accession_date'].iloc[0]
            index_return = get_index_growth_rate_by_period(index_code='000300', start_date=accession_date, end_date=end_date)
            if index_return.empty:
                fund_annual_return = np.nan
                index_annual_return = np.nan
            else:
                last_date = index_return['end_date'].iloc[-1]
                day_num = (end_date - accession_date).days + 1
                if third_class_type not in ['货币市场基金', '短期理财债券基金']:
                    fund_ret = get_fund_return_by_date_and_period(secucode, accession_date, last_date)  # 获取基金在起始日期和截止日期之间的日收益率
                else:
                    fund_ret = get_daily_growth(secucode, accession_date, last_date)
                    fund_ret = fund_ret.rename(columns={'fund_return': 'complex_log_return'})
                if fund_ret.dropna().empty:
                    fund_annual_return = np.nan
                    index_annual_return = np.nan
                else:
                    fund_interval_return = calculate_interval_return(asset_return=fund_ret['complex_log_return'])
                    index_interval_return = calculate_interval_return(asset_return=index_return['index_log_return'])
                    fund_annual_return = (1 + fund_interval_return) ** (1 / (day_num / 365)) - 1
                    index_annual_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
            fund_info = fi.get_fund_innercodes([secucode])
            representFund = fund_info['SecuAbbr'].iloc[0]
            innercode = fund_info['InnerCode'].iloc[0]
        else:
            secucode = np.nan
            representFund = np.nan
            innercode = np.nan
            fund_annual_return = np.nan
            index_annual_return = np.nan
    else:
        total_size = 0
        nomf_size = 0
        innercode = np.nan
        major_type = np.nan
        secucode = np.nan
        representFund = np.nan
        fund_annual_return = np.nan
        index_annual_return = np.nan
    basic_info = {'personalCode': personal_id, 'chineseName': chineseName, 'chiEducation': chiEducation,
                  'gender': gender, 'background': background, 'company': company_name, 'companyCode': company_code,
                  'fundsUnderManagement': fn_under_management, 'fundsInTotal': fn_total, 'size': total_size,
                  'sizeNoMf': nomf_size, 'representFund': representFund, 'secuCode': secucode,
                  'innerCode': innercode, 'managementTime': year_count, 'practiceYear': practice_year,
                  'majorType': major_type, 'fundAnnualReturn': fund_annual_return,
                  'indexAnnualReturn': index_annual_return}
    return basic_info


def calculate_manager_interval_return_by_date(request_id, type, personal_id, end_date):
    info = get_manager_info(personal_id)
    manager_name = info['ChineseName'].iloc[0]
    index_column_dict = {1: 'intervalReturn1', 3: 'intervalReturn3', 6: 'intervalReturn6',
                         12: 'intervalReturn12', 36: 'intervalReturn36',
                         60: 'intervalReturn60', 'thisyear': 'intervalReturn0', 'week': 'intervalReturn0p25'}
    query = """select TradingDay end_date, manager_index_r manager_return from fund_manager_index
                where PersonalCode = %s and if_fill = 0 and TradingDay <= '%s' order by TradingDay
    """ % (personal_id, end_date)
    manager_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if manager_data.empty:
        return {'manager': manager_name, 'intervalReturn1': np.nan, 'intervalReturn3': np.nan,
                'intervalReturn6': np.nan, 'intervalReturn12': np.nan, 'intervalReturn36': np.nan,
                'intervalReturn60': np.nan, 'intervalReturn0': np.nan, 'intervalReturn0p25': np.nan}
    periods = ['week', 1, 3, 6, 'thisyear', 12, 36, 60]
    date_today = manager_data['end_date'].max()
    year_start = pd.to_datetime(dt.datetime(date_today.year, 1, 1, 0, 0))
    week_start = date_today - relativedelta(weeks=1) + relativedelta(days=1)
    data_use = manager_data.reset_index(drop=True)
    result = list()
    end_date = data_use['end_date'].max()
    start_date = data_use['end_date'].min()
    for i in periods:
        if i == 'thisyear':
            s_time = year_start
        elif i == 'week':
            s_time = week_start
        elif i == 'all':
            s_time = start_date
        else:
            s_time = date_today - relativedelta(months=i) + relativedelta(days=1)
        temp = data_use[data_use['end_date'] >= s_time]
        ret = list()
        if len(temp) == 0:
            ret.append(end_date)
            ret.append(np.nan)
            ret.append(i)
            result.append(ret)
            continue
        manager_return = np.log(temp['manager_return'] + 1)
        if start_date <= s_time:
            interval_return = calculate_interval_return(manager_return)
        else:
            interval_return = np.nan
        ret.append(end_date)
        ret.append(interval_return)
        ret.append(i)
        result.append(ret)
    result = pd.DataFrame(result)
    result.columns = ['end_date', 'interval_return', 'period']
    result['column'] = result.period.map(index_column_dict)
    result = result.pivot_table(values='interval_return', columns='column', index='end_date').reset_index().rename_axis(None, axis=1)
    result = result.iloc[-1].to_dict()
    manager = {'manager': manager_name}
    result.update(manager)
    return result


def calculate_manager_term_performance_by_date(request_id, type, secuCode, personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    fund_type = get_fund_type_by_date(secuCode, end_date)
    fund_type = fund_type.rename(columns={'third_class_type': 'fund_type'})
    query = """
    select fund_code secucode, accession_date, dimission_date
    from manager_funds
    where fund_code = '%s'
    and manager_code = %s 
    and accession_date < '%s'
    and (dimission_date > '%s' or dimission_date is null)
    """ % (secuCode, personal_id, end_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty or fund_type.empty:
        return {'secuCode': secuCode, 'accession_date': np.nan, 'dimission_date': np.nan, 'management_time': np.nan,
                'performance': np.nan}
    data.loc[data['dimission_date'] > end_date, 'dimission_date'] = end_date
    data['dimission_date_temp'] = data['dimission_date']
    data['dimission_date_temp'] = data['dimission_date_temp'].fillna(end_date)
    data['management_time'] = (data['dimission_date_temp'] - data['accession_date']).dt.days
    data = data.merge(fund_type[['secucode', 'fund_type']], how='left', on='secucode')
    data = get_manager_funds_performance(data)
    data = data.drop(['fund_type', 'dimission_date_temp'], axis=1)
    data = data.rename(columns={'secucode': 'secuCode'})
    data['accession_date'] = data['accession_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    data['dimission_date'] = np.nan
    # data['dimission_date'] = data['dimission_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    data = data.iloc[-1].to_dict()
    return data


def calculate_managers_term_performance_by_date(request_id, type, secuCode, end_date):

    end_date = pd.to_datetime(end_date)
    end_date = get_last_tradingday(end_date)
    fund_type = get_fund_type_by_date(secuCode, end_date)
    fund_type = fund_type.rename(columns={'third_class_type': 'fund_type'})
    query = """
    select manager_code, manager_name, fund_code secucode, accession_date, dimission_date
    from manager_funds
    where fund_code = '%s'
    and post_name = 1
    and accession_date < '%s'
    """ % (secuCode, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.sort_values(by='accession_date')
    if data.empty or fund_type.empty:
        return {'secuCode': secuCode, 'accession_date': np.nan, 'dimission_date': np.nan, 'management_time': np.nan,
                'performance': np.nan}
    data.loc[data['dimission_date'] > end_date, 'dimission_date'] = end_date
    data.loc[data['dimission_date'].isnull(), 'dimission_date'] = end_date
    data['dimission_date_temp'] = data['dimission_date']
    data['dimission_date_temp'] = data['dimission_date_temp'].fillna(end_date)
    data['management_time'] = (data['dimission_date_temp'] - data['accession_date']).dt.days
    data = data.merge(fund_type[['secucode', 'fund_type']], how='left', on='secucode')
    data = get_manager_funds_performance(data)
    data = data.drop(['fund_type', 'dimission_date_temp'], axis=1)
    data = data.rename(columns={'secucode': 'secuCode'})
    data['accession_date'] = data['accession_date'].apply(lambda x: x.strftime('%Y-%m-%d'))

    # data['dimission_date'] = np.nan
    data['dimission_date'] = data['dimission_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    data = data.to_dict(orient='records')
    return data


def get_fund_nature_label(innercodes, end_date):
    try:
        query = """
        select ftc.InnerCode, ft.FundTagName
        from SHZQ_FundTagChange ftc
        join MFE_FundTag ft
        on ftc.FundTag = ft.FundTagCode
        where ftc.InnerCode in %s
        and ftc.StartDate <= '%s'
        and ftc.EndDate > '%s'
        and ftc.FundTag in (101810, 101811, 101812, 101813, 101814, 101815, 101816, 101817, 101818)
        """ % (str(tuple(innercodes)).replace(',)', ')'), end_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_manager_default_types(request_id, type, personal_id, end_date):
    end_date = pd.to_datetime(end_date)
    funds_under_management = get_manager_total_funds_by_date(personal_id, end_date)
    funds_under_managements = funds_under_management[(funds_under_management['dimission_date'].isnull()) |
                                                     (funds_under_management['dimission_date'] >= end_date)]
    secucodes = funds_under_managements['fund_code'].tolist()
    if len(secucodes) == 0:
        max_dimission_date = funds_under_management['dimission_date'].max()
        secucodes = funds_under_management[funds_under_management['dimission_date'] == max_dimission_date]['fund_code'] \
            .tolist()
    innercodes = fi.get_fund_innercodes(secucodes)
    funds_under_management = funds_under_management.merge(innercodes, left_on='fund_code',
                                                          right_on='SecuCode', how='left')
    innercodes = innercodes['InnerCode'].tolist()
    last_innercodes = convert_codes(innercodes)
    last_innercodes = last_innercodes['LastInnerCode'].tolist()
    fund_innercodes = innercodes + last_innercodes
    fund_nature_labels = get_fund_nature_label(fund_innercodes, end_date)
    funds_under_management = funds_under_management.merge(fund_nature_labels, on='InnerCode', how='left')
    fund_types = funds_under_management[~funds_under_management['FundTagName'].isnull()]
    if fund_types.empty:
        return pd.DataFrame()
    tags = fund_types['FundTagName'].unique().tolist()
    periods = list()
    for tag in tags:
        funds_by_tag = fund_types[fund_types['FundTagName'] == tag]
        funds_by_tag['dimission_date'] = funds_by_tag['dimission_date'].fillna(end_date)
        management_periods = combine_overlapping_datetime(funds_by_tag[['accession_date', 'dimission_date']])
        day_count = (management_periods['dimission_date'] - management_periods[
            'accession_date']).sum().days
        period = pd.DataFrame({'tag': [tag], 'day_count': [day_count]})
        periods.append(period)
    periods = pd.concat(periods, ignore_index=True, sort=False)
    periods = periods.sort_values(by='day_count', ascending=False)
    tags = periods['tag'].tolist()
    return tags


if __name__ == '__main__':
    personal_id = 101001757
    period = "three_years"
    freq = "month"
    end_date = "2025-10-24"

    # res=get_funds_number_by_freq_and_types(personal_id, period, freq, end_date)
    # print(res)


    request_id = '111'
    type = '222'
    personal_id = 101001096
    index_code = 'CI900000370'
    personal_id = 101001893
    index_code = '000300'
    # stock_code='601668'
    # secuCode = '001000'
    manager_type=104
    manager_type = 101
    # begin_date = '2019-06-30'
    # end_date = '2023-07-17'
    begin = '2010-01-04'
    end = '2024-11-20'
    interest_code = 'gb_1Y'#'deposit_1Y'
    begin = '2015-01-30'
    end = '2023-09-28'
    frequency = 'daily'
    frequency1 = 'D'
    # inner_code_list='1'
    # frequency='D'
    # industry_standard='sw'
    # dis_type = 'rating'
    # freq = 'month'
    # period = 'one_year'
    # fund_code =133226
    #
    # df = get_manager_information_by_date(request_id, type, personal_id, end_date)
    # df = bond_distribution(101001757, "2025-06-30", "kind", rating_type=0)
    df = stock_style_end_date(personal_id=101017530, end_date='2025-11-18')
    print(df)
    # df = calculate_managed_funds_performance_by_date(request_id, type, personal_id, end_date)
    # print(df)
    # # df = bond_distribution_end_date(personal_id, dis_type, end_date)
    #df = return_and_volatility(personal_id, manager_type, index_code, begin, end)
    #df=return_and_risk_indicators(personal_id, manager_type, index_code, begin, end, frequency,interest_code)
    #logger.info(df)
    # df = return_and_volatility(personal_id, manager_type, index_code, begin, end)
    #df1=return_and_risk_indicators_old(personal_id, manager_type, index_code, begin, end, frequency1)
    #logger.info(df1)
    # # df = get_manager_half_year_report_dates(personal_id, end_date)
    # # df = max_bonds_changes(personal_id, begin_date, end_date)
    #df = manager_index_curve(personal_id, manager_type, index_code, begin, end)
    #logger.info(df)
    # # df = return_and_risk_indicators(personal_id, manager_type, index_code, begin, end, frequency)
    # # df = calculate_managers_term_performance_by_date(request_id, type, secuCode, end_date)
    df = cumulative_return_curve('20611', 'benchmark', "2012-12-07", "2026-02-05")
    logger.info(df)
    # # import time
    # # a = time.time()
    # # df = represent_fund_curve(personal_id, inner_code_list)
    # # b = time.time()
    # # print(b-a)