import traceback

import pandas as pd
from dateutil.relativedelta import relativedelta
from app.model.indicator_calculator_new import *
from app.repository.MF_BenchmarkGrowthRate import get_benchmark_daily_return
from app.repository.index_daily_quote import get_index_price_from_daily_quote, get_index_baseDate
from app.model.basic_func import *
from app.model.fund_return_risk import get_risk_earnings, get_risk_earnings_new
from datetime import datetime, timedelta
import math

def cal_all_indicators_custom(fund_ret,b_mark,risk_rate, start_date,end_date,freq='daily',if_detail=False):

    if fund_ret is None or len(fund_ret) == 0:
        return None

    tmp_net = fund_ret[(fund_ret['end_date'] >= start_date) & (fund_ret['end_date'] <= end_date)]
    s = tmp_net['end_date'].min()
    e = tmp_net['end_date'].max()



    day_num = (e - s).days + 1

    if b_mark is not None and len(b_mark) > 0:
        benchmark_net = b_mark[(b_mark['end_date'] >= start_date)
                               & (b_mark['end_date'] <= end_date)]

        fund = tmp_net[['end_date', 'fund_return']]
        benchmark = benchmark_net[['end_date', 'index_return']]
        # fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='inner')
        # 20260227 解决组合分析-业绩分析中，区间收益率与收益风险指标中区间收益率不一致的问题
        fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='outer')
        fund_benchmark = fund_benchmark.fillna(0)
    else:
        fund_benchmark = tmp_net[['end_date', 'fund_return']]

    #benchmark_net = b_mark[(b_mark['end_date'] >= start_date) & (b_mark['end_date'] <= end_date)]
    #fund = tmp_net[['end_date', 'fund_return']]
    #benchmark = benchmark_net[['end_date', 'index_return']]
    #fund_benchmark = pd.merge(fund, benchmark, on='end_date', how='left')

    # 关联无风险收益率
    #risk_rate = risk_rate[(risk_rate['end_date'] >= start_date) & (risk_rate['end_date'] <= end_date)]
    if freq == 'weekly' or freq == '周':
        interest_str = 'rate_weekly'
    elif freq == 'monthly' or freq == '月':
        interest_str = 'rate_monthly'
    else:
        interest_str = 'rate_daily'

    risk_rate = risk_rate[['end_date', interest_str]]
    risk_rate = risk_rate.sort_values(by='end_date')
    fund_benchmark = fund_benchmark.sort_values(by='end_date')
    fund_benchmark = pd.merge_asof(fund_benchmark, risk_rate, on='end_date')

    #fund_benchmark = fund_benchmark.fillna(0)
    fund_benchmark = fund_benchmark.dropna()
    fund_benchmark = fund_benchmark.sort_values(by='end_date')

    if len(fund_benchmark) >= 1:
        day_11 = fund_benchmark.end_date.tolist()[-1]
    else:
        day_11 = np.nan

    ret = list()
    try:

        asset_return_log = fund_benchmark['fund_return']
        asset_return = np.exp(fund_benchmark['fund_return']) - 1

        asset_return_log_orig = tmp_net['fund_return']
        asset_return_orig = np.exp(tmp_net['fund_return']) - 1

        interest_return = fund_benchmark[interest_str]

        # 针对指数场景，用期末期初方法
        if if_detail:
            try:
                before_s = fund_ret[fund_ret['end_date'] < start_date]['end_date'].max()
                if not pd.isnull(before_s):
                    before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
                else:
                    before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

                end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
                interval_return = end_nv / before_nv - 1
            except Exception as e:
                logger.info("计算指标发现异常：" + str(e))
                interval_return = calculate_interval_return(asset_return_log_orig)

        # 针对指数场景，用期末期初方法
        elif 'close' in fund_ret.columns:
            try:
                before_s = fund_ret[fund_ret['end_date'] < start_date]['end_date'].max()
                if not pd.isnull(before_s):
                    before_nv = fund_ret[fund_ret['end_date'] == before_s]['close'].iloc[0]
                else:
                    before_nv = tmp_net[tmp_net['end_date'] == s]['close'].iloc[0]

                end_nv = tmp_net[tmp_net['end_date'] == e]['close'].iloc[0]
                interval_return = end_nv / before_nv - 1
            except Exception as e:
                logger.info("计算指标发现异常：" + str(e))
                interval_return = calculate_interval_return(asset_return_log_orig)
        else:
            interval_return = calculate_interval_return(asset_return_log)

        #if if_detail or 'close' in fund_ret.columns:
        #    interval_return = end_nv / before_nv - 1
        #else:
        #    interval_return = calculate_interval_return(asset_return_log)

        # annual_return = calculate_annual_return(asset_return_log, day_num)
        annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1
        # index_annual_return_ = calculate_annual_return(index_return_log, day_num)

        volatility = calculate_annualized_volatility(asset_return, freq=freq)
        non_volatility = calculate_volatility(asset_return)
        sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq=freq)
        non_sharpe = calculate_shape_single(asset_return, interest_return)
        # index_volatility = calculate_annualized_volatility(index_return, freq='daily')
        # ex_volatility = calculate_ex_annualized_volatility(asset_return, index_return, freq='daily')

        down_std = calculate_annualized_downside_volatility_single(asset_return, interest_return, freq=freq)
        non_down_std = calculate_downside_volatility_single(asset_return, interest_return)
        # ex_down_std = calculate_ex_downside_volatility(asset_return, index_return, freq='daily',interests=interest)

        maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), asset_return_log])) * (-1)

        # maximum_return = calculate_maximum_return(asset_return_log)
        maximum_drawdown_recovery_days_number = calculate_maximum_drawdown_recovery_days_number(
            fund_benchmark[['end_date', 'fund_return']])
        maximum_drawdown_recovery_weeks_number = calculate_maximum_drawdown_recovery_weeks_number(
            fund_benchmark[['end_date', 'fund_return']])
        maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
            fund_benchmark[['end_date', 'fund_return']])

        sortino = calculate_annualized_sortino_single(asset_return, interest_return, freq=freq)
        non_sortino = calculate_sortino_single(asset_return, interest_return)

        calmar = calculate_annualized_calmar(asset_return_log, day_num)
        non_calmar = calculate_calmar(asset_return_log)

        positive_ratio, positive_level = calculate_positive_ratio(asset_return)

        new_high_num, new_high_probability = calculate_new_high_num(asset_return_log)

        # var_ = calculate_historical_var(asset_return, cutoff=0.05)

        # return_to_drawdown_ = annual_return_ / maximum_drawdown_ if maximum_drawdown_ != 0 else np.nan

        # kurtosis_ = calculate_kurtosis(asset_return)
        # ex_kurtosis_ = calculate_ex_kurtosis(asset_return, index_return)

        # skewness_ = calculate_skewness(asset_return)
        # ex_skewness_ = calculate_ex_skewness(asset_return, index_return)

        if b_mark is not None and len(b_mark) > 0:

            index_return_log = fund_benchmark['index_return']
            index_return = np.exp(fund_benchmark['index_return']) - 1

            # 原始收益率序列，用于计算基准收益率和超额收益率
            index_return_log_orig = benchmark['index_return']
            index_return_orig = np.exp(benchmark['index_return']) - 1

            if 'close' in b_mark.columns:
                try:
                    before_s = b_mark[b_mark['end_date'] < start_date]['end_date'].max()
                    if not pd.isnull(before_s):
                        before_nv = b_mark[b_mark['end_date'] == before_s]['close'].iloc[0]
                    else:
                        before_nv = b_mark[b_mark['end_date'] == s]['close'].iloc[0]


                    end_nv = b_mark[b_mark['end_date'] == e]['close'].iloc[0]
                    interval_index_return = end_nv / before_nv - 1
                except Exception as e:
                    # 基准收益率
                    interval_index_return = calculate_interval_return(index_return_log_orig)
            else:
                interval_index_return = calculate_interval_return(index_return_log_orig)
            index_annual_return = (1 + interval_index_return) ** (1 / (day_num / 365)) - 1

            #ex_interval_return = calculate_ex_return(asset_return_log, index_return_log)
            #ex_annual_return = calculate_ex_annual_return(asset_return_log, index_return_log, day_num)

            ex_interval_return = interval_return - interval_index_return
            ex_annual_return = annual_return - index_annual_return

            jensens = calculate_annualized_jensens_alpha_single(asset_return, index_return, interest_return,
                                                                freq=freq)
            non_jensens = calculate_jensens_alpha_single(asset_return, index_return, interest_return)
            # jensens = calculate_jensens_alpha(asset_return, index_return, freq='daily', interests=interest)

            alpha, beta = calculate_alpha_and_beta_single(asset_return, index_return, interest_return, freq=freq)
            # alpha_, beta_ = calculate_alpha_and_beta(asset_return, index_return, freq='daily', interests=interest)

            # treynor = calculate_treynor(asset_return, beta_, freq='daily', interests=interest)

            treynor = calculate_annualized_treynor_single(asset_return, index_return, interest_return, freq=freq)
            non_treynor = calculate_treynor_single(asset_return, index_return, interest_return)

            tracking_error = calculate_annualized_tracking_error(asset_return, index_return, freq=freq)
            non_tracking_error = calculate_tracking_error(asset_return, index_return)

            # information_ratio = (annual_return_ - index_annual_return_) / tracking_error
            # information_ratio = calculate_information_ratio(asset_return, index_return, freq='daily')
            information_ratio = calculate_annualized_information_ratio(asset_return, index_return, freq=freq)
            non_information_ratio = calculate_information_ratio(asset_return, index_return)

            # m2 = interest + (annual_return_ - interest) * index_volatility_ / volatility_
            m2 = calculate_m2(asset_return, index_return, interest_return,day_num, freq=freq)

            capture_rate_upside = get_capture_rate(fund_benchmark, upside=True)
            capture_rate_downside = get_capture_rate(fund_benchmark, upside=False)


            ex_positive_ratio, ex_positive_level = calculate_ex_positive_ratio(asset_return, index_return)
        else:
            ex_interval_return = np.nan
            ex_annual_return = np.nan
            jensens = np.nan
            non_jensens = np.nan
            alpha = np.nan
            beta = np.nan
            treynor = np.nan
            non_treynor = np.nan
            tracking_error = np.nan
            non_tracking_error = np.nan
            information_ratio = np.nan
            non_information_ratio = np.nan
            m2 = np.nan
            capture_rate_upside = np.nan
            capture_rate_downside = np.nan
            ex_positive_ratio = np.nan
            ex_positive_level = np.nan

        ret.append(day_11)

        ret.append(interval_return)
        ret.append(annual_return)
        ret.append(ex_interval_return)
        ret.append(ex_annual_return)
        ret.append(volatility)
        ret.append(non_volatility)
        ret.append(sharpe)
        ret.append(non_sharpe)
        ret.append(down_std)
        ret.append(non_down_std)
        ret.append(maximum_drawdown)
        ret.append(maximum_drawdown_recovery_days_number)
        ret.append(maximum_drawdown_recovery_weeks_number)
        ret.append(maximum_drawdown_recovery_months_number)
        ret.append(sortino)
        ret.append(non_sortino)
        ret.append(jensens)
        ret.append(non_jensens)
        ret.append(beta)
        ret.append(treynor)
        ret.append(non_treynor)
        ret.append(calmar)
        ret.append(non_calmar)
        ret.append(tracking_error)
        ret.append(non_tracking_error)
        ret.append(information_ratio)
        ret.append(non_information_ratio)
        ret.append(m2)
        ret.append(capture_rate_upside)
        ret.append(capture_rate_downside)
        ret.append(positive_ratio)
        ret.append(positive_level)
        ret.append(ex_positive_ratio)
        ret.append(ex_positive_level)
        ret.append(new_high_num)
        ret.append(new_high_probability)


        ret.append(start_date)


    except  Exception as e:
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

        ret.append(start_date)




    # result.columns = ['end_date', 'interval_return', 'ex_interval_return', 'annual_return',
    #                   'ex_annual_return', 'kurtosis', 'ex_kurtosis', 'skewness', 'ex_skewness',
    #                   'positive_ratio', 'ex_positive_ratio', 'volatility', 'non_volatility', 'ex_volatility',
    #                   'maximum_drawdown', 'maximum_return', 'var', 'down_std', 'ex_down_std', 'alpha', 'beta',
    #                   'sharpe', 'sortino', 'information_ratio', 'return_to_drawdown', 'treynor', 'm2', 'period',
    #                   'period_start', 'new_high_probability', 'jensens']
    ret_judge = list(map(lambda x: x if not math.isinf(x) else np.nan, ret[1:-1]))
    ret = [ret[0]] + ret_judge + [ret[-1]]
    return ret


def get_index_price_custom(index_code, start_date, end_date):
    query = """
    SELECT end_date, nv as close
    FROM SHZQ_CustomIndex_NV
    WHERE index_id = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period
def get_fund_innercode(secucode):
    query = """
    SELECT InnerCode ,SecuCode 
    FROM fund_information 
    WHERE SecuCode =  '{secucode}'
    """.format(secucode=secucode)
    code = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    innercode = code.iloc[0]['InnerCode']
    return innercode


def get_client_indicators_custom(request_id, type, custom_code, benchmark_code, start_date, end_date, index_type="自定义指数", other_code_list=None,cum_income=None,interest_code='deposit_1Y'):
    #所有指数放在里面
    if other_code_list is None:
        other_code_list = []
    fund_ret_all = dict()
    start_date_xz = (pd.to_datetime(start_date) - timedelta(days=90)).strftime("%Y-%m-%d")

    if index_type == "自定义指数":
        custom_index_price = get_index_price_custom(custom_code, start_date_xz, end_date)
        fund_ret = get_index_return(custom_index_price)
        fund_ret = fund_ret.rename(columns={'log_return': 'fund_return'})
        fund_ret['end_date'] = fund_ret['end_date'].apply(lambda x: pd.to_datetime(x))

        fund_ret_all[custom_code] = fund_ret

    elif index_type == "自定义组合":
        if len(cum_income) >= 2:
            client_daily_return = cum_income[['EndDate', 'sum_last_return']]
            client_daily_return = client_daily_return.rename(columns={'EndDate': 'end_date','sum_last_return': 'fund_return'})
            client_daily_return['fund_return'] = client_daily_return['fund_return'].apply(lambda x: np.log(x+1))
            client_daily_return['end_date'] = client_daily_return['end_date'].apply(lambda x: pd.to_datetime(x))

            fund_ret_all[custom_code] = client_daily_return
    elif index_type == "指数":
        benchmark_index_price = get_index_price_from_daily_quote(custom_code, start_date_xz, end_date)
        b_mark = get_index_return(benchmark_index_price)
        b_mark = b_mark.rename(columns={'log_return': 'fund_return'})
        b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))

        fund_ret_all[custom_code] = b_mark

        #如果开始日期是基日，则特殊处理
        start_date_base = get_index_baseDate(custom_code)
        print(start_date_base)
        if pd.to_datetime(start_date) == pd.to_datetime(start_date_base):
            start_date = (pd.to_datetime(start_date_base) + relativedelta(days=1)).strftime('%Y-%m-%d')
    elif index_type == "业绩比较基准":
        #根据secucode查询innercode
        innercode = get_fund_innercode(custom_code)
        b_mark = get_benchmark_daily_return(innercode, start_date_xz, end_date)
        b_mark = b_mark.rename(columns={'index_return': 'fund_return'})
        b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))

        fund_ret_all[custom_code] = b_mark

    ## 获取指数行情（获取沪深300和中证全债指数的收益率）
    if benchmark_code is not None and len(benchmark_code) > 0:
        benchmark_index_price = get_index_price_from_daily_quote(benchmark_code, start_date_xz, end_date)
        b_mark = get_index_return(benchmark_index_price)
        b_mark = b_mark.rename(columns={'log_return': 'index_return'})
        b_mark['end_date'] = b_mark['end_date'].apply(lambda x: pd.to_datetime(x))

        b_mark_fund = b_mark.rename(columns={'index_return': 'fund_return'})
        fund_ret_all[benchmark_code] = b_mark_fund
    else:
        b_mark = None

    if len(other_code_list) > 0:
        for code in other_code_list:
            index_price = get_index_price_from_daily_quote(code, start_date_xz, end_date)
            other = get_index_return(index_price)
            other = other.rename(columns={'log_return': 'fund_return'})
            other['end_date'] = other['end_date'].apply(lambda x: pd.to_datetime(x))
            fund_ret_all[code] = other

    ##20240920新增无风险收益计算
    interest_dict = {'deposit_1Y': '一年期定存', 'gb_10Y': '10年期国债利率', 'gb_1Y': '1年期国债利率',
                     'GC007': '上交所七天回购利率', 'FR007': '银行间七天回购利率'}
    risk_rate = get_risk_earnings_new(interest_dict[interest_code], start_date_xz, end_date)
    #risk_rate = get_risk_earnings_new('一年期定存', start_date_xz, end_date)


    res = list()
    ## 指标计算
    try:
        for custom_code,fund_ret in fund_ret_all.items():
            if fund_ret.empty:
                continue
            indicators = cal_all_indicators_custom(fund_ret, b_mark, risk_rate, start_date, end_date)
            indicators.append(custom_code)
            res.append(indicators)

        result = pd.DataFrame(res)
        if result.empty:
            return pd.DataFrame()

        result.columns = ['end_date',
                          'interval_return', 'annual_return', 'ex_interval_return', 'ex_annual_return', 'volatility',
                          'non_volatility',
                          'sharpe',
                          'non_sharpe', 'down_std', 'non_down_std', 'maximum_drawdown',
                          'maximum_drawdown_recovery_days_number', 'maximum_drawdown_recovery_weeks_number',
                          'maximum_drawdown_recovery_months_number',
                          'sortino', 'non_sortino', 'jensens', 'non_jensens', 'beta', 'treynor', 'non_treynor',
                          'calmar',
                          'non_calmar',
                          'tracking_error', 'non_tracking_error', 'information_ratio', 'non_information_ratio', 'm2',
                          'capture_rate_upside', 'capture_rate_downside', 'positive_ratio', 'positive_level',
                          'ex_positive_ratio',
                          'ex_positive_level', 'new_high_num', 'new_high_probability',
                          'period_start', 'code']

        # out.append(tmp)
    except Exception as e:
        print(e)
        logger.error(traceback.format_exc())
        return pd.DataFrame()


    # out = pd.concat([df for df in temp])
    #
    # # out = pd.concat(out)
    # out = out.drop_duplicates(subset=['secucode', 'period'])
    # fund_info = fund_all[['secucode']]
    # fund_indicators = fund_info.merge(out, on='secucode')
    # # 指标去极值
    # fund_indicators = no_extreme(fund_indicators, col=indicators_list)
    # # fund_indicators['end_date'] = fund_indicators['end_date'].mode()[0]
    #
    # fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    # fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']
    # for i in ["interval_return", "volatility"]:


    return result

if __name__ == '__main__':
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)
    request_id = ""
    type = ""
    custom_code = '519947' #'080001'#'000300' #'930632' # '000300' # '930632' #'CI900000581'
    benchmark_code = ''#'H00985'#'000300'
    other_code = []
    start_date = '2022-08-15'  #'2004-12-31'# '2011-12-31'
    end_date = '2025-08-14'
    index_type = "业绩比较基准"#"指数"#"自定义指数"
    result = get_client_indicators_custom(request_id, type, custom_code, benchmark_code, start_date, end_date, index_type, other_code)
    print(result)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成!!!!")
