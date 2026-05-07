# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金精选池-计算各类型历史收益率，并入库
@author: Administrator
"""

from __future__ import division
import pandas as pd
import numpy as np
import datetime
from app.model.good_funds_index_deployment import cal_index_cumchg
from app.repository.mf_return import get_funds_returns
from app.repository.QT_Trading_DayNew import Trade_Day
from app.repository.good_fund_pools import get_all_good_fund_pool
from app.utils import *
from app.common.log import logger


def cal_portfolio_rev(InnerCode_df, s_day, e_day, ft):
    # nv_ret = list()
    SecuCode_list = InnerCode_df.SecuCode.tolist()
    nv = get_funds_returns(SecuCode_list, s_day, e_day)
    nv.dropna(inplace=True)
    nv_df = nv.rename(columns={'TradingDay': 'EndDate', 'log_return': 'complex_log_return'})

    # for f in SecuCode_list:
    #     print(f)
    #     nv = get_fund_return_without_start(f, s_day, e_day)
    #     # nv.sort_values(by='TradingDay', inplace=True)
    #     # nv['chg'] = nv['UnitNVRestored'].diff() / nv['UnitNVRestored'].shift(1)
    #     nv.dropna(inplace=True)
    #     nv_ret.append(nv[['SecuCode', 'EndDate', 'complex_log_return']])
    # nv_df = pd.concat(nv_ret)
    if nv_df.empty:
        return pd.DataFrame()
    nv_df['daily_return'] = np.exp(nv_df['complex_log_return']) - 1
    nv_df_pivot = pd.pivot_table(nv_df, index='EndDate', columns='SecuCode', values='daily_return')
    nv_df_pivot_portfolio = nv_df_pivot.mean(axis=1)
    nv_df_pivot_portfolio = nv_df_pivot_portfolio.reset_index()
    nv_df_pivot_portfolio.columns = ['EndDate', 'portfolio_chg']
    nv_df_pivot_portfolio['type'] = ft
    return nv_df_pivot_portfolio


def find_last_tradeday(td, day):
    tmp = td[td['TradingDate'] <= day]
    d_lst = tmp.TradingDate.tolist()
    if len(d_lst) == 0:
        d_lst_time = '2010-10-08'
        return d_lst_time
    return d_lst[-1]


def save_data():
    # 提取全部基金池
    funds = get_all_good_fund_pool()
    funds.Pub_day = funds.Pub_day.apply(lambda s: str(s)[:10])
    # 起止时间
    sday = '2010-10-01'
    eday = str(datetime.datetime.today())[:10]
    td = Trade_Day(sday)
    td.TradingDate = td.TradingDate.apply(lambda s: str(s)[:10])
    td = td.sort_values(by='TradingDate')
    td = td.query("IfTradingDay==1")

    # 各种基金类型，各种指数代码，历史的基金池的日期
    fund_type_lst = ['普通股票基金', '港股通股票基金', '偏股混合基金', '灵活配置混合基金', '偏债混合基金',
                     '港股通混合基金', '长期纯债基金', '中短期纯债基金', '短期纯债基金', '普通债券基金', '可转债基金', '主动投资股票基金',
                     '主动投资混合基金', '主动投资债券基金', '纯债基金', '综合']
    index_type_lst = ['CN6070', 'CN6071', 'CN6072', '932055', '930893', '930897', '930898', '930609', 'H00985',
                      'CBA00101', 'CBA00121', 'CBA00111']
    # 计算每天各类型日收益率
    ret = list()
    for f in fund_type_lst:
        logger.info(f)
        if f not in ['综合', '主动投资股票基金', '主动投资混合基金', '主动投资债券基金', '纯债基金']:
            pubday_lst = funds[funds['fund_type'] == f].Pub_day.sort_values().drop_duplicates().tolist()
        elif f == '主动投资股票基金':
            pubday_lst = funds[funds['fund_type'].isin(['普通股票基金', '港股通股票基金'])].Pub_day.sort_values()\
                .drop_duplicates().tolist()
        elif f == '主动投资混合基金':
            pubday_lst = funds[
                funds['fund_type'].isin(['偏股混合基金', '灵活配置混合基金', '偏债混合基金',
                     '港股通混合基金'])].Pub_day.sort_values().drop_duplicates().tolist()
        elif f == '主动投资债券基金':
            pubday_lst = funds[
                funds['fund_type'].isin(['长期纯债基金', '中短期纯债基金', '短期纯债基金',
                                         '普通债券基金', '可转债基金'])].Pub_day.sort_values().drop_duplicates().tolist()
        elif f == '纯债基金':
            pubday_lst = funds[
                funds['fund_type'].isin(['长期纯债基金', '中短期纯债基金', '短期纯债基金'])].Pub_day.sort_values().drop_duplicates().tolist()
        else:
            pubday_lst = funds.Pub_day.sort_values().drop_duplicates().tolist()
        pubday_lst = [date for date in pubday_lst if date < eday]
        for d in range(len(pubday_lst)):
            logger.info(d)
            logger.info(["fund_type:" + str(f) + '/' + 'pub_date:' + str(pubday_lst[d])])
            if f not in ['综合', '主动投资股票基金', '主动投资混合基金', '主动投资债券基金', '纯债基金']:
                code_df = funds[(funds['Pub_day'] == pubday_lst[d]) & (funds['fund_type'] == f)]
            elif f == '主动投资股票基金':
                code_df = funds[(funds['Pub_day'] == pubday_lst[d])
                                & (funds['fund_type'].isin(['普通股票基金', '港股通股票基金']))]
            elif f == '主动投资混合基金':
                code_df = funds[(funds['Pub_day'] == pubday_lst[d])
                        & (funds['fund_type'].isin(['偏股混合基金', '灵活配置混合基金', '偏债混合基金', '港股通混合基金']))]
            elif f == '主动投资债券基金':
                code_df = funds[(funds['Pub_day'] == pubday_lst[d])
                                & (funds['fund_type'].isin(['长期纯债基金', '中短期纯债基金', '短期纯债基金',
                                                            '普通债券基金', '可转债基金']))]
            elif f == '纯债基金':
                code_df = funds[(funds['Pub_day'] == pubday_lst[d])
                                & (funds['fund_type'].isin(['长期纯债基金', '中短期纯债基金', '短期纯债基金']))]
            else:
                code_df = funds[(funds['Pub_day'] == pubday_lst[d])]
            if d == 0:
                s_day = sday
                e_day = pubday_lst[1]
                tmp = cal_portfolio_rev(code_df, s_day, e_day, f)
                if len(tmp) > 0:
                    ret.append(tmp)
            elif d == (len(pubday_lst) - 1):
                s_day = find_last_tradeday(td, pubday_lst[d])
                e_day = eday
                tmp = cal_portfolio_rev(code_df, s_day, e_day, f)
                if len(tmp) > 0:
                    ret.append(tmp)
            else:
                s_day = find_last_tradeday(td, pubday_lst[d])
                e_day = pubday_lst[(d + 1)]
                tmp = cal_portfolio_rev(code_df, s_day, e_day, f)
                if len(tmp) > 0:
                    ret.append(tmp)
    df_1 = pd.concat(ret)
    df_1 = df_1.rename(columns={'portfolio_chg': 'chg', 'EndDate': 'TradingDay'})

    #  计算指数的日收益率
    ret_index = list()
    for it in index_type_lst:
        fund_index = cal_index_cumchg(it)
        fund_index = fund_index.query("(TradingDay >'%s') & (TradingDay <='%s')" % (sday, eday))
        fund_index['type'] = it
        if len(fund_index) > 0:
            ret_index.append(fund_index)
    df_2 = pd.concat(ret_index)
    df_2 = df_2.rename(columns={'index_chg': 'chg'})

    # 基金组合与指数收益率拼接在一起
    df = pd.concat([df_1, df_2])
    # delete_data('good_fund_pools_rev', 'zhijunfund')
    DbHandleUtil.save('good_fund_pools_rev', df, 'zhijunfund', ext_sql="""delete from good_fund_pools_rev""")
    return {'if_success': 'Success'}


if __name__ == '__main__':
    save_data()
    print("V")
