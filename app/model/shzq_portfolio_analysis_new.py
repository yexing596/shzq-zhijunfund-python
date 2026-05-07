#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
import statsmodels.api as sm
from functools import reduce

from app.model.fund_indicators_calculator_custom import get_client_indicators_custom
from app.utils import *
from app.common.log import logger
import pdb
from app.model.shzq_portfolio_performance import calc_one_portfolio_performance
from app.model.fund_return_risk import get_risk_earnings_new
from app.model.indicator_calculator_new import calculate_annualized_shape_single
import uuid
import multiprocessing

import warnings
warnings.filterwarnings('ignore', category=pd.core.common.SettingWithCopyWarning)
pd.set_option('display.max_columns', 20)  # 设置显示最大列数
# pd.set_option('display.max_rows', 200)  # 设置显示最大列数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 20240314 SP8组合分析优化 部分java端功能移至python端来实现
# 主要提供接口：
# 1 新建组合/增量调仓的计算 shzq_portfolio_calculate()
# 2 前端修改历史记录的重算更新 shzq_portfolio_update()
# 3 定时任务 update_all_holding_indicators()
# 4 组合每日累计收益率 portfolio_cum_return()
# 5 组合调仓单期超额收益 shzq_adjust_excess_return()
# 6 组合调仓多期统计指标 shzq_adjust_effect()

tn_sys_client = 't_sys_client'  # zhijunfund
tn_sys_user = 't_sys_user'  # zhijunfund
tn_transaction = 'client_transaction'  # zhijunfund 交易明细表
tn_transaction_his = 'client_transaction_his'  # zhijunfund 交易指令历史表
tn_client_nv = 'client_nv'
tn_holding = 'client_holding'  # zhijunfund
tn_holding_summary = 'client_holding_summary'  # zhijunfund
tn_holding_by_quarter = 'client_holding_by_quarter'  # zhijunfund 季度持仓份额和单位净值
tn_index_daily_quote = 'index_daily_quote'  # zhijunfund 指数的行情数据
tn_weight = 'SHZQ_FundPortfolio_Weight'  # 组合策略-调仓前后权重
tn_adjust_return = 'SHZQ_Portfolio_AdjustReturn'  # 组合策略-调仓超额收益
tn_adjust_effect = 'SHZQ_Portfolio_AdjustEffect'  # 组合策略-调仓效果
SHZQ_CustomIndex_NV = 'SHZQ_CustomIndex_NV'


# 接口：组合多期比例调仓（全量/增量）(生成交易明细，计算持仓、调仓前后权重和指标数据)
def shzq_portfolio_calculate(user_id, client_id, if_main, start_date, num, index_codes):
    # 输入：
    # if_main: 0-增量 1-全量
    # start_date: 持仓数据重算起始日期  str: xxxx-xx-xx
    # num：期初账户金额
    # index_codes: 组合的批次列表(每个调仓日对应一个批次)
    # 输出： 交易明细 持仓(每日及季度) 区间收益 指标 分布

    result = {'code': 0}  # 异步处理必须返回字典类型  key: code, error_message（失败才有）
    try:

        logger.info(f'shzq_portfolio_calculate ----------------------')
        logger.info(f'user_id: {user_id}  client_id: {client_id}  if_main: {if_main}')
        batch_id_lst = index_codes
        logger.info(f'batch_id_lst: {len(batch_id_lst)}')
        start_date = pd.to_datetime(start_date)
        logger.info(f'start_date: {start_date}')
        # --------------------------------------------------------
        engine = DbUtil.get_engine('jywinnet')
        today = str(datetime.date.today())
        td_last = get_trading_day_last(engine, today)
        logger.info(f'td_last: {td_last}')

        # 读取导入数据
        df_excel = get_excel_data(engine, batch_id_lst)
        if df_excel.empty:
            raise Exception(f'[get_excel_data] not found')
        # tradingDay, secuCode, percent(申购比例 如50%则为0.5), TransactionFee(交易手续费 值可能为 空、"3元"、"4%"三种格式)
        df_excel = df_excel.rename(columns={'trading_day': 'tradingDay', 'secu_code': 'secuCode',
                                            'trading_percent': 'percent', 'trading_poundage': 'TransactionFee'})

        # 调仓日期和批次的对应关系
        df_batch = df_excel[['batch_id', 'tradingDay']].drop_duplicates()
        logger.info(f'df_batch: {len(df_batch)}')
        batch_dict = dict(zip(df_batch['tradingDay'], df_batch['batch_id']))
        logger.info(f'batch_dict: {len(batch_dict)}')

        batch_start = df_excel['tradingDay'].min()
        logger.info(f'batch_start: {batch_start}')
        change_date_lst = df_excel['tradingDay'].drop_duplicates().sort_values().tolist()
        logger.info(f'change_date_lst: {len(change_date_lst)}')

        client_dividend_reinvest = get_dividend_reinvest_for_client(client_id)
        logger.info(f'client_dividend_reinvest: {client_dividend_reinvest}')

        # 数据库交易明细表中的交易明细(截止最近一个交易日的历史及提前录入的指令)
        # df_transaction_db = get_transaction(user_id, client_id)
        df_transaction_db = get_client_transaction(user_id, client_id, client_dividend_reinvest)
        logger.info(f'df_transaction_db: {len(df_transaction_db)}')

        money_total = None
        if if_main == 1:  # 0-增量 1-全量，只有全量时会有：期初账户金额
            money_total = num
            logger.info(f'money_total: {money_total}')
        else:  # 增量场景下，无历史明细会报错（数据库中 batch_start 之前的历史交易明细）
            df_transaction_old = df_transaction_db[df_transaction_db['tradingDay'] < batch_start]
            logger.info(f'[<batch_start] df_transaction_old: {len(df_transaction_old)}')
            if df_transaction_old.empty:
                raise Exception(f'[if_main=0] can not find history_transactions')

        # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
        df_trans = get_fund_trans(engine, today)
        logger.info(f'df_trans: {len(df_trans)}')

        df_excel = df_excel[['tradingDay', 'secuCode', 'percent', 'TransactionFee']]
        # 增加列：innercode
        df_excel = df_excel.join(df_trans.set_index('SecuCode'), on='secuCode')
        df_excel = df_excel.rename(columns={'InnerCode': 'innercode'})
        s_innercode = df_excel['innercode'].drop_duplicates()
        logger.info(f'[excel] s_innercode: {len(s_innercode)}')

        # 增加增量场景下，数据库中的基金
        if not df_transaction_db.empty:
            s_innercode2 = df_transaction_db['innercode'].drop_duplicates()
            s_innercode = s_innercode.append(s_innercode2).drop_duplicates()
            logger.info(f'[db_added] s_innercode: {len(s_innercode)}')

            establish_date = min(start_date, df_transaction_db['tradingDay'].min())  # 建仓日期
        else:
            establish_date = start_date
        logger.info(f'establish_date: {establish_date}')

        code_lst = get_code_lst(df_trans)
        code_mapping = trans_mapping_for_funds(code_lst, s_innercode)  # 转型前后映射关系
        logger.info(f'code_mapping: {len(code_mapping)}')
        fund_innercodes = set(s_innercode)
        fund_innercodes.update(code_mapping.keys())  # 组合所有基金代码（增加转型前的代码）
        logger.info(f'fund_innercodes: {len(fund_innercodes)}')

        # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
        # df_split = get_split_for_client(engine, start_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        df_split = get_split_for_client(engine, establish_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        logger.info(f'df_split: {len(df_split)}')

        # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
        df_nv = get_all_nv(engine, today, code_mapping, fund_innercodes)  # 获取基金净值数据

        # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
        # df_dividend = get_dividend_for_client(engine, start_date, today, code_mapping, fund_innercodes)
        df_dividend = get_dividend_for_client(engine, establish_date, today, code_mapping, fund_innercodes)
        logger.info(f'df_dividend: {len(df_dividend)}')

        # 基金类型: InnerCode, FundType
        df_fund_type = get_fund_type(engine, fund_innercodes)
        logger.info(f'df_fund_type: {len(df_fund_type)}')

        # 1 生成交易明细 --------------------------------------------------------------
        logger.info(f'start df_transaction_detail -------------------')
        df_excel = df_excel.replace({'innercode': code_mapping})
        df_im = df_excel[['secuCode', 'innercode', 'tradingDay', 'TransactionFee', 'percent']].copy()
        df_im = df_im.sort_values('tradingDay', ascending=True)
        df_im['dividend_reinvest'] = client_dividend_reinvest

        df_transaction_detail = calc_transaction_detail(start_date, batch_start, td_last, if_main, money_total, df_im,
                                                        df_transaction_db, df_split, df_nv, df_dividend,
                                                        df_fund_type, code_mapping, change_date_lst)
        df_transaction_detail['create_user'] = user_id
        df_transaction_detail['update_user'] = user_id
        df_transaction_detail['client_id'] = client_id
        df_transaction_detail['status'] = 'new'
        df_transaction_detail['dividend_reinvest'] = client_dividend_reinvest
        df_transaction_detail['batch_id'] = df_transaction_detail\
            .apply(lambda x: batch_dict.get(x['tradingDay']) if x['reinvest_shares'] == 0 else None, axis=1)
        logger.info(f'df_transaction_detail: {len(df_transaction_detail)}')

        # 交易明细入库 -------------------------------------------------
        engine = DbUtil.get_engine('zhijunfund')
        df_transaction_detail.to_sql(tn_transaction, engine, if_exists='append', index=False)
        logger.info(f'{tn_transaction} write_db done')

        # 获取需要计算历史持仓的日期
        cols = df_transaction_db.columns
        df_transaction = pd.concat([df_transaction_db, df_transaction_detail[cols]], ignore_index=True)
        date_lst = get_hold_date_his(df_transaction, start_date, td_last, df_split)
        logger.info(f'date_lst: {len(date_lst)}')

        # 2 历史持仓数据（历史持仓数据只计算调仓(申赎)日、分红日、份额拆分日 和 最近一个交易日）
        logger.info(f'start get_holding_history -------------------')
        hold, hold_summary = get_holding_history(user_id, client_id, df_transaction, date_lst, code_mapping,
                                                 df_dividend, df_split, df_nv, df_fund_type)
        if hold_summary is not None:
            # 持仓入库
            write_db(hold, hold_summary, user_id, client_id, start_date, client_dividend_reinvest, df_fund_type)
        else:
            # 删除 start_date 之后的持仓数据
            delete_db_holding(user_id, client_id, start_date, client_dividend_reinvest)

        # 3 调仓前后权重
        if hold_summary is not None:
            logger.info(f'start update_change_weight_his -------------------')
            change_days = df_transaction[df_transaction['reinvest_shares'] != 1]['tradingDay']
            change_days = change_days[change_days >= start_date].drop_duplicates().sort_values()
            df_weight = update_change_weight_his(client_dividend_reinvest, client_id, start_date, change_days, hold_summary)
            if df_weight is not None:
                logger.info(f'update_change_weight_his: {len(df_weight)}')
                engine = DbUtil.get_engine('jywinnet')
                df_weight.to_sql(tn_weight, engine, if_exists='append', index=False)
                logger.info(f'update_change_weight_his finish')

        # 4 更新季度持仓 client_holding_by_quarter（份额和单位净值） -----------------------
        logger.info(f'start update_client_holding_by_quarter -------------------')
        engine = DbUtil.get_engine('zhijunfund')
        df_quarter = update_client_holding_by_quarter(engine, user_id, client_id, df_transaction, start_date, td_last,
                                                      df_split, df_nv, df_fund_type, code_mapping)
        logger.info(f'update_client_holding_by_quarter: {len(df_quarter)}')
        if len(df_quarter) > 0:
            df_quarter.to_sql(tn_holding_by_quarter, engine, if_exists='append', index=False)
            logger.info(f'[client_holding_by_quarter] write_db finish')

        # 重算组合指标和分布 -----------------------------------------------------------
        update_indicators(user_id, client_id, client_dividend_reinvest, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        update_allocation(user_id, client_id, client_dividend_reinvest)
        logger.info(f'update indicators_allocation finish')

        # 计算组合业绩表现
        # 20240425 如果仍有持仓，才计算
        engine = DbUtil.get_engine('zhijunfund')
        sql = f'''select count(*) as cnt
                  from {tn_holding_summary} 
                  where user_id={user_id} and client_id={client_id} and status='active' 
        '''
        df_active = pd.read_sql(sql, engine)
        active_cnt = df_active['cnt'].iloc[0]
        logger.info(f'active_cnt: {active_cnt}')
        if active_cnt > 0:
            calc_one_portfolio_performance(user_id, client_id, client_dividend_reinvest, establish_date, td_last)
            logger.info(f'calc_one_portfolio_performance finish')
        else:
            logger.info(f'[client_id={client_id}] not active, skip: calc_one_portfolio_performance')

        # 计算组合的调仓效果
        calc_one_portfolio_adjust_return(user_id, client_id, client_dividend_reinvest, td_last, code_mapping, df_dividend, df_split)
        logger.info(f'calc_one_portfolio_adjust_return finish')

        # 更新批次状态
        update_batch_status(engine, batch_id_lst)
        logger.info(f'[client_transaction_his] update done')

        # 重算状态更新 t_sys_client.client_status: 0-计算失败，1-计算成功
        update_client_status(user_id, client_id, 1)
        logger.info(f'update_client_status finish')

        logger.info(f'shzq_portfolio_calculate finish')
    except Exception as e:
        logger.error(f'{traceback.format_exc()}')
        error_msg = f"{type(e).__name__}: {e}"
        update_client_status(user_id, client_id, 0, error_msg)
        result = {'code': 1, 'error_message': error_msg}

    return result


# 接口：前端修改历史记录的重算更新(生成指定基金的红利再投交易明细，计算组合持仓和指标数据)
def shzq_portfolio_update(user_id, client_id, start_date, fund_secucodes=None):
    # 交易明细已入库：如果fund_secucodes非空则只需生成指定基金的红利再投明细，否则生成全部基金
    result = {'code': 0}  # 异步处理必须返回字典类型  key: code, error_message（失败才有）
    try:

        logger.info(f'shzq_portfolio_update ----------------------')
        logger.info(f'user_id: {user_id}  client_id: {client_id}')
        start_date = pd.to_datetime(start_date)
        logger.info(f'start_date: {start_date}')
        logger.info(f'fund_secucodes: {fund_secucodes}')
        # --------------------------------------------------------
        engine = DbUtil.get_engine('jywinnet')
        today = str(datetime.date.today())
        td_last = get_trading_day_last(engine, today)
        logger.info(f'td_last: {td_last}')

        client_dividend_reinvest = get_dividend_reinvest_for_client(client_id)
        logger.info(f'client_dividend_reinvest: {client_dividend_reinvest}')

        # 数据库交易明细表中的交易明细(截止最近一个交易日的历史及提前录入的指令)
        # df_transaction_db = get_transaction(user_id, client_id)
        df_transaction_db = get_client_transaction(user_id, client_id, client_dividend_reinvest)
        logger.info(f'df_transaction_db: {len(df_transaction_db)}')
        if df_transaction_db.empty:
            logger.info(f'df_transaction_db is empty')

            # 删除 start_date 之后的持仓数据
            delete_db_holding(user_id, client_id, start_date, client_dividend_reinvest)

            update_client_status(user_id, client_id, 1)
            logger.info(f'update_client_status finish')
            return result

        establish_date = min(start_date, df_transaction_db['tradingDay'].min())
        logger.info(f'establish_date: {establish_date}')

        # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
        df_trans = get_fund_trans(engine, today)
        logger.info(f'df_trans: {len(df_trans)}')

        s_innercode = df_transaction_db['innercode'].drop_duplicates()
        logger.info(f's_innercode: {len(s_innercode)}')

        code_lst = get_code_lst(df_trans)
        code_mapping = trans_mapping_for_funds(code_lst, s_innercode)  # 转型前后映射关系
        logger.info(f'code_mapping: {len(code_mapping)}')
        fund_innercodes = set(s_innercode)
        fund_innercodes.update(code_mapping.keys())  # 组合所有基金代码（增加转型前的代码）
        logger.info(f'fund_innercodes: {len(fund_innercodes)}')

        # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
        # df_split = get_split_for_client(engine, start_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        df_split = get_split_for_client(engine, establish_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        logger.info(f'df_split: {len(df_split)}')

        # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
        df_nv = get_all_nv(engine, today, code_mapping, fund_innercodes)  # 获取基金净值数据

        # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
        # df_dividend = get_dividend_for_client(engine, start_date, today, code_mapping, fund_innercodes)
        df_dividend = get_dividend_for_client(engine, establish_date, today, code_mapping, fund_innercodes)
        logger.info(f'df_dividend: {len(df_dividend)}')

        # 基金类型: InnerCode, FundType
        df_fund_type = get_fund_type(engine, fund_innercodes)
        logger.info(f'df_fund_type: {len(df_fund_type)}')

        cols = df_transaction_db.columns
        # 1 生成红利再投份额的交易明细 --------------------------------------------------------------
        if client_dividend_reinvest == 1:
            logger.info(f'start get_reinvest_shares_transaction')
            if fund_secucodes is None:
                df_transaction_secucodes = df_transaction_db.copy()
            else:
                df_transaction_secucodes = df_transaction_db[df_transaction_db['secuCode'].isin(fund_secucodes)]
            start_1 = start_date - relativedelta(days=1)
            df_reinvest = get_reinvest_shares_transaction(df_transaction_secucodes, start_1, td_last, df_fund_type,
                                                          df_split, df_nv, df_dividend, code_mapping)
            # df_reinvest = get_reinvest_shares_transaction(df_transaction_secucodes, start_date, td_last, df_fund_type,
            #                                               df_split, df_nv, df_dividend, code_mapping)

            if not df_reinvest.empty:
                df_reinvest['create_user'] = user_id
                df_reinvest['update_user'] = user_id
                df_reinvest['client_id'] = client_id
                df_reinvest['status'] = 'new'
                df_reinvest['batch_id'] = None
                logger.info(f'df_reinvest: {len(df_reinvest)}')
                # 交易明细入库
                engine = DbUtil.get_engine('zhijunfund')
                df_reinvest.to_sql(tn_transaction, engine, if_exists='append', index=False)
                logger.info(f'{tn_transaction} write_db done')

                df_transaction = pd.concat([df_transaction_db, df_reinvest[cols]], ignore_index=True)
            else:
                logger.info(f'no reinvest_shares')
                df_transaction = df_transaction_db.copy()
        else:
            df_transaction = df_transaction_db.copy()

        # 获取需要计算历史持仓的日期
        date_lst = get_hold_date_his(df_transaction, start_date, td_last, df_split)
        logger.info(f'date_lst: {len(date_lst)}')

        # 2 历史持仓数据（历史持仓数据只计算调仓(申赎)日、分红日、份额拆分日 和 最近一个交易日）
        logger.info(f'start get_holding_history -------------------')
        hold, hold_summary = get_holding_history(user_id, client_id, df_transaction, date_lst, code_mapping,
                                                 df_dividend, df_split, df_nv, df_fund_type)
        if hold_summary is not None:
            # 持仓入库
            write_db(hold, hold_summary, user_id, client_id, start_date, client_dividend_reinvest, df_fund_type)
        else:
            # 删除 start_date 之后的持仓数据
            delete_db_holding(user_id, client_id, start_date, client_dividend_reinvest)

        # 3 调仓前后权重
        if hold_summary is not None:
            logger.info(f'start update_change_weight_his -------------------')
            change_days = df_transaction[df_transaction['reinvest_shares'] != 1]['tradingDay']
            change_days = change_days[change_days >= start_date].drop_duplicates().sort_values()
            df_weight = update_change_weight_his(client_dividend_reinvest, client_id, start_date, change_days,
                                                 hold_summary)
            if df_weight is not None:
                logger.info(f'update_change_weight_his: {len(df_weight)}')
                engine = DbUtil.get_engine('jywinnet')
                df_weight.to_sql(tn_weight, engine, if_exists='append', index=False)
                logger.info(f'update_change_weight_his finish')

        # 4 更新季度持仓 client_holding_by_quarter（份额和单位净值） -----------------------
        logger.info(f'start update_client_holding_by_quarter -------------------')
        engine = DbUtil.get_engine('zhijunfund')
        df_quarter = update_client_holding_by_quarter(engine, user_id, client_id, df_transaction, start_date, td_last,
                                                      df_split, df_nv, df_fund_type, code_mapping)
        logger.info(f'update_client_holding_by_quarter: {len(df_quarter)}')
        if len(df_quarter) > 0:
            df_quarter.to_sql(tn_holding_by_quarter, engine, if_exists='append', index=False)
            logger.info(f'[client_holding_by_quarter] write_db finish')

        # 重算组合指标和分布 -----------------------------------------------------------
        update_indicators(user_id, client_id, client_dividend_reinvest, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        update_allocation(user_id, client_id, client_dividend_reinvest)
        logger.info(f'update indicators_allocation finish')

        # 计算组合业绩表现
        # 20240425 如果仍有持仓，才计算
        engine = DbUtil.get_engine('zhijunfund')
        sql = f'''select count(*) as cnt
                  from {tn_holding_summary} 
                  where user_id={user_id} and client_id={client_id} and status='active' 
        '''
        df_active = pd.read_sql(sql, engine)
        active_cnt = df_active['cnt'].iloc[0]
        logger.info(f'active_cnt: {active_cnt}')
        if active_cnt > 0:
            calc_one_portfolio_performance(user_id, client_id, client_dividend_reinvest, establish_date, td_last)
            logger.info(f'calc_one_portfolio_performance finish')
        else:
            logger.info(f'[client_id={client_id}] not active, skip: calc_one_portfolio_performance')

        # 计算组合的调仓效果
        calc_one_portfolio_adjust_return(user_id, client_id, client_dividend_reinvest, td_last, code_mapping, df_dividend, df_split)
        logger.info(f'calc_one_portfolio_adjust_return finish')

        # 重算状态更新 t_sys_client.client_status: 0-计算失败，1-计算成功
        update_client_status(user_id, client_id, 1)
        logger.info(f'update_client_status finish')

        logger.info(f'shzq_portfolio_update finish')

    except Exception as e:
        logger.error(f'{traceback.format_exc()}')
        error_msg = f"{type(e).__name__}: {e}"
        update_client_status(user_id, client_id, 0, error_msg)
        result = {'code': 1, 'error_message': error_msg}

    return result


# 指标包括：累计收益率、最大回撤、波动率、夏普比率、持仓成本、持仓收入等 （涉及两个表：client_nv 、client_indicators）
def update_indicators(user_id, client_id, dividend_reinvest, code_mapping, df_dividend, df_split, df_nv, df_fund_type):
    engine = DbUtil.get_engine('zhijunfund')
    df_transactions = get_client_transaction(user_id, client_id, dividend_reinvest, engine)
    logger.info(f'df_transactions: {len(df_transactions)}')
    if df_transactions.empty:
        return

    df_benchmark = get_benchmark(user_id, client_id, engine)
    df_transactions['user_id'] = user_id
    df_transactions['client_id'] = client_id
    df_hold_summary_actives = get_holding_summary_active(engine, user_id, client_id, dividend_reinvest)  # 最新持仓
    logger.info(f'df_hold_summary_actives: {len(df_hold_summary_actives)}')

    # 20260304 修正超额收益与风险收益中不一致问题
    # first_tran_date = df_transactions['tradingDay'].min()
    # start_date = first_tran_date + relativedelta(days=1)
    start_date = df_transactions['tradingDay'].min()

    if df_hold_summary_actives.empty:
        end_date = pd.to_datetime(datetime.date.today())
    else:
        end_date = df_hold_summary_actives['EndDate'].max()

    df_period = get_holding_period(start_date, end_date)
    if df_period.empty:
        return

    df_transaction_buy = df_transactions[df_transactions['transaction'] != -1]  # 申购记录
    df_transaction_buy = df_transaction_buy.reset_index(drop=True)
    df_transaction_buy = calculate_transaction_cost(df_transaction_buy)  # 增加两列：fee、total_cost
    total_cost = df_transaction_buy['total_cost'].sum()

    # 区间起止日，目前只用到成立以来 since_founded
    start_date = df_period[df_period['period_name'] == 'since_founded']['start_date'].iloc[0]
    end_date = df_period[df_period['period_name'] == 'since_founded']['end_date'].iloc[0]
    df_income, total_dividend = total_profit(df_transactions, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
    if df_income.empty:
        return

    client_nv = df_income[['EndDate', 'sum_last_return', 'sum_last_profit', 'sum_last_position']]
    client_nv = client_nv.rename(columns={'EndDate': 'end_date', 'sum_last_return': 'daily_return',
                                          'sum_last_profit': 'daily_profit', 'sum_last_position': 'last_holding_balance'})
    client_nv['client_id'] = client_id
    client_nv['user_id'] = user_id
    client_nv['dividend_reinvest'] = dividend_reinvest
    client_nv = client_nv.iloc[1:]
    # client_nv['cum_return'] = (client_nv['daily_return'] + 1).cumprod() - 1  # 增加字段：累计收益率

    DbHandleUtil.save(tn_client_nv, client_nv, 'zhijunfund', ext_sql=f"""delete from {tn_client_nv} 
    where user_id = %s and client_id = %s and dividend_reinvest = %s""" % (user_id, client_id, dividend_reinvest))

    total_income = df_income['sum_cum_profit'].iloc[-1]
    indicators = calculate_client_indicators(df_income, start_date, end_date, df_benchmark)
    if len(indicators) > 0:
        df = pd.DataFrame({'user_id': [user_id], 'client_id': [client_id], 'start_date': [start_date],
                           'interval_return': [indicators['interval_return']],
                           'benchmark_return': [indicators['benchmark_return']],
                           'maximum_drawdown': [indicators['maximum_drawdown']],
                           'annual_return': [indicators['annual_return']],
                           'volatility': [indicators['volatility']],
                           'sharpe': [indicators['sharpe']],
                           'total_dividend': [total_dividend],
                           'total_cost': [total_cost],
                           'total_income': [total_income],
                           'dividend_reinvest': [dividend_reinvest]})
        DbHandleUtil.save('client_indicators', df, 'zhijunfund')

    logger.info(f'update_indicators finish')


def update_allocation(user_id, client_id, dividend_reinvest):
    date = get_client_holding_quarters(user_id, client_id, dividend_reinvest)
    if date.empty:
        return

    start_date = date['end_date'].iloc[0]  # 首个季度截止日期
    # client_id, secucode, end_date, amount, unitnv, holding_value, total_value, ratio
    fund_allocation = calculate_client_fund_allocation(user_id, client_id, start_date, dividend_reinvest)
    fund_allocation = fund_allocation.rename(columns={'end_date': 'report_date'})
    fund_allocation = fund_allocation[['secucode', 'report_date', 'ratio']]

    # 202602 增加建仓日数据： 获取建仓日的日期和建仓日持仓
    engine = DbUtil.get_engine('zhijunfund')
    df_startdate = get_client_startdate(engine, client_id)  # client_id, start_date
    base_date = df_startdate['start_date'].iloc[0]
    # secuCode, innercode, tradingDay, transaction, amount, reinvest_shares, TransactionFee, costNV, dividend_reinvest
    df_transaction = get_client_transaction(user_id, client_id, dividend_reinvest, engine)
    df_transaction_basedate = df_transaction[df_transaction['tradingDay'] == base_date]

    df_transaction_basedate['holding_value'] = df_transaction_basedate['amount'] * df_transaction_basedate['costNV']
    total_value = df_transaction_basedate['holding_value'].sum()
    df_transaction_basedate['ratio'] = df_transaction_basedate['holding_value'] / total_value
    df_transaction_basedate = df_transaction_basedate[['secuCode', 'ratio']].rename(columns={'secuCode': 'secucode'})

    # 改为小于等于建仓日的最新季度末日期
    start_date = base_date if base_date.is_quarter_end else base_date - pd.offsets.QuarterEnd()
    dates = pd.to_datetime([start_date] + date['end_date'].drop_duplicates().tolist())
    df_transaction_basedate['report_date'] = start_date
    fund_allocation = pd.concat([df_transaction_basedate, fund_allocation], ignore_index=True)

    # 组合大类资产分布
    sync_client_assetallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合行业分布
    sync_client_industryallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合板块分布
    sync_client_sectorallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合前十大重仓股票
    sync_client_keystock(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合全部持股
    sync_client_stockdetail(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合债券种类分布
    sync_client_bondtype(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合债券评级分布
    sync_client_bondrating(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合前五大重仓债券
    sync_client_keybond(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合股票风格箱
    sync_client_stockstyle(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)
    # 组合债券风格箱
    sync_client_bondstyle(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest)

    logger.info(f'update_allocation finish')


# 组合债券风格箱
def sync_client_bondstyle(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondstyle(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio'] = df['ratio_nv'] * df['ratio']
    client_bondstyle = df.groupby(['report_date', 'style'])['ratio'].sum()
    client_bondstyle = client_bondstyle.reset_index()
    df_temp = client_bondstyle.groupby('report_date')['ratio'].sum().reset_index().rename(columns={'ratio': 'ratio_all'})
    client_bondstyle = client_bondstyle.merge(df_temp, on='report_date', how='left')

    # 20260205 全部是0的话就是没有持仓，不用存
    client_bondstyle = client_bondstyle[client_bondstyle['ratio_all'] > 0]

    client_bondstyle['ratio'] = client_bondstyle['ratio']/client_bondstyle['ratio_all']
    client_bondstyle['ratio'] = client_bondstyle['ratio'].fillna(0)
    client_bondstyle['user_id'] = user_id
    client_bondstyle['client_id'] = client_id
    client_bondstyle['dividend_reinvest'] = dividend_reinvest
    client_bondstyle = client_bondstyle.drop('ratio_all', axis=1)

    # client_bondstyle = client_bondstyle.replace({'report_date': {start_date: base_date}})
    client_bondstyle.loc[client_bondstyle['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_bond_style', client_bondstyle, 'zhijunfund', ext_sql="""
            delete from client_bond_style where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client bond style success')


def get_funds_bondstyle(secucodes, start_date, dates):
    query = """
    select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
    from fund_style_squared_up_bond
    where SecuCode in {secucodes}
    and EndDate in {date}
    and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
        from fund_style_squared_up_bond
        where SecuCode in {secucodes}
        and EndDate = (select max(EndDate) from fund_style_squared_up_bond where EndDate < '{start_date}'
        and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and SecuCode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合股票风格箱
def sync_client_stockstyle(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_stockstyle(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio'] = df['ratio_nv'] * df['ratio']
    client_stockstyle = df.groupby(['report_date', 'style'])['ratio'].sum()
    client_stockstyle = client_stockstyle.reset_index()
    client_stockstyle['user_id'] = user_id
    client_stockstyle['client_id'] = client_id
    client_stockstyle['port_type'] = 1
    client_stockstyle['dividend_reinvest'] = dividend_reinvest

    # client_stockstyle = client_stockstyle.replace({'report_date': {start_date: base_date}})
    client_stockstyle.loc[client_stockstyle['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_stock_style', client_stockstyle, 'zhijunfund', ext_sql="""
            delete from client_stock_style where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client stock style success')


def get_funds_stockstyle(secucodes, start_date, dates):
    query = """
    select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
    from fund_style_squared_up_all_stock
    where SecuCode in {secucodes}
    and EndDate in {date}
    and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
        from fund_style_squared_up_all_stock
        where SecuCode in {secucodes}
        and EndDate = (select max(EndDate) from fund_style_squared_up_all_stock where EndDate < '{start_date}'
        and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and SecuCode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合前五大重仓债券
def sync_client_keybond(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_keybond(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_keybond = df.groupby(['report_date', 'bond_code'])['ratio_nv'].sum()
    client_keybond = client_keybond.reset_index()
    client_keybond = client_keybond.sort_values(by=['report_date', 'ratio_nv'],
                                                ascending=[True, False])
    client_keybond = client_keybond.groupby('report_date').apply(
        lambda x: x.iloc[0:5]).reset_index(level=0, drop=True)
    bond_info = df[['report_date', 'bond_code', 'bond_abbr']].drop_duplicates()
    client_keybond = client_keybond.merge(bond_info,
                                          on=['report_date', 'bond_code'], how='left')
    client_keybond = fill_changes(client_keybond, share_name='ratio_nv', share_change='ratio_change',
                                  asset_name='bond_code', port_type=0)
    client_keybond['user_id'] = user_id
    client_keybond['client_id'] = client_id
    client_keybond['dividend_reinvest'] = dividend_reinvest
    client_keybond = client_keybond.drop('ratio_change', axis=1)
    client_keybond = client_keybond.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])

    # client_keybond = client_keybond.replace({'report_date': {start_date: base_date}})
    client_keybond.loc[client_keybond['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_keybond', client_keybond, 'zhijunfund', ext_sql="""
        delete from client_keybond where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client keybond success')


def fill_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    df.loc[df[share_change] > 0, 'changes'] = '增持'
    df.loc[df[share_change] < 0, 'changes'] = '减持'
    df.loc[df[share_change] == 0, 'changes'] = '不变'
    df.loc[df[share_change].isnull(), 'changes'] = '新进'
    return df


def get_funds_keybond(secucodes, start_date, dates):

    query = """
    select report_date, secucode, bond_code, bond_abbr, ratio_nv
    from fund_keybond
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 

    UNION 

    select report_date, secucode, bond_code, bond_abbr, ratio_nv
    from qdii_keybond 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, bond_code, bond_abbr, ratio_nv
        from fund_keybond
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_keybond where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})

        UNION 

        select report_date, secucode, bond_code, bond_abbr, ratio_nv
        from qdii_keybond 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from qdii_keybond where report_date <'{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合债券评级分布
def sync_client_bondrating(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondrating(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_bondrating = df.groupby(['report_date', 'rating_type', 'bond_rating'])['ratio_nv'].sum()
    client_bondrating = client_bondrating.reset_index()
    client_bondrating = client_bondrating.sort_values(by=['rating_type', 'bond_rating', 'report_date'],
                                                      ascending=[True, True, False])
    client_bondrating['ratio_nv'] = client_bondrating['ratio_nv'].replace({None: np.nan})
    client_bondrating['ratio_change'] = client_bondrating.groupby(['rating_type', 'bond_rating'])['ratio_nv'].diff(periods=-1)
    client_bondrating.loc[client_bondrating['ratio_change'].isnull(), 'ratio_change'] = client_bondrating['ratio_nv']
    client_bondrating['user_id'] = user_id
    client_bondrating['client_id'] = client_id
    client_bondrating['dividend_reinvest'] = dividend_reinvest
    client_bondrating = client_bondrating.sort_values(by=['report_date', 'rating_type', 'ratio_nv'], ascending=[True, True, False])

    # client_bondrating = client_bondrating.replace({'report_date': {start_date: base_date}})
    client_bondrating.loc[client_bondrating['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_bondrating', client_bondrating, 'zhijunfund', ext_sql="""
            delete from client_bondrating where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client bond rating success')


def get_funds_bondrating(secucodes, start_date, dates):
    query = """
    select report_date, secucode, rating_type, bond_rating, ratio_nv
    from fund_bondrating
    where secucode in {secucodes}
    and report_date in {date}
    and rating_type in (1, 2)
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, rating_type, bond_rating, ratio_nv
        from fund_bondrating
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_bondrating where report_date < '{start_date}'
        and rating_type in (1, 2)
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})
        and rating_type in (1, 2)
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合债券种类分布
def sync_client_bondtype(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondtype(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_bondtype = df.groupby(['report_date', 'bond_type'])['ratio_nv'].sum()
    client_bondtype = client_bondtype.reset_index()
    client_bondtype = client_bondtype.sort_values(by=['bond_type', 'report_date'], ascending=[True, False])
    # client_bondtype['ratio_nv'] = client_bondtype['ratio_nv'].replace({None: np.nan})
    client_bondtype['ratio_change'] = client_bondtype.groupby('bond_type')['ratio_nv'].diff(periods=-1)
    client_bondtype.loc[client_bondtype['ratio_change'].isnull(), 'ratio_change'] = client_bondtype['ratio_nv']
    client_bondtype['user_id'] = user_id
    client_bondtype['client_id'] = client_id
    client_bondtype['dividend_reinvest'] = dividend_reinvest
    client_bondtype = client_bondtype.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])

    # client_bondtype = client_bondtype.replace({'report_date': {start_date: base_date}})
    client_bondtype.loc[client_bondtype['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_bondtype', client_bondtype, 'zhijunfund', ext_sql="""
        delete from client_bondtype where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client bond type success')


def get_funds_bondtype(secucodes, start_date, dates):
    query = """
    select report_date, secucode, bond_type, ratio_nv
    from fund_bondtype 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, bond_type, ratio_nv
        from fund_bondtype 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_bondtype where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合全部持股
def sync_client_stockdetail(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_stockdetail(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_stockdetail = df.groupby(['report_date', 'stock_code'])['ratio_nv'].sum()
    client_stockdetail = client_stockdetail.reset_index()
    client_stockdetail = client_stockdetail.sort_values(by=['report_date', 'ratio_nv'],
                                                        ascending=[True, False])
    stock_info = df[['report_date', 'stock_innercode', 'stock_code', 'stock_abbr', 'industry']].drop_duplicates()
    client_stockdetail = client_stockdetail.merge(stock_info,
                                                  on=['report_date', 'stock_code'], how='left')
    client_stockdetail = fill_changes(client_stockdetail, share_name='ratio_nv', share_change='ratio_change',
                                      asset_name='stock_code', port_type=0)
    client_stockdetail['user_id'] = user_id
    client_stockdetail['client_id'] = client_id
    client_stockdetail['dividend_reinvest'] = dividend_reinvest
    client_stockdetail = client_stockdetail.drop('ratio_change', axis=1)
    client_stockdetail = client_stockdetail[client_stockdetail['ratio_nv']>=0.0001]
    client_stockdetail = client_stockdetail.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    client_stockdetail = client_stockdetail.reset_index(level=0, drop=True)

    # client_stockdetail = client_stockdetail.replace({'report_date': {start_date: base_date}})
    client_stockdetail.loc[client_stockdetail['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_stockdetail', client_stockdetail, 'zhijunfund', ext_sql="""
            delete from client_stockdetail where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client stockdetail success')


def get_funds_stockdetail(secucodes, start_date, dates):
    query = """
    select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
    from fund_stockdetail
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('6-30', '12-31') 

    UNION 

    select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
    from qdii_stockdetail
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from fund_stockdetail
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_stockdetail where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
        and secucode in {secucodes})

        UNION 

        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from qdii_stockdetail
        where secucode in {secucodes}
        and report_date = (select max(report_date) from qdii_stockdetail where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
        and secucode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合前十大重仓股票
def sync_client_keystock(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_keystock(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['report_date', 'stock_code'])['ratio_nv'].sum()
    client_allocation = client_allocation.reset_index()
    client_allocation = client_allocation.sort_values(by=['report_date', 'ratio_nv'],
                                                      ascending=[True, False])
    client_keystock = client_allocation.groupby('report_date').apply(
        lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
    stock_info = df[['report_date', 'stock_innercode', 'stock_code', 'stock_abbr', 'industry']].drop_duplicates()
    client_keystock = client_keystock.merge(stock_info,
                                            on=['report_date', 'stock_code'], how='left')
    client_keystock = fill_changes(client_keystock, share_name='ratio_nv', share_change='ratio_change',
                                   asset_name='stock_code', port_type=0)
    client_keystock['user_id'] = user_id
    client_keystock['client_id'] = client_id
    client_keystock['dividend_reinvest'] = dividend_reinvest
    client_keystock = client_keystock.drop('ratio_change', axis=1)
    client_keystock = client_keystock.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])

    # client_keystock = client_keystock.replace({'report_date': {start_date: base_date}})
    client_keystock.loc[client_keystock['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_keystock', client_keystock, 'zhijunfund', ext_sql="""
        delete from client_keystock where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client keystock success')


def get_funds_keystock(secucodes, start_date, dates):
    query = """
    select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
    from fund_keystock 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 

    UNION 

    select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
    from qdii_keystock 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from fund_keystock 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_keystock where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})

        UNION 

        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from qdii_keystock 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from qdii_keystock where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合板块分布
def sync_client_sectorallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_sectorallocation(secucodes, start_date, dates)
    for port_type in [0, 1]:
        df_temp = df[df['port_type'] == port_type]
        df_max_date = df_temp['report_date'].max()
        if max_date != df_max_date:
            df_max = df_temp[df_temp['report_date'] == df_max_date]
            df_max['report_date'] = max_date
            df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['port_type', 'report_date', 'sector'])['ratio_nv'].sum()
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest

    # client_allocation = client_allocation.replace({'report_date': {start_date: base_date}})
    client_allocation.loc[client_allocation['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_sectorallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_sectorallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client sector allocation success')


def get_funds_sectorallocation(secucodes, start_date, dates):
    query = """
    select report_date, secucode, sector, ratio_nv, port_type
    from fund_sectorallocation fi 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select report_date, secucode, sector, ratio_nv, port_type
        from fund_sectorallocation fi 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_sectorallocation where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31')
        and secucode in {secucodes}
        and port_type = 0)
        and port_type = 0

        union 

        select report_date, secucode, sector, ratio_nv, port_type
        from fund_sectorallocation fi 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_sectorallocation where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('6-30', '12-31')
        and secucode in {secucodes}
        and port_type = 1)
        and port_type = 1
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合行业分布
def sync_client_industryallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_industryallocation(secucodes, start_date, dates)
    if df.empty:
        return {'no update'}

    # for port_type in [0, 1]:
    #     df_temp = df[df['port_type'] == port_type]
    #     df_max_date = df_temp['report_date'].max()
    #     if max_date != df_max_date:
    #         df_max = df_temp[df_temp['report_date'] == df_max_date]
    #         df_max['report_date'] = max_date
    #         df = df.append(df_max)

    # 20240516 考虑到QDII基金每个季度都要全部持仓的数据，需要做修改
    for port_type in [0, 1]:
        df_temp = df[df['port_type'] == port_type]
        if df_temp.empty:
            continue

        if port_type == 0:
            df_max_date = df_temp['report_date'].max()
            if max_date != df_max_date:
                df_max = df_temp[df_temp['report_date'] == df_max_date]
                df_max['report_date'] = max_date
                df = df.append(df_max)
        else:
            # top2 = df_temp['report_date'].drop_duplicates().nlargest(2).tolist()
            top2 = df_temp['report_date'].drop_duplicates().sort_values(ascending=False).tolist()[:2]
            logger.info(f'top2: {top2}')
            if '06-30' in str(top2[0]) or '12-31' in str(top2[0]) or len(top2) == 1:
                df_max_date = top2[0]
                if max_date != df_max_date:
                    df_max = df_temp[df_temp['report_date'] == df_max_date]
                    df_max['report_date'] = max_date
                    df = df.append(df_max)
            else:
                if max_date != top2[1]:
                    if max_date > top2[0]:
                        df_max = df_temp[df_temp['report_date'].isin(top2)]
                    else:
                        df_max = df_temp[df_temp['report_date'] == top2[1]]
                    df_max['report_date'] = max_date
                    df = df.append(df_max)

    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.reset_index(level=0, drop=True)
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df.loc[df['standard'].isin([6, 16, 17]), 'industry'] = 'QDII'
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['standard', 'port_type', 'report_date', 'industry']).apply(lambda x: x[['ratio_nv']].sum())
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest

    # client_allocation = client_allocation.replace({'report_date': {start_date: base_date}})
    client_allocation.loc[client_allocation['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_industryallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_industryallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client industry allocation success')


def get_funds_industryallocation(secucodes, start_date, dates):
    query = """
    select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
    from fund_industryallocation fi 
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
        from fund_industryallocation fi 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_industryallocation where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and port_type = 0
        and secucode in {secucodes})
        and port_type = 0

        union 

        select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
        from fund_industryallocation fi 
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_industryallocation where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
        and port_type = 1
        and secucode in {secucodes})
        and port_type = 1
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    else:
        data_1 = data[data['port_type'] == 1]
        if data_1.empty:
            query = """
                    select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
                    from fund_industryallocation fi 
                    where secucode in {secucodes}
                    and report_date <= '{start_date}'
                    and fi.port_type = 1
                    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
                    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'),
                               start_date=start_date)

            data_1s = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            data_1s = data_1s[data_1s['report_date'] == data_1s['report_date'].max()]
            data = data.append(data_1s)
    return data


def calculate_client_fund_allocation(user_id, client_id, start_date, dividend_reinvest):
    client_holding = get_client_holding_funds(user_id, client_id, start_date, dividend_reinvest)
    client_holding['holding_value'] = client_holding['amount'] * client_holding['unitnv']
    holding_value_by_date = client_holding.groupby('end_date')['holding_value'].sum().reset_index()
    holding_value_by_date = holding_value_by_date.rename(columns={'holding_value': 'total_value'})
    client_holding = client_holding.merge(holding_value_by_date, on='end_date', how='left')
    client_holding = client_holding.sort_values(by='end_date')
    # client_id, secucode, end_date, amount, unitnv, holding_value, total_value, ratio
    client_holding['ratio'] = client_holding['holding_value']/client_holding['total_value']
    return client_holding


def get_client_holding_funds(user_id, client_id, start_date, dividend_reinvest):
    query = """
    select client_id, secucode, end_date, amount, unitnv
    from client_holding_by_quarter
    where user_id = %s 
    and client_id = %s 
    and dividend_reinvest = %s 
    and end_date >= '%s'
    """ % (user_id, client_id, dividend_reinvest, start_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 组合大类资产分布
def sync_client_assetallocation(fund_allocation, base_date, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()

    df = get_funds_assetallocation(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_asset'] = df['ratio_asset'] * df['ratio']
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['report_date', 'asset_type']).apply(lambda x: x[['ratio_asset', 'ratio_nv']].sum())
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest

    # client_allocation = client_allocation.replace({'report_date': {start_date: base_date}})
    client_allocation.loc[client_allocation['report_date'] == start_date, 'report_date'] = base_date
    DbHandleUtil.save('client_assetallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_assetallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))

    logger.info('update client asset allocation success')


def get_funds_assetallocation(secucodes, start_date, dates):
    query = """
    select secucode, report_date, asset_type, ratio_asset, ratio_nv
    from fund_assetallocation
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 

    UNION 

    select secucode, report_date, 'QDII' as asset_type, ratio_asset, ratio_nv
    from qdii_assetallocation
    where secucode in {secucodes}
    and report_date in {date}
    and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
    """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    if data.empty:
        query = """
        select secucode, report_date, asset_type, ratio_asset, ratio_nv
        from fund_assetallocation
        where secucode in {secucodes}
        and report_date = (select max(report_date) from fund_assetallocation
        where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})

        UNION 

        select secucode, report_date, 'QDII' as asset_type, ratio_asset, ratio_nv
        from qdii_assetallocation
        where secucode in {secucodes}
        and report_date = (select max(report_date) from qdii_assetallocation
        where report_date < '{start_date}'
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and secucode in {secucodes})
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_client_holding_quarters(user_id, client_id, dividend_reinvest):
    query = """
        select end_date
        from client_holding_by_quarter
        where user_id = %s 
        and client_id = %s 
        and dividend_reinvest = %s
        order by end_date
    """ % (user_id, client_id, dividend_reinvest)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


# 目前只用到成立以来 since_founded
def get_holding_period(start_date, end_date):
    if start_date > end_date:
        return pd.DataFrame()

    year_start = pd.to_datetime(datetime.datetime(end_date.year, 1, 1, 0, 0))
    year_start = max(year_start, start_date)
    one_month = max(end_date + relativedelta(months=-1) + relativedelta(days=1), start_date)
    three_month = max(end_date + relativedelta(months=-3) + relativedelta(days=1), start_date)
    six_month = max(end_date + relativedelta(months=-6) + relativedelta(days=1), start_date)
    one_year = max(end_date + relativedelta(years=-1) + relativedelta(days=1), start_date)
    three_years = max(end_date + relativedelta(years=-3) + relativedelta(days=1), start_date)
    five_years = max(end_date + relativedelta(years=-5) + relativedelta(days=1), start_date)
    df_period = pd.DataFrame({
        'period_name': ['since_founded', 'year_start', 'one_month', 'three_months', 'six_months',
                        'one_year', 'three_years', 'five_years'],
        'start_date': [start_date, year_start, one_month, three_month, six_month,
                       one_year, three_years, five_years],
        'end_date': [end_date] * 8})

    return df_period


def get_holding_summary_active(engine, user_id, client_id, dividend_reinvest):
    sql = f'''select SecuCode, InnerCode, EndDate, holding_balance, holding_cost, dividend_reinvest
              from {tn_holding_summary} 
              where user_id={user_id} and client_id={client_id} and status='active' 
                    and dividend_reinvest={dividend_reinvest}
    '''
    df_holding = pd.read_sql(sql, engine)

    return df_holding


# 增加两个字段：fee、total_cost
def calculate_transaction_cost(df_transaction):
    loc_list = np.arange(len(df_transaction))
    df_transaction = set_fee(df_transaction, loc_list)

    df_transaction['total_cost'] = df_transaction['amount'] * df_transaction['costNV'] + df_transaction['fee']
    df_transaction.loc[df_transaction['reinvest_shares'] == 1, 'total_cost'] = 0
    return df_transaction


# 设置交易费字段 fee
def set_fee(df_transaction, loc_list):
    for i in loc_list:
        r = df_transaction.loc[i]
        fee = r['TransactionFee']
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100
            df_transaction.loc[i, 'fee'] = fee * r['costNV'] * r['amount']
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0
            df_transaction.loc[i, 'fee'] = fee
    return df_transaction


# 计算单个客户自第一笔交易以来每日的盈亏、累计盈亏、收益率、累计收益率。计算过程中需要逐个基金计算累计盈亏和持仓金额
def total_profit(df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type):
    df_transaction = df_transaction.sort_values('tradingDay')
    df_profit, df_position, total_dividend = calculate_cumulative_profit(df_transaction, code_mapping,
                                                                         df_dividend, df_split, df_nv, df_fund_type)

    df_profit.sort_values('EndDate', inplace=True)
    df_profit.fillna(method='ffill', inplace=True)
    df_profit.fillna(0, inplace=True)
    df_profit['sum_cum_profit'] = df_profit.sum(axis=1)  # 得到各基金每日的累计盈亏合计

    df_position.sort_values('EndDate', inplace=True)
    df_position.fillna(method='ffill', inplace=True)
    df_position.fillna(0, inplace=True)
    df_position['sum_last_position'] = df_position.sum(axis=1)  # 得到各基金每日的上一日持仓金额合计

    df_profit_position = pd.merge(df_profit[['EndDate', 'sum_cum_profit']],
                                  df_position[['EndDate', 'sum_last_position']],
                                  how='outer', on='EndDate')

    # 计算每日的持仓盈亏
    df_profit_position['sum_last_profit'] = df_profit_position['sum_cum_profit'].diff()
    # 计算每日的持仓收益率
    df_profit_position['sum_last_return'] = df_profit_position['sum_last_profit']/df_profit_position['sum_last_position']

    df_profit_position['sum_last_return'].fillna(0, inplace=True)
    df_profit_position['sum_last_profit'].fillna(0, inplace=True)
    # df_profit_position['sum_cum_return'] = (1 + df_profit_position['sum_last_return']).cumprod() - 1  # 计算累计收益率

    return df_profit_position, total_dividend


# # 20240729 接口性能优化-多进程
# def worker(args):
#     code, df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type = args
#     # 循环获取基金的累计盈亏金额，上一日持仓金额
#     df_cum = cumulative_profit(code, df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
#     if len(df_cum) == 0:
#         return [None] * 3
#
#     cum_profit = df_cum[['EndDate', 'cum_profit']]
#     cum_profit = cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code)})
#
#     last_position = df_cum[['EndDate', 'last_holding_position']]
#     last_position = last_position.rename(columns={'last_holding_position': 'last_position_' + str(code)})
#
#     dividend_i = df_cum['cum_dividend'].iloc[-1]
#
#     return [cum_profit, last_position, dividend_i]


# 计算组合的累计盈亏
def calculate_cumulative_profit(df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type):

    df_profit = list()
    df_position = list()
    dividend_all = list()

    code_list = df_transaction['secuCode'].unique().tolist()  # 获取交易过的基金的SecuCode的list
    # parallel_cnt = len(code_list)
    # logger.info(f'parallel_cnt: {parallel_cnt}')
    # args = zip(code_list, [df_transaction] * parallel_cnt, [code_mapping] * parallel_cnt, [df_dividend] * parallel_cnt,
    #            [df_split] * parallel_cnt, [df_nv] * parallel_cnt, [df_fund_type] * parallel_cnt)
    # with multiprocessing.Pool(6) as pool:
    #     result_lst = pool.map(worker, args)
    # logger.info(f'result_lst: {len(result_lst)}')
    # for (cum_profit, last_position, dividend_i) in result_lst:
    #     if cum_profit is not None:
    #         df_profit.append(cum_profit)
    #         df_position.append(last_position)
    #         dividend_all.append(dividend_i)

    for code in code_list:
        # 循环获取基金的累计盈亏金额，上一日持仓金额
        df_cum = cumulative_profit(code, df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        if len(df_cum) == 0:
            continue

        cum_profit = df_cum[['EndDate', 'cum_profit']]
        cum_profit = cum_profit.rename(columns={'cum_profit': 'cum_profit_' + str(code)})
        df_profit.append(cum_profit)

        last_position = df_cum[['EndDate', 'last_holding_position']]
        last_position = last_position.rename(columns={'last_holding_position': 'last_position_' + str(code)})
        df_position.append(last_position)

        dividend_i = df_cum['cum_dividend'].iloc[-1]
        dividend_all.append(dividend_i)

    # 合并每个基金
    df_profit = reduce(lambda left, right: pd.merge(left, right, on=['EndDate'], how='outer'), df_profit)
    df_position = reduce(lambda left, right: pd.merge(left, right, on=['EndDate'], how='outer'), df_position)
    total_dividend = np.array(dividend_all).sum()

    return df_profit, df_position, total_dividend


# 单个基金的累计盈亏
def cumulative_profit(secu_code, df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type):
    columns = ['user_id', 'client_id', 'InnerCode', 'EndDate', 'UnitNV', 'cum_amount', 'cum_dividend',
               'cum_profit', 'last_holding_position']

    user_id = df_transaction['user_id'].iloc[0]
    client_id = df_transaction['client_id'].iloc[0]
    dividend_reinvest = df_transaction['dividend_reinvest'].iloc[0]

    df_transaction_secu = df_transaction[df_transaction['secuCode'] == secu_code]
    innercode = df_transaction_secu['innercode'].iloc[0]
    if innercode in code_mapping:
        innercode = code_mapping.get(innercode)

    # 将 amount 和 transaction 两个字段转化为 每个交易日的净申赎字段 pure
    secu_transaction = get_net_transaction_by_dates(df_transaction_secu)
    if len(secu_transaction) == 0:
        return pd.DataFrame(columns=columns)

    start = secu_transaction['tradingDay'].min()

    df_nv_secu = df_nv.loc[innercode]  # 获取该基金自第一个交易日期到今天的净值
    df_nv_secu = df_nv_secu[df_nv_secu.index >= start]
    df_nv_secu = df_nv_secu.reset_index()

    # df_dividend_secu: InnerCode， ExRightDate， ActualRatioAfterTax
    if dividend_reinvest == 0:
        df_dividend_secu = df_dividend[(df_dividend['InnerCode'] == innercode) & (df_dividend['ExRightDate'] > start)]
    else:
        df_dividend_secu = df_transaction_secu[df_transaction_secu['reinvest_shares'] == 1]
        df_dividend_secu['ActualRatioAfterTax'] = df_dividend_secu['costNV'] * df_dividend_secu['amount']
        df_dividend_secu = df_dividend_secu[['innercode', 'tradingDay', 'ActualRatioAfterTax']]
        df_dividend_secu = df_dividend_secu.rename(columns={'innercode': 'InnerCode', 'tradingDay': 'ExRightDate'})

    # df_nv_dividend： InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax

    df_nv_dividend = df_nv_secu.join(df_dividend_secu.set_index('ExRightDate'), on='EndDate')
    df_nv_dividend['ActualRatioAfterTax'] = df_nv_dividend['ActualRatioAfterTax'].fillna(0)
    df_nv_dividend['InnerCode'] = innercode

    df_split_secu = df_split[(df_split['InnerCode'] == innercode) & (df_split['ActualSplitDay'] > start)]
    split_days = df_split_secu['ActualSplitDay'].tolist()
    split_ratio = df_split_secu['AFSplitRatio'].tolist()

    end_days = df_nv_dividend['EndDate']  # 得到基金净值日的list
    # df_for_split： 以交易日为列名（在只有EndDate列的基础上，循环往右添加列名为每个净申赎交易日的列）
    df_for_split = pd.DataFrame(end_days, columns=['EndDate'])

    secu_transaction = secu_transaction.sort_values('tradingDay')
    for trans_day, pure in zip(secu_transaction['tradingDay'], secu_transaction['pure']):
        # EndDate大于等于该交易日的行，值为净申赎份额，EndDate小于该交易日的行，值为0.
        df_for_split[trans_day] = np.array([pure if i >= trans_day else 0 for i in end_days])
        for split_day, ratio in zip(split_days, split_ratio):
            # 如果交易日早于拆分日，EndDate大于等于拆分日的该交易日的净申赎份额要乘以拆分比例
            if trans_day < split_day:
                df_for_split.loc[df_for_split['EndDate'] >= split_day, trans_day] *= ratio

    df_for_split['cum_amount'] = df_for_split.sum(axis=1)
    df_for_split = df_for_split[['EndDate', 'cum_amount']]

    # 增加：累计净申赎份额字段
    # df: InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax, cum_amount
    df = pd.merge(df_nv_dividend, df_for_split, how='inner', on='EndDate')

    # 增加每份分红  InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax, cum_amount， dividend
    df['ActualRatioAfterTax'] = df['ActualRatioAfterTax'].fillna(0)
    df = df.sort_values('EndDate')
    if dividend_reinvest == 0:
        df['dividend'] = df['ActualRatioAfterTax'] / 10  # ActualRatioAfterTax指每10份的分红，dividend为每份的分红
    else:
        df['dividend'] = df['ActualRatioAfterTax'] / df['cum_amount'].shift(1)

    # 增加拆分比率字段
    # InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax, cum_amount,dividend,AFSplitRatio
    if df_split_secu.empty:
        df['AFSplitRatio'] = 1
    else:
        # 先排序 再merge
        df_split_secu = df_split_secu.sort_values(by='ActualSplitDay')  # InnerCode, ActualSplitDay, AFSplitRatio
        df = df.sort_values(by='EndDate')
        # 近似合并函数 merge_asof，按照大于等于 ActualSplitDay 的最近1个日期进行合并。因为ActualSplitDay有可能是非交易日。
        df_tmp = pd.merge_asof(df_split_secu, df, left_on='ActualSplitDay', right_on='EndDate', by='InnerCode', direction='forward')

        df = pd.merge(df, df_tmp[['EndDate', 'AFSplitRatio']], how='left', on='EndDate')

    df['AFSplitRatio'] = df['AFSplitRatio'].fillna(1)  # 将非拆分日的拆分比例填为1
    fund_type = df_fund_type[df_fund_type['InnerCode'] == innercode]['FundType']

    df = calculate_consecutive_return(df, fund_type)
    df['user_id'] = user_id
    df['client_id'] = client_id
    df = df[columns]

    return df


# 若当天发生份额变化，当天的收益率按照份额变化前的金额进行计算
def calculate_consecutive_return(df, fund_type):
    # InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax, cum_amount,dividend,AFSplitRatio
    df = df.sort_values('EndDate')
    df['last_cum_amount'] = df['cum_amount'].shift()  # 上一交易日的持仓份额
    if len(fund_type) > 0 and fund_type.iloc[0] == 131010:
        df['daily_profit'] = df['last_cum_amount'] / 10000 * df['DailyProfit']
        df['last_holding_position'] = df['last_cum_amount']

    else:
        df['last_UnitNV'] = df['UnitNV'].shift()  # 对应上一交易日的净值
        # 日收益 = 份额 * (拆分比例 * 单位净值 + 分红 - 上一日净值)
        df['daily_profit'] = df['last_cum_amount'] * (df['AFSplitRatio'] * df['UnitNV'] - df['last_UnitNV'] + df['dividend'])
        df['last_holding_position'] = df['last_cum_amount'] * df['last_UnitNV']

    df['last_holding_position'] = df['last_holding_position'].fillna(0)  # 持仓金额
    df['daily_profit'] = df['daily_profit'].fillna(0)  # 日收益金额
    df['cum_profit'] = df['daily_profit'].cumsum()  # 累计收益金额

    df['daily_dividend'] = df['last_cum_amount'] * df['dividend']
    df['daily_dividend'] = df['daily_dividend'].fillna(0)
    df['cum_dividend'] = df['daily_dividend'].cumsum()  # 累计分红
    return df


# 将 amount和 transaction 两个字段转化为 每个交易日的净申赎字段 pure
def get_net_transaction_by_dates(client_transaction):
    client_transaction = client_transaction.copy()
    client_transaction['pure'] = client_transaction['amount'] * client_transaction['transaction']
    client_transaction['pure'] = client_transaction.groupby('tradingDay')['pure'].transform('sum')

    client_transaction.drop(['amount', 'transaction'], axis=1, inplace=True)
    client_transaction.drop_duplicates(subset=['tradingDay', 'pure'], inplace=True)  # 每个tradingDay只需保留1行数据
    drop_index = client_transaction[client_transaction.pure == 0].index  # 剔除净申赎份额为0的数据
    client_transaction.drop(drop_index, inplace=True)

    return client_transaction


def calculate_client_indicators(df_income, start_date, end_date, df_benchmark):
    # df_benchmark: perform_benchmark_type, perform_benchmark_code, perform_benchmark_name
    if len(df_income) >= 1:
        client_daily_return = df_income[['EndDate', 'sum_last_return']]
        client_daily_return = client_daily_return[client_daily_return['EndDate'] >= start_date]
        client_daily_return = client_daily_return.rename(columns={'sum_last_return': 'client_return'})
        df_sharpe = client_daily_return.rename(columns={'EndDate': 'end_date'})  # 20250324 修改计算sharpe的算法
        client_return = client_daily_return[client_daily_return['EndDate'] <= end_date]
        if client_return.empty:
            return {}
        client_return = client_return.sort_values(by='EndDate')
        client_return = client_return.fillna(0)
        portfolio_daily_return = client_return.set_index('EndDate')
        portfolio_daily_return = np.log(portfolio_daily_return + 1)
        portfolio_daily_return = portfolio_daily_return.reset_index()
        interval_return = (np.exp(portfolio_daily_return['client_return'].cumsum()) - 1).iloc[-1]
        start = portfolio_daily_return['EndDate'].iloc[0]
        end = portfolio_daily_return['EndDate'].iloc[-1]

        maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_daily_return['client_return']]))

        day_num = (end - start).days + 1
        annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1
        volatility = calculate_annualized_volatility(portfolio_daily_return['client_return'], freq='daily')
        # sharpe = (annual_return - 0.03) / volatility
        # 20250324 修改计算sharpe的算法
        start_date_xz = (pd.to_datetime(start_date) - relativedelta(days=90)).strftime("%Y-%m-%d")
        risk_rate = get_risk_earnings_new('一年期定存', start_date_xz, end_date)
        risk_rate = risk_rate[['end_date', 'rate_daily']]
        fund_benchmark = pd.merge_asof(df_sharpe, risk_rate, on='end_date')  # 关联无风险收益率
        fund_benchmark = fund_benchmark.fillna(0)
        fund_benchmark = fund_benchmark.sort_values(by='end_date')

        asset_return = fund_benchmark['client_return']
        interest_return = fund_benchmark['rate_daily']

        sharpe = calculate_annualized_shape_single(asset_return, interest_return, freq='daily')
        logger.info(f'sharpe: {sharpe} risk_rate:{len(risk_rate)} fund_benchmark:{len(fund_benchmark)}')

        # 计算组合基准收益率
        br = None
        if not df_benchmark.empty:
            bench_type = df_benchmark['perform_benchmark_type'].iloc[0]
            bench_code = df_benchmark['perform_benchmark_code'].iloc[0]
            br = calculate_benchmark_return(bench_type, bench_code, start_date, end_date)

        indicators = {'interval_return': interval_return, 'benchmark_return': br, 'maximum_drawdown': maximum_drawdown,
                      'annual_return': annual_return, 'volatility': volatility, 'sharpe': sharpe}
        # indicators.update(interval_dict)
        return indicators
    else:
        return {}


# 计算组合比较基准的累计收益率
def calculate_benchmark_return(bench_type, bench_code, start_date, end_date):
    sql = None
    engine = DbUtil.get_engine('zhijunfund')

    if bench_type == 1:  # 1-公共，2-自定义
        # 查询基准的日收益率
        sql = f'''select end_date, growth_rate
                  from {tn_index_daily_quote}
                  where end_date between '{start_date}' and '{end_date}' and index_code='{bench_code}'
        '''
    elif bench_type == 2:
        sql = f'''select end_date, growth_rate
                  from jywinnet.{SHZQ_CustomIndex_NV}
                  where index_id='{bench_code}' and end_date between '{start_date}' and '{end_date}' 
        '''

    df_dret = pd.read_sql(sql, engine)
    df_dret = df_dret.drop_duplicates()
    logger.info(f'df_dret: {len(df_dret)}')

    # 计算累计收益率
    df_dret = df_dret.fillna(0)
    df_dret = df_dret.set_index('end_date')
    df_dret = np.log(df_dret + 1)
    benchmark_return = np.exp(df_dret['growth_rate'].sum()) - 1

    return benchmark_return


def calculate_maximum_drawdown(asset_return):
    if not asset_return.empty:
        # asset_return = asset_return.set_index('EndDate')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = underwater.min()
    else:
        mdd = np.nan
    return mdd


def calculate_annualized_volatility(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        annualized_vol = (np.exp(asset_return) - 1).std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol


# 获取组合批次对应的导入数据
def get_excel_data(engine, batch_id_lst):
    batch_ids = str(tuple(batch_id_lst)).replace(',)', ')')
    sql = f'''select batch_id, trading_day, secu_code, trading_percent, trading_poundage
              from zhijunfund.{tn_transaction_his}
              where batch_id in {batch_ids} and if_effected=1 and execute_status=0 
              order by trading_day
    '''
    df_excel_data = pd.read_sql(sql, engine)
    df_excel_data['trading_day'] = pd.to_datetime(df_excel_data['trading_day'])
    df_excel_data['trading_poundage'] = df_excel_data['trading_poundage'].fillna('')
    logger.info(f'df_excel_data: {len(df_excel_data)}')
    return df_excel_data


# 更新批次对应的执行状态
def update_batch_status(engine, batch_id_lst):
    batch_ids = str(tuple(batch_id_lst)).replace(',)', ')')
    sql = f'''update {tn_transaction_his} set execute_status=1 
              where batch_id in {batch_ids} and if_effected=1 and execute_status=0 
    '''
    with engine.connect() as conn:
        conn.execute(sql)


# 获取截止到某日的最新净值
def get_nv_before_date(innercode, date, df_nv):
    try:
        nv = df_nv.loc[(innercode, date), 'UnitNV']
    except Exception as e:
        nv = None
        logger.info(f'{e} not found in df_nv')

    # 根据索引没有找到 nv 的情况
    if pd.isna(nv):
        df_nv_tmp = df_nv.loc[innercode]  # 返回索引为 EndDate的df
        df_nv_tmp = df_nv_tmp[df_nv_tmp.index < date]  # 已有降序排序
        if len(df_nv_tmp) > 0:
            nv = df_nv_tmp.iloc[0, 0]
            new_date = df_nv_tmp.index[0]
        else:
            raise Exception(f'innercode: {innercode} can not find nv of {date}')

            # fund_type = df_fund_type[df_fund_type['InnerCode'] == innercode]['FundType']
            # # 货币基金，如果找不到净值，取默认值1
            # if len(fund_type) > 0 and fund_type.iloc[0] == 131010:
            #     nv = 1
            # # 非货币基金，如果找不到净值，失败报错停止导入
            # else:
            #     raise Exception(f'innercode: {innercode} can not find nv of {date}')
    else:
        new_date = date

    return nv, new_date


# 获取某日及以后的最老净值
def get_nv_after_date(innercode, date, df_nv):
    try:
        nv = df_nv.loc[(innercode, date), 'UnitNV']
    except Exception as e:
        nv = None
        logger.info(f'{e} not found in df_nv')

    # 根据索引没有找到 nv 的情况
    if pd.isna(nv):
        # pdb.set_trace()
        df_nv_tmp = df_nv.loc[innercode]  # 返回索引为 EndDate的df
        df_nv_tmp = df_nv_tmp[df_nv_tmp.index > date]  # 已有降序排序
        if len(df_nv_tmp) > 0:
            nv = df_nv_tmp.iloc[-1, 0]
            new_date = df_nv_tmp.index[-1]
        else:
            # raise Exception(f'innercode: {innercode} can not find nv of {date}')
            # 20250114 抛出异常改为返回空值(主要解决的问题是对于QDII或者FOF基金生成红利再投交易记录净值披露比较晚找不到净值的场景)
            logger.warning(f'innercode: {innercode} can not find nv of {date}')
            nv, new_date = None, None
    else:
        new_date = date

    return nv, new_date


# 生成交易明细: 针对具体的 dividend_reinvest 值
def calc_transaction_detail(start_date, batch_start, td_last, if_main, money_total, df_excel, df_transaction_db,
                            df_split, df_nv, df_dividend, df_fund_type, code_mapping, change_date_lst):
    # df_excel: tradingDay, secuCode, percent, TransactionFee, innercode, dividend_reinvest
    # df_nv: InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate
    columns = ['secuCode', 'innercode', 'tradingDay', 'costNV', 'dividend_reinvest',
               'transaction', 'amount', 'TransactionFee', 'reinvest_shares']

    df_result = pd.DataFrame(columns=columns)
    dividend_reinvest = df_excel['dividend_reinvest'].iloc[0]

    # 计算全量导入场景下，第一天的申购份额和净值
    def get_amount_nv(s, money):
        fee = s['TransactionFee']
        ratio = s['percent']
        code = s['innercode']
        td = s['tradingDay']

        # nv, new_date = get_nv_before_date(code, td, df_nv)
        nv, new_date = get_nv_after_date(code, td, df_nv)

        # 根据净值和手续费，计算份额
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100
            amount = money * ratio / (1 + fee) / nv
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0
            amount = (money * ratio - fee) / nv

        return amount, nv, new_date

    # 调仓日的申购份额
    def get_amount(s):
        fee = s['TransactionFee']
        money = s['mv'] - s['money']
        nv = s['costNV']

        # 根据净值和手续费，计算份额
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100
            amount = money / (1 + fee) / nv
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0
            amount = (money - fee) / nv

        return amount

    # 调仓日的申购份额和净值
    def get_amount_nv_change(s):
        fee = s['TransactionFee']
        money = s['mv']
        code = s['innercode']
        td = s['tradingDay']

        # nv, new_date = get_nv_before_date(code, td, df_nv)
        nv, new_date = get_nv_after_date(code, td, df_nv)

        # 根据净值和手续费，计算份额
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100
            amount = money / (1 + fee) / nv
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0
            amount = (money - fee) / nv

        return amount, nv, new_date

    # 处理全量第一天的数据 ------------------------------------------------------------
    if if_main == 1:
        df_firstday = df_excel[df_excel['tradingDay'] == batch_start]
        # pdb.set_trace()
        logger.info(f'df_firstday: {len(df_firstday)}')
        df_firstday[['amount', 'costNV', 'tradingDay']] = df_firstday.apply(get_amount_nv, axis=1,
                                                                            result_type='expand', args=(money_total,))
        df_firstday['transaction'] = 1
        df_firstday['reinvest_shares'] = 0
        df_firstday = df_firstday[columns]  # 取对应的9个字段

        df_result = df_result.append(df_firstday, ignore_index=True)
        logger.info(f'[firstday] df_result: {len(df_result)}')
        # logger.info(f'df_result.columns: {len(df_result.columns)} {df_result.columns}')

        df_excel = df_excel[df_excel['tradingDay'] != batch_start]
        logger.info(f'[>batch_start] df_excel: {len(df_excel)}')

    # 处理增量数据 或者 全量非第一天的数据 ----------------------------------------
    first_group = True
    # 根据调仓日期分组，循环生成交易明细, 追加到 df_result
    grouped = df_excel.groupby('tradingDay', sort=False)  # 按照df_excel中 tradingDay值出现的顺序调用：升序
    for change_date, df_group in grouped:
        logger.info(f'change_date: {change_date}')
        # df_group: tradingDay, secuCode, percent, TransactionFee, innercode, dividend_reinvest
        # 需增加的字段：costNV,transaction,amount,reinvest_shares

        # transactions 本次调仓日之前的历史交易明细（9个字段）
        df_db = df_transaction_db[df_transaction_db['tradingDay'] <= change_date]
        transactions = pd.concat([df_db, df_result], ignore_index=True)

        # 如果是红利再投，首先需要生成在调仓日及之前的红利再投份额明细, 追加到 df_result
        if dividend_reinvest == 1:
            # 生成 上一个调仓日（不含）-本次调仓日change_date（含）的红利再投交易明细
            if first_group:
                change_date_last = start_date
                first_group = False
            else:
                change_date_last = change_date_lst[change_date_lst.index(change_date) - 1]  # 上一次调仓日期
            df_reinvest= get_reinvest_shares_transaction(transactions, change_date_last, change_date, df_fund_type,
                                                         df_split, df_nv, df_dividend, code_mapping)
            logger.info(f'df_reinvest: {len(df_reinvest)}')
            df_result = df_result.append(df_reinvest, ignore_index=True)  # 更新 df_result
            # 更新：调仓日之前的历史交易明细（9个字段）
            transactions = pd.concat([df_db, df_result], ignore_index=True)

        # 生成调仓日对应的交易明细（20240325：赎回时的交易手续费统一按0处理） ---------------
        # 通过调仓前后对比，计算生成需要申购，赎回的份额
        df_group_detail = pd.DataFrame(columns=columns)

        # 20240506 全部赎回时如果基金已终止，净值往前取最新
        # df_amounts: 'secuCode', 'innercode', 'amount'
        df_amounts = get_amount_by_transactions_simple(transactions, change_date, df_split, code_mapping)
        # 2.1 全部赎回的基金
        money_sell = 0
        df_sell_all = df_amounts[~df_amounts['secuCode'].isin(df_group['secuCode'])]
        if not df_sell_all.empty:
            # 查询净值和净值日
            df_sell_all[['costNV', 'tradingDay']] = df_sell_all.apply(lambda x: get_nv_before_date(x['innercode'], change_date, df_nv), axis=1,
                                                                            result_type='expand')
            df_sell_all['transaction'] = -1
            df_sell_all['TransactionFee'] = '0.00元'
            df_sell_all = df_sell_all[[i for i in df_sell_all.columns if i in columns]]
            df_group_detail = df_group_detail.append(df_sell_all, ignore_index=True)

            # 计算全部赎回的金额
            money_sell = (df_sell_all['amount'] * df_sell_all['costNV']).sum()
            logger.info(f'money_sell: {money_sell}')
            transactions_tmp = transactions[~transactions['secuCode'].isin(df_sell_all['secuCode'])]
        else:
            transactions_tmp = transactions

        # df_amounts: 'secuCode', 'innercode', 'amount', 'money', 'costNV', 'tradingDay'
        # 获取调仓日当天的持仓数据【不调仓】
        df_amounts, money = get_amount_by_transactions(transactions_tmp, change_date, df_split, df_nv, code_mapping)
        logger.info(f'df_amounts: {len(df_amounts)}  money: {money}')
        money = money + money_sell
        logger.info(f'money: {money}')

        # 确定调仓后各个基金的市值（总市值 * 比例）
        df_group['mv'] = money * df_group['percent']

        df_amounts = df_amounts.drop('innercode', axis=1)
        columns_tmp = ['secuCode', 'TransactionFee', 'innercode', 'dividend_reinvest', 'mv']
        df_part = df_amounts.join(df_group[columns_tmp].set_index('secuCode'), on='secuCode', how='inner')
        # 2.2 部分赎回的基金
        df_sell_part = df_part[df_part['money'] > df_part['mv']]
        if not df_sell_part.empty:
            df_sell_part['transaction'] = -1
            df_sell_part['TransactionFee'] = '0.00元'
            # df_sell_part['amount'] = df_sell_part.apply(lambda x: (x['money'] - x['mv']) / x['costNV'], axis=1)
            df_sell_part['amount'] = (df_sell_part['money'] - df_sell_part['mv']) / df_sell_part['costNV']
            df_sell_part = df_sell_part[[i for i in df_sell_part.columns if i in columns]]
            df_group_detail = df_group_detail.append(df_sell_part, ignore_index=True)

        # 2.3 部分申购的基金
        df_buy_part = df_part[df_part['money'] < df_part['mv']]
        if not df_buy_part.empty:
            df_buy_part['transaction'] = 1
            df_buy_part['amount'] = df_buy_part.apply(get_amount, axis=1)
            df_buy_part = df_buy_part[df_buy_part['amount'] > 0]
            df_buy_part = df_buy_part[[i for i in df_buy_part.columns if i in columns]]
            df_group_detail = df_group_detail.append(df_buy_part, ignore_index=True)

        # 2.4 全部申购的基金
        df_buy_all = df_group[~df_group['secuCode'].isin(df_amounts['secuCode'])]
        if not df_buy_all.empty:
            df_buy_all['transaction'] = 1
            df_buy_all[['amount', 'costNV', 'tradingDay']] = df_buy_all.apply(get_amount_nv_change, axis=1, result_type='expand')
            df_buy_all = df_buy_all[[i for i in df_buy_all.columns if i in columns]]
            df_group_detail = df_group_detail.append(df_buy_all, ignore_index=True)

        # 更新 df_result
        # df_group_detail['tradingDay'] = change_date
        df_group_detail['reinvest_shares'] = 0
        logger.info(f'df_group_detail: {len(df_group_detail)}')
        df_result = df_result.append(df_group_detail, ignore_index=True)

    # 生成 最后一个调仓日（不含）-今天之前的红利再投交易明细
    if dividend_reinvest == 1:
        df_db = df_transaction_db[df_transaction_db['tradingDay'] <= td_last]
        transactions = pd.concat([df_db, df_result], ignore_index=True)
        if if_main == 1 and len(change_date_lst) == 1:  # 如果全量只有一个批次（即一个调仓日期）
            change_date_last = start_date
        else:
            change_date_last = change_date_lst[-1]
        df_reinvest_last = get_reinvest_shares_transaction(transactions, change_date_last, td_last, df_fund_type,
                                                           df_split, df_nv, df_dividend, code_mapping)
        logger.info(f'df_reinvest_last: {len(df_reinvest_last)}')
        df_result = df_result.append(df_reinvest_last, ignore_index=True)  # 更新 df_result

    logger.info(f'df_result: {len(df_result)}')

    return df_result


# 获取历史持仓数据： 只计算调仓日、分红日、份额拆分日 和 最新交易日
def get_holding_history(user_id, client_id, df_transaction, date_lst, code_mapping,
                        df_dividend, df_split, df_nv, df_fund_type):
    logger.info("exec get_holding_history")

    df_hold_list = []
    df_hold_summary_list = []

    for date in date_lst:
        logger.info(f'date: {date}  client_id: {client_id}')
        result, result_summary = calculate_holding_by_date(df_transaction, user_id, client_id, date,
                                                           code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        df_hold_list.append(result)
        df_hold_summary_list.append(result_summary)

    subset = ['user_id', 'client_id', 'SecuCode', 'TradingDay', 'EndDate', 'amount', 'dividend_reinvest']
    df_hold_list = [i for i in df_hold_list if i is not None]
    if len(df_hold_list) > 0:
        hold = pd.concat(df_hold_list, ignore_index=True).drop_duplicates(subset=subset, keep='last')
    else:
        hold = None

    df_hold_summary_list = [i for i in df_hold_summary_list if i is not None]
    if len(df_hold_summary_list) > 0:
        hold_summary = pd.concat(df_hold_summary_list, ignore_index=True).drop_duplicates(subset=subset, keep='last')
        # 增加持仓权重字段
        if not hold_summary.empty:
            # 20240425: EndDate, dividend_reinvest -> uuid
            hold_summary['sum'] = hold_summary.groupby(['user_id', 'client_id', 'uuid'])['holding_balance'].transform('sum')
            hold_summary['HoldingWeight'] = hold_summary['holding_balance'] / hold_summary['sum']
            del hold_summary['sum']
    else:
        hold_summary = None

    return hold, hold_summary


# 获取需要计算持仓数据的历史日期
def get_hold_date_his(df, start_date, td_last, df_split):
    # df_split： InnerCode, ActualSplitDay, AFSplitRatio

    date_lst = df['tradingDay'].drop_duplicates().tolist()  # 调仓日、分红日
    trading_days = get_trading_day_from_start(start_date)

    # 20240425 增加调仓日的前一交易日
    for d in df[df['reinvest_shares'] != 1]['tradingDay'].drop_duplicates().tolist():
        date_lst.append(trading_days[trading_days['TradingDate'] < d]['TradingDate'].max())

    # 增加拆分日
    s = df_split[df_split['InnerCode'].isin(df['innercode'])]['ActualSplitDay'].drop_duplicates().tolist()
    logger.info(f'split_days: {len(s)}')
    date_lst.extend(s)

    # 增加最新交易日
    date_lst.append(td_last)

    # 去重
    date_lst = list(set(date_lst))
    date_lst = [i for i in date_lst if start_date <= i <= td_last]

    # 20240429 增加小于 start_date 的最新交易日（页面申赎场景，调仓前后权重的计算需要）
    engine = DbUtil.get_engine('jywinnet')
    date_tmp = get_trading_day_last(engine, start_date)
    date_lst.append(date_tmp)

    # 排序
    date_lst.sort()

    return date_lst


# 获取分红数据
# 20240325 分红简化日期的使用：统一使用除息日来确定分红资格并作为再投资日
def get_dividend_for_client(engine, start_date, today, code_mapping, fund_innercodes):
    sql = """
        select InnerCode, ExRightDate, ActualRatioAfterTax 
        from jydb.MF_Dividend 
        where InnerCode in %s
        and ExRightDate between '%s' and '%s'
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)

    df_dividend = pd.read_sql(sql, engine)
    # df_dividend['ReinvestDay'] = df_dividend['ReinvestDay'].astype(str).str[:10]  # ReDate
    df_dividend = df_dividend.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码
    df_dividend = df_dividend[~df_dividend['ExRightDate'].isnull()]
    df_dividend = df_dividend[~df_dividend['ActualRatioAfterTax'].isnull()]

    return df_dividend


def get_all_dividend(engine):
    sql = """
        select InnerCode, ExRightDate, ActualRatioAfterTax 
        from jydb.MF_Dividend 
    """
    df_dividend = pd.read_sql(sql, engine)
    df_dividend = df_dividend[~df_dividend['ExRightDate'].isnull()]
    df_dividend = df_dividend[~df_dividend['ActualRatioAfterTax'].isnull()]

    return df_dividend


# 获取拆分数据
def get_split_for_client(engine, start_date, today, code_mapping, fund_innercodes):

    sql = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from jydb.MF_SharesSplit 
        where InnerCode in %s
        and ActualSplitDay between '%s' and '%s'
        and AFSplitRatio is not null
    """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)
    df_split = pd.read_sql(sql, engine)
    # df_split['ActualSplitDay'] = df_split['ActualSplitDay'].astype(str).str[:10]
    df_split = df_split.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码
    return df_split


# 获取拆分数据
def get_all_split(engine):

    sql = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from jydb.MF_SharesSplit 
        where AFSplitRatio is not null
    """
    df_split = pd.read_sql(sql, engine)
    df_split = df_split.drop_duplicates()
    # logger.info(f'df_split: {len(df_split)}')

    return df_split


# 获取净值数据
def get_all_nv(engine, today, code_mapping, fund_innercodes):
    innercodes = str(tuple(fund_innercodes)).replace(',)', ')')
    # DailyProfit:每万份基金单位当日收益(元)
    sql = f"""
        select InnerCode, EndDate, UnitNV, DailyProfit, NVDailyGrowthRate
        from jydb.MF_NetValue 
        where InnerCode in {innercodes} and EndDate <= '{today}'
    """

    df_nv = pd.read_sql(sql, engine)
    logger.info(f'df_nv: {len(df_nv)}')

    # df_nv['EndDate'] = df_nv['EndDate'].astype(str).str[:10]
    df_nv = df_nv.replace({'InnerCode': code_mapping})  # 转型前代码替换为转型后代码
    df_nv = df_nv.set_index(['InnerCode', 'EndDate'])
    # df_nv = df_nv.sort_index()
    df_nv = df_nv.sort_index(level='InnerCode', ascending=True).sort_index(level='EndDate', ascending=False)

    logger.info(f'get_all_nv finish')
    return df_nv


# 获取基金类型
def get_fund_type(engine, fund_innercodes):
    innercodes = str(tuple(fund_innercodes)).replace(',)', ')')
    sql = f"""
            select InnerCode, FundType
            from MFE_FundTypeChangeII
            where InnerCode in {innercodes} and IfExecuted=1
    """
    df_type = pd.read_sql(sql, engine)
    df_type = df_type.drop_duplicates()
    return df_type


# 获取所有基金的类型
def get_fund_type_all(engine):
    sql = f"""
            select InnerCode, FundType
            from MFE_FundTypeChangeII
            where IfExecuted=1
    """
    df_type = pd.read_sql(sql, engine)
    df_type = df_type.drop_duplicates()
    return df_type


# 读取组合比较基准
def get_benchmark(user_id, client_id, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select perform_benchmark_type, perform_benchmark_code, perform_benchmark_name
              from {tn_sys_client} 
              where create_user={user_id} and client_id={client_id} 
    '''
    df_benchmark = pd.read_sql(sql, engine)
    df_benchmark = df_benchmark.drop_duplicates()
    return df_benchmark


# 读取组合交易明细(截止最近一个交易日)
def get_transaction(user_id, client_id, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')
    sql = f'''select secuCode, innercode, tradingDay, transaction, amount, 
                     reinvest_shares, TransactionFee, costNV, dividend_reinvest
              from {tn_transaction} 
              where create_user={user_id} and client_id={client_id} and status='new' 
    '''
    df_transaction = pd.read_sql(sql, engine)

    today = str(datetime.date.today())
    td_last = get_trading_day_last(engine, today)
    df_transaction = df_transaction[df_transaction['tradingDay'] <= td_last]
    df_transaction['TransactionFee'] = df_transaction['TransactionFee'].fillna('')
    # df_transaction['tradingDay'] = df_transaction['tradingDay'].astype(str).str[:10]
    return df_transaction


# 读取组合交易明细(截止最近一个交易日)
def get_client_transaction(user_id, client_id, dividend_reinvest, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')

    sql = f'''select secuCode, innercode, tradingDay, transaction, amount, 
                     reinvest_shares, TransactionFee, costNV, dividend_reinvest
              from {tn_transaction} 
              where create_user={user_id} and client_id={client_id} and status='new' 
                    and dividend_reinvest={dividend_reinvest}
    '''
    df_transaction = pd.read_sql(sql, engine)
    # df_transaction = df_transaction.drop_duplicates()

    today = str(datetime.date.today())
    td_last = get_trading_day_last(engine, today)
    df_transaction = df_transaction[df_transaction['tradingDay'] <= td_last]
    df_transaction['TransactionFee'] = df_transaction['TransactionFee'].fillna('')
    # df_transaction['tradingDay'] = df_transaction['tradingDay'].astype(str).str[:10]
    return df_transaction


# 读取所有组合交易明细(截止最近一个交易日)
def get_all_transaction(engine, td_last):
    sql = f'''select create_user as user_id, client_id, secuCode, innercode, tradingDay, transaction, amount, 
                     reinvest_shares, TransactionFee, costNV, dividend_reinvest
              from {tn_transaction} 
              where tradingDay<='{td_last}' and status='new'
    '''
    df_transaction = pd.read_sql(sql, engine)
    logger.info(f'df_transaction: {len(df_transaction)}')
    df_transaction['TransactionFee'] = df_transaction['TransactionFee'].fillna('')

    # 20240520 过滤无效用户
    df_client_valid = get_valid_client(engine)
    df_transaction = df_transaction[df_transaction['client_id'].isin(df_client_valid['client_id'])]

    return df_transaction


# 获取有效用户下的组合
def get_valid_client(engine):
    sql = f'''select distinct a.client_id
              from {tn_sys_client} a
              inner join {tn_sys_user} b on a.create_user = b.id
              where b.valid_end_time >= NOW()
    '''
    df_client_valid = pd.read_sql(sql, engine)
    logger.info(f'df_client_valid: {len(df_client_valid)}')
    return df_client_valid


# 获取基金数据
def get_fund_trans(engine, today, s_innercode=None):
    if s_innercode is not None:
        innercodes = str(tuple(s_innercode)).replace(',)', ')')
        sql = f'''select InnerCode, EstablishmentDate, TransCode, SecuCode 
                  from jydb.MF_FundArchives 
                  where EstablishmentDate < '{today}' and 
                    TransCode in (select TransCode from jydb.MF_FundArchives where InnerCode in {innercodes})
        '''
    else:
        sql = f'''select InnerCode, EstablishmentDate, TransCode, SecuCode 
                  from jydb.MF_FundArchives 
                  where EstablishmentDate < '{today}'
        '''
    df_trans = pd.read_sql(sql, engine)
    df_trans = df_trans.drop_duplicates()

    return df_trans


def get_code_lst(df_trans):
    def get_lst(df_input):
        return df_input.sort_values(by='EstablishmentDate', ascending=False)['InnerCode'].to_list()

    s = df_trans.groupby('TransCode').apply(get_lst)  # mapping
    code_lst = [i for i in s.values if len(i) > 1]
    return code_lst


# 转型前后的代码映射关系 {转型前代码： 转型后代码}
def trans_mapping_for_funds(code_lst, s_innercode):
    code_mapping = dict()
    s_innercode = s_innercode.sort_values()  # 老基金在前，新基金在后
    for code in s_innercode:
        for i in code_lst:
            if code in i:
                for j in i[i.index(code) + 1:]:
                    code_mapping[j] = code
    return code_mapping


# 转型前后的代码映射关系 {转型前代码： 转型后代码}
def trans_mapping_all(df_trans):
    code_lst = get_code_lst(df_trans)

    code_mapping = dict()
    s_innercode = df_trans['InnerCode'].drop_duplicates()
    s_innercode = s_innercode.sort_values()  # 老基金在前，新基金在后
    for code in s_innercode:
        for i in code_lst:
            if code in i:
                for j in i[i.index(code) + 1:]:
                    code_mapping[j] = code
    return code_mapping


# 生成 上一个调仓日（不含）-本次调仓日change_date（含）的红利再投交易明细：reinvest_shares=1 and transaction=1
def get_reinvest_shares_transaction(df_transaction, change_date_last, change_date, df_fund_type,
                                    df_split, df_nv, df_dividend, code_mapping):

    df_list = []
    secu_list = df_transaction['secuCode'].drop_duplicates().tolist()
    # 循环每个基金，生成该基金的再投份额记录 ----------------------------------
    for secuCode in secu_list:
        df_transaction_secu = df_transaction[df_transaction['secuCode'] == secuCode].copy()

        innercode = df_transaction_secu['innercode'].iloc[0]
        if innercode in code_mapping:
            innercode = code_mapping.get(innercode)

        df_dividend_secu = df_dividend[(df_dividend['InnerCode'] == innercode) &
                                       (df_dividend['ExRightDate'] <= change_date) &
                                       (df_dividend['ExRightDate'] > change_date_last)]
        if df_dividend_secu.empty:  # 如果该基金无分红，跳过
            continue

        # 循环除息日: 为简化处理，除息日也作为分红再投资日
        for ex_date in df_dividend_secu['ExRightDate'].sort_values().tolist():
            # 获取除息日的持仓份额
            df_tmp = df_transaction_secu[df_transaction_secu['tradingDay'] <= ex_date]
            # 除息日当天买入的不参与分红，当天卖出的也不参与分红
            df_tmp = df_tmp[~((df_tmp['tradingDay'] == ex_date) & (df_tmp['transaction'] == 1))]
            df_amounts, _ = get_amount_by_transactions(df_tmp, ex_date, df_split, df_nv, code_mapping)
            if df_amounts.empty:
                continue

            amount_secu = df_amounts['amount'].tolist()[0]
            nv = df_amounts['costNV'].tolist()[0]
            new_date = df_amounts['tradingDay'].tolist()[0]

            # ActualRatioAfterTax：每10份额派发x元
            d_ratio = df_dividend_secu[df_dividend_secu['ExRightDate'] == ex_date]['ActualRatioAfterTax'].iloc[0]
            reinvest_amount = (amount_secu / 10) * d_ratio / nv
            reinvest_amount = round(reinvest_amount, 2)

            df = pd.DataFrame({'secuCode': [secuCode], 'innercode': [innercode], 'tradingDay': [new_date],
                               'costNV': [nv], 'transaction': [1], 'amount': reinvest_amount,
                               'TransactionFee': ['0.00元'], 'dividend_reinvest': [1], 'reinvest_shares': [1]})
            df_list.append(df)

            # 更新 df_transaction_secu, 用于循环生成分红再投份额明细时，重新计算该基金的持仓份额
            df_transaction_secu = df_transaction_secu.append(df, ignore_index=True)

    if len(df_list) > 0:
        df_result = pd.concat(df_list, ignore_index=True)
    else:
        df_result = pd.DataFrame()

    return df_result


# 20240320 【假设不调仓】获取组合 调仓日 当天各个基金的持仓份额和组合资产总金额（改造简化自 get_holding_amount_by_transactions）
# 20240426 excel中调仓日，如果某基金当天无净值，需做延迟交易处理：将未来第一个有净值的交易日做为调仓日
def get_amount_by_transactions(df_transaction, change_date, df_split, df_nv, code_mapping, nv_type='after'):
    # df_transaction：除 dividend_reinvest 的8个字段

    df_amounts = pd.DataFrame(columns=['secuCode', 'innercode', 'amount', 'money', 'costNV', 'tradingDay'])
    total_money = 0

    secucodes = df_transaction['secuCode'].unique().tolist()
    for secuCode in secucodes:
        # 该基金的交易明细 --------------------------------------
        secu_transaction = df_transaction[df_transaction['secuCode'] == secuCode]
        start = secu_transaction.tradingDay.min()  # 该基金的最早交易日
        innercode = secu_transaction['innercode'].iloc[0]
        if innercode in code_mapping:
            innercode = code_mapping.get(innercode)

        # 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额 amount_refined
        split_all = df_split[(df_split['InnerCode'] == innercode) &
                             (df_split['ActualSplitDay'] <= change_date) &
                             (df_split['ActualSplitDay'] > start)]
        split_all_day = split_all['ActualSplitDay'].tolist()  # 该基金的拆分日期
        split_all_ratio = split_all['AFSplitRatio'].tolist()  # 该基金的拆分比例
        # 增加字段 ratio, amount_refined
        secu_transaction = get_amount_refined(secu_transaction, split_all_day, split_all_ratio)

        # 计算净申购总份额 amount_refined
        buy = secu_transaction[secu_transaction['transaction'] > 0]  # 所有申购交易
        sell = secu_transaction[secu_transaction['transaction'] < 0]  # 所有赎回交易
        buy_sum_refined = round(buy['amount_refined'].sum(), 2)  # 历史累计申购份额，使用了amount_refined
        sell_sum_refined = round(sell['amount_refined'].sum(), 2)  # 历史累计赎回份额，使用了amount_refined
        if sell_sum_refined >= buy_sum_refined:  # 如果已被全部赎回，说明当前不持有该基金，跳过该基金
            continue

        net_buy_sum_refined = buy_sum_refined - sell_sum_refined

        # 转换为调仓日之前的实际份额
        ratio_all = np.prod(split_all_ratio)  # 连乘列表中数据， 列表为空返回1
        amount_now = net_buy_sum_refined * ratio_all
        amount_now = round(amount_now, 2)

        # 计算持仓金额
        if nv_type == 'after':
            nv, new_date = get_nv_after_date(innercode, change_date, df_nv)
            # 20250114 对于QDII或者FOF基金生成红利再投交易记录净值披露比较晚找不到净值的场景: 暂不生成对于的记录，由后端定时调用来生成
            if nv is None:
                continue
        else:
            nv, new_date = get_nv_before_date(innercode, change_date, df_nv)
        # df_nv_tmp = df_nv.loc[innercode]  # 按日期降序排列的
        # nv = df_nv_tmp[df_nv_tmp.index <= date].iloc[0]['UnitNV']
        money_secu = amount_now * nv

        df_amounts = df_amounts.append({'secuCode': secuCode, 'innercode': innercode, 'amount': amount_now,
                                        'money': money_secu, 'costNV': nv, 'tradingDay': new_date}, ignore_index=True)
        total_money += money_secu

    return df_amounts, total_money


# get_amount_by_transactions简化接口
def get_amount_by_transactions_simple(df_transaction, change_date, df_split, code_mapping):
    # df_transaction：除 dividend_reinvest 的8个字段

    df_amounts = pd.DataFrame(columns=['secuCode', 'innercode', 'amount'])

    secucodes = df_transaction['secuCode'].unique().tolist()
    for secuCode in secucodes:
        # 该基金的交易明细 --------------------------------------
        secu_transaction = df_transaction[df_transaction['secuCode'] == secuCode]
        start = secu_transaction.tradingDay.min()  # 该基金的最早交易日
        innercode = secu_transaction['innercode'].iloc[0]
        if innercode in code_mapping:
            innercode = code_mapping.get(innercode)

        # 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额 amount_refined
        split_all = df_split[(df_split['InnerCode'] == innercode) &
                             (df_split['ActualSplitDay'] <= change_date) &
                             (df_split['ActualSplitDay'] > start)]
        split_all_day = split_all['ActualSplitDay'].tolist()  # 该基金的拆分日期
        split_all_ratio = split_all['AFSplitRatio'].tolist()  # 该基金的拆分比例
        # 增加字段 ratio, amount_refined
        secu_transaction = get_amount_refined(secu_transaction, split_all_day, split_all_ratio)

        # 计算净申购总份额 amount_refined
        buy = secu_transaction[secu_transaction['transaction'] > 0]  # 所有申购交易
        sell = secu_transaction[secu_transaction['transaction'] < 0]  # 所有赎回交易
        buy_sum_refined = round(buy['amount_refined'].sum(), 2)  # 历史累计申购份额，使用了amount_refined
        sell_sum_refined = round(sell['amount_refined'].sum(), 2)  # 历史累计赎回份额，使用了amount_refined
        if sell_sum_refined >= buy_sum_refined:  # 如果已被全部赎回，说明当前不持有该基金，跳过该基金
            continue

        net_buy_sum_refined = buy_sum_refined - sell_sum_refined

        # 转换为调仓日之前的实际份额
        ratio_all = np.prod(split_all_ratio)  # 连乘列表中数据， 列表为空返回1
        amount_now = net_buy_sum_refined * ratio_all
        amount_now = round(amount_now, 2)

        df_amounts = df_amounts.append({'secuCode': secuCode, 'innercode': innercode,
                                        'amount': amount_now}, ignore_index=True)

    return df_amounts


# 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额 amount_refined
def get_amount_refined(secu_transaction, split_all_day, split_all_ratio):
    secu_transaction['ratio'] = 1
    for day, ratio in zip(split_all_day, split_all_ratio):  # 循环计算各个交易日拆分比例累积
        yn = secu_transaction['tradingDay'] >= day  # series, 大于等于拆分日期的位置为True
        r_list = np.array([ratio if i else 1 for i in yn])  # True的位置，r_list = 拆分比例
        secu_transaction['ratio'] = secu_transaction['ratio'] * r_list
    secu_transaction['amount_refined'] = secu_transaction['amount'] / secu_transaction['ratio']
    return secu_transaction


def get_trading_day_from_start(start_date, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')

    today = str(datetime.date.today())
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate >= '{start_date}' and TradingDate <= '{today}'
              order by TradingDate
    '''
    df = pd.read_sql(sql, engine)
    # df['TradingDate'] = df['TradingDate'].astype(str).str[:10]
    return df


def get_trading_days(start_date, end_date, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')

    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate >= '{start_date}' and TradingDate <= '{end_date}'
              order by TradingDate
    '''
    df = pd.read_sql(sql, engine)
    # df['TradingDate'] = df['TradingDate'].astype(str).str[:10]
    return df


# 获取上一个交易日
def get_trading_day_last(engine, today):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{today}' 
              order by TradingDate desc limit 1
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].iloc[0]

    return result


# 获取近n个交易日
def get_trading_day_last_n(engine, end_date, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate <= '{end_date}' 
              order by TradingDate desc limit {n}
    '''

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()

    return result


# 更新数据表 client_holding_by_quarter（季度持仓份额和单位净值）
def update_client_holding_by_quarter(engine, user_id, client_id, df_transaction, start_date, td_last,
                                     df_split, df_nv, df_fund_type, code_mapping):
    dividend_reinvest = df_transaction['dividend_reinvest'].iloc[0]

    # 删除旧数据
    with engine.connect() as conn:
        sql = f'''delete from {tn_holding_by_quarter} 
                  where user_id={user_id} and client_id={client_id} 
                    and end_date>='{start_date}' and dividend_reinvest={dividend_reinvest}
        '''
        conn.execute(sql)
    logger.info(f'client_id: {client_id} delete_holding_quarter(>={start_date}) finish')

    # 获取需要计算持仓的季度日
    date_lst = list(pd.date_range(start_date, td_last + pd.offsets.QuarterBegin(1), freq='Q'))
    date_lst = [date for date in date_lst if start_date <= date <= td_last]  # 满足区间条件的季度日
    date_lst = date_lst + [td_last]  # 增加最新交易日
    date_lst = sorted(list(set(date_lst)))
    logger.info(f'date_lst: {len(date_lst)}')

    amount_list = []
    for date in date_lst:
        logger.info(f'quarter_date: {date}')
        df_tmp = df_transaction[df_transaction['tradingDay'] <= date]
        # df_amounts: 'secuCode', 'amount', 'money', 'innercode', 'costNV'
        df_amounts, _ = get_amount_by_transactions(df_tmp, date, df_split, df_nv, code_mapping, 'before')
        df_amounts = df_amounts[['secuCode', 'amount', 'costNV']]
        df_amounts = df_amounts.rename(columns={'secuCode': 'secucode', 'costNV': 'unitnv'})
        df_amounts['end_date'] = date
        df_amounts['client_id'] = client_id
        df_amounts['user_id'] = user_id
        df_amounts['dividend_reinvest'] = dividend_reinvest

        amount_list.append(df_amounts)

    if len(amount_list) > 0:
        df_result = pd.concat(amount_list, ignore_index=True)
    else:
        df_result = pd.DataFrame()

    return df_result


# 计算交易日date对应的持仓数据
def calculate_holding_by_date(df_transaction, user_id, client_id, date, code_mapping,
                              df_dividend, df_split, df_nv, df_fund_type):
    # df_transaction： 交易明细表的13个字段
    logger.info(f'exec calculate_holding_by_date')
    df_result_list = []
    df_result_summary_list = []
    dividend_reinvest = df_transaction['dividend_reinvest'].iloc[0]

    # 循环每个基金 ---------------------------------------------------------------------------
    secu_list = df_transaction['secuCode'].unique().tolist()
    for secuCode in secu_list:
        # 该基金 date交易日之前的交易明细 --------------------------------------
        secu_transaction = df_transaction[(df_transaction['secuCode'] == secuCode) &
                                          (df_transaction['tradingDay'] <= date)]\
            .sort_values('tradingDay').reset_index(drop=True)
        if secu_transaction.empty:
            continue

        start = secu_transaction['tradingDay'].min()  # 该基金的最早交易日
        innercode = secu_transaction['innercode'].iloc[0]
        if innercode in code_mapping:
            innercode = code_mapping.get(innercode)

        # 将所有申购和赎回的数额根据拆分比例折算成最初一笔申购时的数额 amount_refined
        df_split_secu = df_split[(df_split['InnerCode'] == innercode) &
                                 (df_split['ActualSplitDay'] <= date) &
                                 (df_split['ActualSplitDay'] > start)]
        split_day = df_split_secu.ActualSplitDay.tolist()  # 该基金的拆分日期
        split_ratio = df_split_secu.AFSplitRatio.tolist()  # 该基金的拆分比例
        # 增加字段 ratio, amount_refined
        secu_transaction = get_amount_refined(secu_transaction, split_day, split_ratio)

        # 按日归集的申购数额，使用了amount_refined
        buy = secu_transaction[secu_transaction.transaction > 0]  # 所有申购交易
        sell = secu_transaction[secu_transaction.transaction < 0]  # 所有赎回交易
        buy_daily = buy.groupby('tradingDay').apply(lambda x: x.amount_refined.sum())

        # 按日计算的红利再投份额
        buy_reinvest = buy[buy['reinvest_shares'] == 1]
        buy_reinvest_daily = buy_reinvest.groupby('tradingDay').apply(lambda x: x.amount_refined.sum())
        if buy_reinvest_daily.empty:
            buy_reinvest_daily = pd.Series(dtype='float64')

        buy_cum = round(buy_daily.cumsum(), 2)  # 每个申购日的历史累计申购份额
        sell_sum = round(sell['amount_refined'].sum(), 2)  # 历史累计赎回份额，使用了amount_refined
        if len(buy_cum[buy_cum - sell_sum > 0.1]) == 0:  # 如果已被全部赎回，说明当前不持有该基金，跳过
            continue

        # 计算日频净申购份额（其中的红利再投份额单独一列） --------------------------------
        start_date = buy_cum[buy_cum - sell_sum > 0].index[0]  # 当前持有份额的第一个交易日
        buy_daily.name = 'amount'
        buy_reinvest_daily.name = 'reinvest_amount'
        buy_daily = pd.concat([buy_daily, buy_reinvest_daily], axis=1)
        # tradingDay(index), amount, reinvest_amount
        df_net_buy = buy_daily[buy_daily.index >= start_date]
        # 在start_date申购的份额目前剩余的份额
        df_net_buy['amount'].iloc[0] = buy_cum[start_date] - sell_sum
        df_net_buy['reinvest_amount'] = df_net_buy['reinvest_amount'].fillna(0)

        # 计算交易手续费 fee（>=当前持有份额的第一个交易日）
        secu_transaction = secu_transaction.reset_index(drop=True)
        loc_list = np.where(secu_transaction.tradingDay >= start_date)[0]
        secu_transaction = set_fee(secu_transaction, loc_list)

        # 将调整后的申购数量根据拆分系数重新折算成实际净申购数量
        df_ratio = secu_transaction[['tradingDay', 'ratio']].drop_duplicates()
        df_net_buy = df_net_buy.join(df_ratio.set_index('tradingDay'))
        df_net_buy['amount'] = df_net_buy['amount'] * df_net_buy['ratio']
        df_net_buy['reinvest_amount'] = df_net_buy['reinvest_amount'] * df_net_buy['ratio']
        df_net_buy['tradingDay'] = df_net_buy.index
        # df_net_buy: tradingDay, amount, reinvest_amount, ratio
        df_net_buy = df_net_buy.reset_index(drop=True)

        # 合并净值和分红 -----------------------------------------------------------
        # df_nv： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
        df_nv_secu = df_nv.loc[innercode]  # 返回索引为 EndDate的 df
        df_nv_secu = df_nv_secu[(df_nv_secu.index <= date) & (df_nv_secu.index >= start)]
        df_nv_secu = df_nv_secu.reset_index()
        if df_nv_secu.empty:
            continue

        # 20250910 修改bug：7142 【组合列表】当前持仓列表把分红处理为亏损了
        df_dividend_secu = df_dividend[(df_dividend['InnerCode'] == innercode) &
                                       (df_dividend['ExRightDate'] <= date) &
                                       (df_dividend['ExRightDate'] > start)]
        # if dividend_reinvest == 0:  # 现金分红
        #     df_dividend_secu = df_dividend[(df_dividend['InnerCode'] == innercode) &
        #                                    (df_dividend['ExRightDate'] <= date) &
        #                                    (df_dividend['ExRightDate'] > start)]
        # else:
        #     df_dividend_secu = pd.DataFrame(columns=['InnerCode', 'ExRightDate', 'ActualRatioAfterTax'])

        # df_nv_dividend: EndDate, InnerCode, UnitNV, DailyProfit, NVDailyGrowthRate, ActualRatioAfterTax
        df_nv_dividend = df_nv_secu.join(df_dividend_secu.set_index('ExRightDate'), on='EndDate')
        df_nv_dividend['InnerCode'] = innercode
        df_nv_dividend['ActualRatioAfterTax'] = df_nv_dividend['ActualRatioAfterTax'].fillna(0)

        df_split_secu = df_split_secu[df_split_secu['ActualSplitDay'] >= start_date]

        # # 交易手续费 fee
        # df_fee = secu_transaction[['tradingDay', 'fee']]
        # df_fee_sum = df_fee.groupby('tradingDay')['fee'].sum().reset_index()
        # df_net_buy = df_net_buy.join(df_fee_sum.set_index('tradingDay'), on='tradingDay')

        # 构造可直接计算分红不投收益的虚拟净值量"added" -----------------------------------------------
        df_added = calculate_added(df_net_buy, df_nv_dividend, df_split_secu)

        # 交易手续费 fee
        df_fee = secu_transaction[['tradingDay', 'fee']]
        df_fee_sum = df_fee.groupby('tradingDay')['fee'].sum().reset_index()
        df_added = df_added.join(df_fee_sum.set_index('tradingDay'), on='EndDate')
        df_added = df_added.drop_duplicates()

        # 当前持有份额的收益（持仓金额、持仓成本、持仓收益、昨日收益、日收益率） --------------
        money_fund = False  # 是否为货币基金
        fund_type = df_fund_type[df_fund_type['InnerCode'] == innercode]['FundType']
        if len(fund_type) > 0 and fund_type.iloc[0] == 131010:
            money_fund = True
        last_trading_day = df_nv_secu['EndDate'].max()

        # # 赎回份额
        # df_sell = sell.copy()
        # df_sell = df_sell[['tradingDay','amount']].rename(columns={'amount': 'amount_sell'})
        # df_sell = df_sell.groupby('tradingDay')['amount_sell'].sum().reset_index()
        # df_added = df_added.join(df_sell.set_index('tradingDay'), on='tradingDay')
        df_added = calc_holding_return(df_added, df_nv_secu, money_fund, last_trading_day)

        # 调整入库格式 ----------------------------------------------------------
        result = adjust_holding_insert(df_added, last_trading_day, user_id, client_id,
                                       secuCode, innercode, dividend_reinvest)
        df_result_list.append(result)
        result_summary = adjust_holding_summary_insert(result, last_trading_day, user_id, client_id,
                                                       secuCode, innercode, dividend_reinvest)
        df_result_summary_list.append(result_summary)

    logger.info(f'df_result_list: {len(df_result_list)}')
    logger.info(f'df_result_summary_list: {len(df_result_summary_list)}')

    if len(df_result_list) > 0:
        result = pd.concat(df_result_list, ignore_index=True).drop_duplicates()
    else:
        result = None

    if len(df_result_summary_list) > 0:
        result_summary = pd.concat(df_result_summary_list, ignore_index=True).drop_duplicates()
        if not result_summary.empty:
            result_summary['uuid'] = str(uuid.uuid4())  # 随机
    else:
        result_summary = None

    return result, result_summary


# 调整df格式，用于插入"client_holding"表
def adjust_holding_insert(df_added, last_trading_day, user_id, client_id, secucode, innercode, dividend_reinvest):

    result = df_added[df_added.TradingDay.notna()].copy()  # .copy()此法不会报slice警告
    result['EndDate'] = last_trading_day
    result['user_id'] = user_id
    result['client_id'] = client_id
    result['SecuCode'] = secucode
    result['InnerCode'] = innercode
    result['holding_return'] = result['holding_profit'] / result['holding_cost']
    result.loc[result['holding_cost'] <= 0.0001, 'holding_return'] = np.nan
    result['status'] = 'active'
    result['holding_period'] = (result['EndDate'] - pd.to_datetime(result['TradingDay'])).dt.days + 1
    result.loc[result.holding_period == 1, 'last_day_return'] = 0  # 昨天刚买如今没收益
    result.loc[result.holding_period == 1, 'growth_rate'] = 0
    result = result.sort_values('holding_period')
    result['dividend_reinvest'] = dividend_reinvest
    result['create_time'] = datetime.datetime.now()
    result = result[['user_id', 'client_id', 'SecuCode', 'InnerCode', 'TradingDay', 'EndDate', 'UnitNV', 'CostNV',
                     'amount_now', 'holding_balance', 'holding_cost', 'holding_profit', 'holding_return',
                     'holding_period', 'growth_rate', 'last_day_return', 'dividend_reinvest', 'status', 'create_time']]
    result = result.rename(columns={'amount_now': 'amount'})

    return result


# 调整df格式，用于插入"client_holding_summary"表
def adjust_holding_summary_insert(result, last_trading_day, user_id, client_id, secucode, innercode, dividend_reinvest):

    result = result.reset_index(drop=True)
    result_summary = pd.DataFrame({'EndDate': [last_trading_day]})  # 空df后续操作仍为零行
    result_summary['user_id'] = user_id
    result_summary['client_id'] = client_id
    result_summary['SecuCode'] = secucode
    result_summary['status'] = 'active'
    result_summary['UnitNV'] = result['UnitNV']
    result_summary['InnerCode'] = innercode

    # 20250826 修改growth_rate字段值的取值逻辑，因为如果有多条，只会取第一个，当遇到分红日时会取到分红日对应交易记录的增长率（值为0）
    # result_summary['growth_rate'] = result['growth_rate']
    if len(result['growth_rate']) > 1:
        result_summary['growth_rate'] = result['growth_rate'].iloc[1]
    else:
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
    result_summary['create_time'] = datetime.datetime.now()
    result_summary = result_summary[['user_id', 'client_id', 'SecuCode', 'InnerCode', 'TradingDay', 'EndDate',
                                     'UnitNV', 'CostNV', 'amount', 'holding_balance', 'holding_cost', 'holding_profit',
                                     'holding_return', 'holding_period', 'growth_rate', 'last_day_return',
                                     'dividend_reinvest', 'status', 'create_time']]

    return result_summary


# 计算截止至最近净值日，当前持有份额的收益（持仓金额、持仓成本、持仓收益、昨日收益、日收益率）
def calc_holding_return(df_added, df_nv_secu, money_fund, last_trading_day):
    df_nv_secu = df_nv_secu.sort_values('EndDate')
    nv_last = df_added.loc[df_added['EndDate'] == last_trading_day, 'UnitNV'].values[0]
    df_added['holding_balance'] = df_added.apply(lambda x: x['amount_now'] * nv_last, axis=1)  # 持仓金额

    # # 持仓成本
    # df_added = df_added.sort_values('tradingDay')
    # for i in range(len(df_added)):
    #     row = df_added.iloc[i]
    #     if i == 0:
    #         df_added.iloc[i, 'holding_cost'] = row['amount_now'] * row['CostNV']
    #     else:
    #         row_last = df_added.iloc[i - 1]
    #         df_added.iloc[i, 'holding_cost'] = row_last['holding_cost'] - row['amount_sell'] * row['CostNV']

    df_added['holding_cost'] = df_added.apply(lambda x:
                                              (x['amount'] - x['reinvest_amount']) * x['UnitNV'] + x['fee'], axis=1)
    df_added['holding_profit'] = df_added['holding_balance'] - df_added['holding_cost']
    if not money_fund:  # 非货币基金
        if len(df_nv_secu) > 1:
            before_last = df_nv_secu['EndDate'].tolist()[-2]
            added = df_added.loc[df_added['EndDate'] == last_trading_day, 'added'].values[0]
            before_added = df_added.loc[df_added['EndDate'] == before_last, 'added'].values[0]

            # 昨日收益: amount_now * (最近1日的added - 倒数第2日的added)
            df_added['last_day_return'] = df_added['amount_now'] * (added - before_added)

            # 日收益率: (最近1日的added - 倒数第2日的added)/倒数第2日的UnitNV，不能除以倒数第2日的added！
            nv = df_added.loc[df_added['EndDate'] == before_last, 'UnitNV'].values[0]
            df_added['growth_rate'] = (added - before_added) / nv
        else:
            # 若该基金当前仅有1个净值日，则将昨日收益和日收益率设为0
            df_added['last_day_return'] = 0
            df_added['growth_rate'] = 0

    else:  # 货币基金
        if len(df_nv_secu) > 1:
            dp = df_added.loc[df_added['EndDate'] == last_trading_day, 'DailyProfit']
            nvgr = df_added.loc[df_added['EndDate'] == last_trading_day, 'NVDailyGrowthRate'].values[0]
            if dp.empty or pd.isna(dp.values[0]):
                df_added['growth_rate'] = nvgr
            else:
                df_added['growth_rate'] = dp.values[0] / 10000  # 日收益率即为万份收益/10000

            df_added['last_day_return'] = df_added['amount_now'] * df_added['growth_rate']
        else:
            df_added['last_day_return'] = 0
            df_added['growth_rate'] = 0

    # df_added = df_added.rename(columns={'tradingDay': 'TradingDay'})
    # df_added['UnitNV'] = nv_last

    df_added = df_added.rename(columns={'UnitNV': 'CostNV', 'tradingDay': 'TradingDay'})
    df_added['UnitNV'] = df_added.loc[df_added['EndDate'] == last_trading_day, 'CostNV'].values[0]

    return df_added


# 利用该基金的单位净值、分红、拆分信息构造可直接计算分红不投收益的虚拟净值量"added"
def calculate_added(df_net_buy, df_nv_dividend, df_split_secu):
    # df_net_buy: tradingDay, amount, reinvest_amount, ratio
    # df_nv_dividend：EndDate, InnerCode, UnitNV, ActualRatioAfterTax
    # df_split_secu: InnerCode, ActualSplitDay, AFSplitRatio

    # tradingDay, amount, reinvest_amount, ratio, EndDate, InnerCode, UnitNV, ActualRatioAfterTax, fee
    df = pd.merge(df_net_buy, df_nv_dividend, how='outer', left_on='tradingDay', right_on='EndDate')
    if df_nv_dividend.empty:
        df['EndDate'] = df['tradingDay']

    df = df.sort_values('EndDate')
    df['amount'] = df['amount'].fillna(method='ffill')
    # df['fee'] = df['fee'].fillna(method='ffill')

    # 增加字段：dividend, r_for_multi, amount_now, UnitNV_splited, dividend_cum, added, cum_daily_profit
    df['dividend'] = df['ActualRatioAfterTax'] / 10  # ActualRatioAfterTax指每10份的分红
    df['r_for_multi'] = 1
    df['amount_now'] = df['amount']
    for day, ratio in zip(df_split_secu['ActualSplitDay'], df_split_secu['AFSplitRatio']):
        # 循环计算净申购份额在未来拆分后的份额和折算比例
        yn = df['EndDate'] < day  # 净值日小于拆分日为True。
        r_list_amount = np.array([ratio if i else 1 for i in yn])  # True的位置为拆分比例
        df['amount_now'] = df['amount_now'] * r_list_amount  # 分拆后的份额
        df['r_for_multi'] = df['r_for_multi'] / r_list_amount  # 拆分比例的倒数

    df['dividend'] = df['dividend'] * df['r_for_multi']  # 分拆后的分红
    df['UnitNV_splited'] = df['UnitNV'] * df['r_for_multi']  # 考虑拆分的累计净值

    # df['CostNV'] = df['UnitNV_splited'] - df['dividend'] + df['fee']/df['amount_now']  # 20240507 成本净值

    df['dividend_cum'] = df['dividend'].cumsum().fillna(0)  # 累计分红

    df['added'] = df['dividend_cum'] + df['UnitNV_splited']  # 考虑拆分和分红的累计净值
    df['cum_daily_profit'] = df['DailyProfit'].cumsum()  # 用于货币基金的收益计算，DailyProfit指万份收益

    return df


# 更新组合的计算状态
def update_client_status(user_id, client_id, status, err_msg=None):
    logger.info(f'start update_client_status')
    engine = DbUtil.get_engine('zhijunfund')
    with engine.connect() as conn:
        if err_msg:
            sql = f'''update {tn_sys_client} set client_status={status}, client_status_msg=%s
                      where create_user={user_id} and client_id={client_id}
            '''
            conn.execute(sql, (err_msg,))
        else:
            sql = f'''update {tn_sys_client} set client_status={status}, client_status_msg=''
                      where create_user={user_id} and client_id={client_id}
            '''
            conn.execute(sql)


# 批处理-组合策略比例调仓前后权重
def update_change_weight_his(dividend_reinvest, client_id, start_date, change_days, hold_summary):
    # hold_summary: user_id, client_id, SecuCode, InnerCode, EndDate, UnitNV, holding_balance, dividend_reinvest
    # 此处 hold_summary 的 dividend_reinvest 只有一个值（0或者1）
    logger.info(f'update_change_weight_his .........')

    # 删除老数据
    engine = DbUtil.get_engine('jywinnet')
    with engine.connect() as conn:
        sql = f'''delete from {tn_weight} 
                  where PortfolioID={client_id} and IfReinvest={dividend_reinvest} and EndDate>='{start_date}' '''
        conn.execute(sql)

    df_list = []
    for change_day in change_days:  # 循环调仓日
        # 获取调仓日的持仓uuid
        uuid = hold_summary[hold_summary['EndDate'] == change_day]
        if uuid.empty:
            continue

        uuid = uuid['uuid'].iloc[0]
        # 查询调仓后持有的基金
        df_after = hold_summary[(hold_summary['uuid'] == uuid) & (hold_summary['holding_balance'] > 0)]
        df_after = df_after.drop_duplicates()
        if df_after.empty:
            continue

        sum = df_after['holding_balance'].sum()
        df_after['WeightAfter'] = round(df_after['holding_balance'] / sum, 4)
        df = df_after[['client_id', 'EndDate', 'SecuCode', 'InnerCode', 'WeightAfter', 'dividend_reinvest']]

        # 查询调仓前的基金
        day_before = hold_summary[hold_summary['EndDate'] < change_day]['EndDate'].max()
        if pd.isna(day_before):
            df['WeightBefore'] = 0
        else:
            uuid = hold_summary[hold_summary['EndDate'] == day_before]['uuid'].iloc[0]
            df_before = hold_summary[(hold_summary['uuid'] == uuid) & (hold_summary['holding_balance'] > 0)]
            df_before = df_before.drop_duplicates()
            if df_before.empty:
                df['WeightBefore'] = 0
            else:
                sum = df_before['holding_balance'].sum()
                df_before['WeightBefore'] = round(df_before['holding_balance'] / sum, 4)
                df = df.join(df_before[['SecuCode', 'WeightBefore']].set_index('SecuCode'), on='SecuCode')
                df['WeightBefore'] = df['WeightBefore'].fillna(0)

        df_list.append(df)

    if len(df_list) > 0:
        df_result = pd.concat(df_list, ignore_index=True)
        df_result = df_result.rename(columns={'client_id': 'PortfolioID', 'dividend_reinvest': 'IfReinvest'})
    else:
        df_result = None
        logger.info(f'adjust_data not found')

    return df_result


# 持仓数据入库: 适用于批次调仓/普通交易指令场景
def write_db(df_hold, df_hold_summary, user_id, client_id, start_date, dividend_reinvest, df_fund_type):
    # df_fund_type: InnerCode, FundType
    hold_cnt = len(df_hold)
    logger.info(f'df_hold: {hold_cnt}')
    if hold_cnt == 0:
        logger.info(f'no data to write')
        return

    # 20240419 对每个基金持仓数据的最新EndDate，如果在明细表中没有查到该日期到今天的交易数据，就设置为active，否则inactive
    engine = DbUtil.get_engine('zhijunfund')
    today = str(datetime.date.today())
    # 查询该组合交易明细表中每个基金截止到最新交易日的最新tradingDay
    sql = f'''select secuCode, max(tradingDay) as MaxTradingDay 
              from {tn_transaction}
              where client_id = {client_id} and tradingDay < '{today}'
              group by secuCode
    '''
    df_tran_maxdate = pd.read_sql(sql, engine)
    logger.info(f'df_tran_maxdate: {len(df_tran_maxdate)}')

    # # EndDate为最新净值日，由于QDII/FOF基金披露净值的延迟，导致与其他基金的最新净值日不一致, 需对QDII/FOF基金特殊处理
    # end_date = df_hold['EndDate'].max()
    # date_top3 = get_trading_day_last_n(engine, end_date, 3)
    # logger.info(f'date_top3: {date_top3}')
    #
    # # 类型代码为14开头的是QDII基金(T-2披露净值)，15开头的是FOF基金(T-3披露净值)
    # def set_status(s, date_top3):
    #     fund_type = str(s['FundType'])[:2]
    #     ed = s['EndDate']
    #     status = 'active'
    #     if fund_type == '14':
    #         if ed < date_top3[1]:
    #             status = 'inactive'
    #     elif fund_type == '15':
    #         if ed < date_top3[2]:
    #             status = 'inactive'
    #     else:
    #         if ed < date_top3[0]:
    #             status = 'inactive'
    #
    #     return status

    # 处理 df_hold -----------------------------------------
    # df_hold = df_hold.join(df_fund_type.set_index('InnerCode'), on='InnerCode')
    df_hold = df_hold.join(df_tran_maxdate.set_index('secuCode'), on='SecuCode')
    df_hold['rank'] = df_hold.groupby('SecuCode')['EndDate'].rank(ascending=False, method='min')

    delete_min = df_hold['EndDate'].min()
    logger.info(f'start_date: {start_date}  delete_min: {delete_min}')
    with engine.connect() as conn:
        # 删除旧数据
        sql = f'''delete from {tn_holding}
                  where user_id={user_id} and client_id={client_id} 
                    and dividend_reinvest={dividend_reinvest} and EndDate >= '{delete_min}'
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding}] old_delete finish')

        # 更新旧数据的状态
        sql = f'''update {tn_holding} set status='inactive'
                  where user_id={user_id} and client_id={client_id} and status='active'
                    and dividend_reinvest={dividend_reinvest}
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding}] old_status_update finish')

    # df_hold['status'] = df_hold.apply(set_status, args=(date_top3,), axis=1)
    # df_hold = df_hold.drop('FundType', axis=1)
    df_hold['status'] = df_hold.apply(
        lambda x: 'active' if x['rank'] == 1 and x['EndDate'] >= x['MaxTradingDay'] else 'inactive', axis=1)
    df_hold = df_hold.drop(['rank', 'MaxTradingDay'], axis=1)
    df_hold.to_sql(tn_holding, engine, if_exists='append', index=False)
    logger.info(f'[{tn_holding}] write_db finish')

    # 处理 df_hold_summary -----------------------------------------
    hold_summary_cnt = len(df_hold_summary)
    logger.info(f'df_hold_summary: {hold_summary_cnt}')

    # df_hold_summary = df_hold_summary.join(df_fund_type.set_index('InnerCode'), on='InnerCode')
    df_hold_summary = df_hold_summary.join(df_tran_maxdate.set_index('secuCode'), on='SecuCode')
    df_hold_summary['rank'] = df_hold_summary.groupby('SecuCode')['EndDate'].rank(ascending=False, method='min')
    with engine.connect() as conn:
        # 先删除旧数据
        sql = f'''delete from {tn_holding_summary}
                  where user_id={user_id} and client_id={client_id} 
                    and dividend_reinvest={dividend_reinvest} and EndDate >= '{delete_min}'
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding_summary}] old_delete finish')
        # 更新旧数据的状态
        sql = f'''update {tn_holding_summary} set status='inactive'
                  where user_id={user_id} and client_id={client_id} and status='active'
                    and dividend_reinvest={dividend_reinvest}
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding_summary}] old_status_update finish')

    # df_hold_summary['status'] = df_hold_summary.apply(set_status, args=(date_top3,), axis=1)
    # df_hold_summary = df_hold_summary.drop('FundType', axis=1)
    df_hold_summary['status'] = df_hold_summary.apply(
        lambda x: 'active' if x['rank'] == 1 and x['EndDate'] >= x['MaxTradingDay'] else 'inactive', axis=1)
    df_hold_summary = df_hold_summary.drop(['rank', 'MaxTradingDay'], axis=1)
    df_hold_summary.to_sql(tn_holding_summary, engine, if_exists='append', index=False)
    logger.info(f'[{tn_holding_summary}] write_db finish')


def delete_db_holding(user_id, client_id, start_date, dividend_reinvest):
    logger.info(f'start delete_db_holding')
    engine = DbUtil.get_engine('zhijunfund')
    with engine.connect() as conn:
        sql = f'''delete from {tn_holding}
                  where user_id={user_id} and client_id={client_id} 
                    and dividend_reinvest={dividend_reinvest} and EndDate >= '{start_date}'
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding}] old_delete finish')

        sql = f'''delete from {tn_holding_summary}
                  where user_id={user_id} and client_id={client_id} 
                    and dividend_reinvest={dividend_reinvest} and EndDate >= '{start_date}'
        '''
        conn.execute(sql)
        logger.info(f'[{tn_holding_summary}] old_delete finish')


# 20240417 接口：生成组合对应区间的累计收益率-日频序列
def portfolio_cum_return(client_id, start_date, end_date):
    logger.info(f'start portfolio_cum_return')
    logger.info(f'client_id: {client_id}  start_date: {start_date}  end_date: {end_date}')

    result = {'end_date': [], 'cum_return': []}

    # 查询组合的红利再投方式
    engine = DbUtil.get_engine('zhijunfund')

    dividend_reinvest = get_dividend_reinvest_for_client(client_id, engine)
    df_trading_day = get_trading_day_from_start(start_date, engine)

    # 查询组合日收益率
    sql = f'''select end_date, daily_return
              from {tn_client_nv}
              where client_id = {client_id} and dividend_reinvest={dividend_reinvest} 
                and end_date between '{start_date}' and '{end_date}'
    '''
    df_daily_return = pd.read_sql(sql, engine)
    df_daily_return = df_daily_return.drop_duplicates()
    logger.info(f'df_daily_return: {len(df_daily_return)}')

    if df_daily_return.empty:
        logger.warn(f'daily_return not found')
        return result

    # 计算累计收益率
    df_daily_return = df_daily_return.sort_values('end_date')
    df_daily_return['cum_return'] = (df_daily_return['daily_return'] + 1).cumprod() - 1
    df_daily_return['cum_return'] = round(df_daily_return['cum_return'], 6)

    df_daily_return = df_daily_return[df_daily_return['end_date'].isin(df_trading_day['TradingDate'])]
    logger.info(f'[trading_day] df_daily_return: {len(df_daily_return)}')

    df_daily_return['end_date'] = df_daily_return['end_date'].astype(str).str[:10]
    date_lst = df_daily_return['end_date'].tolist()
    cum_return_lst = df_daily_return['cum_return'].tolist()
    result = {'end_date': date_lst, 'cum_return': cum_return_lst}

    return result


# 实时计算某个组合的调仓效果
def calc_one_portfolio_adjust_return(user_id, client_id, dividend_reinvest, td_last, code_mapping, df_dividend, df_split):
    logger.info(f'start calc_one_portfolio_adjust_return')
    logger.info(f'user_id: {user_id}  client_id: {client_id}  dividend_reinvest: {dividend_reinvest}')

    engine = DbUtil.get_engine('zhijunfund')
    # 查询调仓日期(分红再投不视为调仓)
    sql = f'''select create_user as user_id, client_id, secuCode, innercode, tradingDay, transaction, amount, 
                     reinvest_shares, TransactionFee, costNV, dividend_reinvest
              from {tn_transaction} 
              where client_id={client_id} and tradingDay<='{td_last}' and status='new' 
                    and dividend_reinvest={dividend_reinvest}
    '''
    df_transaction_all = pd.read_sql(sql, engine)
    df_transaction_all = df_transaction_all.drop_duplicates()
    logger.info(f'df_transaction_all: {len(df_transaction_all)}')

    # 获取调仓日期
    df_transaction = df_transaction_all[df_transaction_all['reinvest_shares'] != 1]
    df_adjust_date = df_transaction[['client_id', 'tradingDay', 'dividend_reinvest']].drop_duplicates()
    df_adjust_date = df_adjust_date.rename(columns={'client_id': 'PortfolioID', 'tradingDay': 'AdjustDate'})
    logger.info(f'df_adjust_date: {len(df_adjust_date)}')
    logger.info(f'df_adjust_date: {df_adjust_date.columns}')

    # 制作字典
    df_adjust_date = df_adjust_date.sort_values('AdjustDate')
    d = df_adjust_date.groupby('PortfolioID')['AdjustDate'].apply(lambda x: x.tolist()).reset_index()
    adjust_dict = dict(zip(d['PortfolioID'], d['AdjustDate']))
    logger.info(f'adjust_dict: {len(adjust_dict)}')

    engine = DbUtil.get_engine('jywinnet')

    # 获取交易日
    start_date = df_transaction['tradingDay'].min()
    df_trading_days = get_trading_day_from_start(start_date, engine)  # 升序
    logger.info(f'df_trading_days: {len(df_trading_days)}')
    s_trading_days = df_trading_days['TradingDate']

    df_fund_type_all = get_fund_type_all(engine)
    logger.info(f'df_fund_type_all: {len(df_fund_type_all)}')

    code_mapping_all = code_mapping
    df_all_split = df_split
    df_all_dividend = df_dividend

    # 计算近N年区间
    def calculate_interval(df):
        logger.info(f'calculate_interval')

        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，计算截止日为最新交易日
                end = td_last
            else:
                # end = lst[idx + 1]  # 下个调仓日
                end = s_trading_days[s_trading_days <= lst[idx + 1]].max()  # 20240515 包含下个调仓日

            # start = adjust_date + datetime.timedelta(days=1)
            start = s_trading_days[s_trading_days > adjust_date].min()
            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [1], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    # 计算自然年区间
    def calculate_year(df):
        logger.info(f'calculate_year')

        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，如果和最新交易日处于同一个自然年，计算截止日为最新交易日
                if str(td_last)[:4] == str(adjust_date)[:4]:
                    end = td_last
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()
            else:
                # 非最新一次调仓，跟下个调仓日比较，如果处于同一个自然年，计算截止日为下个调仓日的前一天
                adjust_date_next = lst[idx + 1]
                if str(adjust_date_next)[:4] == str(adjust_date)[:4]:
                    # end = adjust_date_next - datetime.timedelta(days=1)
                    end = s_trading_days[s_trading_days <= adjust_date_next].max()
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()

            # start = adjust_date + datetime.timedelta(days=1)
            start = s_trading_days[s_trading_days > adjust_date].min()
            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [2], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    logger.info(f'calculate_interval ---------')
    df_result_1 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest']).apply(calculate_interval)
    df_result_1 = df_result_1.reset_index()
    logger.info(f'df_result_1: {len(df_result_1)}')

    logger.info(f'calculate_year ---------')
    df_result_2 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest']).apply(calculate_year)
    df_result_2 = df_result_2.reset_index()
    logger.info(f'df_result_2: {len(df_result_2)}')
    df_result = pd.concat([df_result_1, df_result_2], ignore_index=True)

    if df_result.empty:
        logger.info(f'df_result is empty')
        return

    df_adjust_return = df_result[['PortfolioID', 'AdjustDate', 'StatType', 'AdjustReturn', 'StartDate', 'EndDate',
                                  'ReturnBefore', 'ReturnAfter']]
    # 入库
    cnt = len(df_adjust_return)
    logger.info(f'df_db: {cnt}')
    if cnt > 0:
        engine = DbUtil.get_engine('jywinnet')
        with engine.connect() as conn:
            sql = f''' delete from {tn_adjust_return} where PortfolioID={client_id} '''
            conn.execute(sql)
        logger.info(f'[PortfolioID={client_id}] delete finish: {tn_adjust_return}')

        df_adjust_return.to_sql(tn_adjust_return, engine, if_exists='append', index=False)
        logger.info(f'[PortfolioID={client_id}] write_db finish: {tn_adjust_return}')

    # 计算多期指标 --------------------------------------------
    end_date = td_last
    logger.info(f'end_date: {end_date}')

    engine = DbUtil.get_engine('zhijunfund')
    # 获取组合创建日期
    # client_id, start_date
    df_startdate = get_client_startdate(engine, client_id)
    logger.info(f'df_startdate：{len(df_startdate)}')
    startdate_dict = dict(zip(df_startdate['client_id'], df_startdate['start_date']))

    df_transaction = df_transaction_all[['client_id', 'tradingDay', 'transaction', 'amount', 'costNV', 'TransactionFee']]
    df_transaction['TransactionFee'] = df_transaction['TransactionFee'].fillna('')
    logger.info(f'df_transaction: {len(df_transaction)}')

    # 计算申购金额、赎回金额
    # 申购金额 = 申购份额 * 申购当日基金份额净值 + 申购费用
    # 赎回金额 = 赎回份额 * 赎回当日基金份额净值 - 赎回费用
    def calculate_money(s):
        transaction = s['transaction']
        amount = s['amount']
        nv = s['costNV']
        fee = s['TransactionFee']
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100 * amount * nv
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0

        if transaction == 1:
            money = amount * nv + fee
        else:
            money = amount * nv - fee

        return money

    df_transaction['money'] = df_transaction.apply(calculate_money, axis=1)
    df_transaction = df_transaction[['client_id', 'tradingDay', 'money']]
    df_transaction = df_transaction.groupby(['client_id', 'tradingDay'])['money'].sum().reset_index()
    logger.info(f'[sum] df_transaction: {len(df_transaction)}')

    # 20240509 查询每个交易日的持仓金额
    # # 查询持仓数据
    # sql = f'''select client_id, EndDate, holding_balance
    #           from {tn_holding_summary}
    #           where client_id = {client_id} and dividend_reinvest = {dividend_reinvest} and EndDate <= '{end_date}'
    # '''
    # df_holding = pd.read_sql(sql, engine)
    # logger.info(f'df_holding: {len(df_holding)}')
    # df_holding = df_holding.groupby(['client_id', 'EndDate'])['holding_balance'].sum().reset_index()
    # logger.info(f'[sum] df_holding: {len(df_holding)}')

    sql = f'''select client_id, end_date, last_holding_balance+daily_profit as holding_balance
              from {tn_client_nv}
              where client_id = {client_id} and dividend_reinvest = {dividend_reinvest} and end_date <= '{end_date}'
    '''
    df_holding = pd.read_sql(sql, engine)
    logger.info(f'df_holding: {len(df_holding)}')

    # 获取区间日期
    firstday_period_dict = get_firstday_period_dict(end_date)
    logger.info(f'firstday_period_dict: {firstday_period_dict}')

    df_result = df_adjust_return.groupby(['PortfolioID', 'StatType'])\
        .apply(calculate_effect, startdate_dict, firstday_period_dict, df_transaction, df_holding)
    logger.info(f'df_result: {len(df_result)}')

    # 入库 ---------------------------
    if df_result.empty:
        logger.info(f'df_result is empty')
        return

    df_result = df_result.reset_index()
    df_result = df_result[['PortfolioID', 'StatType', 'Period', 'AdjustCnt', 'WinRate', 'AdjustReturn', 'TurnoverRate']]
    df_result['EndDate'] = end_date

    cnt = len(df_result)
    logger.info(f'df_db: {cnt}')
    if cnt > 0:
        engine = DbUtil.get_engine('jywinnet')
        with engine.connect() as conn:
            sql = f'''delete from {tn_adjust_effect} where PortfolioID={client_id} '''
            conn.execute(sql)
        logger.info(f'[PortfolioID={client_id}] delete finish: {tn_adjust_effect}')

        df_result.to_sql(tn_adjust_effect, engine, if_exists='append', index=False)
        logger.info(f'[PortfolioID={client_id}] write_db finish: {tn_adjust_effect}')

    logger.info(f'calc_one_portfolio_adjust_return finish')


# ================================= 定时任务 ================================================================
# 每日定时更新所有组合当前持仓（凌晨1点） 参考自：update_all_clients_holding_revenue
# 20240411 将 更新指标和分布的接口 合并到本接口
# 20240506 只跑组合实际分红方式对应的数据
def update_all_holding_indicators():
    # 不通过上一日持仓数据增量更新收益的原因是基金的分红、拆分等信息的录入可能会有较长时间的滞后。
    # 此方法虽然效率不是最高，但计算结果最准确
    logger.info(f'start update_all_holding_indicators')
    engine_zj = DbUtil.get_engine('zhijunfund')

    # 获取对应的交易明细
    today = str(datetime.date.today())
    td_last = get_trading_day_last(engine_zj, today)
    logger.info(f'td_last: {td_last}')

    df_all_transaction = get_all_transaction(engine_zj, td_last)
    logger.info(f'df_all_transaction: {len(df_all_transaction)}')

    df_dividend_reinvest = get_dividend_reinvest(engine_zj)
    logger.info(f'df_dividend_reinvest: {len(df_dividend_reinvest)}')

    # 过滤数据：只取对应的分红再投方式
    df_all_transaction = df_all_transaction.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_all_transaction = df_all_transaction[df_all_transaction['dr'] == df_all_transaction['dividend_reinvest']]
    logger.info(f'[target_dividend_reinvest] df_all_transaction: {len(df_all_transaction)}')

    engine = DbUtil.get_engine('jywinnet')
    # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
    df_trans = get_fund_trans(engine, today)
    logger.info(f'df_trans: {len(df_trans)}')

    code_lst = get_code_lst(df_trans)
    logger.info(f'code_lst: {len(code_lst)}')

    # 基金类型: InnerCode, FundType
    df_fund_type_all = get_fund_type_all(engine)
    logger.info(f'df_fund_type_all: {len(df_fund_type_all)}')

    df_all_split = get_all_split(engine)
    logger.info(f'df_all_split: {len(df_all_split)}')

    df_all_dividend = get_all_dividend(engine)
    logger.info(f'df_all_dividend: {len(df_all_dividend)}')

    df_clients = df_all_transaction[['user_id', 'client_id']].drop_duplicates()
    df_clients = df_clients.sort_values('client_id', ascending=False)
    length = len(df_clients)
    logger.info(f'df_clients: {length}')
    cnt = 0
    # 循环每个组合,计算最新持仓和季度持仓 ------------------------------------------------------
    for user_id, client_id in zip(df_clients['user_id'], df_clients['client_id']):
        cnt += 1
        logger.info(f'[client_id={client_id}] processing: {cnt}/{length}')
        try:
            # 交易明细只取当前持仓的基金
            df_transaction = df_all_transaction[(df_all_transaction['user_id'] == user_id) &
                                                (df_all_transaction['client_id'] == client_id)]
            logger.info(f'df_transaction: {len(df_transaction)}')

            s_innercode = df_transaction['innercode'].drop_duplicates()
            logger.info(f's_innercode: {len(s_innercode)}')

            code_mapping = trans_mapping_for_funds(code_lst, s_innercode)  # 转型前后映射关系
            logger.info(f'code_mapping: {len(code_mapping)}')
            fund_innercodes = set(s_innercode)
            fund_innercodes.update(code_mapping.keys())  # 组合所有持仓基金代码（增加转型前的代码）
            logger.info(f'fund_innercodes: {len(fund_innercodes)}')

            start_date = df_transaction['tradingDay'].min()
            # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
            df_split = df_all_split[df_all_split['InnerCode'].isin(fund_innercodes) &
                                    (df_all_split['ActualSplitDay'] >= start_date) &
                                    (df_all_split['ActualSplitDay'] <= today)]
            df_split = df_split.replace({'InnerCode': code_mapping})
            logger.info(f'df_split: {len(df_split)}')

            # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
            df_nv = get_all_nv(engine, today, code_mapping, fund_innercodes)  # 获取基金净值数据

            # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
            df_dividend = df_all_dividend[df_all_dividend['InnerCode'].isin(fund_innercodes) &
                                          (df_all_dividend['ExRightDate'] >= start_date) &
                                          (df_all_dividend['ExRightDate'] <= today)]
            df_dividend = df_dividend.replace({'InnerCode': code_mapping})
            logger.info(f'df_dividend: {len(df_dividend)}')

            # 基金类型: InnerCode, FundType
            df_fund_type = df_fund_type_all[df_fund_type_all['InnerCode'].isin(fund_innercodes)]
            logger.info(f'df_fund_type: {len(df_fund_type)}')

            df_hold_list = []
            df_hold_summary_list = []

            # 最新持仓
            hold, hold_summary = calculate_holding_by_date(df_transaction, user_id, client_id, td_last, code_mapping,
                                                           df_dividend, df_split, df_nv, df_fund_type)
            df_hold_list.append(hold)
            df_hold_summary_list.append(hold_summary)

            # 季度持仓
            df_quarter = update_client_holding_by_quarter(engine_zj, user_id, client_id, df_transaction, start_date, td_last,
                                                          df_split, df_nv, df_fund_type, code_mapping)
            if len(df_quarter) > 0:
                df_quarter.to_sql(tn_holding_by_quarter, engine_zj, if_exists='append', index=False)

            # 合并该组合的持仓 -----------------------------------------------------
            df_hold_list = [i for i in df_hold_list if i is not None]
            if len(df_hold_list) > 0:
                df_hold = pd.concat(df_hold_list, ignore_index=True)

                df_hold_summary_list = [i for i in df_hold_summary_list if i is not None]
                if len(df_hold_summary_list) > 0:
                    df_hold_summary = pd.concat(df_hold_summary_list, ignore_index=True)
                    if not df_hold_summary.empty:
                        # 增加持仓权重字段
                        df_hold_summary['sum'] = df_hold_summary.groupby(['user_id', 'client_id', 'uuid'])['holding_balance'].transform('sum')
                        df_hold_summary['HoldingWeight'] = df_hold_summary['holding_balance'] / df_hold_summary['sum']
                        del df_hold_summary['sum']
                else:
                    df_hold_summary = None
            else:
                df_hold = None
                df_hold_summary = None

            # 最新持仓入库(无则更新持仓状态)
            write_db_daily(client_id, df_hold, df_hold_summary)

            # 组合的指标和分布数据
            dividend_reinvest = df_dividend_reinvest[df_dividend_reinvest['client_id'] == client_id]['dr'].iloc[0]
            update_indicators(user_id, client_id, dividend_reinvest, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
            update_allocation(user_id, client_id, dividend_reinvest)

        except Exception as e:
            logger.error(f'{traceback.format_exc()}')
            error_msg = f"[update_all_holding_indicators] {type(e).__name__}: {e}"
            logger.info(f'error_msg: {error_msg}')
            update_client_status(user_id, client_id, 0, error_msg)
            logger.info(f'update_client_status finish')

    # 组合策略调仓前后权重
    update_adjust_weight(df_clients, df_dividend_reinvest, df_all_transaction)
    logger.info(f'update_adjust_weight finish')

    logger.info(f'update_all_holding_indicators finish')


# 持仓数据入库: 适用于每日定时任务场景
def write_db_daily(client_id, df_hold, df_hold_summary):

    engine = DbUtil.get_engine('zhijunfund')
    # 更新数据库中的状态
    with engine.connect() as conn:
        sql = f'''
                update {tn_holding} set status='inactive'
                where client_id={client_id} and status='active' 
        '''
        conn.execute(sql)

        sql = f'''
                update {tn_holding_summary} set status='inactive'
                where client_id={client_id} and status='active'
        '''
        conn.execute(sql)

    if df_hold_summary is None:
        logger.info(f'[client_id={client_id}] no hold')
        return

    hold_cnt = len(df_hold)
    logger.info(f'df_hold: {hold_cnt}')
    hold_summary_cnt = len(df_hold_summary)
    logger.info(f'df_hold_summary: {hold_summary_cnt}')

    if hold_cnt == 0:
        logger.info(f'no data to write')
        return

    # 删除老数据
    with engine.connect() as conn:
        for index, row in df_hold.iterrows():
            sql = f'''
                    delete from {tn_holding} 
                    where user_id={row['user_id']} and client_id={row['client_id']} and InnerCode={row['InnerCode']}
                        and EndDate='{row['EndDate']}' and dividend_reinvest={row['dividend_reinvest']}
            '''
            conn.execute(sql)

        for index, row in df_hold_summary.iterrows():
            sql = f'''
                    delete from {tn_holding_summary} 
                    where user_id={row['user_id']} and client_id={row['client_id']} and InnerCode={row['InnerCode']}
                        and EndDate='{row['EndDate']}' and dividend_reinvest={row['dividend_reinvest']}
            '''
            conn.execute(sql)

    # 插入
    df_hold.to_sql(tn_holding, engine, if_exists='append', index=False)
    df_hold_summary.to_sql(tn_holding_summary, engine, if_exists='append', index=False)
    logger.info(f'[client_id={client_id}] write_db_daily finish')


# 查询所有组合
def get_all_clients(engine):
    sql = f'''select create_user as user_id, client_id 
              from zhijunfund.{tn_sys_client} 
              where create_user is not null
    '''
    df_client = pd.read_sql(sql, engine)
    df_client = df_client.drop_duplicates()
    # logger.info(f'df_client: {len(df_client)}')
    return df_client


# 定时任务-组合策略调仓前后权重
def update_adjust_weight(df_clients, df_dividend_reinvest, df_all_transaction):
    logger.info(f'start update_adjust_weight')

    engine = DbUtil.get_engine('jywinnet')
    # 查询权重表
    sql = f'''select PortfolioID, max(EndDate) as EndDate 
              from {tn_weight} 
              group by PortfolioID
    '''
    df_weight_all = pd.read_sql(sql, engine)
    df_weight_all['EndDate'] = df_weight_all['EndDate'].astype(str).str[:10]
    logger.info(f'df_weight_all: {len(df_weight_all)}')

    # 获取持仓数据 client_holding_summary
    sql = f'''select user_id, client_id, SecuCode, InnerCode, EndDate, UnitNV, holding_balance, dividend_reinvest, uuid
              from zhijunfund.{tn_holding_summary}
    '''
    df_summary_all = pd.read_sql(sql, engine)
    df_summary_all['EndDate'] = df_summary_all['EndDate'].astype(str).str[:10]
    logger.info(f'df_summary_all: {len(df_summary_all)}')

    # 过滤数据：只取对应的分红再投方式
    df_summary_all = df_summary_all.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_summary_all = df_summary_all[df_summary_all['dr'] == df_summary_all['dividend_reinvest']]
    logger.info(f'[target_dividend_reinvest] df_summary_all: {len(df_summary_all)}')

    df_transaction_all = df_all_transaction[df_all_transaction['reinvest_shares'] != 1]  # 分红再投不算调仓
    df_transaction_all = df_transaction_all[['user_id', 'client_id', 'tradingDay']]
    df_transaction_all['tradingDay'] = df_transaction_all['tradingDay'].astype(str).str[:10]
    df_transaction_all = df_transaction_all.drop_duplicates()
    logger.info(f'df_transaction_all: {len(df_transaction_all)}')

    # 循环组合 --------------------------------------------------------------------------
    for user_id, client_id in zip(df_clients['user_id'], df_clients['client_id']):
        logger.info(f'user_id: {user_id}  client_id: {client_id} -----------')

        df_transaction = df_transaction_all[(df_transaction_all['user_id'] == user_id) &
                                            (df_transaction_all['client_id'] == client_id)]
        # 获取有交易记录,但调仓权重表中无对应日期数据的交易明细
        df_weight = df_weight_all[df_weight_all['PortfolioID'] == client_id]
        if len(df_weight) > 0:  # 增量补充， 否则全量补充
            end_date_weight = df_weight['EndDate'].iloc[0]
            df_transaction = df_transaction[df_transaction['tradingDay'] > end_date_weight]

        df_holding_summary = df_summary_all[(df_summary_all['user_id'] == user_id) &
                                            (df_summary_all['client_id'] == client_id)]
        logger.info(f'df_holding_summary: {len(df_holding_summary)}')

        adjust_days = df_transaction['tradingDay'].drop_duplicates().sort_values(ascending=True)
        logger.info(f'adjust_days: {len(adjust_days)}')

        df_list = []
        for adjust_day in adjust_days:  # 循环调仓日
            # 获取调仓日的持仓uuid
            uuid = df_holding_summary[df_holding_summary['EndDate'] == adjust_day]
            if uuid.empty:
                continue

            uuid = uuid['uuid'].iloc[0]
            # 查询调仓后持有的基金
            df_after = df_holding_summary[(df_holding_summary['uuid'] == uuid) &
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
                uuid = df_holding_summary[df_holding_summary['EndDate'] == day_before]['uuid'].iloc[0]
                df_before = df_holding_summary[(df_holding_summary['uuid'] == uuid) &
                                               (df_holding_summary['holding_balance'] > 0)]
                df_before = df_before.drop_duplicates()
                if df_before.empty:
                    df['WeightBefore'] = 0
                else:
                    sum = df_before['holding_balance'].sum()
                    df_before['WeightBefore'] = round(df_before['holding_balance'] / sum, 4)
                    df = df.join(df_before[['SecuCode', 'WeightBefore']].set_index('SecuCode'), on='SecuCode')
                    df['WeightBefore'] = df['WeightBefore'].fillna(0)

            df_list.append(df)

        if len(df_list) > 0:
            df_result = pd.concat(df_list, ignore_index=True)
            df_result = df_result.rename(columns={'client_id': 'PortfolioID', 'dividend_reinvest': 'IfReinvest'})
            # 该组合数据入库
            logger.info(f'[client={client_id}] df_result: {len(df_result)}')
            df_result.to_sql(tn_weight, DbUtil.get_engine('jywinnet'), if_exists='append', index=False)
        else:
            logger.info(f'[client= {client_id}] adjust_data not found')


# 定时任务 (实时计算某个组合的调仓效果 calc_one_portfolio_adjust_return)
# 计算调仓超额收益-对每个组合的每个调仓日期，根据区间类型不同分两种情况统计：1-近N年区间 2-自然年
# 统计指标：调仓超额收益及其对应的统计区间起止日期
def shzq_adjust_excess_return():
    logger.info(f'start shzq_adjust_excess_return')

    engine = DbUtil.get_engine('zhijunfund')
    today = str(datetime.date.today())
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询组合分红再投方式
    df_dividend_reinvest = get_dividend_reinvest(engine)
    logger.info(f'df_dividend_reinvest: {len(df_dividend_reinvest)}')

    # 查询调仓日期(分红再投不视为调仓)
    df_transaction_all = get_all_transaction(engine, td_last)
    # sql = f'''select create_user as user_id, client_id, secuCode, innercode, tradingDay, transaction, amount,
    #                  reinvest_shares, TransactionFee, costNV, dividend_reinvest
    #           from {tn_transaction}
    #           where tradingDay<='{td_last}' and status='new'
    # '''
    # df_transaction_all = pd.read_sql(sql, engine)
    # df_transaction_all = df_transaction_all.drop_duplicates()
    logger.info(f'df_transaction_all: {len(df_transaction_all)}')

    # 过滤数据：只取对应的分红再投方式
    df_transaction_all = df_transaction_all.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_transaction_all = df_transaction_all[df_transaction_all['dr'] == df_transaction_all['dividend_reinvest']]
    logger.info(f'[target_dividend_reinvest] df_transaction_all: {len(df_transaction_all)}')

    # 获取调仓日期
    df_transaction = df_transaction_all[df_transaction_all['reinvest_shares'] != 1]
    df_adjust_date = df_transaction[['client_id', 'tradingDay', 'dividend_reinvest']].drop_duplicates()
    df_adjust_date = df_adjust_date.rename(columns={'client_id': 'PortfolioID', 'tradingDay': 'AdjustDate'})
    logger.info(f'df_adjust_date: {len(df_adjust_date)}')

    # 制作字典
    df_adjust_date = df_adjust_date.sort_values('AdjustDate')
    d = df_adjust_date.groupby('PortfolioID')['AdjustDate'].apply(lambda x: x.tolist()).reset_index()
    adjust_dict = dict(zip(d['PortfolioID'], d['AdjustDate']))
    logger.info(f'adjust_dict: {len(adjust_dict)}')

    engine = DbUtil.get_engine('jywinnet')

    # 获取交易日
    start_date = df_transaction['tradingDay'].min()
    df_trading_days = get_trading_day_from_start(start_date, engine)  # 升序
    logger.info(f'df_trading_days: {len(df_trading_days)}')
    s_trading_days = df_trading_days['TradingDate']

    df_fund_type_all = get_fund_type_all(engine)
    logger.info(f'df_fund_type_all: {len(df_fund_type_all)}')

    # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
    df_trans = get_fund_trans(engine, today)
    logger.info(f'df_trans: {len(df_trans)}')

    code_mapping_all = trans_mapping_all(df_trans)  # 转型前后映射关系

    df_all_split = get_all_split(engine)
    logger.info(f'df_all_split: {len(df_all_split)}')

    df_all_dividend = get_all_dividend(engine)
    logger.info(f'df_all_dividend: {len(df_all_dividend)}')

    # 计算近N年区间
    def calculate_interval(df):
        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，计算截止日为最新交易日
                end = td_last
            else:
                # end = lst[idx + 1] - datetime.timedelta(days=1)  # 下个调仓日的前一天
                end = s_trading_days[s_trading_days <= lst[idx + 1]].max()

            # start = adjust_date + datetime.timedelta(days=1)
            start = s_trading_days[s_trading_days > adjust_date].min()

            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [1], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    # 计算自然年区间
    def calculate_year(df):
        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，如果和最新交易日处于同一个自然年，计算截止日为最新交易日
                if str(td_last)[:4] == str(adjust_date)[:4]:
                    end = td_last
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()
            else:
                # 非最新一次调仓，跟下个调仓日比较，如果处于同一个自然年，计算截止日为下个调仓日的前一天
                adjust_date_next = lst[idx + 1]
                if str(adjust_date_next)[:4] == str(adjust_date)[:4]:
                    # end = adjust_date_next - datetime.timedelta(days=1)
                    end = s_trading_days[s_trading_days <= adjust_date_next].max()
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()

            # start = adjust_date + datetime.timedelta(days=1)
            start = s_trading_days[s_trading_days > adjust_date].min()

            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [2], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    df_adjust_date = df_adjust_date.sort_values(['PortfolioID', 'AdjustDate'], ascending=[False, True])
    logger.info(f'calculate_interval ---------')
    df_result_1 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest'], sort=False)\
        .apply(calculate_interval)
    df_result_1 = df_result_1.reset_index()
    logger.info(f'df_result_1: {len(df_result_1)}')

    logger.info(f'calculate_year ---------')
    df_result_2 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest'], sort=False)\
        .apply(calculate_year)
    df_result_2 = df_result_2.reset_index()
    logger.info(f'df_result_2: {len(df_result_2)}')
    df_result = pd.concat([df_result_1, df_result_2], ignore_index=True)

    if df_result.empty:
        logger.info(f'df_result is empty')
        return

    df_result = df_result[['PortfolioID', 'AdjustDate', 'StatType', 'AdjustReturn', 'StartDate', 'EndDate',
                           'ReturnBefore', 'ReturnAfter']]
    # 入库
    cnt = len(df_result)
    logger.info(f'df_db: {cnt}')
    if cnt > 0:
        engine = DbUtil.get_engine('jywinnet')
        with engine.connect() as conn:
            sql = f''' delete from {tn_adjust_return}  '''
            conn.execute(sql)
        logger.info(f'delete finish: {tn_adjust_return}')

        df_result.to_sql(tn_adjust_return, engine, if_exists='append', index=False)
        logger.info(f'write_db finish: {tn_adjust_return}')

    logger.info(f'shzq_adjust_excess_return finish')


# 20240520 定时增量更新
# 逻辑：查询SHZQ_Portfolio_AdjustReturn每个组合的最新调仓日A，1 删除对应调仓日A的数据 2 从调仓日A开始计算新数据并入库
def shzq_adjust_excess_return_daily():
    logger.info(f'start shzq_adjust_excess_return_daily')

    engine = DbUtil.get_engine('zhijunfund')
    today = str(datetime.date.today())
    td_last = get_trading_day_last(engine, today)
    logger.info(f'td_last: {td_last}')

    # 查询组合分红再投方式
    df_dividend_reinvest = get_dividend_reinvest(engine)
    logger.info(f'df_dividend_reinvest: {len(df_dividend_reinvest)}')

    # 查询调仓日期(分红再投不视为调仓)
    df_transaction_all = get_all_transaction(engine, td_last)
    logger.info(f'df_transaction_all: {len(df_transaction_all)}')

    # 过滤数据：只取对应的分红再投方式
    df_transaction_all = df_transaction_all.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_transaction_all = df_transaction_all[df_transaction_all['dr'] == df_transaction_all['dividend_reinvest']]
    logger.info(f'[target_dividend_reinvest] df_transaction_all: {len(df_transaction_all)}')

    # 获取调仓日期
    df_transaction = df_transaction_all[df_transaction_all['reinvest_shares'] != 1]
    df_adjust_date = df_transaction[['client_id', 'tradingDay', 'dividend_reinvest']].drop_duplicates()
    # df_adjust_date: PortfolioID, AdjustDate, dividend_reinvest
    df_adjust_date = df_adjust_date.rename(columns={'client_id': 'PortfolioID', 'tradingDay': 'AdjustDate'})
    logger.info(f'df_adjust_date: {len(df_adjust_date)}')

    # 制作字典
    df_adjust_date = df_adjust_date.sort_values('AdjustDate')
    d = df_adjust_date.groupby('PortfolioID')['AdjustDate'].apply(lambda x: x.tolist()).reset_index()
    adjust_dict = dict(zip(d['PortfolioID'], d['AdjustDate']))
    logger.info(f'adjust_dict: {len(adjust_dict)}')

    engine = DbUtil.get_engine('jywinnet')
    # 20240520 查询目标表中每个组合对应的最新调仓日
    sql = f'''select PortfolioID, max(AdjustDate) as MaxAdjustDate
              from {tn_adjust_return}
              group by PortfolioID
    '''
    df_max_adjustdate = pd.read_sql(sql, engine)
    logger.info(f'df_max_adjustdate: {len(df_max_adjustdate)}')

    df_adjust_date = df_adjust_date.join(df_max_adjustdate.set_index('PortfolioID'), on='PortfolioID')
    df_adjust_date = df_adjust_date[pd.isna(df_adjust_date['MaxAdjustDate']) |
                                    (df_adjust_date['AdjustDate'] >= df_adjust_date['MaxAdjustDate'])]
    df_adjust_date = df_adjust_date[['PortfolioID', 'AdjustDate', 'dividend_reinvest']]
    logger.info(f'[daily] df_adjust_date: {len(df_adjust_date)}')

    # 获取交易日
    start_date = df_transaction['tradingDay'].min()
    df_trading_days = get_trading_day_from_start(start_date, engine)  # 升序
    logger.info(f'df_trading_days: {len(df_trading_days)}')
    s_trading_days = df_trading_days['TradingDate']

    df_fund_type_all = get_fund_type_all(engine)
    logger.info(f'df_fund_type_all: {len(df_fund_type_all)}')

    # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
    df_trans = get_fund_trans(engine, today)
    logger.info(f'df_trans: {len(df_trans)}')

    code_mapping_all = trans_mapping_all(df_trans)  # 转型前后映射关系

    df_all_split = get_all_split(engine)
    logger.info(f'df_all_split: {len(df_all_split)}')

    df_all_dividend = get_all_dividend(engine)
    logger.info(f'df_all_dividend: {len(df_all_dividend)}')

    # 计算近N年区间
    def calculate_interval(df):
        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，计算截止日为最新交易日
                end = td_last
            else:
                end = s_trading_days[s_trading_days <= lst[idx + 1]].max()  # 下个调仓日
            start = s_trading_days[s_trading_days > adjust_date].min()

            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [1], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    # 计算自然年区间
    def calculate_year(df):
        row = df.iloc[0]
        portfolio_id = row['PortfolioID']
        adjust_date = row['AdjustDate']
        dividend_reinvest = row['dividend_reinvest']
        if adjust_date >= td_last:  # 只考虑早于最新交易日的调仓
            return None
        else:
            lst = adjust_dict.get(portfolio_id)
            idx = lst.index(adjust_date)
            if idx == 0:  # 第一次交易属于建仓，不作为调仓
                return None

            if idx == len(lst) - 1:  # 最新一次调仓，如果和最新交易日处于同一个自然年，计算截止日为最新交易日
                if str(td_last)[:4] == str(adjust_date)[:4]:
                    end = td_last
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()
            else:
                # 非最新一次调仓，跟下个调仓日比较，如果处于同一个自然年，计算截止日为下个调仓日的前一天
                adjust_date_next = lst[idx + 1]
                if str(adjust_date_next)[:4] == str(adjust_date)[:4]:
                    end = s_trading_days[s_trading_days <= adjust_date_next].max()
                else:
                    end = pd.to_datetime(str(adjust_date)[:4] + '-12-31')  # 否则为调仓当年的年度末
                    end = s_trading_days[s_trading_days <= end].max()
            start = s_trading_days[s_trading_days > adjust_date].min()

            # 计算调仓超额收益
            ar, rb, ra = calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                                                 df_fund_type_all, df_all_split, df_all_dividend, code_mapping_all)

            df_r = pd.DataFrame({'StatType': [2], 'AdjustReturn': [ar], 'StartDate': [start], 'EndDate': [end],
                                 'ReturnBefore': [rb], 'ReturnAfter': [ra]})

            return df_r

    df_adjust_date = df_adjust_date.sort_values(['PortfolioID', 'AdjustDate'], ascending=[False, True])
    logger.info(f'calculate_interval ---------')
    df_result_1 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest'], sort=False)\
        .apply(calculate_interval)
    df_result_1 = df_result_1.reset_index()
    logger.info(f'df_result_1: {len(df_result_1)}')

    logger.info(f'calculate_year ---------')
    df_result_2 = df_adjust_date.groupby(['PortfolioID', 'AdjustDate', 'dividend_reinvest'], sort=False)\
        .apply(calculate_year)
    df_result_2 = df_result_2.reset_index()
    logger.info(f'df_result_2: {len(df_result_2)}')
    df_result = pd.concat([df_result_1, df_result_2], ignore_index=True)

    if df_result.empty:
        logger.info(f'df_result is empty')
        return

    df_result = df_result[['PortfolioID', 'AdjustDate', 'StatType', 'AdjustReturn', 'StartDate', 'EndDate',
                           'ReturnBefore', 'ReturnAfter']]
    # 入库
    cnt = len(df_result)
    logger.info(f'df_db: {cnt}')
    if cnt > 0:
        engine = DbUtil.get_engine('jywinnet')
        with engine.connect() as conn:
            for i, j in zip(df_max_adjustdate['PortfolioID'], df_max_adjustdate['MaxAdjustDate']):
                sql = f''' delete from {tn_adjust_return} where PortfolioID = {i} and AdjustDate >= '{j}' '''
                conn.execute(sql)
        logger.info(f'delete finish: {tn_adjust_return}')

        df_result.to_sql(tn_adjust_return, engine, if_exists='append', index=False)
        logger.info(f'write_db finish: {tn_adjust_return}')

    logger.info(f'shzq_adjust_excess_return_daily finish')


# 计算该组合该次调仓在指定区间内的超额收益: 单期调仓超额收益=调仓后的区间收益率-沿用调仓前的持仓所计算得到的区间收益率
def calculate_excess_return(portfolio_id, adjust_date, dividend_reinvest, start, end,
                            df_fund_type, df_all_split, df_all_dividend, code_mapping_all):
    logger.info(f'calculate_excess_return ---------------------')
    logger.info(f'portfolio_id: {portfolio_id}  adjust_date: {adjust_date}')

    engine = DbUtil.get_engine('zhijunfund')

    # 调仓前的区间收益率 ---------------------
    # df_transaction = df_transaction_all[(df_transaction_all['client_id'] == portfolio_id) &
    #                                     (df_transaction_all['tradingDay'] < adjust_date)]

    # 根据调仓日之前的最新持仓，构造交易明细
    sql = f'''select user_id, client_id, SecuCode as secuCode, InnerCode as innercode, 
                EndDate as tradingDay, UnitNV as costNV, amount
              from {tn_holding_summary}
              where client_id={portfolio_id} and dividend_reinvest={dividend_reinvest} 
                and uuid=(select uuid from {tn_holding_summary} where client_id={portfolio_id} 
                                and dividend_reinvest={dividend_reinvest} 
                                and EndDate=(select max(EndDate) from {tn_holding_summary} 
                                             where client_id={portfolio_id} 
                                             and dividend_reinvest={dividend_reinvest} and EndDate < '{adjust_date}'
                                             )
                            limit 1
                        )
    '''
    df_transaction = pd.read_sql(sql, engine)
    if df_transaction.empty:  # 20240506 兼容异常情况
        logger.info(f'df_transaction is empty')
        return 0, 0, 0

    df_transaction['transaction'] = 1
    df_transaction['dividend_reinvest'] = dividend_reinvest
    df_transaction['reinvest_shares'] = 0
    df_transaction['TransactionFee'] = '0元'

    start_date = df_transaction['tradingDay'].min()
    s_innercode = df_transaction['innercode'].drop_duplicates().tolist()
    code_mapping = {k: v for k, v in code_mapping_all.items() if v in s_innercode}
    fund_innercodes = set(s_innercode)
    fund_innercodes.update(code_mapping.keys())  # 组合所有持仓基金代码（增加转型前的代码）
    logger.info(f'fund_innercodes: {len(fund_innercodes)}')

    # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
    df_split = df_all_split[df_all_split['InnerCode'].isin(fund_innercodes) &
                            (df_all_split['ActualSplitDay'] >= start_date) &
                            (df_all_split['ActualSplitDay'] <= end)]
    df_split = df_split.replace({'InnerCode': code_mapping})
    logger.info(f'df_split: {len(df_split)}')

    # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
    df_nv = get_all_nv(engine, end, code_mapping, fund_innercodes)  # 获取基金净值数据

    # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
    df_dividend = df_all_dividend[df_all_dividend['InnerCode'].isin(fund_innercodes) &
                                  (df_all_dividend['ExRightDate'] >= start_date) &
                                  (df_all_dividend['ExRightDate'] <= end)]
    df_dividend = df_dividend.replace({'InnerCode': code_mapping})
    logger.info(f'df_dividend: {len(df_dividend)}')

    df_income, _ = total_profit(df_transaction, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
    if df_income.empty:
        return_before = 0
    else:
        client_nv = df_income[['EndDate', 'sum_last_return']]
        client_nv = client_nv.rename(columns={'EndDate': 'end_date', 'sum_last_return': 'daily_return'})
        client_nv = client_nv[(client_nv['end_date'] >= start) & (client_nv['end_date'] <= end)]
        logger.info(f'client_nv: {len(client_nv)}')
        return_before = round((client_nv['daily_return'] + 1).prod() - 1, 6)

    # 调仓后的区间收益率 ---------------------
    sql = f'''select client_id, end_date, daily_return
              from {tn_client_nv}
              where client_id={portfolio_id} and dividend_reinvest={dividend_reinvest} 
                and end_date between '{start}' and '{end}'
    '''
    df_dret_after = pd.read_sql(sql, engine)
    df_dret_after = df_dret_after.drop_duplicates()
    logger.info(f'df_dret_after: {len(df_dret_after)}')

    return_after = round((df_dret_after['daily_return'] + 1).prod() - 1, 6)

    excess_return = round(return_after - return_before, 6)
    logger.info(f'excess_return: {excess_return}')
    return excess_return, return_before, return_after


def get_dividend_reinvest(engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')
    # 查询组合分红再投方式
    sql = f'''select client_id, dividend_reinvest as dr
              from {tn_sys_client}
              where dividend_reinvest is not null
    '''
    df_dividend_reinvest = pd.read_sql(sql, engine)
    df_dividend_reinvest = df_dividend_reinvest.drop_duplicates()
    # logger.info(f'df_dividend_reinvest: {len(df_dividend_reinvest)}')
    return df_dividend_reinvest


def get_dividend_reinvest_for_client(client_id, engine=None):
    if engine is None:
        engine = DbUtil.get_engine('zhijunfund')
    # 查询组合分红再投方式
    sql = f'''select dividend_reinvest
              from {tn_sys_client}
              where client_id = {client_id} and dividend_reinvest is not null
    '''
    df_dividend_reinvest = pd.read_sql(sql, engine)
    df_dividend_reinvest = df_dividend_reinvest.drop_duplicates()
    dividend_reinvest = df_dividend_reinvest['dividend_reinvest'].iloc[0]
    return dividend_reinvest


# 定时任务-调仓效果统计（只保留最新统计日期数据）  统计指标：调仓次数、调仓胜率、多期调仓超额收益、换手率
# 根据区间类型不同分两种情况统计：1-近N年区间 2-自然年
def shzq_adjust_effect():
    logger.info(f'start shzq_adjust_effect')

    engine = DbUtil.get_engine('jywinnet')
    today = str(datetime.date.today())
    end_date = get_trading_day_last(engine, today)
    logger.info(f'end_date: {end_date}')

    # 查询单期调仓超额收益
    sql = f'''select PortfolioID, AdjustDate, StatType, AdjustReturn, StartDate, EndDate, ReturnBefore, ReturnAfter
              from {tn_adjust_return}
    '''
    df_adjust_return = pd.read_sql(sql, engine)
    logger.info(f'df_adjust_return: {len(df_adjust_return)}')

    portfolio_ids = df_adjust_return['PortfolioID'].drop_duplicates()
    logger.info(f'portfolio_ids: {len(portfolio_ids)}')

    engine = DbUtil.get_engine('zhijunfund')
    df_dividend_reinvest = get_dividend_reinvest(engine)
    df_dividend_reinvest = df_dividend_reinvest[df_dividend_reinvest['client_id'].isin(portfolio_ids)]
    logger.info(f'[portfolio_ids] df_dividend_reinvest: {len(df_dividend_reinvest)}')

    # 获取组合创建日期
    # client_id, start_date
    df_startdate = get_client_startdate(engine)
    df_startdate = df_startdate[df_startdate['client_id'].isin(portfolio_ids)]
    logger.info(f'df_startdate：{len(df_startdate)}')
    startdate_dict = dict(zip(df_startdate['client_id'], df_startdate['start_date']))

    # 查询交易明细
    client_id_lst = str(tuple(portfolio_ids)).replace(',)', ')')
    sql = f'''select client_id, tradingDay, transaction, amount, costNV, TransactionFee, dividend_reinvest
              from {tn_transaction} 
              where client_id in {client_id_lst} and tradingDay <= '{end_date}' and status='new' 
    '''
    df_transaction_all = pd.read_sql(sql, engine)
    # 过滤数据：只取对应的分红再投方式
    df_transaction_all = df_transaction_all.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_transaction_all = df_transaction_all[df_transaction_all['dr'] == df_transaction_all['dividend_reinvest']]
    df_transaction = df_transaction_all[['client_id', 'tradingDay', 'transaction', 'amount', 'costNV', 'TransactionFee']]
    df_transaction['TransactionFee'] = df_transaction['TransactionFee'].fillna('')
    logger.info(f'df_transaction: {len(df_transaction)}')

    # 计算申购金额、赎回金额
    # 申购金额 = 申购份额 * 申购当日基金份额净值 + 申购费用
    # 赎回金额 = 赎回份额 * 赎回当日基金份额净值 - 赎回费用
    def calculate_money(s):
        transaction = s['transaction']
        amount = s['amount']
        nv = s['costNV']
        fee = s['TransactionFee']
        if '%' in fee:
            fee = float(fee.strip(' %')) / 100 * amount * nv
        else:
            fee = float(fee.strip(' 元')) if '元' in fee else 0

        if transaction == 1:
            money = amount * nv + fee
        else:
            money = amount * nv - fee

        return money

    df_transaction['money'] = df_transaction.apply(calculate_money, axis=1)
    df_transaction = df_transaction[['client_id', 'tradingDay', 'money']]
    df_transaction = df_transaction.groupby(['client_id', 'tradingDay'])['money'].sum().reset_index()
    logger.info(f'[sum] df_transaction: {len(df_transaction)}')

    # # 查询持仓数据
    # sql = f'''select client_id, EndDate, holding_balance, dividend_reinvest
    #           from {tn_holding_summary}
    #           where client_id in {client_id_lst} and EndDate <= '{end_date}'
    # '''
    # df_holding_all = pd.read_sql(sql, engine)
    # # 过滤数据：只取对应的分红再投方式
    # df_holding_all = df_holding_all.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    # df_holding_all = df_holding_all[df_holding_all['dr'] == df_holding_all['dividend_reinvest']]
    # df_holding = df_holding_all[['client_id', 'EndDate', 'holding_balance']]
    # logger.info(f'df_holding: {len(df_holding)}')
    # df_holding = df_holding.groupby(['client_id', 'EndDate'])['holding_balance'].sum().reset_index()
    # logger.info(f'[sum] df_holding: {len(df_holding)}')

    sql = f'''select client_id, end_date, last_holding_balance+daily_profit as holding_balance, dividend_reinvest
              from {tn_client_nv}
              where client_id in {client_id_lst} and end_date <= '{end_date}'
    '''
    df_holding = pd.read_sql(sql, engine)
    logger.info(f'df_holding: {len(df_holding)}')

    # 过滤数据：只取对应的分红再投方式
    df_holding = df_holding.join(df_dividend_reinvest.set_index('client_id'), on='client_id', how='inner')
    df_holding = df_holding[df_holding['dr'] == df_holding['dividend_reinvest']]
    df_holding = df_holding[['client_id', 'end_date', 'holding_balance']]
    logger.info(f'df_holding: {len(df_holding)}')

    # 获取区间日期
    firstday_period_dict = get_firstday_period_dict(end_date)
    logger.info(f'firstday_period_dict: {firstday_period_dict}')

    df_result = df_adjust_return.groupby(['PortfolioID', 'StatType'])\
        .apply(calculate_effect, startdate_dict, firstday_period_dict, df_transaction, df_holding)
    logger.info(f'df_result: {len(df_result)}')

    # 入库 ---------------------------
    if df_result.empty:
        logger.info(f'df_result is empty')
        return

    df_result = df_result.reset_index()
    df_result = df_result[['PortfolioID', 'StatType', 'Period', 'AdjustCnt', 'WinRate', 'AdjustReturn', 'TurnoverRate']]
    df_result['EndDate'] = end_date

    cnt = len(df_result)
    logger.info(f'df_db: {cnt}')
    if cnt > 0:
        engine = DbUtil.get_engine('jywinnet')
        with engine.connect() as conn:
            sql = f''' delete from {tn_adjust_effect}  '''
            conn.execute(sql)
        logger.info(f'delete finish: {tn_adjust_effect}')

        df_result.to_sql(tn_adjust_effect, engine, if_exists='append', index=False)
        logger.info(f'write_db finish: {tn_adjust_effect}')

    logger.info(f'shzq_adjust_effect finish')


# 计算调仓效果：多期调仓指标：多期调仓收益、调仓次数、调仓胜率、换手率
def calculate_effect(df, startdate_dict, firstday_period_dict, df_transaction, df_holding):
    # df: PortfolioID, StatType, AdjustDate, AdjustReturn, StartDate, EndDate, ReturnBefore, ReturnAfter
    row = df.iloc[0]
    portfolio_id = row['PortfolioID']
    stat_type = row['StatType']
    establish_date = startdate_dict.get(portfolio_id)
    if establish_date is None:
        logger.warn(f'[portfolio_id={portfolio_id}] establish_date not found')
        return None

    df_transaction_client = df_transaction[df_transaction['client_id'] == portfolio_id]
    df_holding_client = df_holding[df_holding['client_id'] == portfolio_id]
    df_lst = []

    if stat_type == 1:  # 区间 --------------------------------------
        data_lst = []

        # 近N年 ----------------------
        for period, start_date in firstday_period_dict.items():
            if start_date < establish_date:
                continue
            else:
                df_period = df[df['AdjustDate'] >= start_date]
                adjust_cnt = len(df_period)  # 调仓次数
                if adjust_cnt == 0:
                    data_lst.append([period, adjust_cnt, None, None, None])
                else:
                    # 调仓胜率
                    win_rate = round(len(df_period[df_period['AdjustReturn'] > 0]) / adjust_cnt, 4)
                    # 多期调仓超额收益
                    return_period = (1 + df_period['ReturnAfter']).prod() - (1 + df_period['ReturnBefore']).prod()
                    return_period = round(return_period, 6)
                    # 换手率 =（申购总金额+赎回总金额）/2 /区间内组合日持仓资产市值的平均值
                    money_all = df_transaction_client[df_transaction_client['tradingDay'] >= start_date]['money'].sum()
                    # balance_avg = df_holding_client[df_holding_client['EndDate'] >= start_date]['holding_balance'].mean()
                    balance_avg = df_holding_client[df_holding_client['end_date'] >= start_date]['holding_balance'].mean()
                    turnover_rate = money_all / 2 / balance_avg

                    data_lst.append([period, adjust_cnt, win_rate, return_period, turnover_rate])

        # 成立以来 -------------------------
        adjust_cnt = len(df)  # 调仓次数
        # 调仓胜率
        win_rate = round(len(df[df['AdjustReturn'] > 0]) / adjust_cnt, 4)
        # 多期调仓超额收益
        return_period = (1 + df['ReturnAfter']).prod() - (1 + df['ReturnBefore']).prod()
        return_period = round(return_period, 6)
        # 换手率 =（申购总金额+赎回总金额）/ 2 /区间内组合日持仓资产市值的平均值
        money_all = df_transaction_client['money'].sum()
        # balance_avg = df_holding_client['holding_balance'].mean()
        balance_avg = df_holding_client['holding_balance'].mean()
        turnover_rate = money_all / 2 / balance_avg

        data_lst.append([0, adjust_cnt, win_rate, return_period, turnover_rate])

        # 构造df
        df_tmp = pd.DataFrame(data=data_lst, columns=['Period', 'AdjustCnt', 'WinRate', 'AdjustReturn', 'TurnoverRate'])
        if len(df_tmp) > 0:
            df_lst.append(df_tmp)

    else:  # 自然年 ------------------------------------
        df_tmp = df.copy()
        df_tmp['Period'] = df_tmp['AdjustDate'].astype(str).str[:4]
        df_tmp['Period'] = df_tmp['Period'].astype(int)

        def calc_year(df):
            year = str(df['Period'].iloc[0])
            adjust_cnt = len(df)  # 调仓次数
            # 调仓胜率
            win_rate = round(len(df[df['AdjustReturn'] > 0]) / adjust_cnt, 4)
            # 多期调仓超额收益
            return_period = (1 + df['ReturnAfter']).prod() - (1 + df['ReturnBefore']).prod()
            return_period = round(return_period, 6)
            # 换手率 =（申购总金额+赎回总金额）/ 2 /区间内组合日持仓资产市值的平均值
            money_all = df_transaction_client[df_transaction_client['tradingDay'].astype(str).str[:4] == year]['money'].sum()
            # balance_avg = df_holding_client[df_holding_client['EndDate'].astype(str).str[:4] == year]['holding_balance'].mean()
            balance_avg = df_holding_client[df_holding_client['end_date'].astype(str).str[:4] == year]['holding_balance'].mean()

            turnover_rate = money_all / 2 / balance_avg
            return pd.Series({'AdjustCnt': adjust_cnt, 'WinRate': win_rate, 'AdjustReturn': return_period,
                              'TurnoverRate': turnover_rate})

        df_tmp = df_tmp.groupby('Period').apply(calc_year).reset_index()
        if len(df_tmp) > 0:
            df_lst.append(df_tmp)

    # 合并结果
    if len(df_lst) > 0:
        df_e = pd.concat(df_lst, ignore_index=True)
    else:
        df_e = None

    return df_e


# 获取近N年区间的开始日期
def get_firstday_period_dict(end_date):
    firstday_dict = dict()
    for i in [1, 3, 5]:  # 近N年
        firstday_dict[i] = (end_date - relativedelta(years=i) + relativedelta(days=1))

    return firstday_dict


# 读取建仓日期
def get_client_startdate(engine, client_id=None):
    if client_id:
        sql = f'''select client_id, min(tradingDay) as start_date 
                  from {tn_transaction}
                  where client_id = {client_id}
        '''
    else:
        sql = f'''select client_id, min(tradingDay) as start_date 
                  from {tn_transaction}
                  group by client_id
        '''
    df_startdate = pd.read_sql(sql, engine)
    df_startdate = df_startdate.drop_duplicates()

    return df_startdate


# 20240523 同步修改智君的接口： get_client_holding_cumulative_return
# 20240730 改为异步接口
def get_client_holding_cumulative_return(request_id, user_id, client_id, index_code, start_date, end_date, dividend_reinvest):
    """    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    """
    logger.info(f'start get_client_holding_cumulative_return')
    logger.info(f'request_id: {request_id}')
    result = {}  # 异步处理必须返回字典类型

    try:
        df_transactions = get_client_transaction(user_id, client_id, dividend_reinvest)
        logger.info(f'df_transactions: {len(df_transactions)}')
        if df_transactions.empty:
            result['code'] = 1
            result['error_message'] = f'TaskId {request_id}: df_transactions is empty'
            return result

        df_transactions['user_id'] = user_id
        df_transactions['client_id'] = client_id

        s_innercode = df_transactions['innercode'].drop_duplicates()
        logger.info(f's_innercode: {len(s_innercode)}')
        establish_date = df_transactions['tradingDay'].min()
        logger.info(f'establish_date: {establish_date}')

        engine = DbUtil.get_engine('jywinnet')
        today = str(datetime.date.today())

        # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
        df_trans = get_fund_trans(engine, today, s_innercode)
        logger.info(f'df_trans: {len(df_trans)}')

        code_lst = get_code_lst(df_trans)
        code_mapping = trans_mapping_for_funds(code_lst, s_innercode)  # 转型前后映射关系
        logger.info(f'code_mapping: {len(code_mapping)}')
        fund_innercodes = set(s_innercode)
        fund_innercodes.update(code_mapping.keys())  # 组合所有基金代码（增加转型前的代码）
        logger.info(f'fund_innercodes: {len(fund_innercodes)}')

        # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
        df_split = get_split_for_client(engine, establish_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        logger.info(f'df_split: {len(df_split)}')

        # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
        df_nv = get_all_nv(engine, today, code_mapping, fund_innercodes)  # 获取基金净值数据

        # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
        df_dividend = get_dividend_for_client(engine, establish_date, today, code_mapping, fund_innercodes)
        logger.info(f'df_dividend: {len(df_dividend)}')

        # 基金类型: InnerCode, FundType
        df_fund_type = get_fund_type(engine, fund_innercodes)
        logger.info(f'df_fund_type: {len(df_fund_type)}')

        cum_income, _ = total_profit(df_transactions, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        logger.info(f'cum_income: {len(cum_income)}')
        last_tradingday = get_trading_day_last(engine, start_date)  # start_date 前一个交易日
        logger.info(f'last_tradingday: {last_tradingday}')

        df_result = cal_client_cumulative_return(index_code, last_tradingday, end_date, cum_income)
        logger.info(f'df_result: {len(df_result)}')
        result['data'] = df_result
        result['code'] = 0
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        # df_result = pd.DataFrame()
        result['code'] = 1
        result['error_message'] = f'TaskId {request_id}: Exception {e}'

    logger.info(f'get_client_holding_cumulative_return finish')
    return result


def cal_client_cumulative_return(index_code, start_date, end_date, cum_income):
    """    通过客户所有历史每日盈亏、收益率数据，计算在所选时段的累计收益率、动态回撤、累计盈亏、以及收益风险指标。
    """
    if len(cum_income) >= 2:
        client_daily_return = cum_income[['EndDate', 'sum_last_return']]
        client_daily_return = client_daily_return.rename(columns={'EndDate': 'tradingDay',
                                                                  'sum_last_return': 'client_return'})
        index_price = get_index_price_from_daily_quote(index_code, start_date, end_date)
        logger.info(f'index_price: {len(index_price)}')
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

        # 以下模块计算客户、指数的收益风险指标
        ind = client_return.copy()
        ind = ind.rename(columns={'tradingDay': 'EndDate'})
        return_and_risk_indicators = calculate_indicators_by_portfolio_return(ind)
        logger.info(f'return_and_risk_indicators: {len(return_and_risk_indicators)}')

        client_return_start = pd.DataFrame(data=0, columns=['index_return', 'client_return'], index=[start_date])
        client_return_start.index.name = 'tradingDay'
        client_return_start = client_return_start.reset_index()
        client_return = client_return_start.append(client_return)
        logger.info(f'client_return: {len(client_return)}')

        # 以下模块计算客户、指数的动态回撤
        underwater = calculate_client_dynamic_drawdown(client_return)
        logger.info(f'underwater: {len(underwater)}')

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
        logger.info(f'cum_profit: {len(cum_profit)}')

        result = {'client_return': client_return,
                  'client_drawdown': underwater,
                  'client_cum_profit': cum_profit,
                  'return_and_risk_indicators': return_and_risk_indicators}
    else:
        result = pd.DataFrame()

    return result


def get_index_price_from_daily_quote(index_code, start_date, end_date):
    if index_code.startswith('CI9'):  # 自定义指数ID的格式类似： CI900000001
        sql = f'''
            SELECT end_date as EndDate, nv as close
            FROM jywinnet.{SHZQ_CustomIndex_NV}
            WHERE index_id = '{index_code}' AND end_date >= '{start_date}' AND end_date <= '{end_date}'
            order by end_date asc
        '''
    else:
        sql = f"""
            SELECT end_date as EndDate, close
            FROM index_daily_quote
            WHERE index_code = '{index_code}' AND end_date >= '{start_date}' AND end_date <= '{end_date}'
            order by end_date asc
        """
    index_price_period = pd.read_sql(sql, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def calculate_client_dynamic_drawdown(client_return):
    """    计算客户和基准的动态回撤走势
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


def calculate_indicators_by_portfolio_return(portfolio_daily_return):
    asset_names = list(portfolio_daily_return.columns[~np.isin(portfolio_daily_return.columns,
                                                               ['EndDate', 'index_return'])])

    portfolio_daily_return = portfolio_daily_return.set_index('EndDate')
    portfolio_daily_return = np.log(portfolio_daily_return + 1)
    portfolio_daily_return = portfolio_daily_return.reset_index()

    # 年化收益率
    start = portfolio_daily_return['EndDate'].iloc[0]
    end = portfolio_daily_return['EndDate'].iloc[-1]

    interest = float(get_risk_earnings('一年期定存', start, end)['risk'])

    tradingday = get_trading_days(start, end)
    tradingdays = tradingday['TradingDate'].tolist()
    day_num = (end - start).days + 1

    asset_interval_returns = []
    asset_annualized_returns = []
    asset_ex_interval_returns = []
    asset_alphas, asset_betas = [], []
    asset_sharpe_ratios = []
    asset_information_ratios = []
    asset_sortino_ratios = []
    asset_treynor_ratios = []
    asset_jensens_alphas = []
    asset_m2s = []
    asset_winning_rates = []
    asset_maximum_drawdown_months_numbers = []
    asset_maximum_drawdown_recovery_dates = []
    asset_maximum_drawdown_recovery_months_numbers = []
    asset_annualized_volatilitys = []
    asset_volatilitys = []
    asset_downside_volatilitys = []
    asset_tracking_errors = []
    asset_historical_vars = []
    asset_cvars = []
    benchmark_correlations = []
    asset_maximum_drawdowns = []

    asset_calmars =[]

    asset_capture_rate_upsides = []

    asset_capture_rate_downsides = []

    portfolio_return_for_risk = portfolio_daily_return[portfolio_daily_return['EndDate'].isin(tradingdays)]

    for asset_name in asset_names + ['index_return']:
        asset_interval_return = (np.exp(portfolio_daily_return[asset_name].cumsum()) - 1).iloc[-1]
        asset_interval_returns.append(asset_interval_return)
        index_interval_return = (np.exp(portfolio_daily_return['index_return'].cumsum()) - 1).iloc[-1]
        asset_annual_return = (1 + asset_interval_return) ** (1 / (day_num / 365)) - 1
        asset_annualized_returns.append(asset_annual_return)
        index_annual_return = (1 + index_interval_return) ** (1 / (day_num / 365)) - 1
        asset_annualized_volatility = calculate_annualized_volatility(portfolio_return_for_risk[asset_name], 'daily')
        index_annualized_volatility = calculate_annualized_volatility(portfolio_return_for_risk['index_return'], 'daily')
        asset_downside_volatility = calculate_downside_volatility(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_tracking_error = calculate_tracking_error(portfolio_return_for_risk[asset_name],
                                                        portfolio_return_for_risk['index_return'], 'daily')
        # 超额收益
        if asset_name != 'index_return':
            asset_ex_interval_returns.append(asset_interval_return-index_interval_return)
        else:
            asset_ex_interval_returns.append(np.nan)

        # alpha, beta
        asset_alpha, asset_beta = calculate_alpha_and_beta(portfolio_return_for_risk[asset_name],
                                                           portfolio_return_for_risk['index_return'], 'daily')
        asset_alphas.append(asset_alpha)
        asset_betas.append(asset_beta)
        # 夏普比率
        asset_sharpe_ratio = calculate_shape(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_sharpe_ratios.append(asset_sharpe_ratio)
        # 信息比率
        asset_information_ratio = (asset_annual_return - index_annual_return)/asset_tracking_error
        asset_information_ratios.append(asset_information_ratio)
        # 索提诺比率
        asset_sortino_ratio = calculate_sortino_ratio(portfolio_return_for_risk[asset_name], 'daily', interest)
        asset_sortino_ratios.append(asset_sortino_ratio)
        # 特雷诺比率
        if asset_name == 'index_return' and day_num != 0:
            asset_treynor_ratio = index_annual_return - interest
        elif asset_name == 'index_return' and day_num == 0:
            asset_treynor_ratio = np.nan
        else:
            asset_treynor_ratio = (asset_annual_return - interest)/asset_beta
        asset_treynor_ratios.append(asset_treynor_ratio)
        # 詹森指数
        asset_jensens_alpha = calculate_jensens_alpha(portfolio_return_for_risk[asset_name],
                                                      portfolio_return_for_risk['index_return'], 'daily')
        asset_jensens_alphas.append(asset_jensens_alpha)
        # m2
        if asset_name == 'index_return' and day_num != 0:
            asset_m2 = index_annual_return
        elif asset_name == 'index_return' and day_num == 0:
            asset_m2 = np.nan
        else:
            asset_m2 = interest + (asset_annual_return - interest) * index_annualized_volatility/asset_annualized_volatility
        asset_m2s.append(asset_m2)
        # 胜率
        if asset_name != 'index_return':
            asset_winning_rate = calculate_winning_rate(portfolio_return_for_risk[asset_name],
                                                    portfolio_return_for_risk['index_return'])
            asset_winning_rates.append(asset_winning_rate)
        else:
            asset_winning_rates.append(np.nan)
        # a股相关性
        benchmark_correlation = get_benchmark_correlation(portfolio_return_for_risk[asset_name],
                                                          portfolio_return_for_risk['index_return'])
        benchmark_correlations.append(benchmark_correlation)

        asset_maximum_drawdown_months_number = calculate_maximum_drawdown_month_number(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_months_numbers.append(asset_maximum_drawdown_months_number)

        asset_maximum_drawdown_recovery_date = calculate_maximum_drawdown_recovery_date(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_dates.append(asset_maximum_drawdown_recovery_date)

        asset_maximum_drawdown_recovery_months_number = calculate_maximum_drawdown_recovery_months_number(
            portfolio_daily_return[['EndDate', asset_name]])
        asset_maximum_drawdown_recovery_months_numbers.append(asset_maximum_drawdown_recovery_months_number)
        asset_annualized_volatilitys.append(asset_annualized_volatility)
        asset_volatilitys.append(asset_annualized_volatility / np.sqrt(250))
        asset_downside_volatilitys.append(asset_downside_volatility / np.sqrt(250))

        if asset_name != 'index_return':
            asset_tracking_errors.append(asset_tracking_error)
        else:
            asset_tracking_errors.append(np.nan)

        asset_historical_var = calculate_historical_var(portfolio_return_for_risk[asset_name], cutoff=0.05)
        asset_historical_vars.append(asset_historical_var)

        asset_cvar = calculate_conditional_var(portfolio_return_for_risk[asset_name], cutoff=0.05)
        asset_cvars.append(asset_cvar)

        asset_maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_daily_return[asset_name]]))
        asset_maximum_drawdowns.append(asset_maximum_drawdown)

        asset_calmar = asset_interval_return/abs(asset_maximum_drawdown)
        asset_calmars.append(asset_calmar)

        if asset_name != 'index_return':
            asset_capture_rate_upside = get_capture_rate(portfolio_return_for_risk, upside=True)
            asset_capture_rate_upsides.append(asset_capture_rate_upside)
            asset_capture_rate_downside = get_capture_rate(portfolio_return_for_risk, upside=False)
            asset_capture_rate_downsides.append(asset_capture_rate_downside)
        else:
            asset_capture_rate_upsides.append(np.nan)
            asset_capture_rate_downsides.append(np.nan)
    return_and_risk_indicators = pd.DataFrame(
        {'interval_return': asset_interval_returns,
         'annualized_return': asset_annualized_returns,
         'ex_interval_return': asset_ex_interval_returns,
         'alpha': asset_alphas,
         'sharpe_ratio': asset_sharpe_ratios,
         'information_ratio': asset_information_ratios,
         'sortino_ratio': asset_sortino_ratios,
         'treynor_ratio': asset_treynor_ratios,
         'jensens_alpha': asset_jensens_alphas,
         'm2': asset_m2s,
         'winning_rate': asset_winning_rates,
         'maximum_drawdown': asset_maximum_drawdowns,
         'maximum_drawdown_months_number': asset_maximum_drawdown_months_numbers,
         'maximum_drawdown_recovery_date': asset_maximum_drawdown_recovery_dates,
         'maximum_drawdown_recovery_months_number': asset_maximum_drawdown_recovery_months_numbers,
         'annualized_volatility': asset_annualized_volatilitys,
         'volatility': asset_volatilitys,
         'beta': asset_betas,
         'downside_volatility': asset_downside_volatilitys,
         'calmar':asset_calmars,
         'tracking_error': asset_tracking_errors,
         'historical_var': asset_historical_vars,
         'historical_cvar': asset_cvars,
         'benchmark_correlation': benchmark_correlations,
         'capture_rate_upside': asset_capture_rate_upsides,
         'capture_rate_downside': asset_capture_rate_downsides})
    return_and_risk_indicators['maximum_drawdown_recovery_date'] = \
        return_and_risk_indicators['maximum_drawdown_recovery_date'].fillna(pd.to_datetime('1900-01-01'))
    return return_and_risk_indicators


def get_capture_rate(portfolio_daily_return, upside=None):

    if upside:
        df = portfolio_daily_return[portfolio_daily_return['index_return'] > 0]
    else:
        df = portfolio_daily_return[portfolio_daily_return['index_return'] < 0]
    try:
        capture_rate = (np.exp(df['client_return']) - 1).mean()/(np.exp(df['index_return']) - 1).mean()
    except:
        capture_rate = None
    return  capture_rate


def calculate_conditional_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        var = np.quantile(asset_return, cutoff, interpolation='lower')
        conditional_var = asset_return[asset_return <= var].mean()
    else:
        conditional_var = np.nan
    return -conditional_var


def calculate_historical_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        hist_var = np.quantile(asset_return, cutoff, interpolation='lower')
    else:
        hist_var = np.nan
    return -hist_var


def calculate_maximum_drawdown_recovery_months_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = None
        if recovery_date is not None:
            month_diff = recovery_date.month - valley.month
            year_diff = recovery_date.year - valley.year
            period_diff = max(12 * year_diff + month_diff, 0)
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_date(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater[underwater.columns[-1]].idxmin()
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = np.nan
    else:
        recovery_date = np.nan
    return recovery_date


def calculate_maximum_drawdown_month_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        month_diff = valley.month - peak.month
        year_diff = valley.year - peak.year
        period_diff = max(12 * year_diff + month_diff, 0)
    else:
        period_diff = np.nan
    return period_diff


def get_benchmark_correlation(asset_return, index_return):
    if len(asset_return) > 0 and len(index_return) > 0:
        benchmark_correlation = asset_return.corr(index_return)
    else:
        benchmark_correlation = np.nan
    return benchmark_correlation


def calculate_winning_rate(asset_return, index_return):
    if not asset_return.empty:
        return_diff = asset_return - index_return
        winning_rate = len(return_diff[return_diff > 0]) / len(return_diff)
    else:
        winning_rate = np.nan
    return winning_rate


def calculate_jensens_alpha(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1:
            beta = model.params[1]
        else:
            beta = model.params[0]
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        jensens_alpha = asset_annualized_return \
                        - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha


def calculate_sortino_ratio(asset_return, freq , interest = 0.03):
    if freq == '周':
        interest = (1 + interest) ** (1 / 52) - 1
    elif freq == '月':
        interest = (1 + interest) ** (1 / 12) - 1
    else:
        interest = (1 + interest) ** (1 / 250) - 1

    if not asset_return.empty and len(asset_return) > 1:
        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sortino = ((annualized_mean-interest) / downside_volatility)
    else:
        sortino = np.nan
    return sortino


def calculate_shape(asset_return, freq, interest = 0.03):

    if freq == '周':
        interest = (1 + interest) ** (1 / 52) - 1
    elif freq == '月':
        interest = (1 + interest) ** (1 / 12) - 1
    else:
        interest = (1 + interest) ** (1 / 250) - 1

    if not asset_return.empty:
        annualized_vol = (np.exp(asset_return) - 1).std(ddof=1)
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sharpe = ((annualized_mean-interest) / annualized_vol)
    else:
        sharpe = np.nan
    return sharpe


def calculate_alpha_and_beta(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        y = asset_return - rf
        x = index_return - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()

        if len(model.params) > 1:
            alpha = model.params[0]
            alpha = np.exp(multiplier * alpha) - 1
            beta = model.params[1]
        else:
            alpha = 0
            beta = model.params[0]
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta


def get_risk_earnings(value_type, begin, end):
    if pd.to_datetime(begin) > pd.to_datetime(end):
        return {"risk": 'None'}
    if value_type == '一年期定存':
        query = """select growth_rate*250  growth_rate
                from index_daily_quote
                where index_code ='100000011' and end_date >= '{}' and end_date <= '{}'
                order by end_date desc limit 1
                            """.format(begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if datas.empty:
            return {"risk": 'None'}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    elif value_type in ['10年期国债利率', '1年期国债利率']:
        dcit_year = {'10年期国债利率': 10, '1年期国债利率': 1}
        YearsToMaturity = dcit_year[value_type]
        query = """select Yield  growth_rate
                from Bond_CBYieldCurveOpen
                where CurveCode = 10 and YieldTypeCode = 1 and YearsToMaturity={}
                and EndDate >= '{}' and EndDate <= '{}'
                order by EndDate desc limit 1
                            """.format(YearsToMaturity, begin, end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return {"risk": 'None'}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    elif value_type in ['上交所七天回购利率', '银行间七天回购利率']:
        dcit_7 = {'上交所七天回购利率': "GC007", '银行间七天回购利率': "FR007"}
        code = dcit_7[value_type]
        query = """select {code}*0.01  growth_rate
                    from Bond_BaseRateReference where {code} is not null
                    and EndDate >= '{begin}' and EndDate <= '{end}'
                     order by EndDate desc limit 1
                                """.format(code=code, begin=begin, end=end)
        datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if datas.empty:
            return {"risk": 'None'}
        risk_earning = datas['growth_rate'].loc[0]
        risk_earning = str(risk_earning)
    else:
        risk_earning = 'None'
    data = {"risk": risk_earning}
    return data


def calculate_downside_volatility(asset_return, freq, interest=0.03):
    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 250
    if not asset_return.empty:
        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        downside_volatility = downside_volatility * np.sqrt(multiplier)

    else:
        downside_volatility = np.nan
    return downside_volatility


def calculate_tracking_error(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        active_return = asset_return - index_return
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
    else:
        tracking_error = np.nan
    return tracking_error


# 20240523 同步修改智君的接口： get_client_indicators
# 20240731 改为异步接口
def get_client_indicators(request_id, user_id, client_id, index_code, start_date, end_date, dividend_reinvest,interest_code):
    """    计算客户在所选时段的累计收益率走势、动态回撤走势、累计盈亏、以及收益风险指标。
    """
    logger.info(f'start get_client_indicators')
    logger.info(f'request_id: {request_id}')
    result = {}  # 异步处理必须返回字典类型

    try:
        # df_transactions = get_client_transaction(user_id, client_id, dividend_reinvest)
        # logger.info(f'df_transactions: {len(df_transactions)}')
        # if df_transactions.empty:
        #     result['code'] = 1
        #     result['error_message'] = f'TaskId {request_id}: df_transactions is empty'
        #     return result
        #
        # df_transactions['user_id'] = user_id
        # df_transactions['client_id'] = client_id
        #
        # s_innercode = df_transactions['innercode'].drop_duplicates()
        # logger.info(f's_innercode: {len(s_innercode)}')
        # establish_date = df_transactions['tradingDay'].min()
        # logger.info(f'establish_date: {establish_date}')
        #
        engine = DbUtil.get_engine('jywinnet')
        # today = str(datetime.date.today())
        #
        # # 获取基金基本信息: InnerCode, EstablishmentDate, TransCode, SecuCode
        # df_trans = get_fund_trans(engine, today)
        # logger.info(f'df_trans: {len(df_trans)}')
        #
        # code_lst = get_code_lst(df_trans)
        # code_mapping = trans_mapping_for_funds(code_lst, s_innercode)  # 转型前后映射关系
        # logger.info(f'code_mapping: {len(code_mapping)}')
        # fund_innercodes = set(s_innercode)
        # fund_innercodes.update(code_mapping.keys())  # 组合所有基金代码（增加转型前的代码）
        # logger.info(f'fund_innercodes: {len(fund_innercodes)}')
        #
        # # 拆分数据： InnerCode, ActualSplitDay, AFSplitRatio
        # df_split = get_split_for_client(engine, establish_date, today, code_mapping, fund_innercodes)  # 获取组合拆分数据
        # logger.info(f'df_split: {len(df_split)}')
        #
        # # 单位净值数据： InnerCode(index), EndDate(index), UnitNV, DailyProfit, NVDailyGrowthRate
        # df_nv = get_all_nv(engine, today, code_mapping, fund_innercodes)  # 获取基金净值数据
        #
        # # 获取分红数据：InnerCode, ExRightDate, ActualRatioAfterTax
        # df_dividend = get_dividend_for_client(engine, establish_date, today, code_mapping, fund_innercodes)
        # logger.info(f'df_dividend: {len(df_dividend)}')
        #
        # # 基金类型: InnerCode, FundType
        # df_fund_type = get_fund_type(engine, fund_innercodes)
        # logger.info(f'df_fund_type: {len(df_fund_type)}')
        #
        # cum_income, _ = total_profit(df_transactions, code_mapping, df_dividend, df_split, df_nv, df_fund_type)
        # last_tradingday = get_trading_day_last(engine, start_date)  # start_date 前一个交易日

        # 20260227 组合日收益改为取表
        sql = f"""
                select end_date, daily_return
                from zhijunfund.client_nv
                where user_id = {user_id} and client_id = {client_id} and dividend_reinvest = {dividend_reinvest}
                order by end_date 
        """
        client_nv = pd.read_sql(sql, engine)
        cum_income = client_nv.rename(columns={'end_date': 'EndDate', 'daily_return': 'sum_last_return'})

        #df_result = cal_client_indicators_by_period(index_code, last_tradingday, end_date, cum_income)
        #修改为新算法
        df_result = get_client_indicators_custom('request_id', 'type', str(user_id)+'_'+str(client_id), index_code, start_date, end_date,
                                     index_type="自定义组合", other_code_list=None, cum_income=cum_income,interest_code=interest_code)
        logger.info(f'df_result: {len(df_result)}')
        result['data'] = df_result
        result['code'] = 0
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        # df_result = pd.DataFrame()
        result['code'] = 1
        result['error_message'] = f'TaskId {request_id}: Exception {e}'

    logger.info(f'get_client_indicators finish')

    return result


def cal_client_indicators_by_period(index_code, start_date, end_date, cum_income):
    """    通过客户所有历史每日盈亏、收益率数据，计算在所选时段的累计收益率、动态回撤、累计盈亏、以及收益风险指标。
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

        # 以下模块计算客户、指数的收益风险指标
        ind = client_return.copy()
        ind = ind.rename(columns={'tradingDay': 'EndDate'})
        return_and_risk_indicators = calculate_indicators_by_portfolio_return(ind)
    else:
        return_and_risk_indicators = pd.DataFrame()

    return return_and_risk_indicators


# --------------------------- test --------------------------------------------------------------------
def shzq_portfolio_calculate_test():
    user_id = 1
    client_id = 1881
    if_main = 1
    start_date = '2018-07-02'
    num = 100000

    index_codes = ['219b0dc38aed4678a7e50fb315c78a3a', '34ad7297621148a6a31cef66b1203306', '10d6af82274442bd9eedb28f2d00d025', 'd41a88d2ad084557bb84b9900e956ad7', 'b190da0a15364ed5b0da083ffc7ceca2', 'e2a7522454c84651a3f1841ae64afc6e', '583ce7275d964dc9905c7340d9560c3c']
    # index_codes = ["cd05d72893274ed3a21dcedbb518877e"]
    shzq_portfolio_calculate(user_id, client_id, if_main, start_date, num, index_codes)


def shzq_portfolio_update_test():
    user_id = 1
    client_id = 1933
    start_date = '2024-12-25'
    fund_secucodes = ['001208']
    shzq_portfolio_update(user_id, client_id, start_date, fund_secucodes)
    # shzq_portfolio_update(user_id, client_id, start_date)


if __name__ == '__main__':
    # shzq_portfolio_calculate_test()
    # shzq_portfolio_update_test()
    update_all_holding_indicators()
    # portfolio_cum_return(618, '2023-01-04', '2024-05-09')
    # shzq_adjust_excess_return()
    # shzq_adjust_effect()
    # update_allocation(1, 2057, 1)

    # res = get_client_holding_cumulative_return('', 415, 1831, "000001", "2019-07-06", "2024-07-31", 1)
    # res = get_client_holding_cumulative_return('', 1, 2005, "000300", "2025-07-04", "2025-08-25", 1)
    # logger.info(f'res: {res["client_return"]}')
    # res = get_client_indicators('', 1, 2065, "000300", "2016-01-07", "2026-03-03", 1, 'deposit_1Y')
    # logger.info(f'res: {res}')
    # df = calculate_benchmark_return(1, '000300', "2016-01-07", "2026-03-03")
    # print(df)
    # res = get_client_indicators(979, 1,1925 ,"CI900000786", "2020-11-03", "2024-11-25", "1")
    # logger.info(f'res: {res}')
    # get_client_indicators('request_id', 1, 1978, 'CI900000951', '2022-06-21', '2025-06-20', 1, 'deposit_1Y')

    # update_allocation(1503, 2085, 1)
