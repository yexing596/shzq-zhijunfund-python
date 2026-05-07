#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20221123
@author: lsy
"""
import pdb

# import multiprocessing
import pandas as pd
import numpy as np
import json
import re
import traceback
# from elasticsearch import Elasticsearch
# from flask import current_app
from app.utils import DbUtil
from app.common.log import logger
from app.utils.RedisUtil import RedisUtil
from .shzq_themefund_utils import *
from .shzq_themefund_statistic import theme_size_cnt_st
# from app.model.shzq_themefund_utils import *
# from app.model.shzq_themefund_statistic import theme_size_cnt_st

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 主题基金评价-主题选基-覆盖度计算
# 20230714 主题基金优化、数据库改造-mysql替换es
# 20221123 智君用的都是同步处理，使用异步处理必须返回字典类型，后续根据是否有error_message字段来确定status字段值
# --------------------------------------------------------------------------------------
# mysql结果表
tn_fundresult = 'SHZQ_ThemeFund_FundResult'
tn_coverratio = 'SHZQ_ThemeFund_CoverRatio'


# 删除同一主题对应的老数据
def delete_db(engine, theme_id):
    # 两个表 都要删除旧数据
    with engine.connect() as conn:
        for tn in [tn_fundresult, tn_coverratio]:
            sql_del = f'''delete from {tn} where ThemeId='{theme_id}' '''
            conn.execute(sql_del)
    logger.info(f'[old] delete done, theme_id: {theme_id}')


def write_db(engine, df, table_name):
    logger.info(f'[{table_name}] start write_db -----------')
    # df = df.where(df.notnull(), None)

    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 20221206：后端使用redis list 作为消息队列, 获取任务的状态
def write_redis(request_id, code, msg):
    # 0:成功 1:失败  2:无数据
    redis_msg = {'taskId': request_id, 'code': code, 'msg': msg, 'type': 'theme_coverage'}

    # redis_client = RedisUtil.get_redis_client()
    # redis_client.lpush('shzq:themefund:taskid', json.dumps(redis_msg))
    RedisUtil.lpush("shzq:themefund:taskid", [json.dumps(redis_msg)], 36000)


# 接口服务-创建 -------------------------------------------------------------------
def theme_coverage(request_id):
    logger.info(f'processing request_id(TaskId): {request_id} ------------')
    # 传入参数 request_id： 即对应的 task_id 值
    # java 调用接口：{"request_id":"xxxxx", "type":"theme_coverage", "exec_type":"async"}

    result = {}  # 异步处理必须返回字典类型
    # logger.info(f'cpu_cnt: {multiprocessing.cpu_count()}')
    try:
        # 数据库连接     
        engine_jywinnet = DbUtil.get_engine('jywinnet')
        engine_zhijunfund = DbUtil.get_engine('zhijunfund')
        engine_jydb = DbUtil.get_engine('jydb')

        # 获取 request_id 参数信息 ---------------------------------------------------
        sql = f'''select UserId, ThemeId, StockRangeType, FundRangeType, 
                    FilterFundTypeList, FundStartDateRangeType, FundStartDateMonthNum, FundStartDateMonthNumMax,
                    FundSourceReportType, IfLatestEndReport, EndReportYear, EndReportType, CoverRatio, PlateId,
                    IfStandardTheme, ThemeSource
                    from {tn_basic_info} 
                    where TaskId='{request_id}' and IfEffected=1 
        '''
        df_task_params = pd.read_sql(sql, engine_jywinnet)
        task_cnt = len(df_task_params)
        logger.info(f'df_task_params: {task_cnt}')

        # 检查 request_id 对应的数据库条数，正常只有一条记录
        if task_cnt == 0:
            result['error_message'] = f'TaskId {request_id} not found in {tn_basic_info}'
            write_redis(request_id, 2, result['error_message'])
            return result
        if task_cnt > 1:
            result['error_message'] = f'TaskId {request_id} found more than one'
            write_redis(request_id, 2, result['error_message'])
            return result

        if_standard_theme = df_task_params.loc[0, 'IfStandardTheme']
        # theme_source = df_task_params.loc[0, 'ThemeSource']  # 主题来源；1-上海证券，2-财联社

        user_id = df_task_params.loc[0, 'UserId']
        theme_id = df_task_params.loc[0, 'ThemeId']
        stock_range_type = df_task_params.loc[0, 'StockRangeType']
        fund_range_type = df_task_params.loc[0, 'FundRangeType']

        fund_type = df_task_params.loc[0, 'FilterFundTypeList']  # 基金类型
        date_range_type = df_task_params.loc[0, 'FundStartDateRangeType']  # 基金成立时间范围类型： 1-大于等于，2-小于，3-介于[,)
        month_num = df_task_params.loc[0, 'FundStartDateMonthNum']  # 月份数
        month_num_max = df_task_params.loc[0, 'FundStartDateMonthNumMax']  # 月份数，当范围类型为 3-介于 时有效
        fund_source_type = df_task_params.loc[0, 'FundSourceReportType']  # 数据来源： 1-季报，2-年报/半年报
        if_latest_report = df_task_params.loc[0, 'IfLatestEndReport']  # 是否最新报告期
        report_year = df_task_params.loc[0, 'EndReportYear']  # 截止报告期年份 int(4)

        # 当来源字段为季报时：1-一季报，2-二季报，3-三季报，3-四季报    # 当来源字段为年报/半年报时：1-年报，2-半年报。
        report_type = df_task_params.loc[0, 'EndReportType']  # 截止报告期类型

        # report_total = df_task_params.loc[0, 'CoverRatioLatelyNum']  # 主题覆盖率-最近报告期数
        # report_cnt = df_task_params.loc[0, 'CoverRatioLeastNum']  # 主题覆盖率-最少报告期数
        # coverage_ratio = df_task_params.loc[0, 'CoverRatioLeastRatio']  # 主题覆盖率-最小覆盖率  此数值要除以100才是比例
        # coverage_ratio = coverage_ratio / 100  # 此数值要除以100才是比例

        # 20230811 改为最多10条的列表[{'coverRatioLatelyNum':4, 'coverRatioLeastNum':4, 'coverRatioLeastRatio':60 },{},...]
        coverage_ratio = json.loads(df_task_params.loc[0, 'CoverRatio'])
        logger.info(f'coverage_ratio: {type(coverage_ratio)} {len(coverage_ratio)} {coverage_ratio}')

        plate_id = df_task_params.loc[0, 'PlateId']  # 仅财联社有值
        logger.info(f'theme_id:{theme_id} stock_range_type:{stock_range_type} fund_range_type:{fund_range_type}')

        # 删除 该主题的老数据 -------------------------------
        # 20221214：由计算后插入前删除 改为 只要调用该主题就删除
        delete_db(engine_jywinnet, theme_id)

        # 获取主题成分股 --------------------------------------------------------
        df_stocks = get_stocks(stock_range_type, theme_id, plate_id, engine_jywinnet, engine_jydb)
        logger.info(f'df_stocks: {len(df_stocks)}')
        if len(df_stocks) == 0:
            result['error_message'] = f'TaskId {request_id}: df_stocks not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 获取基金数据 --------------------------------------------------------
        df_funds = get_funds(fund_range_type, theme_id, user_id, engine_jywinnet, engine_zhijunfund)
        logger.info(f'df_funds: {len(df_funds)}')
        if len(df_funds) == 0:
            result['error_message'] = f'TaskId {request_id}: df_funds not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 基金数据过滤 ---------------------------------------------------------------------
        # 计算 截至报告日期-成立日期
        end_date, rating_end_date_latest, end_date_all = get_end_latest(fund_source_type, if_latest_report, report_year,
                                                                        report_type, engine_jywinnet)
        logger.info(f'end_date: {end_date}')
        logger.info(f'end_date_all: {end_date_all}')
        logger.info(f'rating_end_date_latest: {rating_end_date_latest}')

        # 成立时长筛选 ----------------------------------------
        df_funds_target, df_funds_start = filter_duration(df_funds, date_range_type, month_num, month_num_max, end_date,
                                                          engine_zhijunfund)
        fund_target_cnt = len(df_funds_target)
        logger.info(f'df_funds_target: {fund_target_cnt}')
        if fund_target_cnt == 0:
            result['error_message'] = f'[filter_duration] TaskId {request_id}: fund_target_cnt = 0'
            write_redis(request_id, 2, result['error_message'])
            return result

        del df_funds_target['StartDate']
        del df_funds_target['EndDate']
        del df_funds_target['MonthCnt']

        # 基金类型筛选 ----------------------------------
        df_funds_target, df_fund_type = filter_fundtype(end_date, df_funds_target, if_standard_theme, fund_source_type,
                                                        fund_type, engine_jywinnet, engine_zhijunfund)
        fund_target_cnt = len(df_funds_target)
        if fund_target_cnt == 0:
            result['error_message'] = f'[fund] TaskId {request_id}: after type_filter, fund not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 主代码映射关系 main_map {主代码：[非主代码]}  main_map_inverse {非主代码：主代码}
        main_map, main_map_inverse = get_main_mapping(engine_jydb)
        main_not = set([i for i in df_funds_target['InnerCode'].tolist() if i not in main_map.keys()])
        logger.info(f'main_not: {len(main_not)}')
        secucode_dict = dict(zip(df_funds_target['InnerCode'], df_funds_target['SecuCode']))

        # 覆盖率计算 ------------------------------------------------------------------
        # df: InnerCode, SecuCode
        df, report_key_lst, report_all_lst, df_key, df_all = filter_cover(end_date, end_date_all, coverage_ratio, stock_range_type,
                                                          fund_source_type, df_stocks, df_funds_target, engine_jydb)

        fund_target_cnt = len(df)
        if fund_target_cnt == 0:
            logger.info(f'after cover_filter: no fund found!')
            result['error_message'] = f'TaskId {request_id}: after cover_filter, no fund found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        logger.info(f'[cover_filter] df: {fund_target_cnt}')

        # 20230815 添加非主代码
        lst_tmp = [main_map.get(i) for i in df['InnerCode']]
        lst_tmp = [j for i in lst_tmp for j in i]
        logger.info(f'lst_tmp: {len(lst_tmp)}')
        to_add = set(lst_tmp) & main_not
        logger.info(f'to_add: {len(to_add)}')

        for i in to_add:
            row = {'InnerCode': i, 'SecuCode': secucode_dict.get(i)}
            df = df.append(row, ignore_index=True)
        logger.info(f'[add_not_main] df: {len(df)}')

        # 入库前，查询关联字段 --------------------------------------------------------
        # 增加字段： FundTypeName, FundType
        df = df.join(df_fund_type.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'FundTypeName': 'ThirdClassType', 'FundType': 'ThirdClassCode'}, inplace=True)

        # 增加字段： StartDate,ChiName,ChiNameAbbr,Size,Manager,MainCode
        df = df.join(df_funds_start.set_index('InnerCode'), on='InnerCode')

        # 增加字段： ManagerInfo，Manager   20221207 去掉限定条件 incumbent=1
        sql = f'''select distinct manager_name, manager_code, fund_code 
                    from {tn_manager_funds}  
                '''
        df_manager_funds = pd.read_sql(sql, engine_zhijunfund)
        logger.info(f'df_manager_funds: {len(df_manager_funds)}')

        df_manager_funds.rename(columns={'manager_name': 'Manager', 'manager_code': 'ManagerCode', 'fund_code': 'SecuCode'}, inplace=True)

        # 增加字段： ManagerInfo Manager
        df = process_fm(df, df_manager_funds)

        # 增加字段： 3年评级、5年评级
        # ThreeYearRank, FiveYearRank, ThreeYearRankLatest, FiveYearRankLatest
        sql = '''
            select InnerCode, Rank_CompositeRating 
            From %s
            where EndDate='%s' and IfEffected=1 and StatisticInterval=%s
        '''
        # StatisticInterval  1-一年，2-两年，3-三年，4-五年，5-七年，6-十年
        query_3 = sql % (tn_mfe_pubfundratingrank, end_date, 3)
        df_rating_3 = pd.read_sql(query_3, engine_jywinnet)
        logger.info(f'df_rating_3: {len(df_rating_3)}')

        query_5 = sql % (tn_mfe_pubfundratingrank, end_date, 4)
        df_rating_5 = pd.read_sql(query_5, engine_jywinnet)
        logger.info(f'df_rating_5: {len(df_rating_5)}')

        query_3_latest = sql % (tn_mfe_pubfundratingrank, rating_end_date_latest, 3)
        df_rating_3_latest = pd.read_sql(query_3_latest, engine_jywinnet)
        query_5_latest = sql % (tn_mfe_pubfundratingrank, rating_end_date_latest, 4)
        df_rating_5_latest = pd.read_sql(query_5_latest, engine_jywinnet)
        logger.info(f'df_rating_3_latest: {len(df_rating_3_latest)}')
        logger.info(f'df_rating_5_latest: {len(df_rating_5_latest)}')

        df = df.join(df_rating_3.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'Rank_CompositeRating': 'ThreeYearRank'}, inplace=True)
        df = df.join(df_rating_5.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'Rank_CompositeRating': 'FiveYearRank'}, inplace=True)
        df = df.join(df_rating_3_latest.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'Rank_CompositeRating': 'ThreeYearRankLatest'}, inplace=True)
        df = df.join(df_rating_5_latest.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'Rank_CompositeRating': 'FiveYearRankLatest'}, inplace=True)

        # 增加字段： 近1年收益率、近3年收益率、近5年收益率、最新-近1年收益率、最新-近3年收益率、最新-近5年收益率
        # OneYearIntervalReturn, ThreeYearIntervalReturn, FiveYearIntervalReturn, OneYearIntervalReturnLatest
        # 首先，查询最新日期
        sql = f'''select max(end_date) as end_date from {tn_interval_return}'''
        df_tmp = pd.read_sql(sql, engine_zhijunfund)
        perform_end_date_latest = df_tmp.loc[0, 'end_date']
        logger.info(f'perform_end_date_latest: {perform_end_date_latest}')

        end_date_t = get_report_trading_day(end_date, engine_jydb)
        logger.info(f'end_date_t: {end_date_t}')

        # 20260119 新增字段 今年以来收益率
        sql_format = f'''
                select SecuCode, interval_return_thisyear, interval_return_12, interval_return_36, interval_return_60 
                From {tn_interval_return}
                where end_date='%s' 
        '''
        sql = sql_format % (end_date, )
        df_return = pd.read_sql(sql, engine_zhijunfund)
        if len(df_return) == 0:
            sql = sql_format % (end_date_t,)
            df_return = pd.read_sql(sql, engine_zhijunfund)

        logger.info(f'df_return: {len(df_return)}')
        df = df.join(df_return.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'interval_return_thisyear': 'ThisYearIntervalReturn',
                           'interval_return_12': 'OneYearIntervalReturn',
                           'interval_return_36': 'ThreeYearIntervalReturn',
                           'interval_return_60': 'FiveYearIntervalReturn'}, inplace=True)

        sql = f'''
                select SecuCode, interval_return_thisyear, interval_return_12, interval_return_36, interval_return_60 
                From {tn_interval_return}
                where end_date='{perform_end_date_latest}'
        '''
        df_return_latest = pd.read_sql(sql, engine_zhijunfund)
        logger.info(f'df_return_latest: {len(df_return_latest)}')
        df = df.join(df_return_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'interval_return_thisyear': 'ThisYearIntervalReturnLatest',
                           'interval_return_12': 'OneYearIntervalReturnLatest',
                           'interval_return_36': 'ThreeYearIntervalReturnLatest',
                           'interval_return_60': 'FiveYearIntervalReturnLatest'}, inplace=True)

        # 增加字段： 近1年最大回撤、近3年最大回撤、近5年最大回撤、最新-近1年最大回撤、最新-近3年最大回撤、最新-近5年最大回撤
        # OneYearMaxDrawdown, ThreeYearMaxDrawdown, FiveYearMaxDrawdown, OneYearMaxDrawdownLatest
        sql_format = f'''
                select SecuCode, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
                From {tn_drawdown}
                where end_date='%s' 
        '''
        sql = sql_format % (end_date,)
        df_drawdown = pd.read_sql(sql, engine_zhijunfund)

        if len(df_drawdown) == 0:
            sql = sql_format % (end_date_t,)
            df_drawdown = pd.read_sql(sql, engine_zhijunfund)

        logger.info(f'df_drawdown: {len(df_drawdown)}')
        df = df.join(df_drawdown.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'maximum_drawdown_12': 'OneYearMaxDrawdown', 'maximum_drawdown_36': 'ThreeYearMaxDrawdown',
                           'maximum_drawdown_60': 'FiveYearMaxDrawdown'}, inplace=True)

        sql = f'''
                select SecuCode, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
                From {tn_drawdown}
                where end_date='{perform_end_date_latest}'
        '''
        df_drawdown_latest = pd.read_sql(sql, engine_zhijunfund)
        logger.info(f'df_drawdown_latest: {len(df_drawdown_latest)}')
        df = df.join(df_drawdown_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'maximum_drawdown_12': 'OneYearMaxDrawdownLatest', 'maximum_drawdown_36': 'ThreeYearMaxDrawdownLatest',
                           'maximum_drawdown_60': 'FiveYearMaxDrawdownLatest'}, inplace=True)

        # 增加字段： 近1年Top10个股集中度、近3年Top10个股集中度  OneYearTop10StockContra、ThreeYearTop10StockContra
        sql_report_str_3 = '"' + '","'.join(report_key_lst) + '"'

        # 20230315 maincode为基金主代码，需改为使用主代码关联
        # 20230529 优化数据库查询次数
        # 20230614 个股集中度数据取数 fund_keystock_stats 改为 tn_keystock_concentration
        sql = f'''
                select maincode, concentration, report_date
                From {tn_keystock_concentration}
                where report_date in ({sql_report_str_3}) 
            '''
        df_concentration_3 = pd.read_sql(sql, engine_jywinnet)
        logger.info(f'df_concentration_3: {len(df_concentration_3)}')
        df_concentration_3 = df_concentration_3[df_concentration_3['maincode'].isin(df['MainCode'])]
        logger.info(f'[target_fund] df_concentration_3: {len(df_concentration_3)}')

        df_concentration_1 = df_concentration_3[df_concentration_3['report_date'].isin(report_key_lst[:4])]
        logger.info(f'df_concentration_1: {len(df_concentration_1)}')

        # 20230529 财联社：最新季度top10个股集中度
        df_concentration_latest = df_concentration_3[df_concentration_3['report_date'] == end_date]
        logger.info(f'df_concentration_latest: {len(df_concentration_latest)}')

        df_concentration_1 = df_concentration_1[['maincode', 'concentration']]
        df_tmp = df_concentration_1.groupby('maincode').count()
        df_tmp = df_tmp.reset_index()
        df_tmp.rename(columns={'concentration': 'Cnt'}, inplace=True)
        df_tmp = df_concentration_1.join(df_tmp.set_index('maincode'), on='maincode')
        df_tmp = df_tmp[df_tmp['Cnt'] == 4]
        logger.info(f'df_tmp: {len(df_tmp)}')
        df_tmp = df_tmp[['maincode', 'concentration']].groupby('maincode').agg('mean').reset_index()
        df = df.join(df_tmp.set_index('maincode'), on='MainCode')
        df.rename(columns={'concentration': 'OneYearTop10StockContra'}, inplace=True)

        df_concentration_3 = df_concentration_3[['maincode', 'concentration']]
        df_tmp = df_concentration_3.groupby('maincode').count()
        df_tmp = df_tmp.reset_index()
        df_tmp.rename(columns={'concentration': 'Cnt'}, inplace=True)
        df_tmp = df_concentration_3.join(df_tmp.set_index('maincode'), on='maincode')
        df_tmp = df_tmp[df_tmp['Cnt'] == 12]
        logger.info(f'df_tmp: {len(df_tmp)}')
        df_tmp = df_tmp[['maincode', 'concentration']].groupby('maincode').agg('mean').reset_index()
        df = df.join(df_tmp.set_index('maincode'), on='MainCode')
        df.rename(columns={'concentration': 'ThreeYearTop10StockContra'}, inplace=True)

        # 20230529 财联社：最新季度top10个股集中度
        df_concentration_latest = df_concentration_latest[['maincode', 'concentration']]
        df = df.join(df_concentration_latest.set_index('maincode'), on='MainCode')
        df.rename(columns={'concentration': 'Top10StockContraLatest'}, inplace=True)

        # 增加字段： 近1年平均仓位、近3年平均仓位  OneYearAvgShares, ThreeYearAvgShares
        # 20230530 优化数据库查询次数
        sql = f'''
                select SecuCode, ratio_nv, report_date
                From {tn_assetallocation}
                where asset_type='股票' and report_date in ({sql_report_str_3}) 
        '''
        df_asset_3 = pd.read_sql(sql, engine_zhijunfund)
        logger.info(f'df_asset_3: {len(df_asset_3)}')
        df_asset_3 = df_asset_3[df_asset_3['SecuCode'].isin(df['SecuCode'].values)]
        logger.info(f'[target_fund] df_asset_3: {len(df_asset_3)}')

        df_asset_1 = df_asset_3[df_asset_3['report_date'].isin(report_key_lst[:4])]
        logger.info(f'df_asset_1: {len(df_asset_1)}')

        # 20230530 财联社：最新季度股票仓位
        df_asset_latest = df_asset_3[df_asset_3['report_date'] == end_date]
        logger.info(f'df_asset_latest: {len(df_asset_latest)}')

        def compute_avg_shares(df_asset, cnt):
            df_asset = df_asset[['SecuCode', 'ratio_nv']]
            df_tmp = df_asset.groupby('SecuCode').count()
            df_tmp = df_tmp.reset_index()
            df_tmp.rename(columns={'ratio_nv': 'Cnt'}, inplace=True)
            df_tmp = df_asset.join(df_tmp.set_index('SecuCode'), on='SecuCode')
            df_tmp = df_tmp[df_tmp['Cnt'] == cnt]
            df_tmp = df_tmp[['SecuCode', 'ratio_nv']].groupby('SecuCode').agg('mean').reset_index()
            return df_tmp

        df_tmp = compute_avg_shares(df_asset_1, 4)
        logger.info(f'[OneYearAvgShares] df_tmp: {len(df_tmp)}')
        df = df.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'OneYearAvgShares'}, inplace=True)

        df_tmp = compute_avg_shares(df_asset_3, 12)
        logger.info(f'[ThreeYearAvgShares] df_tmp: {len(df_tmp)}')
        df = df.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'ThreeYearAvgShares'}, inplace=True)

        # 20230530 财联社：最新季度股票仓位
        df_asset_latest = df_asset_latest[['SecuCode', 'ratio_nv']]
        df = df.join(df_asset_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'SharesLatest'}, inplace=True)

        # 20230530 增加6个字段：近1、3年最高仓位，近1、3年最低仓位，近1、3年仓位调整幅度（最高-最低）
        df_asset_1 = df_asset_1[['SecuCode', 'ratio_nv']]
        df_tmp = df_asset_1.groupby('SecuCode').max()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'SharesMax1Y'})

        df_tmp = df_asset_1.groupby('SecuCode').min()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'SharesMin1Y'})

        df_asset_3 = df_asset_3[['SecuCode', 'ratio_nv']]
        df_tmp = df_asset_3.groupby('SecuCode').max()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'SharesMax3Y'})

        df_tmp = df_asset_3.groupby('SecuCode').min()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'SharesMin3Y'})

        df['SharesChange1Y'] = df['SharesMax1Y'] - df['SharesMin1Y']
        df['SharesChange3Y'] = df['SharesMax3Y'] - df['SharesMin3Y']

        # 增加字段： 主题股覆盖率 重仓+全持仓 ------------------------
        # 首先，计算主题基金-覆盖率表
        df_cover = df[['InnerCode','SecuCode','ChiNameAbbr']]
        fund_list = list(set(df_cover['InnerCode']))

        # 20230718 重仓-覆盖率字段 CoverageLatestKey Coverage1YKey Coverage3YKey
        # InnerCode，SecuCode，ChiNameAbbr，report_date，coverage
        df_cover_key = df_cover.join(df_key.set_index(['InnerCode', 'SecuCode']), on=['InnerCode', 'SecuCode'])
        df_cover_all = df_cover.join(df_all.set_index(['InnerCode', 'SecuCode']), on=['InnerCode', 'SecuCode'])

        def process_cover(df_cover, report_date_lst, source_type):
            # 20230303 如果期数不够，需填充空值
            index = pd.MultiIndex.from_product([fund_list, report_date_lst], names=['InnerCode', 'report_date'])
            df_cross_fill = pd.DataFrame(index=index).reset_index()
            df_tmp = df_cover[['InnerCode', 'SecuCode', 'ChiNameAbbr']].drop_duplicates()
            df_cross_fill = df_cross_fill.join(df_tmp.set_index('InnerCode'), on='InnerCode')
            logger.info(f'df_cross_fill: {len(df_cross_fill)}')
            # df_cross_fill: InnerCode SecuCode report_date ChiNameAbbr
            # df_cover:      InnerCode SecuCode report_date coverage ChiNameAbbr
            # 20250724 兼容无数据情况
            if df_cover['report_date'].isna().all():  # 该情况进行join会报错
                df_cover = df_cross_fill.assign(coverage=None)
            else:
                df_cover = df_cross_fill.join(df_cover[['InnerCode', 'report_date','coverage']]
                                              .set_index(['InnerCode', 'report_date']), on=['InnerCode', 'report_date'])
            logger.info(f'[fill] df_cover: {len(df_cover)}')
            # 行转列
            df_cover = df_cover.sort_values(by=['InnerCode', 'report_date'], ascending=True)
            df_cover = df_cover.set_index(['InnerCode', 'SecuCode', 'ChiNameAbbr', 'report_date'])['coverage'].unstack()\
                .rename_axis(columns=None).reset_index()
            if source_type == 1:
                df_cover.columns = ['InnerCode', 'SecuCode', 'ChiNameAbbr', 'Value12', 'Value11', 'Value10', 'Value9',
                                    'Value8', 'Value7', 'Value6', 'Value5', 'Value4', 'Value3', 'Value2', 'Value1']
            else:
                df_cover.columns = ['InnerCode', 'SecuCode', 'ChiNameAbbr', 'Value6', 'Value5', 'Value4', 'Value3', 'Value2', 'Value1']

            # LastOneYearAvg    # LastTwoYearAvg    # LastThreeYearAvg
            def compute_mean(s, n_year):
                v_cnt = n_year*4 if source_type == 1 else n_year*2
                v_lst = []
                for i in s.index:
                    if i.startswith('Value'):
                        v_lst.append(i)

                if len(v_lst) < v_cnt:
                    return None

                value_lst = []
                for i in range(1, v_cnt+1):
                    value_lst.append(s[f'Value{i}'])

                if set(value_lst) == {None}:
                    return None
                return np.mean(value_lst)

            df_cover['LastOneYearAvg'] = df_cover.apply(compute_mean, args=(1,), axis=1)
            df_cover['LastTwoYearAvg'] = df_cover.apply(compute_mean, args=(2,), axis=1)
            df_cover['LastThreeYearAvg'] = df_cover.apply(compute_mean, args=(3,), axis=1)

            df_cover['ThemeId'] = theme_id
            df_cover['ReportType'] = source_type
            if source_type == 1:
                df_cover['EndDate'] = end_date
            else:
                df_cover['EndDate'] = end_date_all

            return df_cover

        df_cover_key = process_cover(df_cover_key, report_key_lst, 1)
        df_cover_all = process_cover(df_cover_all, report_all_lst, 2)
        logger.info(f'df_cover_key: {len(df_cover_key)}')
        logger.info(f'df_cover_all: {len(df_cover_all)}')

        df = df.join(df_cover_key[['InnerCode', 'LastOneYearAvg', 'LastThreeYearAvg', 'Value1']].set_index('InnerCode'),
                     on='InnerCode')
        df = df.rename(columns={'LastOneYearAvg': 'Coverage1YKey', 'LastThreeYearAvg': 'Coverage3YKey',
                                'Value1': 'CoverageLatestKey'})
        df = df.join(df_cover_all[['InnerCode', 'LastOneYearAvg', 'LastThreeYearAvg', 'Value1']].set_index('InnerCode'),
                     on='InnerCode')
        df = df.rename(columns={'LastOneYearAvg': 'Coverage1YAll', 'LastThreeYearAvg': 'Coverage3YAll',
                                'Value1': 'CoverageLatestAll'})

        # 增加字段： 是否为主代码 FundMainCode  1-是，0-非
        # s_maincode = get_main_fund(engine_jydb)
        df['FundMainCode'] = np.where(df['InnerCode'].isin(main_map.keys()), 1, 0)
        # df['FundMainCode'] = np.where(df['SecuCode'] == df['MainCode'], 1, 0)
        del df['MainCode']

        # 非主代码基金，某些字段值取自主代码
        copy_columns = ['CoverageLatestKey','Coverage1YKey','Coverage3YKey','CoverageLatestAll','Coverage1YAll',
                        'Coverage3YAll','Top10StockContraLatest','OneYearTop10StockContra','ThreeYearTop10StockContra',
                        'SharesLatest','OneYearAvgShares','ThreeYearAvgShares','SharesChange1Y','SharesMax1Y',
                        'SharesMin1Y','SharesChange3Y','SharesMax3Y','SharesMin3Y'
                        ]
        columns_cover1 = ['Value6', 'Value5', 'Value4', 'Value3', 'Value2', 'Value1',
                          'LastOneYearAvg', 'LastTwoYearAvg', 'LastThreeYearAvg'
                         ]
        columns_cover2 = ['Value12', 'Value11', 'Value10', 'Value9', 'Value8', 'Value7']
        columns_cover = columns_cover1 + columns_cover2

        not_main = [i for i in set(df['InnerCode']) if i not in main_map.keys()]
        yes_main = [main_map_inverse.get(i) for i in not_main]
        for i, j in zip(not_main, yes_main):
            r = df[df['InnerCode'] == j].iloc[0]
            df.loc[df['InnerCode'] == i, copy_columns] = r[copy_columns].tolist()

            r1 = df_cover_key[df_cover_key['InnerCode'] == j].iloc[0]
            df_cover_key.loc[df_cover_key['InnerCode'] == i, columns_cover] = r1[columns_cover].tolist()

            r2 = df_cover_all[df_cover_all['InnerCode'] == j].iloc[0]
            df_cover_all.loc[df_cover_all['InnerCode'] == i, columns_cover1] = r2[columns_cover1].tolist()

        # 增加字段： ThemeLevelCode ThemeLevel  主题级别  1-主题基金；2-主题特征；3-主题倾向  0-空
        def process_themelevel(s):
            theme_level = 0
            fund_code = s['InnerCode']
            type_code = s['ThirdClassCode']
            if type_code in active_type:  # 主动型: 1 2 3
                # df_tmp = df_cover_key[df_cover_key['InnerCode'] == fund_code]
                # s_tmp = df_tmp[['Value1', 'Value2', 'Value3', 'Value4']].iloc[0]
                # cnt1 = s_tmp[s_tmp >= 0.6].count()
                # cnt2 = s_tmp[s_tmp >= 0.5].count()
                # cnt3 = s_tmp[s_tmp >= 0.3].count()
                # if cnt1 == 4 and s_tmp[s_tmp >= 0.8].count() >= 3:
                #     theme_level = 1
                # if theme_level == 0:
                #     if cnt2 == 4 and cnt1 >= 3:
                #         theme_level = 2
                # if theme_level == 0:
                #     if cnt3 == 4:
                #         theme_level = 3

                # 20230906 修改逻辑
                df_tmp = df_cover_all[df_cover_all['InnerCode'] == fund_code]
                s_tmp = df_tmp[['Value1', 'Value2']].iloc[0]
                cnt1 = s_tmp[s_tmp >= 0.8].count()
                cnt2 = s_tmp[s_tmp >= 0.6].count()
                cnt3 = s_tmp[s_tmp >= 0.3].count()

                if cnt1 == 2:
                    theme_level = 1
                elif cnt2 == 2:
                    theme_level = 2
                elif cnt3 == 2:
                    theme_level = 3

            if type_code in passive_type:  # 被动型: 1 2
                df_tmp = df_cover_all[df_cover_all['InnerCode'] == fund_code]
                s_tmp = df_tmp[['Value1', 'Value2']].iloc[0]
                cnt1 = s_tmp[s_tmp >= 0.8].count()
                cnt2 = s_tmp[s_tmp >= 0.6].count()
                if cnt1 == 2:
                    theme_level = 1
                elif cnt2 == 2:
                    theme_level = 2

            return theme_level

        if if_standard_theme == 1:  # 20230815 主题级别仅对标准主题判断
            df['ThemeLevelCode'] = df.apply(process_themelevel, axis=1)
            df['ThemeLevel'] = df['ThemeLevelCode'].map({0: '空', 1: '主题基金', 2: '主题特征', 3: '主题倾向'})
            # 标准主题，剔除无主题级别的基金
            no_cnt = len(df[df["ThemeLevelCode"] == 0])
            logger.info(f'[standard_theme] no theme_level: {no_cnt}')

            df = df[df['ThemeLevelCode'] != 0]
            logger.info(f'[standard_theme] df: {len(df)}')
            if len(df) == 0:
                result['error_message'] = f'[fund] TaskId {request_id}: after themelevel_filter, fund not found!'
                write_redis(request_id, 2, result['error_message'])
                return result
        else:
            df['ThemeLevelCode'] = 0
            df['ThemeLevel'] = '空'

        # --------------------------------------
        df['ThemeId'] = theme_id
        df['EndDateKey'] = end_date  # 20230801 重仓-季度日期
        df['EndDateAll'] = end_date_all  # 20230801 全持仓-半年度日期
        df['PerformEndDate'] = end_date
        df['RankEndDate'] = end_date
        df['PerformEndDateLatest'] = str(perform_end_date_latest)[:10]
        df['RankEndDateLatest'] = str(rating_end_date_latest)[:10]
        df['StartDate'] = df['StartDate'].astype('str')

        # 不满足时间区间的基金，对应的区间字段置空
        df['ed'] = pd.to_datetime(df['PerformEndDate'], format='%Y-%m-%d')
        df['sd'] = pd.to_datetime(df['StartDate'], format='%Y-%m-%d')
        df['YearCnt'] = (df['ed'] - df['sd'] + np.timedelta64(1, 'D')) / np.timedelta64(1, 'Y')
        del df['ed']
        del df['sd']
        fn_1 = ['OneYearIntervalReturn', 'OneYearMaxDrawdown', 'Coverage1YKey', 'Coverage1YAll',
                'OneYearTop10StockContra', 'OneYearAvgShares', 'SharesChange1Y', 'SharesMax1Y', 'SharesMin1Y']
        fn_3 = ['ThreeYearRank', 'ThreeYearIntervalReturn', 'ThreeYearMaxDrawdown', 'Coverage3YKey', 'Coverage3YAll',
                'ThreeYearTop10StockContra', 'ThreeYearAvgShares', 'SharesChange3Y', 'SharesMax3Y', 'SharesMin3Y']
        fn_5 = ['FiveYearRank', 'FiveYearIntervalReturn', 'FiveYearMaxDrawdown']
        for i in fn_1:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 1 else None, axis=1)
        for i in fn_3:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 3 else None, axis=1)
        for i in fn_5:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 5 else None, axis=1)
        del df['YearCnt']

        # 入库 ---------------------------------------------------------------------
        df_cover_key = df_cover_key[df_cover_key['InnerCode'].isin(df['InnerCode'])]
        df_cover_all = df_cover_all[df_cover_all['InnerCode'].isin(df['InnerCode'])]
        logger.info(f'df_cover_key: {len(df_cover_key)}')
        logger.info(f'df_cover_all: {len(df_cover_all)}')

        write_db(engine_jywinnet, df, tn_fundresult)
        write_db(engine_jywinnet, df_cover_key, tn_coverratio)
        write_db(engine_jywinnet, df_cover_all, tn_coverratio)

        # 状态信息入库 Redis --------------------------------------------------
        write_redis(request_id, 0, '成功')

        # 20230420 主题基金规模和数量统计，集成调用方法 theme_size_cnt_st
        # if theme_source != 2:  # 过滤掉 财联社主题
        #     theme_size_cnt_st(1, df_task_params)  # 1: 近十年数据

        # 20230816 财联社主题也统计
        theme_size_cnt_st(1, df_task_params)  # 1: 近十年数据

        logger.info(f'process done')

    except Exception as e:
        write_redis(request_id, 1, f'Exception: {e}')
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        result['error_message'] = f'TaskId {request_id}: Exception {e}'

    # 已有的智君框架里，写入Redis的格式为(有效期：10h)：
    # 无异常
    #   key 为 python:request-result:{request_id}
    #   value 为 {'status'：'FINISHED','source':'source_python'} 或 {'status'：'ERROR','source':'source_python'}
    # 报异常
    #   key 为 python.result-{request_id}
    #   value 为 {'status'：'ERROR','request_id': {request_id}}

    return result


if __name__ == '__main__':
    theme_coverage('d7e28a307f534653b655d5c3e7409845')
    # for i in ['3a01e3dc70eb40bb9326b05f620c2c42', 'aa6549e937b348e88537bb4396a17a42']:
    #     theme_coverage(i)
