# load packages
from __future__ import division
from app.utils import *
import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd
import numpy as np
import math
from app.common.log import logger
import pandas.tseries.offsets as offsets
from app.repository.MF_FundManagerNew import read_active_periods
from app.model.manager_platform_port import combine_overlapping_datetime
from app.repository.QT_IndexQuote import index_price
from app.model.fund_return_risk import get_period_tradingdays
from app.model.product_summary import get_fund_historical_nv_and_return
from app.model.cal_index_indicators_deployment import volatility
from app.model.cal_index_indicators_deployment import maxretrace


# 获取最近五年季度末日期数据
def get_latest_five_years_quarterend_date():
    interval_date = []
    t_now = datetime.datetime.today()
    for i in np.arange(21, 0, -1):
        t_end = pd.to_datetime(t_now) - pd.offsets.QuarterEnd(i)
        interval_date.append(t_end)
    interval_date = list(map(lambda x: x.strftime("%Y-%m-%d"), interval_date))
    return interval_date


# 基金累计收益率在同类基金中的排名（一级分类和二级分类）
def get_interval_return():
    query = """
    select mf.secucode,mf.end_date,mf.interval_return_week,mf.interval_return_1,
    mf.interval_return_3,mf.interval_return_thisyear,mf.interval_return_6,mf.interval_return_12,
    mf.interval_return_24,mf.interval_return_36, mf.interval_return_60,mf.rank_week,mf.rank_1,
    mf.rank_3,mf.rank_thisyear,mf.rank_6,mf.rank_12,mf.rank_24,mf.rank_36, mf.rank_60,mf.rank_all_num_week,
    mf.rank_all_num_1,mf.rank_all_num_3,mf.rank_all_num_thisyear,mf.rank_all_num_6,mf.rank_all_num_12,
    mf.rank_all_num_24,mf.rank_all_num_36,mf.rank_all_num_60,ft.first_class_type,ft.third_class_type second_class_type 
    from mf_interval_return mf inner join fund_type ft
    on mf.secucode=ft.secucode
    where mf.end_date=(select max(end_date) from mf_interval_return)
    """
    query2 = """
    select InnerCode innercode, SecuCode secucode
    from zhijunfund.fund_information
    """
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data2 = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    data = pd.merge(data2, data1)
    return data


'''
def get_rank_by_class():
    data = get_interval_return()
    period = ['week', '1', '3', '6', 'thisyear', '12', '24', '36', '60']
    for p in period:
        tmp = data[~data['interval_return_' + p].isna()]
        tmp = tmp.sort_values(by='interval_return_' + p, ascending=False)
        tmp1_total = pd.DataFrame(tmp.groupby('first_class_type').size()).reset_index()
        tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp1_total.rename(columns={0: "rank1_all_num_" + p}, inplace=True)
        tmp2_total.rename(columns={0: "rank2_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp1_total, how='left')
        data = pd.merge(data, tmp2_total, how='left')
        tmp1_list = tmp1_total['first_class_type'].tolist()
        data_temp1 = pd.DataFrame()
        for item1 in tmp1_list:
            tmp1 = tmp[tmp['first_class_type'] == item1]
            tmp1['rank1_' + p] = list(range(1, len(tmp1) + 1))
            data_temp1 = pd.concat([data_temp1, tmp1])
        data = pd.merge(data, data_temp1, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = tmp[tmp['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2_' + p] = list(range(1, len(tmp3) + 1))
                data_temp2 = pd.concat([data_temp2, tmp3])
        data = pd.merge(data, data_temp2, how='left')
    data = data[['innercode', 'secucode', 'end_date',
                 'interval_return_week', 'interval_return_1', 'interval_return_3', 'interval_return_thisyear',
                 'interval_return_6', 'interval_return_12', 'interval_return_24', 'interval_return_36',
                 'interval_return_60',
                 'first_class_type', 'second_class_type',
                 'rank1_week', 'rank1_1', 'rank1_3', 'rank1_thisyear', 'rank1_6', 'rank1_12', 'rank1_24', 'rank1_36',
                 'rank1_60',
                 'rank1_all_num_week', 'rank1_all_num_1', 'rank1_all_num_3', 'rank1_all_num_thisyear', 'rank1_all_num_6',
                 'rank1_all_num_12', 'rank1_all_num_24', 'rank1_all_num_36', 'rank1_all_num_60',
                 'rank2_0p25', 'rank2_1', 'rank2_3', 'rank2_thisyear', 'rank2_6', 'rank2_12', 'rank2_24', 'rank2_36',
                 'rank2_60',
                 'rank2_all_num_week', 'rank2_all_num_1', 'rank2_all_num_3', 'rank2_all_num_thisyear', 'rank2_all_num_6',
                 'rank2_all_num_12', 'rank2_all_num_24', 'rank2_all_num_36', 'rank2_all_num_60']]
    return data
'''


# 直接从表中取一级分类的数据
def get_interval_return_rank():
    data = get_interval_return()
    period = ['week', '1', '3', '6', 'thisyear', '12', '24', '36', '60']
    for p in period:
        tmp = data[~data['interval_return_' + p].isna()]
        tmp = tmp.sort_values(by='interval_return_' + p, ascending=False)
        tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp2_total.rename(columns={0: "rank2_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp2_total, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = tmp[tmp['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2_' + p] = list(range(1, len(tmp3) + 1))
                data_temp2 = pd.concat([data_temp2, tmp3])
        data = pd.merge(data, data_temp2, how='left')
        data.rename(columns={"rank_all_num_" + p: "rank1_all_num_" + p, "rank_" + p: "rank1_" + p}, inplace=True)
    data = data[['innercode', 'secucode', 'end_date', 'first_class_type', 'second_class_type',
                 'interval_return_week', 'interval_return_1', 'interval_return_3', 'interval_return_thisyear',
                 'interval_return_6', 'interval_return_12', 'interval_return_24', 'interval_return_36',
                 'interval_return_60',
                 'rank1_week', 'rank1_1', 'rank1_3', 'rank1_thisyear', 'rank1_6', 'rank1_12', 'rank1_24', 'rank1_36',
                 'rank1_60',
                 'rank1_all_num_week', 'rank1_all_num_1', 'rank1_all_num_3', 'rank1_all_num_thisyear',
                 'rank1_all_num_6',
                 'rank1_all_num_12', 'rank1_all_num_24', 'rank1_all_num_36', 'rank1_all_num_60',
                 'rank2_week', 'rank2_1', 'rank2_3', 'rank2_thisyear', 'rank2_6', 'rank2_12', 'rank2_24', 'rank2_36',
                 'rank2_60',
                 'rank2_all_num_week', 'rank2_all_num_1', 'rank2_all_num_3', 'rank2_all_num_thisyear',
                 'rank2_all_num_6',
                 'rank2_all_num_12', 'rank2_all_num_24', 'rank2_all_num_36', 'rank2_all_num_60']]
    DbHandleUtil.save('presave_interval_return_rank', data)
    return data


# 基金经理从业年限和管理年限在全市场经理中的排名
def get_manager_information():
    query = """
    select distinct PersonalCode, ChineseName, ExperienceTime
    from fund_manager_information
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    personal_list = data['PersonalCode'].tolist()
    today = pd.to_datetime('today').strftime('%Y-%m-%d')
    for personal_id in personal_list:
        managed_fund = read_active_periods(manager_list=[personal_id])
        if managed_fund.empty:
            continue
        managed_fund['DimissionDate'].fillna(pd.to_datetime(today), inplace=True)
        management_periods = combine_overlapping_datetime(managed_fund[['AccessionDate', 'DimissionDate']])
        day_count = (management_periods['DimissionDate'] - management_periods[
            'AccessionDate']).sum().days
        data.loc[data['PersonalCode'] == personal_id, 'ManagementTime'] = day_count
    # temp1 = data.sort_values(by='ExperienceTime', ascending=False)
    # temp2 = data.sort_values(by='ManagementTime', ascending=False)
    data['total_manager'] = len(data)
    data['end_date'] = today
    data['ExperienceTimeRank'] = data['ExperienceTime'].rank(ascending=False, method='min')
    data['ManagementTimeRank'] = data['ManagementTime'].rank(ascending=False, method='min')
    data = data[['PersonalCode', 'ChineseName', 'end_date', 'ExperienceTime', 'ManagementTime', 'ExperienceTimeRank',
                 'ManagementTimeRank',
                 'total_manager']]
    # temp1['ExperienceTimeRank'] = (np.array(range(len(temp1))) + 1) / len(temp1)  list(range(1, len(temp1) + 1))
    # temp2['ManagementTimeRank'] = (np.array(range(len(temp2))) + 1) / len(temp2)  list(range(1, len(temp2) + 1))
    # data = pd.merge(data, temp1, how='left')
    # data = pd.merge(data, temp2, how='left')
    DbHandleUtil.save('presave_fund_manager_time_rank', data)
    return data


# 大类资产分布稳定性
# 取基金的innercode和secucode
def get_fund_code():
    query = """
    select distinct InnerCode innercode, ListedState listed_state
    from fund_information
    where ListedState in (1, 9)
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


def get_fund_code_tmp():
    query = """
    select distinct InnerCode innercode, ListedState listed_state, StartDate
    from fund_information
    where ListedState in (1, 5, 9)
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


def get_data():
    query = """
        select SecuCode secucode, InnerCode innercode
        from fund_information
        """
    data1 = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    # data1 = data1[data1['secucode'] == data1['maincode']]
    # data1 = data1.drop(['maincode'], axis=1)
    query = """
            select secucode,report_date,asset_type,ratio_asset
            from fund_assetallocation
            """
    data2 = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    df = pd.merge(data1, data2, on='secucode')
    return df


# 取每个基金的大类资产占比及报告日期
def get_fund_asset_allocation_history(code):
    query = """
    select fi.SecuCode secucode, faa.report_date, faa.asset_type, faa.ratio_asset
    from fund_information fi join fund_assetallocation faa
    on fi.SecuCode=faa.secucode
    where fi.InnerCode = %s 
    """ % code
    data1 = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    if data1.empty:
        result0 = 100
        today = (pd.to_datetime('today')).strftime("%Y-%m-%d")
        result0 = [result0, today]
    else:
        data1['report_date'] = list(map(lambda t: datetime.datetime.date(t), data1['report_date']))
        tmp = sorted(list(set(data1['report_date'])))
        if len(tmp) == 1:
            result0 = 100
        else:
            if len(tmp) < 5:
                result0 = 100
            else:
                if len(tmp) < 13:
                    data = data1
                else:
                    start_date = tmp[-13]
                    data = data1[data1['report_date'] >= start_date]
                data = data.fillna(value=0)
                data2 = pd.pivot_table(data, index=['asset_type'], columns=['report_date'], values=['ratio_asset'])
                data2 = data2.fillna(value=0)
                temp1 = data2.iloc[:, :-1]
                temp2 = data2.iloc[:, 1:]
                temp1.columns = list(np.arange(temp1.shape[1]))
                temp2.columns = list(np.arange(temp2.shape[1]))
                data_temp = temp2 - temp1
                result = data_temp.applymap(lambda x: np.abs(x))
                result.loc['row_sum'] = result.apply(lambda x: x.sum())
                result0 = np.mean(result.iloc[-1, :])
        result0 = [result0, tmp[-1]]
    return result0


# 取每个基金的大类资产占比及报告日期
def get_fund_asset_allocation_history_tmp(df, code, report_date):
    data1 = df[df['innercode'] == code]
    data1 = data1[data1['report_date'] <= report_date]
    if data1.empty:
        result0 = 100
        today = (pd.to_datetime('today')).strftime("%Y-%m-%d")
        result0 = [result0, today]
    else:
        data1['report_date'] = list(map(lambda t: datetime.datetime.date(t), data1['report_date']))
        tmp = sorted(list(set(data1['report_date'])))
        if len(tmp) == 1:
            result0 = 100
        else:
            if len(tmp) < 5:
                result0 = 100
            else:
                if len(tmp) < 13:
                    data = data1
                else:
                    start_date = tmp[-13]
                    data = data1[data1['report_date'] >= start_date]
                data = data.fillna(value=0)
                data2 = pd.pivot_table(data, index=['asset_type'], columns=['report_date'], values=['ratio_asset'])
                data2 = data2.fillna(value=0)
                temp1 = data2.iloc[:, :-1]
                temp2 = data2.iloc[:, 1:]
                temp1.columns = list(np.arange(temp1.shape[1]))
                temp2.columns = list(np.arange(temp2.shape[1]))
                data_temp = temp2 - temp1
                result = data_temp.applymap(lambda x: np.abs(x))
                result.loc['row_sum'] = result.apply(lambda x: x.sum())
                result0 = np.mean(result.iloc[-1, :])
        result0 = [result0, tmp[-1]]
    return result0


# 计算基金大类资产的不稳定性
def fund_asset_allocation_stability():
    results = get_fund_code()
    code_list = results['innercode'].tolist()
    result_item = list()
    end_date_list = list()
    for code in code_list:
        data = get_fund_asset_allocation_history(code)[0]
        end_date = get_fund_asset_allocation_history(code)[1]
        result_item.append(data)
        end_date_list.append(end_date)
    results['unstability'] = result_item
    results['end_date'] = end_date_list
    return results


def fund_asset_allocation_stability_tmp(last_date, df):
    results = get_fund_code_tmp()
    code_list = results['innercode'].tolist()
    result_item = list()
    end_date_list = list()
    for code in code_list:
        result = get_fund_asset_allocation_history_tmp(df, code, last_date)
        data = result[0]
        end_date = result[1]
        result_item.append(data)
        end_date_list.append(end_date)
    results['unstability'] = result_item
    results['end_date'] = end_date_list
    results = results.dropna(subset=['StartDate'])
    results['end_date'] = pd.to_datetime(results['end_date'])
    results = results[results['StartDate'] < results['end_date']]
    results = results.drop('StartDate', axis=1)
    return results


# 获取基金类型（一级分类和二级分类）
def get_fund_type():
    query = """
    select fi.InnerCode innercode, fi.SecuCode secucode, ft.first_class_type, ft.third_class_type second_class_type
    from fund_information fi join fund_type_orig ft 
    on fi.SecuCode = ft.secucode
    where fi.ListedState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 同类基金稳定性排名
def fund_asset_stability_rank():
    data1 = get_fund_type()
    data2 = fund_asset_allocation_stability()
    data2 = data2[data2['unstability'] != 100]
    results = pd.DataFrame(pd.merge(data1, data2))
    tmp1_total = pd.DataFrame(results.groupby('first_class_type').size()).reset_index()
    tmp2_total = pd.DataFrame(results.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
    tmp1_total.rename(columns={0: "rank1_all_num"}, inplace=True)
    tmp2_total.rename(columns={0: "rank2_all_num"}, inplace=True)
    results = pd.merge(results, tmp1_total, how='left')
    results = pd.merge(results, tmp2_total, how='left')
    tmp1_list = tmp1_total['first_class_type'].tolist()
    data_temp1 = pd.DataFrame()
    for item1 in tmp1_list:
        tmp1 = results[results['first_class_type'] == item1]
        tmp1['rank1'] = tmp1['unstability'].rank(ascending=True, method='min')
        data_temp1 = pd.concat([data_temp1, tmp1])
    results = pd.merge(results, data_temp1, how='left')
    tmp2_list = list(set(tmp2_total['first_class_type']))
    data_temp2 = pd.DataFrame()
    for item2 in tmp2_list:
        tmp2 = results[results['first_class_type'] == item2]
        tmp3_list = list(set(tmp2['second_class_type']))
        for item3 in tmp3_list:
            tmp3 = tmp2[tmp2['second_class_type'] == item3]
            tmp3['rank2'] = tmp3['unstability'].rank(ascending=True, method='min')
            data_temp2 = pd.concat([data_temp2, tmp3])
    results = pd.merge(results, data_temp2, how='left')
    results = results[['innercode', 'secucode', 'first_class_type', 'second_class_type', 'end_date', 'unstability',
                       'rank1', 'rank1_all_num', 'rank2', 'rank2_all_num']]
    DbHandleUtil.save('presave_asset_allocation_stability_rank', results, 'zhijunfund',
                      ext_sql="""delete from presave_asset_allocation_stability_rank """)

    return results


def get_tmp_fund_type(end_date):
    query = """
    select fi.InnerCode innercode, fi.SecuCode secucode, ft.first_class_type, ft.third_class_type second_class_type, ft.start_date
    from zhijunfund.fund_information fi join fund_hist_type ft 
    on fi.SecuCode = ft.secucode
    where fi.ListedState = 1 and fi.StartDate <= '{end_date}'
    or fi.expire_date > '{end_date}'
    """.format(end_date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 同类基金稳定性排名
def fund_asset_tmp_stability_rank():
    df = get_data()
    for j in range(1, 30):
        logger.info(j)
        last_date = (pd.to_datetime('today') - pd.offsets.QuarterEnd(j)).strftime("%Y-%m-%d")
        logger.info(last_date)
        if last_date < pd.to_datetime('2021-06-30').strftime("%Y-%m-%d"):
            break
        data1 = get_tmp_fund_type(last_date)
        data1 = data1.loc[data1.groupby('secucode')['start_date'].idxmax()]
        data2 = fund_asset_allocation_stability_tmp(last_date, df)
        logger.info(data2)
        data2 = data2[data2['unstability'] != 100]
        results = pd.DataFrame(pd.merge(data1, data2))
        tmp1_total = pd.DataFrame(results.groupby('first_class_type').size()).reset_index()
        tmp2_total = pd.DataFrame(results.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp1_total.rename(columns={0: "rank1_all_num"}, inplace=True)
        tmp2_total.rename(columns={0: "rank2_all_num"}, inplace=True)
        results = pd.merge(results, tmp1_total, how='left')
        results = pd.merge(results, tmp2_total, how='left')
        tmp1_list = tmp1_total['first_class_type'].tolist()
        data_temp1 = pd.DataFrame()
        for item1 in tmp1_list:
            tmp1 = results[results['first_class_type'] == item1]
            tmp1['rank1'] = tmp1['unstability'].rank(ascending=True, method='min')
            data_temp1 = pd.concat([data_temp1, tmp1])
        results = pd.merge(results, data_temp1, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = results[results['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2'] = tmp3['unstability'].rank(ascending=True, method='min')
                data_temp2 = pd.concat([data_temp2, tmp3])
        results = pd.merge(results, data_temp2, how='left')
        logger.info(len(results))
        results = results[['innercode', 'secucode', 'first_class_type', 'second_class_type', 'end_date', 'unstability',
                           'rank1', 'rank1_all_num', 'rank2', 'rank2_all_num']]
        logger.info(results)
        DbHandleUtil.save('presave_asset_allocation_stability_rank', results, 'zhijunfund')


# 大类资产配置效应
# 获取股债比例
def get_stock_bond_ratio(code):
    try:
        query = """
                select fi.InnerCode innercode, fi.SecuCode secucode, faa.report_date, faa.asset_type, faa.ratio_asset
                from fund_information fi join fund_assetallocation faa
                on fi.SecuCode=faa.secucode
                where fi.SecuCode = '%s'
                """ % code
        data1 = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
        interval_date = list(get_latest_five_years_quarterend_date())
        data1['report_date'] = list(map(lambda t: t.strftime("%Y-%m-%d"), data1['report_date']))
        data1 = data1[data1['report_date'].isin(interval_date)]
        data0_1 = data1[data1['asset_type'] == '股票']
        data0_2 = data1[data1['asset_type'] == '债券']
        data1 = pd.concat([data0_1, data0_2]).reset_index()
        if data1.empty:
            data2 = pd.DataFrame()
        else:
            data2 = pd.pivot_table(data1, index=['asset_type'], values=['ratio_asset'],
                                   columns=['report_date']).reset_index()
            data2 = pd.DataFrame(data2.fillna(value=0))
            data2_index = list(data2.columns.levels[1])[:-1]
            data2_columns = ['asset_type']
            data2_columns.extend(data2_index)
            data2.columns = data2_columns
        return data2
    except:
        return pd.DataFrame()


# 计算累计收益率
def cumror(netlist):
    return math.pow(netlist[-1] / netlist[0], 1) - 1


# 获取基准的区间收益率
def benchmark_cumror_return():
    benchmark_code1 = 'H11001'
    # benchmark_name1 = '中证全债指数'
    benchmark_code2 = '399300'
    # benchmark_name2 = '沪深300指数'
    benchmark1_rev = list()
    benchmark2_rev = list()
    columns = list()
    for i in sorted(range(1, 22), reverse=True):
        end_date = (pd.to_datetime('today') - offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
        start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(i + 1)).strftime("%Y-%m-%d")
        benchmark1 = index_price(benchmark_code1, start_date, end_date)
        benchmark2 = index_price(benchmark_code2, start_date, end_date)
        benchmark1 = benchmark1.rename(columns={'Tradingday': 'EndDate', 'ClosePrice': 'benchmark1'})
        benchmark2 = benchmark2.rename(columns={'Tradingday': 'EndDate', 'ClosePrice': 'benchmark2'})
        benchmark_cumror_rev1 = cumror(benchmark1.benchmark1.tolist())
        benchmark_cumror_rev2 = cumror(benchmark2.benchmark2.tolist())
        benchmark1_rev.append(benchmark_cumror_rev1)
        benchmark2_rev.append(benchmark_cumror_rev2)
        columns.append(end_date)
    results = pd.DataFrame([benchmark1_rev, benchmark2_rev], columns=columns)
    return results


# 取上市状态的基金
def get_fund_code_with_listed_state():
    query = """
    select distinct InnerCode innercode, SecuCode secucode, ListedState listed_state
    from fund_information
    where ListedState=1 or ListedState=9
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 计算大类资产配置收益
def cal_return_adjustment(fund, benchmark, code):
    # 计算不调仓前的收益率
    data2_benchmark = pd.DataFrame(benchmark.iloc[:, 1:]).reset_index(drop=True)
    data2_fund = pd.DataFrame(fund.iloc[:, 1:-1])
    data2_fund.columns = data2_benchmark.columns
    data2_temp = data2_fund.multiply(data2_benchmark)
    if data2_temp.shape[0] == 1:
        data2_temp.loc['return_before_adjustment'] = data2_temp.iloc[0, :]
    else:
        data2_temp.loc['return_before_adjustment'] = data2_temp.apply(lambda x: x.sum())
    # 计算调仓后的收益率
    data3_fund = fund.iloc[:, 2:]
    data3_temp = data3_fund.multiply(data2_benchmark)
    if data3_temp.shape[0] == 1:
        data3_temp.loc['return_after_adjustment'] = data3_temp.iloc[0, :]
    else:
        data3_temp.loc['return_after_adjustment'] = data3_temp.apply(lambda x: x.sum())
    # 计算配置收益
    result = data3_temp.loc['return_after_adjustment'] - data2_temp.loc['return_before_adjustment']
    if result.empty:
        result = pd.DataFrame()
    else:
        result = result.to_frame().T
        result.rename(index={0: code}, inplace=True)
        result.reset_index(inplace=True)
    return result


def cal_allocation_return():
    code_list = get_fund_code_with_listed_state()
    innercode_list = code_list['innercode'].tolist()
    code_list = code_list['secucode'].tolist()
    data_benchmark0 = benchmark_cumror_return()
    results = pd.DataFrame()
    for j in np.arange(len(code_list)):
        code = code_list[j]
        innercode = innercode_list[j]
        data_benchmark = data_benchmark0
        data_fund = get_stock_bond_ratio(code)
        date = list(data_fund.columns)[1:]
        # 仅有一种资产类型
        if data_fund.shape[0] == 1:
            if data_fund['asset_type'].tolist()[0] == "债券":
                data_benchmark = pd.DataFrame(data_benchmark.iloc[:1, :])
            else:
                data_benchmark = pd.DataFrame(data_benchmark.iloc[1:, :])
        if len(date) <= 1:
            results0 = pd.DataFrame()
        else:
            data_benchmark = pd.DataFrame(data_benchmark[date])
            tmp = cal_return_adjustment(data_fund, data_benchmark, code)
            if tmp.shape[1] == 21:
                tmp1 = tmp.iloc[:, -20:]
                tmp2 = tmp.iloc[:, -12:]
                tmp3 = tmp.iloc[:, -4:]
                result1 = pd.DataFrame([[innercode, code, np.nanmean(tmp1), 5]])
                result2 = pd.DataFrame([[innercode, code, np.nanmean(tmp2), 3]])
                result3 = pd.DataFrame([[innercode, code, np.nanmean(tmp3), 1]])
                results0 = pd.concat([result3, result2, result1], join="outer")
            elif tmp.shape[1] >= 13:
                tmp2 = tmp.iloc[:, -12:]
                tmp3 = tmp.iloc[:, -4:]
                result2 = pd.DataFrame([[innercode, code, np.nanmean(tmp2), 3]])
                result3 = pd.DataFrame([[innercode, code, np.nanmean(tmp3), 1]])
                results0 = pd.concat([result3, result2], join="outer")
            elif tmp.shape[1] >= 5:
                tmp3 = tmp.iloc[:, -4:]
                result3 = pd.DataFrame([[innercode, code, np.nanmean(tmp3), 1]])
                results0 = result3
            else:
                results0 = pd.DataFrame()
        results = pd.concat([results, results0], join="outer")
    end_date = (pd.to_datetime('today') - offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
    results['end_date'] = end_date
    results.columns = ['innercode', 'secucode', 'allocation_return', 'period', 'end_date']
    results.reset_index(drop=True, inplace=True)
    DbHandleUtil.save('presave_asset_allocation_return', results)
    return results


# 行业择时效应
# 获取基金的申万分类数据
def industry_to_secucode_by_sw():
    industry_code_list = ['801010', '801020', '801030', '801040', '801050', '801080', '801110', '801120', '801130',
                          '801140', '801150', '801160', '801170', '801180', '801200', '801210', '801230', '801710',
                          '801720', '801730', '801740', '801750', '801760', '801770', '801780', '801790', '801880',
                          '801890']
    industry = ['农林牧渔', '采掘', '化工', '钢铁', '有色金属', '电子', '家用电器', '食品饮料', '纺织服装', '轻工制造', '医药生物', '公用事业', '交通运输', '房地产',
                '商业贸易', '休闲服务', '综合', '建筑材料', '建筑装饰', '电气设备', '国防军工', '计算机', '传媒', '通信', '银行', '非银金融', '汽车', '机械设备']
    data0 = pd.concat([pd.Series(industry_code_list), pd.Series(industry)], axis=1)
    data0.columns = ['industry_code', 'industry']
    return data0


def get_index_daily_growth_by_sw(code):
    query = """
    select index_code as industry_code, growth_rate, end_date
    from index_daily_quote
    where index_code = {code}
    """.format(code=code)
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    data.sort_values(by='end_date', inplace=True, ascending=True)
    return data


def cal_industry_index_interval_growth_rate():
    interval_date = list(get_latest_five_years_quarterend_date())
    data0 = industry_to_secucode_by_sw()
    industry_list = data0['industry_code'].tolist()
    industry = data0['industry'].tolist()
    results = pd.DataFrame()
    for i in np.arange(len(industry_list)):
        result = [industry_list[i], industry[i]]
        data0_tmp = get_index_daily_growth_by_sw(code=industry_list[i])
        for period_start in np.arange(len(interval_date) - 1):
            data_tmp = data0_tmp[data0_tmp['end_date'] >= interval_date[period_start]]
            data_tmp = data_tmp[data_tmp['end_date'] <= interval_date[period_start + 1]]
            if data_tmp.empty:
                data_tmp = 0
            else:
                data_tmp = (1 + data_tmp['growth_rate']).cumprod().values[-1] - 1
            result.append(data_tmp)
        results = results.append([result])
    results_columns0 = interval_date[1:]
    results_column1 = ['industry_code', 'industry']
    results_column1.extend(results_columns0)
    results.columns = results_column1
    return results


def get_industry_information(code):
    try:
        query = """
                           select fi.SecuCode secucode, fia.report_date, fia.industry, fia.ratio_nv
                           from fund_information fi join fund_industryallocation fia
                           on fi.SecuCode=fia.secucode
                           where fi.SecuCode = '%s' and fia.standard=24 and fia.port_type=0
                           """ % code
        data1 = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
        data2 = industry_to_secucode_by_sw()
        data = pd.merge(data2, data1)
        # data1['report_date'] = list(map(lambda t: datetime.datetime.date(t), data1['report_date']))
        interval_date = list(get_latest_five_years_quarterend_date())
        data['report_date'] = list(map(lambda t: t.strftime("%Y-%m-%d"), data['report_date']))
        data = data[data['report_date'].isin(interval_date)]
        return data
    except:
        return pd.DataFrame()


def cal_industry_timing(data_fund, index_growth_rate0):
    industry = list(set(data_fund['industry_code']))
    index_growth_rate = index_growth_rate0[index_growth_rate0['industry_code'].isin(industry)]
    date = list(data_fund.columns)
    date.remove("industry")
    date.remove("industry_code")
    if len(date) < 2:
        result = pd.DataFrame()
    else:
        index_growth_rate = pd.DataFrame(index_growth_rate[date[1:]]).reset_index(drop=True)
        # 计算不调仓前的growth rate
        data2_fund = pd.DataFrame(data_fund.iloc[:, 2:-1])
        data2_fund.columns = index_growth_rate.columns
        data2_temp = data2_fund.multiply(index_growth_rate)
        data2_temp.loc['return_before_adjustment'] = data2_temp.apply(lambda x: x.sum())
        # 计算调仓后的growth rate
        data3_fund = data_fund.iloc[:, 3:]
        data3_temp = data3_fund.multiply(index_growth_rate)
        data3_temp.loc['return_after_adjustment'] = data3_temp.apply(lambda x: x.sum())
        # 计算配置收益
        result = data3_temp.loc['return_after_adjustment', :] - data2_temp.loc['return_before_adjustment', :]
        if result.empty:
            result = pd.DataFrame()
        else:
            result = result.to_frame().T
    return result


def cal_industry_timing_growth_rate():
    code_list = get_fund_code_with_listed_state()
    innercode_list = code_list['innercode'].tolist()
    code_list = code_list['secucode'].tolist()
    index_growth_rate0 = cal_industry_index_interval_growth_rate()
    results = pd.DataFrame()
    for j in np.arange(len(code_list)):
        code = code_list[j]
        innercode = innercode_list[j]
        try:
            data = get_industry_information(code)
            if data.empty:
                result = pd.DataFrame()
                results = pd.concat([results, result], join="outer")
            else:
                tmp0 = sorted(list(set(data['report_date'])))
                if (len(tmp0) - 1) // 4 < 1:
                    result = pd.DataFrame()
                    results = pd.concat([results, result], join="outer")
                    continue
                elif (len(tmp0) - 1) // 4 < 3:
                    tmp_len = [1]
                elif (len(tmp0) - 1) // 4 < 5:
                    tmp_len = [1, 3]
                else:
                    tmp_len = [1, 3, 5]
                for i in tmp_len:
                    tmp = tmp0[-(i * 4 + 1):]
                    data1 = data[data['report_date'].isin(tmp)]
                    if data1.empty:
                        result = pd.DataFrame()
                        results = pd.concat([results, result], join="outer")
                    else:
                        data_fund = pd.pivot_table(data1, index=['industry_code', 'industry'],
                                                   columns=['report_date']).reset_index()
                        data_fund = pd.DataFrame(data_fund.fillna(value=0))
                        tmp.insert(0, 'industry')
                        tmp.insert(0, 'industry_code')
                        data_fund.columns = tmp
                        data_fund = data_fund.fillna(0)
                        result = cal_industry_timing(data_fund, index_growth_rate0)
                        result['period'] = i
                        result.rename(index={0: code}, inplace=True)
                        result.reset_index(inplace=True)
                        result = result.fillna(0)
                        result_temp = result.iloc[:, 1:-1]
                        result['timing_return'] = result_temp.mean(axis=1)
                        result['innercode'] = innercode
                        result = result[['innercode', 'index', 'timing_return', 'period']]
                        results = pd.concat([results, result], join="outer")
        except:
            result = pd.DataFrame()
            results = pd.concat([results, result], join="outer")
    results.columns = ['innercode', 'secucode', 'timing_return', 'period']
    t_now = datetime.datetime.today()
    t_end = pd.to_datetime(t_now) - pd.offsets.QuarterEnd(1)
    end_date = t_end.strftime("%Y-%m-%d")
    results['end_date'] = end_date
    DbHandleUtil.save('presave_fund_industry_timing_return', results)
    return results


# 获利概率同类排名
# 获取innercode及duration
def get_fund_code_with_duration():
    query = """
    select distinct InnerCode innercode, SecuCode secucode, Duration duration, StartDate start_date
    from fund_information
    where ListedState = 1 or ListedState = 9
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 计算不同区间持有3个月的获利概率
def get_rolling_return(asset_return):
    asset_return = asset_return[['EndDate', 'complex_log_return']]
    # 识别周频数据，并进行相应处理
    tradingdays = get_period_tradingdays(start_date=asset_return['EndDate'].iloc[0],
                                         end_date=asset_return['EndDate'].iloc[-1], if_hk=0)
    tradingdays_gap = tradingdays['EndDate'] - tradingdays['EndDate'].shift(1)
    large_gap_benchmark = tradingdays_gap[tradingdays_gap >= pd.Timedelta(days=4)]
    asset_EndDate_gap = asset_return['EndDate'] - asset_return['EndDate'].shift(1)
    large_gap_fund = asset_EndDate_gap[asset_EndDate_gap >= pd.Timedelta(days=4)]
    if len(large_gap_fund) - len(large_gap_benchmark) >= 0.1 * len(tradingdays):
        asset_return = asset_return.resample('W', on='EndDate')[['complex_log_return']].sum()
    else:
        asset_return = asset_return.set_index('EndDate')
    # rolling
    periods_name = ['90_d']
    periods_time = [66]
    holding_return = {}
    for i in range(1):
        period = periods_name[i]
        period_time = periods_time[i]
        rolling_return = asset_return.rolling(int(period_time)).sum()
        rolling_return = rolling_return.dropna().reset_index(drop=True)
        if not rolling_return.empty:
            holding_return[period] = {}
            total = len(rolling_return)
            tmp1 = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0, upper=0.02))
            if tmp1.empty:
                holding_return[period]['0_p2'] = 0
            else:
                holding_return[period]['0_p2'] = tmp1.count().iloc[0] / total
            tmp2 = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0.02, upper=0.05))
            if tmp2.empty:
                holding_return[period]['p2_p5'] = 0
            else:
                holding_return[period]['p2_p5'] = tmp2.count().iloc[0] / total
            tmp3 = rolling_return.query(
                "complex_log_return >= {lower} and complex_log_return < {upper}".format(
                    lower=0.05, upper=0.1))
            if tmp3.empty:
                holding_return[period]['p5_p10'] = 0
            else:
                holding_return[period]['p5_p10'] = tmp3.count().iloc[0] / total
            tmp4 = rolling_return.query(
                "complex_log_return >= {lower}".format(
                    lower=0.1))
            if tmp4.empty:
                holding_return[period]['p10'] = 0
            else:
                holding_return[period]['p10'] = tmp4.count().iloc[0] / total
        else:
            holding_return[period] = {}
    return holding_return


def get_return_forecast(fund_innercode, start_date, end_date):
    asset_return = get_fund_historical_nv_and_return(
        fund_innercode, start_date, end_date)
    if len(asset_return) < 22:
        return {}
    asset_return = asset_return.iloc[1:]
    holding_return_fund = get_rolling_return(asset_return)
    holding_return = {'fund': holding_return_fund}
    tmp = pd.DataFrame(holding_return_fund).loc[['p10', 'p5_p10', 'p2_p5', '0_p2']]
    cum_freq_fund = tmp.cumsum()
    if cum_freq_fund.empty:
        return {}
    return_freq = {'fund': cum_freq_fund.loc[['p10', 'p5_p10', '0_p2']].reset_index()}
    holding_return['return_freq'] = return_freq
    return holding_return


def get_return_probability():
    code_list = get_fund_code_with_duration()
    code_list1 = code_list[code_list['duration'] > 1825]['innercode'].tolist()
    code_list2 = code_list[code_list['duration'] > 1095]['innercode'].tolist()
    code_list3 = code_list[code_list['duration'] > 365]['innercode'].tolist()
    today = datetime.datetime.today()
    end_date = str(today)[:10]
    results1 = pd.DataFrame()
    if len(code_list1) != 0:
        for code in code_list1:
            start_date = str(today - relativedelta(years=5))[:10]
            try:
                fund_return = get_return_forecast(code, start_date, end_date)
            except:
                fund_return = dict()
            if len(fund_return) > 0:
                fund_return = fund_return['return_freq']['fund']
                p0 = fund_return[['90_d']]
                p0_90 = p0.loc[2].to_list()
                p5_90 = p0.loc[1].to_list()
                p10_90 = p0.loc[0].to_list()
                result = pd.DataFrame([[code, p0_90[0], p5_90[0], p10_90[0]]])
            else:
                result = pd.DataFrame()
            results1 = pd.concat([results1, result], join="outer")
        results1.columns = ['innercode', 'p0_5', 'p5_5', 'p10_5']
    results2 = pd.DataFrame()
    if len(code_list2) != 0:
        for code in code_list2:
            start_date = str(today - relativedelta(years=3))[:10]
            try:
                fund_return = get_return_forecast(code, start_date, end_date)
            except:
                fund_return = dict()
            if len(fund_return) > 0:
                fund_return = fund_return['return_freq']['fund']
                p0 = fund_return[['90_d']]
                p0_90 = p0.loc[2].to_list()
                p5_90 = p0.loc[1].to_list()
                p10_90 = p0.loc[0].to_list()
                result = pd.DataFrame([[code, p0_90[0], p5_90[0], p10_90[0]]])
            else:
                result = pd.DataFrame()
            results2 = pd.concat([results2, result], join="outer")
        results2.columns = ['innercode', 'p0_3', 'p5_3', 'p10_3']
    results3 = pd.DataFrame()
    if len(code_list3) != 0:
        for code in code_list3:
            start_date = str(today - relativedelta(years=1))[:10]
            try:
                fund_return = get_return_forecast(code, start_date, end_date)
            except:
                fund_return = dict()
            if len(fund_return) > 0:
                fund_return = fund_return['return_freq']['fund']
                p0 = fund_return[['90_d']]
                p0_90 = p0.loc[2].to_list()
                p5_90 = p0.loc[1].to_list()
                p10_90 = p0.loc[0].to_list()
                result = pd.DataFrame([[code, p0_90[0], p5_90[0], p10_90[0]]])
            else:
                result = pd.DataFrame()
            results3 = pd.concat([results3, result], join="outer")
        results3.columns = ['innercode', 'p0_1', 'p5_1', 'p10_1']
    if not results1.empty:
        results = pd.merge(results1, results2, how="outer")
        results = pd.merge(results, results3, how="outer")
    elif not results2.empty:
        results = pd.merge(results2, results3, how="outer")
    elif not results3.empty:
        results = results3
    else:
        results = pd.DataFrame()
    return results


# 计算收益概率同类排名
def get_return_probability_rank():
    data0 = get_return_probability()
    data1 = get_fund_type()
    data = pd.merge(data1, data0, how="left")
    data.fillna(np.nan)
    for p in ["1", "3", "5"]:
        try:
            tmp = data[~data['p0_' + p].isna()]
            tmp = tmp.sort_values(by='p0_' + p, ascending=False)
            tmp1_total = pd.DataFrame(tmp.groupby('first_class_type').size()).reset_index()
            tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
            tmp1_total.rename(columns={0: "rank1_all_num_p0_" + p}, inplace=True)
            tmp2_total.rename(columns={0: "rank2_all_num_p0_" + p}, inplace=True)
            data = pd.merge(data, tmp1_total, how='left')
            data = pd.merge(data, tmp2_total, how='left')
            tmp1_list = tmp1_total['first_class_type'].tolist()
            data_temp1 = pd.DataFrame()
            for item1 in tmp1_list:
                tmp1 = tmp[tmp['first_class_type'] == item1]
                tmp1['rank1_p0_' + p] = list(range(1, len(tmp1) + 1))
                data_temp1 = pd.concat([data_temp1, tmp1])
            data = pd.merge(data, data_temp1, how='left')
            tmp2_list = list(set(tmp2_total['first_class_type']))
            data_temp2 = pd.DataFrame()
            for item2 in tmp2_list:
                tmp2 = tmp[tmp['first_class_type'] == item2]
                tmp3_list = list(set(tmp2['second_class_type']))
                for item3 in tmp3_list:
                    tmp3 = tmp2[tmp2['second_class_type'] == item3]
                    tmp3['rank2_p0_' + p] = list(range(1, len(tmp3) + 1))
                    data_temp2 = pd.concat([data_temp2, tmp3])
            data = pd.merge(data, data_temp2, how='left')

            tmp = data[~data['p5_' + p].isna()]
            tmp = tmp.sort_values(by='p5_' + p, ascending=False)
            tmp1_total = pd.DataFrame(tmp.groupby('first_class_type').size()).reset_index()
            tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
            tmp1_total.rename(columns={0: "rank1_all_num_p5_" + p}, inplace=True)
            tmp2_total.rename(columns={0: "rank2_all_num_p5_" + p}, inplace=True)
            data = pd.merge(data, tmp1_total, how='left')
            data = pd.merge(data, tmp2_total, how='left')
            tmp1_list = tmp1_total['first_class_type'].tolist()
            data_temp1 = pd.DataFrame()
            for item1 in tmp1_list:
                tmp1 = tmp[tmp['first_class_type'] == item1]
                tmp1['rank1_p5_' + p] = list(range(1, len(tmp1) + 1))
                data_temp1 = pd.concat([data_temp1, tmp1])
            data = pd.merge(data, data_temp1, how='left')
            tmp2_list = list(set(tmp2_total['first_class_type']))
            data_temp2 = pd.DataFrame()
            for item2 in tmp2_list:
                tmp2 = tmp[tmp['first_class_type'] == item2]
                tmp3_list = list(set(tmp2['second_class_type']))
                for item3 in tmp3_list:
                    tmp3 = tmp2[tmp2['second_class_type'] == item3]
                    tmp3['rank2_p5_' + p] = list(range(1, len(tmp3) + 1))
                    data_temp2 = pd.concat([data_temp2, tmp3])
            data = pd.merge(data, data_temp2, how='left')

            tmp = data[~data['p10_' + p].isna()]
            tmp = tmp.sort_values(by='p10_' + p, ascending=False)
            tmp1_total = pd.DataFrame(tmp.groupby('first_class_type').size()).reset_index()
            tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
            tmp1_total.rename(columns={0: "rank1_all_num_p10_" + p}, inplace=True)
            tmp2_total.rename(columns={0: "rank2_all_num_p10_" + p}, inplace=True)
            data = pd.merge(data, tmp1_total, how='left')
            data = pd.merge(data, tmp2_total, how='left')
            tmp1_list = tmp1_total['first_class_type'].tolist()
            data_temp1 = pd.DataFrame()
            for item1 in tmp1_list:
                tmp1 = tmp[tmp['first_class_type'] == item1]
                tmp1['rank1_p10_' + p] = list(range(1, len(tmp1) + 1))
                data_temp1 = pd.concat([data_temp1, tmp1])
            data = pd.merge(data, data_temp1, how='left')
            tmp2_list = list(set(tmp2_total['first_class_type']))
            data_temp2 = pd.DataFrame()
            for item2 in tmp2_list:
                tmp2 = tmp[tmp['first_class_type'] == item2]
                tmp3_list = list(set(tmp2['second_class_type']))
                for item3 in tmp3_list:
                    tmp3 = tmp2[tmp2['second_class_type'] == item3]
                    tmp3['rank2_p10_' + p] = list(range(1, len(tmp3) + 1))
                    data_temp2 = pd.concat([data_temp2, tmp3])
            data = pd.merge(data, data_temp2, how='left')
        except:
            pass
    data['end_date'] = pd.to_datetime("today")
    data = data[['innercode', 'secucode', 'end_date',
                 'p0_1', 'p0_3', 'p0_5', 'p5_1', 'p5_3', 'p5_5', 'p10_1', 'p10_3', 'p10_5',
                 'first_class_type', 'second_class_type', 'rank1_p0_1', 'rank1_p0_3', 'rank1_p0_5',
                 'rank1_p5_1', 'rank1_p5_3', 'rank1_p5_5', 'rank1_p10_1', 'rank1_p10_3', 'rank1_p10_5',
                 'rank1_all_num_p0_1', 'rank1_all_num_p0_3', 'rank1_all_num_p0_5', 'rank1_all_num_p5_1',
                 'rank1_all_num_p5_3', 'rank1_all_num_p5_5', 'rank1_all_num_p10_1', 'rank1_all_num_p10_3',
                 'rank1_all_num_p10_5', 'rank2_p0_1', 'rank2_p0_3', 'rank2_p0_5', 'rank2_p5_1', 'rank2_p5_3',
                 'rank2_p5_5', 'rank2_p10_1', 'rank2_p10_3', 'rank2_p10_5', 'rank2_all_num_p0_1',
                 'rank2_all_num_p0_3', 'rank2_all_num_p0_5', 'rank2_all_num_p5_1', 'rank2_all_num_p5_3',
                 'rank2_all_num_p5_5', 'rank2_all_num_p10_1', 'rank2_all_num_p10_3', 'rank2_all_num_p10_5']]
    DbHandleUtil.save('presave_return_probability_rank', data)
    return data


# 判断月度收益分布稳定/极端
def get_fund_monthly_return(fund_secucode):
    query = """
    select secucode, end_date, monthly_return
    from mf_monthly_ret
    where secucode = '{secucode}'
    order by end_date
    """.format(secucode=fund_secucode)
    fund_monthly_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    query2 = """
    select InnerCode innercode, SecuCode secucode
    from fund_information
    """
    data = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    fund_monthly_return = pd.merge(data, fund_monthly_return, how="right")
    fund_monthly_return.sort_values(by="end_date", inplace=True, ascending=False)
    return fund_monthly_return


def monthly_distribution_stability(innercode, fund_secucode):
    data0 = get_fund_monthly_return(fund_secucode)
    if data0.shape[0] >= 36:
        end_date = data0['end_date'].max()
        data0 = pd.DataFrame(data0.iloc[:36, :])
        tmp1 = (pd.Series(data0['monthly_return'])).reset_index(drop=True)
        tmp2 = tmp1.describe()
        q1 = tmp2['25%']
        q3 = tmp2['75%']
        iqr = q3 - q1
        threshold = q1 - 1.5 * iqr
        tmp3 = pd.Series(np.ones(tmp1.shape[0]) * threshold)
        result1 = tmp1.kurt()
        result2 = list((tmp1 < tmp3)).count(True)
        result3 = result2 / tmp1.shape[0]
    elif data0.shape[0] >= 12:
        end_date = data0['end_date'].max()
        tmp1 = (pd.Series(data0['monthly_return'])).reset_index(drop=True)
        tmp2 = tmp1.describe()
        q1 = tmp2['25%']
        q3 = tmp2['75%']
        iqr = q3 - q1
        threshold = q1 - 1.5 * iqr
        tmp3 = pd.Series(np.ones(tmp1.shape[0]) * threshold)
        result1 = tmp1.kurt()
        result2 = list((tmp1 < tmp3)).count(True)
        result3 = result2 / tmp1.shape[0]
    else:
        end_date = pd.to_datetime("today")
        tmp1 = pd.Series()
        result1 = np.nan
        result2 = np.nan
        result3 = np.nan
    results = [innercode, fund_secucode, result1, result2, tmp1.shape[0], result3, end_date]
    return results


def monthly_distribution_stability_all():
    code_list = get_fund_code_with_duration()
    innercode_list = code_list['innercode'].tolist()
    code_list = code_list['secucode'].tolist()
    results = pd.DataFrame()
    for j in np.arange(len(code_list)):
        innercode = innercode_list[j]
        code = code_list[j]
        data0 = monthly_distribution_stability(innercode, code)
        results = results.append([data0])
    results.reset_index(drop=True, inplace=True)
    results.columns = ['innercode', 'secucode', 'kurtosis', 'threshold_count', 'total_count', 'outliers_ratio',
                       'end_date']
    results.sort_values(by="outliers_ratio", inplace=True, ascending=False)
    results.reset_index(drop=True, inplace=True)
    results = results[
        ['innercode', 'secucode', 'end_date', 'kurtosis', 'threshold_count', 'total_count', 'outliers_ratio']]
    DbHandleUtil.save('presave_monthly_distribution_stability', results)
    return results


# 计算最大回撤同类排名（一级和二级）
# 获取最大回撤数据
def get_fund_code_with_start_date():
    query = """
    select distinct InnerCode innercode, SecuCode secucode, ListedState listed_state, Startstart_date
    from fund_information
    where ListedState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


def get_fund_code_for_join():
    query = """
        select distinct InnerCode innercode, SecuCode secucode
        from fund_information
        """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


def get_maxretrace():
    query = """
    select mf.secucode, mf.end_date, mf.maximum_drawdown_1, mf.maximum_drawdown_3, mf.maximum_drawdown_6, mf.maximum_drawdown_12,
    mf.maximum_drawdown_36, mf.maximum_drawdown_60, mf.rank_1, mf.rank_3, mf.rank_6, mf.rank_12, mf.rank_36, mf.rank_60, mf.rank_all_num_1,
    mf.rank_all_num_3, mf.rank_all_num_6, mf.rank_all_num_12, mf.rank_all_num_36, mf.rank_all_num_60, ft.first_class_type, ft.third_class_type second_class_type
    from zhijunfund.mf_maximum_drawdown mf inner join zhijunfund.fund_type ft
    on mf.secucode = ft.secucode
    where end_date = (select max(end_date) from zhijunfund.mf_maximum_drawdown)
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 获取熊市时段及计算相应时段的最大回撤数据
def get_bear_period():
    query = """
    select Scenario, Start_Date, End_Date 
    from Scenarios_Record
    where Scenario='单边下行' or Scenario='震荡下行'
    """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


def get_fund_netvaluere_by_period_by_innercode(fund_code, start, end):
    try:
        query = """
        SELECT innercode, end_date, complexnv, complex_log_return fund_return
        FROM mf_return
        WHERE innercode = %s
        and end_date >= '%s'
        and end_date < '%s'
        """ % (fund_code, start, end)
        complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        complexnv = complexnv.sort_values(by='end_date')
        return complexnv
    finally:
        pass


def cal_maxretrace_bear_period():
    data0 = get_bear_period()
    code_list = get_fund_code_with_start_date()
    start_date_list = code_list['start_date'].tolist()
    code_list = code_list['innercode'].tolist()
    results = pd.DataFrame()
    for j in np.arange(len(code_list)):
        result = [code_list[j]]
        start_date = start_date_list[j]
        for i in np.arange(data0.shape[0]):
            tmp_start = data0.iloc[i, :]['Start_Date']
            tmp_end = data0.iloc[i, :]['End_Date']
            if start_date < tmp_start:
                nv = get_fund_netvaluere_by_period_by_innercode(code_list[j], tmp_start, tmp_end)
                if not nv.empty:
                    netlist = nv.complexnv.tolist()
                    bear_maxretrace = maxretrace(netlist)
                else:
                    bear_maxretrace = np.nan
            else:
                bear_maxretrace = np.nan
            result.append(bear_maxretrace)
        results = results.append([result])
    results_columns = ["innercode"]
    for i in np.arange(data0.shape[0]):
        if data0.iloc[i, :]['Scenario'] == '震荡下行':
            tmp = 'shockdown'
        else:
            tmp = 'straightdown'
        results_columns.append('maximum_drawdown_' + tmp)
    results.columns = results_columns
    results_type = get_fund_type()
    data = pd.merge(results_type, results, how="right")
    period = ['shockdown', 'straightdown']
    for p in period:
        tmp = data[~data['maximum_drawdown_' + p].isna()]
        tmp = tmp.sort_values(by='maximum_drawdown_' + p, ascending=True)  # changed order, syl
        tmp1_total = pd.DataFrame(tmp.groupby(['first_class_type']).size()).reset_index()
        tmp1_total.rename(columns={0: "rank1_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp1_total, how='left')
        tmp1_list = list(set(tmp1_total['first_class_type']))
        data_temp1 = pd.DataFrame()
        for item1 in tmp1_list:
            tmp1 = tmp[tmp['first_class_type'] == item1]
            tmp1['rank1_' + p] = list(range(1, len(tmp1) + 1))
            data_temp1 = pd.concat([data_temp1, tmp1])
        data = pd.merge(data, data_temp1, how='left')
    data.reset_index(drop=True, inplace=True)
    return data


# 计算同类排名
def get_maxretrace_rank():
    data0 = get_maxretrace()
    data0_pre = get_fund_code_for_join()
    data0 = pd.merge(data0_pre, data0, how="right")
    data1 = cal_maxretrace_bear_period()
    data = pd.merge(data0, data1, how='left')
    period = ['1', '3', '6', '12', '36', '60', 'shockdown', 'straightdown']
    for p in period:
        tmp = data[~data['maximum_drawdown_' + p].isna()]
        tmp = tmp.sort_values(by='maximum_drawdown_' + p, ascending=True)  # changed order, syl
        tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp2_total.rename(columns={0: "rank2_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp2_total, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = tmp[tmp['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2_' + p] = list(range(1, len(tmp3) + 1))
                data_temp2 = pd.concat([data_temp2, tmp3])
        data = pd.merge(data, data_temp2, how='left')
        data.rename(columns={"rank_all_num_" + p: "rank1_all_num_" + p, "rank_" + p: "rank1_" + p}, inplace=True)
    data = data[['innercode', 'secucode', 'end_date', 'first_class_type', 'second_class_type',
                 'maximum_drawdown_1', 'maximum_drawdown_3', 'maximum_drawdown_6', 'maximum_drawdown_12',
                 'maximum_drawdown_36', 'maximum_drawdown_60', 'maximum_drawdown_shockdown',
                 'maximum_drawdown_straightdown',
                 'rank1_1', 'rank1_3', 'rank1_6', 'rank1_12', 'rank1_36', 'rank1_60',
                 'rank1_shockdown', 'rank1_straightdown', 'rank1_all_num_1', 'rank1_all_num_3', 'rank1_all_num_6',
                 'rank1_all_num_12',
                 'rank1_all_num_36', 'rank1_all_num_60', 'rank1_all_num_shockdown', 'rank1_all_num_straightdown',
                 'rank2_1', 'rank2_3', 'rank2_6', 'rank2_12', 'rank2_36', 'rank2_60', 'rank2_shockdown',
                 'rank2_straightdown',
                 'rank2_all_num_1', 'rank2_all_num_3', 'rank2_all_num_6', 'rank2_all_num_12', 'rank2_all_num_36',
                 'rank2_all_num_60',
                 'rank2_all_num_shockdown', 'rank2_all_num_straightdown']]
    DbHandleUtil.save('presave_maximum_drawdown_rank', data)
    return data


# 计算年化波动率同类排名（一级和二级）
# 获取年化波动率数据
def get_volatility():
    query = """
        select mf.secucode, mf.end_date, mf.volatility_1, mf.volatility_3, mf.volatility_6, mf.volatility_12,
        mf.volatility_36, mf.volatility_60, mf.rank_1, mf.rank_3, mf.rank_6, mf.rank_12, mf.rank_36, mf.rank_60, mf.rank_all_num_1,
        mf.rank_all_num_3, mf.rank_all_num_6, mf.rank_all_num_12, mf.rank_all_num_36, mf.rank_all_num_60, ft.first_class_type, ft.third_class_type second_class_type
        from mf_volatility mf inner join fund_type ft
        on mf.secucode = ft.secucode
        where end_date = (select max(end_date) from mf_volatility)
        """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 计算熊市中年化波动率
def cal_volatility_bear_period():
    data0 = get_bear_period()
    code_list = get_fund_code_with_start_date()
    start_date_list = code_list['start_date'].tolist()
    code_list = code_list['innercode'].tolist()
    results = pd.DataFrame()
    for j in np.arange(len(code_list)):
        result = [code_list[j]]
        start_date = start_date_list[j]
        for i in np.arange(data0.shape[0]):
            tmp_start = data0.iloc[i, :]['Start_Date']
            tmp_end = data0.iloc[i, :]['End_Date']
            if start_date < tmp_start:
                nv = get_fund_netvaluere_by_period_by_innercode(code_list[j], tmp_start, tmp_end)
                if not nv.empty:
                    netlist = nv.complexnv.tolist()
                    bear_volatility = volatility(netlist)
                else:
                    bear_volatility = np.nan
            else:
                bear_volatility = np.nan
            result.append(bear_volatility)
        results = results.append([result])
    results_columns = ["innercode"]
    for i in np.arange(data0.shape[0]):
        if data0.iloc[i, :]['Scenario'] == '震荡下行':
            tmp = 'shockdown'
        else:
            tmp = 'straightdown'
        results_columns.append('volatility_' + tmp)
    results.columns = results_columns
    results_type = get_fund_type()
    data = pd.merge(results_type, results, how="right")
    period = ['shockdown', 'straightdown']
    for p in period:
        tmp = data[~data['volatility_' + p].isna()]
        tmp = tmp.sort_values(by='volatility_' + p, ascending=True)  # changed order, syl
        tmp1_total = pd.DataFrame(tmp.groupby(['first_class_type']).size()).reset_index()
        tmp1_total.rename(columns={0: "rank1_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp1_total, how='left')
        tmp1_list = list(set(tmp1_total['first_class_type']))
        data_temp1 = pd.DataFrame()
        for item1 in tmp1_list:
            tmp1 = tmp[tmp['first_class_type'] == item1]
            tmp1['rank1_' + p] = list(range(1, len(tmp1) + 1))
            data_temp1 = pd.concat([data_temp1, tmp1])
        data = pd.merge(data, data_temp1, how='left')
    data.reset_index(drop=True, inplace=True)
    return data


# 计算同类排名
def get_volatility_rank():
    data0 = get_volatility()
    data0_pre = get_fund_code_for_join()
    data0 = pd.merge(data0_pre, data0, how="right")
    data1 = cal_volatility_bear_period()
    data = pd.merge(data0, data1, how='left')
    period = ['1', '3', '6', '12', '36', '60', 'shockdown', 'straightdown']
    for p in period:
        tmp = data[~data['volatility_' + p].isna()]
        tmp = tmp.sort_values(by='volatility_' + p, ascending=True)  # changed order, syl
        tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp2_total.rename(columns={0: "rank2_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp2_total, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = tmp[tmp['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2_' + p] = list(range(1, len(tmp3) + 1))
                data_temp2 = pd.concat([data_temp2, tmp3])
        data = pd.merge(data, data_temp2, how='left')
        data.rename(columns={"rank_all_num_" + p: "rank1_all_num_" + p, "rank_" + p: "rank1_" + p}, inplace=True)
    data = data[['innercode', 'secucode', 'end_date', 'first_class_type', 'second_class_type',
                 'volatility_1', 'volatility_3', 'volatility_6', 'volatility_12',
                 'volatility_36', 'volatility_60', 'volatility_shockdown', 'volatility_straightdown',
                 'rank1_1', 'rank1_3', 'rank1_6', 'rank1_12', 'rank1_36', 'rank1_60', 'rank1_shockdown',
                 'rank1_straightdown', 'rank1_all_num_1', 'rank1_all_num_3', 'rank1_all_num_6', 'rank1_all_num_12',
                 'rank1_all_num_36',
                 'rank1_all_num_60', 'rank1_all_num_shockdown', 'rank1_all_num_straightdown', 'rank2_1', 'rank2_3',
                 'rank2_6', 'rank2_12', 'rank2_36', 'rank2_60', 'rank2_shockdown', 'rank2_straightdown',
                 'rank2_all_num_1', 'rank2_all_num_3', 'rank2_all_num_6',
                 'rank2_all_num_12', 'rank2_all_num_36', 'rank2_all_num_60', 'rank2_all_num_shockdown',
                 'rank2_all_num_straightdown']]
    DbHandleUtil.save('presave_volatility_rank', data)
    return data


# 计算夏普比率同类排名（一级和二级）
# 获取夏普比率数据
def get_sharpe():
    query = """
        select mf.secucode, mf.end_date, mf.sharpe_1, mf.sharpe_3, mf.sharpe_6, mf.sharpe_12,
        mf.sharpe_36, mf.sharpe_60, mf.rank_1, mf.rank_3, mf.rank_6, mf.rank_12, mf.rank_36, mf.rank_60, mf.rank_all_num_1,
        mf.rank_all_num_3, mf.rank_all_num_6, mf.rank_all_num_12, mf.rank_all_num_36, mf.rank_all_num_60, ft.first_class_type, ft.third_class_type second_class_type
        from mf_sharpe mf inner join fund_type ft
        on mf.secucode = ft.secucode
        where end_date = (select max(end_date) from mf_sharpe)
        """
    data = pd.read_sql(query, DbUtil.get_conn("zhijunfund"))
    return data


# 计算同类排名
def get_sharpe_rank():
    data0 = get_sharpe()
    data0_pre = get_fund_code_for_join()
    data = pd.merge(data0_pre, data0, how="right")
    period = ['1', '3', '6', '12', '36', '60']
    for p in period:
        tmp = data[~data['sharpe_' + p].isna()]
        tmp = tmp.sort_values(by='sharpe_' + p, ascending=False)
        tmp2_total = pd.DataFrame(tmp.groupby(['first_class_type', 'second_class_type']).size()).reset_index()
        tmp2_total.rename(columns={0: "rank2_all_num_" + p}, inplace=True)
        data = pd.merge(data, tmp2_total, how='left')
        tmp2_list = list(set(tmp2_total['first_class_type']))
        data_temp2 = pd.DataFrame()
        for item2 in tmp2_list:
            tmp2 = tmp[tmp['first_class_type'] == item2]
            tmp3_list = list(set(tmp2['second_class_type']))
            for item3 in tmp3_list:
                tmp3 = tmp2[tmp2['second_class_type'] == item3]
                tmp3['rank2_' + p] = list(range(1, len(tmp3) + 1))
                data_temp2 = pd.concat([data_temp2, tmp3])
        data = pd.merge(data, data_temp2, how='left')
        data.rename(columns={"rank_all_num_" + p: "rank1_all_num_" + p, "rank_" + p: "rank1_" + p}, inplace=True)
    data = data[['innercode', 'secucode', 'end_date', 'first_class_type', 'second_class_type',
                 'sharpe_1', 'sharpe_3', 'sharpe_6', 'sharpe_12', 'sharpe_36', 'sharpe_60',
                 'rank1_1', 'rank1_3', 'rank1_6', 'rank1_12', 'rank1_36', 'rank1_60',
                 'rank1_all_num_1', 'rank1_all_num_3', 'rank1_all_num_6', 'rank1_all_num_12', 'rank1_all_num_36',
                 'rank1_all_num_60',
                 'rank2_1', 'rank2_3', 'rank2_6', 'rank2_12', 'rank2_36', 'rank2_60',
                 'rank2_all_num_1', 'rank2_all_num_3', 'rank2_all_num_6', 'rank2_all_num_12',
                 'rank2_all_num_36', 'rank2_all_num_60']]
    DbHandleUtil.save('presave_sharpe_rank', data)
    return data


if __name__ == '__main__':
    # d = fund_asset_stability_rank()
    d = fund_asset_tmp_stability_rank()
    # n = get_manager_information()
    # mic = get_industry_ratio(code)
    print(d)
