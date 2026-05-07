#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from itertools import product

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)

# 20250530 指数专区--收益率相关系数、自定义指数收益相关系数


def write_db(df):
    table_name = 'SHZQ_Index_CorrelCoeffi'
    n = len(df)
    logger.info(f'SHZQ_Index_CorrelCoeffi df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_Index_CorrelCoeffi delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_Index_CorrelCoeffi new_data write done')
    else:
        logger.info(f'SHZQ_Index_CorrelCoeffi no new_data')


def index_correlcoeffi_cal(df1, df2):
    df1['end_date'] = pd.to_datetime(df1['end_date'])
    df2['end_date'] = pd.to_datetime(df2['end_date'])
    df1['Year'] = df1['end_date'].dt.year
    df2['Year'] = df2['end_date'].dt.year

    codes1 = df1['IndexInnerCode'].unique()
    codes2 = df2['IndexInnerCode'].unique()
    all_combinations = list(product(codes1, codes2))

    max_dates_df1 = (df1.groupby(['IndexInnerCode', 'Year'])['end_date']
                     .max()
                     .reset_index()
                     .rename(columns={'end_date': 'EndDate'}))
    logger.info(max_dates_df1)

    results = []

    for code1, code2 in all_combinations:
        logger.info(code1)
        logger.info(code2)

        # 获取两个代码的数据
        df1_sub = df1[df1['IndexInnerCode'] == code1].copy()
        df2_sub = df2[df2['IndexInnerCode'] == code2].copy()

        # 合并数据（内连接，确保日期匹配）
        merged = pd.merge(
            df1_sub[['end_date', 'Year', 'growth_rate']],
            df2_sub[['end_date', 'growth_rate']],
            on='end_date',
            suffixes=('_1', '_2')
        )

        if not merged.empty:
            # 按年份分组计算相关系数
            corr_by_year = merged.groupby('Year')[['growth_rate_1', 'growth_rate_2']].corr().unstack().iloc[:, 1]
            yearly_corr = corr_by_year.reset_index(name='CorrelCoeffi')

            # 添加代码信息
            yearly_corr['IndexInnerCode_1'] = code1
            yearly_corr['IndexInnerCode_2'] = code2

            # 获取当前code1每年的最大日期
            code1_max_dates = max_dates_df1[max_dates_df1['IndexInnerCode'] == code1][['Year', 'EndDate']]

            # 合并最大日期信息
            yearly_corr = pd.merge(
                yearly_corr,
                code1_max_dates,
                on='Year',
                how='left'
            )

            results.append(yearly_corr)

    final_result = pd.concat(results, ignore_index=True)

    # 筛选有效结果并排序
    final_result = final_result.dropna(subset=['CorrelCoeffi'])
    final_result = final_result.sort_values(['Year', 'IndexInnerCode_1', 'IndexInnerCode_2']).reset_index(drop=True)
    final_result = final_result[['Year', 'EndDate', 'IndexInnerCode_1', 'IndexInnerCode_2', 'CorrelCoeffi']]

    return final_result


def shzq_index_correlcoeffi():
    logger.info(f'shzq_index_correlcoeffi ------------------------------------------------')

    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
    (select b.IndexInnerCode,a.end_date,a.growth_rate from zhijunfund.index_daily_quote a
    join jywinnet.SHZQ_IndexType_TracedIndex b
    on a.index_code = b.IndexCode and b.IfLatest = 1
    where a.end_date >= (CONCAT(YEAR(CURDATE()) - 11, '-01-01')) 
    order by b.IndexInnerCode,a.end_date desc)
    union
    (select b.InnerCode IndexInnerCode,a.end_date,a.growth_rate from zhijunfund.index_daily_quote a
    join jydb.SecuMain b on a.index_code = b.SecuCode
    where a.end_date >= (CONCAT(YEAR(CURDATE()) - 11, '-01-01')) and
    a.index_code in (select IndexCode from SHZQ_IndexSample_CC)
    order by b.InnerCode,a.end_date desc)
    """
    df1 = pd.read_sql(sql, engine)

    sql = f"""
    select b.InnerCode IndexInnerCode,a.end_date,a.growth_rate from zhijunfund.index_daily_quote a
    join jydb.SecuMain b on a.index_code = b.SecuCode
    where a.end_date >= (CONCAT(YEAR(CURDATE()) - 11, '-01-01')) and
    a.index_code in (select IndexCode from SHZQ_IndexSample_CC)
    order by b.InnerCode,a.end_date desc
    """
    df2 = pd.read_sql(sql, engine)

    final_result = index_correlcoeffi_cal(df1, df2)
    final_result = final_result[final_result['IndexInnerCode_1'] != final_result['IndexInnerCode_2']]

    run_day = str(datetime.date.today())
    logger.info(f'run_day: {run_day}')

    try:
        write_db(final_result)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


def get_ci_correlcoeffi(request_id, type, index_id):
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""
    select index_id IndexInnerCode,end_date,growth_rate from SHZQ_CustomIndex_NV 
    where end_date >= (CONCAT(YEAR(CURDATE()) - 11, '-01-01')) and index_id = '{index_id}'
    order by index_id,end_date desc
    """
    df1 = pd.read_sql(sql, engine)

    sql = f"""
    select b.InnerCode IndexInnerCode,a.end_date,a.growth_rate from zhijunfund.index_daily_quote a
    join jydb.SecuMain b on a.index_code = b.SecuCode
    where a.end_date >= (date_format(date_sub(CURDATE(), interval 11 year), '%%Y-01-01')) and
    a.index_code in (select IndexCode from SHZQ_IndexSample_CC)
    order by b.InnerCode,a.end_date desc
    """
    df2 = pd.read_sql(sql, engine)

    index_name = pd.read_sql("""
    select InnerCode,SecuCode,SecuAbbr from jydb.SecuMain 
    where InnerCode in (select IndexInnerCode from SHZQ_IndexSample_CC)
    """, engine)

    order = pd.read_sql("""
    select IndexInnerCode,OrderTag from SHZQ_IndexSample_CC
    """, engine)

    result = index_correlcoeffi_cal(df1, df2)
    result = pd.merge(result, index_name, left_on='IndexInnerCode_2', right_on='InnerCode', how='left')
    result = pd.merge(result, order, left_on='InnerCode', right_on='IndexInnerCode', how='left')\
        .sort_values(['OrderTag', 'Year'], ascending=[True, False])
    result = result.drop(columns=['InnerCode', 'IndexInnerCode', 'OrderTag']).reset_index(drop=True)

    return result


if __name__ == '__main__':
    shzq_index_correlcoeffi()
    # df = get_ci_correlcoeffi("request_id", "type", "CI900000694")
    # logger.info(df)