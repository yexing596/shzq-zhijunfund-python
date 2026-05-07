# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""
from __future__ import division
import math
import pandas as pd
import numpy as np
from app.repository.QT_Trading_DayNew import get_last_tradingday
from app.repository.index_daily_quote import get_index_data
from app.repository.fund_type import get_fund_type
from app.repository.fund_hist_type import get_fund_type_by_date, get_non_end_fund_type_by_date
from app.model.indicator_calculator import *
from app.model.fund_evaluating_words import get_scenarios_analysis
from app.repository.fund_information import get_fund_secucodes
from datetime import datetime
import time
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.repository.mf_interval_return_1 import get_interval_rev
from app.model.product_summary import get_fund_period
from app.model.fund_indicators_calculator_custom import get_client_indicators_custom


def get_fund_rating_star(fund_innercode, end_date):
    # return latest 2 quarterend ratings (if possible),
    # along with a flag signifying whether the latest quarterend is existent.
    try:
        # get the latest 2 quarterend dates
        query = """
            select distinct EndDate month_date
            from MFE_PubFundRatingRank
            where StatisticInterval in (3)
            and Rank_CompositeRating != 0 
            and EndDate <= '{date}'
            and IfEffected = 1
            order by EndDate desc
            limit 2
        """.format(date=end_date)
        date_list = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        latest = date_list['month_date'].max()
        date_list = date_list['month_date'].dt.strftime('%Y-%m-%d').tolist()

        query = """
        select EndDate month_date, Rank_CompositeRating stars, StatisticInterval period
        from MFE_PubFundRatingRank 
        where InnerCode = %s
        and StatisticInterval in (3) 
        and EndDate in %s
        and IfEffected = 1
        and Rank_CompositeRating != 0 
        order by EndDate desc 
        limit 2
        """ % (fund_innercode, str(tuple(date_list)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        flag = 1 if data['month_date'].max() == latest else 0
        period = 3
        return data[data['period'] == 3]['stars'].tolist(), flag, period
        # if data[data['period'] == 3].shape[0] == 2:
        #     period = 3
        #     return data[data['period'] == 3]['stars'].tolist(), flag, period
        # elif data[data['period'] == 3].shape[0] == 0:
        #     period = 5
        #     return data[data['period'] == 4]['stars'].tolist(), flag, period
        # elif data[data['period'] == 3].shape[0] == 1:
        #     res = []
        #     period = 3
        #     # Note the fact that if 5-yr rating exists, so does 3-yr rating, but not vice versa.
        #     if data[data['month_date'] == latest].shape[0] != 0:
        #         period_3_data = data[data['period'] == 3]
        #         res.append(period_3_data['stars'].iloc[0])
        #         res.append(-1)
        #     else:
        #         res.append([-1, -1])
        #     return res, flag, period
    finally:
        pass


def get_return_class(x):
    if not isinstance(x, float):
        return np.nan
    elif x <= 0.3:
        return 1
    elif x <= 0.7:
        return 3
    else:
        return 5


def get_return_risk_rank_by_date(fund_secucode, end_date):
    try:
        query = """
        select secucode, interval_return_1, interval_return_3, interval_return_6, 
        interval_return_12, interval_return_36, interval_return_60, interval_return_all,
        rank_12/rank_all_num_12 as return_rank_class_12, rank_36/rank_all_num_36 as return_rank_class_36, 
        rank_60/rank_all_num_60 as return_rank_class_60, rank_6/rank_all_num_6 as return_rank_class_6
        from mf_interval_return
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (fund_secucode, end_date)
        data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        query = """
        select secucode, maximum_drawdown_3, maximum_drawdown_6, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60, 
        rank_12/rank_all_num_12 as risk_rank_class_12, rank_36/rank_all_num_36 as risk_rank_class_36, 
        rank_60/rank_all_num_60 as risk_rank_class_60
        from mf_maximum_drawdown
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (fund_secucode, end_date)
        data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = pd.merge(data1, data2, on='secucode', how='left')
        return data
    finally:
        pass


def get_fund_annual_return_by_date(fund_secucode, end_date):
    try:
        query = """
        select secucode, annual_return_1, annual_return_3, annual_return_6, annual_return_12, 
        annual_return_36, annual_return_60, rank_1/rank_all_num_1 as ranking_1, 
        rank_3/rank_all_num_3 as ranking_3, rank_6/rank_all_num_6 as ranking_6,
        rank_12/rank_all_num_12 as ranking_12, rank_36/rank_all_num_36 as ranking_36,
        rank_60/rank_all_num_60 as ranking_60
        from mf_annual_return
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (fund_secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_maximum_drawdown_by_date(fund_secucode, end_date):
    try:
        query = """
        select secucode, maximum_drawdown_1, maximum_drawdown_3, maximum_drawdown_6, maximum_drawdown_12, 
        maximum_drawdown_36, maximum_drawdown_60, rank_1/rank_all_num_1 as ranking_1, 
        rank_3/rank_all_num_3 as ranking_3, rank_6/rank_all_num_6 as ranking_6,
        rank_12/rank_all_num_12 as ranking_12, rank_36/rank_all_num_36 as ranking_36,
        rank_60/rank_all_num_60 as ranking_60
        from mf_maximum_drawdown
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (fund_secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_indicators_by_date(index_code, end_date, period):
    try:
        query = """
        select annual_return, maximum_drawdown
        from index_indicators
        where code = '%s' and period = '%s'
        and EndDate = (select max(EndDate) from index_indicators
        where code = '%s' and EndDate <= '%s')
        """ % (index_code, period, index_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_scenario_stats(fund_secucode):
    try:
        query = f"""
        select  
        case when a.bull = '' then null else bull end as bull, 
        case when a.bear = '' then null else bear end as bear, 
        case when b.capture_rate_upside_all = '' then null else capture_rate_upside_all end as market_capture_up, 
        case when c.capture_rate_downside_all = '' then null else capture_rate_downside_all end as market_capture_down
        from fund_scenario_stats a
        join mf_capture_rate_upside b
        on a.secucode = b.secucode and b.end_date = (select max(end_date) from mf_capture_rate_upside where secucode = '{fund_secucode}')
        join mf_capture_rate_downside c
        on a.secucode = c.secucode and c.end_date = (select max(end_date) from mf_capture_rate_downside where secucode = '{fund_secucode}')
        where a.secucode = '{fund_secucode}'
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_benchmark_count(innercode, end_date):
    try:
        query = f"""
        select count(*) num from MF_BenchmarkGrowthRate where InnerCode = {innercode} and EndDate = '{end_date}'
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        num = data['num'].iloc[0]
        return num
    finally:
        pass


def get_scenarios_analysis_nowadays(fund_secucode, scenario_type):
    try:
        tmp = get_scenario_stats(fund_secucode)

        bull, bear = 0, 0
        if not tmp['bull'].isnull().any():
            tmp_bull = [int(x) for x in tmp.iloc[0]['bull'].split('/')]
            if tmp_bull[1] == 0:
                pass
            elif tmp_bull[0] / tmp_bull[1] >= 0.5:
                bull += 3
            else:
                bull += 1
        if not tmp['bear'].isnull().any():
            tmp_bear = [int(x) for x in tmp.iloc[0]['bear'].split('/')]
            if tmp_bear[1] == 0:
                pass
            elif tmp_bear[0] / tmp_bear[1] >= 0.5:
                bear += 3
            else:
                bear += 1

        if not tmp['market_capture_up'].isnull().any():
            if tmp.iloc[0]['market_capture_up'] > 1:
                bull += 3
            else:
                bull += 1
        if not tmp['market_capture_down'].isnull().any():
            if tmp.iloc[0]['market_capture_down'] < 1:
                bear += 3
            else:
                bear += 1

        if bull == 6:
            if scenario_type == 1:
                manager_r_4 = "该基金自成立以来在股票上涨市中收益表现总体<b>跑赢市场</b>"
            else:
                manager_r_4 = "该基金自成立以来在债市牛市中收益表现总体<b>跑赢市场</b>"
        elif bull in [4, 3]:
            if scenario_type == 1:
                manager_r_4 = "该基金自成立以来在股票上涨市中收益表现<b>和市场相当</b>"
            else:
                manager_r_4 = "该基金自成立以来在债市牛市中收益表现<b>和市场相当</b>"
        elif bull in [2, 1]:
            if scenario_type == 1:
                manager_r_4 = "该基金自成立以来在股票上涨市中收益表现总体<b>跑输市场</b>"
            else:
                manager_r_4 = "该基金自成立以来在债市牛市中收益表现总体<b>跑输市场</b>"
        else:
            manager_r_4 = ""

        if bear == 6 and bull != 0:
            if scenario_type == 1:
                manager_r_4 += "，股票下跌市中风控表现总体<b>跑赢市场</b>"
            else:
                manager_r_4 += "，债市熊市中风控表现总体<b>跑赢市场</b>"
        elif bear == 6 and bull == 0:
            if scenario_type == 1:
                manager_r_4 += "股票下跌市中风控表现总体<b>跑赢市场</b>"
            else:
                manager_r_4 += "债市熊市中风控表现总体<b>跑赢市场</b>"
        elif bear in [4, 3] and bull != 0:
            if scenario_type == 1:
                manager_r_4 += "，股票下跌市中风控表现总体<b>和市场相当</b>"
            else:
                manager_r_4 += "，债市熊市中风控表现总体<b>和市场相当</b>"
        elif bear in [4, 3] and bull == 0:
            if scenario_type == 1:
                manager_r_4 += "股票下跌市中风控表现总体<b>和市场相当</b>"
            else:
                manager_r_4 += "债市熊市中风控表现总体<b>和市场相当</b>"
        elif bear in [2, 1] and bull != 0:
            if scenario_type == 1:
                manager_r_4 += "，股票下跌市中风控表现总体<b>跑输市场</b>"
            else:
                manager_r_4 += "，债市熊市中风控表现总体<b>跑输市场</b>"
        elif bear in [2, 1] and bull == 0:
            if scenario_type == 1:
                manager_r_4 += "股票下跌市中风控表现总体<b>跑输市场</b>"
            else:
                manager_r_4 += "债市熊市中风控表现总体<b>跑输市场</b>"
        else:
            manager_r_4 += ""

        if manager_r_4 != "":
            manager_r_4 += "。"

        return[manager_r_4]

    except:
        return ''


def fund_remark_1(request_id, type, fund_innercode, end_date):
    try:
        # 判断上市状态
        ann_tim = 0
        end_date = pd.to_datetime(end_date)
        end_date = get_last_tradingday(end_date)
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        fund_type = get_non_end_fund_type_by_date(fund_secucode, end_date)
        first_class_type = fund_type['first_class_type'].iloc[0]
        second_class_type = fund_type['second_class_type'].iloc[0]
        fund_type = fund_type['third_class_type'].iloc[0]
        fund_StartDate = fund_secucodes['StartDate'].iloc[0]
        if str(fund_StartDate) >= str(end_date - relativedelta(months=12)):
            ann_tim = 1
        try:
            try:
                # 基金类型
                s_1 = ""
                s_1 += "该基金属于<b>%s</b>。" % fund_type
            except:
                s_1 = ""

            # 最新评级 & 与上一季度比较
            # s_1 = ""
            fund_stars, flag, period = get_fund_rating_star(fund_innercode, end_date)
            if flag == 0:
                s_1 += ""
            else:
                if len(fund_stars) == 0:
                    s_1 += ""
                else:
                    # f = lambda x: "<span class='red'>" + str(x) + "星</span>" if x > 3 \
                    #     else "<span class='green'>" + str(x) + "星</span>" if x < 3 \
                    #     else "<b>" + str(x) + "星</b>"
                    stars = fund_stars[0]
                    if stars == 5:
                        star = "<span class='red'>★★★★★</span>"
                    elif stars == 4:
                        star = "<span class='red'>★★★★</span>"
                    elif stars == 3:
                        star = "<span class='red'>★★★</span>"
                    elif stars == 2:
                        star = "<span class='red'>★★</span>"
                    elif stars == 1:
                        star = "<span class='red'>★</span>"
                    else:
                        star = ''

                    if len(fund_stars) == 2:
                        if fund_stars[0] > fund_stars[1]:
                            s_1 += "最新%s年评级为%s，较上一季度<b>上升%s星</b>。" \
                                   % (period, star, fund_stars[0] - fund_stars[1])
                        elif fund_stars[0] < fund_stars[1]:
                            s_1 += "最新%s年评级为%s，较上一季度<b>下降%s星</b>。" \
                                   % (period, star, fund_stars[1] - fund_stars[0])
                        else:
                            s_1 += "最新%s年评级为%s，较上一季度<b>持平</b>。" \
                                   % (period, star)
                    elif len(fund_stars) == 1:
                        s_1 += "最新%s年评级为%s。" % (period, star)  # if there's only 1 record, it must be 3-year ranking
        except:
            s_1 = ""

        try:
            # 收益/风险等级
            s_2 = ""
            data = get_return_risk_rank_by_date(fund_secucode, end_date)
            if not data.empty:
                if len(data.dropna(subset=['interval_return_60'])) > 0:
                    column1 = 'return_rank_class_60'
                    column2 = 'risk_rank_class_60'
                    period_tag = '近5年，'
                elif len(data.dropna(subset=['interval_return_36'])) > 0:
                    column1 = 'return_rank_class_36'
                    column2 = 'risk_rank_class_36'
                    period_tag = '近3年，'
                elif len(data.dropna(subset=['interval_return_12'])) > 0:
                    column1 = 'return_rank_class_12'
                    column2 = 'risk_rank_class_12'
                    period_tag = '近1年，'
                else:
                    period_tag = ''
            if len(period_tag) > 0:
                s_2 += period_tag + "与同类基金相比，该基金"
                return_rank = data[column1].iloc[0]
                risk_rank = data[column2].iloc[0]
                if return_rank <= 0.2:
                    s_2 += "<b>收益高</b>"
                elif return_rank > 0.2 and return_rank <= 0.4:
                    s_2 += "<b>收益较高</b>"
                elif return_rank > 0.4 and return_rank <= 0.6:
                    s_2 += "<b>收益中等</b>"
                elif return_rank > 0.6 and return_rank <= 0.8:
                    s_2 += "<b>收益较低</b>"
                else:
                    s_2 += "<b>收益低</b>"
                if risk_rank <= 0.2:
                    s_2 += "<b>、风险低</b>。"
                elif risk_rank > 0.2 and risk_rank <= 0.4:
                    s_2 += "<b>、风险较低</b>。"
                elif risk_rank > 0.4 and risk_rank <= 0.6:
                    s_2 += "<b>、风险中等</b>。"
                elif risk_rank > 0.6 and risk_rank <= 0.8:
                    s_2 += "<b>、风险较高</b>。"
                else:
                    s_2 += "<b>、风险高</b>。"
            else:
                s_2 += ""
        except:
            s_2 = ""

        try:
            # 收益率 & 最大回撤与基准比较
            s_3 = ""
            ann = get_fund_annual_return_by_date(fund_secucode, end_date)
            mdd = get_fund_maximum_drawdown_by_date(fund_secucode, end_date)
            # 确定基金类别
            num = get_fund_benchmark_count(fund_innercode, end_date)
            if num == 0:
                if fund_type in ['长期纯债基金', '中短期纯债基金', '短期纯债基金', '可转债基金', '标准指数债券基金', '增强指数债券基金', '普通债券基金',
                                 'QDII指数投资债券基金', '封闭式债券基金']:
                    benchmark_code = 'H11001'
                    benchmark_name = '中证全债'
                else:
                    benchmark_code = '000985'
                    benchmark_name = '中证全指'
            else:
                benchmark_name = '基准'
            # index_data = get_index_indicators_by_date(benchmark_code, end_date, period)

            periods = get_fund_period("request_id", "type", fund_innercode, end_date)
            periods = periods['fund_period']
            one_month_start = pd.to_datetime(periods[periods['period_name'] == 'one_month']['start_date'].values[0])
            three_months_start = pd.to_datetime(periods[periods['period_name'] == 'three_months']['start_date'].values[0])
            six_months_start = pd.to_datetime(periods[periods['period_name'] == 'six_months']['start_date'].values[0])
            one_year_start = pd.to_datetime(periods[periods['period_name'] == 'one_year']['start_date'].values[0])
            three_years_start = pd.to_datetime(periods[periods['period_name'] == 'three_years']['start_date'].values[0])
            five_years_start = pd.to_datetime(periods[periods['period_name'] == 'five_years']['start_date'].values[0])

            if len(data.dropna(subset=['interval_return_60'])) > 0:
                limit_time = "近5年，"
                annual_return = ann['annual_return_60'].iloc[0]
                annual_ranking = ann['ranking_60'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_60'].iloc[0]
                mdd_ranking = mdd['ranking_60'].iloc[0]
                if num != 0:
                    index_annual_return = \
                    get_client_indicators_custom("request_id", "type", fund_secucode, '', five_years_start, end_date,
                                                 "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                    get_client_indicators_custom("request_id", "type", fund_secucode, '', five_years_start, end_date,
                                                 "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                        get_index_indicators_by_date(benchmark_code, end_date, '60')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_index_indicators_by_date(benchmark_code, end_date, '60')['maximum_drawdown'].iloc[0]
            elif len(data.dropna(subset=['interval_return_36'])) > 0:
                limit_time = "近3年，"
                annual_return = ann['annual_return_36'].iloc[0]
                annual_ranking = ann['ranking_36'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_36'].iloc[0]
                mdd_ranking = mdd['ranking_36'].iloc[0]
                if num != 0:
                    index_annual_return = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', three_years_start,
                                                     end_date,
                                                     "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', three_years_start,
                                                     end_date,
                                                     "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                    get_index_indicators_by_date(benchmark_code, end_date, '36')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                    get_index_indicators_by_date(benchmark_code, end_date, '36')['maximum_drawdown'].iloc[0]
            elif len(data.dropna(subset=['interval_return_12'])) > 0:
                limit_time = "近1年，"
                annual_return = ann['annual_return_12'].iloc[0]
                annual_ranking = ann['ranking_12'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_12'].iloc[0]
                mdd_ranking = mdd['ranking_12'].iloc[0]
                if num != 0:
                    index_annual_return = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', one_year_start,
                                                     end_date,
                                                     "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', one_year_start,
                                                     end_date,
                                                     "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                        get_index_indicators_by_date(benchmark_code, end_date, '12')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_index_indicators_by_date(benchmark_code, end_date, '12')['maximum_drawdown'].iloc[0]
            elif len(data.dropna(subset=['interval_return_6'])) > 0:
                limit_time = "近半年，"
                annual_return = data['interval_return_6'].iloc[0]
                # annual_ranking = data['return_rank_class_6'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_6'].iloc[0]
                # mdd_ranking = mdd['ranking_6'].iloc[0]
                if num != 0:
                    index_annual_return = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', six_months_start,
                                                     end_date,
                                                     "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', six_months_start,
                                                     end_date,
                                                     "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                        get_index_indicators_by_date(benchmark_code, end_date, '6')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_index_indicators_by_date(benchmark_code, end_date, '6')['maximum_drawdown'].iloc[0]
            elif len(data.dropna(subset=['interval_return_3'])) > 0:
                limit_time = "近3个月，"
                annual_return = ann['annual_return_3'].iloc[0]
                annual_ranking = ann['ranking_3'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_3'].iloc[0]
                mdd_ranking = mdd['ranking_3'].iloc[0]
                if num != 0:
                    index_annual_return = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', three_months_start,
                                                     end_date,
                                                     "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', three_months_start,
                                                     end_date,
                                                     "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                        get_index_indicators_by_date(benchmark_code, end_date, '3')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_index_indicators_by_date(benchmark_code, end_date, '3')['maximum_drawdown'].iloc[0]
            else:
                limit_time = "近1个月，"
                annual_return = ann['annual_return_1'].iloc[0]
                annual_ranking = ann['ranking_1'].iloc[0]
                maximum_drawdown = -mdd['maximum_drawdown_1'].iloc[0]
                mdd_ranking = mdd['ranking_1'].iloc[0]
                if num != 0:
                    index_annual_return = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', one_month_start,
                                                     end_date,
                                                     "业绩比较基准", [])['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_client_indicators_custom("request_id", "type", fund_secucode, '', one_month_start,
                                                     end_date,
                                                     "业绩比较基准", [])['maximum_drawdown'].iloc[0]
                else:
                    index_annual_return = \
                        get_index_indicators_by_date(benchmark_code, end_date, '1')['annual_return'].iloc[0]
                    index_maximum_drawdown = \
                        get_index_indicators_by_date(benchmark_code, end_date, '1')['maximum_drawdown'].iloc[0]

            s_3 += f"{limit_time}年化收益率为<span style='color:{'red' if annual_return > 0 else 'green'}'>{round(100 * annual_return, 2)}%</span>"
            bound1 = 100 - math.ceil(annual_ranking * 100)
            bound2 = 100 - math.ceil(100 * mdd_ranking)
            if annual_return > index_annual_return:
                s_3 += f"，<b>好于</b>{benchmark_name}"
                if bound1 >= 70:
                    s_3 += f"，<b>高于<span class='red'>{bound1}</span></b><span class='red'>%</span>的同类基金"
                elif bound1 <= 30:
                    s_3 += f"，<b>高于<span class='green'>{bound1}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>高于{bound1}</b>%的同类基金"
            elif annual_return < index_annual_return:
                s_3 += f"，<b>差于</b>{benchmark_name}"
                if bound1 >= 70:
                    s_3 += f"，<b>高于<span class='red'>{bound1}</span></b><span class='red'>%</span>的同类基金"
                elif bound1 <= 30:
                    s_3 += f"，<b>高于<span class='green'>{bound1}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>高于{bound1}</b>%的同类基金"
            else:
                s_3 += f"，与{benchmark_name}<b>持平</b>"
                if bound1 >= 70:
                    s_3 += f"，<b>高于<span class='red'>{bound1}</span></b><span class='red'>%</span>的同类基金"
                elif bound1 <= 30:
                    s_3 += f"，<b>高于<span class='green'>{bound1}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>高于{bound1}</b>%的同类基金"
            s_3 += f"；最大回撤为{round(100*maximum_drawdown, 2)}%"
            if maximum_drawdown < index_maximum_drawdown:
                s_3 += f"，<b>差于</b>{benchmark_name}"
                if bound2 >= 70:
                    s_3 += f"，<b>好于<span class='red'>{bound2}</span></b><span class='red'>%</span>的同类基金"
                elif bound2 <= 30:
                    s_3 += f"，<b>好于<span class='green'>{bound2}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>好于{bound2}</b>%的同类基金"
            elif maximum_drawdown > index_maximum_drawdown:
                s_3 += f"，<b>好于</b>{benchmark_name}"
                if bound2 >= 70:
                    s_3 += f"，<b>好于<span class='red'>{bound2}</span></b><span class='red'>%</span>的同类基金"
                elif bound2 <= 30:
                    s_3 += f"，<b>好于<span class='green'>{bound2}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>好于{bound2}</b>%的同类基金"
            else:
                s_3 += f"，与{benchmark_name}<b>持平</b>"
                if bound2 >= 70:
                    s_3 += f"，<b>好于<span class='red'>{bound2}</span></b><span class='red'>%</span>的同类基金"
                elif bound2 <= 30:
                    s_3 += f"，<b>好于<span class='green'>{bound2}</span></b><span class='green'>%</span>的同类基金"
                else:
                    s_3 += f"，<b>好于{bound2}</b>%的同类基金"
            # s_3 += "；"
            s_3 += "。"
        except:
            s_3 = ""

        # try:
        #     s_4 = ""
        #     bound1 = 100 - math.ceil(annual_ranking*100)
        #     if bound1 >= 70:
        #         s_4 += f"年化收益率<b>高于<span class='red'>{bound1}</span></b><span class='red'>%</span>的同类基金"
        #     elif bound1 <= 30:
        #         s_4 += f"年化收益率<b>高于<span class='green'>{bound1}</span></b><span class='green'>%</span>的同类基金"
        #     else:
        #         s_4 += f"年化收益率<b>高于{bound1}</b>%的同类基金"
        #
        #     bound2 = 100 - math.ceil(100 * mdd_ranking)
        #     if bound2 >= 70:
        #         s_4 += f"，最大回撤<b>小于<span class='red'>{bound2}</span></b><span class='red'>%</span>的同类基金"
        #     elif bound2 <= 30:
        #         s_4 += f"，最大回撤<b>小于<span class='green'>{bound2}</span></b><span class='green'>%</span>的同类基金"
        #     else:
        #         s_4 += f"，最大回撤<b>小于{bound2}</b>%的同类基金"
        #     s_4 += "。"
        # except:
        #     s_4 = ""
        #     if len(s_3) > 0:
        #         s_3 = s_3[:-1] + "。"

        try:
            # s_5 = ""
            if first_class_type == '债券基金':
                scenario_type = 4
            else:
                scenario_type = 1
            s_5 = get_scenarios_analysis_nowadays(fund_secucode, scenario_type)
            if len(s_5) > 0:
                s_5 = s_5[0]
            else:
                s_5 = ""
        except:
            s_5 = ""

        if s_1 == "" and s_2 == "" and s_3 == "" and s_5 == "":
            remark = ["该基金数据不足，暂无评价。"]
        else:
            remark = ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>' + '<p>' + s_3 + '</p>' + '<p>' + s_5 + '</p>']
            if ann_tim == 1:
                remark = [remark[0].replace('年化收益率', '收益率')]
        return remark
    except:
        return ["该基金数据不足，暂无评价。"]

if __name__ == '__main__':
    request_id = 111
    type = 222
    fund_innercode = 89396
    end_date = '2025-11-28'
    logger.info('start')
    ss = fund_remark_1(request_id, type, fund_innercode, end_date)
    logger.info(ss)