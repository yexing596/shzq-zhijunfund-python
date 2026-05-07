# -*- coding: utf-8 -*-
"""
Created on Mon Nov  9 16:02:01 2020

@author: shau
"""
from __future__ import division
from app.repository.fund_manager_scenario_stats import get_scenario_stats
from app.repository.mfm_annual_return import get_manager_indicator
from app.repository.index_indicators import get_index_indicator_by_date_and_period
from app.repository.fund_manager_index import get_manager_index_by_date
from datetime import datetime
from app.repository.QT_TradingDayNew import get_trading_days
from app.repository.SHZQ_FundTagChange import get_fundtag
from dateutil.relativedelta import relativedelta
import numpy as np
import pandas as pd
from app.common.log import logger

def get_manager_performance(personal_id, end_date, fund_innercode):
    #end_date = pd.to_datetime('2022-09-13')
    end_date = pd.to_datetime(end_date)
    start_date = end_date + relativedelta(days=-30)
    tradingdays = get_trading_days(start_date, end_date)
    threshold_date = tradingdays['TradingDay'].iloc[-6]

    annual_returns = get_manager_indicator(manager_code=personal_id, indicator='annual_return',
                                          start_date=threshold_date, end_date=end_date)
    maximum_drawdowns = get_manager_indicator(manager_code=personal_id, indicator='maximum_drawdown',
                                           start_date=threshold_date, end_date=end_date)
    sharpe_ratios = get_manager_indicator(manager_code=personal_id, indicator='sharpe',
                                           start_date=threshold_date, end_date=end_date)
    down_stds = get_manager_indicator(manager_code=personal_id, indicator='down_std',
                                          start_date=threshold_date, end_date=end_date)
    manager_types = annual_returns['manager_type'].unique().tolist()
    if fund_innercode:
        fund_tag = get_fundtag(fund_innercode, end_date)
        if not fund_tag.empty:
            fund_tag = fund_tag['FundTagName'].iloc[0]
            if fund_tag == '权益型':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 101]
            elif fund_tag == '固收型':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 102]
            elif fund_tag == '偏债混合':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 103]
            elif fund_tag == '权益指数型':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 104]
            elif fund_tag == '固收指数型':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 105]
            elif fund_tag == '货币型':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 106]
            elif fund_tag == 'FOF':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 107]
            elif fund_tag == 'QDII':
                manager_types = [manager_type for manager_type in manager_types if manager_type == 108]
            else:
                manager_types = [manager_type for manager_type in manager_types if manager_type == 109]


    s_1 = ''
    if len(manager_types) > 0:
        for manager_type in manager_types:
            logger.info(manager_type)
            if manager_type == 101:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = '权益型'
            elif manager_type == 102:
                index_code = 'H11001'
                bench_name = '中证全债'
                manager_type_name = '固收型'
            elif manager_type == 103:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = '偏债混合'
            elif manager_type == 104:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = '权益指数型'
            elif manager_type == 105:
                index_code = 'H11001'
                bench_name = '中证全债'
                manager_type_name = '固收指数型'
            elif manager_type == 106:
                index_code = 'H11001'
                bench_name = '中证全债'
                manager_type_name = '货币型'
            elif manager_type == 107:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = 'FOF'
            elif manager_type == 108:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = 'QDII'
            else:
                index_code = '000300'
                bench_name = '沪深300'
                manager_type_name = '其他'

            if manager_type != 109:
                manager_r_1 = ""
                annual_return = annual_returns[annual_returns['manager_type'] == manager_type]
                max_end_date = annual_return['end_date'].max()
                annual_return = annual_return[annual_return['end_date'] == max_end_date]
                maximum_drawdown = maximum_drawdowns[maximum_drawdowns['manager_type'] == manager_type]
                maximum_drawdown = maximum_drawdown[maximum_drawdown['end_date'] == max_end_date]
                sharpe_ratio = sharpe_ratios[sharpe_ratios['manager_type'] == manager_type]
                sharpe_ratio = sharpe_ratio[sharpe_ratio['end_date'] == max_end_date]
                down_std = down_stds[down_stds['manager_type'] == manager_type]
                down_std = down_std[down_std['end_date'] == max_end_date]
                value_m_60 = annual_return['annual_return_60'].isna().sum()
                nan_m_60 = annual_return['rank_60'].isna().sum()
                value_m_36 = annual_return['annual_return_36'].isna().sum()
                nan_m_36 = annual_return['rank_36'].isna().sum()
                value_m_12 = annual_return['annual_return_12'].isna().sum()
                nan_m_12 = annual_return['rank_12'].isna().sum()

                if nan_m_36 == 0 and value_m_36 == 0:
                    m_r = annual_return['annual_return_36'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_36'].iloc[0]
                    b_r = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                                 indicator='annual_return', period='36')
                    b_m = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                                 indicator='maximum_drawdown', period='36')
                    manager_r_1 += "近3年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    # if m_r > b_r:
                    #     manager_r_1 += f"<b>好于</b>{bench_name}。"
                    # else:
                    #     manager_r_1 += f"<b>差于</b>{bench_name}。"
                    if -m_m > b_m:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>好于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"
                    else:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>差于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"
                    if not pd.isnull(annual_return['rank_all_num_36'].iloc[0]):
                        annual_return_percent = annual_return['rank_36'].iloc[0] / annual_return['rank_all_num_36'].iloc[0]
                        maximum_drawdown_percent = maximum_drawdown['rank_36'].iloc[0] / \
                                                   maximum_drawdown['rank_all_num_36'].iloc[0]
                        sharpe_percent = sharpe_ratio['rank_36'].iloc[0] / sharpe_ratio['rank_all_num_36'].iloc[0]
                        down_std_percent = down_std['rank_36'].iloc[0] / down_std['rank_all_num_36'].iloc[0]
                        ret = (annual_return_percent + sharpe_percent) / 2
                        # risk = (maximum_drawdown_percent + down_std_percent) / 2
                        risk = maximum_drawdown_percent
                        if ret < 0.3:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能力强</b>，"
                        elif ret > 0.7:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能力弱</b>，"
                        else:
                            manager_r_1 += "较同期同类型基金经理，博取收益能力<b>中等</b>，"
                        if risk < 0.3:
                            manager_r_1 += "<b>控制风险能力强</b>。"
                        elif risk > 0.7:
                            manager_r_1 += "<b>控制风险能力弱</b>。"
                        else:
                            manager_r_1 += "控制风险能力<b>中等</b>。"
                elif nan_m_12 == 0 and value_m_12 == 0:
                    m_r = annual_return['annual_return_12'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_12'].iloc[0]
                    b_r = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                                 indicator='annual_return', period='12')
                    b_m = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                                 indicator='maximum_drawdown', period='12')
                    manager_r_1 += "近1年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    # if m_r > b_r:
                    #     manager_r_1 += f"<b>好于</b>{bench_name}。"
                    # else:
                    #     manager_r_1 += f"<b>差于</b>{bench_name}。"
                    if -m_m > b_m:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>好于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"
                    else:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>差于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"
                    if not pd.isnull(annual_return['rank_all_num_12'].iloc[0]):
                        annual_return_percent = annual_return['rank_12'].iloc[0] / annual_return['rank_all_num_12'].iloc[0]
                        maximum_drawdown_percent = maximum_drawdown['rank_12'].iloc[0] / \
                                                   maximum_drawdown['rank_all_num_12'].iloc[0]
                        sharpe_percent = sharpe_ratio['rank_12'].iloc[0] / sharpe_ratio['rank_all_num_12'].iloc[0]
                        down_std_percent = down_std['rank_12'].iloc[0] / down_std['rank_all_num_12'].iloc[0]
                        ret = (annual_return_percent + sharpe_percent) / 2
                        # risk = (maximum_drawdown_percent + down_std_percent) / 2
                        risk = maximum_drawdown_percent
                        if ret < 0.3:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能强</b>，"
                        elif ret > 0.7:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能力弱</b>，"
                        else:
                            manager_r_1 += "较同期同类型基金经理，博取收益能力<b>中等</b>，"
                        if risk < 0.3:
                            manager_r_1 += "<b>控制风险能力强</b>。"
                        elif risk > 0.7:
                            manager_r_1 += "<b>控制风险能力弱</b>。"
                        else:
                            manager_r_1 += "控制风险能力<b>中等</b>。"
                elif nan_m_60 == 0 and value_m_60 == 0:
                    m_r = annual_return['annual_return_60'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_60'].iloc[0]
                    b_r = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                           indicator='annual_return', period='60')
                    b_m = get_index_indicator_by_date_and_period(index_code=index_code, end_date=max_end_date,
                                                           indicator='maximum_drawdown', period='60')
                    manager_r_1 += "近5年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    # if m_r > b_r:
                    #     manager_r_1 += f"<b>好于</b>{bench_name}。"
                    # else:
                    #     manager_r_1 += f"<b>差于</b>{bench_name}。"
                    if -m_m > b_m:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>好于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"
                    else:
                        # manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%，<b>差于</b>{bench_name}。"
                        manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}%。"

                    if not pd.isnull(annual_return['rank_all_num_60'].iloc[0]):
                        annual_return_percent = annual_return['rank_60'].iloc[0] / annual_return['rank_all_num_60'].iloc[0]
                        maximum_drawdown_percent = maximum_drawdown['rank_60'].iloc[0] / \
                                                   maximum_drawdown['rank_all_num_60'].iloc[0]
                        sharpe_percent = sharpe_ratio['rank_60'].iloc[0] / sharpe_ratio['rank_all_num_60'].iloc[0]
                        down_std_percent = down_std['rank_60'].iloc[0] / down_std['rank_all_num_60'].iloc[0]
                        ret = (annual_return_percent + sharpe_percent)/2
                        # risk = (maximum_drawdown_percent + down_std_percent)/2
                        risk = maximum_drawdown_percent
                        if ret < 0.3:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能力强</b>，"
                        elif ret > 0.7:
                            manager_r_1 += "较同期同类型基金经理，<b>博取收益能力弱</b>，"
                        else:
                            manager_r_1 += "较同期同类型基金经理，博取收益能力<b>中等</b>，"
                        if risk < 0.3:
                            manager_r_1 += "<b>控制风险能力强</b>。"
                        elif risk > 0.7:
                            manager_r_1 += "<b>控制风险能力弱</b>。"
                        else:
                            manager_r_1 += "控制风险能力<b>中等</b>。"
                elif nan_m_36 == 0 and value_m_36 == 1:
                    m_r = annual_return['annual_return_36'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_36'].iloc[0]
                    manager_r_1 += "近3年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-3) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates / 30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                    manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}。"
                elif nan_m_12 == 0 and value_m_12 == 1:
                    m_r = annual_return['annual_return_12'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_12'].iloc[0]
                    manager_r_1 += "近1年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-1) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates / 30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                    manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}。"
                elif nan_m_60 == 0 and value_m_60 == 1:
                    m_r = annual_return['annual_return_60'].iloc[0]
                    m_m = maximum_drawdown['maximum_drawdown_60'].iloc[0]
                    manager_r_1 += "近5年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-5) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates/30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                    manager_r_1 += f"最大回撤为{round(-m_m * 100, 2)}。"
                elif nan_m_36 == 1 and value_m_36 == 0:
                    m_r = annual_return['annual_return_36'].iloc[0]
                    manager_r_1 += "近3年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-3) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates / 30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                elif nan_m_12 == 1 and value_m_12 == 0:
                    m_r = annual_return['annual_return_12'].iloc[0]
                    manager_r_1 += "近1年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-1) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates / 30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                elif nan_m_60 == 1 and value_m_60 == 0:
                    m_r = annual_return['annual_return_60'].iloc[0]
                    manager_r_1 += "近5年，该经理的%s指数年化收益率为<span style='color:%s'>%s%%</span>，" % \
                                   (manager_type_name, "red" if m_r >= 0 else "green", round(m_r * 100, 2))
                    start = max_end_date + relativedelta(years=-5) + relativedelta(days=1)
                    manager_index = get_manager_index_by_date(personal_id, manager_type, start, max_end_date)
                    temp_tradingdays = get_trading_days(start, max_end_date)
                    missing = manager_index.merge(temp_tradingdays, left_on='EndDate', right_on='TradingDay', how='right')
                    missing_dates = len(missing[missing['EndDate'].isnull()])
                    if missing_dates <= 30:
                        manager_r_1 += "期间有%s天未管理产品。" % (missing_dates)
                    else:
                        missing_months = round(missing_dates / 30, 2)
                        manager_r_1 += "期间有%s个月未管理产品。" % (missing_months)
                else:
                    # manager_r_1 += f"该基金经理具有{manager_type_name}指数，但指数历史短于1年。"
                    manager_r_1 += " "
                # manager_r_1 = '<p>' + manager_r_1 + '</p>'
                s_1 += manager_r_1
                manager_r_2 = ""
            else:
                s_1 += " "

            tmp = get_scenario_stats(personal_id, manager_type, end_date)
            if tmp.empty:
                manager_r_4 = ""
                s_1 += manager_r_4
                continue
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
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 = "在股票上涨市中收益表现总体<b>跑赢市场</b>"
                else:
                    manager_r_4 = "在债市牛市中收益表现总体<b>跑赢市场</b>"
            elif bull in [4, 3]:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 = "在股票上涨市中收益表现<b>和市场相当</b>"
                else:
                    manager_r_4 = "在债市牛市中收益表现<b>和市场相当</b>"
            elif bull in [2, 1]:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 = "在股票上涨市中收益表现总体<b>跑输市场</b>"
                else:
                    manager_r_4 = "在债市牛市中收益表现总体<b>跑输市场</b>"
            else:
                manager_r_4 = ""

            if bear == 6 and bull != 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "，股票下跌市中风控表现总体<b>跑赢市场</b>"
                else:
                    manager_r_4 += "，债市熊市中风控表现总体<b>跑赢市场</b>"
            elif bear == 6 and bull == 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "股票下跌市中风控表现总体<b>跑赢市场</b>"
                else:
                    manager_r_4 += "债市熊市中风控表现总体<b>跑赢市场</b>"
            elif bear in [4, 3] and bull != 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "，股票下跌市中风控表现总体<b>和市场相当</b>"
                else:
                    manager_r_4 += "，债市熊市中风控表现总体<b>和市场相当</b>"
            elif bear in [4, 3] and bull == 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "股票下跌市中风控表现总体<b>和市场相当</b>"
                else:
                    manager_r_4 += "债市熊市中风控表现总体<b>和市场相当</b>"
            elif bear in [2, 1] and bull != 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "，股票下跌市中风控表现总体<b>跑输市场</b>"
                else:
                    manager_r_4 += "，债市熊市中风控表现总体<b>跑输市场</b>"
            elif bear in [2, 1] and bull == 0:
                if manager_type in (101, 103, 104, 107, 108):
                    manager_r_4 += "股票下跌市中风控表现总体<b>跑输市场</b>"
                else:
                    manager_r_4 += "债市熊市中风控表现总体<b>跑输市场</b>"
            else:
                manager_r_4 += ""

            if manager_r_4 != "":
                manager_r_4 += "。"

            # if len(manager_r_4) != 0:
            #     manager_r_4 = '<p>' + manager_r_4 + '</p>'
            s_1 += manager_r_4
    if len(s_1) != 0:
        return [s_1]
    else:
        # return ["该基金经理对应产品属性下的最新经理指数数据暂时无法获得。"]
        return [""]


def manager_performance(personal_id, end_date, fund_innercode=None):
    try:
        return get_manager_performance(personal_id, end_date, fund_innercode)
    except:
        # return ["该基金经理对应产品属性下的最新经理指数数据暂时无法获得。"]
        return [""]


if __name__ == '__main__':
    # miccheck = fund_manager_return(1, 1, 101001185, 1)
    # miccheckr = fund_manager_risk(1, 1, 101001185, 1)
    personal_id = 101001246
    end_date = '2025-08-12'
    fund_innercode = 2516
    mic = get_manager_performance(personal_id, end_date, fund_innercode)
    print(mic)
