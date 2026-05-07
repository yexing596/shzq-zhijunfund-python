import pandas as pd
from dateutil.relativedelta import relativedelta
import numpy as np
import datetime as dt
import time
from functools import reduce
from app.utils import *
from app.common.log import logger

from app.repository.QT_TradingDayNew import *
from app.repository.fund_change import get_fund_change
from app.repository.fund_information import *
from app.repository.fund_factor_exposures import *
from app.repository.fund_factor_exposures_range import *
from app.repository.fund_factor_exposure_range import *
from app.repository.fund_factor_percentile_range import *
from app.repository.fund_factor_stock_percentile_range import *
from app.repository.fund_key_factor_exposures import *
from app.repository.fund_key_factor_exposures_range import *
from app.repository.fund_key_factor_exposure_range import *
from app.repository.fund_key_factor_percentile_range import *
from app.repository.fund_factor_percentile import *
from app.repository.fund_key_factor_percentile import *
from app.repository.fund_factor_stock_percentile import *
from app.repository.fund_key_factor_stock_percentile import *
from app.repository.fund_key_factor_stock_percentile_range import *
from app.repository.fund_keystock import get_fund_keystocks_since_one_date, get_fund_keystocks_by_one_date
from app.repository.fund_stockdetail import get_fund_stockdetail_since_one_date, get_fund_stockdetail_by_one_date
from app.repository.fund_hist_type import get_fund_type_by_date, get_all_funds_hist_type, get_all_funds_hist_secucode
from app.repository.stock_factor_exposures import *
from app.repository.stock_factor_exposures_range import get_stock_exposures_range
from app.repository.SHZQ_StockFactorValueS import get_latest_factor_date
from app.repository.mf_return import get_last_nv_date
from app.repository import fund_information as fi
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count


# %%
def get_next_date(dates):
    next_dates = list()

    for date in dates:
        next_date = date + relativedelta(days=1)
        next_dates.append(next_date)

    next_dates = pd.DataFrame({'TradingDay': dates, 'next_date': next_dates})

    return next_dates


def calculate_factor_exposure(tradingday, stock_expo, w, factor_list):
    factor_exposure_per_period = stock_expo.groupby('end_date').apply(lambda x: np.dot(w, x[factor_list]))
    factor_exposure_per_period = pd.DataFrame(factor_exposure_per_period.tolist())
    factor_exposure_per_period.columns = factor_list
    factor_exposure_per_period['end_date'] = tradingday

    return factor_exposure_per_period


def get_fund_factor_exposure(request_id, type, fund_innercode, value_type, end_date):
    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']
    end_date = pd.to_datetime(end_date)
    fund_info = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_info['SecuCode'].iloc[0]
    fund_maincode = fund_info['MainCode'].iloc[0]
    latest_half_year_report_date = get_half_year_report_date_by_date(fund_secucode, end_date)
    start_date = end_date + relativedelta(years=-3)

    if not latest_half_year_report_date.empty:
        fund_type = get_fund_type_by_date(fund_secucode, end_date)
        fund_type = fund_type['third_class_type'].iloc[0]
        latest_half_year_report_date = latest_half_year_report_date['report_date'].iloc[0]
        if value_type == 'value':
            latest_factor_exposure = get_last_fund_factor_exposures(fund_maincode,
                                                                    start_date=latest_half_year_report_date,
                                                                    end_date=end_date)
        else:
            latest_factor_exposure = get_last_fund_factor_percentile(fund_maincode,
                                                                     start_date=latest_half_year_report_date,
                                                                     end_date=end_date)
            latest_factor_stock_percentile = get_last_fund_factor_stock_percentile(fund_maincode,
                                                                                   start_date=latest_half_year_report_date,
                                                                                   end_date=end_date)
        if latest_factor_exposure.empty:
            return pd.DataFrame()
        latest_factor_exposure['type'] = 'fund'
        end_date = latest_factor_exposure['end_date'].iloc[0]
        latest_factor_exposure = latest_factor_exposure[['type'] + style_list]
        if value_type == 'value':
            hist_factor_exposures = get_historical_fund_factor_exposures(fund_maincode, start_date, end_date)
        else:
            hist_factor_exposures = get_historical_fund_factor_percentile(fund_maincode, start_date, end_date)
            hist_stock_percentile = get_historical_fund_factor_stock_percentile(fund_maincode, start_date, end_date)
            fund_hist_stock_high = pd.DataFrame(hist_stock_percentile[style_list].max()).T
            fund_hist_stock_high['type'] = 'fund_stock_high'
            fund_hist_stock_low = pd.DataFrame(hist_stock_percentile[style_list].min()).T
            fund_hist_stock_low['type'] = 'fund_stock_low'
            latest_factor_stock_percentile['type'] = 'fund_stock'
        fund_hist_high = pd.DataFrame(hist_factor_exposures[style_list].max()).T
        fund_hist_high['type'] = 'fund_high'
        fund_hist_low = pd.DataFrame(hist_factor_exposures[style_list].min()).T
        fund_hist_low['type'] = 'fund_low'
        if value_type == 'value':
            fund_exposure_range = get_factor_exposure_range(end_date, fund_type)
            all_hist_high = fund_exposure_range[fund_exposure_range['value_type'] == 'max'][style_list]
            all_hist_high['type'] = 'max'
            all_hist_low = fund_exposure_range[fund_exposure_range['value_type'] == 'min'][style_list]
            all_hist_low['type'] = 'min'
            all_hist_mean = fund_exposure_range[fund_exposure_range['value_type'] == 'mean'][style_list]
            all_hist_mean['type'] = 'average'
        else:
            all_hist_high = pd.DataFrame(columns=style_list)
            all_hist_high.loc[0] = 1
            all_hist_high['type'] = 'max'
            all_hist_low = pd.DataFrame(columns=style_list)
            all_hist_low.loc[0] = 0
            all_hist_low['type'] = 'min'
            all_hist_mean = get_factor_mean_percentile(end_date, fund_type)
            all_hist_mean = all_hist_mean[style_list]
            # all_hist_mean.loc[0] = 0.5
            all_hist_mean['type'] = 'average'
        if value_type == 'value':
            stock_exposure_range = get_stock_exposures_range(end_date)
            stock_hist_high = stock_exposure_range[stock_exposure_range['value_type'] == 'max'][style_list]
            stock_hist_high['type'] = 'stock_max'
            stock_hist_low = stock_exposure_range[stock_exposure_range['value_type'] == 'min'][style_list]
            stock_hist_low['type'] = 'stock_min'
            stock_mean = stock_exposure_range[stock_exposure_range['value_type'] == 'mean'][style_list]
            stock_mean['type'] = 'stock_average'
        else:
            stock_hist_high = pd.DataFrame(columns=style_list)
            stock_hist_high.loc[0] = 1
            stock_hist_high['type'] = 'stock_max'
            stock_hist_low = pd.DataFrame(columns=style_list)
            stock_hist_low.loc[0] = 0
            stock_hist_low['type'] = 'stock_min'
            stock_mean = get_factor_mean_stock_percentile(end_date, fund_type)
            stock_mean = stock_mean[style_list]
            # stock_mean = pd.DataFrame(columns=style_list)
            # stock_mean.loc[0] = 0.5
            stock_mean['type'] = 'stock_average'
        # fund_factor_exposures_by_type = get_fund_factor_exposures_by_type(fund_type, end_date)
        #
        # avg_factor_exposures_by_type = pd.DataFrame(fund_factor_exposures_by_type[style_list].mean()).T
        # avg_factor_exposures_by_type['type'] = 'average'
        # rankings = list()
        # for style in style_list:
        #     fund_index = fund_factor_exposures_by_type[fund_factor_exposures_by_type['maincode']==fund_maincode].index
        #     rank_num = fund_factor_exposures_by_type[style].rank(method='min', ascending=False).iloc[fund_index].values[0]
        #     style_ranking = 1 - rank_num/len(fund_factor_exposures_by_type)
        #     rankings.append(style_ranking)
        # ranking = pd.DataFrame(columns=style_list)
        # ranking.loc[0] = rankings
        # ranking['type'] = 'ranking'
        # stock_factor_exposures = get_stock_factor_exposures_by_date(end_date)
        # current_fund_exposure = latest_factor_exposure.copy()
        # current_fund_exposure['stock_code'] = 'fund'
        # stock_factor_exposures = current_fund_exposure[['stock_code'] + style_list].append(stock_factor_exposures)
        # stock_rankings = list()
        # for style in style_list:
        #     fund_index = stock_factor_exposures[stock_factor_exposures['stock_code'] == 'fund'].index
        #     rank_num = stock_factor_exposures[style].rank(method='min', ascending=False).iloc[fund_index].values[
        #         0]
        #     stock_style_ranking = 1 - rank_num / len(stock_factor_exposures)
        #     stock_rankings.append(stock_style_ranking)
        # stock_ranking = pd.DataFrame(columns=style_list)
        # stock_ranking.loc[0] = stock_rankings
        # stock_ranking['type'] = 'stock_ranking'
        if value_type == 'value':
            dfs = [latest_factor_exposure, fund_hist_high, fund_hist_low,
                   all_hist_high, all_hist_low, all_hist_mean,
                   stock_hist_high, stock_hist_low, stock_mean]
        else:
            dfs = [latest_factor_exposure, fund_hist_high, fund_hist_low,
                   latest_factor_stock_percentile, fund_hist_stock_high, fund_hist_stock_low,
                   all_hist_high, all_hist_low, all_hist_mean,
                   stock_hist_high, stock_hist_low, stock_mean]

        fund_factor_exposure = pd.concat(dfs, ignore_index=True, sort=False)
        fund_factor_exposure.columns = ['type'] + \
                                       ['贝塔', '动量', '规模', '盈利', '波动', '成长', '价值', '杠杆', '流动性', '中盘']
    else:
        fund_factor_exposure = pd.DataFrame()

    return fund_factor_exposure


# def fill_missing_factor_exposure(codes, date, factor_exposures):
#
#     code_diff = np.setdiff1d(codes, factor_exposures.SecuCode.tolist())
#     if len(code_diff) > 0:
#         factor_exposure_diff = pd.DataFrame({'SecuCode': code_diff,
#                                              'TradingDay': np.repeat(date, len(code_diff))})
#         factor_exposures = factor_exposures.append(factor_exposure_diff)
#         factor_exposures = factor_exposures.fillna(0)
#         factor_exposures = factor_exposures.sort_values('SecuCode')
#         factor_exposures = factor_exposures.reset_index(level=0, drop=True)
#
#     return factor_exposures


# def calculate_fund_factor_exposure_by_date(date):
#
#     fund_types = ['股票型', '混合型', '债券型', '指数型', 'ETF联接', '分级基金']
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                   'residual_vol', 'growth', 'book_to_price', 'leverage',
#                   'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 28)]
#     factor_list = ['country'] + style_list + factor_ind
#     factor_exposures_by_date = get_factor_exposure_without_ffill(date, factor_list)
#     stock_residuals_by_date = get_stock_residual_by_date(date)
#
#     for fund_type in fund_types:
#         funds = get_funds_by_fund_type(fund_type)
#         fund_exposure_by_type = list()
#         for i in np.arange(len(funds)):
#             fund = funds.iloc[[i]]
#             fund_innercode = fund['InnerCode'].iloc[0]
#             fund_secucode = fund['SecuCode'].iloc[0]
#             logger.info(fund_secucode)
#             latest_half_year_report_date = get_half_year_report_date_by_date(fund_innercode, date)
#             if not latest_half_year_report_date.empty:
#                 latest_half_year_report_date = latest_half_year_report_date['EndDate'].iloc[0]
#                 stock_portfolio = get_stock_portfolio_details_by_date(fund_innercode, latest_half_year_report_date)
#                 if len(stock_portfolio) > 0:
#                     innercodes_all = stock_portfolio.InnerCode.unique().tolist()
#                     secucodes = get_secucodes(innercodes_all)
#                     stock_portfolio = pd.merge(stock_portfolio, secucodes, on='InnerCode', how='left')
#                     codes = secucodes['SecuCode'].tolist()
#                     factor_exposures = factor_exposures_by_date[factor_exposures_by_date['SecuCode'].isin(codes)]
#                     factor_exposures = fill_missing_factor_exposure(codes, date, factor_exposures)
#                     factor_exposures = factor_exposures[['SecuCode'] + factor_list]
#                 #    factor_exposures['TradingDay'] = pd.to_datetime(factor_exposures['TradingDay'])
#                     stock_residuals = stock_residuals_by_date[stock_residuals_by_date['SecuCode'].isin(codes)]
#                     stock_residuals = fill_missing_stock_residuals(codes, date, stock_residuals)
#                 #    stock_residuals['TradingDay'] = pd.to_datetime(stock_residuals['TradingDay'])
#                     stock_portfolio = pd.merge(stock_portfolio, stock_residuals[['SecuCode', 'residual']],
#                                                on='SecuCode', how='left')
#                     stock_portfolio = pd.merge(stock_portfolio, factor_exposures, on='SecuCode', how='left')
#
#                     stock_portfolio = stock_portfolio.dropna()
#                     if len(stock_portfolio) > 0:
#                         for column in factor_list + ['residual']:
#                             stock_portfolio[column] = stock_portfolio[column] * stock_portfolio['Weight']
#                         fund_exposures_and_residual = stock_portfolio[factor_list + ['residual']].sum().reset_index()
#
#                         fund_exposures_and_residual['InnerCode'] = fund_innercode
#                         fund_exposures_and_residual['SecuCode'] = fund_secucode
#                     fund_exposure_by_type.append(fund_exposures_and_residual)
#         fund_exposure_by_type = pd.concat(fund_exposure_by_type, ignore_index=True, sort=False)
#         fund_exposure_by_type['TradingDay'] = date
#         fund_exposure_by_type['first_class_type'] = fund_type
#         fund_exposure_by_type = fund_exposure_by_type[['InnerCode', 'SecuCode', 'first_class_type']
#                                                       + factor_list + ['residual']]
#        DbHandleUtil.save('client_holding', fund_exposure_by_type, 'zhijunfund')
#    calculate_max_and_min_factor_exposures(factor_list, date, period=3)


def calculate_max_and_min_factor_exposures(factor_list, date):
    date = pd.to_datetime(date)
    start_date = date + relativedelta(years=-3)
    max_factor = get_max_fund_factor_exposure(start_date, date)
    min_factor = get_min_fund_factor_exposure(start_date, date)
    mean_factor = get_mean_fund_factor_exposure_by_date(date)
    max_factor['value_type'] = 'max'
    min_factor['value_type'] = 'min'
    mean_factor['value_type'] = 'mean'
    factor_value = max_factor.append(min_factor)
    factor_value = factor_value.append(mean_factor)
    factor_value['end_date'] = date
    factor_value = factor_value[['end_date', 'third_class_type', 'value_type'] + factor_list]
    factor_value = factor_value.dropna(subset=['value_type', 'third_class_type'])
    DbHandleUtil.save('fund_factor_exposure_range', factor_value, 'zhijunfund')

    return factor_value


def get_half_year_report_dates():
    query = """
    select distinct EndDate
    from MF_IncomeStatementNew
    where EndDate >= '2015-12-31'
    """

    report_dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    report_dates['temp'] = report_dates['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = report_dates[report_dates['temp'].isin(['06-30', '12-31'])]
    dates = dates.sort_values(by='EndDate')

    return dates


def get_half_year_report_dates_by_codes(date):
    query = """
    select fi.secucode, max(mi.EndDate) report_date
    from MF_IncomeStatementNew mi
    join zhijunfund.fund_information fi
    on mi.TransCode = fi.innercode
    where mi.EndDate >= '{date}'
    and date_format(mi.EndDate, '%c-%e') in ('6-30', '12-31') 
    and mi.Mark = 1
    group by fi.secucode
    """.format(date=date)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def get_half_year_report_date_by_date(fund_secucode, date):
    query = """
    select fi.secucode, mi.EndDate as report_date
    from MF_IncomeStatementNew mi 
    join zhijunfund.fund_information fi
    on mi.TransCode = fi.innercode
    where fi.secucode = (select main_secucode from zhijunfund.fund_information where SecuCode = '{secucode}')
    and mi.EndDate <= '{date}'
    and date_format(mi.EndDate, '%c-%e') in ('6-30', '12-31') 
    order by report_date desc 
    limit 1
    """.format(secucode=fund_secucode, date=date)
    half_year_report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return half_year_report_date


def calculate_fund_historical_factor_exposures(request_id, type):
    dates = get_half_year_report_dates()
    dates = dates[(dates['EndDate'] >= '2023-10-01') & (dates['EndDate'] <= '2023-10-19')]
    start_dates = sorted(dates['EndDate'].tolist())
    end_dates = start_dates[1:]
    end_dates = [end_date + relativedelta(days=-1) for end_date in end_dates]
    start_dates = start_dates[:-1]
    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']
    factor_ind = ['ind_' + str(x) for x in range(0, 31)]
    factor_list = style_list + factor_ind

    periods_length = len(start_dates)
    listed_funds = get_all_hist_funds()
    main_funds = listed_funds[listed_funds['secucode'] == listed_funds['main_secucode']].reset_index(level=0, drop=True)
    main_secucodes = main_funds['secucode'].unique().tolist()
    fund_types_all = get_all_funds_hist_type()
    fund_types_all = fund_types_all.sort_values(by='start_date')
    for i in np.arange(periods_length):
        a = time.time()
        start_date = pd.to_datetime(start_dates[i])
        logger.info('start period: %s' % (start_date))
        end_date = pd.to_datetime(end_dates[i])
        tradingdays = get_trading_days(start=start_date, end=end_date)
        dates = tradingdays['TradingDay'].tolist()
        factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
        fund_stockdetails = get_fund_stockdetail_by_one_date(start_date)
        fund_stockdetails = fund_stockdetails[fund_stockdetails['secucode'].isin(main_secucodes)]
        secucodes = fund_stockdetails['secucode'].unique().tolist()
        listed_funds_by_date = main_funds[main_funds['secucode'].isin(secucodes)]
        df_all = list()
        for j in np.arange(len(listed_funds_by_date)):
            logger.info(j)
            # fund_innercode = listed_funds_by_date['innercode'].iloc[j]
            fund_secucode = listed_funds_by_date['secucode'].iloc[j]
            fund_maincode = listed_funds_by_date['maincode'].iloc[j]
            fund_types = fund_types_all[fund_types_all['secucode'] == fund_secucode]
            fund_types = fund_types.sort_values(by='start_date')
            # last_factor_exposure = get_last_fund_factor_exposures(fund_maincode, start_date, end_date)
            # if not last_factor_exposure.empty:
            #     continue
            stock_portfolio = fund_stockdetails[fund_stockdetails['secucode'] == fund_secucode]
            if not stock_portfolio.empty:
                stock_portfolio = stock_portfolio.sort_values(by='stock_code')
                codes = stock_portfolio['stock_code'].tolist()
                w = np.array(stock_portfolio['ratio_nv'] / (stock_portfolio['ratio_nv'].sum() + 1e-323))
                factor_exposures = factor_exposures_all[(factor_exposures_all['stock_code'].isin(codes))]
                dates_list = pd.DataFrame(
                    {'end_date': np.repeat(dates, len(codes)), 'stock_code': codes * len(dates)})

                factor_exposures = pd.merge(dates_list, factor_exposures,
                                            on=['stock_code', 'end_date'], how='left')
                factor_exposures = factor_exposures.fillna(0)
                factor_exposures = factor_exposures.sort_values(by=['end_date', 'stock_code'])
                fund_factor_exposures = calculate_factor_exposure(dates, factor_exposures, w,
                                                                  factor_list)

                fund_factor_exposures[factor_list] = fund_factor_exposures[factor_list].astype('float')
                fund_factor_exposures = fund_factor_exposures.sort_values(by='end_date')
                fund_factor_exposures = fund_factor_exposures.dropna()

                # fund_factor_exposures['InnerCode'] = fund_innercode
                fund_factor_exposures['maincode'] = fund_maincode
                fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
                                                      fund_types[['start_date', 'third_class_type']],
                                                      left_on='end_date',
                                                      right_on='start_date', direction='backward')
                fund_factor_exposures = fund_factor_exposures[['maincode',
                                                               'third_class_type', 'end_date'] + factor_list]
                # logger.info(fund_factor_exposures)
                DbHandleUtil.save('fund_factor_exposures', fund_factor_exposures, 'zhijunfund')
                df_all.append(fund_factor_exposures)
        df_all = pd.concat(df_all, ignore_index=True, sort=False)
        rankings = calculate_fund_factor_exposures_ranking(df_all, factor_list)
        DbHandleUtil.save('fund_factor_percentile', rankings, 'zhijunfund')
        mean_rankings = calculate_fund_mean_factor_exposures_ranking(df_all, factor_list)
        mean_rankings['end_date'] = mean_rankings['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        end_date_list_2 = str(tuple(mean_rankings['end_date'].unique().tolist())).replace(',)', ')')
        DbHandleUtil.save('fund_factor_percentile_range', mean_rankings, 'zhijunfund',
                          ext_sql="""delete from fund_factor_percentile_range 
                                     where end_date in {}""".format(end_date_list_2))
        percentiles = calculate_fund_factor_exposures_stock_ranking(df_all, style_list)
        DbHandleUtil.save('fund_factor_stock_percentile', percentiles, 'zhijunfund')
        mean_percentiles = calculate_fund_mean_factor_exposures_stock_ranking(df_all, style_list)
        mean_percentiles['end_date'] = mean_percentiles['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        end_date_list_4 = str(tuple(mean_percentiles['end_date'].unique().tolist())).replace(',)', ')')
        DbHandleUtil.save('fund_factor_stock_percentile_range', mean_percentiles, 'zhijunfund',
                          ext_sql="""delete from fund_factor_stock_percentile_range 
                                     where end_date in {}""".format(end_date_list_4))
        b = time.time()


# def calculate_fund_historical_factor_exposures(request_id, type):
#     dates = get_half_year_report_dates()
#     start_dates = sorted(dates['EndDate'].tolist())
#     end_dates = start_dates[1:]
#     end_dates = [end_date + relativedelta(days=-1) for end_date in end_dates]
#     start_dates = start_dates[:-1]
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                   'residual_vol', 'growth', 'book_to_price', 'leverage',
#                   'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 31)]
#     factor_list = style_list + factor_ind
#
#     periods_length = len(start_dates)
#     listed_funds = get_all_hist_funds()
#     fund_types = get_all_funds_hist_type()
#     fund_types = fund_types.sort_values(by='start_date')
#     for i in np.arange(periods_length):
#         a = time.time()
#         start_date = pd.to_datetime(start_dates[i])
#         logger.info('start period: %s' % (start_date))
#         end_date = pd.to_datetime(end_dates[i])
#         tradingdays = get_trading_days(start=start_date, end=end_date)
#         dates = tradingdays['TradingDay'].tolist()
#         factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
#         fund_stockdetails = get_fund_stockdetail_by_one_date(start_date)
#
#         fund_stockdetails_all = pd.DataFrame(pd.np.tile(fund_stockdetails, (len(dates), 1)))
#         fund_stockdetails_all.columns = ['secucode', 'report_date', 'SecuCode', 'ratio_nv']
#         fund_stockdetails_all['TradingDay'] = np.repeat(dates, len(fund_stockdetails))
#         fund_stockdetails_all = fund_stockdetails_all[fund_stockdetails_all['TradingDay'] > start_date]
#         factor_exposures_all = fund_stockdetails_all.merge(factor_exposures_all, on=['TradingDay', 'SecuCode'], how='left')
#         factor_exposures_all[factor_list] = factor_exposures_all[factor_list].fillna(0)
#         fund_factor_exposures = factor_exposures_all.groupby(['secucode', 'TradingDay']). \
#             apply(lambda x: pd.DataFrame(np.dot(x['ratio_nv'], x[factor_list])).T)
#         fund_factor_exposures.columns = factor_list
#         fund_factor_exposures = fund_factor_exposures.reset_index()
#         fund_factor_exposures = fund_factor_exposures.sort_values(by='TradingDay')
#         fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
#                                               fund_types[['secucode', 'start_date', 'third_class_type']], by='secucode',
#                                               left_on='TradingDay',
#                                               right_on='start_date', direction='backward')
#         fund_factor_exposures = fund_factor_exposures.merge(listed_funds[['secucode', 'innercode']],
#                                                             on='secucode', how='left')
#         fund_factor_exposures = fund_factor_exposures.dropna(subset=['secucode', 'innercode'])
#         fund_factor_exposures = fund_factor_exposures.sort_values(by=['TradingDay', 'secucode'])
#         fund_factor_exposures = fund_factor_exposures.rename(columns={'secucode': 'SecuCode', 'innercode': 'InnerCode'})
#         fund_factor_exposures = fund_factor_exposures[['InnerCode', 'SecuCode',
#                                                        'third_class_type', 'TradingDay'] + factor_list]
#
#         DbHandleUtil.save('fund_factor_exposures', fund_factor_exposures, 'zhijunfund')
#         b = time.time()


def update_fund_factor_exposures(request_id, type):
    latest_factor_date = get_latest_factor_date()

    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']
    factor_ind = ['ind_' + str(x) for x in range(0, 31)]
    factor_list = style_list + factor_ind

    listed_funds = get_all_hist_funds()
    fund_types_all = get_all_funds_hist_type()
    a = time.time()
    start_date = latest_factor_date + relativedelta(months=-9) + pd.offsets.QuarterEnd(1)
    logger.info('start period: %s' % (start_date))
    end_date = latest_factor_date
    tradingdays_all = get_trading_days(start=start_date, end=latest_factor_date)
    factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
    fund_stockdetails = get_fund_stockdetail_since_one_date(start_date)
    fund_dates = get_half_year_report_dates_by_codes(start_date)
    test = fund_stockdetails.groupby('secucode')['report_date'].max().reset_index()
    test = test.rename(columns={'report_date': 'max_date'})
    test = test.merge(fund_dates, on='secucode', how='left')
    delete_codes = test[test['max_date'] != test['report_date']]['secucode'].tolist()
    fund_stockdetails = fund_stockdetails.merge(fund_dates, on=['secucode', 'report_date'], how='inner')
    listed_funds = listed_funds[listed_funds['secucode'].isin(
        fund_stockdetails['secucode'].unique().tolist() + delete_codes)]
    listed_funds = listed_funds[listed_funds['secucode'] == listed_funds['main_secucode']]
    listed_funds = listed_funds.reset_index(level=0, drop=True)
    df_all = list()
    for j in np.arange(len(listed_funds)):
        logger.info(j)
        # fund_innercode = listed_funds['innercode'].iloc[j]
        fund_secucode = listed_funds['secucode'].iloc[j]
        fund_maincode = listed_funds['maincode'].iloc[j]
        allocation_date = fund_dates[fund_dates['secucode'] == fund_secucode]
        if allocation_date.empty:
            continue
        allocation_date = allocation_date['report_date'].iloc[0]
        if fund_secucode in delete_codes:
            conn = DbUtil.get_conn('zhijunfund')
            conn.autocommit(False)
            cursor = conn.cursor()
            try:
                cursor.execute("""
                delete from fund_factor_exposures
                where maincode = '%s' 
                and end_date >= '%s'
                """ % (fund_maincode, allocation_date))
                conn.commit()
            except Exception as e:
                conn.rollback()
                return 0
            finally:
                cursor.close()
        fund_types = fund_types_all[fund_types_all['secucode'] == fund_secucode]
        fund_types = fund_types.sort_values(by='start_date')
        latest_half_year_report_date = fund_dates[fund_dates['secucode'] == fund_secucode]
        if latest_half_year_report_date.empty:
            continue
        last_nv_date = get_last_nv_date(fund_secucode)
        last_nv_date = last_nv_date['end_date'].iloc[0]
        last_date = min(end_date, last_nv_date)
        latest_half_year_report_date = latest_half_year_report_date['report_date'].iloc[0]
        tradingdays = tradingdays_all[(tradingdays_all['TradingDay'] >= latest_half_year_report_date) &
                                      (tradingdays_all['TradingDay'] <= last_date)]
        if tradingdays.empty:
            continue
        dates = tradingdays['TradingDay'].tolist()

        stock_portfolio = fund_stockdetails[fund_stockdetails['secucode'] == fund_secucode]

        if not stock_portfolio.empty:
            stock_portfolio = stock_portfolio.sort_values(by='stock_code')
            codes = stock_portfolio['stock_code'].tolist()
            w = np.array(stock_portfolio['ratio_nv'] / (stock_portfolio['ratio_nv'].sum() + 1e-323))
            factor_exposures = factor_exposures_all[(factor_exposures_all['stock_code'].isin(codes)) &
                                                    (factor_exposures_all['end_date'].isin(dates))]
            dates_list = pd.DataFrame(
                {'end_date': np.repeat(dates, len(codes)), 'stock_code': codes * len(dates)})

            factor_exposures = pd.merge(dates_list, factor_exposures,
                                        on=['stock_code', 'end_date'], how='left')
            factor_exposures = factor_exposures.fillna(0)
            factor_exposures = factor_exposures.sort_values(by=['end_date', 'stock_code'])
            fund_factor_exposures = calculate_factor_exposure(dates, factor_exposures, w,
                                                              factor_list)

            fund_factor_exposures[factor_list] = fund_factor_exposures[factor_list].astype('float')
            fund_factor_exposures = fund_factor_exposures.sort_values(by='end_date')
            fund_factor_exposures = fund_factor_exposures.dropna()

            # fund_factor_exposures['InnerCode'] = fund_innercode
            fund_factor_exposures['maincode'] = fund_maincode
            fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
                                                  fund_types[['start_date', 'third_class_type']],
                                                  left_on='end_date',
                                                  right_on='start_date', direction='backward')
            fund_factor_exposures = fund_factor_exposures[['maincode', 'third_class_type', 'end_date'] + factor_list]
            logger.info('length of exposures: %s' % (len(fund_factor_exposures)))
            DbHandleUtil.save('fund_factor_exposures', fund_factor_exposures, 'zhijunfund')
            df_all.append(fund_factor_exposures)
    df_all = pd.concat(df_all, ignore_index=True, sort=False)
    rankings = calculate_fund_factor_exposures_ranking(df_all, factor_list)
    DbHandleUtil.save('fund_factor_percentile', rankings, 'zhijunfund')
    mean_rankings = calculate_fund_mean_factor_exposures_ranking(df_all, factor_list)
    DbHandleUtil.save('fund_factor_percentile_range', mean_rankings, 'zhijunfund')
    percentiles = calculate_fund_factor_exposures_stock_ranking(df_all, style_list)
    DbHandleUtil.save('fund_factor_stock_percentile', percentiles, 'zhijunfund')
    mean_percentiles = calculate_fund_mean_factor_exposures_stock_ranking(df_all, style_list)
    DbHandleUtil.save('fund_factor_stock_percentile_range', mean_percentiles, 'zhijunfund')
    calculate_max_and_min_factor_exposures(factor_list, date=latest_factor_date)


def calculate_max_and_min_key_factor_exposures(factor_list, date):
    date = pd.to_datetime(date)
    start_date = date + relativedelta(years=-3)
    max_factor = get_max_fund_key_factor_exposure(start_date, date)
    min_factor = get_min_fund_key_factor_exposure(start_date, date)
    mean_factor = get_mean_fund_key_factor_exposure_by_date(date)
    max_factor['value_type'] = 'max'
    min_factor['value_type'] = 'min'
    mean_factor['value_type'] = 'mean'
    factor_value = max_factor.append(min_factor)
    factor_value = factor_value.append(mean_factor)
    factor_value['end_date'] = date
    factor_value = factor_value[['end_date', 'third_class_type', 'value_type'] + factor_list]
    factor_value = factor_value.dropna(subset=['value_type', 'third_class_type'])

    max_stock_factor = get_max_stock_factor_exposures(start_date, date)
    min_stock_factor = get_min_stock_factor_exposures(start_date, date)
    mean_stock_factor = get_mean_stock_factor_exposures_by_date(date)
    max_stock_factor['value_type'] = 'max'
    min_stock_factor['value_type'] = 'min'
    mean_stock_factor['value_type'] = 'mean'
    stock_factor_value = max_stock_factor.append(min_stock_factor)
    stock_factor_value = stock_factor_value.append(mean_stock_factor)
    stock_factor_value['end_date'] = date
    stock_factor_value = stock_factor_value[['end_date', 'value_type'] + factor_list]
    DbHandleUtil.save('fund_key_factor_exposure_range', factor_value, 'zhijunfund')
    DbHandleUtil.save('stock_factor_exposures_range', stock_factor_value, 'zhijunfund')

    return factor_value


def get_quarterly_report_dates():
    query = """
    select distinct report_date
    from fund_assetallocation
    where report_date >= '2015-12-31'
    """
    report_dates = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    report_dates['temp'] = report_dates['report_date'].apply(lambda x: x.strftime('%m-%d'))
    dates = report_dates[report_dates['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates.sort_values(by='report_date')

    return dates


def get_quarterly_report_dates_by_codes(date):
    query = """
    select secucode, max(report_date) report_date
    from fund_assetallocation
    where report_date >= '%s'
    group by secucode
    """ % (date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_quarterly_report_date_by_date(fund_secucode, end_date):
    query = """
        select secucode, report_date
        from fund_assetallocation
        where secucode = '%s'
        and report_date <= '%s'
        order by report_date desc
        limit 1
        """ % (fund_secucode, end_date)

    quarterly_report_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    quarterly_report_date['temp'] = quarterly_report_date['report_date'].apply(lambda x: x.strftime('%m-%d'))
    dates = quarterly_report_date[quarterly_report_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates[['secucode', 'report_date']]
    return dates


# def calculate_fund_historical_key_factor_exposures(request_id, type):
#     dates = get_quarterly_report_dates()
#     start_dates = sorted(dates['ReportDate'].tolist())
#
#     end_dates = start_dates[1:] + [pd.to_datetime(dt.date.today())]
#     end_dates = [end_date + relativedelta(days=-1) for end_date in end_dates]
# #    end_dates = end_dates[-1:]
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                   'residual_vol', 'growth', 'book_to_price', 'leverage',
#                   'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 31)]
#     factor_list = style_list + factor_ind
#
#     periods_length = len(start_dates)
#     listed_funds = get_all_hist_funds()
#
#     for i in np.arange(periods_length):
#         a = time.time()
#         start_date = pd.to_datetime(start_dates[i])
#         logger.info('start period: %s' % (start_date))
#         end_date = pd.to_datetime(end_dates[i])
#         tradingdays = get_trading_days(start=start_date, end=end_date)
#         dates = tradingdays['TradingDay'].tolist()
#         factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
#         fund_keystocks = get_fund_keystocks_by_one_date(start_date)
#
#         for j in np.arange(len(listed_funds)):
#             logger.info(j)
#             fund_innercode = listed_funds['innercode'].iloc[j]
#             fund_secucode = listed_funds['secucode'].iloc[j]
#             fund_types = get_all_funds_hist_secucode(fund_secucode)
#             last_factor_exposure = get_last_fund_key_factor_exposures(fund_secucode, start_date, end_date)
#             if not last_factor_exposure.empty:
#                 continue
#             stock_portfolio = fund_keystocks[fund_keystocks['secucode'] == fund_secucode]
#
#             if not stock_portfolio.empty:
#
#                 stock_portfolio = stock_portfolio.sort_values(by='stock_code')
#                 codes = stock_portfolio['stock_code'].tolist()
#                 w = stock_portfolio['ratio_nv'].tolist()
#                 factor_exposures = factor_exposures_all[(factor_exposures_all['SecuCode'].isin(codes))]
#                 dates_list = pd.DataFrame(
#                     {'TradingDay': np.repeat(dates, len(codes)), 'SecuCode': codes * len(dates)})
#
#                 factor_exposures = pd.merge(dates_list, factor_exposures,
#                                                 on=['SecuCode', 'TradingDay'], how='left')
#                 factor_exposures = factor_exposures.fillna(0)
#                 factor_exposures = factor_exposures.sort_values(by=['TradingDay', 'SecuCode'])
#                 fund_factor_exposures = calculate_factor_exposure(dates, factor_exposures, w,
#                                                                           factor_list)
#
#                 fund_factor_exposures[factor_list] = fund_factor_exposures[factor_list].astype('float')
#                 fund_factor_exposures = fund_factor_exposures.sort_values(by='TradingDay')
#                 fund_factor_exposures = fund_factor_exposures.dropna()
#
#                 fund_factor_exposures['InnerCode'] = fund_innercode
#                 fund_factor_exposures['SecuCode'] = fund_secucode
#                 fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
#                         fund_types[['start_date', 'third_class_type']], left_on='TradingDay',
#                         right_on='start_date', direction='backward')
#                 fund_factor_exposures = fund_factor_exposures[['InnerCode', 'SecuCode',
#                                      'third_class_type', 'TradingDay'] + factor_list]
#
#                 DbHandleUtil.save('fund_key_factor_exposures', fund_factor_exposures, 'zhijunfund')
#         b = time.time()


def calculate_fund_historical_key_factor_exposures(request_id, type):
    dates = get_quarterly_report_dates()
    dates = dates[(dates['report_date'] >= '2023-10-01') & (dates['report_date'] <= '2023-10-19')]
    start_dates = sorted(dates['report_date'].tolist())

    end_dates = start_dates[1:] + [pd.to_datetime(dt.date.today())]
    end_dates = [end_date + relativedelta(days=-1) for end_date in end_dates]
    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']
    factor_ind = ['ind_' + str(x) for x in range(0, 31)]
    factor_list = style_list + factor_ind

    periods_length = len(start_dates)
    listed_funds = get_all_hist_funds()
    main_funds = listed_funds[listed_funds['secucode'] == listed_funds['main_secucode']]
    main_secucodes = main_funds['secucode'].unique().tolist()
    fund_types = get_all_funds_hist_type()
    fund_types = fund_types.sort_values(by='start_date')
    for i in np.arange(periods_length):
        a = time.time()
        start_date = pd.to_datetime(start_dates[i])
        logger.info('start period: %s' % (start_date))
        end_date = pd.to_datetime(end_dates[i])
        tradingdays = get_trading_days(start=start_date, end=end_date)
        dates = tradingdays['TradingDay'].tolist()
        factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
        if factor_exposures_all.empty:
            continue
        factor_dates = pd.to_datetime(factor_exposures_all['end_date'].unique().tolist())
        dates = list(set(dates) & set(factor_dates))
        fund_keystocks = get_fund_keystocks_by_one_date(start_date)
        fund_keystocks = fund_keystocks[fund_keystocks['secucode'].isin(main_secucodes)]
        fund_keystocks_all = pd.DataFrame(pd.np.tile(fund_keystocks, (len(dates), 1)))
        fund_keystocks_all.columns = ['secucode', 'report_date', 'stock_code', 'ratio_nv']
        fund_keystocks_all['end_date'] = np.repeat(dates, len(fund_keystocks))
        logger.info(fund_keystocks_all)
        if fund_keystocks_all.empty:
            continue
        fund_keystocks_all = fund_keystocks_all[fund_keystocks_all['end_date'] >= start_date]
        factor_exposures_all = fund_keystocks_all.merge(factor_exposures_all, on=['end_date', 'stock_code'], how='left')
        factor_exposures_all[factor_list] = factor_exposures_all[factor_list].fillna(0)
        fund_factor_exposures = factor_exposures_all.groupby(['secucode', 'end_date']). \
            apply(lambda x: pd.DataFrame(np.dot(x['ratio_nv'] / (x['ratio_nv'].sum() + 1e-323), x[factor_list])).T)
        fund_factor_exposures.columns = factor_list
        fund_factor_exposures = fund_factor_exposures.reset_index()
        fund_factor_exposures = fund_factor_exposures.sort_values(by='end_date')
        fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
                                              fund_types[['secucode', 'start_date', 'third_class_type']], by='secucode',
                                              left_on='end_date',
                                              right_on='start_date', direction='backward')
        fund_factor_exposures = fund_factor_exposures.merge(listed_funds[['secucode', 'maincode']],
                                                            on='secucode', how='left')
        fund_factor_exposures = fund_factor_exposures.dropna(subset=['maincode'])
        fund_factor_exposures = fund_factor_exposures.sort_values(by=['end_date', 'maincode'])
        # fund_factor_exposures = fund_factor_exposures.rename(columns={'secucode': 'SecuCode', 'innercode': 'InnerCode'})
        fund_factor_exposures = fund_factor_exposures[['maincode',
                                                       'third_class_type', 'end_date'] + factor_list]

        DbHandleUtil.save('fund_key_factor_exposures', fund_factor_exposures, 'zhijunfund')
        rankings = calculate_fund_factor_exposures_ranking(fund_factor_exposures, factor_list)

        DbHandleUtil.save('fund_key_factor_percentile', rankings, 'zhijunfund')
        mean_rankings = calculate_fund_mean_factor_exposures_ranking(fund_factor_exposures, factor_list)
        mean_rankings['end_date'] = mean_rankings['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        end_date_list_3 = str(tuple(mean_rankings['end_date'].unique().tolist())).replace(',)', ')')
        DbHandleUtil.save('fund_key_factor_percentile_range', mean_rankings, 'zhijunfund',
                          ext_sql="""delete from fund_key_factor_percentile_range
                                     where end_date in {}""".format(end_date_list_3))
        percentiles = calculate_fund_factor_exposures_stock_ranking(fund_factor_exposures, style_list)

        DbHandleUtil.save('fund_key_factor_stock_percentile', percentiles, 'zhijunfund')
        mean_percentiles = calculate_fund_mean_factor_exposures_stock_ranking(fund_factor_exposures, style_list)
        mean_percentiles['end_date'] = mean_percentiles['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        end_date_list_5 = str(tuple(mean_percentiles['end_date'].unique().tolist())).replace(',)', ')')
        DbHandleUtil.save('fund_key_factor_stock_percentile_range', mean_percentiles, 'zhijunfund',
                          ext_sql="""delete from fund_key_factor_stock_percentile_range 
                                     where end_date in {}""".format(end_date_list_5))
        b = time.time()


def calculate_fund_factor_exposures_ranking(df, factor_list):
    ranking_period = list()
    for date in sorted(pd.to_datetime(df['end_date'].unique().tolist())):
        logger.info(date)
        df_temp = df[df['end_date'] == date]
        df_temp[factor_list] = df_temp[factor_list].astype('float')
        ranking = list()
        for factor in factor_list:
            type_rank = list()
            for idx, group_ in df_temp.groupby('third_class_type'):
                temp = group_.copy()
                temp['rank_num'] = temp.loc[:, factor].rank(method='min', ascending=False)
                temp['rank_all_num'] = len(temp.dropna())

                type_rank.append(temp)
            result = pd.concat(type_rank)
            result = result[['maincode', 'third_class_type', 'rank_num', 'rank_all_num']]
            result[factor] = 1 - result['rank_num'] / result['rank_all_num']
            result = result[['maincode', 'third_class_type', factor]]
            ranking.append(result)
        ranking_by_date = reduce(lambda left, right: pd.merge(left, right,
                                                              on=['maincode', 'third_class_type'], how='outer'),
                                 ranking)
        ranking_by_date['end_date'] = date
        ranking_period.append(ranking_by_date)
    rankings = pd.concat(ranking_period)
    return rankings


def calculate_fund_mean_factor_exposures_ranking(df, factor_list):
    ranking_period = list()
    for date in sorted(pd.to_datetime(df['end_date'].unique().tolist())):
        logger.info(date)
        df_temp = df[df['end_date'] == date]
        df_temp[factor_list] = df_temp[factor_list].astype('float')
        df_mean = df_temp.groupby('third_class_type')[factor_list].mean().reset_index()
        df_mean['maincode'] = 'mean'
        ranking = list()
        for factor in factor_list:
            type_rank = list()
            for idx, group_ in df_temp.groupby('third_class_type'):
                temp = group_.copy()
                temp = temp.append(df_mean[df_mean['third_class_type'] == idx])
                temp['rank_num'] = temp.loc[:, factor].rank(method='min', ascending=False)
                temp['rank_all_num'] = len(temp.dropna())
                temp = temp[(temp['maincode'] == 'mean') & (temp['third_class_type'] == idx)]
                type_rank.append(temp)
            result = pd.concat(type_rank)
            result = result[['maincode', 'third_class_type', 'rank_num', 'rank_all_num']]
            result[factor] = 1 - result['rank_num'] / result['rank_all_num']
            result = result[['maincode', 'third_class_type', factor]]
            ranking.append(result)
        ranking_by_date = reduce(lambda left, right: pd.merge(left, right,
                                                              on=['maincode', 'third_class_type'], how='outer'),
                                 ranking)
        ranking_by_date['end_date'] = date
        ranking_period.append(ranking_by_date)
    rankings = pd.concat(ranking_period)
    rankings = rankings.rename(columns={'maincode': 'value_type'})
    return rankings


def calculate_fund_factor_exposures_stock_ranking(df, factor_list):
    # ranking_period = list()
    date = sorted(pd.to_datetime(df['end_date'].unique().tolist()))[-1]
    # for date in sorted(pd.to_datetime(df['end_date'].unique().tolist())):
    logger.info(date)
    df_temp = df[df['end_date'] == date]
    df_temp[factor_list] = df_temp[factor_list].astype('float')
    stock_exposures = get_stock_factor_exposures(date)
    ranking = list()
    for factor in factor_list:
        type_rank = list()
        for idx, group_ in df_temp.groupby('maincode'):
            temp = group_.copy()
            temp['secucode'] = 'fund'
            temp = temp.append(stock_exposures)
            temp['rank_num'] = temp.loc[:, factor].rank(method='min', ascending=False)
            temp['rank_all_num'] = len(temp[factor].dropna())
            temp = temp[temp['secucode'] == 'fund']
            type_rank.append(temp)
        result = pd.concat(type_rank)
        result = result[['maincode', 'rank_num', 'rank_all_num']]
        result[factor] = 1 - result['rank_num'] / result['rank_all_num']
        result = result[['maincode', factor]]
        ranking.append(result)
    ranking_by_date = reduce(lambda left, right: pd.merge(left, right,
                                                          on=['maincode'], how='outer'), ranking)
    ranking_by_date['end_date'] = date
    return ranking_by_date


def calculate_fund_mean_factor_exposures_stock_ranking(df, factor_list):
    date = sorted(pd.to_datetime(df['end_date'].unique().tolist()))[-1]
    logger.info(date)
    df_temp = df[df['end_date'] == date]
    df_temp[factor_list] = df_temp[factor_list].astype(float)
    df_mean = df_temp.groupby('third_class_type')[factor_list].mean().reset_index()
    df_mean['secucode'] = 'mean'
    stock_exposures = get_stock_factor_exposures(date)
    ranking = list()
    for factor in factor_list:
        type_rank = list()
        for idx, group_ in df_mean.groupby('third_class_type'):
            temp = group_.copy()
            temp['secucode'] = 'mean'
            temp = temp.append(stock_exposures)
            temp['rank_num'] = temp.loc[:, factor].rank(method='min', ascending=False)
            temp['rank_all_num'] = len(temp[factor].dropna())
            temp = temp[temp['secucode'] == 'mean']
            type_rank.append(temp)
        result = pd.concat(type_rank)
        result = result[['secucode', 'third_class_type', 'rank_num', 'rank_all_num']]
        result[factor] = 1 - result['rank_num'] / result['rank_all_num']
        result = result[['secucode', 'third_class_type', factor]]
        ranking.append(result)
    ranking_by_date = reduce(lambda left, right: pd.merge(left, right,
                                                          on=['secucode', 'third_class_type'], how='outer'), ranking)
    ranking_by_date['end_date'] = date
    ranking_by_date = ranking_by_date.rename(columns={'secucode': 'value_type'})
    # ranking_period.append(ranking_by_date)
    # rankings = pd.concat(ranking_period)
    return ranking_by_date


# def update_fund_key_factor_exposures(request_id, type):
#     latest_factor_date = get_latest_factor_date()
#
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                   'residual_vol', 'growth', 'book_to_price', 'leverage',
#                   'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 31)]
#     factor_list = style_list + factor_ind
#
#     listed_funds = get_all_hist_funds()
#
#     a = time.time()
#     start_date = latest_factor_date + relativedelta(years=-1)
#     logger.info('start period: %s' % (start_date))
#     end_date = latest_factor_date
#
#     factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
#     fund_keystocks = get_fund_keystocks_since_one_date(start_date)
#
#     for j in np.arange(len(listed_funds)):
#         logger.info(j)
#         fund_innercode = listed_funds['innercode'].iloc[j]
#         fund_secucode = listed_funds['secucode'].iloc[j]
#         fund_types = get_all_funds_hist_secucode(fund_secucode)
#         latest_quarterly_report_date = get_latest_quarterly_report_date(fund_innercode)
#         if latest_quarterly_report_date.empty:
#                 continue
#         latest_quarterly_report_date = latest_quarterly_report_date['EndDate'].iloc[0]
#         tradingdays = get_trading_days(start=latest_quarterly_report_date, end=end_date)
#         dates = tradingdays['TradingDay'].tolist()
#
#         stock_portfolio = fund_keystocks[fund_keystocks['secucode'] == fund_secucode]
#
#         if not stock_portfolio.empty:
#             stock_portfolio = stock_portfolio.sort_values(by='stock_code')
#             codes = stock_portfolio['stock_code'].tolist()
#             w = stock_portfolio['ratio_nv'].tolist()
#             factor_exposures = factor_exposures_all[(factor_exposures_all['SecuCode'].isin(codes)) &
#                                                     (factor_exposures_all['TradingDay'].isin(dates))]
#             dates_list = pd.DataFrame(
#                 {'TradingDay': np.repeat(dates, len(codes)), 'SecuCode': codes * len(dates)})
#
#             factor_exposures = pd.merge(dates_list, factor_exposures,
#                                                       on=['SecuCode', 'TradingDay'], how='left')
#             factor_exposures = factor_exposures.fillna(0)
#             factor_exposures = factor_exposures.sort_values(
#                 by=['TradingDay', 'SecuCode'])
#             fund_factor_exposures = calculate_factor_exposure(dates, factor_exposures, w,
#                                                               factor_list)
#             fund_factor_exposures[factor_list] = fund_factor_exposures[factor_list].astype('float')
#             fund_factor_exposures = fund_factor_exposures.sort_values(by='TradingDay')
#             fund_factor_exposures = fund_factor_exposures.dropna()
#             fund_factor_exposures['InnerCode'] = fund_innercode
#             fund_factor_exposures['SecuCode'] = fund_secucode
#             fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
#                                               fund_types[['start_date', 'third_class_type']], left_on='TradingDay',
#                                               right_on='start_date', direction='backward')
#             fund_factor_exposures = fund_factor_exposures[['InnerCode', 'SecuCode',
#                                                                        'third_class_type',
#                                                                        'TradingDay'] + factor_list]
#
#             DbHandleUtil.save('fund_key_factor_exposures', fund_factor_exposures, 'zhijunfund')
#     calculate_max_and_min_key_factor_exposures(factor_list, date=latest_factor_date, period=3)


def update_fund_key_factor_exposures(request_id, type):
    latest_factor_date = get_latest_factor_date()

    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']
    factor_ind = ['ind_' + str(x) for x in range(0, 31)]
    factor_list = style_list + factor_ind

    listed_funds = get_all_hist_funds()
    fund_types_all = get_all_funds_hist_type()

    a = time.time()
    start_date = latest_factor_date + relativedelta(months=-4) + pd.offsets.QuarterEnd(1)
    logger.info('start period: %s' % (start_date))
    end_date = latest_factor_date
    tradingdays_all = get_trading_days(start=start_date, end=latest_factor_date)

    factor_exposures_all = get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list)
    fund_keystocks = get_fund_keystocks_since_one_date(start_date)
    fund_dates = get_quarterly_report_dates_by_codes(start_date)
    test = fund_keystocks.groupby('secucode')['report_date'].max().reset_index()
    test = test.rename(columns={'report_date': 'max_date'})
    test = test.merge(fund_dates, on='secucode', how='left')
    delete_codes = test[test['max_date'] != test['report_date']]['secucode'].tolist()
    # fund_keystock_dates = fund_keystocks.drop_duplicates(subset=['secucode', 'report_date'], keep='first')
    # fund_keystock_dates = fund_keystock_dates.reset_index(level=0, drop=True)
    fund_keystocks = fund_keystocks.merge(fund_dates, on=['secucode', 'report_date'], how='inner')
    listed_funds = listed_funds[listed_funds['secucode'].isin(
        fund_keystocks['secucode'].unique().tolist() + delete_codes)]
    listed_funds = listed_funds[listed_funds['secucode'] == listed_funds['main_secucode']]
    listed_funds = listed_funds.reset_index(level=0, drop=True)
    df_all = list()
    for j in np.arange(len(listed_funds)):
        # fund_innercode = listed_funds['innercode'].iloc[j]
        fund_secucode = listed_funds['secucode'].iloc[j]
        logger.info(fund_secucode)
        fund_maincode = listed_funds['maincode'].iloc[j]
        allocation_date = fund_dates[fund_dates['secucode'] == fund_secucode]['report_date'].iloc[0]
        if fund_secucode in delete_codes:
            conn = DbUtil.get_conn('zhijunfund')
            conn.autocommit(False)
            cursor = conn.cursor()
            try:
                cursor.execute("""
                            delete from fund_key_factor_exposures
                            where maincode = '%s' 
                            and end_date >= '%s'
                            """ % (fund_maincode, allocation_date))
                conn.commit()
            except Exception as e:
                conn.rollback()
                return 0
            finally:
                cursor.close()
        fund_types = fund_types_all[fund_types_all['secucode'] == fund_secucode]
        fund_types = fund_types.sort_values(by='start_date')
        latest_quarterly_report_date = fund_dates[fund_dates['secucode'] == fund_secucode]
        if latest_quarterly_report_date.empty:
            continue
        last_nv_date = get_last_nv_date(fund_secucode)
        last_nv_date = last_nv_date['end_date'].iloc[0]
        last_date = min(end_date, last_nv_date)
        latest_quarterly_report_date = latest_quarterly_report_date['report_date'].iloc[0]
        tradingdays = tradingdays_all[(tradingdays_all['TradingDay'] >= latest_quarterly_report_date) &
                                      (tradingdays_all['TradingDay'] <= last_date)]
        if tradingdays.empty:
            continue
        dates = tradingdays['TradingDay'].tolist()

        stock_portfolio = fund_keystocks[fund_keystocks['secucode'] == fund_secucode]

        if not stock_portfolio.empty:
            stock_portfolio = stock_portfolio.sort_values(by='stock_code')
            codes = stock_portfolio['stock_code'].tolist()
            w = np.array(stock_portfolio['ratio_nv'] / (stock_portfolio['ratio_nv'].sum() + 1e-323))
            factor_exposures = factor_exposures_all[(factor_exposures_all['stock_code'].isin(codes)) &
                                                    (factor_exposures_all['end_date'].isin(dates))]
            dates_list = pd.DataFrame(
                {'end_date': np.repeat(dates, len(codes)), 'stock_code': codes * len(dates)})

            factor_exposures = pd.merge(dates_list, factor_exposures,
                                        on=['stock_code', 'end_date'], how='left')
            factor_exposures = factor_exposures.fillna(0)
            factor_exposures = factor_exposures.sort_values(
                by=['end_date', 'stock_code'])
            fund_factor_exposures = calculate_factor_exposure(dates, factor_exposures, w,
                                                              factor_list)
            fund_factor_exposures[factor_list] = fund_factor_exposures[factor_list].astype('float')
            fund_factor_exposures = fund_factor_exposures.sort_values(by='end_date')
            fund_factor_exposures = fund_factor_exposures.dropna()
            # fund_factor_exposures['InnerCode'] = fund_innercode
            fund_factor_exposures['maincode'] = fund_maincode
            fund_factor_exposures = pd.merge_asof(fund_factor_exposures,
                                                  fund_types[['start_date', 'third_class_type']], left_on='end_date',
                                                  right_on='start_date', direction='backward')
            fund_factor_exposures = fund_factor_exposures[['maincode', 'third_class_type', 'end_date'] + factor_list]
            DbHandleUtil.save('fund_key_factor_exposures', fund_factor_exposures, 'zhijunfund')
            df_all.append(fund_factor_exposures)
    df_all = pd.concat(df_all, ignore_index=True, sort=False)
    rankings = calculate_fund_factor_exposures_ranking(df_all, factor_list)
    DbHandleUtil.save('fund_key_factor_percentile', rankings, 'zhijunfund')
    mean_rankings = calculate_fund_mean_factor_exposures_ranking(df_all, factor_list)
    DbHandleUtil.save('fund_key_factor_percentile_range', mean_rankings, 'zhijunfund')
    percentiles = calculate_fund_factor_exposures_stock_ranking(df_all, style_list)
    DbHandleUtil.save('fund_key_factor_stock_percentile', percentiles, 'zhijunfund')
    mean_percentiles = calculate_fund_mean_factor_exposures_stock_ranking(df_all, style_list)
    DbHandleUtil.save('fund_key_factor_stock_percentile_range', mean_percentiles, 'zhijunfund')
    calculate_max_and_min_key_factor_exposures(factor_list, date=latest_factor_date)


def get_fund_key_factor_exposure(request_id, type, fund_innercode, value_type, end_date):
    style_list = ['beta', 'momentum', 'size', 'earnings_yield',
                  'residual_vol', 'growth', 'book_to_price', 'leverage',
                  'liquidity', 'non_linear_size']

    end_date = pd.to_datetime(end_date)
    fund_info = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_info['SecuCode'].iloc[0]
    fund_maincode = fund_info['MainCode'].iloc[0]
    latest_quarterly_report_date = get_quarterly_report_date_by_date(fund_secucode, end_date)
    start_date = end_date + relativedelta(years=-3)

    if not latest_quarterly_report_date.empty:
        fund_type = get_fund_type_by_date(fund_secucode, end_date)
        fund_type = fund_type['third_class_type'].iloc[0]
        latest_quarterly_report_date = latest_quarterly_report_date['report_date'].iloc[0]
        if value_type == 'value':
            latest_factor_exposure = get_last_fund_key_factor_exposures(fund_maincode,
                                                                        start_date=latest_quarterly_report_date,
                                                                        end_date=end_date)
        else:
            latest_factor_exposure = get_last_fund_key_factor_percentile(fund_maincode,
                                                                         start_date=latest_quarterly_report_date,
                                                                         end_date=end_date)
            latest_factor_stock_percentile = get_last_fund_key_factor_stock_percentile(fund_maincode,
                                                                                       start_date=latest_quarterly_report_date,
                                                                                       end_date=end_date)

        if latest_factor_exposure.empty:
            return pd.DataFrame()
        latest_factor_exposure['type'] = 'fund'
        end_date = latest_factor_exposure['end_date'].iloc[0]
        latest_factor_exposure = latest_factor_exposure[['type'] + style_list]
        if value_type == 'value':
            hist_factor_exposures = get_historical_fund_key_factor_exposures(fund_maincode, start_date, end_date)
        else:
            hist_factor_exposures = get_historical_fund_key_factor_percentile(fund_maincode, start_date, end_date)
            hist_stock_percentile = get_historical_fund_key_factor_stock_percentile(fund_maincode, start_date, end_date)
            fund_hist_stock_high = pd.DataFrame(hist_stock_percentile[style_list].max()).T
            fund_hist_stock_high['type'] = 'fund_stock_high'
            fund_hist_stock_low = pd.DataFrame(hist_stock_percentile[style_list].min()).T
            fund_hist_stock_low['type'] = 'fund_stock_low'
            latest_factor_stock_percentile['type'] = 'fund_stock'
        fund_hist_high = pd.DataFrame(hist_factor_exposures[style_list].max()).T
        fund_hist_high['type'] = 'fund_high'
        fund_hist_low = pd.DataFrame(hist_factor_exposures[style_list].min()).T
        fund_hist_low['type'] = 'fund_low'
        if value_type == 'value':
            fund_exposure_range = get_key_factor_exposure_range(end_date, fund_type)
            all_hist_high = fund_exposure_range[fund_exposure_range['value_type'] == 'max'][style_list]
            all_hist_high['type'] = 'max'
            all_hist_low = fund_exposure_range[fund_exposure_range['value_type'] == 'min'][style_list]
            all_hist_low['type'] = 'min'
            all_hist_mean = fund_exposure_range[fund_exposure_range['value_type'] == 'mean'][style_list]
            all_hist_mean['type'] = 'average'
        else:
            all_hist_high = pd.DataFrame(columns=style_list)
            all_hist_high.loc[0] = 1
            all_hist_high['type'] = 'max'
            all_hist_low = pd.DataFrame(columns=style_list)
            all_hist_low.loc[0] = 0
            all_hist_low['type'] = 'min'
            all_hist_mean = get_key_factor_mean_percentile(end_date, fund_type)
            all_hist_mean = all_hist_mean[style_list]
            # all_hist_mean = pd.DataFrame(columns=style_list)
            # all_hist_mean.loc[0] = 0.5
            all_hist_mean['type'] = 'average'
        if value_type == 'value':
            stock_exposure_range = get_stock_exposures_range(end_date)
            stock_hist_high = stock_exposure_range[stock_exposure_range['value_type'] == 'max'][style_list]
            stock_hist_high['type'] = 'stock_max'
            stock_hist_low = stock_exposure_range[stock_exposure_range['value_type'] == 'min'][style_list]
            stock_hist_low['type'] = 'stock_min'
            stock_mean = stock_exposure_range[stock_exposure_range['value_type'] == 'mean'][style_list]
            stock_mean['type'] = 'stock_average'
        else:
            stock_hist_high = pd.DataFrame(columns=style_list)
            stock_hist_high.loc[0] = 1
            stock_hist_high['type'] = 'stock_max'
            stock_hist_low = pd.DataFrame(columns=style_list)
            stock_hist_low.loc[0] = 0
            stock_hist_low['type'] = 'stock_min'
            stock_mean = get_key_factor_mean_stock_percentile(end_date, fund_type)
            stock_mean = stock_mean[style_list]
            # stock_mean = pd.DataFrame(columns=style_list)
            # stock_mean.loc[0] = 0.5
            stock_mean['type'] = 'stock_average'
        # fund_factor_exposures_by_type = get_fund_key_factor_exposures_by_type(fund_type, end_date)
        # avg_factor_exposures_by_type = pd.DataFrame(fund_factor_exposures_by_type[style_list].mean()).T
        # avg_factor_exposures_by_type['type'] = 'average'
        # rankings = list()
        # for style in style_list:
        #     fund_index = fund_factor_exposures_by_type[fund_factor_exposures_by_type['maincode'] == fund_maincode].index
        #     rank_num = fund_factor_exposures_by_type[style].rank(method='min', ascending=False).iloc[fund_index].values[
        #         0]
        #     style_ranking = 1 - rank_num / len(fund_factor_exposures_by_type)
        #     rankings.append(style_ranking)
        # ranking = pd.DataFrame(columns=style_list)
        # ranking.loc[0] = rankings
        # ranking['type'] = 'ranking'
        #
        # stock_factor_exposures = get_stock_factor_exposures_by_date(end_date)
        # current_fund_exposure = latest_factor_exposure.copy()
        # current_fund_exposure['stock_code'] = 'fund'
        # stock_factor_exposures = current_fund_exposure[['stock_code'] + style_list].append(stock_factor_exposures)
        # stock_rankings = list()
        # for style in style_list:
        #     fund_index = stock_factor_exposures[stock_factor_exposures['stock_code'] == 'fund'].index
        #     rank_num = stock_factor_exposures[style].rank(method='min', ascending=False).iloc[fund_index].values[
        #         0]
        #     stock_style_ranking = 1 - rank_num / len(stock_factor_exposures)
        #     stock_rankings.append(stock_style_ranking)
        # stock_ranking = pd.DataFrame(columns=style_list)
        # stock_ranking.loc[0] = stock_rankings
        # stock_ranking['type'] = 'stock_ranking'
        if value_type == 'value':
            dfs = [latest_factor_exposure, fund_hist_high, fund_hist_low,
                   all_hist_high, all_hist_low, all_hist_mean,
                   stock_hist_high, stock_hist_low, stock_mean]
        else:
            dfs = [latest_factor_exposure, fund_hist_high, fund_hist_low,
                   latest_factor_stock_percentile, fund_hist_stock_high, fund_hist_stock_low,
                   all_hist_high, all_hist_low, all_hist_mean,
                   stock_hist_high, stock_hist_low, stock_mean]

        fund_factor_exposure = pd.concat(dfs, ignore_index=True, sort=False)
        fund_factor_exposure.columns = ['type'] + \
                                       ['贝塔', '动量', '规模', '盈利', '波动', '成长', '价值', '杠杆', '流动性', '中盘']
    else:
        fund_factor_exposure = pd.DataFrame()

    return fund_factor_exposure


def stock_portfolio_return_decomposition(request_id, type, fund_innercode,
                                         index_code, start_date, end_date):
    return pd.DataFrame()


def stock_portfolio_return_decomposition_by_port_type(request_id, type, fund_innercode,
                                                      index_code, start_date, end_date, port_type):
    return pd.DataFrame()


def get_fund_factor_exposure_by_port_type(request_id, type, fund_innercode, port_type, value_type, end_date):
    if port_type == 'top10':
        fund_factor_exposure = get_fund_key_factor_exposure(request_id, type, fund_innercode, value_type, end_date)
    else:
        fund_factor_exposure = get_fund_factor_exposure(request_id, type, fund_innercode, value_type, end_date)

    return fund_factor_exposure


def get_latest_fund_key_factor_date():
    try:
        query = """
        select end_date 
        from fund_key_factor_exposures
        order by end_date desc 
        limit 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        date = data['end_date'].iloc[0]
        return date
    finally:
        pass


def get_latest_fund_factor_date():
    try:
        query = """
        select end_date
        from fund_factor_exposures
        order by end_date desc
        limit 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        date = data['end_date'].iloc[0]
        return date
    finally:
        pass


def get_fund_key_factor_exposures_by_period(start_date, end_date):
    try:
        query = """
        select *
        from fund_key_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_factor_exposures_by_period(start_date, end_date):
    try:
        query = """
        select *
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


# def calculate_hist_max_and_min_key_factor_exposures():
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                    'residual_vol', 'growth', 'book_to_price', 'leverage',
#                    'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 31)]
#     factor_list = style_list + factor_ind
#     last_date = get_latest_fund_key_factor_date()
#     start_date = pd.to_datetime('2019-07-01')
#     start_dates = list(pd.date_range(start_date, last_date + pd.offsets.QuarterEnd(1), freq='QS'))
#     start_dates = [date for date in start_dates if date <= last_date]
#     end_dates = list(pd.date_range(start_date, last_date + pd.offsets.QuarterEnd(1), freq='Q'))
#     end_dates = end_dates + [last_date]
#     end_dates = [date for date in end_dates if date <= last_date]
#     for i in np.arange(len(start_dates)):
#         start_date = start_dates[i]
#         data_start = start_date + relativedelta(years=-3)
#         end_date = end_dates[i]
#         logger.info('%s to %s' % (start_date, end_date))
#         hist_key_factor_exposures = get_fund_key_factor_exposures_by_period(start_date=data_start, end_date=end_date)
#         logger.info('fetch data finished, data length: %s' % (len(hist_key_factor_exposures)))
#         date_list = sorted(pd.to_datetime(
#             hist_key_factor_exposures[hist_key_factor_exposures['end_date'] >= start_date]['end_date'].unique().tolist()))
#         factor_values = list()
#         for date in date_list:
#             logger.info(date)
#             start = date + relativedelta(years=-3)
#             hist_key_factor_exposures_by_date = hist_key_factor_exposures[
#                 (hist_key_factor_exposures['end_date'] >= start) & (hist_key_factor_exposures['end_date'] <= date)]
#             key_factor_exposures_by_date = hist_key_factor_exposures[hist_key_factor_exposures['end_date'] == date]
#             mean_factor_all = key_factor_exposures_by_date.groupby('third_class_type')[factor_list].mean().reset_index()
#             mean_factor_all = mean_factor_all[mean_factor_all['third_class_type']. \
#                 isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止'])]
#             mean_factor_all = mean_factor_all.rename(columns={'third_class_type': 'value_type'})
#             max_factor_all = pd.DataFrame(hist_key_factor_exposures_by_date[factor_list].max()).T
#             min_factor_all = pd.DataFrame(hist_key_factor_exposures_by_date[factor_list].min()).T
#             del hist_key_factor_exposures_by_date
#             max_factor_all['value_type'] = 'max'
#             min_factor_all['value_type'] = 'min'
#             factor_value = max_factor_all.append(min_factor_all)
#             factor_value = factor_value.append(mean_factor_all)
#             # factor_value['period'] = 3
#             factor_value['end_date'] = date
#             factor_value = factor_value[['end_date', 'value_type'] + factor_list]
#             factor_values.append(factor_value)
#         factor_values = pd.concat(factor_values, ignore_index=True, sort=False)
#         DbHandleUtil.save('fund_key_factor_exposures_range', factor_values, 'zhijunfund')
#         del hist_key_factor_exposures
#     return {'if_success': 'success'}


# def calculate_hist_max_and_min_factor_exposures():
#     style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#                    'residual_vol', 'growth', 'book_to_price', 'leverage',
#                    'liquidity', 'non_linear_size']
#     factor_ind = ['ind_' + str(x) for x in range(0, 31)]
#     factor_list = style_list + factor_ind
#     last_date = get_latest_fund_factor_date()
#     start_date = pd.to_datetime('2018-01-01')
#     start_dates = list(pd.date_range(start_date, last_date + pd.offsets.QuarterEnd(1), freq='QS'))
#     start_dates = [date for date in start_dates if date <= last_date]
#     end_dates = list(pd.date_range(start_date, last_date + pd.offsets.QuarterEnd(1), freq='Q'))
#     end_dates = end_dates + [last_date]
#     end_dates = [date for date in end_dates if date <= last_date]
#     for i in np.arange(len(start_dates)):
#         start_date = start_dates[i]
#         data_start = start_date + relativedelta(years=-3)
#         end_date = end_dates[i]
#         logger.info('%s to %s' % (start_date, end_date))
#         hist_factor_exposures = get_fund_factor_exposures_by_period(start_date=data_start, end_date=end_date)
#         date_list = sorted(pd.to_datetime(
#             hist_factor_exposures[hist_factor_exposures['end_date'] >= start_date]['end_date'].unique().tolist()))
#         factor_values = list()
#         for date in date_list:
#             start = date + relativedelta(years=-3)
#             hist_factor_exposures_by_date = hist_factor_exposures[
#                 (hist_factor_exposures['end_date'] >= start) & (hist_factor_exposures['end_date'] <= date)]
#             key_factor_exposures_by_date = hist_factor_exposures[hist_factor_exposures['end_date'] == date]
#             mean_factor_all = key_factor_exposures_by_date.groupby('third_class_type')[factor_list].mean().reset_index()
#             mean_factor_all = mean_factor_all[mean_factor_all['third_class_type'].  \
#                 isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止'])]
#             mean_factor_all = mean_factor_all.rename(columns={'third_class_type': 'value_type'})
#             max_factor_all = pd.DataFrame(hist_factor_exposures_by_date[factor_list].max()).T
#             min_factor_all = pd.DataFrame(hist_factor_exposures_by_date[factor_list].min()).T
#             del hist_factor_exposures_by_date
#             max_factor_all['value_type'] = 'max'
#             min_factor_all['value_type'] = 'min'
#             factor_value = max_factor_all.append(min_factor_all)
#             factor_value = factor_value.append(mean_factor_all)
#             # factor_value['period'] = 3
#             factor_value['end_date'] = date
#             factor_value = factor_value[['end_date', 'value_type'] + factor_list]
#             factor_values.append(factor_value)
#         factor_values = pd.concat(factor_values, ignore_index=True, sort=False)
#         DbHandleUtil.save('fund_factor_exposures_range', factor_values, 'zhijunfund')
#         del hist_factor_exposures
#     return {'if_success': 'success'}


def calculate_hist_max_and_min_key_factor_exposures():
    last_date = get_latest_fund_key_factor_date()
    start_date = pd.to_datetime('2023-10-01')
    dates = get_trading_days(start_date, last_date)
    dates = sorted(dates['TradingDay'].tolist())
    for date in dates:
        logger.info(date)
        start = date + relativedelta(years=-3)
        max_factor_all = get_max_fund_key_factor_exposure(start, date)
        max_factor_all['value_type'] = 'max'
        min_factor_all = get_min_fund_key_factor_exposure(start, date)
        min_factor_all['value_type'] = 'min'
        mean_factor_all = get_mean_fund_key_factor_exposure_by_date(date)
        mean_factor_all['value_type'] = 'mean'
        factor_value = max_factor_all.append(min_factor_all)
        factor_value = factor_value.append(mean_factor_all)
        factor_value = factor_value[~factor_value['third_class_type']. \
            isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止', None])]
        factor_value = factor_value.dropna(subset=['third_class_type'])
        factor_value['end_date'] = date

        max_stock_factor = get_max_stock_factor_exposures(start, date)
        min_stock_factor = get_min_stock_factor_exposures(start, date)
        mean_stock_factor = get_mean_stock_factor_exposures_by_date(date)
        max_stock_factor['value_type'] = 'max'
        min_stock_factor['value_type'] = 'min'
        mean_stock_factor['value_type'] = 'mean'
        stock_factor_value = max_stock_factor.append(min_stock_factor)
        stock_factor_value = stock_factor_value.append(mean_stock_factor)
        stock_factor_value['end_date'] = date

        DbHandleUtil.save('fund_key_factor_exposure_range', factor_value, 'zhijunfund',
                          ext_sql="""delete from fund_key_factor_exposure_range 
                                         where end_date = '{}'""".format(date))
        DbHandleUtil.save('stock_factor_exposures_range', stock_factor_value, 'zhijunfund',
                          ext_sql="""delete from stock_factor_exposures_range 
                                         where end_date = '{}'""".format(date))

    return {'if success': 'success'}


def calculate_hist_max_and_min_key_factor_percentile():
    last_date = get_latest_fund_key_factor_date()
    start_date = pd.to_datetime('2023-10-01')
    dates = get_trading_days(start_date, last_date)
    dates = sorted(dates['TradingDay'].tolist())
    for date in dates:
        logger.info(date)
        start = date + relativedelta(years=-3)
        max_factor_all = get_max_fund_key_factor_percentile(start, date)
        max_factor_all['value_type'] = 'max'
        min_factor_all = get_min_fund_key_factor_percentile(start, date)
        min_factor_all['value_type'] = 'min'
        mean_factor_all = get_mean_fund_key_factor_percentile_by_date(date)
        mean_factor_all['value_type'] = 'mean'
        mean_factor_all = mean_factor_all[~mean_factor_all['value_type']. \
            isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止', None])]
        factor_value = max_factor_all.append(min_factor_all)
        factor_value = factor_value.append(mean_factor_all)
        # factor_value = factor_value.dropna(subset=['value_type'])
        factor_value['end_date'] = date

        DbHandleUtil.save('fund_key_factor_percentile_range', factor_value, 'zhijunfund')

    return {'if success': 'success'}


def calculate_hist_max_and_min_factor_exposures():
    last_date = get_latest_fund_factor_date()
    start_date = pd.to_datetime('2023-10-01')
    dates = get_trading_days(start_date, last_date)
    dates = sorted(dates['TradingDay'].tolist())
    for date in dates:
        logger.info(date)
        start = date + relativedelta(years=-3)
        max_factor_all = get_max_fund_factor_exposure(start, date)
        max_factor_all['value_type'] = 'max'
        min_factor_all = get_min_fund_factor_exposure(start, date)
        min_factor_all['value_type'] = 'min'
        mean_factor_all = get_mean_fund_factor_exposure_by_date(date)
        mean_factor_all['value_type'] = 'mean'
        factor_value = max_factor_all.append(min_factor_all)
        factor_value = factor_value.append(mean_factor_all)
        factor_value = factor_value[~factor_value['third_class_type']. \
            isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止', None])]
        factor_value = factor_value.dropna(subset=['third_class_type'])
        factor_value['end_date'] = date
        DbHandleUtil.save('fund_factor_exposure_range', factor_value, 'zhijunfund', ext_sql="""delete from fund_factor_exposure_range 
                                         where end_date = '{}'""".format(date))
    return {'if success': 'success'}


def calculate_hist_max_and_min_factor_percentile():
    last_date = get_latest_fund_factor_date()
    start_date = pd.to_datetime('2023-10-01')
    dates = get_trading_days(start_date, last_date)
    dates = sorted(dates['TradingDay'].tolist())
    for date in dates:
        logger.info(date)
        start = date + relativedelta(years=-3)
        max_factor_all = get_max_fund_factor_percentile(start, date)
        max_factor_all['value_type'] = 'max'
        min_factor_all = get_min_fund_factor_percentile(start, date)
        min_factor_all['value_type'] = 'min'
        mean_factor_all = get_mean_fund_factor_percentile_by_date(date)
        mean_factor_all['value_type'] = 'mean'
        mean_factor_all = mean_factor_all[~mean_factor_all['third_class_type']. \
            isin(['清算终止', '常规转型终止', '保本到期终止', '封转开终止', '分级到期终止', '其他终止', None])]
        factor_value = max_factor_all.append(min_factor_all)
        factor_value = factor_value.append(mean_factor_all)
        factor_value = factor_value.dropna(subset=['third_class_type'])
        factor_value['end_date'] = date
        DbHandleUtil.save('fund_factor_percentile_range', factor_value, 'zhijunfund')
    return {'if success': 'success'}


"""
save fund factor attribution - BEGIN
"""


# run at the beginning of each month for the last month end
def save_fund_factor_attribution(code_dura):
    """
    code_dura is a list of two int:
    [innercode, duration]
    """
    fund_innercode = code_dura[0]
    port_type = 'all'
    duration = code_dura[1]
    res = pd.DataFrame()
    for n in range(1, 2):  # change here to make init_run
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(n)).strftime("%Y-%m-%d")
        if duration < 365:
            return
        elif duration < 365 * 3:
            periods = [1]
        elif duration < 365 * 5:
            periods = [1, 3]
        else:
            periods = [1, 3, 5]
        for i in periods:
            start_date = (pd.to_datetime(end_date) - pd.offsets.DateOffset(years=i)).strftime("%Y-%m-%d")
            # only CSI300 is chosen as benchmark.
            for index_code in ['000300']:
                try:
                    tmp = stock_portfolio_return_decomposition_by_port_type(1, 1, fund_innercode, index_code,
                                                                            start_date, end_date, port_type)
                    tmp_combined = pd.DataFrame()
                    cols = {'total_level2_daily_return_decomposition': 'basic_total',
                            'active_daily_return_decomposition': 'basic_active',
                            'style_total_daily_return_decomposition': 'style_total',
                            'style_daily_return_decomposition': 'style_active',
                            'industry_total_daily_return_decomposition': 'industry_total',
                            'industry_daily_return_decomposition': 'industry_active'}
                    for factor, factor_type in cols.items():
                        tmp_sub = tmp[factor]
                        tmp_sub = tmp_sub.sort_values('EndDate', ascending=True).iloc[-1:]
                        tmp_sub = tmp_sub.drop(columns=['EndDate'])
                        tmp_sub = tmp_sub.stack().reset_index(level=1, name='return').reset_index(drop=True) \
                            .rename(columns={'level_1': 'factor'})
                        tmp_sub['factor_type'] = factor_type
                        tmp_combined = tmp_combined.append(tmp_sub)

                    tmp_combined['period'] = i
                    tmp_combined['innercode'] = fund_innercode
                    tmp_combined['end_date'] = end_date
                except:
                    continue
                res = res.append(tmp_combined)
    res = res.rename(columns={'return': 'ret'})  # for compatibility with mysql
    DbHandleUtil.save('presave_fund_factor_attribution', res)

    pass


def save_fund_factor_attribution_multithreading():
    def _add_rankings():
        end_date = (pd.to_datetime('today') - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
        query = """
                select ffa.innercode, ffa.end_date, ffa.factor, ffa.factor_type, ffa.ret, ffa.period, 
                       ft.third_class_code
                from presave_fund_factor_attribution ffa
                inner join
                fund_type_orig ft 
                on ffa.innercode = ft.InnerCode
                where end_date = '%s'
                """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        # add first-class types
        data['fund_type'] = data['third_class_code']
        type_list = data['fund_type'].unique().tolist()

        data = data.drop(columns={'third_class_code'})

        res = pd.DataFrame()
        # 102 and 103 are there for those that don't have a second-class type assigned yet
        for f_type in type_list:
            for period in [1, 3, 5]:
                for ftype in ['basic_total', 'basic_active',
                              'style_total', 'style_active',
                              'industry_total', 'industry_active']:
                    tmp = data[(data['period'] == period)
                               & (data['factor_type'] == ftype)
                               & (data['fund_type'] == f_type)].copy()
                    factor_list = tmp['factor'].unique().tolist()
                    for factor in factor_list:
                        tmptmp = tmp[tmp['factor'] == factor].copy()
                        tmptmp = tmptmp.sort_values('ret', ascending=False)
                        tmptmp['ret_rank'] = [str(i) + '/' + str(tmptmp.shape[0]) \
                                              for i in (tmptmp.reset_index(drop=True).index.values + 1)]
                        # res = res.append(tmptmp)
                        DbHandleUtil.save('presave_fund_factor_attribution', tmptmp)

        # DbHandleUtil.save('presave_fund_factor_attribution', res)

        pass

    code_dura = fi.get_listed_funds()  # innercode and duration
    code_dura = code_dura[['InnerCode', 'Duration']].fillna(0)
    code_dura = code_dura.values.tolist()
    with ThreadPoolExecutor(max_workers=min(cpu_count(), 10)) as executor:
        list(executor.map(save_fund_factor_attribution, code_dura))

    _add_rankings()

    pass


"""
save fund factor attribution - END
"""
# %%
if __name__ == '__main__':
    # 38118
    # 46146
    fund_innercode = 4550
    start_date = '2020-10-13'
    end_date = '2022-09-09'
    index_code = '000300'
    request_id = '11111111'
    type = 'stock_portfolio_return_decomposition'
    port_type = 'all'
    value_type = 'percentile'
    calculate_fund_historical_factor_exposures(1, 2)
    # pd.set_option('display.max_columns', None)  # 展示所有列
    # pd.set_option('display.max_rows', None)  # 展示所有行

    calculate_fund_historical_key_factor_exposures(1, 2)
    calculate_hist_max_and_min_key_factor_exposures()
    # df = calculate_fund_historical_key_factor_exposures(request_id, type)
    # n =stock_portfolio_return_decomposition_by_port_type(request_id, type, fund_innercode,
    #                                      index_code, start_date, end_date, port_type)
    # fund_factor_exposure = get_fund_factor_exposure_by_port_type(request_id, type, fund_innercode=341662, port_type='all')
    # result = stock_portfolio_return_decomposition_by_port_type(request_id, type, fund_innercode=34, index_code=index_code,
    #                                                   start_date=start_date, end_date=end_date, port_type='top10')
    # mic = save_fund_factor_attribution([6999, 10000])
#    result = stock_portfolio_return_decomposition(request_id, type, fund_innercode,
#                                         index_code, start_date, end_date)


#    a = get_fund_factor_exposure(request_id, type, fund_innercode)
# date = '2020-10-14'
# fund_type = '股票型'
# style_list = ['beta', 'momentum', 'size', 'earnings_yield',
#               'residual_vol', 'growth', 'book_to_price', 'leverage',
#               'liquidity', 'non_linear_size']
# factor_ind = ['ind_' + str(x) for x in range(0, 28)]
# factor_list = ['country'] + style_list + factor_ind
#    factor_value = calculate_max_and_min_factor_exposures(factor_list, date, period=3)
#    fund_exposure = update_fund_factor_exposures(request_id, type)

