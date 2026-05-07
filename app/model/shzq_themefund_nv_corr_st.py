#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230801
@author: lsy
"""
import pandas as pd
import traceback
from app.utils import DbUtil
from app.common.log import logger
from shzq_themefund_nv_corr import get_lastest_report_date
from shzq_themefund_corr4tech import judge_corr4single_mf

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 财联社板块指数-主题基金池（净值拟合版）
# 执行时间： 季度后第1个工作日早8：30（单期-季度批量执行完成后）
# 功能：EndDate对应SHZQ_ThemeFund_NVCorr最新日期
# 读取SHZQ_ThemeFund_NVCorr数据，计算后插入数据库之前，删除同EndDate的老数据
# --------------------------------------------------------------------------------------
# mysql结果表
tn_corr_st = 'SHZQ_ThemeFund_NVCorrST'  # 区间统计

# 输入表
tn_corr = 'SHZQ_ThemeFund_NVCorr'       # 单期（含季度和近半年）


# 读取单期数据
def read_data(engine, theme_lst):

    # 查询近3年的数据
    sql = f'''select max(EndDate) as EndDate from {tn_corr}
    '''
    df_tmp = pd.read_sql(sql, engine)
    end_date_max = df_tmp.iloc[0, 0]
    logger.info(f'end_date_max: {end_date_max} {type(end_date_max)}')
    end_date_max = str(end_date_max)[:10]
    logger.info(f'end_date_max: {end_date_max}')

    date_lst = get_lastest_report_date(1, end_date_max, 12)
    date_3y = date_lst[-1]
    date_1y = date_lst[3]
    logger.info(f'date_1y: {date_1y}')
    logger.info(f'date_3y: {date_3y}')

    if theme_lst is None:
        sql = f'''select ThemeId, EndDate, InnerCode, Correlation, PCorrelation, Correlation6M, PCorrelation6M
                  from {tn_corr}
                  where EndDate>='{date_3y}'
        '''
    else:
        code_lst = str(tuple(theme_lst)).replace(',)', ')')
        sql = f'''select ThemeId, EndDate, InnerCode, Correlation, PCorrelation, Correlation6M, PCorrelation6M
                  from {tn_corr}
                  where EndDate>='{date_3y}' and ThemeId in {code_lst}
        '''
    df_corr = pd.read_sql(sql, engine)
    logger.info(f'df_corr: {len(df_corr)}')
    logger.info(f'should be 12: {len(df_corr["EndDate"].drop_duplicates())}')

    return df_corr, end_date_max, date_1y


# 计算相关系数
def compute_st(df_corr, end_date_max, date_1y):

    field_dict = {0: ['Correlation3Y', 'PCorrelation3Y', 'CorrelationLevel3Y'],
                  1: ['Correlation1Y', 'PCorrelation1Y', 'CorrelationLevel1Y'],
                  2: ['CorrelationLevel6M']
                  }

    # 相关度字典
    corr_dict = {'高度相关': 1, '次高度相关': 2, '低相关': 3, '数据不足': 4}

    def calc(df, cal_rg):
        # cal_rg: 0 近3年  1 近1年  2 近半年
        if cal_rg in (0, 1):
            corr_s = df['Correlation'].tolist()
            pcorr_s = df['PCorrelation'].tolist()
            [rs_corr,avg_corr,min_corr,maxrg_corr,avg_pcorr] = judge_corr4single_mf(corr_s, pcorr_s, cal_rg)
            rs_corr = corr_dict.get(rs_corr)
            return pd.Series([avg_corr, avg_pcorr, rs_corr], index=field_dict.get(cal_rg))
        else:
            corr_s = df['Correlation6M'].tolist()
            pcorr_s = df['PCorrelation6M'].tolist()
            [rs_corr] = judge_corr4single_mf(corr_s, pcorr_s, cal_rg)
            rs_corr = corr_dict.get(rs_corr)
            return pd.Series([rs_corr], index=field_dict.get(cal_rg))

    # 近3年的字段 Correlation3Y  PCorrelation3Y  CorrelationLevel3Y
    df = df_corr.groupby(['ThemeId', 'InnerCode']).apply(calc, cal_rg=0).reset_index()

    # 近1年的字段 Correlation1Y  PCorrelation1Y  CorrelationLevel1Y
    df_1y = df_corr[df_corr['EndDate'] >= date_1y].groupby(['ThemeId', 'InnerCode']).apply(calc, cal_rg=1)
    df = df.join(df_1y, on=['ThemeId', 'InnerCode'])

    df_6m = df_corr[df_corr['EndDate'] >= end_date_max].groupby(['ThemeId', 'InnerCode']).apply(calc, cal_rg=2)
    df = df.join(df_6m, on=['ThemeId', 'InnerCode'])

    return df


def write_db(df, end_date_max, theme_lst):
    logger.info(f'[{tn_corr_st}] start write_db -----------')
    engine = DbUtil.get_engine('jywinnet')

    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除EndDate对应的旧数据
        if theme_lst is None:
            sql_del = f'''delete from {tn_corr_st} where EndDate='{end_date_max}' '''
            with engine.connect() as conn:
                conn.execute(sql_del)
            logger.info(f'old_data delete done: {end_date_max}')

        # 入库
        df.to_sql(tn_corr_st, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# s_platecode 参数仅对每日增量板块有效
def main(engine, theme_lst=None):
    logger.info(f'theme_nv_corr_st -------------------------')
    # 读取日收益率
    df_corr, end_date_max, date_1y = read_data(engine, theme_lst)

    # 计算
    df = compute_st(df_corr, end_date_max, date_1y)

    df['EndDate'] = end_date_max
    logger.info(f'df: {len(df)}')
    logger.info(df.sample(5))

    # 入库
    write_db(df, end_date_max, theme_lst)


# 主方法
def theme_nv_corr_st():

    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')
    try:
        main(engine)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    theme_nv_corr_st()
