#%%
# !/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
from app.utils import *
import datetime as dt
from dateutil.relativedelta import relativedelta
from app.common.log import logger
from app.repository.fund_information import get_fund_secucodes
# from app.repository.mutual_fund_ret_new import get_fund_original_nvs
from app.repository.mf_return_orig import get_fund_original_nvs
from app.repository.mf_accuunit_return import get_fund_accuunitnvs
from app.repository.fund_type_category import get_third_class_type_category
from app.repository.fund_change_new import get_fund_change_date, get_all_hist_innercodes
from app.repository.QT_TradingDayNew import *
from app.repository.mf_return import get_fund_ret_by_fund, get_last_nv_date_before_date
from app.repository.fund_hist_type import get_non_end_fund_type_by_date
from app.repository import MF_FundNetValueRe as MF_fnv
from app.repository.SHZQ_StockFactorGrowthRate import *

def get_fund_non_end_type_by_date(request_id, type, fund_secucode, end_date):
    fund_type = get_non_end_fund_type_by_date(fund_secucode, end_date)
    if not fund_type.empty:
        fund_type = fund_type['third_class_type'].iloc[0]
    else:
        fund_type = '暂无基金分类'
    return fund_type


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
        year_start = max(start_date, pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)))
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


def get_fund_historical_performance(request_id, type, fund_innercode, index_code, start_date, end_date):
    return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    cumreturn_list = ['unitnv_cumulative_return', 'accuunitnv_cumulative_return', 'complexnv_cumulative_return']
    cumnv_list = ['unitnv_cumulative_nv', 'accuunitnv_cumulative_nv', 'complexnv_cumulative_nv']
    cumnv_list_original = ['UnitNV', 'AccuUnitNV', 'ComplexNV']
    fund_secucode = get_fund_secucodes([fund_innercode])
    secucode = fund_secucode['SecuCode'].iloc[0]
    fund_innercodes = get_all_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['innercode'].tolist()
    last_nv_date = get_last_nv_date_before_date(secucode, start_date)
    if not last_nv_date.empty:
        start_date = last_nv_date['end_date'].iloc[0]
    fund_unitnv_and_return = get_fund_historical_nv_and_return(fund_innercode, start_date, end_date)
    fund_unitnv_and_return = fund_unitnv_and_return.drop_duplicates()
    if not fund_unitnv_and_return.empty:
        start = fund_unitnv_and_return['EndDate'].iloc[0]
        fund_unitnv_and_return.loc[fund_unitnv_and_return['EndDate'] == start, return_list] = 0
        fund_cumulative_unitnv_and_return = get_cumulative_nv_and_return(fund_unitnv_and_return, 'fund')
        fund_cumulative_nv_unitnv = fund_cumulative_unitnv_and_return[
            ['EndDate'] + cumnv_list_original].rename(columns=dict(zip(cumnv_list_original, cumnv_list)))
        fund_cumulative_return_unitnv = fund_cumulative_unitnv_and_return[['EndDate'] + cumreturn_list]

        fund_drawdown_unitnv = get_dynamic_drawdown(fund_unitnv_and_return, 'fund')
        class_return = get_class_return(fund_innercode, start, end_date)

        class_return0 = class_return.set_index('EndDate') + 1
        class_daily_return = np.log((class_return0 / class_return0.shift(1)).fillna(1)).reset_index()
        class_return_drawdown = get_dynamic_drawdown(class_daily_return, 'funds')
        class_return_drawdown = class_return_drawdown.rename(columns={
            'class_unit_return': 'class_unit_drawdown', 'class_cum_return': 'class_cum_drawdown',
            'class_complex_return': 'class_complex_drawdown'})

        index_cumulative_return_unitnv, index_drawdown_unitnv = get_fund_return_aligned_index_return(
                fund_innercode, fund_innercodes, index_code, start, end_date, fund_unitnv_and_return)

        fund_cumulative_return_unitnv = pd.merge(fund_cumulative_return_unitnv,
                                                 index_cumulative_return_unitnv,
                                                 on='EndDate', how='left')
        cum_return = fund_cumulative_return_unitnv.merge(class_return, on='EndDate', how='left')
        fund_drawdown_unitnv = pd.merge(fund_drawdown_unitnv,
                                        index_drawdown_unitnv,
                                        on='EndDate', how='left')
        drawdowns = fund_drawdown_unitnv.merge(class_return_drawdown, on='EndDate', how='left')

        cum_return = cum_return.ffill()
        fund_cumulative_nv_unitnv = fund_cumulative_nv_unitnv.ffill()
        drawdowns = drawdowns.ffill()

        share_info = get_fund_share_info(fund_innercode, start_date, end_date)
        if share_info is not None:
            share_paydates = share_info.EndDate.tolist()
            aligned_paydates = []
            for share_paydate in share_paydates:
                paydate = fund_cumulative_return_unitnv[
                        fund_cumulative_return_unitnv['EndDate'] >= share_paydate]['EndDate'].iloc[0]
                aligned_paydates.append(paydate)
            share_info['EndDate'] = aligned_paydates
        else:
            share_info = pd.DataFrame()
        manager_change_info = get_manager_change_info(fund_innercode, start_date, end_date)
        fund_change_info = get_fund_change_info(fund_innercode, start_date, end_date)
        fund_performance = {'cumulative_return_unitnv': cum_return,
                            'cumulative_nv_unitnv': fund_cumulative_nv_unitnv,
                            'drawdown_unitnv': drawdowns,
                            'share_info': share_info,
                            'manager_change_info': manager_change_info,
                            'fund_change_info': fund_change_info}
    else:
        fund_performance = pd.DataFrame()
    return fund_performance


def get_ci_return_aligned_index_return(index_code, start_date, end_date, ci_unitnv_and_return, original_need=0):
    index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
    if not index_price.empty:
        index_price['log_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
        index_return = index_price.fillna(0)
    else:
        index_return = pd.DataFrame(columns=['EndDate', 'close', 'log_return'])

    if not index_return.empty:
        index_return_aligned_with_unitnv = get_index_return_aligned_with_fund_date(
            ci_unitnv_and_return, index_return)
        index_cumulative_nv_and_return_aligned_with_unitnv = get_cumulative_nv_and_return(
            index_return_aligned_with_unitnv, 'index')
        index_cumulative_return_aligned_with_unitnv = index_cumulative_nv_and_return_aligned_with_unitnv[
            ['EndDate', 'cumulative_return']].rename(columns={'cumulative_return': index_code})
        index_drawdown_aligned_with_unitnv = get_dynamic_drawdown(index_return_aligned_with_unitnv, 'index')
        index_drawdown_aligned_with_unitnv = index_drawdown_aligned_with_unitnv.rename(
            columns={'drawdown': index_code})
    else:
        index_cumulative_return_aligned_with_unitnv = pd.DataFrame(columns=['EndDate', index_code])
        index_drawdown_aligned_with_unitnv = pd.DataFrame(columns=['EndDate', index_code])
    if original_need:
        return index_return, index_cumulative_return_aligned_with_unitnv
    return index_cumulative_return_aligned_with_unitnv, index_drawdown_aligned_with_unitnv


#自定义指数-业绩走势接口
def get_ci_historical_performance(request_id, type, index_id, index_type, index_code, start_date, end_date):
    return_list = ['unitnv_return']
    cumreturn_list = ['unitnv_cumulative_return']
    cumnv_list = ['unitnv_cumulative_nv']
    cumnv_list_original = ['UnitNV']
    drawdown_list = ['unitnv_drawdown']
    query = """
    select end_date
    from SHZQ_CustomIndex_NV
    where index_id = '%s'
    and end_date < '%s'
    order by end_date desc 
    limit 1
    """ % (index_id, start_date)
    last_nv_date = pd.read_sql(query, DbUtil.get_conn('jywinnet'))

    if not last_nv_date.empty:
        start_date = last_nv_date['end_date'].iloc[0]
    ci_unitnv_and_return = get_ci_historical_nv_and_return(index_id, start_date, end_date, 1)
    ci_unitnv_and_return = ci_unitnv_and_return.drop_duplicates()
    ci_unitnv_and_return['EndDate'] = pd.to_datetime(ci_unitnv_and_return['EndDate'])
    if not ci_unitnv_and_return.empty:
        start = ci_unitnv_and_return['EndDate'].iloc[0]
        ci_unitnv_and_return.loc[ci_unitnv_and_return['EndDate'] == start, return_list] = 0
        # ci_unitnv_and_return[cumreturn_list] = np.exp(ci_unitnv_and_return[return_list].cumsum().astype('float')) - 1
        ci_unitnv_and_return[cumreturn_list] = (1 + ci_unitnv_and_return[return_list]).cumprod() - 1
        ci_cumulative_unitnv_and_return = ci_unitnv_and_return.drop(columns=return_list, axis=1)
        ci_cumulative_nv_unitnv = ci_cumulative_unitnv_and_return[
            ['EndDate'] + cumnv_list_original].rename(columns=dict(zip(cumnv_list_original, cumnv_list)))
        ci_cumulative_return_unitnv = ci_cumulative_unitnv_and_return[['EndDate'] + cumreturn_list]

        gr = ci_unitnv_and_return[['EndDate'] + return_list]
        gr = gr.set_index('EndDate')
        gr = gr.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(gr.cumsum())
        underwater = gr.cumsum() - running_max
        if len(underwater) > 1:
            underwater = np.exp(underwater) - 1
        underwater = underwater.reset_index()
        ci_drawdown_unitnv = underwater.rename(columns=dict(zip(return_list, drawdown_list)))

        index_cumulative_return_unitnv, index_drawdown_unitnv = get_ci_return_aligned_index_return(
            index_code, start, end_date, ci_unitnv_and_return)

        if index_type == '1':
            sql = f'''
            select distinct secu_code from custom_index_component
            where index_id = '{index_id}' and adjust_date <= '{end_date}'
            '''
            index_codes = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
            for secu_code in index_codes.loc[index_codes['secu_code'] != index_code, 'secu_code'].drop_duplicates().tolist():
                df_index_cumulative_return_unitnv, df_index_drawdown_unitnv = get_ci_return_aligned_index_return(
                    secu_code, start, end_date, ci_unitnv_and_return)
                index_cumulative_return_unitnv = pd.merge(index_cumulative_return_unitnv,
                                                          df_index_cumulative_return_unitnv,
                                                          on='EndDate', how='left')
                index_drawdown_unitnv = pd.merge(index_drawdown_unitnv,
                                                 df_index_drawdown_unitnv,
                                                 on='EndDate', how='left')

            if index_code in index_cumulative_return_unitnv.columns:
                cols = [col for col in index_cumulative_return_unitnv.columns if col != index_code] + [index_code]
                index_cumulative_return_unitnv = index_cumulative_return_unitnv[cols]

            if index_code in index_drawdown_unitnv.columns:
                cols = [col for col in index_drawdown_unitnv.columns if col != index_code] + [index_code]
                index_drawdown_unitnv = index_drawdown_unitnv[cols]

        ci_cumulative_return_unitnv = pd.merge(ci_cumulative_return_unitnv,
                                               index_cumulative_return_unitnv,
                                               on='EndDate', how='left')

        ci_drawdown_unitnv = pd.merge(ci_drawdown_unitnv, index_drawdown_unitnv, on='EndDate', how='left')

        cum_return = ci_cumulative_return_unitnv.ffill()
        ci_cumulative_nv_unitnv = ci_cumulative_nv_unitnv.ffill()
        drawdowns = ci_drawdown_unitnv.ffill()

        if index_type == '1' and index_code in index_codes['secu_code'].values:
            index_type = index_codes['secu_code'].astype(str).tolist()
        elif index_type == '1' and index_code not in index_codes['secu_code'].values:
            index_type = index_codes['secu_code'].astype(str).tolist()
            index_type.append(index_code)
        else:
            index_type = []
        ci_performance = {'index_type': index_type,
                          'cumulative_return_unitnv': cum_return,
                          'cumulative_nv_unitnv': ci_cumulative_nv_unitnv,
                          'drawdown_unitnv': drawdowns}
    else:
        ci_performance = pd.DataFrame()
    return ci_performance


#指数专区-业绩走势接口
def get_index_historical_performance(request_id, type, index_id, index_code, start_date, end_date):
    return_list = ['unitnv_return']
    cumreturn_list = ['unitnv_cumulative_return']
    cumnv_list = ['unitnv_cumulative_nv']
    cumnv_list_original = ['UnitNV']
    drawdown_list = ['unitnv_drawdown']
    query = """
    select end_date
    from index_daily_quote
    where index_code = '%s'
    and end_date <= '%s'
    order by end_date desc 
    limit 1
    """ % (index_id, start_date)
    last_nv_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    if not last_nv_date.empty:
        start_date = last_nv_date['end_date'].iloc[0]
    ci_unitnv_and_return = get_ci_historical_nv_and_return(index_id, start_date, end_date, 0)
    ci_unitnv_and_return = ci_unitnv_and_return.drop_duplicates()
    ci_unitnv_and_return['EndDate'] = pd.to_datetime(ci_unitnv_and_return['EndDate'])
    if not ci_unitnv_and_return.empty:
        start = ci_unitnv_and_return['EndDate'].iloc[0]
        ci_unitnv_and_return.loc[ci_unitnv_and_return['EndDate'] == start, return_list] = 0
        ci_unitnv_and_return[cumreturn_list] = (1 + ci_unitnv_and_return[return_list]).cumprod() - 1
        ci_cumulative_unitnv_and_return = ci_unitnv_and_return.drop(columns=return_list, axis=1)
        ci_cumulative_nv_unitnv = ci_cumulative_unitnv_and_return[
            ['EndDate'] + cumnv_list_original].rename(columns=dict(zip(cumnv_list_original, cumnv_list)))
        ci_cumulative_return_unitnv = ci_cumulative_unitnv_and_return[['EndDate'] + cumreturn_list]

        gr = ci_unitnv_and_return[['EndDate'] + return_list]
        gr = gr.set_index('EndDate')
        gr = gr.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(gr.cumsum())
        underwater = gr.cumsum() - running_max
        if len(underwater) > 1:
            underwater = np.exp(underwater) - 1
        underwater = underwater.reset_index()
        ci_drawdown_unitnv = underwater.rename(columns=dict(zip(return_list, drawdown_list)))

        index_cumulative_return_unitnv, index_drawdown_unitnv = get_ci_return_aligned_index_return(
            index_code, start, end_date, ci_unitnv_and_return)

        ci_cumulative_return_unitnv = pd.merge(ci_cumulative_return_unitnv,
                                               index_cumulative_return_unitnv,
                                               on='EndDate', how='left')

        ci_drawdown_unitnv = pd.merge(ci_drawdown_unitnv, index_drawdown_unitnv, on='EndDate', how='left')

        cum_return = ci_cumulative_return_unitnv.ffill()
        ci_cumulative_nv_unitnv = ci_cumulative_nv_unitnv.ffill()
        drawdowns = ci_drawdown_unitnv.ffill()

        ci_performance = {'cumulative_return_unitnv': cum_return,
                          'cumulative_nv_unitnv': ci_cumulative_nv_unitnv,
                          'drawdown_unitnv': drawdowns}
    else:
        ci_performance = pd.DataFrame()
    return ci_performance


def get_fund_change_info(fund_innercode, start, end):
    change_dates = get_fund_change_date(fund_innercode)
    change_dates = change_dates[(change_dates['StartDate'] >= start) & (change_dates['StartDate'] <= end)]
    change_dates['StartDate'] = change_dates['StartDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
    change_dates = change_dates['StartDate'].tolist()

    return {'change_dates': change_dates}


def get_kind_codes(code):
    query = """select InnerCode from fund_type_orig where first_class_type = (
    select first_class_type from fund_type_orig where InnerCode = (
    select MainCode from fund_information where InnerCode = {code}))""".format(code=code)
    codes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['InnerCode'].to_list()
    return codes


def get_kind_returns(request_id, type, init=False):
    first_classes = get_third_class_type_category()
    first_class = first_classes['fund_type'].tolist()
    # first_class = ['股票型', '混合型', '债券型', '指数型', 'FOF',
    #                'QDII', '短期理财债券基金', '货币市场基金', 'REITs']
    # class_name_code = {'股票型': 1, '混合型': 2, '债券型': 3, '指数型': 6, 'FOF': 9,
    #                    'QDII': 5, '短期理财债券基金': 8, '货币市场基金': 4, 'REITs': 12}
    class_name_code = first_classes['class_code'].tolist()
    nv_list = ['UnitNV', 'UnitNVRestored', 'AccumulatedUnitNV']
    return_list = ['unit_return', 'cum_return', 'complex_return']
    tradingdays = get_period_tradingdays('2000-01-01', pd.datetime.today())
    for i in np.arange(len(first_class)):
        logger.info(i)
        class_type = first_class[i]
        class_code = class_name_code[i]
        query = """select max(TradingDay) max_date from fund_class_index where class_type = '{i}'
        """.format(i=class_type)
        max_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).dropna()
        if not max_date.empty:
            max_date = max_date['max_date'].iloc[0]
        else:
            max_date = []
        dates = pd.date_range('2000-01-01', pd.datetime.today(), freq='D')
        if max_date == [] or init:
            max_date = pd.to_datetime('2000-01-01')
            dates = dates[dates > max_date]
        else:
            dates = dates[dates > max_date]
        query = """select innercode InnerCode from fund_type_orig where third_class_type = '{i}'""".format(i=class_type)
        codes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['InnerCode'].to_list()
        if len(codes) == 0:
            continue
        for j in range(len(dates) + 1):
            if len(dates) > 0:
                if j == 0:
                    start = max_date - pd.DateOffset(days=7)
                    end = dates[j]
                elif j < len(dates):
                    start = end - pd.DateOffset(days=7)
                    end = dates[j]
                else:
                    start = end - pd.DateOffset(days=7)
                    end = pd.datetime.today()
            else:
                start = max_date - pd.DateOffset(days=7)
                end = pd.datetime.today()
            logger.info(end)
            query1 = """select innercode InnerCode, end_date TradingDay, exp(unitnv_log_return)-1 as unit_return, 
            exp(complex_log_return)-1 as complex_return
            from mf_return
            where innercode in ({codes}) and end_date >= '{start}' and end_date < '{end}'""".format(
                codes=str(codes)[1:-1], start=start, end=end)
            query2 = """select innercode InnerCode, end_date TradingDay, exp(accuunitnv_log_return)-1 as cum_return
            from mf_accuunit_return
            where innercode in ({codes}) and end_date >= '{start}' and end_date < '{end}'""".format(
                codes=str(codes)[1:-1], start=start, end=end)
            while True:
                try:
                    complex_data = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
                    break
                except:
                    continue
            while True:
                try:
                    cum_data = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
                    break
                except:
                    continue
            nv_data = complex_data.merge(cum_data, on=['InnerCode', 'TradingDay'], how='inner')
            nv_data = nv_data.dropna(subset=['unit_return', 'cum_return', 'complex_return'], axis=0)
            logger.info('length of return data: %s' % (len(nv_data)))
            if nv_data.empty:
                continue
            nv_data = nv_data.sort_values(['InnerCode', 'TradingDay'])
            # nv_data[return_list] = nv_data.groupby('InnerCode')[nv_list].apply(lambda x: x / x.shift(1) - 1)
            class_return = nv_data.groupby('TradingDay')[['unit_return', 'cum_return', 'complex_return']].mean()
            class_return['class_type'] = class_type
            class_return['class_code'] = class_code
            class_return = class_return.reset_index().dropna()
            period = tradingdays[(tradingdays['TradingDay'] >= start + pd.DateOffset(days=1))
                                 & (tradingdays['TradingDay'] <= end)]
            class_return = period.merge(class_return, on='TradingDay', how='inner')

            if class_return.empty:
                continue
            DbHandleUtil.save('fund_class_index', class_return, 'zhijunfund',
                              ext_sql="""delete from fund_class_index 
                                     where class_code in (151010, 121010)""")
    return 'success'


def sync_hist_get_kind_returns():
    get_kind_returns('request_id', 'type', init=True)


def get_class_return(fund, start, end):
    return_list = ['unit_return', 'cum_return', 'complex_return']
    class_return_list = ['class_unit_return', 'class_cum_return', 'class_complex_return']
    query = """select third_class_type from fund_type_orig where InnerCode = {fund}""".format(fund=fund)
    class_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).drop_duplicates()
    if class_type.empty:
        return pd.DataFrame(columns=['EndDate'] + class_return_list)
    class_type = class_type['third_class_type'].iloc[0]
    query = """select TradingDay EndDate, unit_return + 1 unit_return, cum_return + 1 cum_return,
    complex_return + 1 complex_return from fund_class_index where TradingDay >= '{start}'
    and TradingDay <= '{end}' and class_type = '{class_type}'""".format(start=start, end=end, class_type=class_type)
    class_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    class_return.loc[class_return['EndDate'] == start, return_list] = 1
    class_return = (class_return.set_index('EndDate').cumprod() - 1).reset_index()
    class_return = class_return.rename(columns=dict(zip(return_list, class_return_list)))
    return class_return


def get_manager_change_info(fund, start, end):
    start, end = pd.to_datetime(start), pd.to_datetime(end)
    time_manager = get_fund_manager(fund)
    times = list(time_manager.keys())
    times = sorted(times)
    replace_all = {}
    replace_part = {}
    j, k = 0, 0
    for i in range(len(times)):
        time = times[i]
        if i == 0:
            time0 = time
        if i > 0:
            manager = time_manager[time]
            manager0 = time_manager[time0]
            old_manager = set(manager) & set(manager0)
            time0 = time
            if (time < start) | (time > end):
                continue
            if len(old_manager) == 0:
                replace_all[j] = time.strftime('%Y-%m-%d')
                j += 1
            else:
                replace_part[k] = time.strftime('%Y-%m-%d')
                k += 1
    return {'all': replace_all, 'part': replace_part}


def get_fund_manager(fund):
    query = """select PersonalCode, AccessionDate BeginDate, DimissionDate EndDate
    from MF_FundManagerNew where InnerCode = %s and PostName = 1 order by AccessionDate""" % fund
    fund_manager = pd.read_sql(query, DbUtil.get_conn('jydb'))
    all_time = fund_manager['BeginDate'].append(fund_manager['EndDate'])
    all_time = all_time.drop_duplicates().sort_values().dropna().to_list()
    time_manager = {}
    fund_manager['count'] = 0
    fund_manager['EndDate'] = fund_manager['EndDate'].fillna(pd.datetime.today())
    for time in all_time:
        fund_manager.loc[(fund_manager['BeginDate'] <= time) & (fund_manager['EndDate'] > time), 'count'] = 1
        time_fund_manager = fund_manager[fund_manager['count'] == 1]
        time_manager[time] = time_fund_manager['PersonalCode'].to_list()
        fund_manager['count'] = 0
    return time_manager


def get_nv_return_table(request_id, type, fund_innercode, start_date, end_date, pagenum, num):
    if (len(start_date) == 0) | (len(end_date) == 0):
        return {}
    return_list = ['complex_return']
    nv_list = ['unitnv_cumulative_nv', 'accuunitnv_cumulative_nv', 'complexnv_cumulative_nv']
    nv_list_original = ['UnitNV', 'AccuUnitNV', 'ComplexNV']
    fund_innercodes = get_all_InnerCodes(fund_innercode)
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    if len(fund_innercodes) == 0:
        return pd.DataFrame()
    # query = """
    # SELECT InnerCode, EndDate, UnitNV, AccuUnitNV, ComplexNV, EXP(complex_log_return) - 1 complex_return
    # FROM zhijunfund.mutual_fund_ret_new WHERE InnerCode in ({InnerCode}) AND EndDate >= '{start_date}'
    # AND EndDate <= '{end_date}' order by EndDate desc
    # """.format(InnerCode=','.join(str(i) for i in fund_innercodes),
    #            start_date=start_date, end_date=end_date)
    # fund_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn())
    fund_nv_and_return_period = get_fund_original_nvs(fund_secucode, start_date, end_date)
    fund_accuunitnvs = get_fund_accuunitnvs(fund_secucode, start_date, end_date)
    fund_nv_and_return_period = pd.merge(fund_nv_and_return_period, fund_accuunitnvs, on=['SecuCode', 'EndDate'], how='left')
    fund_nv_return = fund_nv_and_return_period.copy()
    all_num = len(fund_nv_and_return_period)
    if fund_nv_and_return_period.empty:
        return {}
    # InnerCodes = fund_nv_and_return_period['InnerCode'].drop_duplicates().to_list()
    # fund_nv_return = pd.DataFrame()
    # for i in range(len(InnerCodes)):
    #     code = InnerCodes[i]
    #     if i > 1:
    #         fund_i = fund_nv_and_return_period[fund_nv_and_return_period['InnerCode'] == code]
    #         fund_i['complex_return'].iloc[0] = fund_i['ComplexNV'].iloc[0] / fund_j['ComplexNV'].iloc[-1] - 1
    #         fund_i['ComplexNV'] = fund_i['ComplexNV'] * (fund_j['ComplexNV'].iloc[-1] / fund_j['UnitNV'].iloc[-1])
    #         fund_j = fund_i
    #     else:
    #         fund_j = fund_nv_and_return_period[fund_nv_and_return_period['InnerCode'] == code]
    #     fund_nv_return = fund_nv_return.append(fund_j)
    fund_nv_return = fund_nv_return.rename(columns=dict(zip(nv_list_original, nv_list)))
    fund_nv_return = fund_nv_return[['EndDate'] + nv_list + return_list]
    fund_nv_return_page = fund_nv_return.iloc[pagenum * (num - 1): pagenum * num]
    return {'nv_return_table': fund_nv_return_page, 'all_num': all_num, 'all_nv_return_table': fund_nv_return}


def get_fund_historical_nv_and_return(fund_innercode, start_date, end_date):
    return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    nv_list = ['UnitNV', 'AccuUnitNV', 'ComplexNV']
    fund_innercodes = get_all_InnerCodes(fund_innercode)
    if len(fund_innercodes) == 0:
        return pd.DataFrame()
    query = """
    SELECT innercode InnerCode, end_date EndDate, unitnv UnitNV, complexnv ComplexNV, unitnv_log_return,
      complex_log_return FROM mf_return
    WHERE innercode in ({InnerCodes}) AND end_date >= '{start_date}' AND end_date <= '{end_date}'
    order by end_date asc""".format(InnerCodes=','.join(str(i) for i in fund_innercodes),
                                   start_date=start_date, end_date=end_date)
    fund_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        SELECT innercode InnerCode, end_date EndDate, accuunitnv AccuUnitNV, 
          accuunitnv_log_return FROM mf_accuunit_return
        WHERE innercode in ({InnerCodes}) AND end_date >= '{start_date}' AND end_date <= '{end_date}'
        order by end_date asc""".format(InnerCodes=','.join(str(i) for i in fund_innercodes),
                                        start_date=start_date, end_date=end_date)
    fund_accuuitnv_and_return_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_nv_and_return_period = pd.merge(fund_nv_and_return_period, fund_accuuitnv_and_return_period,
                                         on=['InnerCode', 'EndDate'], how='left')
    fund_nv_and_return_period = fund_nv_and_return_period.drop_duplicates(subset='EndDate')
    if fund_nv_and_return_period.empty:
        return pd.DataFrame()
    InnerCodes = fund_nv_and_return_period[['InnerCode']].drop_duplicates()['InnerCode'].to_list()
    fund_nv_and_return = pd.DataFrame()
    for i in range(len(InnerCodes)):
        code = InnerCodes[i]
        if i > 1:
            fund_i = fund_nv_and_return_period[fund_nv_and_return_period['InnerCode'] == code]
            fund_i[return_list].iloc[0] = np.log(fund_i[nv_list].iloc[0] / fund_j[nv_list].iloc[-1])
            fund_i['ComplexNV'] = fund_i['ComplexNV'] * (fund_j['ComplexNV'].iloc[-1] / fund_j['UnitNV'].iloc[-1])
            fund_j = fund_i
        else:
            fund_j = fund_nv_and_return_period[fund_nv_and_return_period['InnerCode'] == code]
        fund_nv_and_return = fund_nv_and_return.append(fund_j)
    q = """select min(TradingDate) d from QT_TradingDayNew where TradingDate >= '{s}'""".format(s=start_date)
    start0 = pd.read_sql(q, DbUtil.get_conn('jydb'))
    if start0.empty:
        start = fund_nv_and_return['EndDate'].min()
    else:
        start = start0.iloc[0]['d']
    fund_nv_and_return.loc[fund_nv_and_return['EndDate'] == start, 'complex_log_return'] = 0
    fund_nv_and_return = fund_nv_and_return.dropna(subset=['complex_log_return'])
    fund_nv_and_return = fund_nv_and_return[['EndDate'] + nv_list + return_list]
    return fund_nv_and_return


def get_ci_historical_nv_and_return(index_id, start_date, end_date, if_ci):
    return_list = ['unitnv_return']
    nv_list = ['UnitNV']
    if len(index_id) == 0:
        return pd.DataFrame()
    if if_ci == 1:
        query = """
        SELECT index_id InnerCode, end_date EndDate, nv UnitNV, growth_rate unitnv_return FROM SHZQ_CustomIndex_NV
        WHERE index_id = '{index_id}' AND end_date >= '{start_date}' AND end_date <= '{end_date}'
        order by end_date asc""".format(index_id=index_id, start_date=start_date, end_date=end_date)
        ci_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    else:
        query = """
        SELECT index_code InnerCode, end_date EndDate, close UnitNV, growth_rate unitnv_return FROM index_daily_quote
        WHERE index_code = '{index_id}' AND end_date >= '{start_date}' AND end_date <= '{end_date}'
        order by end_date asc""".format(index_id=index_id, start_date=start_date, end_date=end_date)
        ci_nv_and_return_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    ci_nv_and_return_period = ci_nv_and_return_period.drop_duplicates(subset='EndDate')
    if ci_nv_and_return_period.empty:
        return pd.DataFrame()
    InnerCodes = ci_nv_and_return_period[['InnerCode']].drop_duplicates()['InnerCode'].to_list()
    ci_nv_and_return = pd.DataFrame()
    for i in range(len(InnerCodes)):
        code = InnerCodes[i]
        if i > 1:
            fund_i = ci_nv_and_return_period[ci_nv_and_return_period['InnerCode'] == code]
            fund_i[return_list].iloc[0] = np.log(fund_i[nv_list].iloc[0] / fund_j[nv_list].iloc[-1])
            fund_j = fund_i
        else:
            fund_j = ci_nv_and_return_period[ci_nv_and_return_period['InnerCode'] == code]
        ci_nv_and_return = ci_nv_and_return.append(fund_j)

    ci_nv_and_return = ci_nv_and_return[['EndDate'] + nv_list + return_list]
    return ci_nv_and_return


def get_last_tradingday(date):
    query = """
        SELECT max(TradingDate) as EndDate
        FROM QT_TradingDayNew
        WHERE IfTradingDay = 1
        AND SecuMarket = 83
        AND TradingDate < '{EndDate}'
        """.format(EndDate=date)
    last_tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return last_tradingday


def get_cumulative_nv_and_return(asset_return, asset_type):
    if asset_type == 'fund':
        cumreturn_list = ['unitnv_cumulative_return', 'accuunitnv_cumulative_return', 'complexnv_cumulative_return']
        return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
    else:
        cumreturn_list = ['cumulative_return']
        return_list = ['log_return']
    asset_return[cumreturn_list] = np.exp(asset_return[return_list].cumsum().astype('float')) - 1
    cumulative_nv_and_return = asset_return.drop(columns=return_list, axis=1)
    return cumulative_nv_and_return


def get_dynamic_drawdown(assets_return, asset_type):
    asset_return = assets_return.copy()
    if asset_type == 'fund':
        return_list = ['unitnv_log_return', 'accuunitnv_log_return', 'complex_log_return']
        drawdown_list = ['unitnv_drawdown', 'accuunitnv_drawdown', 'complexnv_drawdown']
    elif asset_type == 'index':
        return_list = ['log_return']
        drawdown_list = ['drawdown']
    elif asset_type == 'fund_index':
        return_list = ['complex_log_return', 'log_return']
        drawdown_list = ['fund', 'index']
    elif asset_type == 'portfolio':
        return_list = list(asset_return.columns[~np.isin(asset_return.columns, ['EndDate'])])
        drawdown_list = return_list
        asset_return[return_list] = np.log(asset_return[return_list].astype('float') + 1)
        asset_return[return_list] = (asset_return[return_list] - asset_return[return_list].shift(1)).fillna(0)
    elif asset_type == 'funds':
        return_list = list(asset_return.columns[~np.isin(asset_return.columns, ['EndDate'])])
        drawdown_list = return_list
    else:                 # asset_type == 'fund_monthly' & 'fund_weekly' & 'fund_daily'
        return_list = ['{asset_type}_return'.format(asset_type=asset_type)]
        drawdown_list = ['{asset_type}_drawdown'.format(asset_type=asset_type)]
    asset_return[return_list] = np.exp(asset_return[return_list]) - 1
    gr = asset_return[['EndDate'] + return_list]
    gr = gr.set_index('EndDate')
    gr = gr.dropna(axis=0, how='any')
    running_max = np.maximum.accumulate(gr.cumsum())
    underwater = gr.cumsum() - running_max
    if len(underwater) > 1:
        underwater = np.exp(underwater) - 1
    underwater = underwater.reset_index()
    underwater = underwater.rename(columns=dict(zip(return_list, drawdown_list)))
    return underwater


def get_fund_return_aligned_index_return(fund_innercode, fund_innercodes, index_code, start_date, end_date,
                                         fund_unitnv_and_return, original_need=0):
    if index_code == 'benchmark':
        index_return = get_benchmark_return(fund_innercodes, start_date, end_date)
    elif index_code == 'type_mean':
        index_return = get_class_index(fund_innercode, start_date, end_date)
    else:
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        if not index_price.empty:
            index_price['log_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
            index_return = index_price.fillna(0)
        else:
            index_return = pd.DataFrame(columns=['EndDate', 'close', 'log_return'])

    if not index_return.empty:
        index_return_aligned_with_unitnv = get_index_return_aligned_with_fund_date(
            fund_unitnv_and_return, index_return)
        index_cumulative_nv_and_return_aligned_with_unitnv = get_cumulative_nv_and_return(
            index_return_aligned_with_unitnv, 'index')
        index_cumulative_return_aligned_with_unitnv = index_cumulative_nv_and_return_aligned_with_unitnv[
            ['EndDate', 'cumulative_return']].rename(columns={'cumulative_return': index_code})
        index_drawdown_aligned_with_unitnv = get_dynamic_drawdown(index_return_aligned_with_unitnv, 'index')
        index_drawdown_aligned_with_unitnv = index_drawdown_aligned_with_unitnv.rename(columns={'drawdown': index_code})
    else:
        index_cumulative_return_aligned_with_unitnv = pd.DataFrame(columns=['EndDate', index_code])
        index_drawdown_aligned_with_unitnv = pd.DataFrame(columns=['EndDate', index_code])
    if original_need:
        return index_return, index_cumulative_return_aligned_with_unitnv
    return index_cumulative_return_aligned_with_unitnv, index_drawdown_aligned_with_unitnv


def get_index_price_from_daily_quote(index_code, start_date, end_date):
    query = """
    SELECT end_date as EndDate, close
    FROM index_daily_quote
    WHERE index_code = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def get_index_return(index_price):
    if not index_price.empty:
        index_price['log_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
        index_return = index_price.dropna()
    else:
        index_return = pd.DataFrame(columns=['EndDate', 'close', 'log_return'])
    return index_return


def get_benchmark_return(fund_innercodes, start_date, end_date):
    query = """
    SELECT EndDate, LOG(DailyBenchGR / 100 + 1) as log_return
    FROM MF_BenchmarkGrowthRate
    WHERE InnerCode in ({fund_innercodes})
    AND EndDate > '{start_date}'
    AND EndDate <= '{end_date}'
    order by EndDate asc
    """.format(fund_innercodes=','.join(str(i) for i in fund_innercodes),
               start_date=start_date, end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def get_class_index(fund_innercode, start_date, end_date):
    fund_info = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_info['SecuCode'].iloc[0]
    fund_type = get_non_end_fund_type_by_date(fund_secucode, end_date)
    if fund_type.empty:
        return pd.DataFrame()
    fund_type = fund_type['third_class_type'].iloc[0]
    query = """
    select TradingDay as EndDate, log(1 + complex_return) as log_return
    from fund_class_index
    where TradingDay >= '%s'
    and TradingDay <= '%s'
    and class_type = '%s'
    order by TradingDay asc
    """ % (start_date, end_date, fund_type)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if not data.empty:
        data = data.iloc[1:]
    return data


def get_index_return_aligned_with_fund_date(fund_return, index_return):
    index_return = index_return[['EndDate', 'log_return']]
    fund_return = fund_return[['EndDate']]
    index_return = pd.merge(index_return, fund_return,
                            on='EndDate', how='outer')
    index_return = index_return.sort_values(by='EndDate')
    # index_return['log_return'] = index_return['log_return'].fillna(0)

    fund_end_dates = fund_return[['EndDate']].rename(columns={'EndDate': 'fund_enddate'})
    index_return = pd.merge(index_return, fund_end_dates,
                            left_on='EndDate', right_on='fund_enddate', how='left')
    index_return['fund_enddate'] = index_return['fund_enddate'].bfill()
    index_return = index_return.dropna()
    index_return['log_return'] = index_return.groupby('fund_enddate')['log_return'].cumsum()
    index_return = index_return.drop_duplicates(subset='fund_enddate', keep='last')
    index_return = index_return.drop('EndDate', axis=1)
    index_return = index_return.rename(columns={'fund_enddate': 'EndDate'})
    return index_return


def get_fund_share_info(fund_innercode, start_date, end_date):
    query = """
    SELECT EndDate, DividendRatioBeforeTax as PayAmount
    FROM MF_Dividend
    WHERE InnerCode = {InnerCode}
    AND EndDate >= '{start_date}'
    AND EndDate <= '{end_date}'
    """.format(InnerCode=fund_innercode,
               start_date=start_date,
               end_date=end_date)
    share_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return share_info


#%%
def get_fund_period(request_id, type, fund_innercode, end_date):
    end_date = pd.to_datetime(end_date)
    fund_secucode = get_fund_secucodes([fund_innercode])
    secucode = fund_secucode['SecuCode'].iloc[0]
    fund_type = get_non_end_fund_type_by_date(secucode, end_date)
    if fund_type.empty:
        return pd.DataFrame()
    fund_type_by_date = fund_type['third_class_type'].iloc[0]
    if fund_type_by_date in ['货币市场基金', '短期理财债券基金']:
        periods = cumulative_return_curve_time_period(fund_innercode, end_date)
        return periods
    fund_start_date = fund_secucode['StartDate'].iloc[0]
    df = get_fund_ret_by_fund(secucode)
    df = df[(df['end_date'] >= fund_start_date) & (df['end_date'] <= end_date)]
    if df.empty:
        return {}
    nv_start_date = df['end_date'].iloc[0]

    start_date = max(nv_start_date, fund_start_date) # + relativedelta(days=1)
    end_date = df['end_date'].iloc[-1]
    change_dates = get_fund_change_date(fund_innercode)
    change_dates = change_dates['StartDate'].apply(lambda x: x.strftime('%Y-%m-%d')).tolist()
    year_start = max(pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
    ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
    fund_periods = pd.DataFrame({
            'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                            'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
            'start_date': [start_date, year_start, one_month, three_month, six_month,
                           one_year, three_years, five_years, seven_years, ten_years],
            'end_date': [end_date] * 10})
    periods = {'fund_period': fund_periods,
               'change_dates': change_dates}

    return periods


#自定义指数各区间
def get_ci_period(request_id, type, index_id, end_date):
    query = f"""
    select index_id, base_date StartDate from custom_index_basic_info
    where index_id = '{index_id}'
    """
    custom_index = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_start_date = custom_index['StartDate'].iloc[0]
    query = f"""
    select index_id, min(end_date) min_date, max(end_date) max_date from SHZQ_CustomIndex_NV
    where index_id = '{index_id}' and end_date >= '{index_start_date}' and end_date <= '{end_date}'
    """
    df = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    if df.empty:
        return {}
    nv_start_date = df['min_date'].iloc[0]

    start_date = max(nv_start_date, index_start_date) + relativedelta(days=1)
    end_date = df['max_date'].iloc[0]
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)

    year_start = max(pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
    ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
    custom_index_periods = pd.DataFrame({
            'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                            'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
            'start_date': [start_date, year_start, one_month, three_month, six_month,
                           one_year, three_years, five_years, seven_years, ten_years],
            'end_date': [end_date] * 10})
    periods = {'ci_period': custom_index_periods}

    return periods


#指数专区-指数各区间
def get_index_period(request_id, type, index_id, end_date):
    query = f"""
    select a.SecuCode index_id, b.BaseDate StartDate from SecuMain a
    join LC_IndexBasicInfo b on a.InnerCode = b.IndexCode
    where a.SecuCode = '{index_id}'
    """
    index = pd.read_sql(query, DbUtil.get_conn('jydb'))
    index_start_date = index['StartDate'].iloc[0]
    if index_start_date is None:
        query = f"""
        select index_code index_id, min(end_date) min_date, max(end_date) max_date from index_daily_quote
        where index_code = '{index_id}' and end_date <= '{end_date}'
        """
    else:
        query = f"""
        select index_code index_id, '{index_start_date}' as min_date, max(end_date) max_date from index_daily_quote
        where index_code = '{index_id}' and end_date >= '{index_start_date}' and end_date <= '{end_date}'
        """
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if df.empty:
        return {}
    nv_start_date = df['min_date'].iloc[0]
    nv_start_date = pd.to_datetime(nv_start_date)

    if index_start_date is None:
        # start_date = nv_start_date + relativedelta(days=1)
        start_date = nv_start_date
    else:
        # start_date = max(nv_start_date, index_start_date) + relativedelta(days=1)
        start_date = max(nv_start_date, index_start_date)
    end_date = df['max_date'].iloc[0]
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)

    year_start = max(pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0)), start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
    ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
    index_periods = pd.DataFrame({
            'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                            'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
            'start_date': [start_date, year_start, one_month, three_month, six_month,
                           one_year, three_years, five_years, seven_years, ten_years],
            'end_date': [end_date] * 10})
    periods = {'ci_period': index_periods}

    return periods


def get_fund_return_whole_period(fund_innercode):
    query = """
    select LastInnerCode InnerCode from fund_change_new where InnerCode = {InnerCode} and IfJoin in (1, 2)
    union (select InnerCode from fund_information where InnerCode = {InnerCode})
    """.format(InnerCode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_innercodes = fund_innercodes['InnerCode'].to_list()
    query = """
    SELECT min(end_date) as start_date, max(end_date) as end_date
    FROM mf_return WHERE innercode in ({InnerCode})
    """.format(InnerCode=','.join(str(i) for i in fund_innercodes))
    fund_return_whole_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_return_whole_period


def get_all_InnerCodes(fund_innercode):
    query = """
    select LastInnerCode InnerCode from fund_change_new where InnerCode = {InnerCode} and IfJoin in (1, 2)
    union (select InnerCode from fund_information where InnerCode = {InnerCode})
    """.format(InnerCode=fund_innercode)
    fund_innercodes = pd.read_sql(query, DbUtil.get_conn())
    fund_innercodes = fund_innercodes['InnerCode'].to_list()
    return fund_innercodes


def get_period_tradingdays(start_date, end_date, if_hk=0):
    if if_hk:
        SecuMarket = [83, 72]
    else:
        SecuMarket = [83]
    query = """
    SELECT distinct TradingDate TradingDay
    FROM QT_TradingDayNew
    WHERE IfTradingDay = 1
    AND SecuMarket in ({SecuMarket})
    AND TradingDate >= '{start_date}'
    AND TradingDate <= '{end_date}'
    order by TradingDate asc
    """.format(SecuMarket=','.join(str(m) for m in SecuMarket),
               start_date=start_date, end_date=end_date)
    tradingdays = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return tradingdays



def get_fund_return_data_new_1(fund_innercode):
    try:
        query = """
                select * from zhijunfund.presave_interval_return_rank where end_date = (select max(end_date) from
                zhijunfund.presave_interval_return_rank) and innercode ='{fund_innercodes}'
                """.format(fund_innercodes=fund_innercode)
        class_data = pd.read_sql(query, DbUtil.get_conn())
        first_type = class_data['first_class_type']
        first_type = first_type[0]
        second_type = class_data['second_class_type']
        second_type = second_type[0]

        query = """
            select * from zhijunfund.presave_interval_return_rank where end_date = (select max(end_date) from
            zhijunfund.presave_interval_return_rank) and first_class_type='{first_type}'
            """.format(first_type=first_type)
        return_class_data = pd.read_sql(query, DbUtil.get_conn())
        fund_return_data = return_class_data[return_class_data['innercode'] == fund_innercode]

        query = """
            select * from zhijunfund.presave_maximum_drawdown_rank where first_class_type='{first_type}'
            """.format(first_type=first_type)
        maxdraw_class_data = pd.read_sql(query, DbUtil.get_conn())
        fund_maxdraw_data = maxdraw_class_data[maxdraw_class_data['innercode'] == fund_innercode]
        s_2 = " "
        if not fund_return_data["interval_return_60"].isnull().any():
            time_interval = "interval_return_60"
            s_2 += "近5年，"
            fund_return = fund_return_data['interval_return_60']
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_60']
            draw_interval = ['maximum_drawdown_60']
            C = "_60"
        elif not fund_return_data['interval_return_36'].isnull().any():
            fund_return = fund_return_data['interval_return_36']
            s_2 += "近3年，"
            time_interval = "interval_return_36"
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_36']
            draw_interval = ['maximum_drawdown_36']
            C = "_36"
        elif not fund_return_data['interval_return_12'].isnull().any():
            fund_return = fund_return_data['interval_return_12']
            s_2 += "近1年，"
            time_interval = "interval_return_12"
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_12']
            draw_interval = ['maximum_drawdown_12']
            C = "_12"
        elif not fund_return_data['interval_return_6'].isnull().any():
            fund_return = fund_return_data['interval_return_6']
            s_2 += "近6个月，"
            time_interval = "interval_return_6"
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_6']
            draw_interval = ['maximum_drawdown_6']
            C = "_6"
        elif not fund_return_data['interval_return_3'].isnull().any():
            fund_return = fund_return_data['interval_return_3']
            s_2 += "近3个月，"
            time_interval = "interval_return_3"
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_3']
            draw_interval = ['maximum_drawdown_3']
            C = "_3"
        else:
            fund_return = fund_return_data['interval_return_1']
            s_2 += "近1个月，"
            time_interval = "interval_return_1"
            fund_maxdraw = fund_maxdraw_data['maximum_drawdown_1']
            draw_interval = ['maximum_drawdown_1']
            C = "_1"

        A = "rank"
        E = "_all_num"
        if first_type == "混合型" or first_type == "债券型":
            fund_class_return = return_class_data[return_class_data['second_class_type'] == second_type]
            fund_class_return = fund_class_return[time_interval] + 1
            fund_class_return = fund_class_return.dropna()
            fund_class_return_num = fund_class_return.mean() - 1
            fund_class_maxdraw = maxdraw_class_data[maxdraw_class_data['second_class_type'] == second_type]
            fund_class_maxdraw = fund_class_maxdraw[draw_interval].dropna()
            fund_class_maxdraw = fund_class_maxdraw.mean()
            B = "2"
        else:
            fund_class_return = return_class_data[return_class_data['first_class_type'] == first_type]
            fund_class_return = fund_class_return[time_interval] + 1
            fund_class_return = fund_class_return.dropna()
            fund_class_return_num = fund_class_return.mean() - 1
            fund_class_maxdraw = maxdraw_class_data[maxdraw_class_data['first_class_type'] == first_type]
            fund_class_maxdraw = fund_class_maxdraw[draw_interval].dropna()
            fund_class_maxdraw = fund_class_maxdraw.mean()
            B = "1"



        # 收益排名

        D = A + B + C
        F = A + B + E + C
        fund_return_rank = fund_return_data[D]
        fund_return_rank = fund_return_rank.reset_index(drop=True)
        all_num_1 = fund_return_data[F]
        all_num_1 = all_num_1.reset_index(drop=True)
        fund_return_rank = fund_return_rank[0] / all_num_1[0]
        fund_return_rank = round(fund_return_rank,2)
        fund_return_rank =int( (1-fund_return_rank)*100)
        s_4 = f"累计收益高于{fund_return_rank}%同类基金，"

        # 最大回撤排名
        fund_maxdraw_rank = fund_maxdraw_data[D]
        fund_maxdraw_rank = fund_maxdraw_rank.reset_index(drop=True)
        all_num_2 = fund_maxdraw_data[F]
        all_num_2 = all_num_2.reset_index(drop=True)
        fund_maxdraw_rank = fund_maxdraw_rank[0] / all_num_2[0]
        fund_maxdraw_rank =round(fund_maxdraw_rank,2)
        fund_maxdraw_rank=int((1-fund_maxdraw_rank)*100)
        s_5=f'最大回撤小于{fund_maxdraw_rank}%同类基金，'

        # 标准差排名
        s_6 = ""
        query = """
                select * from zhijunfund.presave_volatility_rank where first_class_type='{first_type}'
                """.format(first_type=first_type)
        std_class_data = pd.read_sql(query, DbUtil.get_conn())
        std_fund_data = std_class_data[std_class_data['innercode'] == fund_innercode]

        std_fund_rank = std_fund_data[D]
        std_fund_rank = std_fund_rank.reset_index(drop=True)
        all_num_3 = std_fund_data[F]
        all_num_3 = all_num_3.reset_index(drop=True)
        std_fund_rank = std_fund_rank[0] / all_num_3[0]
        std_fund_rank = round(std_fund_rank,2)
        std_fund_rank = int((1-std_fund_rank)*100)
        s_6=f'波动率小于{std_fund_rank}%同类基金，'

        # 夏普比率排名
        s_7 = "夏普比率位于同类"
        query = """
                    select * from zhijunfund.presave_sharpe_rank where first_class_type='{first_type}'
                    """.format(first_type=first_type)
        sharpe_class_data = pd.read_sql(query, DbUtil.get_conn())
        sharpe_fund_data = sharpe_class_data[sharpe_class_data['innercode'] == fund_innercode]

        sharpe_fund_rank = sharpe_fund_data[D]
        sharpe_fund_rank = sharpe_fund_rank.reset_index(drop=True)
        all_num_4 = sharpe_fund_data[F]
        all_num_4 = all_num_4.reset_index(drop=True)
        sharpe_fund_rank = sharpe_fund_rank[0] / all_num_4[0]
        sharpe_fund_rank = round(sharpe_fund_rank,2)
        sharpe_fund_rank = int((1-sharpe_fund_rank)*100)
        s_7 = f"夏普比率低于{sharpe_fund_rank}%同类基金。"

        return [ s_2  + s_4 + s_5 + s_6 + s_7 +'<p>'+'注：数据截止上月月底'+'</p>']

    except:
        return ""


#1 业绩走势
def get_fund_return_data_new(period,fund_innercode):
    try:
        period_list = {'since_founded': 5, 'year_start': 1, 'one_month': 1, 'three_months': 1, 'six_months': 1,
                       'one_year': 1, 'three_years': 3, 'five_years': 5}
        period = period_list[period]
        if period == 5:
            s_1 = '近5年，'
            A = '_60'
        elif period == 3:
            s_1 = '近3年，'
            A = '_36'
        else:
            s_1 = '近1年，'
            A = '_12'

        query = f"""select SecuCode
                    from fund_information
                    where InnerCode ={fund_innercode}
                                       """
        secucode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        secucode = secucode['SecuCode'].iloc[0]

        query = f"""select secucode,end_date,rank_12,rank_36,rank_60,rank_all_num_12,
                            rank_all_num_36,rank_all_num_60,fund_type
                            from mf_interval_return
                            where end_date = (select max(end_date) from mf_interval_return) 
                            and secucode ='{secucode}'
                               """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = data['fund_type'].iloc[0]
        s_t=f'相比其它{fund_type}，该基金'

        C = 'rank'
        D = '_all_num'
        E = C + A
        F = C + D + A

        # 收益排名
        fund_data = data[E][0]
        all_num = data[F][0]
        fund_return_rank = fund_data / all_num
        fund_return_rank = int((1 - fund_return_rank) * 100)
        s_2 = f'累计收益高于{fund_return_rank}%同类基金，'

        # 最大回撤
        query = f"""select secucode,end_date,rank_12,rank_36,rank_60,rank_all_num_12,
                        rank_all_num_36,rank_all_num_60
                        from mf_maximum_drawdown 
                        where end_date = (select max(end_date) from mf_maximum_drawdown)  
                        and secucode='{secucode}'
                    """
        data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        maxdraw_data = data1[E][0]
        all_num1 = data1[F][0]
        maxdraw_rank = maxdraw_data / all_num1
        maxdraw_rank = int((1 - maxdraw_rank) * 100)
        s_3 = f'最大回撤小于{maxdraw_rank}%同类基金，'

        # 波动率
        query = f"""select secucode,end_date,rank_12,rank_36,rank_60,rank_all_num_12,
                            rank_all_num_36,rank_all_num_60
                            from mf_volatility
                            where end_date = (select max(end_date) from mf_volatility)  
                            and secucode='{secucode}'
                        """
        data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        volatility_data = data2[E][0]
        all_num2 = data2[F][0]
        volatility_rank = volatility_data / all_num2
        volatility_rank = int((1 - volatility_rank) * 100)
        s_4 = f'波动率小于{volatility_rank}%同类基金，'

        # 夏普比率
        query = f"""select secucode,end_date,rank_12,rank_36,rank_60,rank_all_num_12,
                        rank_all_num_36,rank_all_num_60
                                from mf_sharpe
                                where end_date = (select max(end_date) from mf_sharpe)  
                                and secucode='{secucode}'
                            """
        data3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        sharpe_data = data3[E][0]
        all_num3 = data3[F][0]
        sharpe_rank = sharpe_data / all_num3
        sharpe_rank = int((1 - sharpe_rank) * 100)
        s_5 = f'夏普比率高于{sharpe_rank}%同类基金。'

        return [s_1 + s_t + s_2 + s_3 + s_4 + s_5]

    except:
        return ''


def get_barra_sw_industry_performance_trend(request_id, type,  start_date, end_date, period):
    if period == 'sw':
        last_date = get_last_sw_date_before_date(start_date)
        start_date = last_date['end_date'].iloc[0]
        asset_return = get_sw_return(start_date, end_date)
    else:
        last_date = get_last_barra_date_before_date(start_date)
        start_date = last_date['end_date'].iloc[0]
        asset_return = get_barra_return(start_date, end_date)
    logger.info(start_date)
    asset_return.loc[asset_return['end_date'] == start_date, 'growth_log_rate'] = 0
    asset_return['complexnv_cumulative_return'] = np.exp(asset_return.groupby('index_code')
                                                         ['growth_log_rate'].cumsum()) - 1
    cumulative_return = asset_return.drop(columns=['index_code', 'growth_log_rate'], axis=1)
    cumulative_return['end_date'] = cumulative_return['end_date'].apply(lambda x: x.strftime('%Y-%m-%d'))

    data_dict = dict(tuple(cumulative_return.groupby('index_name')))
    for x in set(cumulative_return['index_name'].tolist()):
        data_dict[x] = data_dict[x].drop(columns=['index_name', 'end_date'], axis=1)
    data_dict['end_date'] = cumulative_return[['end_date']].drop_duplicates(subset='end_date')[['end_date']]

    return data_dict


if __name__ == '__main__':
    pd.set_option('display.max_columns', None)  # 展示所有列
    secucode='000536'
    request_id =1
    type =1
    period = 'ssw'
    fund_innercode = 16593
    index_code = '000985'
    start_date = '2004-12-31'
    end_date = '2025-07-03'
    index_id = '000300'
    index_type = '1'

    df = get_index_historical_performance(request_id, type, index_id, index_code, start_date, end_date)
    # df = get_index_period(request_id, type, index_id, end_date)
    logger.info(df)
