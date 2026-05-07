#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import re
import traceback
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger
from app.model.client_holding_analysis import get_holding_amount_by_transactions, get_fund_unitnv, \
    get_fund_type_by_date, modify_client_transaction, calculate_net_buy_transaction, get_fund_type_by_updatetime, \
    calculate_added_by_split_and_div, calculate_holding_return_by_split_and_div, adjust_for_client_holding_insert, \
    adjust_for_client_holding_summary_insert, modify_client_transaction_to_date, update_client_holding_revenue, \
    add_client_holding_weight
from app.model.client_analysis_new import update_client_indicators


# 20231214 优化智君组合策略接口逻辑
# 组合策略发生变更需要重算时，调用该接口 fund_portfolio_recalculate，包括：
# 1 红利再投份额的记录生成（先删除交易明细表中的对应记录）
# 2 持仓数据重算（从建仓日开始重算;删除老数据-后端已处理）
# 3 更新数据表 client_holding_by_quarter（季度持仓份额和单位净值）
# 4 更新调仓前后权重表 SHZQ_FundPortfolio_Weight
# 5 重算组合指标和分布
# 6 重算状态更新 t_sys_client.client_status: 0-计算失败，1-计算成功，2-计算中

tn_transaction = 'zhijunfund.client_transaction'  # 交易明细表
tn_holding_quarter = 'zhijunfund.client_holding_by_quarter'  # 季度持仓份额和单位净值
tn_sys_client = 'zhijunfund.t_sys_client'
tn_weight = 'SHZQ_FundPortfolio_Weight'  # 组合策略-调仓前后权重


# 获取分红数据
def get_all_dividends(engine, df_transaction, code_mapping, fund_innercodes, today):
    start_date = df_transaction['tradingDay'].min()

    sql = """
        select InnerCode, ExRightDate, ReinvestDay, ActualRatioAfterTax 
        from jydb.MF_Dividend 
        where InnerCode in %s
        and ExRightDate between '%s' and '%s'
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)

    df_dividend = pd.read_sql(sql, engine)
    df_dividend['ExRightDate'] = df_dividend['ExRightDate'].astype(str).str[:10]
    # df_dividend['ReinvestDay'] = df_dividend['ReinvestDay'].astype(str).str[:10]
    df_dividend = df_dividend.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码
    df_dividend = df_dividend[~df_dividend['ReinvestDay'].isnull()]

    return df_dividend


# 获取拆分数据
def get_all_split(engine, df_transaction, code_mapping, fund_innercodes, today):
    start_date = df_transaction['tradingDay'].min()

    sql = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from jydb.MF_SharesSplit 
        where InnerCode in %s
        and ActualSplitDay between '%s' and '%s'
        and AFSplitRatio is not null
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)
    df_split = pd.read_sql(sql, engine)
    df_split['ActualSplitDay'] = df_split['ActualSplitDay'].astype(str).str[:10]
    df_split = df_split.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码

    return df_split


# 获取净值数据
def get_all_nv(engine, df_transaction, code_mapping, fund_innercodes, today):
    start_date = df_transaction['tradingDay'].min()

    sql = """
        select InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate 
        from jydb.MF_NetValue 
        where InnerCode in %s
        and EndDate between '%s' and '%s' 
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)

    df_nv = pd.read_sql(sql, engine)
    df_nv['EndDate'] = df_nv['EndDate'].astype(str).str[:10]
    df_nv = df_nv.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码

    return df_nv


# 获取基金数据
def get_fund_trans(engine, today):
    sql = f'''select distinct InnerCode, EstablishmentDate, TransCode 
              from jydb.MF_FundArchives 
              where EstablishmentDate < '{today}'
        '''
    df_trans = pd.read_sql(sql, engine)

    return df_trans


# 转型前后的代码映射关系 {转型前代码： 转型后代码}
def trans_mapping(df_trans, s_innercode):

    def get_lst(df_input):
        return df_input.sort_values(by='EstablishmentDate', ascending=False)['InnerCode'].to_list()

    s = df_trans.groupby('TransCode').apply(get_lst)  # mapping
    code_lst = [i for i in s.values if len(i) > 1]
    code_mapping = dict()
    for code in s_innercode:
        for i in code_lst:
            if code in i:
                for j in i[i.index(code) + 1:]:
                    code_mapping[j] = code
    return code_mapping


# 删除交易明细表中，该组合的所有红利再投份额记录
def delete_reinvest_shares(engine, user_id, client_id):
    with engine.connect() as conn:
        sql = f'''delete from {tn_transaction} 
                  where create_user={user_id} and client_id={client_id} and reinvest_shares=1
        '''
        conn.execute(sql)


# 删除交易明细表中，该组合的所有红利再投份额记录
def delete_holding_quarter(engine, user_id, client_id):
    with engine.connect() as conn:
        sql = f'''delete from {tn_holding_quarter} 
                  where user_id={user_id} and client_id={client_id}
        '''
        conn.execute(sql)


# 获取红利再投的交易明细
def get_transaction_reinvest(engine, user_id, client_id):
    sql = f'''select secuCode, innercode, tradingDay, costNV, transaction, amount, TransactionFee, reinvest_shares
              from {tn_transaction} 
              where create_user={user_id} and client_id={client_id} and status='new' and dividend_reinvest=1
        '''
    df_transaction = pd.read_sql(sql, engine)
    df_transaction['tradingDay'] = df_transaction['tradingDay'].astype(str).str[:10]
    return df_transaction


# 获取基金对应的转型前后映射关系
def get_client_trans_mapping(df_transaction, df_trans):
    s_innercode = df_transaction['innercode'].drop_duplicates().sort_values()
    # logger.info(f's_innercode: {len(s_innercode)}')

    # 获取基金对应的转型前后映射关系
    code_mapping = trans_mapping(df_trans, s_innercode)  # s_innercode 升序，考虑到转型前后都有交易的情况
    return code_mapping


#
def get_fund_innercodes(df_transaction, code_mapping):
    s_innercode = df_transaction['innercode'].drop_duplicates()
    fund_innercodes = set(s_innercode)
    fund_innercodes.update(code_mapping.keys())  # 增加转型前的代码
    return fund_innercodes


# 生成红利再投份额的明细记录：dividend_reinvest=1 and reinvest_shares=1 and transaction=1
def get_reinvest_shares(engine, user_id, client_id, df_trans, today):
    logger.info("exec get_reinvest_shares")

    # 删除交易明细表中，该组合的所有红利再投份额记录
    delete_reinvest_shares(engine, user_id, client_id)
    logger.info(f'client_id: {client_id} delete_reinvest_shares finish')

    # 获取红利再投的交易明细
    df_transaction = get_transaction_reinvest(engine, user_id, client_id)
    logger.info(f'df_transaction: {len(df_transaction)}')
    if len(df_transaction) == 0:
        return None

    # 获取基金对应的转型前后映射关系
    code_mapping= get_client_trans_mapping(df_transaction, df_trans)

    # 组合所有基金代码：含转型前的代码
    fund_innercodes = get_fund_innercodes(df_transaction, code_mapping)
    logger.info(f'fund_innercodes: {len(fund_innercodes)}')

    # 查询组合中所有基金（所有历史代码）从建仓日到当天的分红数据
    # InnerCode, ExRightDate, ReinvestDay, ActualRatioAfterTax
    df_dividend = get_all_dividends(engine, df_transaction, code_mapping, fund_innercodes, today)
    logger.info(f'df_dividend: {len(df_dividend)}')

    # 循环每个基金，生成该基金的再投份额记录 ----------------------------------
    secu_list = df_transaction['secuCode'].unique().tolist()
    logger.info(f'secu_list: {len(secu_list)}')
    df_list = []
    for secuCode in secu_list:
        df_transaction_sub = df_transaction[df_transaction['secuCode'] == secuCode]
        start = df_transaction_sub['tradingDay'].min()
        innercode = df_transaction_sub['innercode'].iloc[0]

        # 该基金对应的分红数据
        if innercode in code_mapping:
            dividend_code = code_mapping.get(innercode)
        else:
            dividend_code = innercode
        df_dividend_sub = df_dividend[(df_dividend['InnerCode'] == dividend_code) & (df_dividend['ExRightDate'] > start)]
        if df_dividend_sub.empty:  # 如果该基金无分红，跳过
            continue

        # 循环分红行权日
        dividend_dates = df_dividend_sub['ExRightDate'].unique().tolist()
        for date in dividend_dates:
            # 获取行权日之前的持仓份额
            transactions_by_date = df_transaction_sub[df_transaction_sub['tradingDay'] < date]
            holding_amounts = get_holding_amount_by_transactions('', '', transactions_by_date, date, dividend_reinvest=1)
            if len(holding_amounts) == 0:
                continue

            holding_amount = holding_amounts['holding_amount']
            if holding_amount.empty:
                continue

            dividend_amount = df_dividend_sub[df_dividend_sub['ExRightDate'] == date]['ActualRatioAfterTax'].iloc[0]
            reinvest_day = df_dividend_sub[df_dividend_sub['ExRightDate'] == date]['ReinvestDay'].iloc[0]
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
            # logger.info(reinvest_amount)
            if not pd.isnull(reinvest_amount):
                reinvest_amount = "%.6f" % reinvest_amount
                reinvest_amount = float(re.findall(r"\d{1,}?\.\d{2}", str(reinvest_amount))[0])
            else:
                continue

            df = pd.DataFrame({'client_id': [client_id], 'secuCode': [secuCode], 'innercode': [innercode],
                               'tradingDay': [reinvest_day], 'costNV': [nv], 'transaction': [1], 'amount': reinvest_amount,
                               'status': ['new'], 'create_time': [pd.Timestamp('now')], 'create_user': [user_id],
                               'update_user': [user_id], 'TransactionFee': ['0.00元'], 'dividend_reinvest': [1],
                               'reinvest_shares': [1]})
            df_list.append(df)

    if len(df_list) > 0:
        df_result = pd.concat(df_list, ignore_index=True)
    else:
        df_result = None

    return df_result


def get_trading_day(engine, start_date, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start_date}' and TradingDate < '{today}'
              order by TradingDate
    '''

    df = pd.read_sql(sql, engine)
    df['TradingDate'] = df['TradingDate'].astype(str).str[:10]
    return df


# 读取组合交易明细
def get_transaction(user_id, client_id):
    engine = DbUtil.get_engine('jywinnet')

    # 获取组合交易明细
    sql = f'''select secuCode, innercode, tradingDay, transaction, amount, dividend_reinvest, reinvest_shares, 
                    TransactionFee, costNV
              from {tn_transaction} 
              where create_user={user_id} and client_id={client_id} and status='new'
    '''
    df_transaction = pd.read_sql(sql, engine)
    df_transaction['tradingDay'] = df_transaction['tradingDay'].astype(str).str[:10]
    return df_transaction


# 获取最新交易日的持仓数据
def get_holding_latest(user_id, client_id, df_transaction):
    logger.info(f'get_holding_latest ......')
    # 循环每个基金 ---------------------------------------------------------------------------
    secu_list = df_transaction['secuCode'].unique().tolist()
    for secuCode in secu_list:
        innercode = df_transaction[df_transaction['secuCode'] == secuCode]['innercode'].iloc[0]
        update_client_holding_revenue('', '', user_id, client_id, innercode, secuCode)


# 获取从建仓日到今天的持仓数据
def get_holding_from_start_to_now(user_id, client_id, df_transaction, code_mapping, df_dividend, df_split, df_nv):
    logger.info("exec get_holding_from_start_to_now")
    engine = DbUtil.get_engine('jywinnet')
    dividend_reinvests = [0, 1]
    today = str(datetime.date.today())

    # 生成区间中的交易日列表，不含两端日期: (start_date, today)
    start_date = df_transaction['tradingDay'].min()
    df_tradingdays = get_trading_day(engine, start_date, today)  # TradingDate

    df_result_list = []
    df_result_summary_list = []
    for dividend_reinvest in dividend_reinvests:
        for date in df_tradingdays['TradingDate'].tolist():
            logger.info(f'date: {date}  dividend_reinvest: {dividend_reinvest}')
            result, result_summary = calculate_client_holding_revenue(df_transaction, user_id, client_id, date, dividend_reinvest,
                                                                      code_mapping, df_dividend, df_split, df_nv)
            df_result_list.append(result)
            df_result_summary_list.append(result_summary)

    df_result_list = [i for i in df_result_list if i is not None]
    df_result_summary_list = [i for i in df_result_summary_list if i is not None]
    if len(df_result_list) > 0:
        result = pd.concat(df_result_list, ignore_index=True)
    else:
        result = None

    if len(df_result_summary_list) > 0:
        result_summary = pd.concat(df_result_summary_list, ignore_index=True)
    else:
        result_summary = None

    return result, result_summary


# 更新数据表 client_holding_by_quarter（季度持仓份额和单位净值）
def update_client_holding_by_quarter(user_id, client_id, df_transaction, df_split, df_nv, code_mapping):
    logger.info(f'exec update_client_holding_by_quarter')
    engine = DbUtil.get_engine('jywinnet')
    dividend_reinvests = [0, 1]

    # 删除老数据
    delete_holding_quarter(engine, user_id, client_id)
    logger.info(f'client_id: {client_id} delete_holding_quarter finish')

    secu_list = df_transaction['secuCode'].unique().tolist()
    df_result_list = []
    for dividend_reinvest in dividend_reinvests:
        for secuCode in secu_list:
            # 该基金的交易明细 --------------------------------------
            client_transaction = df_transaction[(df_transaction['secuCode'] == secuCode)
                                                & (df_transaction['dividend_reinvest'] == dividend_reinvest)] \
                .sort_values('tradingDay').reset_index(drop=True)
            if client_transaction.tradingDay.empty:
                continue

            innercode = client_transaction['innercode'].iloc[0]
            start = client_transaction.tradingDay.min() # 该基金的最早交易日

            # 该基金对应的拆分数据 -----------------------------------------
            if innercode in code_mapping:
                dividends_split_code = code_mapping.get(innercode)
            else:
                dividends_split_code = innercode
            split_all = df_split[(df_split['InnerCode'] == dividends_split_code) & (df_split['ActualSplitDay'] > start)]

            # 获取需要计算持仓的季度日
            last_nv = df_nv[df_nv['InnerCode'] == dividends_split_code]
            if last_nv.empty:
                continue
            last_date = last_nv['EndDate'].sort_values(ascending=False).iloc[0]
            last_date = pd.to_datetime(last_date)
            date_list = list(pd.date_range(pd.to_datetime(start), last_date + pd.offsets.QuarterBegin(1), freq='Q'))
            date_list = [str(date)[:10] for date in date_list if date <= last_date]
            date_list = date_list + [str(last_date)[:10]]
            date_list = sorted(date_list)

            amount_list = list()
            for date in date_list:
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

                unitnv = df_nv[(df_nv['InnerCode'] == dividends_split_code) & (df_nv['EndDate'] <= date)]
                if unitnv.empty:
                    unitnv = 1
                else:
                    unitnv = unitnv['UnitNV'].sort_values(ascending=False).iloc[0]
                amount_by_date.append(date)
                amount_by_date.append(holding_amount)
                amount_by_date.append(unitnv)
                amount_list.append(amount_by_date)
            amount_list = pd.DataFrame(amount_list)
            amount_list.columns = ['end_date', 'amount', 'unitnv']
            amount_list['secucode'] = secuCode
            amount_list['client_id'] = client_id
            amount_list['user_id'] = user_id
            amount_list = amount_list[amount_list['amount'] != 0]
            amount_list['dividend_reinvest'] = dividend_reinvest

            df_result_list.append(amount_list)

    if len(df_result_list) > 0:
        df_result = pd.concat(df_result_list, ignore_index=True)
    else:
        df_result = pd.DataFrame()

    return df_result


# 计算交易日date对应的持仓数据
def calculate_client_holding_revenue(df_transaction, user_id, client_id, date, dividend_reinvest, code_mapping,
                                     df_dividend, df_split, df_nv):
    logger.info(f'exec calculate_client_holding_revenue')

    # 循环每个基金 ---------------------------------------------------------------------------
    secu_list = df_transaction['secuCode'].unique().tolist()
    df_result_list = []
    df_result_summary_list = []
    for secuCode in secu_list:
        # 该基金 date交易日之前的交易明细 --------------------------------------
        client_transaction = df_transaction[(df_transaction['secuCode'] == secuCode)
                                            & (df_transaction['tradingDay'] <= date)
                                            & (df_transaction['dividend_reinvest'] == dividend_reinvest)]\
            .sort_values('tradingDay').reset_index(drop=True)
        if client_transaction.tradingDay.empty:
            continue

        innercode = client_transaction['innercode'].iloc[0]
        start = client_transaction.tradingDay.min()  # 该基金的最早交易日

        # 该基金对应的拆分数据 -----------------------------------------
        if innercode in code_mapping:
            dividends_split_code = code_mapping.get(innercode)
        else:
            dividends_split_code = innercode
        split_all = df_split[(df_split['InnerCode'] == dividends_split_code) & (df_split['ActualSplitDay'] <= date) &
                             (df_split['ActualSplitDay'] > start)]
        split_all_day = split_all.ActualSplitDay.tolist()  # 该基金的拆分日期
        split_all_ratio = split_all.AFSplitRatio.tolist()  # 该基金的拆分比例

        client_transaction_m = client_transaction.copy()
        client_transaction_m['tradingDay'] = pd.to_datetime(client_transaction_m['tradingDay'])
        client_transaction = modify_client_transaction(client_transaction_m, split_all_day, split_all_ratio)
        client_transaction['tradingDay'] = client_transaction['tradingDay'].astype(str).str[:10]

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
            # 如果已被全部赎回，说明当前没有持有该基金
            continue

        ## Step 4:
        start_date = cum_buy_refined[cum_buy_refined + sell_sum_refined > 0].index[0]  # 当前持有份额的第一个交易日
        buy_daily_sum_refined.name = 'amount'
        reinvest_by_daily_sum_refined.name = 'reinvest_amount'
        buy_daily_sum_refined = pd.concat([buy_daily_sum_refined, reinvest_by_daily_sum_refined], axis=1)
        buy_daily_sum_refined.index = buy_daily_sum_refined.index.astype('str')
        net_buy_transaction_refined = buy_daily_sum_refined[buy_daily_sum_refined.index >= start_date]
        net_buy_transaction_refined['amount'].iloc[0] = cum_buy_refined[start_date] + sell_sum_refined  # 在start_date申购的份额目前剩余的份额
        net_buy_transaction_refined['reinvest_amount'] = net_buy_transaction_refined['reinvest_amount'].fillna(0)
        # net_buy_transaction_refined = net_buy_transaction_refined.set_index(
        #     pd.to_datetime(net_buy_transaction_refined.index))

        client_transaction = client_transaction.reset_index(drop=True)
        for i in np.where(client_transaction.tradingDay >= start_date)[0]:
            if re.findall(r'%$', client_transaction.iloc[i].TransactionFee) == []:  # 将固定费用取出直接当作手续费
                client_transaction.loc[i, 'fee'] = float(client_transaction.iloc[i].TransactionFee[:-1])
            else:  # 将百分比费率取出，计算手续费
                fee = float(client_transaction.iloc[i].TransactionFee[:-1]) / 100
                client_transaction.loc[i, 'fee'] = fee * client_transaction.loc[i]['costNV'] * client_transaction.loc[i][
                    'amount']
        ## Step 5:
        unique_ratio = client_transaction[['tradingDay', 'ratio']].drop_duplicates().set_index('tradingDay')
        net_buy_transaction = calculate_net_buy_transaction(net_buy_transaction_refined, unique_ratio)

        ## Step 6:
        unit_net = df_nv[(df_nv['InnerCode'] == dividends_split_code) & (df_nv['EndDate'] <= date) &
                             (df_nv['EndDate'] >= start)]
        if dividend_reinvest == 0:
            dividend = df_dividend[(df_dividend['InnerCode'] == dividends_split_code) &
                                   (df_dividend['ExRightDate'] <= date) &
                                   (df_dividend['ExRightDate'] > start)]
        else:
            dividend = pd.DataFrame(columns=['InnerCode', 'ExRightDate', 'ReinvestDay', 'ActualRatioAfterTax'])

        fund_type = get_fund_type_by_updatetime(innercode)  # 获取该基金的基金类型
        split = split_all[split_all.ActualSplitDay >= start_date]
        nv_d = pd.merge(unit_net, dividend, how='left',
                        left_on=['InnerCode', 'EndDate'], right_on=['InnerCode', 'ExRightDate'])
        nv_d['ActualRatioAfterTax'] = nv_d['ActualRatioAfterTax'].fillna(0)
        transfee = client_transaction[['tradingDay', 'fee']]
        fee_sum = transfee.groupby('tradingDay')['fee'].sum().reset_index()
        merged = calculate_added_by_split_and_div(net_buy_transaction, nv_d, split)
        # merged.EndDate = merged.EndDate.apply(pd.to_datetime)
        merged = pd.merge(merged, fee_sum, how='left', left_on='EndDate', right_on='tradingDay')
        merged = merged.drop_duplicates()
        trans_remain = transfee[transfee.fee.notna()]
        bstart = trans_remain[trans_remain.tradingDay < merged.EndDate.min()]
        # transaction fee before start date
        merged.loc[0, 'fee'] = max(0, merged.loc[0, 'fee']) + max(0, bstart.fee.cumsum().max())

        if len(unit_net) == 0:
            # last_trading_day = pd.to_datetime(date)
            # merged.EndDate = pd.to_datetime(date)
            last_trading_day = date
            merged.EndDate = date
            merged.added = 1
            merged.UnitNV = 1
            merged.InnerCode = innercode
        else:
            last_trading_day = unit_net.EndDate.tolist()[-1]
        merged = calculate_holding_return_by_split_and_div(merged, unit_net, fund_type, last_trading_day)

        # 计算当前持有份额的收益
        merged['EndDate'] = pd.to_datetime(merged['EndDate'])
        last_trading_day = pd.to_datetime(last_trading_day)
        result = adjust_for_client_holding_insert(merged, last_trading_day, user_id, client_id, secuCode,
                                                  innercode, dividend_reinvest)
        df_result_list.append(result)
        result_summary = adjust_for_client_holding_summary_insert(result, last_trading_day, user_id, client_id, secuCode,
                                                                  innercode, dividend_reinvest)
        df_result_summary_list.append(result_summary)

    logger.info(f'df_result_list: {len(df_result_list)}')
    logger.info(f'df_result_summary_list: {len(df_result_summary_list)}')

    if len(df_result_list) > 0:
        result = pd.concat(df_result_list, ignore_index=True)
    else:
        result = None

    if len(df_result_summary_list) > 0:
        result_summary = pd.concat(df_result_summary_list, ignore_index=True)
    else:
        result_summary = None

    return result, result_summary


# 更新组合的计算状态
def update_client_status(user_id, client_id, status):
    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'''update {tn_sys_client} set client_status = {status}
                  where create_user={user_id} and client_id={client_id}
        '''
        conn.execute(sql)


# 批处理-组合策略调仓前后权重
def update_adjust_weight_his(user_id, client_id, df_transaction, df_result_summary):
    # df_transaction: secuCode, innercode, tradingDay, transaction, amount, dividend_reinvest
    # df_result_summary: user_id, client_id, SecuCode, InnerCode, EndDate, UnitNV, holding_balance, dividend_reinvest
    logger.info(f'update_adjust_weight_his .........')
    df_result_summary['EndDate'] = df_result_summary['EndDate'].astype(str).str[:10]

    # 删除老数据
    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'''delete from {tn_weight} where PortfolioID={client_id} '''
        conn.execute(sql)

    dividend_reinvests = [0, 1]
    adjust_days = df_transaction['tradingDay'].drop_duplicates().sort_values(ascending=True)
    df_list = []
    for dividend_reinvest in dividend_reinvests:
        for adjust_day in adjust_days:  # 循环调仓日
            # 查询调仓后持有的基金
            df_after = df_result_summary[(df_result_summary['EndDate'] == adjust_day) &
                                         (df_result_summary['dividend_reinvest'] == dividend_reinvest) &
                                         (df_result_summary['holding_balance'] > 0)]
            df_after = df_after.drop_duplicates()
            if df_after.empty:
                continue

            sum = df_after['holding_balance'].sum()
            df_after['WeightAfter'] = round(df_after['holding_balance'] / sum, 4)
            df = df_after[['client_id', 'EndDate', 'SecuCode', 'InnerCode', 'WeightAfter', 'dividend_reinvest']]

            # 查询调仓前的基金
            day_before = df_result_summary[df_result_summary['EndDate'] < adjust_day]['EndDate'].max()
            if pd.isna(day_before):
                df['WeightBefore'] = 0
            else:
                df_before = df_result_summary[(df_result_summary['EndDate'] == day_before) &
                                             (df_result_summary['dividend_reinvest'] == dividend_reinvest) &
                                             (df_result_summary['holding_balance'] > 0)]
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
    else:
        df_result = None
        logger.info(f'adjust_data not found')

    return df_result


# 持仓数据入库
def write_db(df_result, df_result_summary, user_id, client_id):
    result_cnt = len(df_result)
    result_summary_cnt = len(df_result_summary)
    logger.info(f'df_result: {result_cnt}')
    logger.info(f'df_result_summary: {result_summary_cnt}')

    engine = DbUtil.get_engine('jywinnet')

    if result_cnt > 0:
        end_max = df_result['EndDate'].max()
        # 先删除老数据
        with engine.connect() as conn:
            sql = f'''delete from zhijunfund.client_holding
                      where user_id={user_id} and client_id={client_id}
            '''
            conn.execute(sql)
        logger.info(f'[client_holding] old_delete finish')

        df_result.loc[df_result['EndDate'] != end_max, 'status'] = 'inactive'
        # df_result.to_sql('client_holding', DbUtil.get_engine('zhijunfund'), if_exists='append', index=False)
        DbHandleUtil.save('client_holding', df_result, 'zhijunfund')  # 入库
        logger.info(f'[client_holding] write_db finish')

    if result_summary_cnt > 0:
        end_max = df_result_summary['EndDate'].max()
        # 先删除老数据
        with engine.connect() as conn:
            sql = f'''delete from zhijunfund.client_holding_summary
                      where user_id={user_id} and client_id={client_id}
            '''
            conn.execute(sql)
        logger.info(f'[client_holding_summary] old_delete finish')

        df_result_summary.loc[df_result_summary['EndDate'] != end_max, 'status'] = 'inactive'
        DbHandleUtil.save('client_holding_summary', df_result_summary, 'zhijunfund')  # 入库
        logger.info(f'[client_holding_summary] write_db finish')


# 异步调用接口：组合策略重算 --------------------------------------------------------------------
def fund_portfolio_recalculate(request_id, type, user_id, client_id, start_date=None):
    logger.info(f'fund_portfolio_recalculate .........')
    logger.info(f'user_id: {user_id}  client_id: {client_id}')

    # java 调用接口：{"request_id":"xxxxx", "type":"fund_portfolio_recalculate", ..., "exec_type":"async"}
    result = {'code': 0}  # 异步处理必须返回字典类型  key: code, error_message（失败才有）

    df_transaction = None
    code_mapping = None
    df_dividend = None
    df_split = None
    df_nv = None

    try:
        engine = DbUtil.get_engine('jywinnet')
        today = str(datetime.date.today())

        # 获取基金基本信息
        df_trans = get_fund_trans(engine, today)
        logger.info(f'df_trans: {len(df_trans)}')

        # 生成: 红利再投份额的明细记录 ---------------------------------------------
        df_reinvest_shares = get_reinvest_shares(engine, user_id, client_id, df_trans, today)
        if df_reinvest_shares is not None:
            logger.info(f'df_reinvest_shares: {len(df_reinvest_shares)}')
            DbHandleUtil.save('client_transaction', df_reinvest_shares, 'zhijunfund')  # 入库
            logger.info(f'[client_transaction] write_db finish')
        else:
            logger.info(f'no reinvest_shares')
        logger.info(f'get_reinvest_shares finish')

        # 查询基础数据 -------------------------------------------
        df_transaction = get_transaction(user_id, client_id)
        logger.info(f'df_transaction: {len(df_transaction)}')
        code_mapping = get_client_trans_mapping(df_transaction, df_trans)  # 获取基金对应的转型前后映射关系
        logger.info(f'code_mapping: {len(code_mapping)}')
        fund_innercodes = get_fund_innercodes(df_transaction, code_mapping)  # 组合所有基金代码：含转型前的代码
        logger.info(f'fund_innercodes: {len(fund_innercodes)}')
        df_split = get_all_split(engine, df_transaction, code_mapping, fund_innercodes, today)  # 获取组合拆分数据
        logger.info(f'df_split: {len(df_split)}')
        df_nv = get_all_nv(engine, df_transaction, code_mapping, fund_innercodes, today)  # 获取基金净值数据
        logger.info(f'df_nv: {len(df_nv)}')
        # 获取组合分红数据：所有基金（所有历史代码）从建仓日到当天的分红数据
        df_dividend = get_all_dividends(engine, df_transaction, code_mapping, fund_innercodes, today)
        logger.info(f'df_dividend: {len(df_dividend)}')

        # 更新季度持仓 client_holding_by_quarter（份额和单位净值） -----------------------
        df_result = update_client_holding_by_quarter(user_id, client_id, df_transaction, df_split, df_nv, code_mapping)
        logger.info(f'update_client_holding_by_quarter: {len(df_result)}')
        if len(df_result) > 0:
            DbHandleUtil.save('client_holding_by_quarter', df_result, 'zhijunfund')  # 入库
            logger.info(f'[client_holding_by_quarter] write_db finish')

        # 为了前端展示需求，先把最新交易日的持仓数据算出来
        get_holding_latest(user_id, client_id, df_transaction)
        logger.info(f'get_holding_latest finish')

        # 重算组合指标和分布 -----------------------------------------------------------
        update_client_indicators(request_id, type, user_id, client_id)
        logger.info(f'update_client_indicators finish')

        # 先给前后端写入计算完成的标记，持仓数据后续再计算 -------------------------
        # 重算状态更新 t_sys_client.client_status: 0-计算失败，1-计算成功
        update_client_status(user_id, client_id, 1)
        logger.info(f'update_client_status finish')

    except Exception as e:
        logger.info(f'Exception: {e}')
        error_msg = traceback.format_exc()
        logger.info(f'error_msg: {error_msg}')
        update_client_status(user_id, client_id, 0)
        result = {'code': 1, 'error_message': error_msg}

    try:
        # 更新持仓数据  ---------------------------------------------------------------------------------------------
        df_result, df_result_summary = get_holding_from_start_to_now(user_id, client_id, df_transaction, code_mapping,
                                                                     df_dividend, df_split, df_nv)
        if df_result_summary is not None:
            df_result_summary = add_client_holding_weight(df_result_summary)
            write_db(df_result, df_result_summary, user_id, client_id)

        # 批量计算调仓前后权重 ---------------------------------------------------
        if df_result_summary is not None:
            df_result = update_adjust_weight_his(user_id, client_id, df_transaction, df_result_summary)
            if df_result is not None:
                logger.info(f'update_adjust_weight_his: {len(df_result)}')
                df_result.to_sql(tn_weight, DbUtil.get_engine('jywinnet'), if_exists='append', index=False)
                logger.info(f'update_adjust_weight_his finish')

    except Exception as e:
        logger.info(f'Exception: {e}')
        error_msg = traceback.format_exc()
        logger.info(f'error_msg: {error_msg}')
        result = {'code': 1, 'error_message': error_msg}

    finally:
        return result


if __name__ == '__main__':
    # user_id = 0
    # client_id = 0
    request_id, type, start_date = None, None, None
    # fund_portfolio_recalculate(request_id, type, user_id, client_id, start_date)
