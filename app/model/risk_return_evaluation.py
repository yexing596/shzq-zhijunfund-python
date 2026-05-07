#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Sep 25 10:54:59 2019

@author: yunongwu
"""

import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
from app.repository.fund_information import get_fund_secucodes, get_fund_innercodes
from app.model.fund_remark_1 import get_return_risk_rank_by_date
from app.model.fund_indicators_calculator_custom import get_client_indicators_custom
from app.repository.fund_hist_type import get_fund_type_by_date, get_funds_type_by_date
from app.repository.QT_TradingDayNew import get_last_tradingday_before_date
from app.utils import *
from app.common.log import logger


def get_interval_return_risk_rank(request_id, type):
    intervals = [1, 3, 6, 12, 24, 36, 60]
    return_names = ['interval_return_{i}'.format(i=i) for i in intervals]
    risk_names = ['volatility_{i}'.format(i=i) for i in intervals]
    rank_querys = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in intervals]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in intervals]
    query = """select secucode SecuCode, {return_names}, {rank_names} from mf_interval_return
    where end_date = (select max(end_date) from mf_interval_return) and fund_type not in (
    '货币市场基金', '短期理财债券基金', '保本型基金')""".format(return_names=','.join(return_names), rank_names=','.join(rank_querys))
    return_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    query = """select secucode SecuCode, {risk_names}, {rank_names} from mf_volatility
    where end_date = (select max(end_date) from mf_interval_return) and fund_type not in (
    '货币市场基金', '短期理财债券基金', '保本型基金')""".format(risk_names=','.join(risk_names), rank_names=','.join(rank_querys))
    risk_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return_rank_new, risk_rank_new = [], []
    for i in range(len(intervals)):
        return_rank_temp = return_rank[['SecuCode', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_class'})
        return_rank_temp['intervals'] = intervals[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['SecuCode', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'interval_risk',
                                                        rank_class_names[i]: 'risk_rank_class'})
        risk_rank_temp['intervals'] = intervals[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['interval_risk'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('interval_risk').reset_index(drop=True)
        risk_rank_temp['risk_rank_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['SecuCode', 'intervals'], how='outer')
    secucodes = rank_new['SecuCode'].unique().tolist()
    funds = get_fund_innercodes(secucodes)
    rank_new = rank_new.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    rank_new = rank_new.dropna(subset=['InnerCode'])

    DbHandleUtil.save('mf_interval_return_risk_rank', rank_new, ext_sql="""truncate mf_interval_return_risk_rank""")
    return 'success'


def get_return_risk_rank(request_id, type, fund_innercode, interval, end_date):
    secucode = get_fund_secucodes([fund_innercode])
    secucode = secucode['SecuCode'].iloc[0]
    intervals = {'three_months': 3, 'six_months': 6, 'one_year': 12,
                 'two_years': 24, 'three_years': 36, 'five_years': 60}
    end = pd.to_datetime(end_date)
    start = end - pd.DateOffset(months=intervals[interval])
    query1 = """select secucode, interval_return_{i}, rank_{i}/rank_all_num_{i} as return_rank_class 
        from mf_interval_return
        where end_date = 
        (select max(end_date) from mf_interval_return 
        where secucode = '{secucode}' and end_date <= '{date}') 
        and fund_type not in ('货币市场基金', '短期理财债券基金', '保本型基金')
        """.format(i=intervals[interval], secucode=secucode, date=end_date)
    return_rank = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
    return_rank['return_rank_market'] = return_rank.loc[:,
                    'interval_return_{i}'.format(i=intervals[interval])].rank(method='min', ascending=False)
    return_rank['return_rank_market'] = return_rank['return_rank_market']/ \
                                        len(return_rank['interval_return_{i}'.format(i=intervals[interval])].dropna())
    return_rank = return_rank[return_rank['secucode']==secucode]
    if return_rank.empty:
        return {}
    query2 = """select secucode, volatility_{i}, rank_{i}/rank_all_num_{i} as risk_rank_class 
            from mf_volatility
            where end_date = 
            (select max(end_date) from mf_interval_return 
            where secucode = '{secucode}' and end_date <= '{date}') 
            and fund_type not in ('货币市场基金', '短期理财债券基金', '保本型基金')
            """.format(i=intervals[interval], secucode=secucode, date=end_date)
    risk_rank = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    risk_rank['risk_rank_market'] = risk_rank.loc[:,
                                        'volatility_{i}'.format(i=intervals[interval])].rank(method='min', ascending=True)
    risk_rank['risk_rank_market'] = risk_rank['risk_rank_market'] / \
                                        len(risk_rank['volatility_{i}'.format(i=intervals[interval])].dropna())
    return_risk_rank = return_rank.merge(risk_rank, on='secucode', how='left')
    # query = """select return_rank_class, return_rank_market, risk_rank_class, risk_rank_market
    # from mf_interval_return_risk_rank where SecuCode = '{code}' and intervals = {i}
    # """.format(code=secucode, i=intervals[interval])
    # return_risk_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # if return_risk_rank.empty:
    #     return_risk_rank = {}
    # else:
    return_risk_rank = return_risk_rank.iloc[0]
    if return_risk_rank[~return_risk_rank.isna()].empty:
        return_risk_rank = {}
    else:
        return_risk_rank = dict(return_risk_rank.apply(get_return_class))
        return_risk_rank_items = [(k, int(v)) if not np.isnan(v) else (k, v) for k, v in return_risk_rank.items()]
        return_risk_rank = {k: v for k, v in return_risk_rank_items}
    query = """select StartDate from fund_information where InnerCode = {code} and StartDate is not null
    """.format(code=fund_innercode)
    start_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if start_date.empty:
        return {'if': 0, 'return_risk_rank': return_risk_rank}
    else:
        if start_date.iloc[0]['StartDate'] > pd.datetime.today() - pd.DateOffset(months=intervals[interval]):
            return {'if': 0, 'return_risk_rank': return_risk_rank}
        else:
            return {'if': 1, 'return_risk_rank': return_risk_rank}


def get_return_risk_rank_new(request_id, type, fund_innercode, interval, end_date):
    return_risk_rank = get_return_risk_rank(request_id, type, fund_innercode, interval, end_date)['return_risk_rank']
    remark = ""
    if len(return_risk_rank) > 0:
        return_rank = return_risk_rank['return_rank_class']
        return_rank_market = return_risk_rank['return_rank_market']
        risk_rank = return_risk_rank['risk_rank_class']
        risk_rank_market = return_risk_rank['risk_rank_market']
        """  # for compliance reasons, this part is omitted. 20210719 syl
        if return_rank_market in [1, 2]:
            remark = remark + "区间内，该基金属于高收益，"
        elif return_rank_market in [4, 5]:
            remark = remark + "区间内，该基金属于低收益，"
        elif return_rank_market == 3:
            remark = remark + "区间内，该基金属于中收益，"
        if risk_rank_market in [1, 2]:
            remark = remark + "低风险产品。"
        elif risk_rank_market in [4, 5]:
            remark = remark + "高风险产品。"
        elif risk_rank_market == 3:
            remark = remark + "中风险产品。"
        """
        remark = "区间内，"
        if return_rank == 1:
            remark = remark + "与同类基金相比，该基金收益高，"
        elif return_rank == 2:
            remark = remark + "与同类基金相比，该基金收益较高，"
        elif return_rank == 3:
            remark = remark + "与同类基金相比，该基金收益适中，"
        elif return_rank == 4:
            remark = remark + "与同类基金相比，该基金收益偏低，"
        else:
            remark = remark + "与同类基金相比，该基金收益低，"

        if risk_rank == 1:
            remark = remark + "风险低。"
        elif risk_rank == 2:
            remark = remark + "风险较低。"
        elif risk_rank == 3:
            remark = remark + "风险适中。"
        elif risk_rank == 4:
            remark = remark + "风险较高。"
        else:
            remark = remark + "风险高。"
        if (return_rank_market < 3) & (risk_rank_market > 3):
            remark = remark + "适合风险偏好较高的客户，可以承受较大风险博取较高收益。交易策略以定投方式为优。"
        elif (return_rank_market > 3) & (risk_rank_market < 3):
            remark = remark + "适合风险偏好较低的客户，尽量不承担风险，即使亏损也希望尽量小。交易方式以买入并持有为优。"
        elif (return_rank_market < 3) & (risk_rank_market < 3):
            remark = remark + "适合风险偏好较低，但仍旧希望获得较高收益的客户。交易策略以买入并持有为优。"
        elif (return_rank_market > 3) & (risk_rank_market > 3):
            remark = remark + "高风险低回报，不适合风险偏好较低的客户。"
        else:
            remark = remark + "适合风险收益平衡的客户，可以承受一定的风险，获得比较理想的收益。交易时注意大盘择时。"
        return remark
    else:
        return []


def get_return_class(x):
    if not isinstance(x, float):
        return np.nan
    elif x <= 0.2:
        return 1
    elif x <= 0.4:
        return 2
    elif x <= 0.6:
        return 3
    elif x <= 0.8:
        return 4
    else:
        return 5


# def get_return_risk_data(request_id, type, fund_innercode, index_code, interval, end_date):
#     secucode = get_fund_secucodes([fund_innercode])
#     secucode = secucode['SecuCode'].iloc[0]
#     intervals = {'three_months': 3, 'six_months': 6, 'one_year': 12,
#                   'three_years': 36, 'five_years': 60}
#     index_name = {'000300': '沪深300', '000016': '上证50', '000903': '中证100', '399330': '深证100',
#                   '000905': '中证500', '000906': '中证800', '000852': '中证1000', '000001': '上证综指',
#                   '399001': '深证成指', '399006': '创业板指', '399005': '中小板指', '000985': '中证全指',
#                   '000929': '中证材料', '000934': '中证金融', '000936': '中证电信', '000930': '中证工业',
#                   '000937': '中证公用', '000931': '中证可选', '000928': '中证能源', '000935': '中证信息',
#                   '000933': '中证医药', '000932': '中证消费', '399372': '大盘成长', '399373': '大盘价值',
#                   '399374': '中盘成长', '399375': '中盘价值', '399376': '小盘成长', '399377': '小盘价值',
#                   'HSI': '恒生指数', '.GSPC': '标普500', '.DJI': '道琼斯工业平均指数', '.IXIC': '纳斯达克综合指数',
#                   '.N225': '日经225指数', '.FTSE': '英国富时100指数', 'H11001': '中证全债', 'H11006': '中证国债',
#                   'H11007': '中证金融债', 'H11008': '中证企业债', '000923': '中证公司债', 'H11073': '中证信用债',
#                   'H11009': '中证综合债', 'H11010': '中证1债', 'H11002': '中证3债', 'H11003': '中证7债',
#                   'H11004': '中证10债', 'H11005': '中证10+债', 'H11025': '中证货币基金指数',
#                   'Y00021': '中债-综合指数', 'H00985': '中证全指全收益', '100000011': '一年期定存利率'}
#
#     end = pd.to_datetime(end_date)
#     start = end - pd.DateOffset(months=intervals[interval])
#     return_risk_data = get_return_risk_rank_by_date(secucode, end)
#     # query = """select interval_return, interval_risk from mf_interval_return_risk_rank
#     # where InnerCode = {code} and intervals = {i}""".format(code=fund_innercode, i=intervals[interval])
#     # return_risk_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     if return_risk_data.empty:
#         return_risk = {}
#     else:
#         return_risk_data = return_risk_data[['interval_return_{i}'.format(i=intervals[interval]),
#                                              'volatility_{i}'.format(i=intervals[interval])]]
#         return_risk_data = return_risk_data.iloc[0]
#         if return_risk_data.isna().any():
#             return_risk = {}
#         else:
#             [fund_return, fund_risk] = return_risk_data.to_list()
#             query = """select complex_return + 1 class from fund_class_index where class_type = (
#             select distinct third_class_type from fund_type where innercode = {code})
#             and TradingDay >= '{start}' and TradingDay <= '{end}'""".format(code=fund_innercode, start=start, end=end)
#             class_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#             query = """select growth_rate + 1 '{column}' from index_daily_quote where index_code = '{code}'
#             and end_date >= '{start}' and end_date <= '{end}'""".format(code=index_code, start=start, end=end, column=index_code)
#             index_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#             class_return = class_returns['class'].prod() - 1
#             class_risk = class_returns['class'].std() * np.sqrt(252)
#             index_return = index_returns[index_code].prod() - 1
#             index_risk = index_returns[index_code].std() * np.sqrt(252)
#             risk_max = max(index_risk + 0.1, max(fund_risk, class_risk) * 1.1)
#             risk_min = min(index_risk - 0.1, min(fund_risk, class_risk) * 0.9)
#             return_max = max(index_return + 0.2, max(fund_return, class_return) * 1.1)
#             return_min = min(index_return - 0.2, min(fund_return, class_return) * (
#                 0.9 if min(fund_return, class_return) > 0 else 1.1))
#             return_risk = {'fund': [fund_risk, fund_return],
#                            'class': [class_risk, class_return],
#                            'index': [index_risk, index_return],
#                            'risk': [max(risk_max, 2 * index_risk - risk_min), min(risk_min, max(2 * index_risk - risk_max, 0))],
#                            'return': [max(return_max, 2 * index_return - return_min),
#                                       min(return_min, 2 * index_return - return_max)]}
#             if fund_return > index_return:
#                 index_return_sentence = "相比{index}，该基金收益更高".format(index=index_name[index_code])
#             elif fund_return == index_return:
#                 index_return_sentence = "相比{index}，该基金收益相等".format(index=index_name[index_code])
#             else:
#                 index_return_sentence = "相比{index}，该基金收益更低".format(index=index_name[index_code])
#
#             if fund_risk > index_risk:
#                 index_risk_sentence = "风险更大".format(index=index_name[index_code])
#             elif fund_risk == index_risk:
#                 index_risk_sentence = "风险相等".format(index=index_name[index_code])
#             else:
#                 index_risk_sentence = "风险更小".format(index=index_name[index_code])
#
#             if fund_return > class_return:
#                 class_return_sentence = "相比同类平均，该基金收益更高"
#             elif fund_return == class_return:
#                 class_return_sentence = "相比同类平均，该基金收益相等"
#             else:
#                 class_return_sentence = "相比同类平均，该基金收益更低"
#
#             if fund_risk > class_risk:
#                 class_risk_sentence = "风险更大"
#             elif fund_risk == class_risk:
#                 class_risk_sentence = "风险相等"
#             else:
#                 class_risk_sentence = "风险更小"
#             sentence = '<p>' + index_return_sentence + '，' + index_risk_sentence + '；</p>'\
#                 + '<p>' + class_return_sentence + '，' + class_risk_sentence + '。</p>'
#             return_risk['sentence'] = sentence
#     query = """select StartDate from fund_information where InnerCode = {code} and StartDate is not null
#     """.format(code=fund_innercode)
#     start_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     if start_date.empty:
#         return {'if': 0, 'return_risk_rank': return_risk}
#     else:
#         if start_date.iloc[0]['StartDate'] > pd.datetime.today() - pd.DateOffset(months=intervals[interval]):
#             return {'if': 0, 'return_risk_rank': return_risk}
#         else:
#             return {'if': 1, 'return_risk_rank': return_risk}


def get_pair_indicators_by_date(fund_secucode, x, y, interval, end_date):
    try:
        query = """
        select t1.secucode,t2.ChiNameAbbr as fund_name, {x}_{i} as x
        from mf_{x} t1
        left join fund_information t2
        on t1.secucode = t2.SecuCode
        where t1.end_date = (select max(end_date) from mf_{x} where secucode = '{code}' and end_date <= '{date}')
        and rank_{i} is not null
        """.format(x=x, i=interval, code=fund_secucode, date=end_date)
        data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        query = """
        select secucode, {y}_{i} as y
        from mf_{y}
        where end_date = (select max(end_date) from mf_{y} where secucode = '{code}' and end_date <= '{date}')
        and rank_{i} is not null
        """.format(y=y, i=interval, code=fund_secucode, date=end_date)
        data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = pd.merge(data1, data2, on='secucode', how='left')
        return data
    finally:
        pass


def get_index_pair_indicators_by_date(index_code, x, y, interval, end_date):
    try:
        query = """
        select {x} as x, {y} as y
        from index_indicators
        where EndDate = (select max(EndDate) from index_indicators where code = '{code}'
        and EndDate <= '{date}')
        and code = '{code}'
        and period = '{i}'
        """.format(x=x, y=y, code=index_code, i=interval, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_return_risk_data(request_id, type, fund_innercode, index_code, interval, x, y, end_date):
    secucode = get_fund_secucodes([fund_innercode])
    secucode = secucode['SecuCode'].iloc[0]
    if interval == 'thisyear':
        index_interval = '0'
        start_date = end_date[:4] + '-01-01'
    else:
        index_interval = interval
        start_date = pd.to_datetime(end_date) - relativedelta(months=int(interval)) + relativedelta(days=1)
        start_date = str(start_date)[:10]

    fund_type = get_fund_type_by_date(secucode, end_date)
    if fund_type.empty:
        return pd.DataFrame()
    fund_type = fund_type['third_class_type'].iloc[0]

    funds_data = get_pair_indicators_by_date(secucode, x, y, interval, end_date)
    if x == 'maximum_drawdown':
        funds_data['x'] = -funds_data['x']
    if y == 'maximum_drawdown':
        funds_data['y'] = -funds_data['y']
    funds_data = funds_data.dropna()
    fund_data = funds_data[funds_data['secucode']==secucode]
    none_flag = False
    if index_code == 'benchmark':
        index_data = get_client_indicators_custom('', '', secucode, '',
                                                  start_date, end_date, index_type="业绩比较基准")
        if index_data.empty:
            index_data = pd.DataFrame({'x': [0], 'y': [0]})
            none_flag = True
        else:
            index_data = index_data[[x, y]].rename(columns={x: 'x', y: 'y'})
    else:
        index_data = get_index_pair_indicators_by_date(index_code, x, y, index_interval, end_date)
    if x == 'maximum_drawdown':
        index_data['x'] = -index_data['x']
    if y == 'maximum_drawdown':
        index_data['y'] = -index_data['y']
    index_data = index_data.fillna(0)
    if not fund_data.empty:
        codes = funds_data['secucode'].tolist()
        fund_types = get_funds_type_by_date(codes, end_date)
        funds_data = pd.merge(funds_data, fund_types[['secucode', 'third_class_type']],
                                    on='secucode', how='left')
        funds_data = funds_data[funds_data['third_class_type'] == fund_type]
        same_type_mean = pd.DataFrame(funds_data[['x', 'y']].mean()).T
        funds_datas = funds_data[funds_data['secucode'] != secucode][['secucode', 'fund_name', 'x', 'y']]
        if not funds_datas.empty:
            funds_data = funds_datas
        x_max = max(index_data['x'].iloc[0] + 0.1, max(funds_data['x']) * 1.1)
        x_min = min(index_data['x'].iloc[0] - 0.1, min(funds_data['x']) * 0.9)
        y_max = max(index_data['y'].iloc[0] + 0.2, max(funds_data['y']) * 1.1)
        y_min = min(index_data['y'].iloc[0] - 0.2, min(funds_data['y']) * (
            0.9 if min(funds_data['y']) > 0 else 1.1))

        result = {'fund': fund_data,
                  'funds': funds_data,
                  'class': same_type_mean,
                  'index': index_data,
                  'x': [max(x_max, 2 * index_data['x'].iloc[0] - x_min), min(x_min, 2 * index_data['x'].iloc[0] - x_max)],
                  'y': [max(y_max, 2 * index_data['y'].iloc[0] - y_min),
                             min(y_min, 2 * index_data['y'].iloc[0] - y_max)]}
        if none_flag:
            result['index'] = pd.DataFrame()
    else:
        result = {}
    return result


def get_adjust_time(request_id, type, fund_innercode, start_date, end_date, threshold=0.03):
    fund_secucodes = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucodes['SecuCode'].iloc[0]
    # intervals = {'three_months': 3, 'six_months': 6, 'one_year': 12, 'two_years': 24,
    #              'three_years': 36, 'five_years': 60, 'ten_years': 120, 'all': 240}
    end = pd.to_datetime(end_date)
    # start = end - pd.DateOffset(months=intervals[interval])
    start = pd.to_datetime(start_date)
    begin = get_last_tradingday_before_date(start)
    query = """
    select report_date date, ratio_nv from fund_assetallocation
    where secucode = '%s'
    and asset_type = '股票'
    order by report_date
    """ % (fund_secucode)
    weights = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    weights['weight_change'] = weights['ratio_nv'] - weights['ratio_nv'].shift(1)
    weights = weights[(weights['date'] >= start) & (weights['date'] <= end)][['date', 'weight_change']]
    min_date = weights['date'].min()
    # if isinstance(min_date, float) | weights['date'].empty:
    #     return {}
    query = """select end_date date, growth_rate index_return from index_daily_quote where end_date >= '{start}' and end_date <= '{end}'
    and index_code = '000300'""".format(start=begin, end=end)
    index_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    plus = weights[weights['weight_change'] >= threshold][['date']]
    minus = weights[weights['weight_change'] <= - threshold][['date']]
    query = """
    select end_date date, complex_log_return fund_return
    from mf_return
    where secucode = '%s'
    and end_date >= '%s'
    and end_date <= '%s'
    """ % (fund_secucode, begin, end)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.merge(index_return, on='date', how='right')
    data = data.sort_values(by='date').reset_index(level=0, drop=True)
    start = data['date'].iloc[0]
    data.loc[data['date'] == start, 'fund_return'] = 0
    data.loc[data['date'] == start, 'index_return'] = 0
    data['fund_return'] = np.exp(data['fund_return'].cumsum()) - 1
    data['index_return'] = np.exp(data['index_return'].cumsum()) - 1
    return {'收盘数据': data, '加仓时机': plus, '减仓时机': minus}


if __name__ == '__main__':
    request_id = 1
    type = 1
    fund_innercode = 2516
    interval = '12'
    start_date = '2001-12-19'
    end_date = '2024-07-18'
    x = 'volatility'
    y = 'annual_return'
    index_code = '000300'
    # df = get_adjust_time(request_id, type, fund_innercode, start_date, end_date, threshold=0.03)
    df = get_return_risk_data(request_id, type, fund_innercode=18770, index_code='benchmark', interval='36',
                              x='volatility', y='annual_return', end_date='2026-01-30')
    result = ToJsonDictUtil().to_json_dict(df)
    print(df)
    print(result)