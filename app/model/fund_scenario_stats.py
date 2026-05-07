# -*- coding: utf-8 -*-
# load pacakages
from __future__ import division

import numpy as np
import datetime as dt
import pandas as pd
from pandas.tseries.offsets import DateOffset
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.model.fund_manager_scenario_stats import get_scenario_benchmark
from app.repository.fund_hist_type import get_funds_type_by_date
from app.utils import *
from app.common.log import logger


class FundScenarioAnalysisSHZQ:
    def __init__(self, **kwargs):
        # read the complete list of managers (only stock/bond types)
        self.end_date = pd.to_datetime(kwargs.get('end_date', pd.to_datetime(dt.date.today())))
        query = """
                select distinct SecuCode secucode
                from fund_information
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        self.fund_list = data['secucode'].tolist()
        # read the 3 benchmark market indice
        self.market_indice = get_scenario_benchmark(start_date=pd.to_datetime('2003-01-01'), end_date=self.end_date)
        self.fund_types = get_funds_type_by_date(self.fund_list, self.end_date)

    def get_capture_ratio(self, secucode):
        logger.info(secucode)
        result = pd.DataFrame({'secucode': [secucode],
                               'bull': [None], 'bear': [None],
                               'big': [None], 'small': [None],
                               'value': [None], 'growth': [None],
                               'market_capture_up': [None], 'market_capture_down': [None],
                               'big_capture_up': [None], 'small_capture_up': [None],
                               'big_capture_down': [None], 'small_capture_down': [None],
                               'value_capture_up': [None], 'growth_capture_up': [None],
                               'value_capture_down': [None], 'growth_capture_down': [None]})
        fund_type = self.fund_types[self.fund_types['secucode'] == secucode]
        if fund_type.empty:
            return pd.DataFrame()
        fund_type = fund_type['first_class_type'].iloc[0]
        if fund_type in ['货币市场基金', '已终止']:
            return pd.DataFrame()
        # read fund return
        query = """
                select distinct secucode, end_date, complex_log_return
                from mf_return
                where secucode = '%s'
                order by end_date
                """ % (secucode)
        data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data_p = data_p.fillna(0)
        end_date = data_p['end_date'].max()
        data_p['complex_log_return'] = data_p['complex_log_return'].map(lambda x: np.exp(x)-1)
        data_p.rename(columns={'complex_log_return': 'return'}, inplace=True)
        if data_p.empty:
            return pd.DataFrame()

        # benchmark market indice
        if fund_type == '债券基金':
            scenario_list = ['bond']
        else:
            scenario_list = ['market', 'big', 'small', 'value', 'growth']
        data = self.market_indice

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
            # **manager index monthly return**
            data_p['cumprod'] = data_p['return'] \
                .groupby(data_p.sort_values('end_date')['secucode']) \
                .apply(lambda x: (1 + x).cumprod())
            data_p_month = data_p.resample('M', on='end_date').last().reset_index(drop=True)
            data_p_month['return'] = data_p_month['cumprod'] / data_p_month['cumprod'].shift(1) - 1
            data_p_month = data_p_month.dropna()

            # ***for scenario performance stats***
            res = data_p.merge(data[data['code'] == indice], left_on='end_date',
                               right_on='date', how='inner')

            # ***first half***
            # **scenario stats**
            if indice in ['market', 'big', 'value', 'bond']:
                count_higher = 0
                count_total = 0
                # 10 is arbitrarily chosen just to ensure a safety margin
                # for additional market scenarios in the future
                for i in range(1, 100):
                    tmp = res[res['tag'] == i]
                    if not tmp.empty:
                        count_total += 1
                        if (1 + tmp['return']).cumprod().values[-1] \
                                > (1 + tmp['growth_rate']).cumprod().values[-1]:
                            count_higher += 1
                        else:
                            pass
                col_name = 'bull' if indice in ['market', 'bond'] else indice
                result[col_name] = str(count_higher) + '/' + str(count_total)

            # **capture ratio**
            data_month_up = data_month.query("growth_rate > 0").copy()
            # Capture ratio is calculated over the past 5-year period.
            data_month_up = data_month_up[data_month_up['date'] >= (self.end_date
                                                                    - DateOffset(years=5))]
            if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                tmp = data_month_up.merge(data_p_month, left_on='date', right_on='end_date', how='inner')
                month_count = tmp.shape[0]
                try:
                    capture_ratio = ((1 + tmp['return']).prod() ** (12 / month_count) - 1) \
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
            if indice in ['market', 'small', 'growth', 'bond']:
                count_higher = 0
                count_total = 0
                for i in range(-1, -100, -1):
                    tmp = res[res['tag'] == i]
                    if not tmp.empty:
                        count_total += 1
                        if (1 + tmp['return']).cumprod().values[-1] \
                                > (1 + tmp['growth_rate']).cumprod().values[-1]:
                            count_higher += 1
                        else:
                            pass
                col_name = 'bear' if indice in ['market', 'bond'] else indice
                result[col_name] = str(count_higher) + '/' + str(count_total)

            # **capture ratio**
            data_month_down = data_month.query("growth_rate <= 0").copy()
            # Capture ratio is calculated over the past 5-year period.
            data_month_down = data_month_down[data_month_down['date'] >= (self.end_date
                                                                          - DateOffset(years=5))]
            if data_p_month.shape[0] >= 12:  # minumum length of period for capture ratios is 12-month
                tmp = data_month_down.merge(data_p_month, left_on='date', right_on='end_date', how='inner')
                month_count = tmp.shape[0]
                try:
                    capture_ratio = ((1 + tmp['return']).prod() ** (12 / month_count) - 1) \
                                    / ((1 + tmp['growth_rate']).prod() ** (12 / month_count) - 1)
                    if capture_ratio >= 100:
                        capture_ratio = 99
                    elif capture_ratio <= -100:
                        capture_ratio = -99
                    result[capture_name + '_capture_down'] = capture_ratio
                except:
                    result[capture_name + '_capture_down'] = None
        result['end_date'] = end_date
        return result

    def daily_run(self):
        with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
            temp = list(executor.map(self.get_capture_ratio, self.fund_list))

        result = pd.concat([df for df in temp])
        DbHandleUtil.save('fund_scenario_stats', result, 'zhijunfund',
                          ext_sql="""delete from fund_scenario_stats""")

        pass


def calculate_fund_scenarios_stats(*args, init=False):
    if args:
        init = args[0].get('init', False)

    if init:
        for i in range(500):  # Note: earliest record in fund_keystock is 1998-06-30
            date = pd.to_datetime('2021-12-01') + pd.offsets.MonthEnd(i)
            logger.info(date)
            if date > pd.to_datetime(dt.date.today()):  # Note: comparing strings
                break
            try:
                handle = FundScenarioAnalysisSHZQ(end_date=date)
                result = handle.daily_run()
            except Exception as e:
                logger.error(f"fund_scenarios_stats() ({date}) failed: {e}")
                continue
    else:
        try:
            date = pd.to_datetime('today')
            handle = FundScenarioAnalysisSHZQ(end_date=date)
            result = handle.daily_run()
        except Exception as e:
            logger.error(f"fund_scenarios_stats() ({date}) failed: {e}")

if __name__ == '__main__':
    # tj = FundScenarioAnalysis().daily_run()
    tj = FundScenarioAnalysisSHZQ()
    tj.daily_run()
    pass
