# -*- coding: utf-8 -*-
"""
Created on Fri Apr  3 10:05:07 2020
基金指标计算-标准化流程-线上部署
# 200624版本-叠加周频净值发布
@author: Administrator
"""
import datetime as dt
from dateutil.relativedelta import relativedelta
from dateutil import parser
from functools import reduce
from scipy import stats
from app.model.basic_func import *
from app.model.indicator_calculator import *
from app.repository.fund_information import *
from app.repository.mf_return import get_fund_return_by_period, get_fund_ret_by_fund
from app.repository.mf_mfreturn import get_mfund_return_by_period
from app.repository.mf_interval_return import *
from app.repository.mf_volatility import *
from app.repository.index_daily_quote import get_index_price_from_daily_quote
from app.repository.MF_BenchmarkGrowthRate import *
from app.repository.fund_type_category import *
from app.utils import *
from app.common.log import logger


def calculate_fund_missing_rate(fundnv, b_mark):
    """
    筛选基金，将净值发布异常的基金剔除，保留正常发布净值
    的开放式基金；

    Parameters
    ----------
    fundpool : DataFrame
        DESCRIPTION.全基金池信息
    fundnv : DataFrame
        DESCRIPTION.全部基金净值信息
    b_mark : DataFrame
        DESCRIPTION.业绩基准，一般为沪深300指数行情数据

    Returns
    -------
    fund_unus : list
        DESCRIPTION.异常基金代码列表
    fund_regular : list
        DESCRIPTION.正常基金代码列表
    fund_data_less_stat : DataFrame
        DESCRIPTION.基金净值缺失统计表

    """

    jy = b_mark[['end_date', 'close']]
    jy = jy.rename(columns={'end_date': 'jy_date'})
    fund_date_lst = fundnv.end_date.tolist()
    s_day = fund_date_lst[0]
    e_day = fund_date_lst[-1]
    jy_fund = jy[(jy['jy_date'] >= s_day) & (jy['jy_date'] <= e_day)]
    if jy_fund.empty:
        return 1
    fund_actual_length = len(jy_fund)
    ret = pd.merge(jy_fund, fundnv, left_on='jy_date', right_on='end_date', how='outer')
    fund_less = len(ret[ret['fund_return'].isnull()])
    missing_rate = fund_less/fund_actual_length

    return missing_rate


def cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day, week_first_day, fund_type):
    res = list()
    for p in periods:
        # print(p)
        if p == 'thisyear':
            s_time = parser.parse(this_year_first_day)
        elif p == 'week':
            s_time = parser.parse(week_first_day)
        elif p == 'all':
            s_time = fund_ret['end_date'].min()
        else:
            s_time = lastday - relativedelta(months=p)

        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()
        day_num = (e - s).days

        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        if fund_type in ['货币市场基金', '短期理财债券基金']:
            fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')
            fund_benchmark = fund_benchmark.fillna(0)
        else:
            fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')
        fund_benchmark = fund_benchmark.sort_values(by='end_date')
        # merged_return = fund_benchmark.iloc[1:]  # 区间内第1个交易日的收益数据需要剔除，因为认为在第1个交易日买入
        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan
        if p in ['week', 1, 'all']:
            p1 = 0  # 如果时间区间是近1周或者近1月，只要有1个数据点就计算
        elif p == 'thisyear':
            p1 = int((lastday - parser.parse(this_year_first_day)).days / 31)
            # 如果时间区间是今年以来，需满足数据点的个数大于今年以来足月份数中80%的交易日
        else:
            p1 = p
            # 如果时间区间是其他月份数，需满足数据点的个数大于月份数中80%的交易日
        ret = list()
        if len(fund_benchmark) > (p1 * 20 * 0.8 + 1):
            asset_return = fund_benchmark['fund_return']
            index_return = fund_benchmark['index_return']
            merged_asset_return = asset_return[1:]
            merged_index_return = index_return[1:]
            interval_return_ = calculate_interval_return(merged_asset_return)
            ex_interval_return_ = calculate_ex_return(merged_asset_return, merged_index_return)
            annual_return_ = calculate_annual_return(merged_asset_return, day_num)
            ex_annual_return_ = calculate_ex_annual_return(merged_asset_return, merged_index_return, day_num)
            kurtosis_ = calculate_kurtosis(asset_return)
            ex_kurtosis_ = calculate_ex_kurtosis(asset_return, index_return)
            skewness_ = calculate_skewness(asset_return)
            ex_skewness_ = calculate_ex_skewness(asset_return, index_return)
            positive_ratio_ = calculate_positive_ratio(asset_return)
            ex_positive_ratio_ = calculate_ex_positive_ratio(asset_return, index_return)
            volatility_ = calculate_annualized_volatility(asset_return, freq='daily')
            ex_volatility_ = calculate_ex_annualized_volatility(asset_return, index_return, freq='daily')
            maximum_drawdown_ = calculate_maximum_drawdown(merged_asset_return)
            maximum_return_ = calculate_maximum_return(merged_asset_return)
            var_ = calculate_historical_var(asset_return, cutoff=0.05)
            down_std_ = calculate_downside_volatility(asset_return, freq='daily')
            ex_down_std_ = calculate_ex_downside_volatility(asset_return, index_return, freq='daily')
            alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='daily')
            sharpe_ = calculate_sharpe_ratio(asset_return, freq='daily')
            sortino_ = calculate_sortino_ratio(asset_return, freq='daily')
            information_ratio_ = calculate_information_ratio(asset_return, index_return, freq='daily')
            return_to_drawdown_ = annual_return_/maximum_drawdown_
            treynor_ = calculate_treynor_ratio(asset_return, index_return, freq='daily')

            ret.append(day_11)
            ret.append(interval_return_)
            ret.append(ex_interval_return_)
            ret.append(annual_return_)
            ret.append(ex_annual_return_)
            ret.append(kurtosis_)
            ret.append(ex_kurtosis_)
            ret.append(skewness_)
            ret.append(ex_skewness_)
            ret.append(positive_ratio_)
            ret.append(ex_positive_ratio_)
            ret.append(volatility_)
            ret.append(ex_volatility_)
            ret.append(maximum_drawdown_)
            ret.append(maximum_return_)
            ret.append(var_)
            ret.append(down_std_)
            ret.append(ex_down_std_)
            ret.append(alpha_)
            ret.append(beta_)
            ret.append(sharpe_)
            ret.append(sortino_)
            ret.append(information_ratio_)
            ret.append(return_to_drawdown_)
            ret.append(treynor_)
            ret.append(p)
            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
                      'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
                      'positive_ratio', 'ex_positive_ratio', 'volatility', 'ex_volatility',
                      'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
                      'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'period']
    return result


def cal_return_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day, week_first_day):

    res = list()
    for p in periods:
        if p == 'thisyear':
            s_time = parser.parse(this_year_first_day)
        elif p == 'week':
            s_time = parser.parse(week_first_day)
        elif p == 'all':
            s_time = fund_ret['end_date'].min()
        else:
            s_time = lastday - relativedelta(months=p)
        # 基金最早的一个净值日期要小于时段的起始日期，而且基金最近14天内要公布过净值
        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()
        day_num = (e - s).days

        benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
                               & (b_mark['end_date'] <= lastday)]
        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')
        fund_benchmark = fund_benchmark.sort_values(by='end_date')
        if len(fund_benchmark) >= 1:
            day_11 = fund_benchmark.end_date.tolist()[-1]
        else:
            day_11 = np.nan
        if p in ['week', 1, 'all']:
            p1 = 0  # 如果时间区间是近1周或者近1月，只要有1个数据点就计算
        elif p == 'thisyear':
            p1 = int((dt.datetime.today() - parser.parse(this_year_first_day)).days / 31)
            # 如果时间区间是今年以来，需满足数据点的个数大于今年以来足月份数中80%的交易日
        else:
            p1 = p
            # 如果时间区间是其他月份数，需满足数据点的个数大于月份数中80%的交易日
        ret = list()
        if len(fund_benchmark) >= (p1 * 4 * 0.8 + 2):
            asset_return = fund_benchmark['fund_return']
            index_return = fund_benchmark['index_return']
            merged_asset_return = asset_return[1:]
            merged_index_return = index_return[1:]
            interval_return_ = calculate_interval_return(merged_asset_return)
            ex_interval_return_ = calculate_ex_return(merged_asset_return, merged_index_return)
            annual_return_ = calculate_annual_return(merged_asset_return, day_num)
            ex_annual_return_ = calculate_ex_annual_return(merged_asset_return, merged_index_return, day_num)
            maximum_drawdown_ = calculate_maximum_drawdown(merged_asset_return)
            maximum_return_ = calculate_maximum_return(merged_asset_return)

            ret.append(day_11)
            ret.append(interval_return_)
            ret.append(ex_interval_return_)
            ret.append(annual_return_)
            ret.append(ex_annual_return_)
            ret.append(maximum_drawdown_)
            ret.append(maximum_return_)
            ret.append(p)
            res.append(ret)
        else:
            ret.append(day_11)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(np.nan)
            ret.append(p)
            res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'interval_return', 'ex_interval_return',
                      'annual_return', 'ex_annual_return', 'maximum_drawdown', 'maximum_return', 'period']

    return result


def filter_extreme(series):
    r_outliers = series > 1000
    l_outliers = series < -1000
    series[r_outliers] = np.nan
    series[l_outliers] = np.nan

    return series


# 指标集合去极值
def no_extreme(df, col):
    tmp = df.copy()
    for i in col:
        tmp.loc[:, i] = filter_extreme(tmp.loc[:, i])
    return tmp


def find_first_day(day):
    return day[:4] + '-' + '01-01'


def find_week_first_day(day):
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return str(res)[:10]


def calculate_indicator_ranking(indicator, fund_all, fund_indicators):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
    col = ['secucode', 'end_date', 'period']
    col.append(indicator)
    tmp = fund_indicators[col]
    # tmp = tmp.dropna(subset=[i])
    tmp = fund_all[['secucode', 'fund_type']].merge(tmp, on='secucode')
    ret = list()
    for idx, group_ in tmp.groupby(['fund_type', 'period']):
        print(idx)
        temp = group_.copy()
        if indicator not in ['volatility', 'ex_volatility', 'maximum_drawdown', 'var',
                     'down_std', 'ex_down_std', 'tracking_error']:
            temp['rank'] = temp.loc[:, indicator].rank(method='min', ascending=False)
        else:
            temp['rank'] = temp.loc[:, indicator].rank(method='min', ascending=True)
        temp['count'] = len(temp.dropna())
        ret.append(temp)
    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    ret = list()
    for p in ranking_periods:
        p_tmp = result[result['period'] == p]
        # if p == 'week':
        #     p_tmp = result.query("period=='0p25'")
        # else:
        #     p_tmp = result.query("period==%s" % p)
        p_tmp = p_tmp.rename(
            columns={indicator: indicator + '_' + str(p), 'rank': 'rank_' + str(p), 'count': 'rank_all_num_' + str(p)})
        del p_tmp['period']
        ret.append(p_tmp)

    return ret


def calculate_fund_indicators(request_id, type):
    ### 定义变量
    # 指标
    indicators_list = ['interval_return', 'ex_interval_return',  'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var']

    # 获取基金池时间
    equity_benchmark = '399300'
    fi_benchmark = 'H11001'

    # 数据加载区间
    today = dt.datetime.today()
    # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
    sdate = '1990-01-01'
    edate = str(today)[:10]

    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 计算逻辑
    ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
    fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
    equity_b_mark = get_index_return(equity_index_price)
    equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
    fi_b_mark = get_index_return(fi_index_price)
    fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})

    ## 循环计算基金指标
    out = list()
    fund_secucodes = fund_all['secucode'].tolist()
    first_class_types = fund_all['first_class_type'].tolist()
    second_class_types = fund_all['second_class_type'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    for i in np.arange(len(fund_all)):
        logger.info(i)
        secucode = fund_secucodes[i]
        first_class_type = first_class_types[i]
        second_class_type = second_class_types[i]
        third_class_type = third_class_types[i]
        logger.info('%s is cal' % str(secucode))
        # fund_ret = get_fund_ret_by_fund(secucode)
        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            fund_ret = get_fund_return_by_period(secucode, sdate, edate)  # 获取基金在起始日期和截止日期之间的日收益率
        else:
            fund_ret = get_mfund_return_by_period(secucode, sdate, edate)
        if len(fund_ret) <= 1:
            continue
        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        # 剔除基金净值发布异常基金
        # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
        if (today - lastday).days >= 15:
            continue
        this_week_first_day = find_week_first_day(lastday)
        this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
        if first_class_type == '债券基金' and third_class_type in ('长期纯债基金', '中短期纯债基金', '短期纯债基金', np.nan):
            b_mark = fi_b_mark
        else:
            b_mark = equity_b_mark
        # if missing_rate < 0.15:
            ## 指标计算
        indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
                                   this_week_first_day, first_class_type)
        indicators['secucode'] = secucode
        tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period']]
        out.append(tmp)
        # else:
        #     ## 指标计算
        #     # 日频转月频的数据
        #     indicators = cal_return_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
        #                                        this_week_first_day)
        #     indicators['secucode'] = secucode
        #     tmp = indicators[['secucode', 'end_date', 'interval_return', 'ex_interval_return', 'annual_return',
        #                       'ex_annual_return', 'maximum_drawdown', 'maximum_return', 'period']]
        #     out.append(tmp)
    out = pd.concat(out)
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')
    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]
    fund_all = fund_all.rename(columns={'third_class_type': 'fund_type'})
    for i in indicators_list:
        print(i)
        ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
        for num in range(len(ret)):
            if num == 0:
                out = ret[num].copy()
            else:
                out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
                # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
        # out = out.rename(columns={'first_class_type': 'fund_type'})
        out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
        if i != 'interval_return':
            out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
        out_o = out.astype('object')
        DbHandleUtil.save('mf_' + i, out_o)
    return {'if_success': 'success'}


def calculate_fund_indicator_mean(request_id, type):
    indicator_list = ['interval_return', 'annual_return', 'ex_annual_return', 'maximum_drawdown',
                       'maximum_return', 'sharpe', 'volatility']
    # fund_types = ['股票型', '混合型', '债券型', '指数型', 'QDII', 'FOF', 'ETF联接']
    fund_types = get_third_class_type_category()
    fund_types = fund_types['fund_type'].tolist()
    dfs = list()
    nan_list = list()
    for indicator in indicator_list:
        dfs2 = list()
        logger.info(indicator)
        for fund_type in fund_types:
            logger.info(fund_type)
            df = get_fund_indicator_by_type(indicator, fund_type)
            if df.empty:
                nan_list.append(indicator)
                continue
            column_list = list(set(df.columns) - set(['end_date', 'fund_type']))
            end_date = df['end_date'].iloc[0]
            indicator_value = df.groupby('fund_type')[column_list].mean().reset_index()
            indicator_value = pd.melt(indicator_value, id_vars='fund_type',
                                      value_name=indicator, var_name='period')
            indicator_value['period'] = indicator_value['period'].apply(lambda x: x.split(indicator+'_')[1])
            indicator_value['end_date'] = end_date
            dfs2.append(indicator_value)
        try:
            dfs2 = pd.concat(dfs2, ignore_index=True, sort=False)
        except:
            continue
        dfs.append(dfs2)
    indicator_mean = reduce(lambda left, right: pd.merge(left, right,
                            on=['fund_type', 'period', 'end_date'], how='outer'), dfs)

    if len(nan_list) > 0:
        indicator_mean[nan_list] = pd.DataFrame([[np.nan] * len(nan_list)], index=indicator_mean.index)
    DbHandleUtil.save('mf_indicator_mean', indicator_mean, 'zhijunfund')

    return {'if_success': 'success'}


def calculate_fund_return_risk_rank(request_id, type):
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120]
    return_names = ['interval_return_{i}'.format(i=i) for i in periods]
    risk_names = ['volatility_{i}'.format(i=i) for i in periods]
    rank_queries = ['rank_{i} / rank_all_num_{i} as rank_class_{i}'.format(i=i) for i in periods]
    rank_class_names = ['rank_class_{i}'.format(i=i) for i in periods]
    return_rank = get_non_monetary_fund_return(return_names, rank_queries)
    risk_rank = get_non_monetary_fund_risk(risk_names, rank_queries)
    return_rank_new, risk_rank_new = [], []
    for i in range(len(periods)):
        return_rank_temp = return_rank[['secucode', 'end_date', return_names[i], rank_class_names[i]]]
        return_rank_temp = return_rank_temp.rename(columns={return_names[i]: 'interval_return',
                                                            rank_class_names[i]: 'return_rank_by_type'})
        return_rank_temp['period'] = periods[i]
        return_rank_temp = return_rank_temp[~return_rank_temp['interval_return'].isna()]
        return_rank_temp = return_rank_temp.sort_values('interval_return', ascending=False).reset_index(drop=True)
        return_rank_temp['return_rank_by_market'] = (np.array(range(len(return_rank_temp))) + 1) / len(return_rank_temp)
        return_rank_new.append(return_rank_temp)

        risk_rank_temp = risk_rank[['secucode', 'end_date', risk_names[i], rank_class_names[i]]]
        risk_rank_temp = risk_rank_temp.rename(columns={risk_names[i]: 'volatility',
                                                        rank_class_names[i]: 'risk_rank_by_type'})
        risk_rank_temp['period'] = periods[i]
        risk_rank_temp = risk_rank_temp[~risk_rank_temp['volatility'].isna()]
        risk_rank_temp = risk_rank_temp.sort_values('volatility').reset_index(drop=True)
        risk_rank_temp['risk_rank_by_market'] = (np.array(range(len(risk_rank_temp))) + 1) / len(risk_rank_temp)
        risk_rank_new.append(risk_rank_temp)
    rank_new = pd.concat(return_rank_new).merge(
        pd.concat(risk_rank_new), on=['secucode', 'end_date', 'period'], how='outer')
    DbHandleUtil.save('mf_return_risk_rank', rank_new, 'zhijunfund')
    return {'if_success': 'success'}


# def calculate_fund_indicators_hist(request_id, type):
#     ### 定义变量
#     # 指标
#     indicators_list = ['interval_return', 'ex_interval_return',  'annual_return', 'ex_annual_return', 'alpha', 'beta',
#                        'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
#                        'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
#                        'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
#                        'treynor', 'var']
#
#     # 获取基金池时间
#     equity_benchmark = '399300'
#     fi_benchmark = 'H11001'
#     dates = pd.date_range(start='2015-01-01', end='2021-05-20', freq='MS')
#     # dates = ['2018-01-01', '2018-04-01', '2018-07-01', '2018-10-01', '2019-01-01', '2019-04-01', '2019-07-01',
#     #          '2019-10-01', '2020-01-01', '2020-04-01', '2020-07-01', '2020-10-01', '2021-01-01', '2021-04-01']
#     # 数据加载区间
#     for date in dates:
#         today = pd.to_datetime(date)
#         logger.info(today)
#     # today = dt.datetime.today()
#     # sdate = str(today - relativedelta(months=122))[:10]  # 获取10年2个月前的日期作为起始日期
#         sdate = '1990-01-01'
#         edate = str(today)[:10]
#
#         periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
#
#         # 计算逻辑
#         ## 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
#         fund_all = fund_pool_rank_hist(str(today - relativedelta(days=2))[:10])
#
#         ## 获取指数行情（获取沪深300和中证全债指数的收益率）
#         equity_index_price = get_index_price_from_daily_quote(equity_benchmark, sdate, edate)
#         fi_index_price = get_index_price_from_daily_quote(fi_benchmark, sdate, edate)
#         equity_b_mark = get_index_return(equity_index_price)
#         equity_b_mark = equity_b_mark.rename(columns={'log_return': 'index_return'})
#         fi_b_mark = get_index_return(fi_index_price)
#         fi_b_mark = fi_b_mark.rename(columns={'log_return': 'index_return'})
#
#         ## 循环计算基金指标
#         out = list()
#         fund_secucodes = fund_all['secucode'].tolist()
#         first_class_types = fund_all['first_class_type'].tolist()
#         second_class_types = fund_all['second_class_type'].tolist()
#         for i in np.arange(len(fund_all)):
#             logger.info(i)
#             secucode = fund_secucodes[i]
#             first_class_type = first_class_types[i]
#             second_class_type = second_class_types[i]
#             logger.info('%s is cal' % str(secucode))
#             # fund_ret = get_fund_ret_by_fund(secucode)
#             if first_class_type not in ['货币市场基金', '短期理财债券基金']:
#                 fund_ret = get_fund_return_by_period(secucode, sdate, edate)  # 获取基金在起始日期和截止日期之间的日收益率
#             else:
#                 fund_ret = get_mfund_return_by_period(secucode, sdate, edate)
#             if len(fund_ret) <= 1:
#                 continue
#             lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
#             # 剔除基金净值发布异常基金
#             # missing_rate = calculate_fund_missing_rate(fund_ret, equity_b_mark)
#             if (today - lastday).days >= 15:
#                 continue
#             this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
#             this_week_first_day = find_week_first_day(lastday)
#             if first_class_type == '债券型' and second_class_type in ('纯债型', np.nan):
#                 b_mark = fi_b_mark
#             else:
#                 b_mark = equity_b_mark
#             # if missing_rate < 0.15:
#                 ## 指标计算
#             indicators = cal_all_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
#                                        this_week_first_day, first_class_type)
#             indicators['secucode'] = secucode
#             tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period']]
#             out.append(tmp)
#             # else:
#             #     ## 指标计算
#             #     # 日频转月频的数据
#             #     indicators = cal_return_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
#             #                                        this_week_first_day)
#             #     indicators['secucode'] = secucode
#             #     tmp = indicators[['secucode', 'end_date', 'interval_return', 'ex_interval_return', 'annual_return',
#             #                       'ex_annual_return', 'maximum_drawdown', 'maximum_return', 'period']]
#             #     out.append(tmp)
#         out = pd.concat(out)
#         out = out.drop_duplicates(subset=['secucode', 'period'])
#         fund_info = fund_all[['secucode']]
#         fund_indicators = fund_info.merge(out, on='secucode')
#         # 指标去极值
#         fund_indicators = no_extreme(fund_indicators, col=indicators_list)
#         fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]
#         fund_all = fund_all.rename(columns={'first_class_type': 'fund_type'})
#         for i in indicators_list:
#             print(i)
#             ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
#             for num in range(len(ret)):
#                 if num == 0:
#                     out = ret[num].copy()
#                 else:
#                     out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
#                     # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
#             # out = out.rename(columns={'first_class_type': 'fund_type'})
#             out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
#             if i != 'interval_return':
#                 out = out[~out['fund_type'].isin(['货币市场基金', '短期理财债券基金'])]
#             out_o = out.astype('object')
#             DbHandleUtil.save('mf_' + i, out_o)
#     return {'if_success': 'success'}


# def calculate_passive_fund_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
#                                    week_first_day):
#     res = list()
#     for p in periods:
#         if p == 'thisyear':
#             s_time = parser.parse(this_year_first_day)
#         elif p == 'week':
#             s_time = parser.parse(week_first_day)
#         elif p == 'all':
#             s_time = fund_ret['end_date'].min()
#         else:
#             s_time = lastday - relativedelta(months=p)
#
#         tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= lastday)]
#         benchmark_net = b_mark[(b_mark['end_date'] >= s_time)
#                                & (b_mark['end_date'] <= lastday)]
#         fund = tmp_net[['end_date', 'fund_return']]
#         benchmark = benchmark_net[['end_date', 'index_return']]
#         if benchmark.empty:
#             continue
#         fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')
#         fund_benchmark = fund_benchmark.sort_values(by='end_date')
#         if len(fund_benchmark) >= 1:
#             day_11 = fund_benchmark.end_date.tolist()[-1]
#         else:
#             day_11 = np.nan
#         if p in ['week', 1, 'all']:
#             p1 = 0  # 如果时间区间是近1周或者近1月，只要有1个数据点就计算
#         elif p == 'thisyear':
#             p1 = int((lastday - parser.parse(this_year_first_day)).days / 31)
#             # 如果时间区间是今年以来，需满足数据点的个数大于今年以来足月份数中80%的交易日
#         else:
#             p1 = p
#             # 如果时间区间是其他月份数，需满足数据点的个数大于月份数中80%的交易日
#         ret = list()
#         if len(fund_benchmark) >= (p1 * 4 * 0.8 + 2):
#             asset_return = fund_benchmark['fund_return']
#             index_return = fund_benchmark['index_return']
#             merged_asset_return = asset_return[1:]
#             merged_index_return = index_return[1:]
#             ex_interval_return_ = calculate_ex_return(merged_asset_return, merged_index_return)
#             tracking_error_ = calculate_tracking_error(asset_return, index_return, freq='daily')
#             ret.append(day_11)
#             ret.append(ex_interval_return_)
#             ret.append(tracking_error_)
#             ret.append(p)
#             res.append(ret)
#         else:
#             ret.append(day_11)
#             ret.append(np.nan)
#             ret.append(np.nan)
#             ret.append(p)
#             res.append(ret)
#
#     result = pd.DataFrame(res)
#     if result.empty:
#         result = pd.DataFrame(columns=['end_date', 'ex_benchmark', 'tracking_error', 'period'])
#     else:
#         result.columns = ['end_date', 'ex_benchmark', 'tracking_error', 'period']
#     return result

#计算指数基金超额收益 每天
# def calculate_index_fund_indicators_by_date(date):
#     indicators_list = ['ex_benchmark', 'tracking_error']
#     sdate = '1990-01-01'
#     edate = date.strftime('%Y-%m-%d')
#     periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']
#     column_list = []
#     for period in periods:
#         column_list.append('inerval_return_' + str(period))
#     hist_converts = get_all_hist_convert()
#     fund_all = fund_pool_rank(str(date - relativedelta(days=2))[:10])
#     fund_all = fund_all.query("second_class_code in (12, 13)")
#     secucodes = fund_all['secucode'].tolist()
#     innercodes = fund_all['innercode'].tolist()
#     fund_all = fund_all[['secucode', 'innercode', 'second_class_type']]
#     fund_all = fund_all.rename(columns={'second_class_type': 'fund_type'})
#     out = list()
#     for i in np.arange(len(fund_all)):
#         logger.info(i)
#         secucode = secucodes[i]
#         innercode = innercodes[i]
#         logger.info('%s is cal' % str(secucode))
#         fund_ret = get_fund_return_by_period(secucode, sdate, edate)
#         # fund_ret = get_fund_ret_by_fund(secucode)
#         if len(fund_ret) <= 1:
#             continue
#         lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
#         if (date - lastday).days >= 15:
#             continue
#         week_first_day = find_week_first_day(lastday)
#         this_year_first_day = find_first_day(lastday.strftime('%Y-%m-%d'))
#         hist_innercodes = get_hist_innercodes(hist_converts, innercode)
#         b_mark = get_benchmark_return(hist_innercodes, lastday)
#         b_mark['index_return'].fillna(value=np.nan, inplace=True)
#         b_mark['index_return'] = np.log(b_mark['index_return'] + 1)
#         indicators = calculate_passive_fund_indicators(lastday, fund_ret, periods, b_mark, this_year_first_day,
#                                                        week_first_day)
#         indicators['secucode'] = secucode
#         tmp = indicators[['secucode', 'end_date'] + indicators_list + ['period']]
#         if tmp['ex_benchmark'].isnull().sum() == len(tmp):
#             continue
#         out.append(tmp)
#     out = pd.concat(out)
#     out = out.drop_duplicates(subset=['secucode', 'period'])
#     fund_info = fund_all[['secucode']]
#     fund_indicators = fund_info.merge(out, on='secucode')
#     # 指标去极值
#     fund_indicators = no_extreme(fund_indicators, col=indicators_list)
#     fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]
#
#     for i in indicators_list:
#         print(i)
#         ret = calculate_indicator_ranking(i, fund_all, fund_indicators)  # 计算指标排名
#         for num in range(len(ret)):
#             if num == 0:
#                 out = ret[num].copy()
#             else:
#                 out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')
#                 # 第4列：xxxx_n；第5列：rank_n；第6列：rank_all_num_n
#         # out = out.rename(columns={'second_class_type': 'fund_type'})
#         out = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
#
#         out_o = out.astype('object')
#         DbHandleUtil.save('mf_' + i, out_o)
#
#     return out_o
#
#
# def calculate_index_fund_indicators(request_id, type):
#     # 数据加载区间
#     date = dt.datetime.today()
#     df = calculate_index_fund_indicators_by_date(date)
#
#     return df
#
#
# def calculate_index_fund_indicators_hist(request_id, type):
#     ### 定义变量
#     # 指标
#     dates = pd.date_range(start='2019-07-01', end='2021-08-20', freq='MS')
#     # 数据加载区间
#     for date in dates:
#         logger.info(date)
#         df = calculate_index_fund_indicators_by_date(date)
#     return {'if_success': 'success'}
#
#
# #运营费用
# def get_operating_fee(ret, data_original, df, code_list2, code_list1):
#     for i in ret:
#         A = data_original[data_original['InnerCode'] == i]
#         management_fee = A[A['ChargeRateTyDes'] == '管理费']
#         custodian_fee = A[A['ChargeRateTyDes'] == '托管费']
#         if not management_fee.empty and not custodian_fee.empty:
#             B = A.loc[A['ChargeRateTyDes'] == '管理费', 'MaxChargeRate'].iloc[0] + \
#                 A.loc[A['ChargeRateTyDes'] == '托管费', 'MaxChargeRate'].iloc[0]
#             df = df.append({'innercode': i, '管理托管营销指数费': B}, ignore_index=True)
#     for i in code_list2:
#         temp = data_original[data_original['InnerCode'] == i]
#         if not temp[temp['ChargeRateTyDes'] == '指数许可费'].empty:
#             A2 = temp[temp['ChargeRateTyDes'] == '指数许可费']['MaxChargeRate'].iloc[0]
#             B2 = df.loc[df['innercode'] == i, '管理托管营销指数费'].iloc[0] + A2
#             df.loc[df['innercode'] == i, '管理托管营销指数费'] = B2
#     for i in code_list1:
#         temp = data_original[data_original['InnerCode'] == i]
#         if not temp[temp['ChargeRateTyDes'] == '营销费'].empty:
#             A1 = temp[temp['ChargeRateTyDes'] == '营销费']['MaxChargeRate'].iloc[0]
#             B1 = df.loc[df['innercode'] == i, '管理托管营销指数费'].iloc[0] + A1
#             df.loc[df['innercode'] == i, '管理托管营销指数费'] = B1
#     return df
#
#
# #申购费
# def get_purchase_fee(ret, data_original, df):
#     for i in ret:
#         temp = data_original[data_original['InnerCode'] == i].reset_index()
#         if not temp.loc[temp['ChargeRateTyDes'] == '日常申购费前端', 'DivIntervalDes'].empty:
#             temp1 = temp[temp['ChargeRateTyDes'] == '日常申购费前端'].reset_index()
#             if not temp1[temp1['EnDivStand1'] == 50].empty:
#                 A = (temp1[temp1['EnDivStand1'] == 50]['MaxChargeRate'].iloc[0] + temp1.loc[1, 'MaxChargeRate']) / 2
#                 df.loc[df['innercode'] == i, '申购费'] = A
#             else:
#                 A = temp1.loc[0, 'MaxChargeRate']
#                 df.loc[df['innercode'] == i, '申购费'] = A
#         elif not temp.loc[temp['ChargeRateTyDes'] == '日常申购费场外前端', 'DivIntervalDes'].empty:
#             temp1 = temp[temp['ChargeRateTyDes'] == '日常申购费场外前端'].reset_index()
#             if not temp1[temp1['EnDivStand1'] == 50].empty:
#                 A = (temp1[temp1['EnDivStand1'] == 50]['MaxChargeRate'].iloc[0] + temp1.loc[1, 'MaxChargeRate']) / 2
#                 df.loc[df['innercode'] == i, '申购费'] = A
#             else:
#                 A = temp1.loc[0, 'MaxChargeRate']
#                 df.loc[df['innercode'] == i, '申购费'] = A
#     df.loc[df['申购费'] > 5, '申购费'] = stats.mode(df['申购费'])[0][0]
#     return df
#
#
# #赎回费
# def get_redemption_fee(ret, data_original, df):
#     for i in ret:
#         temp = data_original[data_original['InnerCode'] == i].reset_index()
#         if not temp.loc[temp['ChargeRateTyDes'] == '日常赎回费', 'DivIntervalDes'].empty:
#             temp1 = temp[temp['ChargeRateTyDes'] == '日常赎回费']
#             temp1 = temp1[temp1['EnDivStand1'] <= 1095]
#             temp1['fee'] = (temp1['EnDivStand1'] - temp1['StDivStand1']) * temp1['MaxChargeRate'] / 1095
#             A = temp1['fee'].sum()
#             df.loc[df['innercode'] == i, '赎回费'] = A
#         if not temp.loc[temp['ChargeRateTyDes'] == '日常赎回费场外', 'DivIntervalDes'].empty:
#             temp1 = temp[temp['ChargeRateTyDes'] == '日常赎回费场外']
#             temp1 = temp1[temp1['EnDivStand1'] <= 1095]
#             temp1['fee'] = (temp1['EnDivStand1'] - temp1['StDivStand1']) * temp1['MaxChargeRate'] / 1095
#             A = temp1['fee'].sum()
#             df.loc[df['innercode'] == i, '赎回费'] = A
#     return df
#
#
# def get_fund_cost_by_date(day):
#     today = pd.to_datetime('today')
#     fund_all = fund_pool_rank(str(day - relativedelta(days=2))[:10])
#     fund_all = fund_all.query("second_class_code in (12, 13)")
#     target_list = fund_all['innercode'].tolist()
#     data_original = get_charge_data(target_list)
#     data = data_original.copy()
#     data['CancelDate'] = data['CancelDate'].fillna(today)
#
#     data1 = get_operate_type(target_list)
#     data1_list = data1['innercode'].unique().tolist()
#     ret = sorted(np.setdiff1d(target_list, data1_list))
#     data_original = get_charge_data(ret)
#     data_original['CancelDate'] = data_original['CancelDate'].fillna(day)
#     data_original['StDivStand1'] = data_original['StDivStand1'].fillna(0)
#     data_original['EnDivStand1'] = data_original['EnDivStand1'].fillna(1095)
#     data_original = data_original[data_original['ExcuteDate'] <= day]
#     data_original = data_original[data_original['CancelDate'] >= day]
#
#     data_ME = data_original[data_original['ChargeRateTyDes'] == '营销费']
#     code_list1 = data_ME['InnerCode'].tolist()
#     data_index = data_original[data_original['ChargeRateTyDes'] == '指数许可费']
#     code_list2 = data_index['InnerCode'].tolist()
#
#     df = pd.DataFrame(columns=['innercode', '管理托管营销指数费', '申购费', '赎回费'])
#     #运营费用
#     df = get_operating_fee(ret, data_original, df, code_list2, code_list1)
#     #申购费
#     df = get_purchase_fee(ret, data_original, df)
#     # 赎回费
#     df = get_redemption_fee(ret, data_original, df)
#
#     df.loc[df['赎回费'] > 5, '赎回费'] = stats.mode(df['赎回费'])[0][0]
#     df['赎回费'] = df['赎回费'].fillna(stats.mode(df['赎回费'])[0][0])
#     df['fee_36'] = df['管理托管营销指数费'] * 3 + df['申购费'] + df['赎回费']
#     df['fee_60'] = df['管理托管营销指数费'] * 5 + df['申购费'] + df['赎回费']
#     df = df.dropna()
#     df = df.merge(fund_all[['secucode', 'innercode', 'second_class_type']], on='innercode', how='left')
#     df['rank_36'] = df.groupby('second_class_type')['fee_36'].rank(method='first', ascending=True)
#     num_36 = df.groupby('second_class_type')['secucode'].apply(lambda x: len(x)).reset_index()
#     num_36 = num_36.rename(columns={'secucode': 'rank_all_num_36'})
#     df = pd.merge(df, num_36, on='second_class_type', how='left')
#     # df['rank_all_num_36'] = df.groupby('second_class_type')['fee_36'].apply(lambda x: len(x))
#     df['rank_60'] = df.groupby('second_class_type')['fee_60'].rank(method='first', ascending=True)
#     num_60 = df.groupby('second_class_type')['secucode'].apply(lambda x: len(x)).reset_index()
#     num_60 = num_60.rename(columns={'secucode': 'rank_all_num_60'})
#     df = pd.merge(df, num_60, on='second_class_type', how='left')
#     df = df.rename(columns={'second_class_type': 'fund_type'})
#     df['end_date'] = day
#     df = df[['secucode', 'end_date', 'fee_36', 'fee_60', 'rank_36', 'rank_all_num_36',
#              'rank_60', 'rank_all_num_60', 'fund_type']]
#     # df['rank_all_num_60'] = df.groupby('second_class_type')['fee_60'].apply(lambda x: len(x))
#     # df = df.groupby('second_class_type').apply(lambda x: normalize_fee(x, 'fee_36', 'cost_norm_3'))
#     # df = df.groupby('second_class_type').apply(lambda x: normalize_fee(x, 'fee_60', 'cost_norm_5'))
#     # df['cost_norm_3'] = (df['cost_3'] - df['cost_3'].min()) / (df['cost_3'].max() - df['cost_3'].min())
#     # df['cost_norm_5'] = (df['cost_5'] - df['cost_5'].min()) / (df['cost_5'].max() - df['cost_5'].min())
#     return df
#
#
# # def normalize_fee(df, column, new_column):
# #     df[new_column] = (df[column] - df[column].min())/(df[column].max() - df[column].min())
# #     return df
#
#
# def sync_index_fund_fees(request_id, type):
#     fee_dates = get_fee_dates()
#     date_list = pd.date_range(start='2016-01-31', end='2021-08-20', freq='M')
#     if not fee_dates.empty:
#         fee_dates = fee_dates['end_date'].tolist()
#         dates_to_update = np.setdiff1d(date_list, fee_dates)
#     else:
#         dates_to_update = date_list
#
#     for i in dates_to_update:
#         i = pd.to_datetime(i)
#         logger.info(i)
#         data = get_fund_cost_by_date(i)
#         DbHandleUtil.save('mf_fee', data, 'zhijunfund')
#     return {'if_success': 'success'}


if __name__ == '__main__':
    # save_data()
    print("V")
