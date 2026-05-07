#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230420
@author: lsy
"""

import pandas as pd
import json
import traceback
from app.utils.RedisUtil import RedisUtil
from app.utils import DbUtil
from app.common.log import logger
from .shzq_themefund_utils import process_fm
from .shzq_themefund_statistic import theme_size_cnt_st

# 20240909 该接口theme_update是由java定时任务 syncThemeFundRunScheduleTask每日早上调用的
# 主题基金评价-主题基金更新接口 [规模、基金经理、最新日期对应的指标（评级、收益率、回撤）]
# 20230817 更新ES改为更新mysql
'''更新字段包括:
    评级    ThreeYearRankLatest  FiveYearRankLatest
    收益率  OneYearIntervalReturnLatest ThreeYearIntervalReturnLatest FiveYearIntervalReturnLatest
    回撤    OneYearMaxDrawdownLatest ThreeYearMaxDrawdownLatest FiveYearMaxDrawdownLatest
    规模    Size
    基金经理 Manager  ManagerInfo
'''


def update_db(theme_id, rating_end_date, perform_end_date, df_rating_3, df_rating_5, df_return, df_drawdown,
              df_size_manager):

    engine_jywinnet = DbUtil.get_engine('jywinnet')
    tn_fundresult = 'SHZQ_ThemeFund_FundResult'

    # 查询主题对应的基金
    sql = f'''select distinct SecuCode from {tn_fundresult} where ThemeId='{theme_id}'
    '''
    df_sc = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'theme_fund_cnt: {len(df_sc)}')
    if df_sc.empty:
        logger.info(f'[skip_update_db] fund not found: {theme_id}')
        return

    logger.info(f'start update_mysql ...')
    rating_date = str(rating_end_date)[:10]
    perform_date = str(perform_end_date)[:10]

    df_rating_3 = df_rating_3.where(df_rating_3.notnull(), None)
    df_rating_5 = df_rating_5.where(df_rating_5.notnull(), None)
    df_return = df_return.where(df_return.notnull(), None)
    df_drawdown = df_drawdown.where(df_drawdown.notnull(), None)

    df_rating_3_dict = df_rating_3.to_dict(orient='list')
    dd_rating_3 = dict(zip(df_rating_3_dict['SecuCode'], df_rating_3_dict['ThreeYearRankLatest']))

    df_rating_5_dict = df_rating_5.to_dict(orient='list')
    dd_rating_5 = dict(zip(df_rating_5_dict['SecuCode'], df_rating_5_dict['FiveYearRankLatest']))

    df_return_dict = df_return.to_dict(orient='list')
    dd_return_1 = dict(zip(df_return_dict['SecuCode'], df_return_dict['OneYearIntervalReturnLatest']))
    dd_return_3 = dict(zip(df_return_dict['SecuCode'], df_return_dict['ThreeYearIntervalReturnLatest']))
    dd_return_5 = dict(zip(df_return_dict['SecuCode'], df_return_dict['FiveYearIntervalReturnLatest']))

    df_drawdown_dict = df_drawdown.to_dict(orient='list')
    dd_drawdown_1 = dict(zip(df_drawdown_dict['SecuCode'], df_drawdown_dict['OneYearMaxDrawdownLatest']))
    dd_drawdown_3 = dict(zip(df_drawdown_dict['SecuCode'], df_drawdown_dict['ThreeYearMaxDrawdownLatest']))
    dd_drawdown_5 = dict(zip(df_drawdown_dict['SecuCode'], df_drawdown_dict['FiveYearMaxDrawdownLatest']))

    size_manager = df_size_manager.to_dict(orient='list')
    # dd_size = dict(zip(size_manager['SecuCode'], size_manager['Size']))
    size_lst = [i if not pd.isna(i) else None for i in size_manager['Size']]
    dd_size = dict(zip(size_manager['SecuCode'], size_lst))

    dd_manager = dict(zip(size_manager['SecuCode'], size_manager['Manager']))
    dd_managercode = dict(zip(size_manager['SecuCode'], size_manager['ManagerInfo']))

    sql = f'''update {tn_fundresult} 
              set ThreeYearRankLatest=%s, FiveYearRankLatest=%s, 
                  OneYearIntervalReturnLatest=%s, ThreeYearIntervalReturnLatest=%s, FiveYearIntervalReturnLatest=%s, 
                  OneYearMaxDrawdownLatest=%s, ThreeYearMaxDrawdownLatest=%s, FiveYearMaxDrawdownLatest=%s, 
                  Size=%s, Manager=%s, ManagerInfo=%s, RankEndDateLatest=%s, PerformEndDateLatest=%s
              where ThemeId='{theme_id}' and SecuCode=%s
    '''

    param_lst = []
    for secu_code in df_sc['SecuCode'].tolist():
        rank3 = dd_rating_3.get(secu_code)
        rank5 = dd_rating_5.get(secu_code)
        r1 = dd_return_1.get(secu_code)
        r3 = dd_return_3.get(secu_code)
        r5 = dd_return_5.get(secu_code)
        d1 = dd_drawdown_1.get(secu_code)
        d3 = dd_drawdown_3.get(secu_code)
        d5 = dd_drawdown_5.get(secu_code)
        s = dd_size.get(secu_code)
        m = dd_manager.get(secu_code)
        mi = dd_managercode.get(secu_code)

        param_lst.append([rank3, rank5, r1, r3, r5, d1, d3, d5, s, m, mi, rating_date, perform_date, secu_code])

    logger.info(f'param_lst: {len(param_lst)}')
    with engine_jywinnet.connect() as conn:
        conn.execute(sql, param_lst)

    logger.info(f'update_done: {tn_fundresult}')


# 20221206：后端使用redis list 作为消息队列, 获取任务的状态
def write_redis(task_id, code, msg):
    # 0:成功 1:失败
    redis_msg = {'taskId': task_id, 'code': code, 'msg': msg, 'type': 'theme_update'}

    RedisUtil.lpush("shzq:themefund:taskid", [json.dumps(redis_msg)], 36000)


# 接口服务-更新 -------------------------------------------------------------------
def theme_update(request_id):
    result = {}  # 异步处理必须返回字典类型
    try:
        # 数据库连接
        engine_jywinnet = DbUtil.get_engine('jywinnet')
        engine_zhijunfund = DbUtil.get_engine('zhijunfund')

        tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表

        # 查询主题基本信息
        query = f'''select UserId, ThemeId, StockRangeType, FundRangeType, 
                    FilterFundTypeList, FundStartDateRangeType, FundStartDateMonthNum, FundStartDateMonthNumMax,
                    FundSourceReportType, IfLatestEndReport, EndReportYear, EndReportType, 
                    PlateId, IfStandardTheme, CoverRatio
                    from {tn_basic_info} 
                    where TaskId='{request_id}' and IfEffected=1 
        '''
        df_theme_info = pd.read_sql(query, engine_jywinnet)
        logger.info(f'df_theme_info: {len(df_theme_info)}')

        theme_id = df_theme_info.loc[0, 'ThemeId']
        logger.info(f'theme_id: {theme_id}')

        # 更新 主题基金规模和数量统计（近1年）
        theme_size_cnt_st(2, df_theme_info)  # 2: 近一年
        logger.info(f'update size_cnt done')

        # 更新字段
        update_db_field(theme_id, engine_jywinnet, engine_zhijunfund)
        logger.info(f'update db_field done')

        # 状态信息入库 Redis --------------------------------------------------
        write_redis(request_id, 0, '成功')
        logger.info(f'process done')

    except Exception as e:
        write_redis(request_id, 1, f'Exception: {e}')
        result['error_message'] = f'TaskId {request_id}: Exception {e}'
        error_msg = traceback.format_exc()
        logger.error(error_msg)

    return result


# 20230424 通过查表的方式，获取最新报告期日期
def get_end_latest(engine_jywinnet):
    table_name = 'SHZQ_ThemeFund_ReportDate'
    sql = f'''select ReportType, max(ReportDate) as ReportDate 
              from {table_name}
              group by ReportType
    '''
    df_end_latest = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'df_end_latest: {len(df_end_latest)}')

    end_latest = df_end_latest[df_end_latest['ReportType'] == 1]['ReportDate'].iloc[0]  # 1: 季报
    return end_latest


# 更新ES字段
def update_db_field(theme_id, engine_jywinnet, engine_zhijunfund):

    tn_mfe_pubfundratingrank = 'MFE_PubFundRatingRank'  # jywinnet

    # zhijunfund
    tn_interval_return = 'mf_interval_return'
    tn_drawdown = 'mf_maximum_drawdown'
    tn_fund_info = 'fund_information'
    tn_manager_funds = 'manager_funds'

    # 3年评级、5年评级  ThreeYearRankLatest, FiveYearRankLatest ------------------------
    # # 首先，查询最新评级日期
    rating_end_date = get_end_latest(engine_jywinnet)
    logger.info(f'rating_end_date: {rating_end_date}')

    query = '''
        select InnerCode, Rank_CompositeRating 
        From %s
        where StatisticInterval=%s and IfEffected=1 and EndDate='%s' 
    '''
    # StatisticInterval  1-一年，2-两年，3-三年，4-五年，5-七年，6-十年
    query_3 = query % (tn_mfe_pubfundratingrank, 3, rating_end_date)
    df_rating_3 = pd.read_sql(query_3, engine_jywinnet)
    query_5 = query % (tn_mfe_pubfundratingrank, 4, rating_end_date)
    df_rating_5 = pd.read_sql(query_5, engine_jywinnet)
    logger.info(f'df_rating_3: {len(df_rating_3)}')
    logger.info(f'df_rating_5: {len(df_rating_5)}')

    df_rating_3.rename(columns={'Rank_CompositeRating': 'ThreeYearRankLatest'}, inplace=True)
    df_rating_5.rename(columns={'Rank_CompositeRating': 'FiveYearRankLatest'}, inplace=True)

    # 获取对应的 SecuCode  20230420 删除条件：where ListedState=1
    query = f'''select distinct InnerCode, SecuCode from {tn_fund_info}                 
            '''
    df_secucode = pd.read_sql(query, engine_zhijunfund)
    logger.info(f'df_secucode: {len(df_secucode)}')

    df_rating_3 = df_rating_3.join(df_secucode.set_index('InnerCode'), on='InnerCode')
    df_rating_5 = df_rating_5.join(df_secucode.set_index('InnerCode'), on='InnerCode')

    # 最新-近1年收益率、最新-近3年收益率、最新-近5年收益率 -----------------------------------
    # OneYearIntervalReturnLatest  FiveYearIntervalReturnLatest
    # 首先，查询最新日期
    query = f'''select max(end_date) as end_date from {tn_interval_return}'''
    df_tmp = pd.read_sql(query, engine_zhijunfund)
    perform_end_date = df_tmp.loc[0, 'end_date']
    logger.info(f'perform_end_date: {perform_end_date}')

    query = f'''
            select SecuCode, interval_return_12, interval_return_36, interval_return_60 
            From {tn_interval_return}
            where end_date='{perform_end_date}'
    '''
    df_return = pd.read_sql(query, engine_zhijunfund)
    logger.info(f'df_return: {len(df_return)}')

    df_return.rename(columns={'interval_return_12': 'OneYearIntervalReturnLatest',
                              'interval_return_36': 'ThreeYearIntervalReturnLatest',
                              'interval_return_60': 'FiveYearIntervalReturnLatest'}, inplace=True)

    # 最新-近1年最大回撤、最新-近3年最大回撤、最新-近5年最大回撤 --------------------------------------
    # OneYearMaxDrawdownLatest, ThreeYearMaxDrawdownLatest, FiveYearMaxDrawdownLatest
    query = f'''
            select SecuCode, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
            From {tn_drawdown}
            where end_date='{perform_end_date}'
    '''
    df_drawdown = pd.read_sql(query, engine_zhijunfund)
    logger.info(f'df_drawdown: {len(df_drawdown)}')
    df_drawdown.rename(columns={'maximum_drawdown_12': 'OneYearMaxDrawdownLatest',
                                'maximum_drawdown_36': 'ThreeYearMaxDrawdownLatest',
                                'maximum_drawdown_60': 'FiveYearMaxDrawdownLatest'}, inplace=True)

    # 规模 和 基金经理 ----------------------------------------------------------------------------
    query = f'''select distinct SecuCode, Size, Manager from {tn_fund_info} '''
    df_size_manager = pd.read_sql(query, engine_zhijunfund)
    logger.info(f'df_size_manager: {len(df_size_manager)}')

    # 处理基金经理的格式
    query = f'''select distinct manager_name, manager_code, fund_code from {tn_manager_funds} '''
    df_manager = pd.read_sql(query, engine_zhijunfund)
    logger.info(f'df_manager: {len(df_manager)}')

    # SecuCode、Manager、ManagerCode
    df_manager.rename(columns={'manager_name': 'Manager', 'manager_code': 'ManagerCode', 'fund_code': 'SecuCode'},
                            inplace=True)

    # ManagerInfo Manager
    df_size_manager = process_fm(df_size_manager, df_manager)
    df_size_manager = df_size_manager[['SecuCode', 'Size', 'Manager', 'ManagerInfo']]
    # logger.info(df_size_manager.head())
    # logger.info(df_size_manager[df_size_manager.isnull().any(axis=1)])

    # 更新 数据库 ---------------------------------------------------------------------
    update_db(theme_id, rating_end_date, perform_end_date, df_rating_3, df_rating_5, df_return, df_drawdown,
              df_size_manager)


