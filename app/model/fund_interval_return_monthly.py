# -*- coding: utf-8 -*-
"""
# 20240118 计算基金区间收益率和排名-月末，
# 算法同 fund_indicators_calculator.py中的 calculate_fund_indicators_new接口（cal_all_indicators接口）
"""

import datetime
from dateutil.relativedelta import relativedelta
import pandas as pd
import numpy as np
from multiprocessing import cpu_count
from concurrent.futures import ThreadPoolExecutor

from app.utils import *
from app.common.log import logger


tn_output = 'mf_interval_return_monthly'


def get_all_hist_convert():
    query = """
        select InnerCode innercode, LastInnerCode last_innercode, StartDate start_date
        from fund_change_new
    """
    hist_converts = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return hist_converts


def fund_pool_rank(sday):
    query = """
        select fi.SecuCode secucode, fi.InnerCode innercode, ft.first_class_type, ft.second_class_type, 
        ft.third_class_type, ft.first_class_code, ft.second_class_code, ft.third_class_code, fi.StartDate start_date
        from fund_information fi 
        join fund_type_orig ft 
        on fi.SecuCode = ft.secucode
        where fi.ListedState in (1, 9)
        and fi.StartDate < '%s'
    """ % sday
    fund_info_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_info_data


def get_fund_return_by_period(fund_code, start, end):
    query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_return
        WHERE secucode = '%s'
        and end_date >= '%s'
        and end_date < '%s'
    """ % (fund_code, start, end)
    complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    complexnv = complexnv.sort_values(by='end_date')
    return complexnv


def get_mfund_return_by_period(fund_code, start, end):
    query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_mfreturn
        WHERE secucode = '%s'
        and end_date >= '%s'
        and end_date < '%s'
    """ % (fund_code, start, end)
    complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    complexnv = complexnv.sort_values(by='end_date')
    return complexnv


def get_trading_days(start, end):

    query = """    
        SELECT TradingDate TradingDay
        FROM QT_TradingDayNew
            WHERE TradingDate >= '%s' 
            and TradingDate <= '%s'
            AND IfTradingDay = 1
            AND SecuMarket = 83
    """ % (start, end)

    tradingday = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if not tradingday.empty:
        tradingday = tradingday.sort_values(by='TradingDay')
    else:
        tradingday = pd.DataFrame(columns=['TradingDay'], dtype=object)
    return tradingday


def get_fund_return_all():
    query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_return
    """
    complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return complexnv


def get_mfund_return_all():
    query = """
        SELECT secucode, end_date, complexnv, complex_log_return fund_return
        FROM mf_mfreturn
    """
    complexnv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return complexnv


# 累计收益率
def calculate_interval_return(asset_return):
    interval_return = (np.exp(asset_return.cumsum()) - 1).iloc[-1]
    return interval_return


def cal_all_indicators(month_date_dt, fund_ret, periods, this_year_first_day, this_week_first_day, start_date, if_convert):
    res = []

    for p in periods:
        if p == 'thisyear':
            s_time = this_year_first_day
        elif p == 'week':
            s_time = this_week_first_day + relativedelta(days=1)
        elif p == 'all':
            s_time = start_date + relativedelta(days=1)
        else:
            s_time = month_date_dt - relativedelta(months=p) + relativedelta(days=1)

        tmp_net = fund_ret[(fund_ret['end_date'] >= s_time) & (fund_ret['end_date'] <= month_date_dt)]
        s = tmp_net['end_date'].min()
        e = tmp_net['end_date'].max()

        before_nv = None
        end_nv = None

        if not if_convert:
            before_s = fund_ret[fund_ret['end_date'] < s_time]['end_date'].max()
            if not pd.isnull(before_s):
                before_nv = fund_ret[fund_ret['end_date'] == before_s]['complexnv'].iloc[0]
            else:
                before_nv = tmp_net[tmp_net['end_date'] == s]['complexnv'].iloc[0]

            try:
                end_nv = tmp_net[tmp_net['end_date'] == e]['complexnv'].iloc[0]
            except Exception as e:
                logger.info("计算指标发现异常:"+fund_ret.secucode.tolist()[-1])
                logger.info("计算指标发现异常："+str(e))
                return

        fund = tmp_net[['end_date', 'fund_return']]
        fund = fund.fillna(0)
        fund = fund.sort_values(by='end_date')

        ret = []
        if start_date < s_time:
            asset_return = fund['fund_return']
            if if_convert:
                interval_return_ = calculate_interval_return(asset_return)
            else:
                interval_return_ = end_nv / before_nv - 1

            ret.append(month_date_dt)
            ret.append(interval_return_)
            ret.append(p)
            ret.append(s_time)
        else:
            ret.append(month_date_dt)
            ret.append(np.nan)
            ret.append(p)
            ret.append(s_time)

        res.append(ret)

    result = pd.DataFrame(res)
    result.columns = ['end_date', 'interval_return', 'period', 'period_start']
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
    year_start = pd.to_datetime(day[:4] + '-' + '01-01')
    return year_start


def find_week_first_day(day):
    tmp = day
    res = tmp - relativedelta(weeks=1)
    return res


def calculate_indicator_ranking(fund_all, fund_indicators):
    ranking_periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    col = ['secucode', 'end_date', 'period', 'period_start', 'change_date', 'interval_return']
    tmp = fund_indicators[col]

    # 'secucode', 'fund_type', 'end_date', 'period', 'period_start', 'change_date', 'interval_return'
    tmp = fund_all[['secucode', 'fund_type']].merge(tmp, on='secucode')

    ret = []
    for idx, group_ in tmp.groupby(['fund_type', 'period']):
        temp = group_.copy()
        temp_rank = temp[temp['period_start'] >= temp['change_date']]
        temp_no_rank = temp[temp['period_start'] < temp['change_date']]
        temp_rank['rank'] = temp_rank.loc[:, 'interval_return'].rank(method='min', ascending=False)
        temp_rank['count'] = len(temp_rank.dropna())
        temp_no_rank['rank'] = np.nan
        temp_no_rank['count'] = np.nan
        temp_all = temp_rank.append(temp_no_rank)
        ret.append(temp_all)

    result = pd.concat(ret)
    result['rank'] = result['rank'].round().astype('Int64')
    result.loc[result['rank'].isnull(), 'count'] = np.nan

    ret = []
    for p in ranking_periods:
        p_tmp = result[result['period'] == p]
        p_tmp = p_tmp.rename(columns={'interval_return': 'interval_return_' + str(p), 'rank': 'rank_' + str(p),
                                      'count': 'rank_all_num_' + str(p)})
        # 'secucode', 'fund_type', 'end_date', 'interval_return', 'rank', 'count'
        p_tmp = p_tmp.drop(['period', 'period_start', 'change_date'], axis=1)
        ret.append(p_tmp)

    return ret


# 由 calculate_fund_indicators_new 接口修改而来 -------------------------------
def calculate_fund_indicators_new_monthly(add_type, month_date, df_fund_return, df_mfund_return):
    logger.info(f'calculate_fund_indicators_new_monthly')
    logger.info(f'add_type: {add_type}  month_date: {month_date}')

    indicators_list = ['interval_return']  # 指标

    # 数据加载区间
    month_date_dt = datetime.datetime.strptime(month_date, '%Y-%m-%d')
    today = month_date_dt + relativedelta(days=1)
    sdate = '1990-01-01'
    edate = str(today)[:10]
    tradingdays = get_trading_days(sdate, edate)
    threshold_date = tradingdays['TradingDay'].iloc[-6]
    periods = ['week', 1, 3, 6, 'thisyear', 12, 24, 36, 60, 84, 120, 'all']

    # 获取基金池（上市状态为"上市中"或"其他"、基金成立时间大于2天、运作方式为开放式的基金）
    fund_all = fund_pool_rank(str(today - relativedelta(days=2))[:10])
    logger.info(f'fund_all: {len(fund_all)}')

    # 过滤基金类型
    if add_type == 'FOF':
        fund_all = fund_all[fund_all['first_class_code'] == 15]
        update_type = 'T+3'
    elif add_type == 'QDII':
        fund_all = fund_all[fund_all['first_class_code'] == 14]
        update_type = 'T+2'
    else:
        fund_all = fund_all[~fund_all['first_class_code'].isin([14,15])]
        update_type = 'T+1'
    logger.info(f'[target] fund_all: {len(fund_all)}')

    # 循环计算基金指标
    fund_secucodes = fund_all['secucode'].tolist()
    third_class_types = fund_all['third_class_type'].tolist()
    start_dates = fund_all['start_date'].tolist()

    fund_all = fund_all.rename(columns={'third_class_type': 'fund_type'})

    # 获取转型数据
    hist_converts = get_all_hist_convert()
    hist_converts = hist_converts.sort_values(by=['innercode', 'start_date'])
    hist_converts = hist_converts.drop_duplicates(subset=['innercode'], keep='last')
    hist_converts = hist_converts.merge(fund_all[['secucode', 'innercode']], how='left')
    hist_converts = hist_converts.rename(columns={'start_date': 'change_date'})
    hist_converts = hist_converts[['secucode', 'change_date']].reset_index(level=0, drop=True)

    def calFundIndicators(i):
        secucode = fund_secucodes[i]
        third_class_type = third_class_types[i]
        start_date = start_dates[i]
        fund_change = hist_converts[hist_converts['secucode'] == secucode]
        if not fund_change.empty:
            if_convert = True
        else:
            if_convert = False
        # logger.info('%s is cal' % str(secucode))

        if third_class_type not in ['货币市场基金', '短期理财债券基金']:
            if df_fund_return is None:
                fund_ret = get_fund_return_by_period(secucode, start_date, edate)  # 获取基金在起始日期和截止日期之间的日收益率
            else:
                fund_ret = df_fund_return[(df_fund_return['secucode'] == secucode) &
                                          (df_fund_return['end_date'] >= start_date) &
                                          (df_fund_return['end_date'] < edate)]
                fund_ret = fund_ret.sort_values(by='end_date')
        else:
            if df_mfund_return is None:
                fund_ret = get_mfund_return_by_period(secucode, start_date, edate)
            else:
                fund_ret = df_mfund_return[(df_mfund_return['secucode'] == secucode) &
                                           (df_mfund_return['end_date'] >= start_date) &
                                           (df_mfund_return['end_date'] < edate)]
                fund_ret = fund_ret.sort_values(by='end_date')

        if len(fund_ret) <= 1:
            return

        fund_ret = fund_ret[fund_ret["end_date"] <= month_date]

        lastday = fund_ret.end_date.tolist()[-1]  # 获取最后一个净值日期
        fund_ret = fund_ret.reset_index(level=0, drop=True)
        fund_ret.loc[fund_ret.index == 0, 'fund_return'] = 0

        # 剔除基金净值发布异常基金
        if lastday < threshold_date:
            return

        this_week_first_day = find_week_first_day(month_date_dt)
        this_year_first_day = find_first_day(month_date)

        # 指标计算
        try:
            # 'end_date', 'interval_return', 'period', 'period_start'
            indicators = cal_all_indicators(month_date_dt, fund_ret, periods, this_year_first_day,
                                            this_week_first_day, start_date, if_convert)
            indicators['secucode'] = secucode
            return indicators
        except Exception as e:
            return

    # temp = list(map(calFundIndicators, [i for i in np.arange(len(fund_all))]))
    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 2)) as executor:
        temp = list(executor.map(calFundIndicators, [i for i in np.arange(len(fund_all))]))

    out = pd.concat([df for df in temp])
    out = out.drop_duplicates(subset=['secucode', 'period'])
    fund_info = fund_all[['secucode']]
    fund_indicators = fund_info.merge(out, on='secucode')

    # 指标去极值
    fund_indicators = no_extreme(fund_indicators, col=indicators_list)

    fund_indicators = fund_indicators.merge(hist_converts, on='secucode', how='left')
    fund_indicators.loc[fund_indicators['change_date'].isnull(), 'change_date'] = fund_indicators['period_start']

    ret = calculate_indicator_ranking(fund_all, fund_indicators)  # 计算指标排名
    for num in range(len(ret)):
        if num == 0:
            out = ret[num].copy()
        else:
            # 第4列：interval_return_n；第5列：rank_n；第6列：rank_all_num_n
            out = out.merge(ret[num].iloc[:, [0, 3, 4, 5]].copy(), on='secucode', how='left')

    df = out.drop(['rank_all', 'rank_all_num_all'], axis=1)
    df = df.astype('object')
    logger.info(f'df: {len(df)}')

    df['end_date'] = df['end_date'].astype(str)
    df['update_type'] = update_type
    write_db(df, month_date, update_type)
    # DbHandleUtil.save('mf_interval_return_monthly', out_o)

    return {'if_success': 'success'}


def write_db(df, end_date, update_type):
    logger.info(f'write_db ---------------')
    engine = DbUtil.get_engine('zhijunfund')
    logger.info(f'df_db: {len(df)}')

    if len(df) > 0:
        with engine.connect() as conn:
            sql = f'delete from {tn_output} where end_date="{end_date}" and update_type="{update_type}" '
            conn.execute(sql)
            logger.info(f'delete_old_finish')

        df.to_sql(tn_output, engine, if_exists='append', index=False)
    logger.info(f'write_db_finish')


# 获取上一个交易日
def get_last_trading_day(engine, date):
    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{date}'
              order by TradingDate desc limit 1
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]

    last_trading_day = df_day['TradingDate'].tolist()[0]
    logger.info(f'[{date}] last_trading_day: {last_trading_day}')
    return last_trading_day


# 判断是否补充月度末数据
def get_monthly_flag(engine, day_t_1, day_t_2, day_t_3, today):
    run_flag = False
    add_type = None  # 需要补充数据的类别: FOF、QDII 和 REST(除FOF和QDII之外的)

    month_date = pd.date_range(end=today, periods=1, freq='M')  # 月度日
    month_date = str(month_date.tolist()[0])[:10]

    # 如果月度日是 近3个交易日中的一天
    if month_date == day_t_1:
        run_flag = True
        add_type = 'REST'
    elif month_date == day_t_2:
        run_flag = True
        add_type = 'QDII'
    elif month_date == day_t_3:
        run_flag = True
        add_type = 'FOF'
    # 如果月度日是 非交易日
    elif day_t_1[:7] == day_t_2[:7] == day_t_3[:7]:  # 月份相同
        # 如果月末位于 T-3日及其前一个交易日之间，则需要补充FOF月末的数据
        month_date = pd.date_range(end=day_t_3, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_3)
        if day_t_3 > month_date > last_trading_day:
            run_flag = True
            add_type = 'FOF'
    elif day_t_2[:7] == day_t_3[:7]:  # T-2、T-3在前一月、T-1在当月
        month_date = pd.date_range(end=day_t_1, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_1)
        if day_t_1 > month_date > last_trading_day:
            run_flag = True
            add_type = 'REST'
    elif day_t_2[:7] == day_t_1[:7]:  # T-3在前一月、T-1、T-2在当月
        month_date = pd.date_range(end=day_t_2, periods=1, freq='M')
        month_date = str(month_date.tolist()[0])[:10]
        last_trading_day = get_last_trading_day(engine, day_t_2)
        if day_t_2 > month_date > last_trading_day:
            run_flag = True
            add_type = 'QDII'

    return run_flag, add_type, month_date


# 获取交易日数据： T-1, T-2, T-3
def get_trading_day(engine, today):

    tn = 'jydb.QT_TradingDayNew'
    sql = f'''select TradingDate
              from {tn} 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}'
              order by TradingDate desc limit 3
    '''
    df_day = pd.read_sql(sql, engine)
    df_day['TradingDate'] = df_day['TradingDate'].astype(str).str[:10]
    logger.info(f'df_day: {len(df_day)}')

    day_list = df_day['TradingDate'].tolist()
    day_t_1 = day_list[0]
    day_t_2 = day_list[1]
    day_t_3 = day_list[2]

    return day_t_1, day_t_2, day_t_3


# 定时任务接口 ----------------------------------------------------------------------------------
def fund_interval_return_monthly():
    logger.info(f'fund_interval_return_monthly ----------------')
    engine = DbUtil.get_engine('jywinnet')

    today = str(datetime.date.today())
    # today = '2023-12-05'  # debug

    day_t_1, day_t_2, day_t_3 = get_trading_day(engine, today)
    logger.info(f't-1: {day_t_1}')
    logger.info(f't-2: {day_t_2}')
    logger.info(f't-3: {day_t_3}')

    run_flag, add_type, month_date = get_monthly_flag(engine, day_t_1, day_t_2, day_t_3, today)
    logger.info(f'run_flag: {run_flag}  add_type: {add_type}  month_date: {month_date}')

    df_fund_return, df_mfund_return = None, None  # 只查一次数据库的方式速度慢很多， 故维持智君的实现方式

    if run_flag:
        calculate_fund_indicators_new_monthly(add_type, month_date, df_fund_return, df_mfund_return)

        # if add_type in ['FOF', 'QDII']:
        #     calculate_fund_indicators_new_monthly(add_type, month_date, None, None)
        # else:
        #     df_fund_return = get_fund_return_all()
        #     logger.info(f'df_fund_return: {len(df_fund_return)}')
        #
        #     df_mfund_return = get_mfund_return_all()
        #     logger.info(f'df_mfund_return: {len(df_mfund_return)}')
        #
        #     calculate_fund_indicators_new_monthly(add_type, month_date, df_fund_return, df_mfund_return)
    else:
        logger.info(f'skip: not running_day')


def fund_interval_return_monthly_his():
    logger.info(f'fund_interval_return_monthly_his ----------------')

    his_date = ['2023-06-30', '2023-07-31', '2023-08-31', '2023-09-30',
                '2023-10-31','2023-11-30', '2023-12-31']

    # 只查一次数据库的方式，大概耗时9小时
    # df_fund_return = get_fund_return_all()
    # logger.info(f'df_fund_return: {len(df_fund_return)}')
    #
    # df_mfund_return = get_mfund_return_all()
    # logger.info(f'df_mfund_return: {len(df_mfund_return)}')

    df_fund_return, df_mfund_return = None, None  # 只查一次数据库的方式速度慢很多， 故维持智君的实现方式（大概40多分钟）

    for month_date in his_date:
        logger.info(f'month_date: {month_date} -------------------')
        calculate_fund_indicators_new_monthly('FOF', month_date, df_fund_return, df_mfund_return)
        calculate_fund_indicators_new_monthly('QDII', month_date, df_fund_return, df_mfund_return)
        calculate_fund_indicators_new_monthly('REST', month_date, df_fund_return, df_mfund_return)


if __name__ == '__main__':

    fund_interval_return_monthly()
    # fund_interval_return_monthly_his()  # 历史部分
