# -*- coding: utf-8 -*-
"""
Created on Fri Mar  5 16:02:01 2021
For fund manager composite index analysis in different market scenarios
@author: shau
"""
from __future__ import division
from app.utils import *
import pandas as pd
import numpy as np
import datetime as dt
from pandas.tseries.offsets import DateOffset
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.common.log import logger


def get_shzq_market_scenarios():
    try:
        query = """
        select SceneCode,  StartDate, EndDate
        from SHZQ_MarketScene 
        where SceneCode in (10101, 10105, 10102,10103, 10104, 10201, 10202, 10301, 10302, 20101, 20103)
        and (EndDate >= '2010-01-04' or EndDate is null)
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_scenario_benchmark(start_date, end_date):
    query = """
            select distinct end_date date, index_code code, growth_rate
            from index_daily_quote
            where index_code in ('000985', '399371', '399370', '000852', '000903', 'Y00050JJ')
                and end_date between '%s' and '%s'
            order by end_date
            """ % (start_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    data.loc[data['code'] == '000985', 'code'] = 'market'
    data.loc[data['code'] == '399371', 'code'] = 'value'
    data.loc[data['code'] == '399370', 'code'] = 'growth'
    data.loc[data['code'] == '000852', 'code'] = 'small'
    data.loc[data['code'] == '000903', 'code'] = 'big'
    data.loc[data['code'] == 'Y00050JJ', 'code'] = 'bond'
    data = data.reset_index(drop=True)

    data['cumprod'] = data['growth_rate'] \
        .groupby(data.sort_values('date')['code']) \
        .apply(lambda x: (1 + x).cumprod())

    shock_datas = data[data['code'] == 'market'].replace({'market': 'shock'})
    data = data.append(shock_datas)
    shock_datas = data[data['code'] == 'market'].replace({'market': 'shock_state'})
    data = data.append(shock_datas)
    # append the column of bear-bull tag
    # 1 for bull; -1 for bear
    data['tag'] = 0  # foobar
    market_scenarios = get_shzq_market_scenarios()
    market_scenarios['EndDate'] = market_scenarios['EndDate'].fillna(pd.to_datetime(dt.date.today()))
    market_scenarios = market_scenarios.sort_values(by=['SceneCode', 'StartDate'])
    bull_scenarios = market_scenarios[market_scenarios['SceneCode'].isin([10101, 10102])].sort_values(by=['StartDate'])
    bear_scenarios = market_scenarios[market_scenarios['SceneCode'].isin([10105, 10104])].sort_values(by=['StartDate'])
    shock_up_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10102]
    shock_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10103]
    shock_down_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10104]
    big_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10201]
    small_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10202]
    value_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10301]
    growth_scenarios = market_scenarios[market_scenarios['SceneCode'] == 10302]
    bond_bull_scenarios = market_scenarios[market_scenarios['SceneCode'] == 20101]
    bond_bear_scenarios = market_scenarios[market_scenarios['SceneCode'] == 20103]

    # for i in np.arange(len(bull_scenarios)):
    #     start = bull_scenarios['StartDate'].iloc[i]
    #     end = bull_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'market') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    bull_scenarios['rank'] = np.arange(1, len(bull_scenarios)+1)
    data_market = data[data['code'] == 'market']
    df_tmp = pd.merge_asof(data_market, bull_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date', 'code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(bear_scenarios)):
    #     start = bear_scenarios['StartDate'].iloc[i]
    #     end = bear_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'market') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = -(i + 1)

    bear_scenarios['rank'] = -np.arange(1, len(bear_scenarios)+1)
    df_tmp = pd.merge_asof(data_market, bear_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date', 'code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']


    # for i in np.arange(len(big_scenarios)):
    #     start = big_scenarios['StartDate'].iloc[i]
    #     end = big_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'big') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    big_scenarios['rank'] = np.arange(1, len(big_scenarios)+1)
    data_big = data[data['code'] == 'big']
    df_tmp = pd.merge_asof(data_big, big_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(small_scenarios)):
    #     start = small_scenarios['StartDate'].iloc[i]
    #     end = small_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'small') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = -(i + 1)

    small_scenarios['rank'] = -np.arange(1, len(small_scenarios)+1)
    data_small = data[data['code'] == 'small']
    df_tmp = pd.merge_asof(data_small, small_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(value_scenarios)):
    #     start = value_scenarios['StartDate'].iloc[i]
    #     end = value_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'value') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    value_scenarios['rank'] = np.arange(1, len(value_scenarios)+1)
    data_value = data[data['code'] == 'value']
    df_tmp = pd.merge_asof(data_value, value_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(growth_scenarios)):
    #     start = growth_scenarios['StartDate'].iloc[i]
    #     end = growth_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'growth') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = -(i + 1)

    growth_scenarios['rank'] = -np.arange(1, len(growth_scenarios)+1)
    data_growth = data[data['code'] == 'growth']
    df_tmp = pd.merge_asof(data_growth, growth_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(bond_bull_scenarios)):
    #     start = bond_bull_scenarios['StartDate'].iloc[i]
    #     end = bond_bull_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'bond') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    bond_bull_scenarios['rank'] = np.arange(1, len(bond_bull_scenarios)+1)
    data_bond = data[data['code'] == 'bond']
    df_tmp = pd.merge_asof(data_bond, bond_bull_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(bond_bear_scenarios)):
    #     start = bond_bear_scenarios['StartDate'].iloc[i]
    #     end = bond_bear_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'bond') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = -(i + 1)

    bond_bear_scenarios['rank'] = -np.arange(1, len(bond_bear_scenarios)+1)
    df_tmp = pd.merge_asof(data_bond, bond_bear_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(shock_scenarios)):
    #     start = shock_scenarios['StartDate'].iloc[i]
    #     end = shock_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'shock') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    shock_scenarios['rank'] = np.arange(1, len(shock_scenarios)+1)
    data_shock = data[data['code'] == 'shock']
    df_tmp = pd.merge_asof(data_shock, shock_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(shock_up_scenarios)):
    #     start = shock_up_scenarios['StartDate'].iloc[i]
    #     end = shock_up_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'shock_state') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = i + 1

    shock_up_scenarios['rank'] = np.arange(1, len(shock_up_scenarios)+1)
    data_ss = data[data['code'] == 'shock_state']
    df_tmp = pd.merge_asof(data_ss, shock_up_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    # for i in np.arange(len(shock_down_scenarios)):
    #     start = shock_down_scenarios['StartDate'].iloc[i]
    #     end = shock_down_scenarios['EndDate'].iloc[i]
    #     data.loc[(data['code'] == 'shock_state') \
    #              & (data['date'] >= start) \
    #              & (data['date'] < end), 'tag'] = -(i + 1)

    shock_down_scenarios['rank'] = -np.arange(1, len(shock_down_scenarios)+1)
    df_tmp = pd.merge_asof(data_ss, shock_down_scenarios, left_on='date', right_on='StartDate', direction='backward')
    df_tmp = df_tmp[df_tmp['date'] < df_tmp['EndDate']]
    data = data.join(df_tmp[['date', 'code', 'rank']].set_index(['date', 'code']), on=['date','code'])
    data['tag'] = np.where(pd.isna(data['rank']), data['tag'], data['rank'])
    del data['rank']

    return data


class ManagerScenarioAnalysis:
    def __init__(self):
        # read the complete list of managers (only stock/bond types)
        query = """
                select distinct PersonalCode
                from fund_manager_type_topsis
                where TradingDay = (
                select max(TradingDay)
                from fund_manager_type_topsis
                )
                and manager_type in (1, 2)
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        self.manager_list = data['PersonalCode'].tolist()

        # read the 3 benchmark market indice
        self.market_indice = get_scenario_benchmark('2010-01-01')

        pass

    def get_capture_ratio(self, personal_code):
        logger.info(personal_code)
        result = pd.DataFrame({'PersonalCode': [personal_code],
                               'bull': [None], 'bear': [None],
                               'big': [None], 'small': [None],
                               'value': [None], 'growth': [None],
                               'market_capture_up': [None], 'market_capture_down': [None],
                               'big_capture_up': [None], 'small_capture_up': [None],
                               'big_capture_down': [None], 'small_capture_down': [None],
                               'value_capture_up': [None], 'growth_capture_up': [None],
                               'value_capture_down': [None], 'growth_capture_down': [None]})

        # read manager composite index
        query = """
                select distinct PersonalCode, TradingDay,
                                manager_index_r
                from zhijunfund.fund_manager_index
                where TradingDay >= '2013-01-01'
                and PersonalCode = %s
                order by TradingDay
                """ % (personal_code)
        data_p = pd.read_sql(query, DbUtil.get_conn())
        if data_p.empty:
            return result

        # benchmark market indice
        data = self.market_indice

        for indice in ['market', 'big', 'small', 'value', 'growth']:
            # ***for capture ratio***
            # **market indice monthly return**
            data_month = self.market_indice.query("code=='%s'" % (indice))
            # resample on month
            data_month = data_month.resample('M', on='date').last().reset_index(drop=True)
            # recalculate the column of growth_rate to get monthly returns
            data_month['growth_rate'] = data_month['cumprod'] / data_month['cumprod'].shift(1) - 1
            data_month = data_month.dropna()
            # **manager index monthly return**
            data_p['cumprod'] = data_p['manager_index_r'] \
                .groupby(data_p.sort_values('TradingDay')['PersonalCode']) \
                .apply(lambda x: (1 + x).cumprod())
            data_p_month = data_p.resample('M', on='TradingDay').last().reset_index(drop=True)
            data_p_month['manager_index_r'] = data_p_month['cumprod'] / data_p_month['cumprod'].shift(1) - 1
            data_p_month = data_p_month.dropna()

            # ***for scenario performance stats***
            res = data_p.merge(data[data['code'] == indice], left_on='TradingDay',
                               right_on='date', how='inner')

            # ***first half***
            # **scenario stats**
            if indice in ['market', 'big', 'value']:
                count_higher = 0
                count_total = 0
                # 10 is arbitrarily chosen just to ensure a safety margin
                # for additional market scenarios in the future
                for i in range(1, 10):
                    tmp = res[res['tag'] == i]
                    if not tmp.empty:
                        count_total += 1
                        if (1 + tmp['manager_index_r']).cumprod().values[-1] \
                                > (1 + tmp['growth_rate']).cumprod().values[-1]:
                            count_higher += 1
                        else:
                            pass
                col_name = 'bull' if indice == 'market' else indice
                result[col_name] = str(count_higher) + '/' + str(count_total)

            # **capture ratio**
            data_month_up = data_month.query("growth_rate > 0").copy()
            # Capture ratio is calculated over the past 5-year period.
            data_month_up = data_month_up[data_month_up['date'] >= (pd.to_datetime('today')
                                                                    - DateOffset(years=5))]
            if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                tmp = data_month_up.merge(data_p_month, left_on='date', right_on='TradingDay', how='inner')
                month_count = tmp.shape[0]
                try:
                    capture_ratio = ((1 + tmp['manager_index_r']).prod() ** (12 / month_count) - 1) \
                                    / ((1 + tmp['growth_rate']).prod() ** (12 / month_count) - 1)
                    if capture_ratio >= 100:
                        capture_ratio = 99
                    elif capture_ratio <= -100:
                        capture_ratio = -99
                    result[indice + '_capture_up'] = capture_ratio
                except:
                    result[indice + '_capture_up'] = None

            # ***second half***
            # **scenario stats**
            if indice in ['market', 'small', 'growth']:
                count_higher = 0
                count_total = 0
                for i in range(-1, -10, -1):
                    tmp = res[res['tag'] == i]
                    if not tmp.empty:
                        count_total += 1
                        if (1 + tmp['manager_index_r']).cumprod().values[-1] \
                                > (1 + tmp['growth_rate']).cumprod().values[-1]:
                            count_higher += 1
                        else:
                            pass
                col_name = 'bear' if indice == 'market' else indice
                result[col_name] = str(count_higher) + '/' + str(count_total)

            # **capture ratio**
            data_month_down = data_month.query("growth_rate <= 0").copy()
            # Capture ratio is calculated over the past 5-year period.
            data_month_down = data_month_down[data_month_down['date'] >= (pd.to_datetime('today')
                                                                          - DateOffset(years=5))]
            if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                tmp = data_month_down.merge(data_p_month, left_on='date', right_on='TradingDay', how='inner')
                month_count = tmp.shape[0]
                try:
                    capture_ratio = ((1 + tmp['manager_index_r']).prod() ** (12 / month_count) - 1) \
                                    / ((1 + tmp['growth_rate']).prod() ** (12 / month_count) - 1)
                    if capture_ratio >= 100:
                        capture_ratio = 99
                    elif capture_ratio <= -100:
                        capture_ratio = -99
                    result[indice + '_capture_down'] = capture_ratio
                except:
                    result[indice + '_capture_down'] = None

        return result

    def daily_run(self):
        with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
            temp = list(executor.map(self.get_capture_ratio, self.manager_list))

        result = pd.concat([df for df in temp])

        DbHandleUtil.save('fund_manager_scenario_stats', result)

        pass


class SHZQManagerScenarioAnalysis:
    def __init__(self, **kwargs):
        # read the complete list of managers (only stock/bond types)
        self.end_date = kwargs.get('end_date', pd.to_datetime(dt.date.today()))

        query = """
                select distinct PersonalCode
                from SHZQ_FundSpliceNetValue_D
                """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        self.manager_list = data['PersonalCode'].tolist()
        # read the 3 benchmark market indice
        self.market_indice = get_scenario_benchmark(start_date=pd.to_datetime('2010-01-01'), end_date=self.end_date)
        pass

    def get_capture_ratio(self, personal_code):
        results = list()
        # read manager composite index
        query = """
                select PersonalCode, TradingDay, SpliceClass,
                                NVRDailyGrowthRate manager_index_r
                from SHZQ_FundSpliceNetValue_D
                where PersonalCode = %s
                and ComputeType = 0
                and SpliceClass in (1, 2, 3, 10103100, 10103102, 10103101, 10103103,
                10103104, 10103105, 10103106, 10103107, 10103108)
                and TradingDay <= '%s'
                order by TradingDay
                """ % (personal_code, self.end_date)
        data_m = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        if data_m.empty:
            return pd.DataFrame()
        splice_classes = data_m['SpliceClass'].unique().tolist()
        # benchmark market indice
        data = self.market_indice
        for splice_class in splice_classes:
            if splice_class in (1, 10103100):
                manager_type = 101
            elif splice_class in (2, 10103102):
                manager_type = 102
            elif splice_class in (3, 10103101):
                manager_type = 103
            elif splice_class == 10103103:
                manager_type = 104
            elif splice_class == 10103104:
                manager_type = 105
            elif splice_class == 10103105:
                manager_type = 106
            elif splice_class == 10103106:
                manager_type = 107
            elif splice_class == 10103107:
                manager_type = 108
            else:
                manager_type = 109
            result = pd.DataFrame({'PersonalCode': [personal_code], 'manager_type': [manager_type],
                                   'bull': [None], 'bear': [None],
                                   'shock_up': [None], 'shock_down': [None], 'shock': [None],
                                   'big': [None], 'small': [None],
                                   'value': [None], 'growth': [None],
                                   'market_capture_up': [None], 'market_capture_down': [None],
                                   'shock_capture_up': [None], 'shock_capture_down': [None],
                                   'shock_state_capture_up': [None], 'shock_state_capture_down': [None],
                                   'big_capture_up': [None], 'small_capture_up': [None],
                                   'big_capture_down': [None], 'small_capture_down': [None],
                                   'value_capture_up': [None], 'growth_capture_up': [None],
                                   'value_capture_down': [None], 'growth_capture_down': [None]})
            if manager_type in [101, 103, 104, 107, 108, 109]:
                scenario_list = ['market', 'big', 'small', 'value', 'growth', 'shock', 'shock_state']
            elif manager_type in [102, 105, 106]:
                scenario_list = ['bond']
            for indice in scenario_list:
                if indice in ['market', 'bond']:
                    capture_name = 'market'
                else:
                    capture_name = indice
                # ***for capture ratio***
                # **market indice monthly return**
                data_month = self.market_indice.query("code=='%s'" % (indice))
                # resample on month
                data_month = data_month.resample('M', on='date').last().reset_index(drop=True)
                # recalculate the column of growth_rate to get monthly returns
                data_month['growth_rate'] = data_month['cumprod'] / data_month['cumprod'].shift(1) - 1
                data_month = data_month.dropna()
                data_p = data_m[data_m['SpliceClass'] == splice_class].reset_index(level=0, drop=True)
                data_p = data_p[['PersonalCode', 'TradingDay', 'manager_index_r']]
                # **manager index monthly return**
                data_p['cumprod'] = data_p['manager_index_r'] \
                    .groupby(data_p.sort_values('TradingDay')['PersonalCode']) \
                    .apply(lambda x: (1 + x).cumprod())
                data_p_month = data_p.resample('M', on='TradingDay').last().reset_index(drop=True)
                data_p_month['manager_index_r'] = data_p_month['cumprod'] / data_p_month['cumprod'].shift(1) - 1
                data_p_month = data_p_month.dropna()

                # ***for scenario performance stats***
                res = data_p.merge(data[data['code'] == indice], left_on='TradingDay',
                                   right_on='date', how='inner')

                # ***first half***
                # **scenario stats**
                if indice in ['market', 'big', 'value', 'bond', 'shock', 'shock_state']:
                    count_higher = 0
                    count_total = 0
                    # 10 is arbitrarily chosen just to ensure a safety margin
                    # for additional market scenarios in the future
                    for i in range(1, 100):
                        tmp = res[res['tag'] == i]
                        if not tmp.empty:
                            count_total += 1
                            if (1 + tmp['manager_index_r']).cumprod().values[-1] \
                                    > (1 + tmp['growth_rate']).cumprod().values[-1]:
                                count_higher += 1
                            else:
                                pass
                    if indice in ['market', 'bond']:
                        col_name = 'bull'
                    elif indice == 'shock_state':
                        col_name = 'shock_up'
                    else:
                        col_name = indice

                    result[col_name] = str(count_higher) + '/' + str(count_total)

                # **capture ratio**
                data_month_up = data_month.query("growth_rate > 0").copy()
                # Capture ratio is calculated over the past 5-year period.
                data_month_up = data_month_up[data_month_up['date'] >= (self.end_date
                                                                        - DateOffset(years=5))]
                if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                    tmp = data_month_up.merge(data_p_month, left_on='date', right_on='TradingDay', how='inner')
                    month_count = tmp.shape[0]
                    try:
                        capture_ratio = ((1 + tmp['manager_index_r']).prod() ** (12 / month_count) - 1) \
                                        / ((1 + tmp['growth_rate']).prod() ** (12 / month_count) - 1)
                        if capture_ratio >= 100:
                            capture_ratio = 99
                        elif capture_ratio <= -100:
                            capture_ratio = -99
                        result[capture_name + '_capture_up'] = capture_ratio
                    except:
                        result[capture_name + '_capture_up'] = None

                # ***second half***
                # **scenario stats**
                if indice in ['market', 'small', 'growth', 'bond', 'shock_state']:
                    count_higher = 0
                    count_total = 0
                    for i in range(-1, -100, -1):
                        tmp = res[res['tag'] == i]
                        if not tmp.empty:
                            count_total += 1
                            if (1 + tmp['manager_index_r']).cumprod().values[-1] \
                                    > (1 + tmp['growth_rate']).cumprod().values[-1]:
                                count_higher += 1
                            else:
                                pass
                    if indice in ['market', 'bond']:
                        col_name = 'bear'
                    elif indice == 'shock_state':
                        col_name = 'shock_down'
                    else:
                        col_name = indice

                    # col_name = 'bear' if indice in ['market', 'bond'] else indice
                    result[col_name] = str(count_higher) + '/' + str(count_total)

                # **capture ratio**
                data_month_down = data_month.query("growth_rate <= 0").copy()
                # Capture ratio is calculated over the past 5-year period.
                data_month_down = data_month_down[data_month_down['date'] >= (self.end_date
                                                                              - DateOffset(years=5))]
                if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                    tmp = data_month_down.merge(data_p_month, left_on='date', right_on='TradingDay', how='inner')
                    month_count = tmp.shape[0]
                    try:
                        capture_ratio = ((1 + tmp['manager_index_r']).prod() ** (12 / month_count) - 1) \
                                        / ((1 + tmp['growth_rate']).prod() ** (12 / month_count) - 1)
                        if capture_ratio >= 100:
                            capture_ratio = 99
                        elif capture_ratio <= -100:
                            capture_ratio = -99
                        result[capture_name + '_capture_down'] = capture_ratio
                    except:
                        result[capture_name + '_capture_down'] = None
            results.append(result)
        results = pd.concat(results, ignore_index=True, sort=False)
        results['end_date'] = self.end_date
        return results

    def monthly_run(self):
        with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
            temp = list(executor.map(self.get_capture_ratio, self.manager_list))

        result = pd.concat([df for df in temp])



        return result

def manager_scenarios_stats(*args, init=False):
    if args:
        init = args[0].get('init', False)

    if init:
        for i in range(500):  # Note: earliest record in fund_keystock is 1998-06-30
            date = pd.to_datetime('2018-12-01') + pd.offsets.MonthEnd(i)
            logger.info(date)
            if date > pd.to_datetime('2022-07-01'):  # Note: comparing strings
                break
            try:
                handle = SHZQManagerScenarioAnalysis(end_date=date)
                result = handle.monthly_run()
                DbHandleUtil.save('fund_manager_scenario_stats_shzq', result, 'zhijunfund')
            except Exception as e:
                logger.error(f"manager_scenarios_stats() ({date}) failed: {e}")
                continue
    else:
        try:
            query = """
            select max(TradingDay) TradingDay from SHZQ_FundSpliceNetValue_D
            where ComputeType = 0
            and SpliceClass in (1, 2, 3, 10103100, 10103102, 10103101, 10103103,
                10103104, 10103105, 10103106, 10103107, 10103108)
            """
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
            date = data['TradingDay'].iloc[0]
            last_month_end = date + pd.offsets.MonthEnd(-1)
            handle = SHZQManagerScenarioAnalysis(end_date=date)
            result = handle.monthly_run()
            DbHandleUtil.save('fund_manager_scenario_stats_shzq', result, 'zhijunfund',
                              ext_sql="""delete from fund_manager_scenario_stats_shzq
                              where end_date > '{date}'""".format(date=last_month_end))
        except Exception as e:
            logger.error(f"manager_scenarios_stats() ({date}) failed: {e}")

if __name__ == '__main__':
    pd.set_option('display.max_columns', None)  # 展示所有列
    end_date = pd.to_datetime('2025-08-01')
    personal_code = 101000350
    handle = SHZQManagerScenarioAnalysis(end_date=end_date)
    result = handle.get_capture_ratio(personal_code)
    DbHandleUtil.save('fund_manager_scenario_stats_shzq', result, 'zhijunfund')
    logger.info(result)
    # manager_scenarios_stats(init=False)
    # pass
    #df = get_scenario_benchmark(pd.to_datetime('2003-01-01'), pd.to_datetime('2024-09-28'))
    #logger.info(df)
    # def get_sum(df):
    #     return df.sum()