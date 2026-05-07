#%%
# !/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
from app.utils import *
import datetime as dt
from app.model.product_summary import get_cumulative_nv_and_return, get_fund_return_aligned_index_return
from app.repository.fund_information import get_fund_secucodes
from app.repository.QT_TradingDayNew import *
from app.repository.SHZQ_MarketScene import get_shzq_scenarios_by_type
from app.repository.fund_change_new import get_all_hist_innercodes
from app.common.log import logger

def get_funds_period_complex_return(fund_innercodes, start_date, end_date):
    query = """
    SELECT InnerCode, TradingDay as EndDate, LOG(1 + NVRDailyGrowthRate / 100) as log_return FROM MF_FundNetValueRe
    WHERE InnerCode in ({InnerCodes}) AND NVRDailyGrowthRate is not null
    AND TradingDay >= '{start_date}' AND TradingDay <= '{end_date}' order by InnerCode, TradingDay asc
    """.format(InnerCodes=','.join(str(i) for i in fund_innercodes),
               start_date=start_date, end_date=end_date)
    fund_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
    start_date = fund_return['EndDate'].min()
    fund_return.loc[fund_return['EndDate'] == start_date, 'log_return'] = 0
    return fund_return


def get_funds_period_complex_return_new(fund_secucodes, start_date, end_date):
    query = """
    SELECT secucode SecuCode, end_date EndDate, complex_log_return as log_return FROM mf_return
    WHERE secucode in %s AND end_date >= '%s' AND end_date <= '%s'
    order by secucode, end_date asc""" % (str(tuple(fund_secucodes)).replace(',)', ')'), start_date, end_date)
    fund_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # start_date = fund_return['EndDate'].min()
    # fund_return.loc[fund_return['EndDate'] == start_date, 'log_return'] = 0
    return fund_return


def get_scenarios_return(request_id, type, fund_innercode, start_date, end_date):
    scenarios = get_fund_scenarios(start_date, end_date)
    start, end = scenarios['Start_Date'].min(), scenarios['End_Date'].max()

    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    fund_innercodes = get_all_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['innercode'].tolist()
    fund_return = get_funds_period_complex_return_new([fund_secucode], max(start, pd.to_datetime(start_date)),
                                                      min(end, pd.to_datetime(end_date)))
    if fund_return.empty:
        return {}
    fund_start, fund_end = fund_return['EndDate'].iloc[0], fund_return['EndDate'].iloc[-1]
    last_tradingday = get_last_tradingday_before_date(fund_start)
    df_start = pd.DataFrame({'SecuCode': [fund_secucode], 'EndDate': [last_tradingday], 'log_return': [0]})
    fund_return = fund_return.append(df_start)
    fund_return = fund_return.sort_values(by='EndDate').reset_index(level=0, drop=True)

    fund_cum_return = get_cumulative_nv_and_return(fund_return, '')
    fund_cum_return = fund_cum_return[['EndDate', 'cumulative_return']]
    index_codes = ['000300', '000016', '000905', '000985', 'H11001']
    index_start, index_end = fund_cum_return['EndDate'].iloc[0], fund_cum_return['EndDate'].iloc[-1]
    for index_code in index_codes:
        _, index_cum_return = get_fund_return_aligned_index_return(
            fund_innercode, fund_innercodes, index_code, index_start, index_end, fund_cum_return, original_need=1)
        fund_cum_return = pd.merge(fund_cum_return, index_cum_return, on='EndDate', how='left')
    fund_index_cum_return = fund_cum_return.ffill().bfill().sort_values('EndDate').set_index('EndDate')
    if fund_index_cum_return.empty:
        result = {'fund_index_cum_return': pd.DataFrame(),
                  'scenarios_return': pd.DataFrame()}
        return result
    scenarios = scenarios[(scenarios['End_Date'] >= fund_start) & (scenarios['Start_Date'] <= fund_end)]
    scenarios_return = []
    for start in scenarios['Start_Date']:
        scenario = scenarios[scenarios['Start_Date'] == start]
        end, scenario_name = scenario['End_Date'].iloc[0], scenario['Scenario'].iloc[0]
        period_return = fund_index_cum_return[(fund_index_cum_return.index >= start)
                                              & (fund_index_cum_return.index <= end)] + 1
        scenario_return = period_return.iloc[-1] / period_return.iloc[0] - 1
        scenario_return['start_date'] = period_return.index[1]
        scenario_return['end_date'] = period_return.index[-1]
        scenario_return = pd.DataFrame(scenario_return, columns=[scenario_name]).T.reset_index()
        scenarios_return.append(scenario_return)
    scenarios_return = pd.concat(scenarios_return).reset_index(drop=True)
    fund_index_cum_return = fund_index_cum_return.reset_index()
    result = {'fund_index_cum_return': fund_index_cum_return,
              'scenarios_return': scenarios_return}
    return result


def get_scenarios_return_pro(request_id, type, fund_innercode, index_code, start_date, end_date, scenario_type):
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    if scenario_type == 1:
        scene_code = 101
    elif scenario_type == 2:
        scene_code = 102
    elif scenario_type == 3:
        scene_code = 103
    else:
        scene_code = 201
    scenarios = get_shzq_scenarios_by_type(scene_code)
    scenarios['EndDate'] = scenarios['EndDate'].fillna(pd.to_datetime(dt.date.today()))
    scenarios = scenarios[(scenarios['EndDate'] >= start_date) & (scenarios['StartDate'] <= end_date)]
    scenarios.loc[scenarios['SceneCode'] == 10105, 'SceneName'] = '股票熊市'
    scenarios.loc[scenarios['SceneCode'] == 10101, 'SceneName'] = '股票牛市'
    scenarios.loc[scenarios['SceneCode'] == 20103, 'SceneName'] = '债券熊市'
    scenarios.loc[scenarios['SceneCode'] == 20101, 'SceneName'] = '债券牛市'
    start, end = scenarios['StartDate'].min(), scenarios['EndDate'].max()

    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0]
    fund_innercodes = get_all_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['innercode'].tolist()
    fund_return = get_funds_period_complex_return_new([fund_secucode], max(start, pd.to_datetime(start_date)),
                                                      min(end, pd.to_datetime(end_date)))
    if fund_return.empty:
        return {}
    fund_start, fund_end = fund_return['EndDate'].iloc[0], fund_return['EndDate'].iloc[-1]
    last_tradingday = get_last_tradingday_before_date(fund_start)
    df_start = pd.DataFrame({'SecuCode': [fund_secucode], 'EndDate': [last_tradingday], 'log_return': [0]})
    fund_return = fund_return.append(df_start)
    fund_return = fund_return.sort_values(by='EndDate').reset_index(level=0, drop=True)
    fund_cum_return = get_cumulative_nv_and_return(fund_return, '')
    fund_cum_return = fund_cum_return[['EndDate', 'cumulative_return']]
    index_codes = [index_code] + ['type_mean']
    index_start, index_end = fund_cum_return['EndDate'].iloc[0], fund_cum_return['EndDate'].iloc[-1]
    for index_codec in index_codes:
        _, index_cum_return = get_fund_return_aligned_index_return(
        fund_innercode, fund_innercodes, index_codec, index_start, index_end, fund_cum_return, original_need=1)
        fund_cum_return = pd.merge(fund_cum_return, index_cum_return, on='EndDate', how='inner')
    fund_index_cum_return = fund_cum_return.ffill().bfill().sort_values('EndDate').set_index('EndDate')
    if fund_index_cum_return.empty:
        result = {'fund_index_cum_return': pd.DataFrame(),
                  'scenarios_return': pd.DataFrame()}
        return result
    scenarios = scenarios[(scenarios['EndDate'] >= fund_start) & (scenarios['StartDate'] <= fund_end)]
    scenarios_return = []
    for start in scenarios['StartDate']:
        scenario = scenarios[scenarios['StartDate'] == start]
        end, scenario_name = scenario['EndDate'].iloc[0], scenario['SceneName'].iloc[0]
        r_temp = fund_index_cum_return[fund_index_cum_return.index < start]
        if not r_temp.empty:
            start_temp = r_temp.index.max()
        else:
            start_temp = start
        period_return = fund_index_cum_return[(fund_index_cum_return.index >= start_temp)
                                              & (fund_index_cum_return.index <= end)] + 1
        if len(period_return) <= 1:
            continue
        elif len(period_return) == 2:
            scenario_return = period_return.iloc[-1] / period_return.iloc[0] - 1
            scenario_return['start_date'] = period_return.index[0]
        else:
            scenario_return = period_return.iloc[-2] / period_return.iloc[0] - 1
            scenario_return['start_date'] = period_return.index[1]
        if str(period_return.index[-1]) == (dt.date.today() + dt.timedelta(days=-1)).strftime("%Y-%m-%d"):
            end_date = period_return.index[-1].strftime("%Y-%m-%d")
        elif str(period_return.index[-1]) < end.strftime("%Y-%m-%d"):
            end_date = period_return.index[-1].strftime("%Y-%m-%d")
        else:
            end_date = (pd.to_datetime(period_return.index[-1]) + dt.timedelta(days=-1)).strftime("%Y-%m-%d")
        # logger.info(end_date)
        scenario_return['end_date'] = end_date
        scenario_return = pd.DataFrame(scenario_return, columns=[scenario_name]).T.reset_index()
        scenarios_return.append(scenario_return)

    scenarios_return = pd.concat(scenarios_return).reset_index(drop=True)
    fund_index_cum_return = fund_index_cum_return.reset_index()

    result = {'fund_index_cum_return': fund_index_cum_return,
              'scenarios_return': scenarios_return}
    return result


def get_fund_scenarios(start_date, end_date):
    query = """
    SELECT Scenario, Start_Date, End_Date FROM Scenarios_Record
    WHERE End_Date >= '{start_date}' AND Start_Date <= '{end_date}' ORDER BY Start_Date asc
    """.format(start_date=start_date, end_date=end_date)
    scenarios = pd.read_sql(query, DbUtil.get_conn())
    return scenarios


def update_scenarios(request_id, type):
    query = """
    select SR.Scenario, SR.Start_Date, SR.End_Date from Scenarios_Record SR right join (
    select max(Start_Date) maxStart from Scenarios_Record) maxStart on SR.Start_Date = maxStart.maxStart"""
    last_scenario = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    last_scenario['End_Date'] = pd.Timestamp(dt.date.today())
    DbHandleUtil.save('Scenarios_Record', last_scenario)


if __name__ == '__main__':
    fund_innercode = 278111
    end_date = "2023-03-01"
    start_date = '2020-03-26'
    scenario_type = 4
    index_code = 'Y00050JJ'
    # end_date = end_date.strftime("%Y-%m-%d")
    request_id = 1
    type = 1
    n = get_scenarios_return_pro(request_id, type, fund_innercode, index_code, start_date, end_date, scenario_type)
    print(n)

    pass
