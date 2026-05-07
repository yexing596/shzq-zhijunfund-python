#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230727
@author: lsy
"""
import pandas as pd
import numpy as np
import datetime
import traceback
from app.utils import DbUtil
from app.common.log import logger
from shzq_themefund_nv_corr import get_lastest_report_date, main as corr_main
from shzq_themefund_nv_corr_st import main as corr_st_main

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 财联社板块指数-主题基金池（净值拟合版）
# 执行时间： 每日检查财联社板块是否有新增，如有新增，补充计算。具体运行时间在季度运行之前，如早上7点

# --------------------------------------------------------------------------------------
# mysql结果表
tn_corr = 'SHZQ_ThemeFund_NVCorr'       # 单期（含季度和近半年）
tn_corr_st = 'SHZQ_ThemeFund_NVCorrST'  # 区间统计

tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表


# 检查是否有新增板块
def check_daily(engine):
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    logger.info(f'run_day: {run_day_str}')

    # 查询结果表中的已有主题
    sql = f'''select distinct ThemeId, EndDate
              from {tn_corr}
              where EndDate = (select max(EndDate) from {tn_corr})
    '''
    df_corr = pd.read_sql(sql, engine)
    logger.info(f'df_corr: {len(df_corr)}')

    end_date = df_corr.loc[0, 'EndDate']

    # 查询基础表中的主题
    sql = f'''select distinct ThemeId, PlateCode
              from {tn_basic_info}
              where ThemeSource=2 
    '''
    df_theme = pd.read_sql(sql, engine)
    logger.info(f'df_theme: {len(df_theme)}')

    new_theme_lst = list(set(df_theme['ThemeId']) - set(df_corr['ThemeId']))
    s_platecode = None
    if len(new_theme_lst) > 0:
        flag = True
        s_platecode = df_theme[df_theme['ThemeId'].isin(new_theme_lst)]['PlateCode']
        if s_platecode.count() == 0:
            flag = False
            logger.info(f'plate_code not valid')

    return flag, s_platecode, new_theme_lst, end_date


def main(engine, end_date, s_platecode, new_theme_lst):
    end_lst = get_lastest_report_date(1, end_date, 12)

    # 循环运行单期数据
    for end in end_lst[::-1]:
        corr_main(engine, end, s_platecode)

    # 计算区间数据
    corr_st_main(engine, new_theme_lst)


# 主方法
def theme_nv_daily():
    logger.info(f'theme_nv_daily --------------------------------------------')
    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    flag, s_platecode, new_theme_lst, end_date = check_daily(engine)
    logger.info(f'flag: {flag}  end_date: {end_date}')
    logger.info(f's_platecode: {len(s_platecode)}  {s_platecode.head(3)}')

    if flag:
        try:
            main(engine, end_date, s_platecode, new_theme_lst)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())
    else:
        logger.info(f'no new_theme')


if __name__ == '__main__':
    theme_nv_daily()
