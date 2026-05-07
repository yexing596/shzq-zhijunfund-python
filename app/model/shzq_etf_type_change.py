#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.model.shzq_etf_size_share import etf_size_share_trend_his
from app.model.shzq_etf_segment import shzq_etf_segment_his
from app.common.log import logger
from app.utils import DbUtil

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 20231024 ETF分类需求-SP6
# 20231130 包括两个接口：历史重算程序 shzq_etf_type_change_his + 日频更新机制 shzq_etf_type_change_daily
# 更新频率：日频增量更新（每日运行历史结果，与数据库最新Version的数据进行对比，进行数据库的增删改）
# 更新频率：月频（老数据 IfEffected设为0，新数据的Version和跟踪指数分类表版本一致） SHZQ_ETFType_TracedIndex每月变更时运行
# 输入：SHZQ_ETFType SHZQ_ETFType_TracedIndex
#      jydb：QT_TradingDayNew MF_FundArchives MF_InvestTargetCriterion SecuMain
# 写入： SHZQ_ETFTypeChange


tn_output = 'SHZQ_ETFTypeChange'
tn_trace_index = 'SHZQ_ETFType_TracedIndex'

today = datetime.date.today().strftime("%Y-%m-%d")


def update_db(df_update, engine):
    # InnerCode,TypeCodeLevel1,TypeCodeLevel2,TypeCodeLevel3,IndustryCodeLevel1,IndustryCodeLevel2,IndustryCodeLevel3
    # RegionCode, StartDate,EndDate,IfEffected
    df_update = df_update.reset_index(drop=True)
    if len(df_update) > 0:
        sql_f = f'''update {tn_output} set TypeCodeLevel1=%s, TypeCodeLevel2=%s, TypeCodeLevel3=%s, 
                            IndustryCodeLevel1=%s, IndustryCodeLevel2=%s, IndustryCodeLevel3=%s, 
                            RegionCode=%s, EndDate='%s'
                  where InnerCode=%s and StartDate='%s' and IfLatest=1
        '''
        fields = ['TypeCodeLevel1', 'TypeCodeLevel2', 'TypeCodeLevel3',
                  'IndustryCodeLevel1', 'IndustryCodeLevel2', 'IndustryCodeLevel3',
                  'RegionCode', 'EndDate', 'InnerCode', 'StartDate']
        with engine.connect() as conn:
            for idx, r in df_update[fields].iterrows():
                sql = sql_f % tuple(r)
                sql = sql.replace("'None'", 'null').replace("nan", 'null').replace("'NaT'", 'null')
                if idx == 0:
                    logger.info(sql)
                conn.execute(sql)

    else:
        logger.info(f'no updated_data')


def insert_db(df_result, version, engine):

    df_result['Version'] = version
    df_result['IfLatest'] = 1

    df_result = set_effected(df_result)

    df_result.to_sql(tn_output, engine, if_exists='append', index=False)
    logger.info(f'insert_db done')


def delete_db(df_del, engine):
    df_del = df_del.reset_index(drop=True)
    sql_f = f'''delete from {tn_output} where IfLatest=1 and InnerCode=%s and StartDate='%s'  '''
    with engine.connect() as conn:
        for idx, r in df_del.iterrows():
            sql = sql_f % tuple(r)
            sql = sql.replace("'None'", 'null').replace("nan", 'null').replace("'NaT'", 'null')
            if idx == 0:
                logger.info(sql)
            conn.execute(sql)


# 20240304 删除发行失败的基金
def delete_db_failed(engine, df_failed):
    if len(df_failed) > 0:
        fund_lst = str(tuple(df_failed['InnerCode'])).replace(',)', ')')
        sql = f'''delete from {tn_output} where IfLatest=1 and InnerCode in {fund_lst}  '''
        with engine.connect() as conn:
            conn.execute(sql)
            logger.info(f'[issue_failed] delete done')
    else:
        logger.info(f'no issue_failed fund')


# 更新数据库中 IfEffected 字段
def update_db_ifeffected(version, engine):
    sql = f'''update {tn_output} set IfEffected=0 
              where Version={version} and EndDate <= '{today}'
    '''
    with engine.connect() as conn:
        conn.execute(sql)
    logger.info(f'update_db_ifeffected done')


# 20240304 获取发行失败的基金
def get_issue_failed(engine):
    tn = 'jydb.MF_IssueAndListing'
    sql = f'''select InnerCode 
              from {tn}
              where IssueState=6 and FundType=4
    '''
    df_failed = pd.read_sql(sql, engine)
    df_failed = df_failed.drop_duplicates()
    logger.info(f'df_failed: {len(df_failed)}')
    return df_failed


def get_old_data(engine):
    sql = f'''select InnerCode, TypeCodeLevel1, TypeCodeLevel2, TypeCodeLevel3, IndustryCodeLevel1, IndustryCodeLevel2,
                    IndustryCodeLevel3, RegionCode, StartDate, EndDate, Version
              from {tn_output} 
              where IfLatest=1
    '''
    df_old = pd.read_sql(sql, engine)
    df_old = df_old.drop_duplicates()
    logger.info(f'df_old: {len(df_old)}')

    version = df_old['Version'].drop_duplicates().tolist()[0]
    del df_old['Version']
    logger.info(f'version: {version}')
    logger.info(df_old.head(3))

    return df_old, version


# 对比新老数据，生产新增或修改的操作数据
def compare_db(df, df_old, df_failed):
    # df_result: ['InnerCode', 'TypeCodeLevel1', 'TypeCodeLevel2', 'TypeCodeLevel3', 'IndustryCodeLevel1',
    #             'IndustryCodeLevel2', 'IndustryCodeLevel3', 'RegionCode', 'StartDate', 'EndDate']

    key_fields = ['InnerCode', 'StartDate']
    df_old_k = df_old[key_fields].drop_duplicates()
    df_k = df[key_fields].drop_duplicates()
    logger.info(f'df_old_k: {len(df_old_k)}')
    logger.info(f'df_k: {len(df_k)}')

    # 新增部分
    logger.info(f'insert -------------------------')
    df_insert = pd.merge(df_k, df_old_k, how='outer', indicator=True).loc[lambda x: x['_merge'] == 'left_only']
    df_insert = df_insert.drop('_merge', axis=1)
    logger.info(f'[key] df_insert: {len(df_insert)}')

    df_insert = df_insert.join(df.set_index(key_fields), on=key_fields)
    logger.info(f'df_insert: {len(df_insert)}')
    if len(df_insert) > 0:
        # 20240305 删除发行失败的基金
        if len(df_failed) > 0:
            df_insert = df_insert[~df_insert['InnerCode'].isin(df_failed['InnerCode'])]

    logger.info(f'[db] df_insert: {len(df_insert)}')
    logger.info(df_insert.head(3))

    # 删除
    logger.info(f'delete -------------------------')
    df_del = pd.merge(df_old_k, df_k, how='outer', indicator=True).loc[lambda x: x['_merge'] == 'left_only']
    df_del = df_del.drop('_merge', axis=1)
    logger.info(f'df_del: {len(df_del)}')
    logger.info(f'df_del: {df_del}')

    # 更新
    logger.info(f'update -------------------------')
    df_intersection = pd.merge(df_old_k, df_k, how='inner')
    df = df_intersection.join(df.set_index(key_fields), on=key_fields)
    df_old = df_intersection.join(df_old.set_index(key_fields), on=key_fields)
    logger.info(f'df: {len(df)}  [should be equal]  df_old: {len(df_old)}')

    # 对于分类字段发生变化的记录， 进行更新
    df = df.sort_values(by=key_fields).reset_index(drop=True)
    df_old = df_old.sort_values(by=key_fields).reset_index(drop=True)

    # 元素比较的字段如果有空值，会认为是不同的，所以需要填充空值
    v = {'TypeCodeLevel1': '空', 'TypeCodeLevel2': '空', 'TypeCodeLevel3': '空', 'IndustryCodeLevel1': '空',
         'IndustryCodeLevel2': '空', 'IndustryCodeLevel3': '空', 'RegionCode': '空', 'EndDate': '空'}
    df1 = df.fillna(value=v)
    df2 = df_old.fillna(value=v)

    df_diff = df1.ne(df2)  # 元素比较
    # logger.info(f'df_diff: {df_diff.head(3)}')
    # logger.info(f'df: {df.head(3)}')
    # logger.info(f'df_old: {df_old.head(3)}')

    df_update = df[df_diff.any(axis=1)]  # 有变化的
    logger.info(f'df_update: {len(df_update)}')

    # 对于分类字段无变化的记录，只更新IfEffected字段（取决于EndDate与今天的前后关系）
    df_same = df[~df_diff.any(axis=1)]  # 无变化的
    logger.info(f'df_same: {len(df_same)}')

    return df_insert, df_update, df_del


# 接口-增量更新 -----------------------------------------------------------------------
def shzq_etf_type_change_daily():
    try:
        engine = DbUtil.get_engine('jywinnet')

        # 获取历史数据-重新计算 -----------------------------
        df_etf_type = get_etf_type(engine)  # 分类常量表
        df_index_type = get_index_type(engine)  # 跟踪指数分类表

        df_fund_etf = get_fund_etf_his(engine)  # InnerCode, StartDate, EndDate, MF_FundArchives字段
        df_etf_index = get_etf_index_his(engine, df_fund_etf)  # InnerCode, StartDate, EndDate, IndexCode

        df_stock = etf_stock_his(df_etf_type, df_index_type, df_fund_etf, df_etf_index)  # 股票
        df_bond = etf_his('债券ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_goods = etf_his('商品ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_qdii = etf_his('跨境ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_monetary = etf_monetary_his(df_etf_type, df_fund_etf)

        # 合并
        df_result = pd.concat([df_stock, df_bond, df_goods, df_qdii, df_monetary], ignore_index=True)
        logger.info(f'df_result: {len(df_result)}')
        del df_result['IndexCode']

        # 入库前合并时间段
        df_result = combine_period(df_result)

        # 查询数据库数据，用于对比 ------------------------------
        df_old, version = get_old_data(engine)

        df_failed = get_issue_failed(engine)

        # 对比 -------------------------------------------------
        df_insert, df_update, df_del = compare_db(df_result, df_old, df_failed)

        # 数据库操作
        logger.info(f'db_operation ---------------------')
        insert_db(df_insert, version, engine)  # 插入
        update_db(df_update, engine)           # 更新
        update_db_ifeffected(version, engine)
        delete_db(df_del, engine)              # 删除
        delete_db_failed(engine, df_failed)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


# 历史部分 ---------------------------------------------------------------------------------
def run_check(engine):
    run_flag = False

    sql = f'''select Version from {tn_output} where IfLatest=1'''
    df = pd.read_sql(sql, engine)
    version_eft = df['Version'].tolist()
    if len(version_eft) == 0:
        version_eft = 0
    else:
        version_eft = version_eft[0]

    sql = f'''select Version from {tn_trace_index} where IfLatest=1'''
    df = pd.read_sql(sql, engine)
    version_trace = df['Version'].tolist()[0]

    logger.info(f'version_eft: {version_eft}  version_trace: {version_trace}')
    if version_trace > version_eft:
        run_flag = True

    return run_flag


# ETF基金-历史 jydb.MF_FundArchivesAttach  TypeCode=14 and DataCode=4
def get_fund_etf_his(engine):
    table_name = 'jydb.MF_FundArchivesAttach'
    sql = f'''select InnerCode, StartDate, EndDate
              from {table_name} 
              where TypeCode=14 and DataCode=4
    '''
    df_fund_etf = pd.read_sql(sql, engine)
    df_fund_etf = df_fund_etf.drop_duplicates()
    logger.info(f'df_fund_etf: {len(df_fund_etf)}')

    df_tmp = get_fund_etf(engine)
    logger.info(f'[MF_FundArchives] fund_etf: {len(df_tmp)}')

    # 增加当前ETF基金的字段，用于判断常规一级分类
    df_fund_etf = df_fund_etf.join(df_tmp.set_index('InnerCode'), on='InnerCode')

    return df_fund_etf


# ETF基金：JYDB.MF_FundArchives.Type=4
def get_fund_etf(engine):
    table_name = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, ExApplyingCode, FundNature, InvestmentType, InvestStyle, FundTypeCode
              from {table_name} 
              where Type=4
    '''
    df_fund_etf = pd.read_sql(sql, engine)
    df_fund_etf = df_fund_etf.drop_duplicates()
    logger.info(f'df_fund_etf: {len(df_fund_etf)}')
    return df_fund_etf


# 基金名称
def get_fund_name(df_stock):
    code_lst = str(tuple(df_stock['InnerCode'].drop_duplicates())).replace(',)', ')')

    engine = DbUtil.get_engine('jywinnet')
    table_name = 'jydb.SecuMain'
    sql = f'''select InnerCode, ChiName
              from {table_name} 
              where InnerCode in {code_lst}
    '''
    df_fund_name = pd.read_sql(sql, engine)
    df_fund_name = df_fund_name.drop_duplicates()
    logger.info(f'df_fund_name: {len(df_fund_name)}')
    return df_fund_name


# ETF分类常量表
def get_etf_type(engine):
    table_name = 'SHZQ_ETFType'
    sql = f'''select TypeCode, TypeName, Level
              from {table_name} where IfLatest=1 and IfEffected=1
    '''
    df_etf_type = pd.read_sql(sql, engine)
    df_etf_type = df_etf_type.drop_duplicates()
    logger.info(f'df_etf_type: {len(df_etf_type)}')
    return df_etf_type


# ETF跟踪指数分类表
def get_index_type(engine):
    sql = f'''select IndexCode,IndexName,TypeCodeLevel1,TypeCodeLevel2,TypeCodeLevel3,
                IndustryCodeLevel1,IndustryCodeLevel2,IndustryCodeLevel3,IndustryTheme,RegionCode,Version
              from {tn_trace_index} where IfLatest=1
    '''
    df_index_type = pd.read_sql(sql, engine)
    df_index_type = df_index_type.drop_duplicates()
    logger.info(f'df_index_type: {len(df_index_type)}')
    return df_index_type


# 合并日期区间
def combine(df, start_name, end_name):
    df_tmp = df.sort_values(by=start_name)
    merged = [(df_tmp[start_name].iloc[0], df_tmp[end_name].iloc[0])]
    for i in range(1, len(df_tmp)):
        start = df_tmp[start_name].iloc[i]
        end = df_tmp[end_name].iloc[i]
        if start == merged[-1][1]:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))

    merged_df = pd.DataFrame(merged, columns=[start_name, end_name])
    return merged_df


# 跟踪指数-历史
def get_etf_index_his(engine, df_fund_etf):
    # 查询跟踪指数内码
    table_name = 'jydb.MF_InvestTargetCriterion'
    fund_tuple = str(tuple(df_fund_etf['InnerCode'].drop_duplicates()))
    sql = f'''select InnerCode, TracedIndexCode, ExecuteDate, CancelDate
              from {table_name} 
              where InnerCode in {fund_tuple} and InvestTarget=90
    '''
    df_index_traced = pd.read_sql(sql, engine)
    df_index_traced = df_index_traced.drop_duplicates()
    logger.info(f'df_index_traced: {len(df_index_traced)}')

    # 合并时间段: 同一个跟踪指数，如果时间段连续则合并
    df_index_traced = df_index_traced.groupby(['InnerCode', 'TracedIndexCode'])\
        .apply(combine, start_name='ExecuteDate', end_name='CancelDate').reset_index()
    # logger.info(f'df_index_traced: {df_index_traced.columns}')
    logger.info(f'[combine] df_index_traced: {len(df_index_traced)}')

    # 查询跟踪指数代码
    table_name = 'jydb.SecuMain'
    index_tuple = str(tuple(df_index_traced['TracedIndexCode'].drop_duplicates()))
    sql = f'''select InnerCode as TracedIndexCode, SecuCode as IndexCode
              from {table_name} 
              where InnerCode in {index_tuple}
    '''
    df_index_secucode = pd.read_sql(sql, engine)
    df_index_secucode = df_index_secucode.drop_duplicates()
    logger.info(f'df_index_secucode: {len(df_index_secucode)}')

    # InnerCode, StartDate, EndDate, TracedIndexCode, ExecuteDate, CancelDate, IndexCode
    df = df_fund_etf[['InnerCode', 'StartDate', 'EndDate']]\
        .join(df_index_traced.set_index('InnerCode'), on='InnerCode')\
        .join(df_index_secucode.set_index('TracedIndexCode'), on='TracedIndexCode')
    logger.info(f'df: {len(df)}')
    # logger.info(df.head(3))

    # 设置起止日期 --------------------------------------------
    # 取日期区间的交集
    def process_date(s):
        s_res = None
        if s['StartDate'] >= s['CancelDate'] or s['ExecuteDate'] >= s['EndDate']:  # 不存在交集
            pass
        else:
            if pd.isna(s['StartDate']):
                s['StartDate'] = s['ExecuteDate']
            else:
                s['StartDate'] = max(s['StartDate'], s['ExecuteDate'])

            if pd.isna(s['EndDate']):
                s['EndDate'] = s['CancelDate']
            elif pd.isna(s['CancelDate']):
                pass
            else:
                s['EndDate'] = min(s['EndDate'], s['CancelDate'])
            s_res = s[['InnerCode', 'StartDate', 'EndDate', 'IndexCode']]
        return s_res

    df = df.apply(process_date, axis=1)
    logger.info(f'[date_cross] df: {len(df)}')

    # 20231123：起始日期为空或者小于等于 MF_IssueAndListing.EstablishmentDate时，
    # 改为取 MF_IssueAndListing中的 ISNULL(ProspectusIssuedDate,InitialInfoPublDate)
    table_name = 'jydb.MF_IssueAndListing'
    code_tuple = str(tuple(df['InnerCode'].drop_duplicates()))
    sql = f'''select InnerCode, EstablishmentDate, IFNULL(ProspectusIssuedDate, InitialInfoPublDate) as Date
                  from {table_name} 
                  where InnerCode in {code_tuple}
        '''
    df_d = pd.read_sql(sql, engine)
    df_d = df_d.drop_duplicates()
    logger.info(f'MF_IssueAndListing: {len(df_d)}')

    df = df.join(df_d.set_index('InnerCode'), on='InnerCode')
    logger.info(f'StartDate is null: {len(df[df["StartDate"].isnull()])}')
    logger.info(f'StartDate <= EstablishmentDate: {len(df[df["StartDate"]<=df["EstablishmentDate"]])}')
    df['StartDate'] = df.apply(lambda x: x['Date'] if pd.isna(x['StartDate']) or x['StartDate'] <= x['EstablishmentDate']
                                                    else x['StartDate'], axis=1)

    logger.info(df.head(2))

    return df


# 分类：股票 ETF--历史  (与非历史方法的不同之处：多两个字段 StartDate, EndDate)
# 20231102 删除 是否增强ETF 字段
def etf_stock_his(df_etf_type, df_index_type, df_fund_etf, df_etf_index):
    logger.info(f'etf_stock ----------------------')
    name_level1 = '股票ETF'
    df_fund_etf = df_fund_etf[['InnerCode', 'SecuCode', 'ExApplyingCode', 'FundNature',
                               'InvestmentType', 'InvestStyle', 'FundTypeCode']].drop_duplicates()
    # df_etf_type: TypeCode, TypeName, Level
    # df_index_type: IndexCode,IndexName,TypeCodeLevel1,TypeCodeLevel2,TypeCodeLevel3,
    #                IndustryCodeLevel1,IndustryCodeLevel2,IndustryCodeLevel3,IndustryTheme,RegionCode
    # df_fund_etf: InnerCode, SecuCode, ExApplyingCode, FundNature, InvestmentType, InvestStyle, FundTypeCode
    # df_etf_index: InnerCode, StartDate, EndDate, IndexCode

    # 增强型ETF识别
    df_enhanced = df_fund_etf[(df_fund_etf['InvestmentType'] == 8) &
                              (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode'])]
    # logger.info(f'df_enhanced: {df_enhanced.head(3)}')
    df_enhanced = df_enhanced[['InnerCode']].drop_duplicates()
    logger.info(f'df_enhanced: {len(df_enhanced)}')

    # 普通股票ETF识别  FundTypeCode 1105-债券型，1109-货币型  InvestStyle 94-商品-贵金属，95-商品-其它  FundNature 2-QDII基金
    df_normal = df_fund_etf[(df_fund_etf['InvestmentType'] == 7) &
                            (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode']) &
                            ~(df_fund_etf['FundTypeCode'].isin([1105, 1109])) &
                            ~(df_fund_etf['InvestStyle'].isin([94, 95])) &
                            (df_fund_etf['FundNature'] != 2)]
    # logger.info(f'df_normal: {df_normal.head(3)}')
    df_normal = df_normal[['InnerCode']].drop_duplicates()
    logger.info(f'df_normal: {len(df_normal)}')

    # 合并两部分  InnerCode
    df_stock = pd.concat([df_enhanced, df_normal], ignore_index=True)
    logger.info(f'df_stock: {len(df_stock)}')

    # 增加分类字段
    code_level1 = df_etf_type[df_etf_type['TypeName'] == name_level1]['TypeCode'].tolist()[-1]
    logger.info(f'code_level1: {code_level1}')
    df_stock['TypeCodeLevel1'] = code_level1

    df_index_type = df_index_type[['IndexCode','TypeCodeLevel2','TypeCodeLevel3',
                                   'IndustryCodeLevel1','IndustryCodeLevel2','IndustryCodeLevel3','RegionCode']]
    # 与非历史方法的不同之处：含两个字段 StartDate, EndDate
    df_stock = df_stock.join(df_etf_index.set_index('InnerCode'), on='InnerCode')\
        .join(df_index_type.set_index('IndexCode'), on='IndexCode')

    other = df_etf_type[(df_etf_type['TypeName'] == '其他') &
                        (df_etf_type['TypeCode'].astype(str).str.startswith(f'{code_level1}'))]['TypeCode'].tolist()[-1]
    logger.info(f'other_level2: {other}')
    df_stock = df_stock.fillna(value={'TypeCodeLevel2': other})

    # 如果是普通股票ETF，并且跟踪指数为跨境ETF,则一级分类改为跨境ETF
    name_level1 = '跨境ETF'
    code_level1 = df_etf_type[df_etf_type['TypeName'] == name_level1]['TypeCode'].tolist()[-1]
    logger.info(f'name_level1: {name_level1}  code_level1: {code_level1}')
    df_stock.loc[df_stock['InnerCode'].isin(df_normal['InnerCode']) &
                 (df_stock['TypeCodeLevel2'].astype(str).str.startswith(f'{code_level1}')), 'TypeCodeLevel1'] = code_level1

    # 20240304 股票ETF中如果基金名称中含‘增强’两个字，则分类归为：股票ETF-风格策略-指数增强
    df_fund_name = get_fund_name(df_stock)
    df_stock = df_stock.join(df_fund_name.set_index('InnerCode'), on='InnerCode')
    # logger.info(f'df_stock: {len(df_stock[df_stock["TypeCodeLevel3"]==101001010])}')

    level1 = df_etf_type[df_etf_type['TypeName'] == '股票ETF']['TypeCode'].tolist()[-1]
    level2 = df_etf_type[(df_etf_type['TypeName'] == '风格策略') &
                         (df_etf_type['TypeCode'].astype(str).str.startswith(str(level1)))]['TypeCode'].tolist()[-1]
    level3 = df_etf_type[(df_etf_type['TypeName'] == '指数增强') &
                         (df_etf_type['TypeCode'].astype(str).str.startswith(str(level2)))]['TypeCode'].tolist()[-1]
    logger.info(f'[指数增强] level1: {level1}  level2: {level2}  level3: {level3}')
    df_stock['TypeCodeLevel2'] = df_stock.apply(lambda x:
                                                level2 if x['TypeCodeLevel1'] == level1 and '增强' in x['ChiName']
                                                else x['TypeCodeLevel2'], axis=1)
    df_stock['TypeCodeLevel3'] = df_stock.apply(lambda x:
                                                level3 if x['TypeCodeLevel1'] == level1 and '增强' in x['ChiName']
                                                else x['TypeCodeLevel3'], axis=1)

    # logger.info(f'df_stock: {len(df_stock[df_stock["TypeCodeLevel3"] == 101001010])}')
    del df_stock['ChiName']

    return df_stock


# 分类：债券ETF、商品ETF、跨境ETF -- 历史部分  (含两个字段 StartDate, EndDate)
def etf_his(name_level1, df_etf_type, df_index_type, df_fund_etf, df_etf_index):
    logger.info(f'{name_level1} ----------------------')
    df = None
    df_fund_etf = df_fund_etf[['InnerCode', 'SecuCode', 'ExApplyingCode', 'FundNature',
                               'InvestmentType', 'InvestStyle', 'FundTypeCode']].drop_duplicates()

    if name_level1 == '债券ETF':
        # 债券ETF识别  FundTypeCode 1105-债券型
        df = df_fund_etf[(df_fund_etf['FundTypeCode'] == 1105) &
                         (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode'])]
    elif name_level1 == '商品ETF':
        # 商品ETF识别  InvestStyle 94-商品-贵金属，95-商品-其它
        df = df_fund_etf[(df_fund_etf['InvestStyle'].isin([94, 95])) &
                         (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode'])]
    elif name_level1 == '跨境ETF':
        # 跨境ETF识别  FundNature 2-QDII基金
        df = df_fund_etf[(df_fund_etf['FundNature'] == 2) &
                         (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode'])]

    # logger.info(f'df: {df.head(3)}')
    df = df[['InnerCode']]
    logger.info(f'df: {len(df)}')

    # 增加分类字段
    code_level1 = df_etf_type[df_etf_type['TypeName'] == name_level1]['TypeCode'].tolist()[-1]
    logger.info(f'code_level1: {code_level1}')
    df['TypeCodeLevel1'] = code_level1

    df_index_type = df_index_type[['IndexCode', 'TypeCodeLevel2', 'TypeCodeLevel3',
                                   'IndustryCodeLevel1', 'IndustryCodeLevel2', 'IndustryCodeLevel3', 'RegionCode']]
    df = df.join(df_etf_index.set_index('InnerCode'), on='InnerCode') \
        .join(df_index_type.set_index('IndexCode'), on='IndexCode')

    other = df_etf_type[(df_etf_type['TypeName'] == '其他') &
                        (df_etf_type['TypeCode'].astype(str).str.startswith(f'{code_level1}'))]['TypeCode'].tolist()[-1]
    logger.info(f'other_level2: {other}')
    df = df.fillna(value={'TypeCodeLevel2': other})

    return df


# 分类：货币ETF -- 历史部分
def etf_monetary_his(df_etf_type, df_fund_etf):
    logger.info(f'etf_monetary --------------------')
    name_level1 = '货币ETF'
    # FundTypeCode 1109-货币型
    df_monetary = df_fund_etf[(df_fund_etf['FundTypeCode'] == 1109) &
                              (df_fund_etf['ExApplyingCode'] == df_fund_etf['SecuCode'])]
    # logger.info(f'df_monetary: {df_monetary.head(3)}')
    df_monetary = df_monetary[['InnerCode','StartDate', 'EndDate']]
    logger.info(f'df_monetary: {len(df_monetary)}')

    # 增加分类字段: 货币ETF只有常规一级分类
    code_level1 = df_etf_type[df_etf_type['TypeName'] == name_level1]['TypeCode'].tolist()[-1]
    logger.info(f'code_level1: {code_level1}')
    df_monetary['TypeCodeLevel1'] = code_level1

    return df_monetary


def set_effected(df_result):
    today = datetime.date.today().strftime('%Y-%m-%d')
    logger.info(f'today: {today}')
    df_result['IfEffected'] = np.where(df_result['EndDate'].isnull() | (df_result['EndDate'] > today), 1, 0)
    return df_result


def combine_period(df_result):
    # logger.info(df_result.head(3))
    fields = ['InnerCode', 'TypeCodeLevel1', 'TypeCodeLevel2', 'TypeCodeLevel3',
              'IndustryCodeLevel1', 'IndustryCodeLevel2', 'IndustryCodeLevel3', 'RegionCode']

    # groupby的字段如果有空值，会删除，所以需要填充空值，算完后再替换回来
    v = {'TypeCodeLevel1': '空', 'TypeCodeLevel2': '空', 'TypeCodeLevel3': '空',
         'IndustryCodeLevel1': '空', 'IndustryCodeLevel2': '空', 'IndustryCodeLevel3': '空', 'RegionCode': '空'}
    df_result = df_result.fillna(value=v)
    df_result = df_result.groupby(fields).apply(combine, start_name='StartDate', end_name='EndDate')
    df_result = df_result.reset_index()
    df_result = df_result[fields + ['StartDate', 'EndDate']]

    df_result = df_result.replace({'空': None})

    logger.info(f'[combine] df_result: {len(df_result)}')
    logger.info(df_result.head(3))

    return df_result


# 更新数据库 老数据 IfEffected=0  版本和跟踪指数分类表的数据版本保持一致
# 20231128 增加字段：是否最新版本 IfLatest
def update_db_his(df_result, data_version, engine):
    # InnerCode,TypeCodeLevel1,TypeCodeLevel2,TypeCodeLevel3,IndustryCodeLevel1,IndustryCodeLevel2,IndustryCodeLevel3
    # RegionCode, StartDate,EndDate,IfEffected,Version

    new_cnt = len(df_result)
    logger.info(f'new_cnt: {new_cnt}')

    if new_cnt > 0:
        with engine.connect() as conn:
            # 更新老数据 IfEffected=0 IfLatest=0
            sql = f'update {tn_output} set IfEffected=0, IfLatest=0'
            conn.execute(sql)
            logger.info(f'[IfEffected|IfLatest] update done')

        df_result = set_effected(df_result)  # 设置字段 IfEffected

        df_result['Version'] = data_version  # 版本和跟踪指数分类表的数据版本保持一致
        df_result['IfLatest'] = 1

        df_result.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# 接口-计算历史数据、并update数据库 ----------------------------------------------------------------------
# 历史部分的常规一级分类，因MF_FundArchives不含历史数据，则假设历史数据的这两个字段未发生变化，直接根据当前字段值来判断
# 20240229 该接口由定时任务手动触发 改为 后端调用接口（必须返回字典类型）
def shzq_etf_type_change_his():
    result = {}  # 必须返回字典类型

    try:
        engine = DbUtil.get_engine('jywinnet')
        flag = run_check(engine)
        if not flag:
            logger.info(f'run_flag = false')
            return result

        df_etf_type = get_etf_type(engine)  # 分类常量表
        df_index_type = get_index_type(engine)  # 跟踪指数分类表
        data_version = df_index_type['Version'].tolist()[0]
        logger.info(f'data_version: {data_version}')

        df_fund_etf = get_fund_etf_his(engine)  # InnerCode, StartDate, EndDate, MF_FundArchives字段
        df_etf_index = get_etf_index_his(engine, df_fund_etf)  # InnerCode, StartDate, EndDate, IndexCode

        df_stock = etf_stock_his(df_etf_type, df_index_type, df_fund_etf, df_etf_index)  # 股票
        df_bond = etf_his('债券ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_goods = etf_his('商品ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_qdii = etf_his('跨境ETF', df_etf_type, df_index_type, df_fund_etf, df_etf_index)
        df_monetary = etf_monetary_his(df_etf_type, df_fund_etf)

        # 合并
        df_result = pd.concat([df_stock, df_bond, df_goods, df_qdii, df_monetary], ignore_index=True)
        logger.info(f'df_result: {len(df_result)}')
        del df_result['IndexCode']

        # 入库前合并时间段
        df_result = combine_period(df_result)

        # 更新数据库
        update_db_his(df_result, data_version, engine)
        logger.info(f'shzq_etf_type_change_his finish')

        df_failed = get_issue_failed(engine)
        delete_db_failed(engine, df_failed)

        # 20240513 SP9 同步更新重算ETF规模份额趋势、ETF概览细分
        etf_size_share_trend_his()
        shzq_etf_segment_his()

    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(error_msg)
        result['error_message'] = f'shzq_etf_type_change_his: Exception {e}'

    return result


if __name__ == '__main__':
    shzq_etf_type_change_daily()
    # shzq_etf_type_change_his()
