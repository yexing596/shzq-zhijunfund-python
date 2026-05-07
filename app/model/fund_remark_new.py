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
from dateutil import parser

from app.repository.MF_AssetAllocation import get_bond_stock
from app.repository.MF_BenchmarkGrowthRate import get_fund_benchmark_return
from app.repository.MF_FundManagerNew import get_basic_manager_information_lfp
from app.repository.MF_FundNetValueRe import accumulated_unit_nv_rev, accumulated_unit_nv_rev_all
from app.repository.QT_IndexQuote import index_price
from app.repository.fund_company_size import get_company_size
from app.repository.fund_information import get_stock_ratio, get_fund_company
from app.repository.fund_label_category import get_labels_category
from app.repository.fund_labels import get_one_fund_labels
from app.repository.fund_manager_information import get_manager_info
from app.repository.fund_manager_number import get_fund_manager_number
from app.repository.fund_manager_rating_topsis import get_topsis_summary_lfp
from app.repository.fund_number_by_company import get_company_fund_num
from app.repository.fund_rating_portfolio_analysis import get_portfolio_analysis
from app.repository.fund_rating_topsis import get_fundrate_lfp
from app.repository.fund_type import get_fund_type, get_fund_type_lfp
from datetime import datetime
from dateutil.relativedelta import relativedelta

from app.repository.mf_maximum_drawdown_2 import get_maximum_drawdown
from app.repository.mfm_annual_return import get_manager_annual_return
from app.repository.mfm_maximum_drawdown import get_manager_maximum_drawdown
from app.utils import *
from app.repository.mf_interval_return_2 import get_interval_rev
from app.repository.mf_volatility_2 import get_volatility


def price_to_rev(netlist):
    r = list()
    for i in range(1, len(netlist)):
        r.append(math.log(netlist[i] / netlist[i - 1]))

    return r


# 累计收益率
def cumror(netlist):
    '''
    :param netlist:净值曲线
    :return: 累计收益
    '''
    return math.pow(netlist[-1] / netlist[0], 1) - 1


# 年化收益率
def annror(netlist, days):
    '''
    :param netlist:净值曲线
    :return: 年化收益
    '''
    annror_ = (1 + cumror(netlist)) ** (1 / (days / 365)) - 1
    return annror_


def positive_ratio(netlist):
    p = [i for i in netlist if i > 0]

    return len(p) / len(netlist)


# 累计收益率
def cumror(netlist):
    '''
    :param netlist:净值曲线
    :return: 累计收益
    '''
    return math.pow(netlist[-1] / netlist[0], 1) - 1


# 最大回撤率
def maxretrace(netlist):
    r = price_to_rev(netlist)
    asset_return = pd.Series(r)
    if len(asset_return) > 1:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min()
    else:
        mdd = np.nan
    return mdd


def get_rolling_return(asset_return):
    asset_return = asset_return[['EndDate', 'complex_log_return']]
    periods_name = ['360_d']
    periods_time = [252]
    holding_return = {}
    period = periods_name[0]
    period_time = periods_time[0]
    rolling_return = asset_return.rolling(int(period_time)).sum()
    rolling_return = rolling_return.dropna().reset_index(drop=True)
    if not rolling_return.empty:
        holding_return[period] = {}
        total = len(rolling_return)
        holding_return[period]['p0'] = rolling_return.query(
            "complex_log_return > {lower}".format(lower=0)).count().iloc[0] / total
    else:
        holding_return[period] = {'p0': np.nan}
    return holding_return


def fill_fund_num(s):
    if s == None:
        s = 0
    else:
        pass
    return s


def get_return_class(x):
    if x <= 0.2:
        return 1
    elif x <= 0.4:
        return 2
    elif x <= 0.6:
        return 3
    elif x <= 0.8:
        return 4
    elif x <= 1:
        return 5
    else:
        return np.nan


def get_return_risk_rank(fund_innercode, interval):
    intervals = {'three_months': 3, 'six_months': 6, 'one_year': 12,
                 'two_years': 24, 'three_years': 36, 'five_years': 60}
    query = """select return_rank_class, return_rank_market, risk_rank_class, risk_rank_market
    from zhijunfund.mf_interval_return_risk_rank where InnerCode = {code} and intervals = {i}
    """.format(code=fund_innercode, i=intervals[interval])
    return_risk_rank = pd.read_sql(query, DbUtil.get_conn())
    if return_risk_rank.empty:
        return pd.DataFrame()
    return_risk_rank = return_risk_rank.iloc[0]
    return_risk_rank = dict(return_risk_rank.apply(get_return_class))
    return_risk_rank = {k: int(v) for k, v in return_risk_rank.items()}
    return return_risk_rank


def get_return_risk_rank_remark(fund_innercode, interval):
    return_risk_rank = get_return_risk_rank(fund_innercode, interval)
    remark = ""
    if len(return_risk_rank) > 0:
        return_rank = return_risk_rank['return_rank_class']
        return_rank_market = return_risk_rank['return_rank_market']
        risk_rank = return_risk_rank['risk_rank_class']
        risk_rank_market = return_risk_rank['risk_rank_market']
        if return_rank_market in [1, 2]:
            remark = remark + "该基金属于高收益，"
        elif return_rank_market in [4, 5]:
            remark = remark + "该基金属于低收益，"
        else:
            remark = remark + "该基金属于中收益，"
        if risk_rank_market in [1, 2]:
            remark = remark + "低风险产品。"
        elif risk_rank_market in [4, 5]:
            remark = remark + "高风险产品。"
        else:
            remark = remark + "中风险产品。"

        if return_rank == 1:
            remark = remark + "与同类基金相比，收益高，"
        elif return_rank == 2:
            remark = remark + "与同类基金相比，收益较高，"
        elif return_rank == 3:
            remark = remark + "与同类基金相比，收益适中，"
        elif return_rank == 4:
            remark = remark + "与同类基金相比，收益偏低，"
        else:
            remark = remark + "与同类基金相比，收益低，"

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
            remark = remark + "高风险低回报，这种产品不能要。"
        else:
            remark = remark + "适合风险收益平衡的客户，可以承受一定的风险，获得比较理想的收益。交易时注意大盘择时。"
        return remark
    else:
        return ''


def fund_remark(request_id, type, fund_innercode):
    try:
        # fund_innercode = 184515
        remark = ""
        remark1 = ""
        remark2 = ""
        remark3 = ""
        remark4 = ""
        p = -1
        # 储备数据
        code = fund_innercode
        # 全部复权净值
        nv_all = accumulated_unit_nv_rev_all(code)
        # 参数
        year = 3
        today = datetime.today()
        s_day = str(today - relativedelta(years=year))[:10]
        e_day = str(today)[:10]
        stocks_up = ['2019-01-04', '2020-06-09']
        stocks_down = ['2018-01-26', '2019-01-03']
        three_month_ago = str(today - relativedelta(months=3))[:10]
        one_years_ago = str(today - relativedelta(years=1))[:10]
        # 基金列表
        funds = get_fund_type()
        # 确定基金类别
        ft = funds.query("InnerCode == %s" % fund_innercode)
        if (ft['first_class_type'].values[0] == '债券型') & (ft['second_class_type'].values[0] != '可转债型'):
            benchmark_code = 'H11001'
            benchmark_name = '中证全债指数'
        elif (ft['first_class_type'].values[0] == 'QDII') & (ft['second_class_type'].values[0] == '债券型'):
            benchmark_code = 'H11001'
            benchmark_name = '中证全债指数'
        elif (ft['first_class_type'].values[0] == '指数型') & (ft['second_class_type'].values[0] == '债券型'):
            benchmark_code = 'H11001'
            benchmark_name = '中证全债指数'
        elif (ft['first_class_type'].values[0] == '分级基金') & (ft['second_class_type'].values[0] == 'A类份额'):
            benchmark_code = 'H11001'
            benchmark_name = '中证全债指数'
        else:
            benchmark_code = '399300'
            benchmark_name = '沪深300指数'
        benchmark_sign = 1
        # 确定基金类型
        first_ = ft['first_class_type'].values[0]
        second_ = ''
        if (ft['first_class_type'].values[0] == '混合型'):
            second_ = ft['second_class_type'].values[0]
        elif (ft['first_class_type'].values[0] == '债券型'):
            second_ = ft['second_class_type'].values[0]
        elif (ft['first_class_type'].values[0] == 'QDII'):
            second_ = ft['second_class_type'].values[0]
        elif (ft['first_class_type'].values[0] == '指数型'):
            second_ = ft['second_class_type'].values[0]
        elif (ft['first_class_type'].values[0] == '分级基金'):
            second_ = ft['second_class_type'].values[0]
        if second_ == None:
            second_ = ''
        # 业绩基准
        # 业绩基准
        benchmark = index_price(benchmark_code, s_day, e_day)
        benchmark = benchmark.rename(columns={'Tradingday': 'EndDate', 'ClosePrice': 'benchmark'})

        # 判断存续时间和上市状态
        fund_info = funds.query("InnerCode == %s" % code)
        listed_state = fund_info['ListedState'].values[0]
        duration = fund_info['Duration'].values[0]

        if listed_state == 1:
            # 第二部分-模块0-基金类型
            if second_ == '':
                remark1 = remark1 + "该基金类型为<span class='red'>%s</span>。" % first_
            else:
                if first_ == '分级基金':
                    remark1 = remark1 + "该基金类型为<span class='red'>%s</span>，二级分类为<span class='red'>%s</span>。母基金的" % (
                        first_, second_)
                else:
                    remark1 = remark1 + "该基金类型为<span class='red'>%s</span>，二级分类为<span class='red'>%s</span>。" % (
                        first_, second_)

            # 第二部分-模块0-基金持股比例
            stk_ratio = get_stock_ratio(code)
            stk_ratio.fillna(0, inplace=True)
            if (stk_ratio['stock_ratio'].values[0] + stk_ratio['bond_ratio'].values[0]) > 0:
                stkratio = stk_ratio['stock_ratio'].values[0]
                if stkratio >= 0.9:
                    remark1 = remark1 + "持股比例为%s%%，持股比例较高。" % round(stkratio * 100, 2)
                elif (stkratio >= 0.5) & (stkratio < 0.9):
                    remark1 = remark1 + "持股比例为%s%%，持股比例适中。" % round(stkratio * 100, 2)
                else:
                    remark1 = remark1 + "持股比例为%s%%，持股比例偏低。" % round(stkratio * 100, 2)
            pa = get_portfolio_analysis(code)
            pa = pa.query("period==0")

            fund_label = get_one_fund_labels(code)
            fund_category = get_labels_category()
            fund_category = fund_category[['first_label_type', 'label']]
            labels = fund_label[['label']].merge(fund_category, on='label')
            industry_label = labels.query("first_label_type == '行业'")
            theme_label = labels.query("first_label_type == '主题'")
            theme_label = theme_label[~theme_label.label.isin(['单一主题基金', '多主题基金'])]

            if len(pa) > 0:
                stk_crn = pa['stock_CRn'].values[0]
                if stk_crn == None:
                    stk_crn = 0
                ind_crn = pa['industry_CRn'].values[0]
                if ind_crn == None:
                    ind_crn = 0

                # ind_1 = pa['industry_1'].values[0]
                # ind_2 = pa['industry_2'].values[0]
                # ind_3 = pa['industry_3'].values[0]
                inds = ''
                for ind in industry_label.label.tolist():
                    inds = inds + ind
                    inds = inds + '，'
                inds = inds[:-1]

                themes = ''
                for the in theme_label.label.tolist():
                    themes = themes + the
                    themes = themes + '，'
                themes = themes[:-1]

                if (~np.isnan(stk_crn)) & (~np.isnan(ind_crn)):
                    if stk_crn >= 0.7:
                        remark1 = remark1 + "持股集中度为%s%%，持股集中度较高。" % round(stk_crn * 100, 2)
                    elif (stk_crn >= 0.4) & (stk_crn < 0.7):
                        remark1 = remark1 + "持股集中度为%s%%，持股集中度适中。" % round(stk_crn * 100, 2)
                    elif (stk_crn > 0) & (stk_crn < 0.4):
                        remark1 = remark1 + "持股集中度为%s%%，持股集中度较低。" % round(stk_crn * 100, 2)

                    if ind_crn >= 0.8:
                        remark1 = remark1 + "行业集中度为%s%%，行业集中度较高。" % round(ind_crn * 100, 2)
                    elif (ind_crn < 0.8) & (ind_crn >= 0.5):
                        remark1 = remark1 + "行业集中度为%s%%，行业集中度适中。" % round(ind_crn * 100, 2)
                    elif (ind_crn < 0.5) & (ind_crn > 0):
                        remark1 = remark1 + "行业集中度为%s%%，行业集中度偏低。" % round(ind_crn * 100, 2)
                    if inds != '':
                        remark1 = remark1 + "该基金最偏爱行业为：%s。" % inds
                    if themes != '':
                        remark1 = remark1 + "该基金最偏爱主题为：%s。" % themes
                    # 第一部分-模块1-基金评级
            stars = get_fundrate_lfp(code)
            # 计算 基金评级近期变化-out
            if len(stars) >= 2:
                stars_chg = stars.loc[0, 'stars'] - stars.loc[1, 'stars']
                if len(stars) >= 4:
                    stars_chg_max = stars.loc[0, 'stars'] - stars.loc[0:4, 'stars'].max()
                    stars_chg_min = stars.loc[0, 'stars'] - stars.loc[0:4, 'stars'].min()
                else:
                    stars_chg_max = 0
                if (stars_chg >= 2) | ((stars_chg_min >= 2) & (stars_chg >= 0)):
                    remark = remark + "该基金最新星级为<span class='red'>%s星</span>，近期星级<span class='red'>提升显著</span>。" % \
                             stars.loc[0, 'stars']
                elif (stars_chg <= -2) | ((stars_chg_max <= -2) & (stars_chg <= 0)):
                    remark = remark + "该基金最新星级为<span class='red'>%s星</span>，近期星级<span class='green'>下降显著</span>。" % \
                             stars.loc[0, 'stars']
                else:
                    remark = remark + "该基金最新星级为<span class='red'>%s星</span>，近期星级变化不大。" % stars.loc[0, 'stars']
            elif len(stars) == 0:
                remark = remark + "该基金暂无星级数据。"
            elif len(stars) == 1:
                remark = remark + "该基金仅有一期星级数据，星级为<span class='red'>%s星</span>。" % stars.loc[0, 'stars']

            # 第一部分-模块2-收益
            interval_rev = get_interval_rev(code)
            three_month_bench = benchmark.query("(EndDate >= '%s') & (EndDate <= '%s')" % (three_month_ago, e_day))
            one_years_bench = benchmark.query("(EndDate >= '%s') & (EndDate <= '%s')" % (one_years_ago, e_day))
            three_month_bench_rev = cumror(three_month_bench.benchmark.tolist())
            one_years_bench_rev = cumror(one_years_bench.benchmark.tolist())
            if len(interval_rev) > 0:
                interval_rev = interval_rev.sort_values(by='EndDate').tail(1)
                three_month_rev = interval_rev['interval_return_3'].values[0]
                one_years_rev = interval_rev['interval_return_12'].values[0]
                if benchmark_sign == 1:
                    if (~np.isnan(three_month_rev)) & (~np.isnan(one_years_rev)):
                        if (three_month_rev > three_month_bench_rev) & (one_years_rev > one_years_bench_rev):
                            remark = remark + "盈利能力较强，无论近3个月还是近1年，<span class='red'>均跑赢%s</span>。" % benchmark_name
                        elif (three_month_rev > three_month_bench_rev) & (one_years_rev < one_years_bench_rev):
                            remark = remark + "近1年虽然没有跑赢%s，但<span class='red'>近3个月业绩明显走强</span>。" % benchmark_name
                        elif (three_month_rev < three_month_bench_rev) & (one_years_rev > one_years_bench_rev):
                            remark = remark + "近1年虽然跑赢%s，<span class='green'>但近3月业绩不太理想，没有跑赢基准</span>。" % benchmark_name
                        elif (three_month_rev < three_month_bench_rev) & (one_years_rev < one_years_bench_rev):
                            remark = remark + "表现一般，无论近3个月还是近1年，<span class='green'>均跑输%s</span>。" % benchmark_name
                    if (~np.isnan(three_month_rev)) & (np.isnan(one_years_rev)):
                        if three_month_rev > three_month_bench_rev:
                            remark = remark + "近3个月业绩<span class='red'>跑赢%s</span>。" % benchmark_name
                        elif three_month_rev < three_month_bench_rev:
                            remark = remark + "近3个月业绩<span class='green'>跑输%s</span>。" % benchmark_name
                        else:
                            remark = remark + "近3个月业绩，该基金与%s不相上下。" % benchmark_name
                tmp_1_rev = interval_rev[['rank_3', 'rank_all_num_3']]
                tmp_2_rev = interval_rev[['rank_12', 'rank_all_num_12']]
                nan_1_rev = tmp_1_rev['rank_3'].isna().sum()
                nan_2_rev = tmp_2_rev['rank_12'].isna().sum()
                # 计算 二级分类对应的同类收益率率排名比例，数值越大，收益率越大-out
                if nan_1_rev == 0:
                    rank_all_1_rev = (tmp_1_rev['rank_3'] / tmp_1_rev['rank_all_num_3']).values[0]
                    if rank_all_1_rev < 0.33:
                        remark = remark + "与同类基金相比，该基金近3个月收益率<span class='red'>跑赢同类基金</span>，"
                    elif rank_all_1_rev > 0.67:
                        remark = remark + "与同类基金相比，该基金近3个月收益率<span class='green'>跑输同类基金</span>，"
                    else:
                        remark = remark + "与同类基金相比，该基金近3个月收益率与同类基金持平，"
                if nan_2_rev == 0:
                    rank_all_2_rev = (tmp_2_rev['rank_12'] / tmp_2_rev['rank_all_num_12']).values[0]
                    if rank_all_2_rev < 0.33:
                        remark = remark + " 近1年收益率<span class='red'>跑赢同类基金</span>。"
                    elif rank_all_2_rev > 0.67:
                        remark = remark + " 近1年收益率<span class='green'>跑输同类基金</span>。"
                    else:
                        remark = remark + " 近1年收益率与同类基金持平。"
            # 第一部分-模块3-创新高
            if len(nv_all) > 125:
                nv_7_max = nv_all.UnitNVRestored.iloc[-7:].max()
                nv_all_max = nv_all.UnitNVRestored.max()
                # 计算是否近期创过新高-out
                if nv_7_max == nv_all_max:
                    remark = remark + "<span class='red'>在不久前，基金净值再创新高</span>。"
            # 第一部分-模块4-回撤
            three_month_bench_retrace = maxretrace(three_month_bench.benchmark.tolist())
            one_years_bench_retrace = maxretrace(one_years_bench.benchmark.tolist())
            retrace = get_maximum_drawdown(code)
            if len(retrace) > 0:
                retrace = retrace.sort_values(by='EndDate').tail(1)
                three_month_retrace = retrace['maximum_drawdown_3'].values[0]
                one_years_retrace = retrace['maximum_drawdown_12'].values[0]
                if (~np.isnan(three_month_retrace)) & (~np.isnan(one_years_retrace)):
                    if (three_month_retrace > three_month_bench_retrace) & (
                            one_years_retrace < one_years_bench_retrace):
                        remark = remark + "从风险角度看，虽然近1年基金回撤率比%s小，<span class='green'>但近期回撤率增大</span>。" % benchmark_name
                    elif (three_month_retrace < three_month_bench_retrace) & (
                            one_years_retrace > one_years_bench_retrace):
                        remark = remark + "从风险角度看，该基金过去1年回撤率比%s大，<span class='red'>但近期有所改善</span>。" % benchmark_name
                    elif (three_month_retrace > three_month_bench_retrace) & (
                            one_years_retrace > one_years_bench_retrace):
                        remark = remark + "从风险角度看，<span class='green'>该基金过去1年回撤率比%s大，近期也没有改善</span>。" % benchmark_name
                    else:
                        remark = remark + "从风险角度看，<span class='red'>该基金无论过去1年还是近期回撤率均小于%s</span>。" % benchmark_name
            # 第一部分- 模块6 -风险
            g_v = get_volatility(code)
            if len(g_v) > 0:
                g_v = g_v.sort_values(by='EndDate').tail(1)
                tmp_1 = g_v[['rank_3', 'rank_all_num_3']]
                tmp_2 = g_v[['rank_12', 'rank_all_num_12']]
                nan_1 = tmp_1['rank_3'].isna().sum()
                nan_2 = tmp_2['rank_12'].isna().sum()
                # 计算 二级分类对应的同类波动率排名比例，数值越小，波动率越低-out
                if nan_1 == 0:
                    rank_all_1 = (g_v['rank_3'] / g_v['rank_all_num_3']).values[0]
                    if rank_all_1 < 0.33:
                        remark = remark + " 近3个月基金的波动率低于同类基金。"
                    elif rank_all_1 > 0.67:
                        remark = remark + " 近3个月基金的波动率高于同类基金。"
                if nan_2 == 0:
                    rank_all_2 = (g_v['rank_12'] / g_v['rank_all_num_12']).values[0]
                    if rank_all_2 < 0.33:
                        remark = remark + " 近1年基金的波动率低于同类基金。"
                    elif rank_all_2 > 0.67:
                        remark = remark + " 近1年基金的波动率高于同类基金。"
            # 第一部分-模块5-牛熊收益率
            niu_df = nv_all.query("(EndDate >= '%s') & (EndDate <= '%s')" % (stocks_up[0], stocks_up[1]))
            xiong_df = nv_all.query("(EndDate >= '%s') & (EndDate <= '%s')" % (stocks_down[0], stocks_down[1]))
            niu_df_bench = benchmark.query("(EndDate >= '%s') & (EndDate <= '%s')" % (stocks_up[0], stocks_up[1]))
            xiong_df_bench = benchmark.query("(EndDate >= '%s') & (EndDate <= '%s')" % (stocks_down[0], stocks_down[1]))
            # 计算牛市和熊市与业绩基准比较的收益和回撤情况-out
            niu_xiong_remark = ""
            if (len(niu_df) > 125) & (len(xiong_df) > 125):
                niu_rev = cumror(niu_df.UnitNVRestored.tolist())
                xiong_rev = cumror(xiong_df.UnitNVRestored.tolist())
                niu_retrace = maxretrace(niu_df.UnitNVRestored.tolist())
                xiong_retrace = maxretrace(xiong_df.UnitNVRestored.tolist())
                niu_rev_bench = cumror(niu_df_bench.benchmark.tolist())
                xiong_rev_bench = cumror(xiong_df_bench.benchmark.tolist())
                niu_retrace_bench = maxretrace(niu_df_bench.benchmark.tolist())
                xiong_retrace_bench = maxretrace(xiong_df_bench.benchmark.tolist())
                if niu_rev > niu_rev_bench:
                    remark = remark + "从牛熊市角度看，该基金在牛市中收益率<span class='red'>跑赢了</span>%s，" % benchmark_name
                    niu_xiong_remark = "该基金牛市盈利能力较好，是个不错的挣钱工具。"
                if niu_rev < niu_rev_bench:
                    remark = remark + "从牛熊市角度看，该基金在牛市中收益率<span class='green'>跑输了</span>%s，" % benchmark_name
                    niu_xiong_remark = "该基金牛市盈利能力较差，牛市中不是一个好选择。"
                if niu_retrace > niu_retrace_bench:
                    remark = remark + "<span class='green'>回撤率大于%s</span>。" % benchmark_name
                if niu_retrace < niu_retrace_bench:
                    remark = remark + "<span class='red'>回撤率小于%s</span>。" % benchmark_name
                if xiong_rev > xiong_rev_bench:
                    remark = remark + "在熊市中收益率<span class='red'>跑赢了</span>%s，" % benchmark_name
                if xiong_rev < xiong_rev_bench:
                    remark = remark + "在熊市中收益率<span class='green'>跑输了</span>%s，" % benchmark_name
                if xiong_retrace > xiong_retrace_bench:
                    remark = remark + "<span class='green'>回撤率大于%s</span>。" % benchmark_name
                    niu_xiong_remark = "该基金熊市抗风险能力较弱，参与时注意大盘择时，逢高止盈。"
                if xiong_retrace < xiong_retrace_bench:
                    remark = remark + "<span class='red'>回撤率小于%s</span>。" % benchmark_name
                    niu_xiong_remark = "该基金熊市抗风险能力较强，即使不做择时，也可能跑赢大盘。"
                    # 第一部分-模块7-收益预测
            if (listed_state == 1) & (duration >= 1095):
                nv = accumulated_unit_nv_rev(code, s_day, e_day)
                if len(nv) > 500:
                    nv.sort_values(by='EndDate', inplace=True)
                    day_counts = (parser.parse(e_day) - parser.parse(s_day)).days
                    # 近3年年化收益率-out
                    ann = annror(nv.UnitNVRestored.tolist(), day_counts)
                    rev_stas = nv[['EndDate', 'UnitNVRestored']]
                    rev_stas['complex_log_return'] = rev_stas.UnitNVRestored.apply(lambda s: np.log(s)).diff()
                    rev_stas.dropna(inplace=True)
                    # nv['last_one_years_nv'] = nv.UnitNVRestored.shift(-252)
                    # nv['next_one_year_chg'] = (nv['last_one_years_nv'] - nv['UnitNVRestored']) / nv['UnitNVRestored']
                    # nv.dropna(inplace=True)
                    # 近2年持有一年正收益的概率-out
                    p_dic = get_rolling_return(rev_stas)
                    p = p_dic['360_d']['p0']
                    remark = remark + "通过大数据分析，近3年持有该基金1年以上获利的概率为<span class='red'>%s%%</span>，年化收益率为<span class='red'>%s%%</span>。" % (
                        round(p * 100, 2), round(ann * 100, 2))
                    if p > 0.6:
                        if ann > 0.2:
                            remark = remark + "盈利能力很强，业界良心，值得信赖。"
                        elif (ann <= 0.2) & (ann >= 0.1):
                            remark = remark + "盈利能力不错，稳定性强!"
                        else:
                            remark = remark + "收益虽低，但稳定性尚可，挣钱的概率还是很大的！"
                    elif (p >= 0.3) & (p <= 0.6):
                        if ann > 0.2:
                            remark = remark + "虽然可以帮您获取不菲的收益，但稳定性一般，购买前要注意择时哦！"
                        if (ann < 0.2) & (ann > 0.1):
                            remark = remark + "中规中矩，可以帮助挣取一定的收益，但稳定性一般。"
                        if ann <= 0.1:
                            remark = remark + "收益一般，表现也不是很稳定，去找找其他优秀的基金吧！"
                    else:
                        remark = remark + "运作一般，业绩很不稳定，小心购买。"
            manager = get_basic_manager_information_lfp(code)
            if len(manager) > 0:
                remark2 = '<p>基金经理一共%s名。</p>' % len(manager)
                for m in manager.PersonalCode.tolist():
                    tmp_m = get_manager_info(m)
                    name = tmp_m['ChineseName'].values[0]
                    ExperienceTime = tmp_m['ExperienceTime'].values[0]
                    funds_in_total = tmp_m['funds_in_total'].values[0]
                    funds_under_management = tmp_m['funds_under_management'].values[0]
                    size_no_MF = tmp_m['size_no_MF'].values[0]
                    represent_fund = tmp_m['represent_fund'].values[0]
                    manager_r = "%s，从业%s年，累计管理产品%s只。目前在管基金%s只，剔除货币基金总规模%s亿元，代表基金：%s。" % (
                        name, ExperienceTime, funds_in_total, funds_under_management, round(size_no_MF / 100000000, 2),
                        represent_fund)
                    manager_stars = get_topsis_summary_lfp(m)
                    if len(manager_stars) == 2:
                        if (manager_stars[0] - manager_stars[1]) >= 2:
                            manager_r = manager_r + "基金经理评级为%s星，<span class='red'>近期评级提升较多</span>。" % manager_stars[0]
                        elif (manager_stars[0] - manager_stars[1]) <= -2:
                            manager_r = manager_r + "基金经理评级为%s星，<span class='green'>近期评级下降较多</span>。" % manager_stars[0]
                        else:
                            manager_r = manager_r + "基金经理评级为%s星，近期评级变化不大。" % manager_stars[0]
                    elif len(manager_stars) == 1:
                        manager_r = manager_r + "基金经理评级为%s星。" % manager_stars[0]
                    else:
                        manager_r = manager_r + "该基金经理暂无评级。"
                    manager_annual_return = get_manager_annual_return(m)
                    nan_m_3 = manager_annual_return['annual_return_3'].isna().sum()
                    nan_m_1 = manager_annual_return['annual_return_1'].isna().sum()
                    if nan_m_3 == 0:
                        m_r = manager_annual_return['annual_return_3'].values[0]
                        r_all_3 = manager_annual_return['rank_all_num_3'].values[0]
                        r_3 = manager_annual_return['rank_3'].values[0]
                        ratio_3 = r_3 / r_all_3
                        manager_r = manager_r + "近3年，该基金基金经理指数年化收益率为%s%%，在全部%s名同类基金经理中，该指标排名%s。" % (
                            round(m_r * 100, 2), r_all_3, r_3)
                        if ratio_3 < 0.25:
                            if m_r > 0.1:
                                manager_r = manager_r + "该基金经理<span class='red'>博取收益能力强</span>，可以实实在在为基民创造收益。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='red'>博取收益能力相对较强</span>，但近3年由于行情原因，为基金创造收益有限。"
                        elif ratio_3 > 0.75:
                            if m_r < -0.1:
                                manager_r = manager_r + "该基金经理<span class='green'>博取收益能力弱</span>，近3年表现不佳。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='green'>博取收益能力相对同类基金经理较弱</span>。"
                        else:
                            manager_r = manager_r + "该基金经理博取收益能力处于同行中游水平，中规中矩。"
                    elif nan_m_1 == 0:
                        m_r = manager_annual_return['annual_return_1'].values[0]
                        r_all_1 = manager_annual_return['rank_all_num_1'].values[0]
                        r_1 = manager_annual_return['rank_1'].values[0]
                        ratio_1 = r_1 / r_all_1
                        manager_r = manager_r + "近1年，该基金基金经理指数年化收益率为%s%%，在全部%s名同类基金经理中，该指标排名%s。" % (
                            round(m_r * 100, 2), r_all_1, r_1)
                        if ratio_1 < 0.25:
                            if m_r > 0.1:
                                manager_r = manager_r + "该基金经理<span class='red'>博取收益能力强</span>，可以实实在在为基民创造收益。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='red'>博取收益能力相对较强</span>，但近1年由于行情原因，为基金创造收益有限。"
                        elif ratio_1 > 0.75:
                            if m_r < -0.1:
                                manager_r = manager_r + "该基金经理<span class='green'>博取收益能力弱</span>，近1年表现不佳。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='green'>博取收益能力相对同类基金经理较弱</span>。"
                        else:
                            manager_r = manager_r + "该基金经理博取收益能力处于同行中游水平，中规中矩。"
                    manager_maximum_drawdown = get_manager_maximum_drawdown(m)
                    nan_m_md_3 = manager_maximum_drawdown['maximum_drawdown_3'].isna().sum()
                    nan_m_md_1 = manager_maximum_drawdown['maximum_drawdown_1'].isna().sum()
                    if nan_m_md_3 == 0:
                        m_md = manager_maximum_drawdown['maximum_drawdown_3'].values[0]
                        md_all_3 = manager_maximum_drawdown['rank_all_num_3'].values[0]
                        md_3 = manager_maximum_drawdown['rank_3'].values[0]
                        ratio_3 = md_3 / md_all_3
                        manager_r = manager_r + "近3年，该基金基金经理指数最大回撤率为%s%%，在全部%s名同类基金经理中，该指标排名%s。" % (
                            round(m_md * 100, 2), md_all_3, md_3)
                        if ratio_3 < 0.25:
                            if m_md < 0.2:
                                manager_r = manager_r + "该基金经理<span class='red'>风险控制能力强</span>，近3年最大回撤率较低。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='red'>风险控制能力相对较强</span>，但近3年由于行情原因，最大回撤率略大。"
                        elif ratio_3 > 0.75:
                            if m_md > 0.35:
                                manager_r = manager_r + "该基金经理<span class='green'>风险控制能力弱</span>，近3年回撤较大。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='green'>风险控制能力相对同类基金经理较弱</span>。"
                        else:
                            manager_r = manager_r + "该基金经理风险控制能力处于同行中游水平，中规中矩。"
                    elif nan_m_md_1 == 0:
                        m_md = manager_maximum_drawdown['maximum_drawdown_1'].values[0]
                        md_all_1 = manager_maximum_drawdown['rank_all_num_1'].values[0]
                        md_1 = manager_maximum_drawdown['rank_1'].values[0]
                        ratio_1 = md_1 / md_all_1
                        manager_r = manager_r + "近1年，该基金基金经理指数最大回撤率为%s%%，在全部%s名同类基金经理中，该指标排名%s。" % (
                            round(m_md * 100, 2), md_all_1, md_1)
                        if ratio_1 < 0.25:
                            if m_md < 0.2:
                                manager_r = manager_r + "该基金经理<span class='red'>风险控制能力强</span>，近1年最大回撤率较低。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='red'>风险控制能力相对较强</span>，但近1年由于行情原因，最大回撤率略大。"
                        elif ratio_1 > 0.75:
                            if m_md > 0.35:
                                manager_r = manager_r + "该基金经理<span class='green'>风险控制能力弱</span>，近1年回撤较大。"
                            else:
                                manager_r = manager_r + "该基金经理<span class='green'>风险控制能力相对同类基金经理较弱</span>。"
                        else:
                            manager_r = manager_r + "该基金经理风险控制能力处于同行中游水平，中规中矩。"
                    manager_r = '<p>' + manager_r + '</p>'
                    remark2 = remark2 + manager_r
            fund_company = get_fund_company(code)
            fund_company_code = fund_company['company_code'].values[0]
            if len(fund_company) > 0:
                remark3 = "该基金属于%s旗下的公募基金产品。" % fund_company['company'].values[0]
                company_size = get_company_size(fund_company_code)
                if len(company_size) > 0:
                    pub_date_company = company_size.EndDate.drop_duplicates().tolist()
                    company_size_now = company_size[company_size.EndDate == pub_date_company[-1]]
                    company_size_now_all = company_size_now[company_size_now.first_class_type == '全部类型']
                    company_size_now_no_all = company_size_now[company_size_now.first_class_type == '非货币理财']
                    company_now_all_size_1 = company_size_now_all['NV'].values[0]
                    company_now_all_size_num = company_size_now_all['all_num'].values[0]
                    company_now_all_size_rank = company_size_now_all['rank_num'].values[0]
                    company_now_no_all_size_1 = company_size_now_no_all['NV'].values[0]
                    company_now_no_all_size_rank = company_size_now_no_all['rank_num'].values[0]
                    remark3 = remark3 + "旗下基金总规模%s亿元，在全部%s家基金公司中，排名第%s名，剔除货币理财型基金基金规模为%s亿元，排名第%s名。" % (
                        round(company_now_all_size_1, 2), round(company_now_all_size_num, 2),
                        round(company_now_all_size_rank, 2),
                        round(company_now_no_all_size_1, 2), round(company_now_no_all_size_rank, 2))
                    if len(pub_date_company) > 1:
                        company_size_last = company_size[company_size.EndDate == pub_date_company[-2]]
                        company_size_last_no_all = company_size_last[company_size_last.first_class_type == '非货币理财']
                        company_size_last_no_all_1 = company_size_last_no_all['NV'].values[0]
                        nv_chg = company_now_no_all_size_1 - company_size_last_no_all_1
                        if nv_chg > 0:
                            remark3 = remark3 + "非货币理财型基金规模，<span class='red'>与上季度相比增加%s亿元</span>。" % round(nv_chg, 2)
                        else:
                            remark3 = remark3 + "非货币理财型基金规模，<span class='green'>与上季度相比减少%s亿元</span>。" % round(nv_chg, 2)
                company_fund_num = get_company_fund_num(fund_company_code)
                if len(company_fund_num) > 0:
                    fund_num_1 = \
                        company_fund_num.loc[company_fund_num['first_class_type'] == '全部类型', 'fund_number'].values[0]
                    fund_num_stock = \
                        company_fund_num.loc[company_fund_num['first_class_type'] == '股票型', 'fund_number'].values[0]
                    fund_num_mix = \
                        company_fund_num.loc[company_fund_num['first_class_type'] == '混合型', 'fund_number'].values[0]
                    fund_num_bond = \
                        company_fund_num.loc[company_fund_num['first_class_type'] == '债券型', 'fund_number'].values[0]
                    remark3 = remark3 + "旗下管理基金一共%s只。" % fund_num_1
                    fund_num_stock = fill_fund_num(fund_num_stock)
                    fund_num_mix = fill_fund_num(fund_num_mix)
                    fund_num_bond = fill_fund_num(fund_num_bond)
                    remark3 = remark3 + "其中，股票型基金%s只，混合型基金%s只，债券型基金%s只。" % (fund_num_stock, fund_num_mix, fund_num_bond)
                company_manager_num = get_fund_manager_number(fund_company_code)
                if len(company_manager_num) > 0:
                    company_manager_num_1 = company_manager_num['manager_number'].values[0]
                    company_manager_num_rank = company_manager_num['rank_num'].values[0]
                    company_manager_num_all = company_manager_num['all_num'].values[0]
                    remark3 = remark3 + "旗下基金经理一共%s名，在%s家基金公司中，该数据排名第%s名。" % (
                        company_manager_num_1, company_manager_num_all, company_manager_num_rank)
            # 第二部分 基金总结的综述
            if len(stars) > 0:
                if stars.loc[0, 'stars'] < 3:
                    remark4 = "该基金管理能力差，谨慎参与。"
                elif stars.loc[0, 'stars'] >= 4:
                    remark4 = "该基金管理能力优秀，可以重点关注。"
                else:
                    remark4 = "该基金运作能力较好，可以适当关注。"
            tmp3 = get_return_risk_rank_remark(fund_innercode, 'three_years')
            tmp1 = get_return_risk_rank_remark(fund_innercode, 'one_year')
            if len(tmp3) > 0:
                remark4 = remark4 + tmp3
            elif len(tmp1) > 0:
                remark4 = remark4 + tmp1
            else:
                remark4 = remark4 + "基金净值数据不足，上述分析仅供参考。"
            remark4 = remark4 + niu_xiong_remark
            if p >= 0:
                if p > 0.75:
                    remark4 = remark4 + '从近3年持有1年获利胜率看，胜率较高，可以放心参与。'
                elif p < 0.40:
                    remark4 = remark4 + '从近3年持有1年获利胜率看，胜率较低，需要谨慎参与。'
                else:
                    remark4 = remark4 + '从近3年持有1年获利胜率看，胜率适中，参与时尽量逢低买入，谨慎追高。'
        else:
            remark = remark + '基金状态为非上市。'
        remark1 = '<p>' + remark1 + '</p>'
        remark = '<p>' + remark + '</p>'
        remark = remark + '<p>' + '综上，' + remark4 + '</p>'
        remark3 = '<p>' + remark3 + '</p>'
        return [remark1, remark, remark2, remark3]
    except:
        return ["该基金数据不足，暂无总结。"]


if __name__ == '__main__':
    # ss = fund_remark(7017)
    print("V")
