import pdb

import pandas as pd
import numpy as np
import datetime as dt
from app.utils import *
from app.common.log import logger
import re
import traceback
from dateutil.relativedelta import relativedelta
from functools import reduce
import warnings
from app.repository.client_transaction_new import *
from app.repository.fund_change_new import *
from app.repository.MF_NetValue import *
from app.repository.MF_Dividend_new import *
from app.repository.MF_SharesSplit import *
from app.repository.fund_type import get_fund_type_by_updatetime
from app.repository.client_holding_new import *
from app.repository.client_holding_summary_new import *
from app.repository.fund_information import get_fund_secucodes, get_fund_type, \
    get_fund_innercodes, get_fund_type_by_codes
from app.repository.QT_TradingDayNew import *
from app.model.manager_platform_port import cumulative_return_curve
from app.model.product_summary import get_fund_historical_performance, \
    get_index_price_from_daily_quote, get_index_return, get_last_tradingday
from app.model.assets_analysis import get_return_and_risk_indicators
from app.model.portfolio_analysis import calculate_indicators_by_portfolio_return
from app.model.portfolio_analysis_port import *

from app.repository.t_sys_client import *
from app.model import optimization
from app.model.indicator_calculator import calculate_annualized_volatility, calculate_interval_return
from app.repository.client_nv_new import get_client_nv, get_client_nv_by_date
from app.repository.mf_interval_return import get_fund_indicator_by_type_and_date
from app.model.fund_return_risk import get_month_end_date, get_quarter_end_date, get_year_end_date
from app.repository.index_indicators import get_index_indicator_by_date
from app.repository.mf_monthly_ret_mean import *
from app.repository.mf_quarterly_ret_mean import *
from app.repository.mf_yearly_ret_mean import *
from app.repository.client_holding_by_quarter_new import *
from app.repository.fund_hist_type import get_fund_type_by_date
from datetime import date


# from app.model.client_analysis import update_client_holding_by_code_and_quarter
warnings.filterwarnings('ignore')
pd.set_option('display.max_columns', None)


# %%
# =============================================================================
#                      用户申购、赎回基金时更新客户当前基金的收益
# =============================================================================
def update_client_holding_revenue(request_id, type, user_id, client_id, fund_innercode, fund_secucode):
    """
    输入user_id、client_id、基金代码，更新该用户该客户该基金当前最新的持有收益。
    用途有二：
    1）用户申购、赎回基金时更新客户当前持有的该基金的收益
    2）每日定时任务中循环调用本接口，更新所有用户所有客户所有持仓基金的收益

    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_innercode
    fund_secucode

    Returns
    -------

    """
    logger.info("exec update_client_holding_revenue")
    dividend_reinvests = [0, 1]
    for dividend_reinvest in dividend_reinvests:
        result, result_summary = calculate_client_holding_revenue(user_id, client_id, fund_innercode, fund_secucode,
                                                                  dividend_reinvest)
        if_success = insert_into_client_holding(result, user_id, client_id, fund_secucode, dividend_reinvest)

        # 20240131 此处只是单个基金，无法计算持仓权重，故注释掉下面一行
        # result_summary = add_client_holding_weight(result_summary)

        if_success = insert_into_client_holding_summary(result_summary, user_id, client_id, fund_secucode,
                                                        dividend_reinvest)
        if_success = update_client_holding_by_code_and_quarter(user_id, client_id, fund_secucode, dividend_reinvest)

    return 1


def calculate_client_holding_revenue(user_id, client_id, fund_innercode, fund_secucode, dividend_reinvest):
    """
    计算user_id、client_id、基金代码对应的当前持仓基金收益。
    Parameters
    ----------
    user_id
    client_id
    fund_innercode
    fund_secucode

    Returns
    -------

    """
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    ## Step 1:
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, today, dividend_reinvest). \
        sort_values('tradingDay').reset_index(drop=True)
    # 获取该客户对该基金的历史交易数据
    if client_transaction.tradingDay.empty:
        # 如果没有交易数据，说明当前没有持有该基金，返回空的df，将原数据的状态改为inactive，当前持仓页面将不显示该基金
        result = pd.DataFrame()
        result_summary = pd.DataFrame()
        return result, result_summary
    initial = str(client_transaction.tradingDay.min().date())  # 该基金的最早交易日
    ## Step 2:
    split_all = get_splits(fund_innercodes, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据
    # split_all = get_split(fund_innercode, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据
    split_all_day = split_all.ActualSplitDay.tolist()  # 该基金的拆分日期
    split_all_ratio = split_all.AFSplitRatio.tolist()  # 该基金的拆分比例
    client_transaction = modify_client_transaction(client_transaction, split_all_day, split_all_ratio)
    # 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额
    ## Step 3:
    buy = client_transaction[client_transaction.transaction > 0]  # 所有申购交易
    sell = client_transaction[client_transaction.transaction < 0]  # 所有赎回交易
    buy_daily_sum_refined = buy.groupby('tradingDay').apply(lambda x: x.amount_refined.sum())

    reinvest_buy = buy[buy['reinvest_shares'] == 1]
    reinvest_by_daily_sum_refined = reinvest_buy.groupby('tradingDay').apply(lambda x: x.amount_refined.sum()) # 按日计算的红利再投份额
    if reinvest_by_daily_sum_refined.empty:
        reinvest_by_daily_sum_refined = pd.Series()

    # 按日归集的申购数额，使用了amount_refined
    cum_buy_refined = round(buy_daily_sum_refined.cumsum(), 2)  # 每个申购日的历史累计申购份额
    sell_sum_refined = round(-sell['amount_refined'].sum(), 2)  # 历史累计赎回份额，使用了amount_refined

    if len(cum_buy_refined[cum_buy_refined + sell_sum_refined > 0]) == 0:
        # 如果已被全部赎回，说明当前没有持有该基金，返回空的df，将原数据的状态改为inactive，当前持仓页面将不显示该基金
        result = pd.DataFrame()
        result_summary = pd.DataFrame()
        return result, result_summary
    ## Step 4:
    start_date = str(cum_buy_refined[cum_buy_refined + sell_sum_refined > 0].index[0].date())  # 当前持有份额的第一个交易日
    buy_daily_sum_refined.name = 'amount'
    reinvest_by_daily_sum_refined.name = 'reinvest_amount'
    buy_daily_sum_refined = pd.concat([buy_daily_sum_refined, reinvest_by_daily_sum_refined], axis=1)
    buy_daily_sum_refined.index = buy_daily_sum_refined.index.astype('str')
    net_buy_transaction_refined = buy_daily_sum_refined[buy_daily_sum_refined.index >= start_date]
    net_buy_transaction_refined['amount'].iloc[0] = cum_buy_refined[start_date] + sell_sum_refined  # 在start_date申购的份额目前剩余的份额
    net_buy_transaction_refined['reinvest_amount'] = net_buy_transaction_refined['reinvest_amount'].fillna(0)
    net_buy_transaction_refined = net_buy_transaction_refined.set_index(
        pd.to_datetime(net_buy_transaction_refined.index))
    #non_reinvest_net_buy_transaction_refined = non_reinvest_cum_buy_refined[non_reinvest_cum_buy_refined.index >= start_date]
    # 在
    # if start_date in reinvest_by_daily_sum_refined.index:
    #     reinvest_by_daily_sum_refined[start_date] = reinvest_cum_buy_refined[start_date] + \
    #         min(sell_sum_refined, non_reinvest_net_buy_transaction_refined.iloc[0])
    client_transaction = client_transaction.reset_index(drop=True)
    for i in np.where(client_transaction.tradingDay >= start_date)[0]:
        if re.findall(r'%$', client_transaction.iloc[i].TransactionFee) == []:  # 将固定费用取出直接当作手续费
            # fee = re.compile(r'\d+').findall(client_transaction.iloc[i].TransactionFee)
            # logger.info(fee)
            # client_transaction.loc[i, 'fee'] = float(fee[0])
            client_transaction.loc[i, 'fee'] = float(client_transaction.iloc[i].TransactionFee[:-1])
        else:  # 将百分比费率取出，计算手续费
            fee = float(client_transaction.iloc[i].TransactionFee[:-1]) / 100
            client_transaction.loc[i, 'fee'] = fee * client_transaction.loc[i]['costNV'] * client_transaction.loc[i][
                'amount']
    ## Step 5:
    unique_ratio = client_transaction[['tradingDay', 'ratio']].drop_duplicates().set_index('tradingDay')
    net_buy_transaction = calculate_net_buy_transaction(net_buy_transaction_refined, unique_ratio)
    ## Step 6:
    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    # unit_net = get_unit_net(fund_innercode, start_date, today)  # 获取该基金start_date至今的单位净值
    if dividend_reinvest == 0:
        dividend = get_dividends(fund_innercodes, start_date, today)  # 获取该基金start_date至今的分红信息
    else:
        dividend = pd.DataFrame(columns=['InnerCode', 'ExRightDate', 'ReinvestDay', 'ActualRatioAfterTax'])
    # dividend = get_dividend(fund_innercode, start_date, today)  # 获取该基金start_date至今的分红信息
    fund_type = get_fund_type_by_updatetime(fund_innercode)  # 获取该基金的基金类型
    split = split_all[split_all.ActualSplitDay >= start_date]
    nv_d = pd.merge(unit_net, dividend, how='left',
                    left_on=['InnerCode', 'EndDate'], right_on=['InnerCode', 'ExRightDate'])
    nv_d['ActualRatioAfterTax'] = nv_d['ActualRatioAfterTax'].fillna(0)
    transfee = client_transaction[['tradingDay', 'fee']]
    fee_sum = transfee.groupby('tradingDay')['fee'].sum().reset_index()
    merged = calculate_added_by_split_and_div(net_buy_transaction, nv_d, split)
    merged.EndDate = merged.EndDate.apply(pd.to_datetime)
    merged = pd.merge(merged, fee_sum, how='left', left_on='EndDate', right_on='tradingDay')
    merged = merged.drop_duplicates()
    trans_remain = transfee[transfee.fee.notna()]
    bstart = trans_remain[trans_remain.tradingDay < merged.EndDate.min()]
    # transaction fee before start date
    merged.loc[0, 'fee'] = max(0, merged.loc[0, 'fee']) + max(0, bstart.fee.cumsum().max())
    # add these fees to the first NV day
    # merged.fee = merged.fee.fillna(0).cumsum()
    if len(unit_net) == 0:
        last_trading_day = pd.to_datetime(today)
        merged.EndDate = pd.to_datetime(today)
        merged.added = 1
        merged.UnitNV = 1
        merged.InnerCode = fund_innercode
    else:
        last_trading_day = unit_net.EndDate.tolist()[-1]
    merged = calculate_holding_return_by_split_and_div(merged, unit_net, fund_type, last_trading_day)
    # if pd.Timestamp(start_date) < merged.EndDate.min():
    #     merged.TradingDay.iloc[0] = start_date
    # 计算当前持有份额的收益
    result = adjust_for_client_holding_insert(merged, last_trading_day, user_id, client_id, fund_secucode,
                                              fund_innercode, dividend_reinvest)
    logger.info(result)
    result_summary = adjust_for_client_holding_summary_insert(result, last_trading_day,
                                                              user_id, client_id, fund_secucode, fund_innercode,
                                                              dividend_reinvest)
    logger.info(result_summary)

    return result, result_summary


def modify_client_transaction(client_transaction, split_all_day, split_all_ratio):
    """
    将所有申购和赎回的数额根据拆分情况折算成最初一笔申购时的数额

    Parameters
    ----------
    client_transaction
    split_all_day
    split_all_ratio

    Returns
    -------

    """
    client_transaction['ratio'] = 1
    for day, ratio in zip(split_all_day, split_all_ratio):
        # 循环计算各个交易日拆分比例累积
        yn = (client_transaction.tradingDay >= day).tolist()
        # yn为跟client_transaction一样长的list，值为False或True，大于等于拆分日期的位置为True
        r_list = np.array([ratio if i else 1 for i in yn])
        # yn中为False的位置，r_list = 1，为True的位置，r_list = 拆分比例
        client_transaction['ratio'] = client_transaction['ratio'] * r_list
    client_transaction['amount_refined'] = client_transaction['amount'] / client_transaction['ratio']
    # 将在各个交易日的交易份额除以当天和之前的拆分系数累计，相当于将所有申购和赎回的数额折算成最初一笔申购时的数额
    return client_transaction


def calculate_net_buy_transaction(net_buy_transaction_refined, unique_ratio):
    """
    将调整后的申购数量根据拆分系数重新折算成实际净申购数量
    Parameters
    ----------
    net_buy_transaction_refined
    unique_ratio

    Returns
    -------

    """
    net_buy_transaction = pd.merge(net_buy_transaction_refined,
                                   unique_ratio, how='left', left_index=True, right_index=True)
    net_buy_transaction['amount'] = net_buy_transaction['amount'] * net_buy_transaction['ratio']  # 0 is the column name
    net_buy_transaction['reinvest_amount'] = net_buy_transaction['reinvest_amount'] * net_buy_transaction['ratio']
    net_buy_transaction['profit'] = 0
    net_buy_transaction['tradingday'] = net_buy_transaction.index

    return net_buy_transaction


def calculate_added_by_split_and_div(net_buy_transaction, nv_d, split):
    """
    利用基金单位净值、分红、拆分信息构造可直接计算分红不投收益的虚拟净值量"added"。
    Parameters
    ----------
    net_buy_transaction
    nv_d
    split

    Returns
    -------

    """
    merged = pd.merge(net_buy_transaction, nv_d, how='outer', left_on='tradingday', right_on='EndDate')
    if not nv_d.empty:
        merged[merged.EndDate.isna()] = merged[merged.EndDate.isna()].fillna(method='ffill', limit=2, axis=1)
        # 给成立前有申购操作的交易填补上first NV day的日期，方便排序
        merged = merged.sort_values('EndDate')
        merged.loc[merged[merged.UnitNV.isna()].index, 'amount'] = merged[merged.UnitNV.isna()]['amount'].cumsum()
        # 将first NV day日以及之前的所有交易操作合并
        merged['amount'] = merged['amount'].fillna(method='ffill')
        if not merged[merged.UnitNV.isna()].empty:
            merged.loc[merged.UnitNV.isna(), 'ActualRatioAfterTax'] = 0
            merged.loc[merged.UnitNV.isna(), 'UnitNV'] = 1
    else:
        merged.EndDate = merged.tradingday
    merged['dividend'] = merged['ActualRatioAfterTax'] / 10  # ActualRatioAfterTax指每10份的分红，dividend为每份的分红
    # Step 6.0: 构造'added'量(考虑分红和拆分的累计净值)
    split_day = split.ActualSplitDay.tolist()
    split_ratio = split.AFSplitRatio.tolist()
    merged['r_for_multi'] = 1
    merged['amount_now'] = merged['amount']
    for day, ratio in zip(split_day, split_ratio):
        # 循环计算净申购份额在未来拆分后的份额和折算比例
        yn = (merged.EndDate < day).tolist()  # yn为True和False的list，净值日小于拆分日为True。
        r_list_amount = np.array([ratio if i else 1 for i in yn])  # True的位置为拆分比例，False的位置为1
        r_list_div = np.array([1 / ratio if i else 1 for i in yn])  # True的位置为1/拆分比例，False的位置为1
        merged['amount_now'] = merged['amount_now'] * r_list_amount  # 分拆后的份额
        merged['r_for_multi'] = merged['r_for_multi'] * r_list_div  #

    merged['splited_refined_dividend'] = merged['dividend'] * merged['r_for_multi']  # 分拆后的分红
    merged['cum_div'] = merged['splited_refined_dividend'].cumsum().fillna(0)  # 累计分红
    merged['splited_refined_UnitNV'] = merged['UnitNV'] * merged['r_for_multi']  # 考虑拆分的累计净值
    merged['added'] = merged['cum_div'] + merged['splited_refined_UnitNV']  # 考虑拆分和分红的累计净值
    merged['cum_daily_profit'] = merged['DailyProfit'].cumsum()  # 用于货币短期理财债券基金基金的收益计算，DailyProfit指万份收益

    return merged


def calculate_holding_return_by_split_and_div(merged, unit_net, fund_type, last_trading_day):
    """
    计算截止至最近1个净值日，当前持有份额的收益。分非货币短期理财债券基金基金的计算方法和货币短期理财债券基金基金的计算方法。
    Parameters
    ----------
    merged
    unit_net
    fund_type
    last_trading_day

    Returns
    -------

    """

    if fund_type.third_class_code.values[0] not in [131010, 124010]:  # 非货币市场基金和短期理财债券基金基金
        # 以下模块计算了当前的持仓金额、持仓成本、持仓收益
        merged['holding_balance'] = merged.apply(lambda x: x.amount_now *
                                                           merged.loc[
                                                               merged.EndDate == last_trading_day, 'UnitNV'].values[0],
                                                 axis=1)
        # 计算当前的持有金额要用amount_now，必须values[0]
        merged['holding_cost'] = merged.apply(lambda x: (x.amount - x.reinvest_amount) * x.UnitNV + x.fee, axis=1)  # 要用原始的份额amount，加上手续费
        # merged['holding_profit'] = merged.apply(lambda x: x.amount_now *
        #                                         (merged.loc[merged.EndDate == last_trading_day, 'added'].values[0]
        #                                         - x.added) - x.fee, axis=1)
        merged['holding_profit'] = merged['holding_balance'] - merged['holding_cost']
        # amount_now * (最近1日的added - 各日的added)
        # 以下模块计算昨日收益、日收益率
        if len(unit_net.EndDate.tolist()) > 1:
            before_last = unit_net.EndDate.tolist()[-2]
            merged['last_day_return'] = merged['amount_now'] * (
                    merged.loc[merged.EndDate == last_trading_day, 'added'].values[0]
                    - merged.loc[merged.EndDate == before_last, 'added'].values[0])
            # amount_now * (最近1日的added - 倒数第2日的added)
            merged['growth_rate'] = (merged.loc[merged.EndDate == last_trading_day,
                                                'added'].values[0] - merged.loc[merged.EndDate == before_last,
                                                                                'added'].values[0]) / \
                                    merged.loc[merged.EndDate == before_last, 'UnitNV'].values[0]
            # (最近1日的added - 倒数第2日的added)/倒数第2日的UnitNV，不能除以倒数第2日的added！
        else:
            # 若该基金当前仅有1个净值日，则将昨日收益和日收益率设为0
            merged['last_day_return'] = 0
            merged['growth_rate'] = 0

    else:  # 计算货币市场基金或短期理财债券基金基金的持有收益
        # 以下模块计算了当前的持仓金额、持仓成本、持仓收益
        merged['holding_balance'] = merged['amount']  # 货币短期理财债券基金基金的单位净值永远为1，持有数量即为持仓金额
        merged['holding_cost'] = merged['amount'] - merged['fee']  # 货币短期理财债券基金基金的单位净值永远为1，持有数量即为持仓成本
        # merged['holding_profit'] = merged.apply(lambda x: x.amount / 10000
        #                         * (merged.loc[merged.EndDate == last_trading_day, 'cum_daily_profit'].values[0]
        #                            - x.cum_daily_profit - x.fee), axis=1)
        merged['holding_profit'] = merged['holding_balance'] - merged['holding_cost']
        # amount/10000 * (最近1日的累计万份收益 - 各日的累计万份收益)，默认认为货币短期理财债券基金基金不会发生拆分
        # 以下模块计算昨日收益、日收益率
        if len(unit_net.EndDate.tolist()) > 1:
            dp = merged.loc[merged.EndDate == last_trading_day, 'DailyProfit']
            if dp.empty or pd.isna(dp.values[0]):
                merged['growth_rate'] = merged.loc[merged.EndDate == last_trading_day, 'NVDailyGrowthRate'].values[0]
            else:
                merged['growth_rate'] = dp.values[0] / 10000

            merged['last_day_return'] = merged['amount'] * merged['growth_rate']
            # 由于货币短期理财债券基金的单位净值为1，日收益率即为万份收益/10000
            # merged['last_day_return'] = merged['amount'] / 10000 * merged.loc[merged.EndDate == last_trading_day,
            #                                                                   'DailyProfit'].values[0]
        else:
            merged['last_day_return'] = 0
            merged['growth_rate'] = 0
    merged = merged.rename(columns={'UnitNV': 'CostNV', 'tradingday': 'TradingDay'})
    merged['UnitNV'] = merged.loc[merged.EndDate == last_trading_day, 'CostNV'].values[0]
    return merged


def adjust_for_client_holding_insert(merged, last_trading_day, user_id, client_id, fund_secucode, fund_innercode,
                                     dividend_reinvest):
    """
    调整df格式，用于插入"client_holding"表

    Parameters
    ----------
    merged
    last_trading_day
    user_id
    client_id
    fund_secucode
    fund_innercode

    Returns
    -------

    """
    result = merged[merged.TradingDay.notna()].copy()  # .copy()此法不会报slice警告
    result['EndDate'] = last_trading_day
    result['user_id'] = user_id
    result['client_id'] = client_id
    result['SecuCode'] = fund_secucode
    result['InnerCode'] = fund_innercode
    result['holding_return'] = result['holding_profit'] / result['holding_cost']
    result.loc[result['holding_cost'] <= 0.0001, 'holding_return'] = np.nan
    result['status'] = 'active'
    result['holding_period'] = (result['EndDate'] - pd.to_datetime(result['TradingDay'])).dt.days + 1
    result.loc[result.holding_period == 1, 'last_day_return'] = 0  # 昨天刚买如今没收益
    result.loc[result.holding_period == 1, 'growth_rate'] = 0
    result = result.sort_values('holding_period')
    result['dividend_reinvest'] = dividend_reinvest
    result['create_time'] = dt.datetime.now()
    result = result[['user_id', 'client_id', 'SecuCode', 'InnerCode', 'TradingDay', 'EndDate', 'UnitNV', 'CostNV',
                     'amount_now', 'holding_balance', 'holding_cost', 'holding_profit', 'holding_return',
                     'holding_period', 'growth_rate', 'last_day_return', 'dividend_reinvest', 'status', 'create_time']]
    result = result.rename(columns={'amount_now': 'amount'})

    return result


def adjust_for_client_holding_summary_insert(result, last_trading_day, user_id, client_id, fund_secucode,
                                             fund_innercode, dividend_reinvest):
    """
    调整df格式，用于插入"client_holding_summary"表

    Parameters
    ----------
    result
    last_trading_day
    user_id
    client_id
    fund_secucode
    fund_innercode

    Returns
    -------

    """
    result = result.reset_index(level=0, drop=True)
    result_summary = pd.DataFrame({'EndDate': [last_trading_day]})  # 空df后续操作仍为零行
    result_summary['user_id'] = user_id
    result_summary['client_id'] = client_id
    result_summary['SecuCode'] = fund_secucode
    result_summary['status'] = 'active'
    result_summary['UnitNV'] = result['UnitNV']
    result_summary['InnerCode'] = fund_innercode
    result_summary['growth_rate'] = result['growth_rate']
    # 如果同一基金当前的持有份额对应了多笔历史申购，则TradingDay、CostNV和holding_period在client_holding_summary表中设为nan
    if result.shape[0] == 1:
        result_summary['TradingDay'] = result['TradingDay']
        result_summary['CostNV'] = result['CostNV']
        result_summary['holding_period'] = result['holding_period']

    else:
        result_summary['TradingDay'] = np.nan
        result_summary['CostNV'] = np.nan
        result_summary['holding_period'] = np.nan

    summation = result[['amount', 'last_day_return', 'holding_balance',
                        'holding_cost', 'holding_profit']].sum()
    summation = pd.DataFrame(summation).T
    result_summary = pd.concat((result_summary, summation), axis=1)
    result_summary['holding_return'] = result_summary['holding_profit'] / result_summary['holding_cost']
    result_summary.loc[result_summary['holding_cost'] <= 0.0001, 'holding_return'] = np.nan
    result_summary['dividend_reinvest'] = dividend_reinvest
    result_summary['create_time'] = dt.datetime.now()
    result_summary = result_summary[['user_id', 'client_id', 'SecuCode', 'InnerCode', 'TradingDay', 'EndDate',
                                     'UnitNV', 'CostNV', 'amount', 'holding_balance', 'holding_cost', 'holding_profit',
                                     'holding_return', 'holding_period', 'growth_rate', 'last_day_return',
                                     'dividend_reinvest',
                                     'status', 'create_time']]

    return result_summary


def insert_into_client_holding(df, user_id, client_id, fund_secucode, dividend_reinvest):
    # 以下模块:先将client_holding表中该用户该客户该基金对应的状态由active改为inactive
    # 不管result是否为空df，都需要执行这一步。result为空意味着执行赎回后当前已不持有该基金，需要将状态改为inactive，页面上即不显示该基金
    conn = DbUtil.get_conn('zhijunfund')
    conn.autocommit(False)
    cursor = conn.cursor()
    try:
        cursor.execute("""
                update client_holding set update_time = sysdate(), status = 'inactive'
                where user_id = %s and client_id = %s and SecuCode = '%s' and status = 'active' 
                and dividend_reinvest = %s
                """ % (user_id, client_id, fund_secucode, dividend_reinvest))
        conn.commit()
    except Exception as e:
        conn.rollback()
        return 0
    finally:
        cursor.close()

    if not df.empty:
        # 若result不为空，需要将新的持仓和收益数据存入client_holding表中
        DbHandleUtil.save('client_holding', df, 'zhijunfund')

    return {'success'}


def insert_into_client_holding_summary(df, user_id, client_id, fund_secucode, dividend_reinvest):
    # 以下模块:先将client_holding_summary表中该用户该客户该基金对应的状态由active改为inactive，理由同上
    conn = DbUtil.get_conn('zhijunfund')
    conn.autocommit(False)
    cursor = conn.cursor()
    try:
        cursor.execute("""
                    update client_holding_summary set update_time = sysdate(), status = 'inactive'
                    where user_id = %s and client_id = %s and SecuCode = '%s' and status = 'active' 
                    and dividend_reinvest = %s
                    """ % (user_id, client_id, fund_secucode, dividend_reinvest))
        conn.commit()
    except Exception as e:
        conn.rollback()
        return 0
    finally:
        cursor.close()

    if not df.empty:
        # 若result_summary不为空，需要将新的汇总的持仓和收益数据存入client_holding_summary表中
        logger.info(df)
        DbHandleUtil.save('client_holding_summary', df, 'zhijunfund')

    return {'success'}


# %%
# =============================================================================
#   用户赎回某只基金时，选择日期后，返回基金在该日的净值、最多能赎回的交易份额和交易金额
# =============================================================================
def redeem_available(request_id, type, user_id, client_id, fund_secucode, tradingDay, dividend_reinvest=False):
    """
    用户选择基金、交易日期后，计算在该交易日该客户最大可赎回数量、金额

    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_secucode
    fund_innercode
    tradingDay

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, today,
                                                     dividend_reinvest).sort_values('tradingDay')
    # 获取该客户、该只基金的在今日之前的所有历史交易，并按交易日期排序
    on_day_sell = client_transaction.loc[(client_transaction.transaction == -1) &  # 用and失败，必须&
                                         (client_transaction.tradingDay == tradingDay), 'amount'].sum()
    # 用户选择的日期当天已经赎回的份额
    client_transaction = get_net_transaction_by_dates(client_transaction)

    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    # unit_net = get_unit_net(fund_innercode, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    split_all = get_splits(fund_innercodes, initial, today)
    # split_all = get_split(fund_innercode, initial, today)
    # 获取该基金自第一个交易日到今天的分拆数据，包括'拆分折算日_实际'、'拆分折算比例_复权(1:X)'
    df_for_split = adjust_transaction_amount_by_split(client_transaction, unit_net, split_all)

    cum_amount = df_for_split[['EndDate', 'cum_amount']].copy()
    before_TradingDay = cum_amount.loc[cum_amount.EndDate < tradingDay, 'EndDate'].tolist()  # 小于所选日的工作日
    if len(before_TradingDay) == 0:
        # 若在所选日之前无基金份额，则该日最多能赎回0份。
        result = 0
        money = 0
        unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
        if not unitnv.empty:
            unitnv = unitnv['UnitNV'].iloc[0]
        else:
            unitnv = np.nan
        maximum_redeem = {'money': money,
                          'sumAmount': result,
                          'unitnv': unitnv}
        return maximum_redeem

    last = before_TradingDay[-1]  # 小于所选日最后一个工作日
    split_before = split_all[(split_all.ActualSplitDay > last) & (split_all.ActualSplitDay <= tradingDay)]
    # 在小于所选日最后一个工作日，和所选日之间进行的拆分（拆分日有可能为非工作日）
    ratio_before = 1
    for r in split_before.AFSplitRatio.tolist():
        ratio_before *= r  # 将拆分比例进行累乘

    on_TradingDay = cum_amount.loc[cum_amount.EndDate == last, 'cum_amount'].values[0] * ratio_before
    # 将在小于所选日最后一个工作日的份额，乘以在小于所选日最后一个工作日和所选日之间的拆分比例的累积，得到所选日的份额

    split_after = split_all[split_all.ActualSplitDay > tradingDay]  # 拆分日期大于所选日的数据
    split_day = split_after.ActualSplitDay.tolist()  # 拆分日期大于所选日的拆分日期
    split_ratio = split_after.AFSplitRatio.tolist()  # 拆分日期大于所选日的拆分比例
    cum_amount = cum_amount[cum_amount['EndDate'] >= tradingDay]  # 保留大于等于所选日的基金份额
    cum_amount = cum_amount.rename(columns={'cum_amount': 'amount', 'EndDate': 'tradingDay'})
    cum_amount = modify_client_transaction(cum_amount, split_day, split_ratio)
    constraint_1 = cum_amount.amount_refined.min()  # amount_refined的最小值，所选日赎回的份额不能超过该值
    constraint_2 = on_TradingDay - on_day_sell  # 所选日之前的份额 - 所选日当天已经赎回的份额，所选日继续赎回的份额不能超过该值

    result = round(min(constraint_1, constraint_2), 2)  # 所选日能赎回的最大份额就是constraint_1和constraint_2中的小者
    unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
    if not unitnv.empty:
        unitnv = unitnv['UnitNV'].iloc[0]
        money = round(result * unitnv, 2)
    else:
        unitnv = np.nan
        money = 0
        result = 0
    maximum_redeem = {'money': money,
                      'sumAmount': result,
                      'unitnv': unitnv}

    return maximum_redeem


# 计算组合在该日最大可赎回份额
def shzq_redeem_available(user_id, client_id, fund_secucode, tradingDay, dividend_reinvest):
    logger.info(f'start shzq_redeem_available')
    logger.info(f'user_id: {user_id}  client_id: {client_id}  fund_secucode: {fund_secucode}')
    logger.info(f'tradingDay: {tradingDay}  dividend_reinvest: {dividend_reinvest}')

    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    logger.info(f'fund_innercodes: {fund_innercodes}')

    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, tradingDay,
                                                     dividend_reinvest).sort_values('tradingDay')
    # 参数 tradingDay 对应的日期 当天已赎回的份额
    amount_selled = client_transaction.loc[(client_transaction['transaction'] == -1) &
                                           (client_transaction['tradingDay'] == tradingDay), 'amount'].sum()
    logger.info(f'amount_selled: {amount_selled}')
    # amount, transaction -> pure
    client_transaction = get_net_transaction_by_dates(client_transaction)

    # 查询最新净值： 参数 tradingDay 对应的日期
    engine = DbUtil.get_engine('jydb')
    innercodes = str(tuple(fund_innercodes)).replace(',)', ')')
    sql = f"""
            select InnerCode, EndDate, UnitNV
            from MF_NetValue 
            where InnerCode in {innercodes} and EndDate <= '{tradingDay}'
            order by EndDate desc limit 1
    """

    df_nv = pd.read_sql(sql, engine)
    logger.info(f'df_nv: {df_nv}')

    if not df_nv.empty:
        unitnv = df_nv['UnitNV'].iloc[0]
    else:
        unitnv = np.nan
    logger.info(f'unitnv: {unitnv}')

    if client_transaction.empty:
        return {'money': 0, 'sumAmount': 0, 'unitnv': unitnv}

    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    unit_net = get_unit_nets(fund_innercodes, initial, tradingDay)  # 获取该基金的净值
    split_all = get_splits(fund_innercodes, initial, tradingDay)

    df_for_split = adjust_transaction_amount_by_split(client_transaction, unit_net, split_all)
    # 每日的累计份额
    cum_amount = df_for_split[['EndDate', 'cum_amount']].copy()
    before_TradingDay = cum_amount.loc[cum_amount.EndDate < tradingDay, 'EndDate'].tolist()  # 小于所选日的工作日
    if len(before_TradingDay) == 0:
        # 若在所选日之前无基金份额，则该日最多能赎回0份。
        return {'money': 0, 'sumAmount': 0, 'unitnv': unitnv}

    last = before_TradingDay[-1]  # 小于所选日最后一个工作日
    # 在小于所选日最后一个工作日，和所选日之间进行的拆分（拆分日有可能为非工作日）
    split_before = split_all[(split_all['ActualSplitDay'] > last) & (split_all['ActualSplitDay'] <= tradingDay)]
    ratio_before = 1
    for r in split_before['AFSplitRatio'].tolist():
        ratio_before *= r  # 将拆分比例进行累乘

    # 将在小于所选日最后一个工作日的份额，乘以在小于所选日最后一个工作日和所选日之间的拆分比例的累积，得到所选日的份额
    amount = cum_amount.loc[cum_amount.EndDate == last, 'cum_amount'].values[0] * ratio_before
    logger.info(f'amount: {amount}')
    amount_max = round(max(amount - amount_selled, 0), 2)
    logger.info(f'amount_max: {amount_max}')

    money = round(amount_max * unitnv, 2)
    logger.info(f'money: {money}')

    return  {'money': money, 'sumAmount': amount_max, 'unitnv': unitnv}


def get_net_transaction_by_dates(client_transaction):
    """

    Parameters
    ----------
    client_transaction

    Returns
    -------

    """
    client_transaction['pure'] = client_transaction['amount'] * client_transaction['transaction']
    client_transaction['pure'] = client_transaction.groupby('tradingDay')['pure'].transform('sum')
    # 客户每1个交易日的净申赎份额，这里用了transform使得client_transaction的行数与原来保持一致，相同tradingDay的pure相等
    client_transaction.drop(['amount', 'transaction'], axis=1, inplace=True)
    client_transaction.drop_duplicates(subset=['tradingDay', 'pure'], inplace=True)  # 每个tradingDay只需保留1行数据
    drop_index = client_transaction[client_transaction.pure == 0].index  # 剔除净申赎份额为0的数据
    client_transaction.drop(drop_index, inplace=True)

    return client_transaction


def adjust_transaction_amount_by_split(client_transaction, unit_net, split_all):
    """

    Parameters
    ----------
    client_transaction
    unit_net
    split_all

    Returns
    -------

    """
    split_all_day = split_all.ActualSplitDay.tolist()  # 得到'拆分折算日_实际'的list
    split_all_ratio = split_all.AFSplitRatio.tolist()  # 得到'拆分折算比例_复权(1:X)'的list

    transaction_days = client_transaction['tradingDay'].tolist()  # 得到该用户该基金净申赎交易日的list
    transaction_pure = client_transaction['pure'].tolist()  # 得到该用户该基金净申赎份额的list
    end_days = unit_net['EndDate']  # 得到基金净值日的list
    df_for_split = pd.DataFrame(end_days, columns=['EndDate'])  # 形成以基金净值日为列的df

    for trans_day, pure in zip(transaction_days, transaction_pure):
        df_for_split[trans_day] = np.array([pure if i >= trans_day else 0 for i in end_days])
        # 在只有1列EndDate的df_for_split的基础上，循环往右添加列名为每个净申赎交易日的列，
        # EndDate大于等于该交易日的行，值为净申赎份额，EndDate小于该交易日的行，值为0.
        for split_day, ratio in zip(split_all_day, split_all_ratio):
            if trans_day < split_day:
                df_for_split.loc[df_for_split['EndDate'] >= split_day, trans_day] *= ratio
                # 如果交易日早于拆分日，EndDate大于等于拆分日的该交易日的净申赎份额要乘以拆分比例
    df_for_split['cum_amount'] = df_for_split.sum(axis=1)
    # 'cum_amount'为每一列的值相加，EndDate对应的值为考虑了拆分后在该日该基金的份额
    return df_for_split


# %%
# =============================================================================
#                   客户持有的单只基金业绩走势、净申购赎回日期
# =============================================================================
def get_fund_return_and_transaction(request_id, type, user_id, client_id, fund_innercode,
                                    index_code, start_date, end_date, dividend_reinvest=False):
    """

    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_innercode
    index_code
    start_date
    end_date

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0

    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0][0:6]
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_type = get_fund_type([fund_innercode])
    fund_type = fund_type['third_class_type'].iloc[0]
    if fund_type in ('货币市场基金', '短期理财债券基金'):
        fund_performance = cumulative_return_curve(fund_innercode, index_code, start_date, end_date)
        # 调用基金评测-货币短期理财债券基金基金的业绩走势接口
        if not fund_performance.empty:
            fund_performance = fund_performance.rename(columns={'TradingDay': 'EndDate',
                                                                'fund_return': 'complexnv_cumulative_return',
                                                                'index_return': index_code})

        fund_performance = {'cumulative_return_unitnv': fund_performance}

    else:
        fund_performance = get_fund_historical_performance(request_id, type, fund_innercode,
                                                           index_code, start_date, end_date)
        # 调用基金评测-非货币短期理财债券基金基金的业绩走势接口
    # 以下模块为获取该基金的净申购赎回日期
    client_transaction = get_client_transaction(user_id, client_id, fund_secucode, dividend_reinvest)
    # 把该用户该客户该基金的所有status为new的交易记录取出来
    if not client_transaction.empty:
        net_transaction = client_transaction.groupby(['tradingDay', 'transaction']).apply(lambda x:
                                                                                          (x['transaction'] * x[
                                                                                              'amount']).sum())
        net_transaction = net_transaction.reset_index()
        net_transaction = net_transaction.rename(columns={0: 'amount'})

        net_buy_dates = net_transaction[net_transaction['amount'] > 0].tradingDay.tolist()  # 申购日期
        net_sell_dates = net_transaction[net_transaction['amount'] < 0].tradingDay.tolist()  # 赎回日期

        start_date = pd.to_datetime(start_date)
        if len(net_buy_dates) > 0:
            net_buy_dates = [x.strftime('%Y-%m-%d') for x in net_buy_dates if x >= start_date]
            net_sell_dates = [x.strftime('%Y-%m-%d') for x in net_sell_dates if x >= start_date]
            # 应前端要求将日期转换为str格式
    else:
        net_buy_dates = list()
        net_sell_dates = list()

    fund_return_and_transaction = {'fund_performance': fund_performance,
                                   'net_buy_dates': net_buy_dates,
                                   'net_sell_dates': net_sell_dates}
    return fund_return_and_transaction


# %%
# =============================================================================
#                   	   计算客户持有的单只基金累计盈亏
# =============================================================================
def cal_single_fund_cum_income(request_id, type, user_id, client_id, fund_innercode, dividend_reinvest=False):
    """
    客户持有的单只基金累计盈亏接口
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_innercode

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    fund_secucode = get_fund_secucodes([fund_innercode])
    fund_secucode = fund_secucode['SecuCode'].iloc[0][0:6]
    cum_income = cumulative_profit(user_id, client_id, fund_secucode, dividend_reinvest)
    cum_income = cum_income[['EndDate', 'cum_profit']]
    cum_income = cum_income.rename(columns={'EndDate': 'tradingDay',
                                            'cum_profit': 'net_income'})
    cum_income = cum_income.sort_values(by='tradingDay')

    return cum_income


def calculate_consecutive_return(merged, fund_type):
    """
    若当天发生份额变化，当天的收益率按照份额变化前的金额进行计算
    Parameters
    ----------
    merged
    fund_type

    Returns
    -------

    """

    merged['lagged_cum_amount'] = merged['cum_amount'].shift()  # 上一交易日的持仓份额
    if fund_type.third_class_code.values[0] not in [131010, 124010]:  # 非货币市场基金和短期理财债券基金基金
        merged['lagged_UnitNV'] = merged['UnitNV'].shift()  # 对应上一交易日的净值
        merged['daily_profit'] = merged['lagged_cum_amount'] * (merged['AFSplitRatio'] * merged[
            'UnitNV'] - merged['lagged_UnitNV'] + merged['dividend'])
        # 日收益 = 份额 * (拆分比例 * 单位净值 + 分红 - 上一日净值)
        # 因为拆分后，单位净值会调整，所以在当天单位净值需要乘以拆分比例，否则收益计算不准确
        merged['last_holding_position'] = merged['lagged_cum_amount'] * merged['lagged_UnitNV']
        merged['daily_dividend'] = merged['lagged_cum_amount'] * merged['dividend']
        # last_holding_position为上一交易日的持仓金额
    else:
        merged['daily_profit'] = merged['lagged_cum_amount'] / 10000 * merged['DailyProfit']
        merged['last_holding_position'] = merged['lagged_cum_amount']
        merged['daily_dividend'] = merged['lagged_cum_amount'] * merged['dividend']
    merged['last_holding_position'].fillna(0, inplace=True)
    merged['daily_profit'].fillna(0, inplace=True)
    merged['daily_return'] = np.log(1 + merged['daily_profit'] / merged['last_holding_position'])
    merged['cum_profit'] = merged['daily_profit'].cumsum()
    merged['daily_return'].fillna(0, inplace=True)
    merged['cum_return'] = merged['daily_return'].cumsum()
    merged['cum_dividend'] = merged['daily_dividend'].cumsum()
    return merged


def cumulative_profit(user_id, client_id, SecuCode, dividend_reinvest):
    """
    计算该用户该客户该基金自第一笔交易以来的累计盈亏，本函数将用于单只基金的累计盈亏、单只基金的持仓收益走势、客户多基金累计盈亏等计算。
    Parameters
    ----------
    user_id
    client_id
    SecuCode

    Returns
    -------

    """
    fund_innercode = get_fund_innercodes([SecuCode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, SecuCode, today,
                                                     dividend_reinvest).sort_values('tradingDay')
    # 获取该客户对该基金的历史交易数据
    client_transaction = get_net_transaction_by_dates(client_transaction)
    if len(client_transaction) == 0:
        return pd.DataFrame(columns=['user_id', 'client_id', 'InnerCode', 'EndDate', 'UnitNV', 'cum_amount', 'cum_dividend',
                     'daily_profit', 'cum_profit', 'daily_return', 'cum_return', 'last_holding_position'])

    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    InnerCode = client_transaction.innercode.tolist()[0]

    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    if dividend_reinvest == 0:
        dividend = get_dividends(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的分红信息
    else:
        dividend = client_transaction[client_transaction['reinvest_shares'] == 1]
        dividend['dividend_amount'] = dividend['costNV'] * dividend['pure']
        dividend = dividend[['innercode', 'tradingDay', 'dividend_amount']]
        dividend['ExRightDate'] = dividend['tradingDay']
        dividend = dividend.rename(columns={'innercode': 'InnerCode', 'tradingDay': 'ReinvestDay', 'dividend_amount': 'ActualRatioAfterTax'})
    #     dividend = pd.DataFrame(columns=['InnerCode', 'ExRightDate', 'ReinvestDay', 'ActualRatioAfterTax'])
    fund_type = get_fund_type_by_updatetime(InnerCode)  # 获取该基金的基金类型

    split_all = get_splits(fund_innercodes, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据

    nv_d = pd.merge(unit_net, dividend, how='left',
                    left_on=['InnerCode', 'EndDate'], right_on=['InnerCode', 'ExRightDate'])

    df_for_split = adjust_transaction_amount_by_split(client_transaction, nv_d, split_all)
    merged = pd.merge(nv_d, df_for_split[['EndDate', 'cum_amount']],
                      how='inner', on='EndDate')
    merged['ActualRatioAfterTax'] = merged['ActualRatioAfterTax'].fillna(0)
    if dividend_reinvest == 0:
        merged['dividend'] = merged['ActualRatioAfterTax'] / 10  # ActualRatioAfterTax指每10份的分红，dividend为每份的分红
    else:
        merged['dividend'] = merged['ActualRatioAfterTax']/merged['cum_amount'].shift(1)
    if not split_all.empty:
        split_all = split_all.sort_values(by='ActualSplitDay')
        merged = merged.sort_values(by='EndDate')
        approximate = pd.merge_asof(split_all, merged, right_on='EndDate', left_on='ActualSplitDay',
                                    by='InnerCode', direction='forward')
        # 这里用到了merge_asof函数，按照merged大于等于split_all的最近1个日期进行合并。因为ActualSplitDay有可能是非交易日。
        merged = pd.merge(merged, approximate[['EndDate', 'AFSplitRatio']], how='left', on='EndDate')
        merged['AFSplitRatio'].fillna(1, inplace=True)

    else:
        merged['AFSplitRatio'] = 1

    merged['AFSplitRatio'].fillna(1, inplace=True)  # 将非拆分日的拆分比例填为1
    merged = calculate_consecutive_return(merged, fund_type)
    merged['user_id'] = user_id
    merged['client_id'] = client_id
    result = merged[['user_id', 'client_id', 'InnerCode', 'EndDate', 'UnitNV', 'cum_amount', 'cum_dividend',
                     'daily_profit', 'cum_profit', 'daily_return', 'cum_return', 'last_holding_position']].copy()
    result['EndDate'] = pd.to_datetime(result['EndDate'])

    return result


# %%
# =============================================================================
#                   	   计算客户持有的单只基金累计盈亏
# =============================================================================
def calculate_cumulative_profit_by_codes(user_id, client_id, code_list, dividend_reinvest):
    """
    计算客户持有的单只基金的累计盈亏
    Parameters
    ----------
    user_id
    client_id
    code_list

    Returns
    -------

    """
    # cumulative = cumulative_profit(user_id, client_id, code_list[0])  # 获取最早交易的基金的累计盈亏
    #
    # cum_profit = cumulative[['EndDate', 'cum_profit']]  # 获得日期列和累计收益列
    # cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code_list[0])}, inplace=True)
    # # 以cum_profit_xxxxxx的形式命名对应基金的累计收益列
    merged_profit = list()
    # # merged_profit = pd.DataFrame(cum_profit)
    # merged_profit.append(cum_profit)
    # last_position = cumulative[['EndDate', 'last_holding_position']]  # 获得日期列和上一日的持仓金额
    # last_position.rename(columns={'last_holding_position': 'last_position_' + str(code_list[0])}, inplace=True)
    merged_position = list()
    # merged_position.append(last_position)
    # merged_position = pd.DataFrame(last_position)
    # 以last_position_xxxxxx的形式命名对应基金的上一日的持仓金额列
    dividend_all = list()
    # dividend_0 = cumulative['cum_dividend'].iloc[-1]
    # dividend_all.append(dividend_0)
    for code in code_list:
        # 循环获取其余基金的累计盈亏，上一日持仓金额，与merged_profit和merged_position进行合并
        cumulative = cumulative_profit(user_id, client_id, code, dividend_reinvest)
        if len(cumulative) == 0:
            continue

        cum_profit = cumulative[['EndDate', 'cum_profit']]
        cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code)}, inplace=True)
        # merged_profit = pd.merge(merged_profit, cum_profit, how='outer', on='EndDate')
        merged_profit.append(cum_profit)
        last_position = cumulative[['EndDate', 'last_holding_position']]
        last_position.rename(columns={'last_holding_position': 'last_position_' + str(code)}, inplace=True)
        merged_position.append(last_position)
        # merged_position = pd.merge(merged_position, last_position, how='outer', on='EndDate')
        dividend_i = cumulative['cum_dividend'].iloc[-1]
        dividend_all.append(dividend_i)
    total_dividend = np.array(dividend_all).sum()
    # merged_profit = pd.concat(merged_profit, ignore_index=True, sort=False)
    merged_profit = reduce(lambda left, right: pd.merge(left, right,
                                                        on=['EndDate'], how='outer'), merged_profit)
    # merged_position = pd.concat(merged_position, ignore_index=True, sort=False)
    merged_position = reduce(lambda left, right: pd.merge(left, right,
                                                          on=['EndDate'], how='outer'), merged_position)
    return merged_profit, merged_position, total_dividend


def calculate_daily_profit_by_codes(user_id, client_id, code_list, dividend_reinvest):
    """
    计算客户持有的单只基金的每日盈亏
    Parameters
    ----------
    user_id
    client_id
    code_list

    Returns
    -------

    """
    cumulative = cumulative_profit(user_id, client_id, code_list[0], dividend_reinvest)  # 获取最早交易的基金的累计盈亏

    daily_profit = cumulative[['EndDate', 'daily_profit']]  # 获得日期列和累计收益列
    daily_profit.rename(columns={'daily_profit': code_list[0]}, inplace=True)
    # 以cum_profit_xxxxxx的形式命名对应基金的累计收益列
    merged_profit = pd.DataFrame(daily_profit)

    for code in code_list[1:]:
        # 循环获取其余基金的累计盈亏，上一日持仓金额，与merged_profit和merged_position进行合并
        cumulative = cumulative_profit(user_id, client_id, code, dividend_reinvest)

        daily_profit = cumulative[['EndDate', 'daily_profit']]
        daily_profit.rename(columns={'daily_profit': code}, inplace=True)
        merged_profit = pd.merge(merged_profit, daily_profit, how='outer', on='EndDate')

    return merged_profit


def total_profit(user_id, client_id, dividend_reinvest):
    """
    计算单个客户自第一笔交易以来每日的盈亏、累计盈亏、收益率、累计收益率。计算过程中需要逐个基金计算累计盈亏和持仓金额
    Parameters
    ----------
    user_id
    client_id

    Returns
    -------

    """

    today = str(dt.date.today())  # date格式query出错，只能str
    client_all_transaction = get_client_all_transaction(user_id, client_id, today, dividend_reinvest).sort_values(
        'tradingDay')
    # 获取该用户该客户所有有效交易数据，并按交易日期排序
    if client_all_transaction.empty:
        # 若没有进行过任何交易，返回空df，防止新建的客户页面报错
        return pd.DataFrame()
    code_list = client_all_transaction['secuCode'].unique().tolist()  # 获取交易过的基金的SecuCode的list

    merged_profit, merged_position, total_dividend = calculate_cumulative_profit_by_codes(user_id, client_id, code_list,
                                                                                          dividend_reinvest)

    merged_profit.sort_values('EndDate', inplace=True)
    merged_profit.fillna(method='ffill', inplace=True)
    merged_profit.fillna(0, inplace=True)
    merged_profit['sum_cum_profit'] = merged_profit.sum(axis=1)  # 得到各基金每日的累计盈亏合计

    merged_position.sort_values('EndDate', inplace=True)
    merged_position.fillna(method='ffill', inplace=True)
    merged_position.fillna(0, inplace=True)
    merged_position['sum_last_position'] = merged_position.sum(axis=1)  # 得到各基金每日的上一日持仓金额合计

    merged = pd.merge(merged_profit[['EndDate', 'sum_cum_profit']],
                      merged_position[['EndDate', 'sum_last_position']],
                      how='outer', on='EndDate')
    merged['sum_last_profit'] = merged['sum_cum_profit'].diff()  # 计算每日的持仓盈亏
    merged['sum_last_return'] = merged['sum_last_profit'] / merged['sum_last_position']  # 计算每日的持仓收益率
    merged['sum_last_return'].fillna(0, inplace=True)
    merged['sum_last_profit'].fillna(0, inplace=True)
    merged['sum_cum_return'] = (1 + merged['sum_last_return']).cumprod() - 1  # 计算累计收益率

    return merged, total_dividend


# %%
# =============================================================================
#                   	        客户业绩走势的时段
# =============================================================================
def get_client_holding_period(request_id, type, user_id, client_id, dividend_reinvest=False):
    """

    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_holding = get_client_current_holding(user_id, client_id, dividend_reinvest)
    client_transaction = get_client_transaction_all(user_id, client_id, dividend_reinvest)  # 获取该用户该客户的所有历史交易
    if not client_transaction.empty:
        # 20251031： 修改bug  7520 组合分析--持仓分析，右侧的时序图对于建仓日当天的数据需要正常展示
        # start_date = client_transaction.tradingDay.min() + relativedelta(days=1)
        start_date = client_transaction.tradingDay.min()

        if client_holding.empty:
            end_date = pd.to_datetime(dt.date.today())
        else:
            end_date = client_holding['EndDate'].max()
        if start_date > end_date:
            return pd.DataFrame()
        year_start = pd.to_datetime(dt.datetime(end_date.year, 1, 1, 0, 0))
        year_start = max(year_start, start_date)
        one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
        three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
        six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
        one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
        three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
        five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
        # 20240515 增加近7年、近10年
        seven_years = max(end_date + relativedelta(years=-7) + relativedelta(days=1), start_date)
        ten_years = max(end_date + relativedelta(years=-10) + relativedelta(days=1), start_date)
        fund_periods = pd.DataFrame({
            'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                            'one_year', 'three_years', 'five_years', 'seven_years', 'ten_years'],
            'start_date': [start_date, year_start, one_month, three_month, six_month,
                           one_year, three_years, five_years, seven_years, ten_years],
            'end_date': [end_date] * 10})
    else:
        fund_periods = pd.DataFrame()  # 防止客户未进行任何交易时接口报错

    return fund_periods


# %%
# =============================================================================
#               计算客户交易过的所有基金总计的累计收益走势和累计收益率走势
# =============================================================================
def get_client_holding_cumulative_return(request_id, type, user_id, client_id,
                                         index_code, start_date, end_date, dividend_reinvest=False):
    """
    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    index_code
    start_date
    end_date
    dividend_reinvest

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    cum_income, total_dividend = total_profit(user_id, client_id, dividend_reinvest)  # 客户每日的盈亏、收益率
    last_tradingday = get_last_tradingday_before_date(start_date)
    result = cal_client_cumulative_return(index_code, last_tradingday, end_date, cum_income)
    # if not result.empty:
    #     cum_income = cum_income.rename(columns={'EndDate': 'tradingDay', 'sum_cum_profit': 'net_income'})
    #     cum_income = cum_income[['tradingDay', 'net_income']]

    return result


def get_page_index_cumulative_return(request_id, type):
    """
    计算匿名首页门户的主动基金指数、养老金指数、年金指数的所选时段的累计收益率走势。
    Parameters
    ----------
    request_id
    type
    index_codes
    start_date
    end_date
    -------
    """
    index_codes = ['CN6070', 'CN6071', 'CN6072', '000300', 'H11001', 'CN6118', 'CN6117', 'CN6116',
                   'CN6115', 'CN6114', 'CN6113']
    end_date = pd.to_datetime(date.today())
    start_date = pd.to_datetime(end_date.replace(year=end_date.year - 3))

    def cal_index_cumulative_return(index_codes, start_date, end_date):
        index_price = get_index_combo_price(index_codes, start_date, end_date)
        index_price_start = pd.DataFrame()
        if not index_price.empty:
            index_price['index_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
            index_price['tradingday'] = pd.to_datetime(index_price['tradingday'])
        else:
            index_price = pd.DataFrame(columns=['tradingday', 'close', 'index_return'])
        index_price = index_price[(index_price['tradingday'] > start_date) & (index_price['tradingday'] <= end_date)]
        index_price = index_price.sort_values(by='tradingday')
        index_price = index_price.fillna(0)
        for index_code in index_codes:
            index_price_start = index_price_start.append({'index_code': index_code, 'index_return': 0,
                                                          'tradingday': start_date}, ignore_index=True)
        index_price = index_price_start.append(index_price)
        index_price['index_cum_return'] = np.exp(index_price.groupby('index_code')['index_return'].cumsum()) - 1
        index_price = index_price[['index_code', 'tradingday', 'index_cum_return']].sort_values('tradingday').reset_index(drop=True)
        return index_price

    def get_index_combo_price(index_code, start_date, end_date):
        query = """
        SELECT index_code, end_date as tradingday, close
        FROM index_daily_quote
        WHERE index_code in ('{index_code}')
        AND end_date >= '{start_date}'
        AND end_date <= '{end_date}'
        order by index_code, end_date asc
        """.format(index_code="', '".join(index_code), start_date=start_date,
                   end_date=end_date)
        index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        index_price_period = index_price_period.reset_index(level=0, drop=True)
        return index_price_period

    last_tradingday = get_last_tradingday_before_date(start_date)

    result = cal_index_cumulative_return(index_codes, last_tradingday, end_date)

    return result


def cal_client_cumulative_return(index_code, start_date, end_date, cum_income):
    """
    通过客户所有历史每日盈亏、收益率数据，计算在所选时段的累计收益率、动态回撤、累计盈亏、以及收益风险指标。

    Parameters
    ----------
    index_code
    start_date
    end_date
    cum_income

    Returns
    -------

    """
    if len(cum_income) >= 2:
        client_daily_return = cum_income[['EndDate', 'sum_last_return']]
        client_daily_return = client_daily_return.rename(columns={'EndDate': 'tradingDay',
                                                                  'sum_last_return': 'client_return'})
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        if not index_price.empty:
            index_price['index_return'] = index_price['close'] / index_price['close'].shift(1) - 1
            index_price = index_price.rename(columns={'EndDate': 'tradingDay'})
            index_price['tradingDay'] = pd.to_datetime(index_price['tradingDay'])
        else:
            index_price = pd.DataFrame(columns=['tradingDay', 'close', 'index_return'])
        index_price = index_price[(index_price['tradingDay'] > start_date) & (index_price['tradingDay'] <= end_date)]
        client_daily_return = client_daily_return[(client_daily_return['tradingDay'] > start_date)
                                                  & (client_daily_return['tradingDay'] <= end_date)]
        client_return = pd.merge(index_price[['tradingDay', 'index_return']],
                                 client_daily_return, on='tradingDay', how='outer')
        client_return = client_return.sort_values(by='tradingDay')
        client_return = client_return.fillna(0)
        # client_return.loc[client_return['tradingDay'] == client_return['tradingDay'].min(), 'index_return'] = 0
        # client_return.loc[client_return['tradingDay'] == client_return['tradingDay'].min(), 'client_return'] = 0
        # 以下模块计算客户、指数的收益风险指标
        ind = client_return.copy()
        ind = ind.rename(columns={'tradingDay': 'EndDate'})
        return_and_risk_indicators = calculate_indicators_by_portfolio_return(ind)
        client_return_start = pd.DataFrame(data=0, columns=['index_return', 'client_return'], index=[start_date])
        client_return_start.index.name = 'tradingDay'
        client_return_start = client_return_start.reset_index()
        client_return = client_return_start.append(client_return)
        # 以下模块计算客户、指数的动态回撤
        underwater = calculate_client_dynamic_drawdown(client_return)
        # 以下模块计算客户、指数的累计收益率
        client_return['index_cum_return'] = (1 + client_return['index_return']).cumprod() - 1
        client_return['client_cum_return'] = (1 + client_return['client_return']).cumprod() - 1
        client_return = client_return[['tradingDay', 'index_cum_return', 'client_cum_return']]

        # 以下模块计算客户在所选时段的累计收益
        cum_profit = cum_income[['EndDate', 'sum_last_profit']]
        cum_profit = cum_profit[(cum_profit['EndDate'] >= start_date) &
                                (cum_profit['EndDate'] <= end_date)]
        cum_profit['sum_last_profit'] = cum_profit['sum_last_profit'].cumsum()
        cum_profit = cum_profit.rename(columns={'EndDate': 'tradingDay', 'sum_last_profit': 'net_income'})

        result = {'client_return': client_return,
                  'client_drawdown': underwater,
                  'client_cum_profit': cum_profit,
                  'return_and_risk_indicators': return_and_risk_indicators}
    else:
        result = pd.DataFrame()

    return result


def calculate_client_dynamic_drawdown(client_return):
    """
    计算客户和基准的动态回撤走势
    Parameters
    ----------
    client_return

    Returns
    -------

    """
    gr = client_return.copy()
    gr[['index_return', 'client_return']] = np.log(gr[['index_return', 'client_return']] + 1)
    gr = gr.set_index('tradingDay')
    gr = gr.dropna(axis=0, how='any')
    running_max = np.maximum.accumulate(gr.cumsum())
    underwater = gr.cumsum() - running_max
    underwater = np.exp(underwater) - 1
    underwater = underwater.reset_index()
    underwater = underwater.rename(columns=dict(zip(['index_return', 'client_return'],
                                                    ['index_drawdown', 'client_drawdown'])))
    return underwater


# %%
# =============================================================================
#                   每日定时更新所有用户所有客户当前持仓的收益
# =============================================================================
def update_all_clients_holding_revenue(request_id, type):
    """
    按照用户、客户循环更新当前持仓的收益。不通过上一日的持仓数据增量更新收益的原因是基金的
    分红、拆分等信息的录入有可能会有较长时间的滞后。此方法虽然效率不是最高，但是计算结果
    最准确。

    Parameters
    ----------
    request_id
    type

    Returns
    -------

    """
    clients_all_funds = get_clients_all_funds()  # 获取所有status = 'active'的用户、客户、基金
    clients_all_funds = clients_all_funds.drop_duplicates(subset=['client_id', 'user_id', 'SecuCode'], keep='first')
    clients_all_funds = clients_all_funds.reset_index(level=0, drop=True)
    length = len(clients_all_funds)
    for i in np.arange(length):
        logger.info('i: %s' % i)
        user_id = clients_all_funds['user_id'].iloc[i]
        client_id = clients_all_funds['client_id'].iloc[i]
        logger.info('client_id: %s' % client_id)
        fund_innercode = clients_all_funds['InnerCode'].iloc[i]
        fund_secucode = clients_all_funds['SecuCode'].iloc[i]
        fund_type = get_fund_type_by_updatetime(fund_innercode)
        # if_success = update_client_holding_by_code_and_quarter(user_id, client_id, fund_secucode)
        if not fund_type.empty:
            logger.info('secucode: %s' % fund_secucode)
            logger.info('innercode %s' % fund_innercode)
            if_success = update_client_holding_revenue(request_id, type, user_id, client_id, fund_innercode,
                                                       fund_secucode)
        # 直接调用申购赎回时用于更新基金持仓收益的接口"update_client_holding_revenue"

    # 20231201 增加字段：HoldingWeight 持仓权重=持仓金额/总持仓金额
    update_client_holding_weight()
    logger.info(f'update_client_holding_weight finish')

    #20231220 定时任务-组合策略调仓前后权重
    update_adjust_weight()
    logger.info(f'update_adjust_weight finish')

    return {'success'}


# 更新持仓权重 HoldingWeight
def update_client_holding_weight():
    logger.info(f'update_client_holding_weight ...')

    query = """
           select user_id, client_id, InnerCode, holding_balance, dividend_reinvest
           from client_holding_summary
           where status = 'active'
           """
    conn = DbUtil.get_conn('zhijunfund')
    df = pd.read_sql(query, conn)
    df = df.drop_duplicates()
    logger.info(f'[active] client_holding_summary: {len(df)}')

    df['sum'] = df.groupby(['user_id', 'client_id', 'dividend_reinvest'])['holding_balance'].transform('sum')
    df['HoldingWeight'] = df['holding_balance'] / df['sum']

    # 更新数据库
    conn.autocommit(False)
    cursor = conn.cursor()
    try:
        for idx, row in df.iterrows():
            user_id = row['user_id']
            client_id = row['client_id']
            inner_code = row['InnerCode']
            dividend_reinvest = row['dividend_reinvest']
            weight = row['HoldingWeight']
            sql = f'''update client_holding_summary set HoldingWeight = %s
                      where user_id = %s and client_id = %s and InnerCode = '%s' and status = 'active' 
                        and dividend_reinvest = %s
            ''' % (weight, user_id, client_id, inner_code, dividend_reinvest)
            cursor.execute(sql)
        conn.commit()
        logger.info(f'update_client_holding_weight done')
    except Exception as e:
        logger.error(f'update_client_holding_weight error: {e}')
        conn.rollback()
        return 0
    finally:
        cursor.close()


# 增加持仓权重字段
def add_client_holding_weight(df):
    if not df.empty and len(df) > 0:
        df['sum'] = df.groupby(['user_id', 'client_id', 'dividend_reinvest'])['holding_balance'].transform('sum')
        df['HoldingWeight'] = df['holding_balance'] / df['sum']
        del df['sum']
    return df


# 定时任务-组合策略调仓前后权重  update_all_clients_holding_revenue是凌晨1点和下午4点
def update_adjust_weight():
    logger.info(f'update_adjust_weight .........')
    tn = 'SHZQ_FundPortfolio_Weight'

    engine = DbUtil.get_engine('jywinnet')
    sql = f'''select create_user as user_id, client_id 
              from zhijunfund.t_sys_client 
              where create_user is not null
    '''
    df_client = pd.read_sql(sql, engine)
    df_client = df_client.drop_duplicates()
    logger.info(f'df_client: {len(df_client)}')

    # 循环组合
    for user_id, client_id in zip(df_client['user_id'], df_client['client_id']):
        logger.info(f'user_id: {user_id}  client_id: {client_id} -----------')
        # 获取有交易记录但调仓权重表中无对应日期数据的交易明细
        sql = f'''select max(EndDate) as EndDate from {tn} where PortfolioID={client_id} '''
        df_weight = pd.read_sql(sql, engine)
        df_weight['EndDate'] = df_weight['EndDate'].astype(str).str[:10]
        if len(df_weight) > 0:
            end_date_weight = df_weight['EndDate'].iloc[0]  # 增量补充
        else:
            end_date_weight = None  # 无数据，则全量补充

        sql = f'''select tradingDay from zhijunfund.client_transaction 
                  where create_user = {user_id} and client_id = {client_id} and status = 'new'
        '''
        df_transaction = pd.read_sql(sql, engine)
        df_transaction['tradingDay'] = df_transaction['tradingDay'].astype(str).str[:10]
        if end_date_weight is not None:
            df_transaction = df_transaction[df_transaction['tradingDay'] > end_date_weight]

        adjust_days = df_transaction['tradingDay'].drop_duplicates().sort_values(ascending=True)
        logger.info(f'adjust_days: {len(adjust_days)}')

        # 获取持仓数据 client_holding_summary
        sql = f'''select client_id, SecuCode, InnerCode, EndDate, UnitNV, holding_balance, dividend_reinvest
                  from zhijunfund.client_holding_summary
                  where user_id={user_id} and client_id={client_id}
        '''
        df_holding_summary = pd.read_sql(sql, engine)
        df_holding_summary['EndDate'] = df_holding_summary['EndDate'].astype(str).str[:10]
        logger.info(f'df_holding_summary: {len(df_holding_summary)}')

        df_list = []
        dividend_reinvests = [0, 1]
        for dividend_reinvest in dividend_reinvests:
            for adjust_day in adjust_days:  # 循环调仓日
                # 查询调仓后持有的基金
                df_after = df_holding_summary[(df_holding_summary['EndDate'] == adjust_day) &
                                             (df_holding_summary['dividend_reinvest'] == dividend_reinvest) &
                                             (df_holding_summary['holding_balance'] > 0)]
                df_after = df_after.drop_duplicates()
                if df_after.empty:
                    continue

                sum = df_after['holding_balance'].sum()
                df_after['WeightAfter'] = round(df_after['holding_balance'] / sum, 4)
                df = df_after[['client_id', 'EndDate', 'SecuCode', 'InnerCode', 'WeightAfter', 'dividend_reinvest']]

                # 查询调仓前的基金
                day_before = df_holding_summary[df_holding_summary['EndDate'] < adjust_day]['EndDate'].max()
                if pd.isna(day_before):
                    df['WeightBefore'] = 0
                else:
                    df_before = df_holding_summary[(df_holding_summary['EndDate'] == day_before) &
                                                 (df_holding_summary['dividend_reinvest'] == dividend_reinvest) &
                                                 (df_holding_summary['holding_balance'] > 0)]
                    df_before = df_before.drop_duplicates()
                    if df_before.empty:
                        df['WeightBefore'] = 0
                    else:
                        sum = df_before['holding_balance'].sum()
                        df_before['WeightBefore'] = round(df_before['holding_balance'] / sum, 4)
                        df = df.join(df_before[['SecuCode', 'WeightBefore']].set_index('SecuCode'), on='SecuCode')

                df_list.append(df)

        if len(df_list) > 0:
            df_result = pd.concat(df_list, ignore_index=True)
            df_result = df_result.rename(columns={'client_id': 'PortfolioID', 'dividend_reinvest': 'IfReinvest'})
            # 该组合数据入库
            logger.info(f'[client: {client_id}] df_result: {len(df_result)}')
            df_result.to_sql(tn, DbUtil.get_engine('jywinnet'), if_exists='append', index=False)
        else:
            logger.info(f'[client: {client_id}] adjust_data not found')


# %%
# =============================================================================
#                               客户当前的持仓配置
# =============================================================================
def get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest=False):
    """
    计算客户当前持仓的大类资产分布
    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_current_holding(user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding.InnerCode.tolist()
        fund_types = get_fund_type(fund_innercodes)
        fund_info = get_fund_secucodes(fund_innercodes)
        client_current_holding = pd.merge(client_current_holding, fund_types[['InnerCode', 'first_class_type']],
                                          on='InnerCode', how='left')
        client_current_holding = pd.merge(client_current_holding, fund_info[['InnerCode', 'SecuAbbr']],
                                          on='InnerCode', how='left')
        client_current_holding['weight'] = client_current_holding['holding_balance'] / \
                                           client_current_holding['holding_balance'].sum()
        client_current_holding = client_current_holding.sort_values(by='weight', ascending=False)
        return client_current_holding
    else:
        return pd.DataFrame()


# %%
# =============================================================================
#         计算客户交易过的所有基金总计的累计收益的收益分解
# =============================================================================
# 20240802 改为异步调用
def calculate_client_return_decomposition(request_id, type, user_id, client_id, start_date, end_date, dividend_reinvest):
    """
    把所选时段内客户盈亏分解到单只基金上，并按照基金类型、基金收益正负进行归集合并
    """
    logger.info(f'start calculate_client_return_decomposition')
    logger.info(f'request_id: {request_id}')
    result = {}  # 异步处理必须返回字典类型

    try:
        today = str(dt.date.today())  # date格式query出错，只能str
        client_all_transaction = get_client_all_transaction(user_id, client_id, today, dividend_reinvest).sort_values(
            'tradingDay')
        # 获取该用户该客户所有有效交易数据，并按交易日期排序
        if client_all_transaction.empty:
            # 若没有进行过任何交易，返回空df，防止新建的客户页面报错
            return pd.DataFrame()
        code_list = client_all_transaction['secuCode'].unique().tolist()  # 获取交易过的基金的SecuCode的list

        merged_profit = calculate_daily_profit_by_codes(user_id, client_id, code_list, dividend_reinvest)
        merged_profit = merged_profit.sort_values(by='EndDate')
        merged_profit.fillna(0, inplace=True)
        merged_profit = merged_profit[(merged_profit['EndDate'] >= start_date) & (merged_profit['EndDate'] <= end_date)]
        merged_profit = merged_profit.dropna(subset=['EndDate'])
        end_date = merged_profit['EndDate'].iloc[-1]
        start_date = merged_profit['EndDate'].iloc[0]
        merged_profit = merged_profit.set_index('EndDate')
        cum_profit = merged_profit.cumsum().iloc[[-1]]
        total_profit = cum_profit.sum(axis=1).values[0]
        cum_profit = cum_profit.T.reset_index()
        cum_profit = cum_profit.rename(columns={'index': 'SecuCode', end_date: 'cum_profit'})
        fund_secucodes = cum_profit['SecuCode'].tolist()
        fund_type = get_fund_type_by_codes(fund_secucodes)
        fund_name = get_fund_innercodes(fund_secucodes)
        client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)

        profit_decomposition = pd.merge(cum_profit, fund_type, on='SecuCode', how='left')
        profit_decomposition = pd.merge(profit_decomposition, fund_name, on='SecuCode', how='left')
        if client_current_holding.empty:
            client_current_holding = pd.DataFrame(columns=['SecuCode', 'holding_cost', 'weight'])
        profit_decomposition = pd.merge(profit_decomposition,
                                        client_current_holding[['SecuCode', 'holding_cost', 'weight']],
                                        on='SecuCode', how='left')
        profit_decomposition['profit_contribution'] = profit_decomposition['cum_profit'] / (
            profit_decomposition['holding_cost'].sum())
        profit_decomposition_by_type = adjust_profit_decomposition_for_fund_type(profit_decomposition)
        profit_decomposition_by_gain_and_loss = adjust_profit_decomposition_for_gain_and_loss(profit_decomposition)

        profit_decomposition_by_group = {'profit_decomposition_by_type': profit_decomposition_by_type,
                                         'profit_decomposition_by_gain_and_loss': profit_decomposition_by_gain_and_loss
                                         }
        logger.info(f'profit_decomposition_by_group: {len(profit_decomposition_by_group)}')
        result['data'] = profit_decomposition_by_group
        result['code'] = 0

    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        result['code'] = 1
        result['error_message'] = f'TaskId {request_id}: Exception {e}'

    logger.info(f'calculate_client_return_decomposition finish')

    return result


def adjust_profit_decomposition_for_fund_type(profit_decomposition):
    profit_decomposition_by_type = profit_decomposition.groupby('FundType').sum(). \
        sort_values(by='cum_profit', ascending=False)
    fund_type_list = profit_decomposition_by_type.index.tolist()
    profit_decomposition.FundType = profit_decomposition.FundType.astype('category')
    profit_decomposition.FundType.cat.set_categories(fund_type_list, inplace=True)
    profit_decomposition = profit_decomposition.sort_values(['FundType', 'cum_profit'], ascending=[True, False])
    profit_decomposition_by_type = profit_decomposition_by_type.reset_index()
    full_column_list = ['FundType', 'cum_profit', 'InnerCode', 'holding_cost', 'weight', 'profit_contribution']
    df_column_list = profit_decomposition_by_type.columns.tolist()
    columns_diff = np.setdiff1d(full_column_list, df_column_list)
    if len(columns_diff) > 0:
        for ind in columns_diff:
            profit_decomposition_by_type[ind] = np.nan

    profit_decomposition_by_type = {'profit_decomposition_by_type': profit_decomposition_by_type,
                                    'profit_decomposition_by_fund': profit_decomposition}

    return profit_decomposition_by_type


def adjust_profit_decomposition_for_gain_and_loss(profit_decomposition):
    profit_decomposition_by_gain = pd.DataFrame(profit_decomposition[profit_decomposition['cum_profit'] > 0].
                                                sum()).T.reset_index()[
        ['holding_cost', 'weight', 'profit_contribution', 'cum_profit']]
    profit_decomposition_by_gain['group_type'] = 'gain'
    profit_decomposition_by_loss = pd.DataFrame(profit_decomposition[profit_decomposition['cum_profit'] < 0].
                                                sum()).T.reset_index()[
        ['holding_cost', 'weight', 'profit_contribution', 'cum_profit']]
    profit_decomposition_by_loss['group_type'] = 'loss'
    profit_decomposition_by_gain_and_loss = profit_decomposition_by_gain.append(profit_decomposition_by_loss)

    profit_decomposition_by_fund_gain = profit_decomposition[profit_decomposition['cum_profit'] > 0]. \
        sort_values(by='cum_profit', ascending=False)
    profit_decomposition_by_fund_gain['group_type'] = 'gain'
    profit_decomposition_by_fund_loss = profit_decomposition[profit_decomposition['cum_profit'] < 0]. \
        sort_values(by='cum_profit')
    profit_decomposition_by_fund_loss['group_type'] = 'loss'
    profit_decomposition = profit_decomposition_by_fund_gain.append(profit_decomposition_by_fund_loss)

    profit_decomposition_by_gain_and_loss = {
        'profit_decomposition_by_gain_and_loss': profit_decomposition_by_gain_and_loss,
        'profit_decomposition_by_fund': profit_decomposition}

    return profit_decomposition_by_gain_and_loss


# %%
# =============================================================================
#         计算客户当前持仓基金的收益风险指标
# =============================================================================
def calculate_client_funds_indicators(request_id, type, user_id, client_id, start_date, end_date,
                                      dividend_reinvest=False):
    """
    计算客户当前持仓基金在所选时段的收益风险指标
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    start_date
    end_date

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_current_holding(user_id, client_id, dividend_reinvest)
    if client_current_holding.empty:
        return pd.DataFrame()
    code_list = client_current_holding['SecuCode'].unique().tolist()  # 获取交易过的基金的SecuCode的list
    fund_info = get_fund_innercodes(code_list)
    return_and_risk_indicators = calculate_funds_indicators(code_list, start_date, end_date)
    if return_and_risk_indicators.empty:
        return pd.DataFrame()
    return_and_risk_indicators = pd.merge(return_and_risk_indicators, fund_info[['SecuCode', 'SecuAbbr']],
                                          on='SecuCode', how='left')
    return return_and_risk_indicators


def calculate_funds_indicators(fund_secucodes, start_date, end_date):
    index_code = '000300'
    last_tradingday = get_last_tradingday(start_date)
    start_date_last = last_tradingday['EndDate'].iloc[0]

    funds_return = optimization.get_fund_returns(fund_secucodes, start_date, end_date)
    if funds_return.empty:
        return pd.DataFrame()
    funds_return = funds_return[['TradingDay'] + fund_secucodes]
    index_price = get_index_price_from_daily_quote(index_code, start_date_last, end_date)
    index_price = get_index_return(index_price)
    index_price = index_price.rename(columns={'EndDate': 'TradingDay',
                                              'log_return': 'index_return'})
    index_return = index_price[['TradingDay', 'index_return']]
    indicators = get_return_and_risk_indicators(funds_return, index_return, fund_secucodes, fund_secucodes)
    indicators = indicators.sort_values(by='interval_return', ascending=False)
    return indicators


# %%
# =============================================================================
#         计算客户当前持仓基金的相关性
# =============================================================================
def calculate_funds_correlation(request_id, type, user_id, client_id, dividend_reinvest=False):
    """
    计算客户当前持仓基金在近1年的相关性
    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_secucodes = client_current_holding['SecuCode'].tolist()
        fund_info = get_fund_innercodes(fund_secucodes)
        end_date = dt.date.today()
        start_date = end_date + relativedelta(years=-1)
        funds_return = optimization.get_fund_returns(fund_secucodes, start_date, end_date)
        funds_return = funds_return.dropna()
        if not funds_return.empty:
            funds_return = funds_return.set_index('TradingDay')
            fund_correlations = funds_return.corr()
            fund_correlations = fund_correlations.dropna(axis=0, how='all')
            fund_correlations = fund_correlations.dropna(axis=1, how='all')
            m, n = fund_correlations.shape
            fund_correlations[:] = np.where(np.arange(m)[:, None] < np.arange(n), np.nan, fund_correlations)
            fund_correlations = fund_correlations.reset_index()
            fund_correlations = fund_correlations.rename(columns={'index': 'SecuCode'})
            fund_correlations = pd.merge(fund_correlations, fund_info[['SecuCode', 'SecuAbbr']],
                                         on='SecuCode', how='left')
        else:
            fund_correlations = pd.DataFrame()
    else:
        fund_correlations = pd.DataFrame()
    return fund_correlations


# %%
# =============================================================================
#                           计算客户当前持仓的大类资产分布
# =============================================================================
def calculate_client_asset_dist(request_id, type, user_id, client_id, dividend_reinvest=False):
    """
    计算客户当前持仓的大类资产分布
    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding['InnerCode'].tolist()
        w_list = [client_current_holding['weight'].tolist()]
        date_list = asset_for_portfolio_time_period(request_id, type, fund_innercodes)
        if len(date_list) > 0:
            end_date = date_list[0]
            result_all = asset_for_portfolio(request_id, type, fund_innercodes, w_list, end_date)
            if len(result_all) > 0:
                result_all = result_all[0]
        else:
            result_all = pd.DataFrame()
    else:
        result_all = pd.DataFrame()

    return result_all


# %%
# =============================================================================
#                           计算客户当前持仓的股票资产分布
# =============================================================================
def calculate_client_industry_dist(request_id, type, user_id, client_id, industry_standard, dividend_reinvest=False):
    """
    计算客户当前持仓的股票资产分布
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    industry_standard

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding['InnerCode'].tolist()
        w_list = [client_current_holding['weight'].tolist()]
        if industry_standard == 'zjh':
            date_list = asset_for_portfolio_time_period(request_id, type, fund_innercodes)
        else:
            date_list = asset_for_portfolio_half_year_time_period(request_id, type, fund_innercodes)
        if len(date_list) > 0:
            end_date = date_list[0]
            result_all = industry_for_portfolio(request_id, type, fund_innercodes, w_list, end_date, industry_standard)
            if len(result_all) > 0:
                result_all = result_all[0]
        else:
            result_all = pd.DataFrame()
    else:
        result_all = pd.DataFrame()

    return result_all


# %%
# =============================================================================
#                           计算客户当前持仓的前十大重仓股
# =============================================================================
def calculate_client_top10_stocks(request_id, type, user_id, client_id, dividend_reinvest=False):
    """
    计算客户当前持仓的前十大重仓股
    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding['InnerCode'].tolist()
        w_list = [client_current_holding['weight'].tolist()]
        date_list = asset_for_portfolio_time_period(request_id, type, fund_innercodes)
        if len(date_list) > 0:
            end_date = date_list[0]
            result = max_stocks_for_portfolio(request_id, type, fund_innercodes, w_list, end_date)
            data_use = result['result_all'][0]
            funds_hold_top10_all = result['funds_hold_top10_all'][0]

            result = {'result_all': data_use,
                      'funds_hold_top10_all': funds_hold_top10_all}
        else:
            result = pd.DataFrame()
    else:
        result = pd.DataFrame()

    return result


# %%
# =============================================================================
#                           计算客户当前持仓的债券资产分布
# =============================================================================
def calculate_client_bond_dist(request_id, type, user_id, client_id, dis_type, rating_type, dividend_reinvest=False):
    """
    计算客户当前持仓的债券资产分布
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    dis_type

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding['InnerCode'].tolist()
        w_list = [client_current_holding['weight'].tolist()]
        if dis_type == 'kind':
            date_list = asset_for_portfolio_time_period(request_id, type, fund_innercodes)
        else:
            date_list = asset_for_portfolio_half_year_time_period(request_id, type, fund_innercodes)
        if len(date_list) > 0:
            end_date = date_list[0]
            result_all = bonds_distribution_for_portfolio(request_id, type, fund_innercodes,
                                                          w_list, end_date, dis_type, rating_type)
            if len(result_all) > 0:
                result_all = result_all[0]
        else:
            result_all = pd.DataFrame()
    else:
        result_all = pd.DataFrame()

    return result_all


# %%
# =============================================================================
#                           计算客户当前持仓的前五大重仓债券
# =============================================================================
def calculate_client_top5_bonds(request_id, type, user_id, client_id, dividend_reinvest=False):
    """
    计算客户当前持仓的前五大重仓债券
    Parameters
    ----------
    request_id
    type
    user_id
    client_id

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    client_current_holding = get_client_holding_dist(request_id, type, user_id, client_id, dividend_reinvest)
    if not client_current_holding.empty:
        fund_innercodes = client_current_holding['InnerCode'].tolist()
        w_list = [client_current_holding['weight'].tolist()]
        date_list = asset_for_portfolio_time_period(request_id, type, fund_innercodes)
        if len(date_list) > 0:
            end_date = date_list[0]
            result = max_bonds_for_portfolio(request_id, type, fund_innercodes, w_list, end_date)
            data_use = result['result_all'][0]
            funds_hold_top5_all = result['funds_hold_top5_all'][0]

            result = {'result_all': data_use,
                      'funds_hold_top5_all': funds_hold_top5_all}
        else:
            result = pd.DataFrame()
    else:
        result = pd.DataFrame()

    return result


def redeem_judge(user_id, client_id, fund_secucode, fund_innercode, tradingDay, add):
    """
    用户选择基金、交易日期后，计算在该交易日该客户最大可赎回数量、金额（用于excel导入）

    Parameters
    ----------
    user_id
    client_id
    fund_secucode
    fund_innercode
    tradingDay
    add

    Returns
    -------

    """
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, today).sort_values('tradingDay')
    if not add.empty:
        # 判断赎回操作前是否有其余操作，加入判断过程
        transactions = pd.DataFrame(columns=client_transaction.columns)
        add = add.rename(columns={'tradingDate': 'tradingDay'}).reset_index(drop=True)
        column = ['tradingDay', 'costNV', 'transaction', 'amount']
        transactions[column] = add[column]
        client_transaction = client_transaction.append(transactions).sort_values('tradingDay')
    # 获取该客户、该只基金的在今日之前的所有历史交易，并按交易日期排序
    if len(client_transaction) == 0 or client_transaction.tradingDay.min() >= pd.Timestamp(tradingDay):
        result = 0
        money = 0
        maximum_redeem = {'money': money,
                          'sumAmount': result}
        return maximum_redeem
    on_day_sell = client_transaction.loc[(client_transaction.transaction == -1) &
                                         (client_transaction.tradingDay == tradingDay), 'amount'].sum()
    # 用户选择的日期当天已经赎回的份额
    client_transaction = get_net_transaction_by_dates(client_transaction)

    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值

    split_all = get_splits(fund_innercodes, initial, today)
    # 获取该基金自第一个交易日到今天的分拆数据，包括'拆分折算日_实际'、'拆分折算比例_复权(1:X)'
    df_for_split = adjust_transaction_amount_by_split(client_transaction, unit_net, split_all)

    cum_amount = df_for_split[['EndDate', 'cum_amount']].copy()
    before_TradingDay = cum_amount.loc[cum_amount.EndDate < tradingDay, 'EndDate'].tolist()  # 小于所选日的工作日
    if len(before_TradingDay) == 0:
        # 若在所选日之前无基金份额，则该日最多能赎回0份。
        result = 0
        money = 0
        unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
        if not unitnv.empty:
            unitnv = unitnv['UnitNV'].iloc[0]
        else:
            unitnv = np.nan
        # unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)['UnitNV'].iloc[0]
        maximum_redeem = {'money': money,
                          'sumAmount': result,
                          'unitnv': unitnv}
        return maximum_redeem

    last = before_TradingDay[-1]  # 小于所选日最后一个工作日
    split_before = split_all[(split_all.ActualSplitDay > last) & (split_all.ActualSplitDay <= tradingDay)]
    # 在小于所选日最后一个工作日，和所选日之间进行的拆分（拆分日有可能为非工作日）
    ratio_before = 1
    for r in split_before.AFSplitRatio.tolist():
        ratio_before *= r  # 将拆分比例进行累乘

    on_TradingDay = cum_amount.loc[cum_amount.EndDate == last, 'cum_amount'].values[0] * ratio_before
    # 将在小于所选日最后一个工作日的份额，乘以在小于所选日最后一个工作日和所选日之间的拆分比例的累积，得到所选日的份额

    split_after = split_all[split_all.ActualSplitDay > tradingDay]  # 拆分日期大于所选日的数据
    split_day = split_after.ActualSplitDay.tolist()  # 拆分日期大于所选日的拆分日期
    split_ratio = split_after.AFSplitRatio.tolist()  # 拆分日期大于所选日的拆分比例
    cum_amount = cum_amount[cum_amount['EndDate'] >= tradingDay]  # 保留大于等于所选日的基金份额
    cum_amount = cum_amount.rename(columns={'cum_amount': 'amount', 'EndDate': 'tradingDay'})
    cum_amount = modify_client_transaction(cum_amount, split_day, split_ratio)
    constraint_1 = cum_amount.amount_refined.min()  # amount_refined的最小值，所选日赎回的份额不能超过该值
    constraint_2 = on_TradingDay - on_day_sell  # 所选日之前的份额 - 所选日当天已经赎回的份额，所选日继续赎回的份额不能超过该值

    result = round(min(constraint_1, constraint_2), 2)  # 所选日能赎回的最大份额就是constraint_1和constraint_2中的小者
    unitnv = unit_net[unit_net['EndDate'] == tradingDay]
    if not unitnv.empty:
        unitnv = unitnv['UnitNV'].iloc[0]
        money = round(result * unitnv, 2)
    else:
        unitnv = np.nan
        money = 0
        result = 0
    # unitnv = unit_net[unit_net['EndDate'] == tradingDay]['UnitNV'].iloc[0]
    # money = round(result * unitnv, 2)
    maximum_redeem = {'money': money,
                      'sumAmount': result,
                      'unitnv': unitnv}

    return maximum_redeem


def excel_import_judge(upload_excel_data):
    """
    excel导入部分判断是否符合最大可赎回条件

    Parameters
    ----------
    upload_excel_data

    Returns
    -------

    """
    transactions = pd.DataFrame(upload_excel_data)
    transactions.tradingDate = transactions.tradingDate.apply(pd.Timestamp)
    sell = transactions[transactions.transaction == -1]
    fail_sell = transactions.loc[sell[sell.amount < 0].index]  # 卖出为负数，不符合要求
    if not fail_sell.empty:
        return fail_sell.to_dict()

    for code in sell.innercode.unique():
        trans = transactions[transactions.innercode == code]
        trans = trans.sort_values('tradingDay').reset_index(drop=True)
        n = np.where(trans.transaction == -1)[0][-1]  # 从第一个卖出操作开始检验
        column = ['tradingDate', 'costNV', 'transaction', 'amount']
        add_list = pd.DataFrame(columns=column)
        for i in range(n + 1):
            if trans.iloc[i].transaction == 1:
                add_list = add_list.append(trans.iloc[[i]][column])

            else:
                redeem = redeem_judge(trans.iloc[i].updateUser, trans.iloc[i].clientId, trans.iloc[i].secuCode,
                                      trans.iloc[i].innercode, trans.iloc[i].tradingDate, add_list)
                if redeem['sumAmount'] >= trans.iloc[i].amount:
                    add_list = add_list.append(trans.iloc[[i]][column])
                else:
                    return {"status": "error", "error_data": trans.iloc[i].to_dict()}
    return {"status": "success"}


# %%
# =============================================================================
#   用户赎回某只基金时，选择日期后，返回基金在该日的净值、最多能赎回的交易份额和交易金额
# =============================================================================
def minimum_purchase(request_id, type, user_id, client_id, fund_secucode, tradingDay, transact_id,
                     dividend_reinvest=False):
    """
    用户选择基金、交易日期后，计算在该交易日该客户最低需要申购数量、金额

    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_secucode
    fund_innercode
    tradingDay

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    tradingDay = pd.to_datetime(tradingDay)
    transact_id = int(transact_id)
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, today,
                                                     dividend_reinvest).sort_values('tradingDay')
    select_date = client_transaction[client_transaction['id'] == transact_id]['tradingDay'].iloc[0]
    client_transaction = client_transaction[client_transaction['id'] != transact_id]

    # 获取该客户、该只基金的在今日之前的所有历史交易，并按交易日期排序
    on_day_buy = client_transaction.loc[(client_transaction.transaction == 1) &  # 用and失败，必须&
                                        (client_transaction.tradingDay == tradingDay), 'amount'].sum()
    # 用户选择的日期当天已经申购的份额
    client_transaction = get_net_transaction_by_dates(client_transaction)
    client_transaction_add = pd.DataFrame({'secuCode': [fund_secucode], 'tradingDay': [tradingDay],
                                           'pure': [0]})
    client_transaction = client_transaction.append(client_transaction_add)
    client_transaction = client_transaction.reset_index(level=0, drop=True)
    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值

    split_all = get_splits(fund_innercodes, initial, today)
    # 获取该基金自第一个交易日到今天的分拆数据，包括'拆分折算日_实际'、'拆分折算比例_复权(1:X)'
    client_transaction = client_transaction.rename(columns={'pure': 'amount'})
    client_transaction['transaction'] = 1

    client_transaction = get_net_transaction_by_dates(client_transaction)
    df_for_split = adjust_transaction_amount_by_split(client_transaction, unit_net, split_all)

    cum_amount = df_for_split[['EndDate', 'cum_amount']].copy()
    # after_TradingDay = cum_amount.loc[cum_amount.EndDate > tradingDay, 'EndDate'].tolist()  # 大于所选日的工作日
    #
    # if len(after_TradingDay) == 0:
    #     # 若在所选日之无基金份额，则该日最多能赎回0份。
    #     result = 0
    #     money = 0
    #     unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
    #     if not unitnv.empty:
    #         unitnv = unitnv['UnitNV'].iloc[0]
    #     else:
    #         unitnv = np.nan
    #     minimum_purchase = {'money': money,
    #                       'sumAmount': result,
    #                       'unitnv': unitnv}
    #     return minimum_purchase
    before_TradingDay = cum_amount.loc[cum_amount.EndDate < tradingDay, 'EndDate'].tolist()  # 小于所选日的工作日
    if len(before_TradingDay) == 0:
        ratio_before = 1
    else:
        last = before_TradingDay[-1]  # 小于所选日最后一个工作日
        split_before = split_all[(split_all.ActualSplitDay > last) & (split_all.ActualSplitDay <= tradingDay)]
        # 在小于所选日最后一个工作日，和所选日之间进行的拆分（拆分日有可能为非工作日）
        ratio_before = 1
        for r in split_before.AFSplitRatio.tolist():
            ratio_before *= r  # 将拆分比例进行累乘

    # on_TradingDay = cum_amount.loc[cum_amount.EndDate == last, 'cum_amount'].values[0] * ratio_before
    # 将在小于所选日最后一个工作日的份额，乘以在小于所选日最后一个工作日和所选日之间的拆分比例的累积，得到所选日的份额

    split_after = split_all[split_all.ActualSplitDay > tradingDay]  # 拆分日期大于所选日的数据
    split_day = split_after.ActualSplitDay.tolist()  # 拆分日期大于所选日的拆分日期
    split_ratio = split_after.AFSplitRatio.tolist()  # 拆分日期大于所选日的拆分比例
    if tradingDay <= select_date:
        cum_amount = cum_amount[cum_amount['EndDate'] >= tradingDay]  # 保留大于等于所选日的基金份额
        cum_amount = cum_amount.rename(columns={'cum_amount': 'amount', 'EndDate': 'tradingDay'})
        cum_amount = modify_client_transaction(cum_amount, split_day, split_ratio)
        result = max(0 - cum_amount.amount_refined.min(), 0)  # amount_refined的最小值，所选日申购的份额不能低于该值
    else:
        cum_amount_less = cum_amount[cum_amount['EndDate'] <= tradingDay]
        if cum_amount_less['cum_amount'].min() < 0:
            result = -1
        else:
            cum_amount = cum_amount[cum_amount['EndDate'] >= tradingDay]  # 保留大于等于所选日的基金份额
            cum_amount = cum_amount.rename(columns={'cum_amount': 'amount', 'EndDate': 'tradingDay'})
            cum_amount = modify_client_transaction(cum_amount, split_day, split_ratio)
            result = max(0 - cum_amount.amount_refined.min(), 0)  # amount_refined的最小值，所选日申购的份额不能低于该值

    # result = round(cum_amount.amount_refined.max() - (on_TradingDay + on_day_buy), 2) # amount_refined的最大值，所选日申购的份额不能小于该值

    # result = round(max(constraint_1, constraint_2), 2)  # 所选日需申购的最小份额就是constraint_1和constraint_2中的大者
    # unitnv = unit_net[unit_net['EndDate'] == tradingDay]['UnitNV'].iloc[0]
    unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
    if not unitnv.empty:
        unitnv = unitnv['UnitNV'].iloc[0]
        money = round(result * unitnv, 2)
    else:
        unitnv = np.nan
        money = 0
        result = 0
    # money = round(result * unitnv, 2)
    minimum_purchase = {'money': money,
                        'sumAmount': result,
                        'unitnv': unitnv}

    return minimum_purchase


def maximum_redeem(request_id, type, user_id, client_id, fund_secucode, tradingDay, transact_id,
                   dividend_reinvest=False):
    """
    用户选择基金、交易日期后，计算在该交易日该客户最大可赎回数量、金额

    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    fund_secucode
    fund_innercode
    tradingDay

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    transact_id = int(transact_id)
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    client_transaction = get_hist_client_transaction(user_id, client_id, fund_secucode, today,
                                                     dividend_reinvest).sort_values('tradingDay')
    client_transaction = client_transaction[client_transaction['id'] != transact_id]
    # 获取该客户、该只基金的在今日之前的所有历史交易，并按交易日期排序
    on_day_sell = client_transaction.loc[(client_transaction.transaction == -1) &  # 用and失败，必须&
                                         (client_transaction.tradingDay == tradingDay), 'amount'].sum()
    # 用户选择的日期当天已经赎回的份额
    client_transaction = get_net_transaction_by_dates(client_transaction)

    initial = str(client_transaction.tradingDay.min().date())  # 该用户该基金最早的交易日期
    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    # unit_net = get_unit_net(fund_innercode, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    split_all = get_splits(fund_innercodes, initial, today)
    # split_all = get_split(fund_innercode, initial, today)
    # 获取该基金自第一个交易日到今天的分拆数据，包括'拆分折算日_实际'、'拆分折算比例_复权(1:X)'
    df_for_split = adjust_transaction_amount_by_split(client_transaction, unit_net, split_all)

    cum_amount = df_for_split[['EndDate', 'cum_amount']].copy()
    before_TradingDay = cum_amount.loc[cum_amount.EndDate < tradingDay, 'EndDate'].tolist()  # 小于所选日的工作日
    if len(before_TradingDay) == 0:
        # 若在所选日之前无基金份额，则该日最多能赎回0份。
        result = 0
        money = 0
        unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
        if not unitnv.empty:
            unitnv = unitnv['UnitNV'].iloc[0]
        else:
            unitnv = np.nan
        maximum_redeem = {'money': money,
                          'sumAmount': result,
                          'unitnv': unitnv}
        return maximum_redeem

    last = before_TradingDay[-1]  # 小于所选日最后一个工作日
    split_before = split_all[(split_all.ActualSplitDay > last) & (split_all.ActualSplitDay <= tradingDay)]
    # 在小于所选日最后一个工作日，和所选日之间进行的拆分（拆分日有可能为非工作日）
    ratio_before = 1
    for r in split_before.AFSplitRatio.tolist():
        ratio_before *= r  # 将拆分比例进行累乘

    on_TradingDay = cum_amount.loc[cum_amount.EndDate == last, 'cum_amount'].values[0] * ratio_before
    # 将在小于所选日最后一个工作日的份额，乘以在小于所选日最后一个工作日和所选日之间的拆分比例的累积，得到所选日的份额

    split_after = split_all[split_all.ActualSplitDay > tradingDay]  # 拆分日期大于所选日的数据
    split_day = split_after.ActualSplitDay.tolist()  # 拆分日期大于所选日的拆分日期
    split_ratio = split_after.AFSplitRatio.tolist()  # 拆分日期大于所选日的拆分比例
    cum_amount = cum_amount[cum_amount['EndDate'] >= tradingDay]  # 保留大于等于所选日的基金份额
    cum_amount = cum_amount.rename(columns={'cum_amount': 'amount', 'EndDate': 'tradingDay'})
    cum_amount = modify_client_transaction(cum_amount, split_day, split_ratio)
    constraint_1 = cum_amount.amount_refined.min()  # amount_refined的最小值，所选日赎回的份额不能超过该值
    constraint_2 = on_TradingDay - on_day_sell  # 所选日之前的份额 - 所选日当天已经赎回的份额，所选日继续赎回的份额不能超过该值

    result = round(min(constraint_1, constraint_2), 2)  # 所选日能赎回的最大份额就是constraint_1和constraint_2中的小者
    unitnv = get_unit_net_by_date(fund_innercodes, tradingDay)
    if not unitnv.empty:
        unitnv = unitnv['UnitNV'].iloc[0]
        money = round(result * unitnv, 2)
    else:
        unitnv = np.nan
        money = 0
        result = 0
    maximum_redeem = {'money': money,
                      'sumAmount': result,
                      'unitnv': unitnv}

    return maximum_redeem


# %%
# =============================================================================
#               计算定投交易过的所有基金总计的累计收益走势
# =============================================================================
def get_invest_return_by_transactions(request_id, type, transactions):
    """
    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    index_code
    start_date
    end_date
    dividend_reinvest

    Returns
    -------

    """

    transactions = pd.DataFrame(transactions)
    transactions['tradingDay'] = pd.to_datetime(transactions['tradingDay'])
    transactions['total_cost'] = transactions['amount'] * transactions['costNV']
    start_date = transactions.tradingDay.min()
    end_date = pd.to_datetime(dt.date.today())
    cum_income = total_profit_by_transactions(transactions)  # 客户每日的盈亏、收益率
    total_profit = cal_cumulative_income(start_date, end_date, cum_income)
    total_income = total_profit['net_income'].iloc[-1]
    total_cost = transactions['total_cost'].sum()
    holding_return = total_income / total_cost
    # result = cal_client_cumulative_return(index_code, start_date, end_date, cum_income)
    # if not result.empty:
    #     cum_income = cum_income.rename(columns={'EndDate': 'tradingDay', 'sum_cum_profit': 'net_income'})
    #     cum_income = cum_income[['tradingDay', 'net_income']]
    result = {'cum_profit': total_profit,
              'holding_return': holding_return}
    return result


def total_profit_by_transactions(transactions):
    """
    计算单个客户自第一笔交易以来每日的盈亏、累计盈亏、收益率、累计收益率。计算过程中需要逐个基金计算累计盈亏和持仓金额
    Parameters
    ----------
    user_id
    client_id

    Returns
    -------

    """

    today = str(dt.date.today())  # date格式query出错，只能str
    # client_all_transaction = get_client_all_transaction(user_id, client_id, today).sort_values('tradingDay')
    # 获取该用户该客户所有有效交易数据，并按交易日期排序
    if transactions.empty:
        # 若没有进行过任何交易，返回空df，防止新建的客户页面报错
        return pd.DataFrame()
    code_list = transactions['secuCode'].unique().tolist()  # 获取交易过的基金的SecuCode的list

    merged_profit, merged_position = calculate_cumulative_profit_by_transaction(transactions, code_list)

    merged_profit.sort_values('EndDate', inplace=True)
    merged_profit.fillna(method='ffill', inplace=True)
    merged_profit.fillna(0, inplace=True)
    merged_profit['sum_cum_profit'] = merged_profit.sum(axis=1)  # 得到各基金每日的累计盈亏合计

    merged_position.sort_values('EndDate', inplace=True)
    merged_position.fillna(method='ffill', inplace=True)
    merged_position.fillna(0, inplace=True)
    merged_position['sum_last_position'] = merged_position.sum(axis=1)  # 得到各基金每日的上一日持仓金额合计

    merged = pd.merge(merged_profit[['EndDate', 'sum_cum_profit']],
                      merged_position[['EndDate', 'sum_last_position']],
                      how='outer', on='EndDate')
    merged['sum_last_profit'] = merged['sum_cum_profit'].diff()  # 计算每日的持仓盈亏
    merged['sum_last_return'] = merged['sum_last_profit'] / merged['sum_last_position']  # 计算每日的持仓收益率
    merged['sum_last_return'].fillna(0, inplace=True)
    merged['sum_last_profit'].fillna(0, inplace=True)
    merged['sum_cum_return'] = (1 + merged['sum_last_return']).cumprod() - 1  # 计算累计收益率

    return merged


# %%
# =============================================================================
#                   	   计算客户持有的单只基金累计盈亏
# =============================================================================
def calculate_cumulative_profit_by_transaction(transactions, code_list):
    """
    计算客户持有的单只基金的累计盈亏
    Parameters
    ----------
    user_id
    client_id
    code_list

    Returns
    -------

    """
    cumulative = cumulative_profit_by_transaction(transactions, code_list[0])  # 获取最早交易的基金的累计盈亏

    cum_profit = cumulative[['EndDate', 'cum_profit']]  # 获得日期列和累计收益列
    cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code_list[0])}, inplace=True)
    # 以cum_profit_xxxxxx的形式命名对应基金的累计收益列
    merged_profit = pd.DataFrame(cum_profit)

    last_position = cumulative[['EndDate', 'last_holding_position']]  # 获得日期列和上一日的持仓金额
    last_position.rename(columns={'last_holding_position': 'last_position_' + str(code_list[0])}, inplace=True)
    merged_position = pd.DataFrame(last_position)
    # 以last_position_xxxxxx的形式命名对应基金的上一日的持仓金额列

    for code in code_list[1:]:
        # 循环获取其余基金的累计盈亏，上一日持仓金额，与merged_profit和merged_position进行合并
        cumulative = cumulative_profit(user_id, client_id, code)

        cum_profit = cumulative[['EndDate', 'cum_profit']]
        cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code)}, inplace=True)
        merged_profit = pd.merge(merged_profit, cum_profit, how='outer', on='EndDate')

        last_position = cumulative[['EndDate', 'last_holding_position']]
        last_position.rename(columns={'last_holding_position': 'last_position_' + str(code)}, inplace=True)
        merged_position = pd.merge(merged_position, last_position, how='outer', on='EndDate')

    return merged_profit, merged_position


def cumulative_profit_by_transaction(transactions, SecuCode):
    """
    计算该用户该客户该基金自第一笔交易以来的累计盈亏，本函数将用于单只基金的累计盈亏、单只基金的持仓收益走势、客户多基金累计盈亏等计算。
    Parameters
    ----------
    user_id
    client_id
    SecuCode

    Returns
    -------

    """
    fund_innercode = get_fund_innercodes([SecuCode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    today = str(dt.date.today())  # date格式query出错，只能str
    transactions = transactions.sort_values('tradingDay')
    # 获取该客户对该基金的历史交易数据
    transactions = get_net_transaction_by_dates(transactions)

    initial = str(transactions.tradingDay.min().date())  # 该用户该基金最早的交易日期
    InnerCode = transactions.innercode.tolist()[0]

    unit_net = get_unit_nets(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的净值
    dividend = get_dividends(fund_innercodes, initial, today)  # 获取该基金自第一个交易日期到今天的分红信息
    fund_type = get_fund_type_by_updatetime(InnerCode)  # 获取该基金的基金类型

    split_all = get_splits(fund_innercodes, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据

    nv_d = pd.merge(unit_net, dividend, how='left',
                    left_on=['InnerCode', 'EndDate'], right_on=['InnerCode', 'ExRightDate'])
    nv_d['ActualRatioAfterTax'] = nv_d['ActualRatioAfterTax'].fillna(0)
    nv_d['dividend'] = nv_d['ActualRatioAfterTax'] / 10  # ActualRatioAfterTax指每10份的分红，dividend为每份的分红

    df_for_split = adjust_transaction_amount_by_split(transactions, nv_d, split_all)
    merged = pd.merge(nv_d, df_for_split[['EndDate', 'cum_amount']],
                      how='inner', on='EndDate')

    if not split_all.empty:
        split_all = split_all.sort_values(by='ActualSplitDay')
        merged = merged.sort_values(by='EndDate')
        approximate = pd.merge_asof(split_all, merged, right_on='EndDate', left_on='ActualSplitDay',
                                    by='InnerCode', direction='forward')
        # 这里用到了merge_asof函数，按照merged大于等于split_all的最近1个日期进行合并。因为ActualSplitDay有可能是非交易日。
        merged = pd.merge(merged, approximate[['EndDate', 'AFSplitRatio']], how='left', on='EndDate')
        merged['AFSplitRatio'].fillna(1, inplace=True)

    else:
        merged['AFSplitRatio'] = 1

    merged['AFSplitRatio'].fillna(1, inplace=True)  # 将非拆分日的拆分比例填为1
    merged = calculate_consecutive_return(merged, fund_type)
    # merged['user_id'] = user_id
    # merged['client_id'] = client_id
    result = merged[['InnerCode', 'EndDate', 'UnitNV', 'cum_amount',
                     'daily_profit', 'cum_profit', 'daily_return', 'cum_return', 'last_holding_position']].copy()
    result['EndDate'] = pd.to_datetime(result['EndDate'])

    return result


def cal_cumulative_income(start_date, end_date, cum_income):
    """
    通过客户所有历史每日盈亏、收益率数据，计算在所选时段的累计收益率、动态回撤、累计盈亏、以及收益风险指标。

    Parameters
    ----------
    index_code
    start_date
    end_date
    cum_income

    Returns
    -------

    """
    if len(cum_income) >= 2:

        # 以下模块计算客户在所选时段的累计收益
        cum_profit = cum_income[['EndDate', 'sum_last_profit']]
        cum_profit = cum_profit[(cum_profit['EndDate'] >= start_date) &
                                (cum_profit['EndDate'] <= end_date)]
        cum_profit['sum_last_profit'] = cum_profit['sum_last_profit'].cumsum()
        cum_profit = cum_profit.rename(columns={'EndDate': 'tradingDay', 'sum_last_profit': 'net_income'})

        # cum_profit = {'client_return': client_return,
        #           'client_drawdown': underwater,
        #           'client_cum_profit': cum_profit,
        #           'return_and_risk_indicators': return_and_risk_indicators}
    else:
        cum_profit = pd.DataFrame()

    return cum_profit


def get_holding_amount_by_transactions(request_id, type, transactions, date, dividend_reinvest=False):
    """
    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    index_code
    start_date
    end_date
    dividend_reinvest

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    date = pd.to_datetime(date)
    # [{"amount": 106723.58, "costNV": 0.937000, "innercode": 332952, "secuCode": "160127", "tradingDay": "2018-03-30",
    #   "transaction": 1}]
    transactions = pd.DataFrame(transactions)
    transactions = transactions.rename(columns={'transactionFee': 'TransactionFee'})
    transactions['tradingDay'] = pd.to_datetime(transactions['tradingDay'])
    secucodes = transactions['secuCode'].unique().tolist()

    amounts = list()
    for fund_secucode in secucodes:
        fund_innercode = get_fund_innercodes([fund_secucode])
        fund_innercode = fund_innercode['InnerCode'].iloc[0]
        fund_innercodes = get_hist_innercodes(fund_innercode)
        fund_innercodes = fund_innercodes['InnerCode'].tolist()
        client_transaction = transactions[transactions['secuCode'] == fund_secucode]
        initial = str(client_transaction.tradingDay.min().date())  # 该基金的最早交易日
        ## Step 2:
        split_all = get_splits(fund_innercodes, initial, date)  # 获取该基金在最早交易日和今日之间的分拆数据
        # split_all = get_split(fund_innercode, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据
        split_all_day = split_all.ActualSplitDay.tolist()  # 该基金的拆分日期
        split_all_ratio = split_all.AFSplitRatio.tolist()  # 该基金的拆分比例
        client_transaction = modify_client_transaction(client_transaction, split_all_day, split_all_ratio)
        # 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额
        ## Step 3:
        buy = client_transaction[client_transaction.transaction > 0]  # 所有申购交易
        sell = client_transaction[client_transaction.transaction < 0]  # 所有赎回交易
        buy_daily_sum_refined = buy.groupby('tradingDay').apply(lambda x: x.amount_refined.sum())

        reinvest_buy = buy[buy['reinvest_shares'] == 1]
        reinvest_by_daily_sum_refined = reinvest_buy.groupby('tradingDay').apply(
            lambda x: x.amount_refined.sum())  # 按日计算的红利再投份额
        if reinvest_by_daily_sum_refined.empty:
            reinvest_by_daily_sum_refined = pd.Series()

        # 按日归集的申购数额，使用了amount_refined
        cum_buy_refined = round(buy_daily_sum_refined.cumsum(), 2)  # 每个申购日的历史累计申购份额
        sell_sum_refined = round(-sell['amount_refined'].sum(), 2)  # 历史累计赎回份额，使用了amount_refined

        if len(cum_buy_refined[cum_buy_refined + sell_sum_refined > 0]) == 0:
            # 如果已被全部赎回，说明当前没有持有该基金，返回空的df，将原数据的状态改为inactive，当前持仓页面将不显示该基金
            continue
        ## Step 4:
        start_date = str(cum_buy_refined[cum_buy_refined + sell_sum_refined > 0].index[0].date())  # 当前持有份额的第一个交易日
        buy_daily_sum_refined.name = 'amount'
        reinvest_by_daily_sum_refined.name = 'reinvest_amount'
        buy_daily_sum_refined = pd.concat([buy_daily_sum_refined, reinvest_by_daily_sum_refined], axis=1)
        buy_daily_sum_refined.index = buy_daily_sum_refined.index.astype('str')
        net_buy_transaction_refined = buy_daily_sum_refined[buy_daily_sum_refined.index >= start_date]
        net_buy_transaction_refined['amount'].iloc[0] = cum_buy_refined[
                                                            start_date] + sell_sum_refined  # 在start_date申购的份额目前剩余的份额
        net_buy_transaction_refined['reinvest_amount'] = net_buy_transaction_refined['reinvest_amount'].fillna(0)
        net_buy_transaction_refined = net_buy_transaction_refined.set_index(pd.to_datetime(net_buy_transaction_refined.index))
        client_transaction = client_transaction.reset_index(drop=True)
        for i in np.where(client_transaction.tradingDay >= start_date)[0]:
            if re.findall(r'%$', client_transaction.iloc[i].TransactionFee) == []:  # 将固定费用取出直接当作手续费
                # fee = re.compile(r'\d+').findall(client_transaction.iloc[i].TransactionFee)
                # logger.info(fee)
                # client_transaction.loc[i, 'fee'] = float(fee[0])
                client_transaction.loc[i, 'fee'] = float(client_transaction.iloc[i].TransactionFee[:-1])
            else:  # 将百分比费率取出，计算手续费
                fee = float(client_transaction.iloc[i].TransactionFee[:-1]) / 100
                client_transaction.loc[i, 'fee'] = fee * client_transaction.loc[i]['costNV'] * \
                                                   client_transaction.loc[i][
                                                       'amount']
        ## Step 5:
        unique_ratio = client_transaction[['tradingDay', 'ratio']].drop_duplicates().set_index('tradingDay')
        net_buy_transaction = calculate_net_buy_transaction(net_buy_transaction_refined, unique_ratio)
        ## Step 6:
        unit_net = get_unit_nets(fund_innercodes, initial, date)  # 获取该基金自第一个交易日期到今天的净值
        # unit_net = get_unit_net(fund_innercode, start_date, today)  # 获取该基金start_date至今的单位净值
        if dividend_reinvest == 0:
            dividend = get_dividends(fund_innercodes, start_date, date)  # 获取该基金start_date至今的分红信息
        else:
            dividend = pd.DataFrame(columns=['InnerCode', 'ExRightDate', 'ReinvestDay', 'ActualRatioAfterTax'])
        # dividend = get_dividend(fund_innercode, start_date, today)  # 获取该基金start_date至今的分红信息
        # fund_type = get_fund_type_by_updatetime(fund_innercode)  # 获取该基金的基金类型
        split = split_all[split_all.ActualSplitDay >= start_date]
        nv_d = pd.merge(unit_net, dividend, how='left',
                        left_on=['InnerCode', 'EndDate'], right_on=['InnerCode', 'ExRightDate'])
        nv_d['ActualRatioAfterTax'] = nv_d['ActualRatioAfterTax'].fillna(0)
        # transfee = client_transaction[['tradingDay', 'fee']]
        # fee_sum = transfee.groupby('tradingDay')['fee'].sum().reset_index()
        merged = calculate_added_by_split_and_div(net_buy_transaction, nv_d, split)
        merged.EndDate = merged.EndDate.apply(pd.to_datetime)

        # merged['holding_balance'] = merged['amount_now'] * merged['UnitNV']
        # amount_now = merged[['amount_now', 'InnerCode']].dropna(subset=['amount_now']).iloc[[0]]
        amount_now = pd.DataFrame({'amount_now': [merged[merged.tradingday.notna()]['amount_now'].sum()],
                                   'InnerCode': [merged.dropna(subset=['amount_now'])['InnerCode'].iloc[0]]})
        amount_now['amount_now'] = round(amount_now['amount_now'], 2)
        nv_now = merged[['EndDate', 'UnitNV', 'InnerCode']].iloc[[-1]]
        nv_now['InnerCode'] = fund_innercode
        amount_now['InnerCode'] = fund_innercode
        info_now = amount_now.merge(nv_now, on='InnerCode', how='left')
        info_now['holding_balance'] = info_now['UnitNV'] * info_now['amount_now']
        info_now['secucode'] = fund_secucode

        amounts.append(info_now)
    if len(amounts) > 0:
        amounts = pd.concat(amounts, ignore_index=True, sort=False)
        amounts = amounts.rename(columns={'amount_now': 'amount'})
        total_balance = amounts['holding_balance'].sum()
        result = {'holding_amount': amounts,
                  'total_balance': total_balance}
    else:
        result = []
    return result


def calculate_transaction_cost(client_transaction):
    for i in np.arange(len(client_transaction)):
        if re.findall(r'%$', client_transaction.iloc[i].TransactionFee) == []:  # 将固定费用取出直接当作手续费
            # fee = re.compile(r'\d+').findall(client_transaction.iloc[i].TransactionFee)
            # client_transaction.loc[i, 'fee'] = float(fee[0])
            client_transaction.loc[i, 'fee'] = float(client_transaction.iloc[i].TransactionFee[:-1])
        else:  # 将百分比费率取出，计算手续费
            fee = float(client_transaction.iloc[i].TransactionFee[:-1]) / 100
            client_transaction.loc[i, 'fee'] = fee * client_transaction.loc[i]['costNV'] * client_transaction.loc[i][
                'amount']
    client_transaction['total_cost'] = client_transaction['amount'] * client_transaction['costNV'] + \
                                       client_transaction['fee']
    client_transaction.loc[client_transaction['reinvest_shares'] == 1, 'total_cost'] = 0
    return client_transaction


def calculate_client_period_return(client_nv):
    start = client_nv['end_date'].iloc[0]
    end_date = client_nv['end_date'].iloc[-1]
    client_nv['daily_return'] = np.log(client_nv['daily_return'] + 1)
    interval_returns = list()
    periods = ['week', 1, 3, 6, 'thisyear', 12, 36, 60]
    period_name = ['interval_return_week', 'interval_return_1', 'interval_return_3', 'interval_return_6',
                   'interval_return_thisyear', 'interval_return_12', 'interval_return_36', 'interval_return_60']
    for p in periods:
        if p == 'thisyear':
            s_time = pd.to_datetime(end_date.strftime('%Y-%m-%d')[:4] + '-' + '01-01')
        elif p == 'week':
            s_time = end_date - relativedelta(weeks=1) + relativedelta(days=1)
        else:
            s_time = end_date - relativedelta(months=p) + relativedelta(days=1)
        if start <= s_time:
            tmp = client_nv[(client_nv['end_date'] >= s_time) &
                            (client_nv['end_date'] <= end_date)]
            period_interval_return = calculate_interval_return(tmp['daily_return'])
        else:
            period_interval_return = np.nan
        interval_returns.append(period_interval_return)
    period_return = pd.DataFrame(interval_returns).T
    period_return.columns = period_name
    return period_return


# 20240510： 增加一个输入参数，即比较基准的代码 index_code
def get_client_period_return(request_id, type, user_id, client_id, fund_type, end_date, index_code, dividend_reinvest=False):
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    # index_code = '000300'
    #client_nv = get_client_nv(user_id, client_id, dividend_reinvest)
    client_nv = get_client_nv_by_date(user_id, client_id, end_date, dividend_reinvest)
    if client_nv.empty:
        return pd.DataFrame()
    columns = ['interval_return_week', 'interval_return_1', 'interval_return_3', 'interval_return_6',
               'interval_return_thisyear', 'interval_return_12', 'interval_return_36', 'interval_return_60']
    index_column_dict = {'1': 'interval_return_1', '3': 'interval_return_3', '6': 'interval_return_6',
                         '12': 'interval_return_12', '36': 'interval_return_36',
                         '60': 'interval_return_60', '0': 'interval_return_thisyear', '0p25': 'interval_return_week'}
    end_date = get_last_tradingday_include(client_nv['end_date'].iloc[-1])
    client_period_return = calculate_client_period_return(client_nv)
    client_ranking = client_period_return.copy()
    client_period_return['fund_type'] = '该组合'
    fund_period_return = get_fund_indicator_by_type_and_date(indicator='interval_return', fund_type=fund_type,
                                                             date=end_date)
    fund_mean = pd.DataFrame(fund_period_return[columns].mean()).T
    fund_mean['fund_type'] = '同类平均({fund_type})'.format(fund_type=fund_type)
    # index_period_return = get_index_indicator_by_date(index_code='000300', indicator='interval_return',
    #                                                   end_date=end_date)
    index_period_return = get_index_indicator_by_date(index_code=index_code, indicator='interval_return',
                                                      end_date=end_date)
    index_period_return = index_period_return[~index_period_return['period'].isin(['24', '84', '120'])]
    index_period_return['interval_type'] = index_period_return.period.map(index_column_dict)
    index_period_return = index_period_return.rename(columns={'interval_return': index_code})
    index_period_return = index_period_return.set_index('interval_type')[[index_code]].T.reset_index()
    index_period_return = index_period_return.rename(columns={'index': 'fund_type'})
    client_ranking['secucode'] = '该组合'
    funds_return_ranking = fund_period_return[['secucode'] + columns]
    return_ranking = funds_return_ranking.append(client_ranking)
    ranking = pd.DataFrame({'fund_type': ['同类排名']})
    quartile = pd.DataFrame({'fund_type': ['四分位排名']})
    for period in ['thisyear', 1, 3, 6, 12, 36, 60, 'week']:
        if len(client_ranking['interval_return_{p}'.format(p=period)].dropna()) == 0 or \
                len(funds_return_ranking['interval_return_{p}'.format(p=period)].dropna()) == 0:
            ranking['interval_return_{p}'.format(p=period)] = np.nan
            quartile['interval_return_{p}'.format(p=period)] = np.nan
            continue
        temp = return_ranking[['secucode', 'interval_return_{p}'.format(p=period)]]
        temp['rank'] = temp.loc[:, 'interval_return_{p}'.format(p=period)].rank(method='min', ascending=False)
        rank_num = int(temp[temp['secucode'] == '该组合']['rank'].iloc[0])
        ranking['interval_return_{p}'.format(p=period)] = str(rank_num) + '|' + \
                                                          str(len(return_ranking['interval_return_{p}'.format(
                                                              p=period)].dropna()) - 1)
        quartile['quartile_{p}'.format(p=period)] = rank_num / \
                                                    (len(return_ranking[
                                                             'interval_return_{p}'.format(p=period)].dropna()) - 1)
        quartile.loc[quartile['quartile_{p}'.format(p=period)] <= 0.25, 'interval_return_{p}'.format(p=period)] = 4
        quartile.loc[(quartile['quartile_{p}'.format(p=period)] > 0.25) & (
                quartile['quartile_{p}'.format(p=period)] <= 0.5), 'interval_return_{p}'.format(p=period)] = 3
        quartile.loc[(quartile['quartile_{p}'.format(p=period)] > 0.5) & (
                quartile['quartile_{p}'.format(p=period)] <= 0.75), 'interval_return_{p}'.format(p=period)] = 2
        quartile.loc[quartile['quartile_{p}'.format(p=period)] > 0.75, 'interval_return_{p}'.format(p=period)] = 1

    ss = pd.concat([client_period_return, fund_mean])
    ss = pd.concat([ss, index_period_return])
    ss = pd.concat([ss, ranking])
    ss = pd.concat([ss, quartile])
    ss = ss.reset_index(level=0, drop=True)
    out = ss[['fund_type', 'interval_return_week', 'interval_return_1', 'interval_return_3', 'interval_return_6',
              'interval_return_thisyear', 'interval_return_12', 'interval_return_36', 'interval_return_60']]
    out = out.set_index('fund_type').T
    out.loc[out['该组合'].isnull(), '同类平均({fund_type})'.format(fund_type=fund_type)] = None
    out.loc[out['该组合'].isnull(), index_code] = None
    out = out.T.reset_index()
    out = out.where(pd.notnull(out), None)
    return out


def calculate_client_monthly_returns(df):
    monthly_columns = ['client_id', 'end_date', 'year', 'month', 'monthly_return']
    return_list = ['daily_return']
    return_monthly_list = ['monthly_return']
    fund_monthly_nv = df.copy()
    fund_monthly_nv['daily_return'] = np.log(fund_monthly_nv['daily_return'] + 1)
    fund_monthly_nv['year'], fund_monthly_nv['month'] = \
        fund_monthly_nv['end_date'].apply(lambda x: x.year), \
        fund_monthly_nv['end_date'].apply(lambda x: x.month)
    fund_monthly_return = fund_monthly_nv.groupby(['client_id', 'year', 'month']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_monthly_return = fund_monthly_return.reset_index()
    fund_monthly_day = fund_monthly_nv.groupby('client_id').resample('M', on='end_date')[
        ['end_date', 'year', 'month']].last()
    fund_monthly_day = fund_monthly_day.drop('end_date', axis=1).reset_index()
    fund_monthly_return = fund_monthly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                      return_monthly_list + ['real'])))
    fund_monthly_return = fund_monthly_day.merge(fund_monthly_return, on=['client_id', 'year', 'month'], how='left')
    fund_monthly_return.loc[fund_monthly_return['real'].isna(), 'real'] = fund_monthly_return['end_date']
    fund_monthly_return = fund_monthly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_monthly_return['year'] = fund_monthly_return['end_date'].apply(lambda x: x.year)
    fund_monthly_return['month'] = fund_monthly_return['end_date'].apply(lambda x: x.month)
    fund_monthly_return['end_date'] = pd.to_datetime(fund_monthly_return['end_date'])
    fund_monthly_return['monthly_return'] = np.exp(fund_monthly_return['monthly_return']) - 1
    fund_monthly_return = fund_monthly_return[monthly_columns]
    return fund_monthly_return


def calculate_client_quarterly_returns(df):
    quarterly_columns = ['client_id', 'end_date', 'year', 'quarter', 'quarterly_return']
    return_list = ['daily_return']
    return_quarterly_list = ['quarterly_return']
    fund_quarterly_nv = df.copy()
    fund_quarterly_nv['daily_return'] = np.log(fund_quarterly_nv['daily_return'] + 1)
    fund_quarterly_nv['year'], fund_quarterly_nv['quarter'] = \
        fund_quarterly_nv['end_date'].apply(lambda x: x.year), \
        fund_quarterly_nv['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return = fund_quarterly_nv.groupby(['client_id', 'year', 'quarter']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_quarterly_return = fund_quarterly_return.reset_index()
    fund_quarterly_day = fund_quarterly_nv.groupby('client_id').resample('Q', on='end_date')[
        ['end_date', 'year', 'quarter']].last()
    fund_quarterly_day = fund_quarterly_day.drop('end_date', axis=1).reset_index()
    fund_quarterly_return = fund_quarterly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                          return_quarterly_list + ['real'])))
    fund_quarterly_return = fund_quarterly_day.merge(fund_quarterly_return,
                                                     on=['client_id', 'year', 'quarter'], how='left')
    fund_quarterly_return.loc[fund_quarterly_return['real'].isna(), 'real'] = fund_quarterly_return['end_date']
    fund_quarterly_return = fund_quarterly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_quarterly_return['year'] = fund_quarterly_return['end_date'].apply(lambda x: x.year)
    fund_quarterly_return['quarter'] = fund_quarterly_return['end_date'].apply(lambda x: x.quarter)
    fund_quarterly_return['end_date'] = pd.to_datetime(fund_quarterly_return['end_date'])
    fund_quarterly_return['quarterly_return'] = np.exp(fund_quarterly_return['quarterly_return']) - 1
    fund_quarterly_return = fund_quarterly_return[quarterly_columns]
    return fund_quarterly_return


def calculate_client_yearly_returns(df):
    yearly_columns = ['client_id', 'end_date', 'year', 'yearly_return']
    return_list = ['daily_return']
    return_yearly_list = ['yearly_return']
    fund_yearly_nv = df.copy()
    fund_yearly_nv['daily_return'] = np.log(fund_yearly_nv['daily_return'] + 1)
    fund_yearly_nv['year'] = fund_yearly_nv['end_date'].apply(lambda x: x.year)
    fund_yearly_return = fund_yearly_nv.groupby(['client_id', 'year']).agg(
        dict(zip(return_list + ['end_date'], ['sum'] + ['last'])))
    fund_yearly_return = fund_yearly_return.reset_index()
    fund_yearly_day = fund_yearly_nv.groupby('client_id').resample('Y', on='end_date')[
        ['end_date', 'year']].last()
    fund_yearly_day = fund_yearly_day.drop('end_date', axis=1).reset_index()
    fund_yearly_return = fund_yearly_return.rename(columns=dict(zip(return_list + ['end_date'],
                                                                    return_yearly_list + ['real'])))
    fund_yearly_return = fund_yearly_day.merge(fund_yearly_return, on=['client_id', 'year'], how='left')
    fund_yearly_return.loc[fund_yearly_return['real'].isna(), 'real'] = fund_yearly_return['end_date']
    fund_yearly_return = fund_yearly_return.drop('end_date', axis=1).rename(columns={'real': 'end_date'})
    fund_yearly_return['year'] = fund_yearly_return['end_date'].apply(lambda x: x.year)
    fund_yearly_return['end_date'] = pd.to_datetime(fund_yearly_return['end_date'])
    fund_yearly_return['yearly_return'] = np.exp(fund_yearly_return['yearly_return']) - 1
    fund_yearly_return = fund_yearly_return[yearly_columns]
    return fund_yearly_return


def get_client_monthly_rolling_returns(client_nv, fund_type, index_code):
    client_returns = calculate_client_monthly_returns(client_nv)
    client_returns = client_returns.tail(8)
    client_returns = client_returns.sort_values(by='end_date', ascending=False)
    if client_returns.empty:
        return pd.DataFrame()
    max_date = client_returns['end_date'].max()
    max_date = get_month_end_date(max_date)

    query = """
            select year, month, monthly_return as '%s'
            from index_monthly_ret
            where index_code = '%s'
            and end_date <= '%s'
            order by end_date desc
            limit 8
            """ % (index_code, index_code, max_date)
    index_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    client_returns = client_returns.merge(index_returns, on=['year', 'month'], how='left')
    rolling_returns = pd.DataFrame({'fund_type': ['阶段涨幅', '同类平均({fund_type})'.format(fund_type=fund_type),
                                                  '沪深300', '同类排名', '四分位排名']})
    for i in np.arange(len(index_returns)):
        year = index_returns['year'].iloc[i]
        month = index_returns['month'].iloc[i]
        if i >= len(client_returns):
            rolling_returns['{year}'.format(year=year) + '-' + '{month}'.format(month=month)] = \
                [np.nan, np.nan, np.nan, np.nan, np.nan]
            continue
        client_return = client_returns['monthly_return'].iloc[i]
        index_return = client_returns[index_code].iloc[i]
        client_return_by_period = client_returns[['monthly_return']].iloc[[i]]
        client_return_by_period['secucode'] = '该组合'
        mean_ret = get_monthly_ret_mean_by_type(year, month, fund_type)
        if not mean_ret.empty:
            mean_ret = mean_ret['mean_return'].iloc[0]
        else:
            mean_ret = np.nan
        query = """
        select mr.secucode, mr.monthly_return 
        from mf_monthly_ret mr
        join fund_type_orig ft
        on mr.secucode = ft.secucode
        where mr.year = %s
        and mr.month = %s
        and ft.third_class_type = '%s'
        """ % (year, month, fund_type)
        fund_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not fund_ret.empty:
            fund_ret = fund_ret.append(client_return_by_period)
            fund_ret = fund_ret.reset_index(level=0, drop=True)
            fund_ret['rank'] = fund_ret.loc[:, 'monthly_return'].rank(method='min', ascending=False)
            rank_num = int(fund_ret[fund_ret['secucode'] == '该组合']['rank'].iloc[0])
            total_num = len(fund_ret.dropna()) - 1
            ranking = str(rank_num) + '|' + str(total_num)
            quartile = rank_num / len(fund_ret.dropna())
            if quartile <= 0.25:
                q = 4
            elif quartile > 0.25 and quartile <= 0.5:
                q = 3
            elif quartile > 0.5 and quartile <= 0.75:
                q = 2
            else:
                q = 1
        else:
            ranking = np.nan
            q = np.nan
        rolling_returns['{year}'.format(year=year) + '-' + '{month}'.format(month=month)] = \
            [client_return, mean_ret, index_return, ranking, q]
    rolling_returns = rolling_returns.where(pd.notnull(rolling_returns), None)
    return rolling_returns


def get_client_quarterly_rolling_returns(client_nv, fund_type, index_code):
    client_returns = calculate_client_quarterly_returns(client_nv)
    client_returns = client_returns.tail(8)
    client_returns = client_returns.sort_values(by='end_date', ascending=False)
    if client_returns.empty:
        return pd.DataFrame()
    max_date = client_returns['end_date'].max()
    max_date = get_quarter_end_date(max_date)
    query = """
    select year, quarter, quarterly_return as '%s'
    from index_quarterly_ret
    where index_code = '%s'
    and end_date <= '%s'
    order by end_date desc
    limit 8
    """ % (index_code, index_code, max_date)
    index_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    client_returns = client_returns.merge(index_returns, on=['year', 'quarter'], how='left')
    rolling_returns = pd.DataFrame({'fund_type': ['阶段涨幅', '同类平均({fund_type})'.format(fund_type=fund_type),
                                                  '沪深300', '同类排名', '四分位排名']})
    for i in np.arange(len(index_returns)):
        year = index_returns['year'].iloc[i]
        quarter = index_returns['quarter'].iloc[i]
        if i >= len(client_returns):
            rolling_returns['{year}'.format(year=year) + '-' + '{quarter}'.format(quarter=quarter)] = \
                [np.nan, np.nan, np.nan, np.nan, np.nan]
            continue
        client_return = client_returns['quarterly_return'].iloc[i]
        index_return = client_returns[index_code].iloc[i]
        client_return_by_period = client_returns[['quarterly_return']].iloc[[i]]
        client_return_by_period['secucode'] = '该组合'
        mean_ret = get_quarterly_ret_mean_by_type(year, quarter, fund_type)
        if not mean_ret.empty:
            mean_ret = mean_ret['mean_return'].iloc[0]
        else:
            mean_ret = np.nan
        query = """
        select mr.secucode, mr.quarterly_return 
        from mf_quarterly_ret mr
        join fund_type_orig ft
        on mr.secucode = ft.secucode
        where mr.year = %s
        and mr.quarter = %s
        and ft.third_class_type = '%s'
        """ % (year, quarter, fund_type)
        fund_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not fund_ret.empty:
            fund_ret = fund_ret.append(client_return_by_period)
            fund_ret = fund_ret.reset_index(level=0, drop=True)
            fund_ret['rank'] = fund_ret.loc[:, 'quarterly_return'].rank(method='min', ascending=False)
            rank_num = int(fund_ret[fund_ret['secucode'] == '该组合']['rank'].iloc[0])
            total_num = len(fund_ret.dropna()) - 1
            ranking = str(rank_num) + '|' + str(total_num)
            quartile = rank_num / len(fund_ret.dropna())
            if quartile <= 0.25:
                q = 4
            elif quartile > 0.25 and quartile <= 0.5:
                q = 3
            elif quartile > 0.5 and quartile <= 0.75:
                q = 2
            else:
                q = 1
        else:
            ranking = np.nan
            q = np.nan
        rolling_returns['{year}'.format(year=year) + '-' + '{quarter}'.format(quarter=quarter)] = \
            [client_return, mean_ret, index_return, ranking, q]
    rolling_returns = rolling_returns.where(pd.notnull(rolling_returns), None)
    return rolling_returns


def get_client_yearly_rolling_returns(client_nv, fund_type, index_code):
    client_returns = calculate_client_yearly_returns(client_nv)
    client_returns = client_returns.tail(8)
    client_returns = client_returns.sort_values(by='end_date', ascending=False)
    if client_returns.empty:
        return pd.DataFrame()
    max_date = client_returns['end_date'].max()
    max_date = get_year_end_date(max_date)
    query = """
    select year, yearly_return as '%s'
    from index_yearly_ret
    where index_code = '%s'
    and end_date <= '%s'
    order by end_date desc
    limit 8
    """ % (index_code, index_code, max_date)
    index_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    client_returns = client_returns.merge(index_returns, on='year', how='left')
    rolling_returns = pd.DataFrame({'fund_type': ['阶段涨幅', '同类平均({fund_type})'.format(fund_type=fund_type),
                                                  '沪深300', '同类排名', '四分位排名']})
    for i in np.arange(len(index_returns)):
        year = index_returns['year'].iloc[i]
        if i >= len(client_returns):
            rolling_returns['{year}'.format(year=year)] = \
                [np.nan, np.nan, np.nan, np.nan, np.nan]
            continue
        client_return = client_returns['yearly_return'].iloc[i]
        index_return = client_returns[index_code].iloc[i]
        client_return_by_period = client_returns[['yearly_return']].iloc[[i]]
        client_return_by_period['secucode'] = '该组合'
        mean_ret = get_yearly_ret_mean_by_type(year, fund_type)
        if not mean_ret.empty:
            mean_ret = mean_ret['mean_return'].iloc[0]
        else:
            mean_ret = np.nan
        query = """
        select mr.secucode, mr.yearly_return 
        from mf_yearly_ret mr
        join fund_type_orig ft
        on mr.secucode = ft.secucode
        where mr.year = %s
        and ft.third_class_type = '%s'
        """ % (year, fund_type)
        fund_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not fund_ret.empty:
            fund_ret = fund_ret.append(client_return_by_period)
            fund_ret = fund_ret.reset_index(level=0, drop=True)
            fund_ret['rank'] = fund_ret.loc[:, 'yearly_return'].rank(method='min', ascending=False)
            rank_num = int(fund_ret[fund_ret['secucode'] == '该组合']['rank'].iloc[0])
            total_num = len(fund_ret.dropna()) - 1
            ranking = str(rank_num) + '|' + str(total_num)
            quartile = rank_num / len(fund_ret.dropna())
            if quartile <= 0.25:
                q = 4
            elif quartile > 0.25 and quartile <= 0.5:
                q = 3
            elif quartile > 0.5 and quartile <= 0.75:
                q = 2
            else:
                q = 1
        else:
            ranking = np.nan
            q = np.nan
        rolling_returns['{year}'.format(year=year)] = \
            [client_return, mean_ret, index_return, ranking, q]
    rolling_returns = rolling_returns.where(pd.notnull(rolling_returns), None)
    return rolling_returns


# 20250108 增加参数 index_code
def get_client_rolling_return(request_id, type, user_id, client_id, fund_type, freq, end_date, index_code,
                              dividend_reinvest=False):
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    #client_nv = get_client_nv(user_id, client_id, dividend_reinvest)
    client_nv = get_client_nv_by_date(user_id, client_id, end_date, dividend_reinvest)
    # index_code = '000300'  # 20250108 基准代码由前端参数指定
    if client_nv.empty:
        return pd.DataFrame()
    if freq == 'monthly':
        rolling_returns = get_client_monthly_rolling_returns(client_nv, fund_type, index_code)
    elif freq == 'quarter':
        rolling_returns = get_client_quarterly_rolling_returns(client_nv, fund_type, index_code)
    else:
        rolling_returns = get_client_yearly_rolling_returns(client_nv, fund_type, index_code)

    return rolling_returns


def cal_client_indicators_by_period(index_code, start_date, end_date, cum_income):
    """
    通过客户所有历史每日盈亏、收益率数据，计算在所选时段的累计收益率、动态回撤、累计盈亏、以及收益风险指标。

    Parameters
    ----------
    index_code
    start_date
    end_date
    cum_income

    Returns
    -------

    """
    if len(cum_income) >= 2:
        client_daily_return = cum_income[['EndDate', 'sum_last_return']]
        client_daily_return = client_daily_return.rename(columns={'EndDate': 'tradingDay',
                                                                  'sum_last_return': 'client_return'})
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        if not index_price.empty:
            index_price['index_return'] = index_price['close'] / index_price['close'].shift(1) - 1
            index_price = index_price.rename(columns={'EndDate': 'tradingDay'})
            index_price['tradingDay'] = pd.to_datetime(index_price['tradingDay'])
        else:
            index_price = pd.DataFrame(columns=['tradingDay', 'close', 'index_return'])
        index_price = index_price[
            (index_price['tradingDay'] > start_date) & (index_price['tradingDay'] <= end_date)]
        client_daily_return = client_daily_return[(client_daily_return['tradingDay'] > start_date)
                                                  & (client_daily_return['tradingDay'] <= end_date)]
        client_return = pd.merge(index_price[['tradingDay', 'index_return']],
                                 client_daily_return, on='tradingDay', how='outer')
        client_return = client_return.sort_values(by='tradingDay')
        client_return = client_return.fillna(0)
        # client_return.loc[client_return['tradingDay'] == client_return['tradingDay'].min(), 'index_return'] = 0
        # client_return.loc[client_return['tradingDay'] == client_return['tradingDay'].min(), 'client_return'] = 0
        # 以下模块计算客户、指数的收益风险指标
        ind = client_return.copy()
        ind = ind.rename(columns={'tradingDay': 'EndDate'})
        return_and_risk_indicators = calculate_indicators_by_portfolio_return(ind)
    else:
        return_and_risk_indicators = pd.DataFrame()

    return return_and_risk_indicators


def get_client_indicators(request_id, type, user_id, client_id,
                          index_code, start_date, end_date, dividend_reinvest=False):
    """
    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    Parameters
    ----------
    request_id
    type
    user_id
    client_id
    index_code
    start_date
    end_date
    dividend_reinvest

    Returns
    -------

    """
    if dividend_reinvest:
        dividend_reinvest = 1
    else:
        dividend_reinvest = 0
    cum_income, total_dividend = total_profit(user_id, client_id, dividend_reinvest)  # 客户每日的盈亏、收益率
    last_tradingday = get_last_tradingday_before_date(start_date)
    result = cal_client_indicators_by_period(index_code, last_tradingday, end_date, cum_income)
    # if not result.empty:
    #     cum_income = cum_income.rename(columns={'EndDate': 'tradingDay', 'sum_cum_profit': 'net_income'})
    #     cum_income = cum_income[['tradingDay', 'net_income']]

    return result


def modify_client_transaction_to_date(client_transaction, split_all_day, split_all_ratio):
    """
    将所有申购和赎回的数额根据拆分情况折算成最初一笔申购时的数额

    Parameters
    ----------
    client_transaction
    split_all_day
    split_all_ratio

    Returns
    -------

    """
    client_transaction['ratio'] = 1
    for day, ratio in zip(split_all_day, split_all_ratio):
        # 循环计算各个交易日拆分比例累积
        yn = (client_transaction.tradingDay <= day).tolist()
        # yn为跟client_transaction一样长的list，值为False或True，大于等于拆分日期的位置为True
        r_list = np.array([ratio if i else 1 for i in yn])
        # yn中为False的位置，r_list = 1，为True的位置，r_list = 拆分比例
        client_transaction['ratio'] = client_transaction['ratio'] * r_list
    client_transaction['amount_refined'] = client_transaction['amount'] * client_transaction['ratio']
    # 将在各个交易日的交易份额除以当天和之前的拆分系数累计，相当于将所有申购和赎回的数额折算成最初一笔申购时的数额
    return client_transaction


def get_fund_nv_by_date(secucode, date):
    try:
        query = """
        select secucode, end_date, unitnv
        from mf_return
        where secucode = '%s'
        and end_date <= '%s'
        order by end_date desc 
        limit 1
        """ % (secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def update_client_holding_by_code_and_quarter(user_id, client_id, fund_secucode, dividend_reinvest):
    # 获取基金的历史InnerCode
    fund_innercode = get_fund_innercodes([fund_secucode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    # 获取该基金的交易记录
    client_transaction = get_client_transaction(user_id, client_id, fund_secucode, dividend_reinvest)
    if client_transaction.empty:
        conn = DbUtil.get_conn('zhijunfund')
        conn.autocommit(False)
        cursor = conn.cursor()
        try:
            cursor.execute("""
                        delete from client_holding_by_quarter
                        where user_id = %s and client_id = %s and secucode = '%s' and dividend_reinvest = %s
                        """ % (user_id, client_id, fund_secucode, dividend_reinvest))
            conn.commit()
        except Exception as e:
            conn.rollback()
            return 0
        finally:
            cursor.close()
        return {'client holding by quarter updated'}
    client_transaction = client_transaction.sort_values('tradingDay').reset_index(drop=True)

    initial = str(client_transaction.tradingDay.min().date())  # 该基金的最早交易日

    # 获取需要计算持仓的季度日
    today = pd.to_datetime(dt.datetime.today().strftime('%Y-%m-%d'))
    last_nv = get_fund_nv_by_date(fund_secucode, today)
    # logger.info(client_transaction.tradingDay)
    if last_nv.empty:
        return {'no update'}
    last_date = last_nv['end_date'].iloc[0]
    # logger.info(initial)
    # logger.info((pd.date_range(pd.to_datetime(initial), last_date + pd.offsets.QuarterBegin(1), freq='Q')))
    date_list = list(pd.date_range(pd.to_datetime(initial), last_date + pd.offsets.QuarterBegin(1), freq='Q'))
    date_list = [date for date in date_list if date <= last_date]
    date_list = date_list + [last_date]
    date_list = sorted(np.unique(date_list).tolist())
    split_all = get_splits(fund_innercodes, initial, today)  # 获取该基金在最早交易日和今日之间的分拆数据
    amount_list = list()
    for date in date_list:
        # logger.info(date)
        amount_by_date = list()
        transaction_by_date = client_transaction[client_transaction['tradingDay'] <= date]
        split_by_date = split_all[split_all['ActualSplitDay'] <= date]
        split_day_by_date = split_by_date.ActualSplitDay.tolist()
        split_all_ratio_by_date = split_by_date.AFSplitRatio.tolist()
        transaction_by_date = modify_client_transaction_to_date(transaction_by_date, split_day_by_date,
                                                                split_all_ratio_by_date)
        transaction_by_date['amount_refined'] = round(transaction_by_date['amount_refined'], 2)
        transaction_by_date['amount_refined'] = transaction_by_date['amount_refined'] * transaction_by_date[
            'transaction']
        transaction_by_date['holding_amount'] = transaction_by_date['amount_refined'].cumsum()
        holding_amount = transaction_by_date['holding_amount'].iloc[-1]
        unitnv = get_fund_nv_by_date(fund_secucode, date)
        if unitnv.empty:
            unitnv = 1
        else:
            unitnv = unitnv['unitnv'].iloc[0]
        amount_by_date.append(date)
        amount_by_date.append(holding_amount)
        amount_by_date.append(unitnv)
        amount_list.append(amount_by_date)
    amount_list = pd.DataFrame(amount_list)
    amount_list.columns = ['end_date', 'amount', 'unitnv']
    amount_list['secucode'] = fund_secucode
    amount_list['client_id'] = client_id
    amount_list['user_id'] = user_id
    amount_list = amount_list[amount_list['amount'] != 0]
    amount_list['dividend_reinvest'] = dividend_reinvest
    DbHandleUtil.save('client_holding_by_quarter', amount_list, 'zhijunfund', ext_sql="""
    delete from client_holding_by_quarter where secucode = '{fund_secucode}' and client_id = {client_id} and user_id = {user_id}
    and dividend_reinvest = {dividend_reinvest}
    """.format(fund_secucode=fund_secucode, client_id=client_id, user_id=user_id, dividend_reinvest=dividend_reinvest))

    return {'if success: success'}


def get_reinvest_client_transaction_for_one_fund(user_id, client_id, SecuCode, TradingDay):
    try:
        query = """
        select * 
        from client_transaction
        where create_user = %s
        and client_id = %s
        and secuCode = '%s'
        and status = 'new'
        and tradingDay < '%s'
        and dividend_reinvest = 1
        """ % (user_id, client_id, SecuCode, TradingDay)
        client_transaction = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return client_transaction
    finally:
        pass


def get_fund_unitnv(secucode, date):
    query = """
    select secucode, end_date, unitnv
    from mf_return
    where secucode = '{secucode}'
    and end_date = '{date}'

    """.format(secucode=secucode, date=date)
    fund_nv = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_nv


def update_reinvest_transactions_for_one_fund(request_id, type, user_id, client_id, secuCode, **kwargs):
    fund_innercode = get_fund_innercodes([secuCode])
    fund_innercode = fund_innercode['InnerCode'].iloc[0]
    fund_innercodes = get_hist_innercodes(fund_innercode)
    fund_innercodes = fund_innercodes['InnerCode'].tolist()
    start_date = kwargs.get('start_date')
    today = str(dt.date.today())
    if not start_date:
        transactions = get_reinvest_client_transaction_for_one_fund(user_id, client_id, secuCode, today)
        start_date = transactions['tradingDay'].min()
    dividend = get_dividends(fund_innercodes, start_date, today)
    dividend = dividend[~dividend['ReinvestDay'].isnull()]
    if dividend.empty:
        return pd.DataFrame()
    dividend_dates = pd.to_datetime(dividend['ExRightDate'].unique().tolist())

    for date in dividend_dates:
        transactions_by_date = get_reinvest_client_transaction_for_one_fund(user_id, client_id, secuCode, date)
        holding_amounts = get_holding_amount_by_transactions(request_id, type, transactions_by_date, date,
                                                             dividend_reinvest=1)
        if len(holding_amounts) == 0:
            continue
        holding_amount = holding_amounts['holding_amount']
        if holding_amount.empty:
            continue
        dividend_amount = dividend[dividend['ExRightDate'] == date]['ActualRatioAfterTax'].iloc[0]
        reinvest_day = dividend[dividend['ExRightDate'] == date]['ReinvestDay'].iloc[0]
        fund_type = get_fund_type_by_date(secuCode, date)
        fund_type = fund_type['first_class_type'].iloc[0]
        if fund_type == '货币市场基金':
            nv = 1
        else:
            fund_nv = get_fund_unitnv(secuCode, date)
            if fund_nv.empty:
                continue
            else:
                nv = fund_nv['unitnv'].iloc[0]

        reinvest_amount = holding_amount['amount'].iloc[0] * dividend_amount / (10 * nv)
        logger.info(reinvest_amount)
        if not pd.isnull(reinvest_amount):
            reinvest_amount = "%.6f" % reinvest_amount
            reinvest_amount = float(re.findall(r"\d{1,}?\.\d{2}",
                                               str(reinvest_amount))[0])
        else:
            continue
        conn = DbUtil.get_conn('zhijunfund')
        conn.autocommit(False)
        cursor = conn.cursor()
        try:
            cursor.execute("""
                        update client_transaction set update_time = sysdate(), status = 'delete'
                        where create_user = %s and client_id = %s and secuCode = '%s' and reinvest_shares = 1
                        and tradingDay = '%s' and status = 'new'
                        """ % (user_id, client_id, secuCode, reinvest_day))
            conn.commit()
        except Exception as e:
            conn.rollback()
            return 0
        finally:
            cursor.close()

        df = pd.DataFrame({'client_id': [client_id], 'secuCode': [secuCode], 'innercode': [fund_innercode],
                           'tradingDay': [reinvest_day], 'costNV': [nv], 'transaction': [1], 'amount': reinvest_amount,
                           'status': ['new'], 'create_time': [pd.Timestamp('now')], 'create_user': [user_id],
                           'update_user': [user_id], 'TransactionFee': ['0.00元'], 'dividend_reinvest': [1],
                           'reinvest_shares': [1]})
        # logger.info(df.T)
        DbHandleUtil.save('client_transaction', df, 'zhijunfund')

    return {'if_success': 'success'}


def get_all_transactions():
    query = """
    select client_id, secuCode, innercode, tradingDay, costNV, transaction, amount, status, create_user, 
    update_user, TransactionFee, dividend_reinvest, reinvest_shares
    from client_transaction
    where status = 'new'
    and dividend_reinvest = 0 
    """
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return df


def calculate_hist_dividend_reinvest_transactions(request_id, type):
    client_transactions = get_all_transactions()
    df = client_transactions.drop_duplicates(subset=['client_id', 'create_user', 'secuCode'], keep='first')
    data_num = len(df)
    for i in range(data_num):
        # i = i+1042
        logger.info('%s out of %s loop' % (i, data_num))
        # df_i = df.iloc[i]
        client_id = df['client_id'].iloc[i]
        user_id = df['create_user'].iloc[i]
        SecuCode = df['secuCode'].iloc[i]
        logger.info('client_id: %s' % client_id)
        logger.info('user_id: %s' % user_id)
        logger.info('secucode: %s' % SecuCode)
        df_sub = df[(df['client_id'] == client_id) & (df['create_user'] == user_id) & (df['secuCode'] == SecuCode)]
        df_sub['dividend_reinvest'] = 1
        df_sub['create_time'] = pd.Timestamp('now')

        DbHandleUtil.save('client_transaction', df_sub, 'zhijunfund')
        logger.info('save success')
        dates = sorted(pd.to_datetime(df_sub['tradingDay'].unique().tolist()))
        for date in dates:
            kwargs = {'start_date': date}
            data = update_reinvest_transactions_for_one_fund(request_id, type, user_id, client_id, SecuCode, **kwargs)

    return {'if_success': 'success'}


# %%
if __name__ == '__main__':
    # 展示所有列
    pd.set_option('display.max_columns', None)
    user_id = 1
    client_id = 2006
    logger.info('start')
    fund_type = '普通股票基金'
    end_date = '2025-08-28'
    index_code = 'CN6070'
    dividend_reinvest = 1
    df = get_client_period_return('', '', user_id, client_id, fund_type, end_date, index_code,
                             dividend_reinvest)

    # df = calculate_client_return_decomposition('', '', user_id, client_id, '2019-01-04', '2024-08-01', 1)
    # print(df)
    # logger.info('finish')
    # df = calculate_client_return_decomposition('', '', user_id, client_id, '2019-01-04', '2024-08-01', 1)
    print(df)
    logger.info('finish')
    #
    # TradingDay = str(dt.date.today())
    # fund_secucode = '450009'
    # fund_innercode = 11877
    # request_id = '11111111111111'
    # type = 'minimum_purchase'
    # index_code = '000300'
    # start_date = '2024-01-01'
    # end_date = '2024-04-10'
    # tradingDay = '2017-04-28'
    # dividend_reinvest = 1
    # fund_type = '增强指数混合基金'
    # freq = 'quarter'
    # transactions = [
    #     {"amount": 101214.57, "costNV": 1.534000, "innercode": 332952, "secuCode": "160127", "tradingDay": "2020-09-30",
    #      "transaction": 1, "transactionFee": "0%"}]
    # date = '2020-12-31'
    request_id = '1111'
    type = '2222'
    # user_id = 1
    # client_id = 60
    # secuCode = '240001'
    # index_codes = ['CN6070', 'CN6071', 'CN6072', '000300', 'H11001']
    result = get_page_index_cumulative_return(request_id, type)
    logger.info(result)
    # if_success = insert_into_client_holding(result, user_id, client_id, fund_secucode, dividend_reinvest)
    #
    # if_success = insert_into_client_holding_summary(result_summary, user_id, client_id, fund_secucode,
    #                                                 dividend_reinvest)
    # secuCode = '240001'
    #result, result_summary = calculate_client_holding_revenue(user_id, client_id, fund_innercode, fund_secucode, dividend_reinvest)
    #logger.info(result_summary)
    #if_success = insert_into_client_holding(result, user_id, client_id, fund_secucode, dividend_reinvest)

    #if_success = insert_into_client_holding_summary(result_summary, user_id, client_id, fund_secucode,
    #                                                dividend_reinvest)

    # res=get_client_indicators("request_id", "type", 1, 1796,"CN6071", "2023-05-11", "2024-05-10", "1")
    # print(res)