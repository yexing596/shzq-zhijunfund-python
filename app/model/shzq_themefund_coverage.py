#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20221123
@author: lsy
"""
import multiprocessing
import pandas as pd
import numpy as np
import json
import re
import traceback
from elasticsearch import Elasticsearch
from flask import current_app
from app.utils import DbUtil
from app.common.log import logger
from app.utils.RedisUtil import RedisUtil
from .shzq_themefund_statistic import theme_size_cnt_st

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 20230719 废弃、替换为shzq_themefund.py

# 主题基金评价-主题选基-覆盖度计算
# 20221123: 智君用的都是同步处理，使用异步处理必须返回字典类型，后续根据是否有error_message字段来确定status字段值
# --------------------------------------------------------------------------------------
# ES结果表
es_index_fundresult = 'shzq_themefund_fundresult'
es_index_coverratio = 'shzq_themefund_coverratio'

# 获取最近N个报告期日期
def get_lastest_report_date(type, end_date, n):
    result = [end_date]
    if type == 1:  # 季报
        report_dict = {'-03-31': '-12-31', '-06-30': '-03-31', '-09-30': '-06-30', '-12-31': '-09-30'}
        for i in range(n-1):
            last_date = result[-1]
            end_year = int(last_date[:4])
            end_m_d = last_date[4:]
            if end_m_d == '-03-31':
                end_year = end_year-1
            result.append(str(end_year) + report_dict.get(end_m_d))

    elif type == 2:  # 年报/半年报
        report_dict = {'-12-31': '-06-30', '-06-30': '-12-31'}
        result = [end_date]
        for i in range(n-1):
            last_date = result[-1]
            end_year = int(last_date[:4])
            end_m_d = last_date[4:]
            if end_m_d == '-06-30':
                end_year = end_year-1
            result.append(str(end_year) + report_dict.get(end_m_d))

    return result


# 获取 ES 连接
def get_es():
    # es = Elasticsearch(hosts='http://10.4.2.88:9200', http_auth=('elastic', 'shzqjunkjkajqw186'))
    #es = Elasticsearch(hosts='elastic:shzqjunkjkajqw186@10.4.2.88:9200')
    # es = Elasticsearch(hosts='elastic:shzqjunkjkajqw186@10.113.2.75:9200')
    url = current_app.config.get('ES_URL')
    es = Elasticsearch(hosts=url)
    return es


# 创建 index
def create_es_index(es, index_name):
    if es.indices.exists(index=index_name):
        pass
    else:
        request_body = None
        if index_name == es_index_fundresult:
            request_body = {
                "settings": {
                    "index": {
                        "analysis": {
                            "analyzer": {
                                "pinyin_analyzer": {
                                    "tokenizer": "my_pinyin"
                                }
                            },
                            "tokenizer": {
                                "my_pinyin": {
                                    "keep_joined_full_pinyin": "true",
                                    "keep_none_chinese_in_first_letter": "false",
                                    "none_chinese_pinyin_tokenize": "false",
                                    "keep_none_chinese_in_joined_full_pinyin": "true",
                                    "keep_first_letter": "false",
                                    "type": "pinyin",
                                    "keep_none_chinese": "false",
                                    "keep_full_pinyin": "false"
                                }
                            }
                        }
                    }
                },
                "mappings": {
                    "properties": {
                        "themeId": {"type": "keyword"},
                        "innerCode": {"type": "integer"},
                        "secuCode": {"type": "keyword"},
                        "thirdClassType": {"type": "text", "fields": {
                                                                "keyword": {
                                                                  "type": "keyword",
                                                                  "ignore_above": 256
                                                                }
                                                              }, "analyzer": "pinyin_analyzer", "fielddata": True},
                        "thirdClassCode": {"type": "integer"},
                        "startDate": {"type": "date"},
                        "performEndDate": {"type": "date"},
                        "rankEndDate": {"type": "date"},
                        "performEndDateLatest": {"type": "date"},
                        "rankEndDateLatest": {"type": "date"},
                        "chiName": {"type": "text", "fields": {
                                                                "keyword": {
                                                                  "type": "keyword",
                                                                  "ignore_above": 256
                                                                }
                                                              }, "analyzer": "pinyin_analyzer", "fielddata": True},
                        "chiNameAbbr": {"type": "text", "fields": {
                                                                    "keyword": {
                                                                      "type": "keyword",
                                                                      "ignore_above": 256
                                                                    }
                                                                  },"analyzer": "pinyin_analyzer", "fielddata": True},
                        "size": {"type": "double"},
                        "manager": {"type": "text", "fields": {
                                                                "keyword": {
                                                                  "type": "keyword",
                                                                  "ignore_above": 256
                                                                }
                                                              },"analyzer": "pinyin_analyzer", "fielddata": True},
                        "managerInfo": {"type": "nested",
                                        "properties": {"name": {"type": "keyword"}, "personalCode": {"type": "integer"}}
                                    },
                        "threeYearRank": {"type": "integer"},
                        "fiveYearRank": {"type": "integer"},
                        "threeYearRankLatest": {"type": "integer"},
                        "fiveYearRankLatest": {"type": "integer"},
                        "oneYearIntervalReturn": {"type": "double"},
                        "threeYearIntervalReturn": {"type": "double"},
                        "fiveYearIntervalReturn": {"type": "double"},
                        "oneYearIntervalReturnLatest": {"type": "double"},
                        "threeYearIntervalReturnLatest": {"type": "double"},
                        "fiveYearIntervalReturnLatest": {"type": "double"},
                        "oneYearMaxDrawdown": {"type": "double"},
                        "threeYearMaxDrawdown": {"type": "double"},
                        "fiveYearMaxDrawdown": {"type": "double"},
                        "oneYearMaxDrawdownLatest": {"type": "double"},
                        "threeYearMaxDrawdownLatest": {"type": "double"},
                        "fiveYearMaxDrawdownLatest": {"type": "double"},
                        "oneYearThemeCoverage": {"type": "double"},
                        "threeYearThemeCoverage": {"type": "double"},
                        "oneYearTop10StockContra": {"type": "double"},
                        "threeYearTop10StockContra": {"type": "double"},
                        "oneYearAvgShares": {"type": "double"},
                        "threeYearAvgShares": {"type": "double"},
                        "fundMainCode": {"type": "integer"},
                        "coverageLatest": {"type": "double"},
                        "top10StockContraLatest": {"type": "double"},
                        "sharesLatest": {"type": "double"},
                        "sharesChange1Y": {"type": "double"},
                        "sharesMax1Y": {"type": "double"},
                        "sharesMin1Y": {"type": "double"},
                        "sharesChange3Y": {"type": "double"},
                        "sharesMax3Y": {"type": "double"},
                        "sharesMin3Y": {"type": "double"}
                    }
                }
            }
        elif index_name == es_index_coverratio:
            request_body = {
                "settings": {
                    "index": {
                        "analysis": {
                            "analyzer": {
                                "pinyin_analyzer": {
                                    "tokenizer": "my_pinyin"
                                }
                            },
                            "tokenizer": {
                                "my_pinyin": {
                                    "keep_joined_full_pinyin": "true",
                                    "keep_none_chinese_in_first_letter": "false",
                                    "none_chinese_pinyin_tokenize": "false",
                                    "keep_none_chinese_in_joined_full_pinyin": "true",
                                    "keep_first_letter": "false",
                                    "type": "pinyin",
                                    "keep_none_chinese": "false",
                                    "keep_full_pinyin": "false"
                                }
                            }
                        }
                    }
                },
                "mappings": {
                    "properties": {
                        "themeId": {"type": "keyword"},
                        "innerCode": {"type": "integer"},
                        "secuCode": {"type": "keyword"},
                        "chiNameAbbr": {"type": "text", "fields": {
                                                                    "keyword": {
                                                                      "type": "keyword",
                                                                      "ignore_above": 256
                                                                    }
                                                                  },"analyzer": "pinyin_analyzer", "fielddata": True},
                        "reportType": {"type": "integer"},
                        "endDate": {"type": "date"},  # , "format": "yyyy-MM-dd HH:mm:ss||yyyy-MM-dd"
                        "value12": {"type": "double"},
                        "value11": {"type": "double"},
                        "value10": {"type": "double"},
                        "value9": {"type": "double"},
                        "value8": {"type": "double"},
                        "value7": {"type": "double"},
                        "value6": {"type": "double"},
                        "value5": {"type": "double"},
                        "value4": {"type": "double"},
                        "value3": {"type": "double"},
                        "value2": {"type": "double"},
                        "value1": {"type": "double"},
                        "lastOneYearAvg": {"type": "double"},
                        "lastTwoYearAvg": {"type": "double"},
                        "lastThreeYearAvg": {"type": "double"}
                    }
                }

            }
        es.indices.create(index=index_name, body=request_body)


# 删除同一主题对应的老数据，无则删除0条
def delete_es(es, theme_id, index_name):
    query = {"query": {"match": {'themeId': theme_id}}}
    res = es.delete_by_query(index=index_name, body=query)
    logger.info(f'[old] es_total: {res["total"]}  es_deleted: {res["deleted"]}')


def write_es(es, df, index_name):
    logger.info(f'start write_es ...')

    df = df.where(df.notnull(), None)
    df_dict = df.to_dict(orient='records')
    cnt = 0

    # t1 = time.time()
    # # 单个操作
    # for doc in df_dict:
    #     # print(f'doc: {doc}')
    #     doc_id = doc['themeId'] + str(doc['innerCode'])
    #     es.index(index=index_name, body=doc, id=doc_id)
    #     cnt += 1

    # bulk 批量操作
    result = []
    for doc in df_dict:
        doc_id = doc['themeId'] + str(doc['innerCode'])
        result.append({'index': {'_index': index_name, '_id': doc_id}})
        result.append(doc)
        cnt += 1
    es.bulk(body=result)
    # logger.info(f'cost: {round(time.time()-t1, 2)} seconds')
    logger.info(f'[{index_name}] write_done: {cnt}')


# 20221206：后端使用redis list 作为消息队列, 获取任务的状态
def write_redis(request_id, code, msg):
    # 0:成功 1:失败  2:无数据
    redis_msg = {'taskId': request_id, 'code': code, 'msg': msg, 'type': 'theme_coverage'}

    # redis_client = RedisUtil.get_redis_client()
    # redis_client.lpush('shzq:themefund:taskid', json.dumps(redis_msg))
    RedisUtil.lpush("shzq:themefund:taskid", [json.dumps(redis_msg)], 36000)


# 20230301 收益率和回撤数据，如果非交易日无数据，则取上一个交易日数据
def get_report_trading_day(end_date, engine_jydb):
    sql = f'''
        select date_format(TradingDate, '%%Y-%%m-%%d') as TradingDate 
        from QT_TradingDayNew
        where SecuMarket=83 and IfTradingDay=1 and TradingDate<='{end_date}'
    '''
    df_trading_day = pd.read_sql(sql, engine_jydb)
    logger.info(f'df_trading_day: {len(df_trading_day)}')
    # logger.info(df_trading_day.head(3))

    df_td = df_trading_day.sort_values(by=['TradingDate'], ascending=False, inplace=False)  # 降序
    if end_date[:10] in df_td['TradingDate'].values:
        date_t = end_date[:10]
    else:
        date_t = df_td[df_td['TradingDate'] < end_date[:10]].iloc[0]['TradingDate']
    return date_t


# 20230424 通过查表的方式，获取最新报告期日期
def get_end_latest(fund_source_type, if_latest_report, report_year, report_type, engine_jywinnet):
    table_name = 'SHZQ_ThemeFund_ReportDate'
    sql = f'''select ReportType, max(ReportDate) as ReportDate 
              from {table_name}
              group by ReportType
    '''
    df_end_latest = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'df_end_latest: {len(df_end_latest)}')

    report_date_dict = {1: {1: '-03-31', 2: '-06-30', 3: '-09-30', 4: '-12-31'},
                        2: {1: '-12-31', 2: '-06-30'}}

    end_latest = df_end_latest[df_end_latest['ReportType'] == fund_source_type]['ReportDate'].iloc[0]
    if if_latest_report == 1:
        end = end_latest
    else:
        end = str(report_year) + report_date_dict.get(fund_source_type).get(report_type)

    rating_end_date = df_end_latest[df_end_latest['ReportType'] == 1]['ReportDate'].iloc[0]

    end = str(end)
    end_latest = str(end_latest)
    rating_end_date = str(rating_end_date)

    return end, end_latest, rating_end_date


# 接口服务-创建 -------------------------------------------------------------------
def theme_coverage(request_id):
    result = {}  # 异步处理必须返回字典类型

    try:
        logger.info(f'cpu_cnt: {multiprocessing.cpu_count()}')
        # 传入参数 request_id： 即对应的 task_id 值
        # java 调用接口：{"request_id":"xxxxx", "type":"theme_coverage", "exec_type":"async"}

        # jywinnet table
        tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'          # 主题基金基础表
        tn_stock_select = 'SHZQ_ThemeFund_StockPoolSelect'  # 主题基金-自选指数
        tn_stock_upload = 'SHZQ_ThemeFund_StockPoolUpload'  # 主题基金-上传成分股表
        tn_fund_select = 'SHZQ_ThemeFund_FundPoolSelect'    # 主题基金-自选基金
        tn_fund_upload = 'SHZQ_ThemeFund_FundPoolUpload'    # 主题基金-上传基金池表
        tn_mfe_pubfundratingrank = 'MFE_PubFundRatingRank'
        tn_fund_typechange = 'MFE_FundTypeChangeNew'  # 20230412
        tn_fund_type = 'MFE_FundType'  # 20230412

        # jydb table
        tn_index_component = 'LC_IndexComponent'      # 指数成份
        tn_index_component_hk = 'HK_IndexComponent'   # 港股指数成份

        # zhijunfund table
        tn_fund_info = 'fund_information'
        tn_collect_fund = 'collect_fund'
        # tn_fund_type = 'fund_type'
        tn_fund_keystock = 'fund_keystock'
        tn_fund_stockdetail = 'fund_stockdetail'
        tn_manager_funds = 'manager_funds'
        tn_interval_return = 'mf_interval_return'
        tn_drawdown = 'mf_maximum_drawdown'
        tn_assetallocation = 'fund_assetallocation'
        # tn_keystock_stats = 'fund_keystock_stats'
        tn_keystock_concentration = 'SHZQ_Fund_KeyStock_Concentration'

        # 数据库连接     
        engine_jywinnet = DbUtil.get_engine('jywinnet')
        engine_zhijunfund = DbUtil.get_engine('zhijunfund')
        engine_jydb = DbUtil.get_engine('jydb')

        # 获取 request_id 参数信息 ---------------------------------------------------
        query = f'''select UserId, ThemeId, StockRangeType, FundRangeType, 
                    FilterFundTypeList, FundStartDateRangeType, FundStartDateMonthNum, FundStartDateMonthNumMax,
                    FundSourceReportType, IfLatestEndReport, EndReportYear, EndReportType,
                    CoverRatioLatelyNum, CoverRatioLeastNum, CoverRatioLeastRatio, PlateId
                    from {tn_basic_info} 
                    where TaskId='{request_id}' and IfEffected=1 
        '''
        df_task_params = pd.read_sql(query, engine_jywinnet)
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

        report_total = df_task_params.loc[0, 'CoverRatioLatelyNum']  # 主题覆盖率-最近报告期数
        report_cnt = df_task_params.loc[0, 'CoverRatioLeastNum']  # 主题覆盖率-最少报告期数
        coverage_ratio = df_task_params.loc[0, 'CoverRatioLeastRatio']  # 主题覆盖率-最小覆盖率  此数值要除以100才是比例

        plate_id = df_task_params.loc[0, 'PlateId']  # 仅财联社有值
        logger.info(f'theme_id:{theme_id} stock_range_type:{stock_range_type} fund_range_type:{fund_range_type}')

        # 删除 ES 该主题的老数据 -------------------------------
        # 20221214：由计算后插入前删除 改为 只要调用该主题就删除
        es = get_es()
        create_es_index(es, es_index_fundresult)
        create_es_index(es, es_index_coverratio)

        delete_es(es, theme_id, es_index_fundresult)
        delete_es(es, theme_id, es_index_coverratio)

        # 获取主题成分股 --------------------------------------------------------
        if stock_range_type == 1:  # 指数
            # 获取指数信息
            query = f'''select distinct IndexInnerCode from {tn_stock_select} where ThemeId='{theme_id}' '''
            df_index = pd.read_sql(query, engine_jywinnet)
            logger.info(f'df_index: {len(df_index)}')
            if len(df_index) == 0:
                result['error_message'] = f'[stock] TaskId {request_id}: IndexInnerCode not found!'
                write_redis(request_id, 2, result['error_message'])
                return result
            codes = [str(i) for i in df_index['IndexInnerCode'].values]
            codes = ','.join(codes)
            # 获取指数对应的股票
            query = f'''select distinct SecuInnerCode as StockInnerCode from {tn_index_component} 
                        where IndexInnerCode in ({codes}) and Flag=1
                        union
                        select distinct SecuInnerCode as StockInnerCode from {tn_index_component_hk} 
                        where IndexInnerCode in ({codes}) and Flag=1
            '''
            df_stocks = pd.read_sql(query, engine_jydb)
        elif stock_range_type == 2:  # 手动上传
            query = f'''select distinct StockInnerCode from {tn_stock_upload} 
                        where ThemeId='{theme_id}'
                    '''
            df_stocks = pd.read_sql(query, engine_jywinnet)
        elif stock_range_type == 3:  # 财联社-板块成分股
            table_name = 'SHZQ_ThemeFund_Cls_PlateStock'
            sql = f'''select distinct StockInnerCode, date_format(StartDate, '%%Y-%%m-%%d') as StartDate, 
                                                      date_format(ExpireDate, '%%Y-%%m-%%d') as ExpireDate 
                      from {table_name} 
                      where PlateId='{plate_id}' and StockInnerCode is not null
                   '''
            df_stocks = pd.read_sql(sql, engine_jywinnet)
        else:
            logger.error(f'stock_range_type not in (1,2,3)')
            result['error_message'] = f'[stock] TaskId {request_id}: stock_range_type not in (1,2,3)'
            write_redis(request_id, 2, result['error_message'])
            return result

        logger.info(f'df_stocks: {len(df_stocks)}')
        if len(df_stocks) == 0:
            result['error_message'] = f'[stock] TaskId {request_id}: SecuInnerCode not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 获取基金数据 --------------------------------------------------------
        # 1-全部基金，2-自选基金，3-手动上传
        df_funds = None
        if fund_range_type == 1:  # 1-全部基金 20230413: 去掉限定条件 ListedState=1  添加条件-起始日期不为空
            query = f'''select distinct InnerCode, SecuCode 
                        from {tn_fund_info} 
                        where StartDate is not null
                    '''
            df_funds = pd.read_sql(query, engine_zhijunfund)
            logger.info(f'df_funds: {len(df_funds)}')
            if len(df_funds) == 0:
                result['error_message'] = f'[fund] TaskId {request_id}: fund in {tn_fund_info} not found!'
                write_redis(request_id, 2, result['error_message'])
                return result
        elif fund_range_type == 2:  # 2-自选基金
            # 获取分组
            query = f'''select distinct GroupId 
                        from {tn_fund_select} 
                        where ThemeId='{theme_id}'
                    '''
            df_groups = pd.read_sql(query, engine_jywinnet)
            logger.info(f'df_groups: {len(df_groups)}')
            if len(df_groups) == 0:
                result['error_message'] = f'[fund] TaskId {request_id}: GroupId not found!'
                write_redis(request_id, 2, result['error_message'])
                return result

            group_id = [str(i) for i in df_groups['GroupId'].values]
            group_id = ','.join(group_id)

            # 获取基金
            query = f'''select distinct InnerCode, SecuCode 
                        from {tn_collect_fund} 
                        where user_id={user_id} and group_id in ({group_id})
                    '''
            df_funds = pd.read_sql(query, engine_zhijunfund)
            logger.info(f'df_funds: {len(df_funds)}')
            if len(df_funds) == 0:
                result['error_message'] = f'[fund] TaskId {request_id}: fund in {tn_collect_fund} not found!'
                write_redis(request_id, 2, result['error_message'])
                return result
        elif fund_range_type == 3:  # 3-手动上传
            query = f'''select distinct InnerCode, SecuCode 
                        from {tn_fund_upload} 
                        where ThemeId='{theme_id}'
                    '''
            df_funds = pd.read_sql(query, engine_jywinnet)
            logger.info(f'df_funds: {len(df_funds)}')
            if len(df_funds) == 0:
                result['error_message'] = f'[fund] TaskId {request_id}: InnerCode in {tn_fund_upload} not found!'
                write_redis(request_id, 2, result['error_message'])
                return result
        else:
            logger.error(f'fund_range_type not in (1,2,3)')
            result['error_message'] = f'[fund] TaskId {request_id}: fund_range_type not in (1,2,3)'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 基金数据过滤 ---------------------------------------------------------------------
        # 成立时长筛选 ----------------------------------------
        # 查询成立日期  20221207: 去掉限定条件 ListedState=1
        # 20230609 xss:取转型后的成立日期（对应智君表中的 orig_startdate）
        query = f'''select distinct InnerCode, orig_startdate as StartDate, ChiName, ChiNameAbbr, Size, Manager, MainCode
                    from {tn_fund_info}                 
                '''
        df_funds_start = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_funds_start: {len(df_funds_start)}')
        if len(df_funds_start) == 0:
            result['error_message'] = f'[StartDate] TaskId {request_id}: fund in {tn_fund_info} not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 添加列：成立日期
        df_funds_target = df_funds.join(df_funds_start.set_index('InnerCode')[['StartDate']], on='InnerCode')

        # 计算 截至报告日期-成立日期
        end_date, end_date_latest, rating_end_date_latest = get_end_latest(fund_source_type, if_latest_report, report_year, report_type, engine_jywinnet)
        logger.info(f'end_date: {end_date}  end_date_latest: {end_date_latest}')
        logger.info(f'rating_end_date_latest: {rating_end_date_latest}')

        # 1 转换日期
        df_funds_target['EndDate'] = end_date
        df_funds_target['EndDate'] = pd.to_datetime(df_funds_target['EndDate'], format='%Y-%m-%d')
        # df_funds_target['StartDate'] = df_funds_target['StartDate'].astype('str')
        # df_funds_target['StartDate'] = pd.to_datetime(df_funds_target['StartDate'], format='%Y-%m-%d')

        # 2 计算差值--月数
        df_funds_target['MonthCnt'] = (df_funds_target['EndDate'] - df_funds_target['StartDate'])/np.timedelta64(1, 'M')
        df_funds_target = df_funds_target[~pd.isna(df_funds_target['MonthCnt'])]  # 20230426
        df_funds_target['MonthCnt'] = df_funds_target['MonthCnt'].astype('int')

        # 3 筛选符合条件的
        logger.info(f'month_num: {month_num}  month_num_max: {month_num_max}')
        if date_range_type == 1:  # 基金成立时间范围类型： 1-大于等于，2-小于，3-介于[,)
            df_funds_target = df_funds_target[df_funds_target['MonthCnt'] >= month_num]
            logger.info(f'date_range_type: >=')
        elif date_range_type == 2:
            df_funds_target = df_funds_target[df_funds_target['MonthCnt'] < month_num]
            logger.info(f'date_range_type: <')
        elif date_range_type == 3:
            df_funds_target = df_funds_target[(month_num <= df_funds_target['MonthCnt']) & (df_funds_target['MonthCnt'] < month_num_max)]
            logger.info(f'date_range_type: [,)')
        else:
            logger.error(f'date_range_type not in (1,2,3)')
            result['error_message'] = f'TaskId {request_id}: date_range_type not in (1,2,3)'
            write_redis(request_id, 2, result['error_message'])
            return result

        fund_target_cnt = len(df_funds_target)
        logger.info(f'df_funds_target: {fund_target_cnt}')
        if fund_target_cnt == 0:
            result['error_message'] = f'[fund] TaskId {request_id}: fund_target_cnt = 0'
            write_redis(request_id, 2, result['error_message'])
            return result
        # print(df_funds_target.head())
        del df_funds_target['StartDate']
        del df_funds_target['EndDate']
        del df_funds_target['MonthCnt']

        # 基金类型筛选 ----------------------------------
        type_lst = [int(i) for i in fund_type.split(',')]
        logger.info(f'type_lst: {len(type_lst)} {type_lst[:2]}')
        # 查询基金分类
        query = f'''select distinct a.InnerCode, a.FundType, b.FundTypeName
                    from {tn_fund_typechange} a
                    left join {tn_fund_type} b on a.FundType=b.FundTypeCode
                    where a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}')
                '''
        df_fund_type = pd.read_sql(query, engine_jywinnet)
        logger.info(f'df_fund_type: {len(df_fund_type)}')

        df_funds_target = df_funds_target.join(df_fund_type.set_index('InnerCode'), on='InnerCode')  # 默认左连接
        df_funds_target = df_funds_target[df_funds_target['FundType'].isin(type_lst)]
        fund_target_cnt = len(df_funds_target)
        logger.info(f'[type_filter] df_funds_target: {fund_target_cnt}')
        if len(df_funds_target) == 0:
            result['error_message'] = f'[fund] TaskId {request_id}: after type_filter, fund not found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        # 覆盖率计算 ------------------------------------------------------------------
        coverage_ratio = coverage_ratio / 100  # 此数值要除以100才是比例
        logger.info(f'report_total: {report_total}  report_cnt: {report_cnt}  coverage_ratio: {coverage_ratio}')

        # 获取最近N个报告期-日期：N=report_total
        report_date_lst = get_lastest_report_date(fund_source_type, end_date, report_total)
        # print(report_date_lst)

        # 查询基金重仓股、全持仓
        # 20230609 计算覆盖率时，使用 市值market_value 取代 占比ratio_nv，精确度更高
        def get_query_sql_str(source_type, target_cnt, date_lst):
            report_str = '"' + '","'.join(date_lst) + '"'
            if source_type == 1:  # 1-季报  重仓股
                if target_cnt < 2000:  # 为了提高查询效率，目标基金个数小于某个数时，限定sql查询条件
                    codes = '","'.join(df_funds_target['SecuCode'].values)
                    codes = '"' + codes + '"'
                    query = f'''select SecuCode, stock_innercode, market_value, date_format(report_date, '%%Y-%%m-%%d') as report_date
                                from {tn_fund_keystock} 
                                where info_source = '基金季度报告' and report_date in ({report_str}) and SecuCode in ({codes})
                            '''
                else:
                    query = f'''select SecuCode, stock_innercode, market_value, date_format(report_date, '%%Y-%%m-%%d') as report_date 
                                from {tn_fund_keystock} 
                                where info_source = '基金季度报告' and report_date in ({report_str})
                            '''
            else:  # 全持仓
                if target_cnt < 2000:
                    codes = '","'.join(df_funds_target['SecuCode'].values)
                    codes = '"' + codes + '"'
                    query = f'''select SecuCode, stock_innercode, market_value, date_format(report_date, '%%Y-%%m-%%d') as report_date 
                                from {tn_fund_stockdetail} 
                                where report_date in ({report_str}) and SecuCode in ({codes})
                            '''
                else:
                    query = f'''select SecuCode, stock_innercode, market_value, date_format(report_date, '%%Y-%%m-%%d') as report_date 
                                from {tn_fund_stockdetail} 
                                where report_date in ({report_str})
                            '''
            return query

        query = get_query_sql_str(fund_source_type, fund_target_cnt, report_date_lst)
        df_ratio = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_ratio: {len(df_ratio)}')

        # InnerCode, SecuCode, stock_innercode, market_value, report_date
        df = df_funds_target.join(df_ratio.set_index('SecuCode'), on='SecuCode')
        logger.info(f'[join] df: {len(df)}')

        # 计算某个基金某个报告期的主题覆盖率， df: stock_innercode, market_value
        def compute(df):
            total = sum(df['market_value'].values)

            if stock_range_type == 3:  # 财联社
                # r_d = df.iloc[0]['report_date']  # 获取不到字段
                r_d = df.name[2]  # name 属性为分组字段值，类型为元组 （xx, xx, xx）

                # cfg = df_stocks[(df_stocks['StartDate'] <= r_d) & (df_stocks['ExpireDate'] > r_d)]['StockInnerCode']
                cfg = df_stocks[df_stocks['ExpireDate'] > r_d]['StockInnerCode']  # 20230601 暂不限定成分股纳入日期
            else:
                cfg = df_stocks['StockInnerCode']

            hit_total = sum(df[df['stock_innercode'].isin(cfg)]['market_value'].values)
            result = hit_total / total
            return result

        df = df.groupby(['InnerCode', 'SecuCode', 'report_date']).apply(compute)
        df.name = 'coverage'
        df = df.reset_index()  # series -> dataframe
        logger.info(f'[coverage] df: {len(df)}')
        # print(df.head())
        # print(df[df['InnerCode'] == 456084])
        # print(len(df[df['report_date'] == '2022-09-30']))

        # 统计满足覆盖率指标的报告期个数 ----------------------------------------------
        df = df[df['coverage'] >= coverage_ratio]
        if len(df) == 0:
            logger.info(f'after coverage_filter: no fund found!')
            result['error_message'] = f'TaskId {request_id}: after coverage_filter, no fund found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        logger.info(f'[coverage_filter] df: {len(df)}')
        del df['coverage']
        df = df.groupby(['InnerCode', 'SecuCode']).count().reset_index()
        logger.info(f'[report_cnt] df: {len(df)}')

        df = df[df['report_date'] >= report_cnt]
        fund_target_cnt = len(df)
        if fund_target_cnt == 0:
            logger.info(f'after report_cnt_filter: no fund found!')
            result['error_message'] = f'TaskId {request_id}: after report_cnt_filter, no fund found!'
            write_redis(request_id, 2, result['error_message'])
            return result

        logger.info(f'[report_cnt_filter] df: {fund_target_cnt}')
        del df['report_date']

        # 入库前，查询关联字段 --------------------------------------------------------
        # 增加字段： FundTypeName, FundType
        df = df.join(df_fund_type.set_index('InnerCode'), on='InnerCode')
        df.rename(columns={'FundTypeName': 'ThirdClassType', 'FundType': 'ThirdClassCode'}, inplace=True)

        # 增加字段： StartDate,ChiName,ChiNameAbbr,Size,Manager,MainCode
        df = df.join(df_funds_start.set_index('InnerCode'), on='InnerCode')

        # 增加字段： ManagerCode   20221207: 去掉限定条件 incumbent=1
        query = f'''select distinct manager_name, manager_code, fund_code 
                    from {tn_manager_funds}  
                '''
        df_manager_funds = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_manager_funds: {len(df_manager_funds)}')

        df_manager_funds.rename(columns={'manager_name': 'Manager', 'manager_code': 'ManagerCode', 'fund_code': 'SecuCode'}, inplace=True)

        # 根据基金经理名称，获取基金经理代码： 刘斌 龙昌伦 -> 101001623 101005148
        # 20221213：处理含有英文名称的情况，实现的方案把连续的英文作为一个名称，目前未发现多个英文名的情况，可以满足需求
        def contains_letter(manager):
            res = re.findall(r'[A-Za-z]', manager)
            if len(res):
                return True
            else:
                return False

        def get_letter(manager):
            res = re.findall(r'[A-Za-z ]+', manager)
            names = []
            for i in res:
                if i.strip():
                    names.append(i.strip())
            names.extend(re.sub(r'[A-Za-z ]+', ' ', manager).split())
            return names

        def personal_code(series, df_manager_funds):
            manager = series['Manager']
            secucode = series['SecuCode']

            if pd.isna(manager):
                return ''

            if contains_letter(manager):
                name_lst = get_letter(manager)
            else:
                name_lst = [i for i in manager.strip().split(' ')]

            df_tmp = df_manager_funds[df_manager_funds['SecuCode'] == secucode].to_dict(orient='list')
            d = dict(zip(df_tmp['Manager'], df_tmp['ManagerCode']))
            result = [str(d.get(i)) for i in name_lst]
            result = ' '.join(result).strip()
            return result

        df_tmp = df[['SecuCode', 'Manager']].apply(func=personal_code, args=(df_manager_funds,), axis=1)
        df_tmp.name = 'ManagerCode'

        df_tmp = df_tmp.reset_index()
        df = df.join(df_tmp.set_index('index'))

        # 基金经理 转换为ES存储的格式
        def convert(s):
            m = s['Manager']
            m_c = s['ManagerCode']
            if pd.isna(m):
                return [{'name': None, 'personalCode': None}]

            result = []
            for i, j in zip(m.split(), m_c.split()):
                if j != 'None':
                    result.append({'name': i, 'personalCode': int(j)})
                else:
                    logger.error(f'[Manager:{i}] ManagerCode is {j}')
            return result

        df['ManagerCode'] = df.apply(convert, axis=1)
        df.rename(columns={'ManagerCode': 'ManagerInfo'}, inplace=True)
        df['Manager'] = df.apply(lambda x: '|'.join(x['Manager'].split()) if not pd.isna(x['Manager']) else x['Manager']
                                 , axis=1)

        # 增加字段： 3年评级、5年评级
        # ThreeYearRank, FiveYearRank, ThreeYearRankLatest, FiveYearRankLatest

        query = '''
            select InnerCode, Rank_CompositeRating 
            From %s
            where EndDate='%s' and StatisticInterval=%s and IfEffected = 1
                and Number=(select max(Number) from %s where EndDate='%s' and StatisticInterval=%s and IfEffected = 1)
        '''
        # StatisticInterval  1-一年，2-两年，3-三年，4-五年，5-七年，6-十年
        query_3 = query % (tn_mfe_pubfundratingrank, end_date, 3, tn_mfe_pubfundratingrank, end_date, 3)
        df_rating_3 = pd.read_sql(query_3, engine_jywinnet)
        logger.info(f'df_rating_3: {len(df_rating_3)}')

        query_5 = query % (tn_mfe_pubfundratingrank, end_date, 4, tn_mfe_pubfundratingrank, end_date, 4)
        df_rating_5 = pd.read_sql(query_5, engine_jywinnet)
        logger.info(f'df_rating_5: {len(df_rating_5)}')

        query_3_latest = query % (tn_mfe_pubfundratingrank, rating_end_date_latest, 3,
                                  tn_mfe_pubfundratingrank, rating_end_date_latest, 3)
        df_rating_3_latest = pd.read_sql(query_3_latest, engine_jywinnet)
        query_5_latest = query % (tn_mfe_pubfundratingrank, rating_end_date_latest, 4,
                                  tn_mfe_pubfundratingrank, rating_end_date_latest, 4)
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
        query = f'''select max(end_date) as end_date from {tn_interval_return}'''
        df_tmp = pd.read_sql(query, engine_zhijunfund)
        perform_end_date_latest = df_tmp.loc[0, 'end_date']
        logger.info(f'perform_end_date_latest: {perform_end_date_latest}')

        end_date_t = get_report_trading_day(end_date, engine_jydb)
        logger.info(f'end_date_t: {end_date_t}')

        sql = f'''
                select SecuCode, interval_return_12, interval_return_36, interval_return_60 
                From {tn_interval_return}
                where end_date='%s' 
        '''
        query = sql % (end_date, )
        df_return = pd.read_sql(query, engine_zhijunfund)
        if len(df_return) == 0:
            query = sql % (end_date_t,)
            df_return = pd.read_sql(query, engine_zhijunfund)

        logger.info(f'df_return: {len(df_return)}')
        df = df.join(df_return.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'interval_return_12': 'OneYearIntervalReturn', 'interval_return_36': 'ThreeYearIntervalReturn',
                           'interval_return_60': 'FiveYearIntervalReturn'}, inplace=True)

        query = f'''
                select SecuCode, interval_return_12, interval_return_36, interval_return_60 
                From {tn_interval_return}
                where end_date='{perform_end_date_latest}'
        '''
        df_return_latest = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_return_latest: {len(df_return_latest)}')
        df = df.join(df_return_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'interval_return_12': 'OneYearIntervalReturnLatest', 'interval_return_36': 'ThreeYearIntervalReturnLatest',
                           'interval_return_60': 'FiveYearIntervalReturnLatest'}, inplace=True)

        # 增加字段： 近1年最大回撤、近3年最大回撤、近5年最大回撤、最新-近1年最大回撤、最新-近3年最大回撤、最新-近5年最大回撤
        # OneYearMaxDrawdown, ThreeYearMaxDrawdown, FiveYearMaxDrawdown, OneYearMaxDrawdownLatest
        sql = f'''
                select SecuCode, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
                From {tn_drawdown}
                where end_date='%s' 
        '''
        query = sql % (end_date,)
        df_drawdown = pd.read_sql(query, engine_zhijunfund)

        if len(df_drawdown) == 0:
            query = sql % (end_date_t,)
            df_drawdown = pd.read_sql(query, engine_zhijunfund)

        logger.info(f'df_drawdown: {len(df_drawdown)}')
        df = df.join(df_drawdown.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'maximum_drawdown_12': 'OneYearMaxDrawdown', 'maximum_drawdown_36': 'ThreeYearMaxDrawdown',
                           'maximum_drawdown_60': 'FiveYearMaxDrawdown'}, inplace=True)

        query = f'''
                select SecuCode, maximum_drawdown_12, maximum_drawdown_36, maximum_drawdown_60
                From {tn_drawdown}
                where end_date='{perform_end_date_latest}'
        '''
        df_drawdown_latest = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_drawdown_latest: {len(df_drawdown_latest)}')
        df = df.join(df_drawdown_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'maximum_drawdown_12': 'OneYearMaxDrawdownLatest', 'maximum_drawdown_36': 'ThreeYearMaxDrawdownLatest',
                           'maximum_drawdown_60': 'FiveYearMaxDrawdownLatest'}, inplace=True)

        # 增加字段： 近1年Top10个股集中度、近3年Top10个股集中度  OneYearTop10StockContra、ThreeYearTop10StockContra
        report_date_lst = get_lastest_report_date(1, end_date, 12)  # 获取最近12个季报-日期
        # sql_report_str_1 = '"' + '","'.join(report_date_lst[:4]) + '"'
        sql_report_str_3 = '"' + '","'.join(report_date_lst) + '"'

        # 20230315 maincode为基金主代码，需改为使用主代码关联
        # 20230529 优化数据库查询次数
        # 20230614 个股集中度数据取数 fund_keystock_stats 改为 tn_keystock_concentration
        query = f'''
                    select maincode, concentration, report_date
                    From {tn_keystock_concentration}
                    where report_date in ({sql_report_str_3}) 
                '''
        # df_concentration_3 = pd.read_sql(query, engine_zhijunfund)
        df_concentration_3 = pd.read_sql(query, engine_jywinnet)
        logger.info(f'df_concentration_3: {len(df_concentration_3)}')
        df_concentration_3 = df_concentration_3[df_concentration_3['maincode'].isin(df['MainCode'].values)]
        logger.info(f'[target_fund] df_concentration_3: {len(df_concentration_3)}')

        df_concentration_1 = df_concentration_3[df_concentration_3['report_date'].isin(report_date_lst[:4])]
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
        df.rename(columns={'concentration': 'top10StockContraLatest'}, inplace=True)

        # 增加字段： 近1年平均仓位、近3年平均仓位  OneYearAvgShares, ThreeYearAvgShares
        # 20230530 优化数据库查询次数
        query = f'''
                select SecuCode, ratio_nv, report_date
                From {tn_assetallocation}
                where asset_type='股票' and report_date in ({sql_report_str_3}) 
        '''
        df_asset_3 = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_asset_3: {len(df_asset_3)}')
        df_asset_3 = df_asset_3[df_asset_3['SecuCode'].isin(df['SecuCode'].values)]
        logger.info(f'[target_fund] df_asset_3: {len(df_asset_3)}')

        df_asset_1 = df_asset_3[df_asset_3['report_date'].isin(report_date_lst[:4])]
        logger.info(f'df_asset_1: {len(df_asset_1)}')

        # 20230530 财联社：最新季度股票仓位
        df_asset_latest = df_asset_3[df_asset_3['report_date'] == end_date]
        logger.info(f'df_asset_latest: {len(df_asset_latest)}')

        df_asset_1 = df_asset_1[['SecuCode', 'ratio_nv']]
        df_tmp = df_asset_1.groupby('SecuCode').count()
        df_tmp = df_tmp.reset_index()
        df_tmp.rename(columns={'ratio_nv': 'Cnt'}, inplace=True)
        df_tmp = df_asset_1.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df_tmp = df_tmp[df_tmp['Cnt'] == 4]
        logger.info(f'df_tmp: {len(df_tmp)}')
        df_tmp = df_tmp[['SecuCode', 'ratio_nv']].groupby('SecuCode').agg('mean').reset_index()
        df = df.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'OneYearAvgShares'}, inplace=True)

        df_asset_3 = df_asset_3[['SecuCode', 'ratio_nv']]
        df_tmp = df_asset_3.groupby('SecuCode').count()
        df_tmp = df_tmp.reset_index()
        df_tmp.rename(columns={'ratio_nv': 'Cnt'}, inplace=True)
        df_tmp = df_asset_3.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df_tmp = df_tmp[df_tmp['Cnt'] == 12]
        logger.info(f'df_tmp: {len(df_tmp)}')
        df_tmp = df_tmp[['SecuCode', 'ratio_nv']].groupby('SecuCode').agg('mean').reset_index()
        df = df.join(df_tmp.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'ThreeYearAvgShares'}, inplace=True)

        # 20230530 财联社：最新季度股票仓位
        df_asset_latest = df_asset_latest[['SecuCode', 'ratio_nv']]
        df = df.join(df_asset_latest.set_index('SecuCode'), on='SecuCode')
        df.rename(columns={'ratio_nv': 'sharesLatest'}, inplace=True)

        # 20230530 增加6个字段：近1、3年最高仓位，近1、3年最低仓位，近1、3年仓位调整幅度（最高-最低）
        df_tmp = df_asset_1.groupby('SecuCode').max()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'sharesMax1Y'})

        df_tmp = df_asset_1.groupby('SecuCode').min()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'sharesMin1Y'})

        df_tmp = df_asset_3.groupby('SecuCode').max()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'sharesMax3Y'})

        df_tmp = df_asset_3.groupby('SecuCode').min()
        df = df.join(df_tmp, on='SecuCode')
        df = df.rename(columns={'ratio_nv': 'sharesMin3Y'})

        df['sharesChange1Y'] = df['sharesMax1Y'] - df['sharesMin1Y']
        df['sharesChange3Y'] = df['sharesMax3Y'] - df['sharesMin3Y']

        # 增加字段： 是否为主代码 FundMainCode  1-是，0-非
        df['FundMainCode'] = np.where(df['SecuCode'] == df['MainCode'], 1, 0)
        del df['MainCode']

        # 增加字段： 近1年主题股覆盖率、近3年主题股覆盖率  OneYearThemeCoverage  ThreeYearThemeCoverage
        # 首先，计算主题基金-覆盖率表
        df_cover = df[['InnerCode','SecuCode','ChiNameAbbr']]

        # 20230411 覆盖率字段采用从截止报告期往前推 end_date_latest 改为 end_date
        if fund_source_type == 1:
            report_date_lst = get_lastest_report_date(1, end_date, 12)
        else:
            report_date_lst = get_lastest_report_date(2, end_date, 6)
        query = get_query_sql_str(fund_source_type, fund_target_cnt, report_date_lst)
        # SecuCode, stock_innercode, market_value, report_date
        df_ratio = pd.read_sql(query, engine_zhijunfund)
        logger.info(f'df_ratio: {len(df_ratio)}')

        df_cover = df_cover.join(df_ratio.set_index('SecuCode'), on='SecuCode')
        # 20230606 基于compute方法的实现，report_date 需放在第3个字段的位置
        df_cover = df_cover.groupby(['InnerCode', 'SecuCode', 'report_date', 'ChiNameAbbr']).apply(compute)
        df_cover.name = 'coverage'
        df_cover = df_cover.reset_index()  # series -> dataframe
        logger.info(f'[coverage] df_cover: {len(df_cover)}')

        # 20230303 如果期数不够，需填充空值
        fund_list = list(set(df_cover['InnerCode']))
        index = pd.MultiIndex.from_product([fund_list, report_date_lst], names=['InnerCode', 'report_date'])
        df_cross_fill = pd.DataFrame(index=index).reset_index()
        df_tmp = df_cover[['InnerCode', 'SecuCode', 'ChiNameAbbr']].drop_duplicates()
        df_cross_fill = df_cross_fill.join(df_tmp.set_index('InnerCode'), on='InnerCode')
        # logger.info(f'df_cross_fill2: {df_cross_fill.head(20)}')
        logger.info(f'df_cross_fill: {len(df_cross_fill)}')
        df_cover = df_cross_fill.join(df_cover[['InnerCode', 'report_date','coverage']]
                                      .set_index(['InnerCode', 'report_date']), on=['InnerCode', 'report_date'])
        logger.info(f'[fill] df_cover: {len(df_cover)}')
        # 行转列
        df_cover = df_cover.sort_values(by=['InnerCode', 'report_date'], ascending=True)
        df_cover = df_cover.set_index(['InnerCode', 'SecuCode', 'ChiNameAbbr', 'report_date'])['coverage'].unstack()\
            .rename_axis(columns=None).reset_index()
        # logger.info(f'df_cover: {df_cover}')
        if fund_source_type == 1:
            df_cover.columns = ['InnerCode', 'SecuCode', 'ChiNameAbbr', 'Value12', 'Value11', 'Value10', 'Value9',
                                'Value8', 'Value7', 'Value6', 'Value5', 'Value4', 'Value3', 'Value2', 'Value1']
        else:
            df_cover.columns = ['InnerCode', 'SecuCode', 'ChiNameAbbr', 'Value6', 'Value5', 'Value4', 'Value3', 'Value2', 'Value1']

        # LastOneYearAvg    # LastTwoYearAvg    # LastThreeYearAvg
        def compute_mean(s, n_year):
            v_cnt = n_year*4 if fund_source_type == 1 else n_year*2
            v_lst = []
            for i in s.index:
                if i.startswith('Value'):
                    v_lst.append(i)

            if len(v_lst) < v_cnt:
                return None

            value_lst = []
            for i in range(1, v_cnt+1):
                value_lst.append(s[f'Value{i}'])
            return np.mean(value_lst)

        df_cover['LastOneYearAvg'] = df_cover.apply(compute_mean, args=(1,), axis=1)
        df_cover['LastTwoYearAvg'] = df_cover.apply(compute_mean, args=(2,), axis=1)
        df_cover['LastThreeYearAvg'] = df_cover.apply(compute_mean, args=(3,), axis=1)

        df_cover['ReportType'] = fund_source_type
        # df_cover['LatestReportDate'] = end_date_latest
        df_cover['EndDate'] = end_date  # 20230418
        df_cover['ThemeId'] = theme_id

        # -----------------------
        # 20230529 增加字段：最新报告期主题覆盖率
        df = df.join(df_cover[['InnerCode', 'LastOneYearAvg', 'LastThreeYearAvg', 'Value1']].set_index('InnerCode'), on='InnerCode')
        df = df.rename(columns={'LastOneYearAvg': 'OneYearThemeCoverage', 'LastThreeYearAvg': 'ThreeYearThemeCoverage', 'Value1': 'coverageLatest'})
        df['ThemeId'] = theme_id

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
        fn_1 = ['OneYearIntervalReturn', 'OneYearMaxDrawdown', 'OneYearThemeCoverage','OneYearTop10StockContra',
                'OneYearAvgShares', 'sharesChange1Y', 'sharesMax1Y', 'sharesMin1Y']
        fn_3 = ['ThreeYearRank', 'ThreeYearIntervalReturn', 'ThreeYearMaxDrawdown', 'ThreeYearThemeCoverage',
                'ThreeYearTop10StockContra', 'ThreeYearAvgShares', 'sharesChange3Y', 'sharesMax3Y', 'sharesMin3Y']
        fn_5 = ['FiveYearRank', 'FiveYearIntervalReturn', 'FiveYearMaxDrawdown']
        for i in fn_1:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 1 else None, axis=1)
        for i in fn_3:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 3 else None, axis=1)
        for i in fn_5:
            df[i] = df.apply(lambda x: x[i] if x['YearCnt'] >= 5 else None, axis=1)
        del df['YearCnt']

        # 首字母改为小写，后端需求
        df_c = [c[0].lower() + c[1:] for c in df.columns]
        df.rename(columns=dict(zip(df.columns, df_c)), inplace=True)
        df_cover_c = [c[0].lower() + c[1:] for c in df_cover.columns]
        df_cover.rename(columns=dict(zip(df_cover.columns, df_cover_c)), inplace=True)

        # ---------------------------------------------------------------
        # print(df_cover)
        # print(df)

        # 入库 ES ---------------------------------------------------------------------
        write_es(es, df, es_index_fundresult)
        write_es(es, df_cover, es_index_coverratio)

        # 状态信息入库 Redis --------------------------------------------------
        write_redis(request_id, 0, '成功')

        # 20230420 主题基金规模和数量统计，集成调用方法 theme_size_cnt_st
        if stock_range_type != 3:  # 过滤掉 财联社主题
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


# ES测试 ----------------
def es_test():
    # es = Elasticsearch(hosts='http://10.4.2.88:9200', http_auth=('elastic', 'shzqjunkjkajqw186'))
    es = Elasticsearch(hosts='elastic:shzqjunkjkajqw186@10.4.2.88:9200')

    # es.indices.refresh(index="shzq-test")
    # res = es.indices.delete(index="shzq_themefund_fundresult")
    # res = es.get(index="shzq-test", id=1)
    # print(res)

    # doc = {
    #     'author': 'kimchy',
    #     'text': 'Elasticsearch: cool.',
    #     'lsy': [{'1':'2', '3':'4'}]
    # }
    # res = es.index(index="shzq-test", body=doc, id=2)
    # print(res)
    # es.indices.refresh(index="shzq-test")
    # res = es.get(index="shzq-test", id=2)
    # print(res)

    # es.indices.refresh(index="shzq-test")

    # res = es.search(index="shzq_themefund_fundresult", body={"query": {"match_all": {}}})
    # print(res)
    #
    # res = es.search(index="shzq_themefund_coverratio", body={"query": {"match_all": {}}})
    # print(res)
    res = es.get(index="shzq_themefund_coverratio", id='047aaceeb67643f5b1d9cf96dfb85737457704')
    print(res)
    # print("Got %d Hits:" % res['hits']['total']['value'])
    # for hit in res['hits']['hits']:
    #     print(hit['_id'])
    #     print("%(author)s: %(text)s" % hit["_source"])

    # for index in es.indices.get('*'):
    #     print(index)


if __name__ == '__main__':
    theme_coverage('aaaaaceeb67643f5b1d9cf96dfbbbbbb')
    # for i in ['3a01e3dc70eb40bb9326b05f620c2c42', 'aa6549e937b348e88537bb4396a17a42', 'e402b77f8e43426dbcefdac324661388']: #
    #     theme_coverage(i)
    # es_test()
