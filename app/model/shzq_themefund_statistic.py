#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230411
@author: lsy
"""

import pandas as pd
import numpy as np
import json
from app.utils import DbUtil
from app.common.log import logger
from .shzq_themefund_utils import get_stocks, get_funds, filter_duration, filter_fundtype, filter_cover

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 主题基金评价-主题基金-规模和数量统计
# --------------------------------------------------------------------------------------
# jywinnet table
tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表
tn_stock_select = 'SHZQ_ThemeFund_StockPoolSelect'  # 主题基金-自选指数
tn_stock_upload = 'SHZQ_ThemeFund_StockPoolUpload'  # 主题基金-上传成分股表
tn_fund_select = 'SHZQ_ThemeFund_FundPoolSelect'  # 主题基金-自选基金
tn_fund_upload = 'SHZQ_ThemeFund_FundPoolUpload'  # 主题基金-上传基金池表
tn_fund_type = 'MFE_FundTypeChangeII'

# jydb table
tn_index_component = 'LC_IndexComponent'  # 指数成份
tn_index_component_hk = 'HK_IndexComponent'  # 港股指数成份

# zhijunfund table
tn_fund_info = 'fund_information'
tn_collect_fund = 'collect_fund'
tn_fund_keystock = 'fund_keystock'
tn_fund_stockdetail = 'fund_stockdetail'
tn_fund_size = 'fund_size'


# 获取 end_max 近十年的年度截止日期(季报截止日)
def get_end_date_10(end_max):
    end_date_lst = [end_max]
    year = int(end_max[:4])
    for i in range(1, 10):
        end_date_lst.append(str(year-i)+'-12-31')

    return end_date_lst


# 获取最近N个报告期日期 --覆盖率计算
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
        if '03-31' in end_date:
            result = [str(int(end_date[:4])-1) + '-12-31']
        elif '09-30' in end_date:
            result = [end_date[:4] + '-06-30']
        else:
            result = [end_date]

        for i in range(n-1):
            last_date = result[-1]
            end_year = int(last_date[:4])
            end_m_d = last_date[4:]
            if end_m_d == '-06-30':
                end_year = end_year-1
            result.append(str(end_year) + report_dict.get(end_m_d))

    return result


# 根据TaskID,获取mysql中有效的主题数据
def get_theme_info(task_id, engine_jywinnet):
    query = f'''select TaskId, UserId, ThemeId, StockRangeType, FundRangeType, 
                    FilterFundTypeList, FundStartDateRangeType, FundStartDateMonthNum, FundStartDateMonthNumMax,
                    FundSourceReportType, IfLatestEndReport, EndReportYear, EndReportType,
                    CoverRatioLatelyNum, CoverRatioLeastNum, CoverRatioLeastRatio
                from {tn_basic_info} 
                where IfEffected=1 and TaskId='{task_id}'
            '''
    df_theme_info = pd.read_sql(query, engine_jywinnet)
    # logger.info(f'df_theme_info: {len(df_theme_info)}')
    return df_theme_info


# # 获取mysql中所有有效的主题数据
# def get_theme_info(theme_id=None):
#     query = f'''select TaskId, UserId, ThemeId, StockRangeType, FundRangeType,
#                     FilterFundTypeList, FundStartDateRangeType, FundStartDateMonthNum, FundStartDateMonthNumMax,
#                     FundSourceReportType, IfLatestEndReport, EndReportYear, EndReportType,
#                     CoverRatioLatelyNum, CoverRatioLeastNum, CoverRatioLeastRatio
#                 from {tn_basic_info}
#                 where IfEffected=1
#             '''
#     if theme_id:
#         query = query + f" and ThemeId='{theme_id}'"
#     df_theme_info = pd.read_sql(query, engine_jywinnet)
#     # logger.info(f'df_theme_info: {len(df_theme_info)}')
#     return df_theme_info

# 通过查表的方式，获取最新报告期日期
def get_end_latest(fund_source_type, engine_jywinnet):
    table_name = 'SHZQ_ThemeFund_ReportDate'
    sql = f'''select ReportType, max(ReportDate) as ReportDate 
              from {table_name}
              group by ReportType
    '''
    df_end_latest = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'df_end_latest: {len(df_end_latest)}')
    end_latest = df_end_latest[df_end_latest['ReportType'] == fund_source_type]['ReportDate'].iloc[0]
    end_latest = str(end_latest)
    return end_latest


# 获取基金规模数据
def get_fund_size(compute_type, fund_source_type, engine_jywinnet, engine_zhijunfund):
    # # 获取规模表中最新的季度日期
    # query = f'''select left(max(report_date), 10) as report_date
    #             from {tn_fund_size}
    #             where right(left(report_date, 10), 5) in ("03-31", "06-30", "09-30", "12-31")
    #         '''
    # df_end_max = pd.read_sql(query, engine_zhijunfund)
    # end_max = df_end_max.loc[0, 'report_date']
    # logger.info(f'[fund_size] end_max: {end_max}')

    # 20230718 最新日期获取逻辑同主题基金，从SHZQ_ThemeFund_ReportDate中查询
    end_max = get_end_latest(fund_source_type, engine_jywinnet)
    logger.info(f'[fund_size] end_max: {end_max}')

    end_date_lst = []
    if compute_type == 1:
        # 获取近十年的年度最新季报截止日
        end_date_lst = get_end_date_10(end_max)
    elif compute_type == 2:
        end_date_lst = [end_max]  # 最新季度日期

    ed_str = '"' + '","'.join(end_date_lst) + '"'
    query = f'''select secucode, left(report_date, 10) as report_date, size
                from {tn_fund_size} 
                where report_date in ({ed_str})
            '''
    df_fund_size = pd.read_sql(query, engine_zhijunfund)
    # logger.info(f'df_fund_size: {len(df_fund_size)}')
    return df_fund_size, end_date_lst


# 获取主题对应年度的基金，逻辑同 shzq_themefund.py
def get_theme_fund(row, ed, engine_zhijunfund, engine_jywinnet, engine_jydb):
    end_date = ed
    user_id = row['UserId']
    theme_id = row['ThemeId']
    logger.info(f'theme_id: {theme_id}  end_date: {end_date}')

    stock_range_type = row['StockRangeType']
    fund_range_type = row['FundRangeType']

    fund_type = row['FilterFundTypeList']  # 基金类型
    date_range_type = row['FundStartDateRangeType']  # 基金成立时间范围类型： 1-大于等于，2-小于，3-介于[,)
    month_num = row['FundStartDateMonthNum']  # 月份数
    month_num_max = row['FundStartDateMonthNumMax']  # 月份数，当范围类型为 3-介于 时有效
    fund_source_type = row['FundSourceReportType']  # 数据来源： 1-季报，2-年报/半年报
    if_standard_theme = row['IfStandardTheme']

    # report_total = row['CoverRatioLatelyNum']  # 主题覆盖率-最近报告期数
    # report_cnt = row['CoverRatioLeastNum']  # 主题覆盖率-最少报告期数
    # coverage_ratio = row['CoverRatioLeastRatio']  # 主题覆盖率-最小覆盖率  此数值要除以100才是比例
    coverage_ratio = json.loads(row['CoverRatio'])
    plate_id = row['PlateId']  # 仅财联社有值

    # 获取主题成分股 --------------------------------------------------------
    df_stocks = get_stocks(stock_range_type, theme_id, plate_id, engine_jywinnet, engine_jydb)
    logger.info(f'df_stocks: {len(df_stocks)}')
    if len(df_stocks) == 0:
        return None

    # 获取基金数据 --------------------------------------------------------
    df_funds = get_funds(fund_range_type, theme_id, user_id, engine_jywinnet, engine_zhijunfund)
    logger.info(f'df_funds: {len(df_funds)}')
    if len(df_funds) == 0:
        return None

    # 基金数据过滤 ---------------------------------------------------------------------
    # 成立时长筛选 ----------------------------------------
    df_funds_target, _ = filter_duration(df_funds, date_range_type, month_num, month_num_max, end_date, engine_zhijunfund)
    fund_target_cnt = len(df_funds_target)
    logger.info(f'df_funds_target: {fund_target_cnt}')
    if fund_target_cnt == 0:
        return None

    del df_funds_target['StartDate']
    del df_funds_target['EndDate']
    del df_funds_target['MonthCnt']

    # 基金类型筛选 ----------------------------------
    df_funds_target, _ = filter_fundtype(end_date, df_funds_target, if_standard_theme, fund_source_type, fund_type,
                                      engine_jywinnet, engine_zhijunfund)
    logger.info(f'[type_filter] df_funds_target: {len(df_funds_target)}')
    if len(df_funds_target) == 0:
        return None

    # 覆盖率计算 ------------------------------------------------------------------
    df, _, _, _, _ = filter_cover(end_date, None, coverage_ratio, stock_range_type, fund_source_type, df_stocks,
                      df_funds_target, engine_jydb, True)
    return df


# 规模和数量统计 -----------------------------------------------------------
def size_cnt_st(df_theme_info, df_fund_size, end_date_lst, engine_zhijunfund, engine_jywinnet, engine_jydb):
    result = []
    # 获取主题每个年度对应的基金
    for idx, row in df_theme_info.iterrows():
        theme_id = row['ThemeId']
        for ed in end_date_lst:
            df_theme_fund = get_theme_fund(row, ed, engine_zhijunfund, engine_jywinnet, engine_jydb)  # InnerCode, SecuCode
            if df_theme_fund is None or len(df_theme_fund) == 0:
                cnt = 0
                size = 0
            else:
                cnt = df_theme_fund['InnerCode'].count()  # 统计数量
                size = df_theme_fund.join(df_fund_size[df_fund_size['report_date'] == ed].set_index('secucode'),
                                             on='SecuCode')['size'].sum()  # 统计规模
            result.append([theme_id, ed, cnt, size])
    logger.info(f'result: {len(result)}')

    df_result = pd.DataFrame(data=result, columns=['ThemeId', 'EndDate', 'FundCnt', 'FundSize'])
    logger.info(f'df_result: {len(df_result)}')

    # 替换日期
    end_max = max(end_date_lst)
    new_end = end_max[:4] + '-12-31'
    if end_max != new_end:
        df_result = df_result.replace({'EndDate': {end_max: new_end}})

    logger.info(df_result.head())
    return df_result


# # 入库mysql(插入前清空老数据)
# def write_db(df_result):
#     logger.info(f'write_db -------------------')
#     table_name = 'SHZQ_ThemeFund_SizeCntST'
#     new_cnt = len(df_result)
#     logger.info(f'new_cnt: {new_cnt}')
#
#     # 查询老数据的数量
#     result = conn_jywinnet.execute(f'select count(*) as cnt from {table_name}')
#     old_cnt = [row['cnt'] for row in result][0]
#     logger.info(f'old_cnt: {old_cnt}')
#
#     # 新数据有一定的数量，则清空再插入
#     if new_cnt > old_cnt / 2:
#         conn_jywinnet.execute(f'truncate table {table_name}')
#         df_result.to_sql(table_name, conn_jywinnet, if_exists='append', index=False)
#         logger.info(f'write done')
#         # 查询新数据的数量
#         result = conn_jywinnet.execute(f'select count(*) as cnt from {table_name}')
#         db_cnt = [row['cnt'] for row in result][0]
#         logger.info(f'[after insert] db_cnt: {db_cnt}')
#     else:
#         logger.info(f'please check the cnt of new data, truncate manually if there are no issues and then run again.')


# # 全量统计：定时任务调用，每年调用一次 -------------------------------------------
# def batch_size_cnt_st():
#     try:
#         # 获取mysql中所有有效的主题数据
#         df_theme_info = get_theme_info()
#         logger.info(f'df_theme_info: {len(df_theme_info)}')
#
#         # 获取近十年的年度截止日期
#         end_date_lst = get_end_date_10()
#
#         # 获取近十年基金规模数据
#         df_fund_size = get_fund_size(end_date_lst)
#         logger.info(f'df_fund_size: {len(df_fund_size)}')
#
#         # 规模和数量统计
#         df_result = size_cnt_st(df_theme_info, df_fund_size, end_date_lst)
#
#         # 入库
#         write_db(df_result)
#
#         logger.info(f'process done')
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.error(error_msg)


# 入库mysql(插入前清空老数据)
def write_db(df_result, engine_jywinnet):
    logger.info(f'write_db -------------------')
    table_name = 'SHZQ_ThemeFund_SizeCntST'
    theme_id = df_result.loc[0, 'ThemeId']
    end_lst = df_result['EndDate'].tolist()

    # delete
    ed_str = '"' + '","'.join(end_lst) + '"'

    # cursor = conn_jywinnet.cursor()
    # cursor.execute(f'delete from {table_name} where ThemeId="{theme_id}" and EndDate in ({ed_str})')
    # cursor.close()

    with engine_jywinnet.connect() as conn:
        conn.execute(f'delete from {table_name} where ThemeId="{theme_id}" and EndDate in ({ed_str})')

    # insert
    df_result.to_sql(table_name, engine_jywinnet, if_exists='append', index=False)


# 20230420 集成到 覆盖率接口/更新接口 中调用 -------------------------------------------------------
def theme_size_cnt_st(compute_type, df_theme_info):
    # compute_type: 1-all (近十年)  2-latest (近一年)
    # 获取近十年/近一年的基金规模数据

    engine_jywinnet = DbUtil.get_engine('jywinnet')
    engine_zhijunfund = DbUtil.get_engine('zhijunfund')
    engine_jydb = DbUtil.get_engine('jydb')

    fund_source_type = df_theme_info.loc[0, 'FundSourceReportType']

    logger.info(f'compute_type: {compute_type}')
    df_fund_size, end_date_lst = get_fund_size(compute_type, fund_source_type, engine_jywinnet, engine_zhijunfund)
    logger.info(f'df_fund_size: {len(df_fund_size)}')
    # 规模和数量统计
    df_result = size_cnt_st(df_theme_info, df_fund_size, end_date_lst, engine_zhijunfund, engine_jywinnet, engine_jydb)

    # 入库
    if len(df_result) > 0:
        write_db(df_result, engine_jywinnet)
        logger.info(f'write_db done')


if __name__ == '__main__':
    # batch_size_cnt_st()
    task_id = ''
    # compute_type = 1
    # theme_size_cnt_st(task_id, compute_type)
