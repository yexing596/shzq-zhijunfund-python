#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230522 基金榜单-基金公司评价榜-五星基金公司
# 更新频率： 每季度最新基金公司评级数据上传发布库后更新（一般在季度结束后25个工作日内）； 所有数据截至评级日期；
# 范围：不限

# 检查是否满足运行要求: 一般在季度结束后25个工作日内，每日检查评级表是否更新，如果更新并且目标表里没有当期数据，则运行
def check_run(engine):
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month < 4:
        report_date = str(year - 1) + '-12-31'
        # report_date_last = str(year-1) + '-09-30'
    elif month < 7:
        report_date = str(year) + '-03-31'
        # report_date_last = str(year - 1) + '-12-31'
    elif month < 10:
        report_date = str(year) + '-06-30'
        # report_date_last = str(year) + '-03-31'
    else:
        report_date = str(year) + '-09-30'
        # report_date_last = str(year) + '-06-30'

    table_name = 'SHZQ_CLS_BD_FiveStarCompany'
    sql = f'''select count(*) as cnt from {table_name} where EndDate='{report_date}'
    '''
    df = pd.read_sql(sql, engine)
    cnt_target = df.iloc[0]['cnt']

    table_name = 'SHZQ_PubCompRating'
    sql = f'''select count(*) as cnt from {table_name} where EndDate='{report_date}' 
    '''
    df = pd.read_sql(sql, engine)
    cnt_rank = df.iloc[0]['cnt']

    if cnt_target == 0 and cnt_rank > 0:
        flag = True

    return flag, run_day_str, report_date


def write_db(df):
    table_name = 'SHZQ_CLS_BD_FiveStarCompany'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def cls_bd_fivestarcompany():
    logger.info(f'cls_bd_fivestarcompany ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = f"""SELECT
        a.InvestAdvisorCode,
        a.InvestAdvisorName,
        DATE_FORMAT(
            a.EndDate,
            '%%Y-%%m-%%d %%H:%%i:%%s'
        ) EndDate,
        a.CompositeRank,
        a.CompositeRankFlag,
        a.InvestRank,
        a.InvestRankFlag,
        a.GovernanceRank,
        a.GovernanceRankFlag,
        b.StockRank,
        b.StockRankFlag,
        b.HybridRank,
        b.HybridRankFlag,
        b.BondRank,
        b.BondRankFlag,
        d.StockAUM,
        d.HybridAUM,
        d.BondAUM,
        d.UnMSBFNV
    FROM
        SHZQ_PubCompRating a
    LEFT JOIN SHZQ_PubCompInvestRating b ON a.InvestAdvisorCode = b.InvestAdvisorCode
    AND a.EndDate = b.EndDate
    LEFT JOIN SHZQ_PubCompGovernanceRating c ON a.InvestAdvisorCode = c.InvestAdvisorCode
    AND a.EndDate = c.EndDate
    LEFT JOIN (
        SELECT
            z1.InvestAdvisorCode,
            z1.HybridAUM,
            z2.StockAUM,
            z3.BondAUM,
            z4.UnMSBFNV
        FROM
            (
                SELECT
                    b.InvestAdvisorCode,
                    sum(d.NetAssetsValue) AS HybridAUM
                FROM
                    zhijunfund.fund_information a
                JOIN SHZQ_PubCompRating b ON a.company_code = b.InvestAdvisorCode
                AND b.EndDate = (
                    SELECT
                        max(EndDate)
                    FROM
                        SHZQ_PubCompRating
                )
                JOIN zhijunfund.fund_type c ON a.InnerCode = c.innercode
                AND c.second_class_code IN (1110)
                LEFT JOIN jydb.MF_MainFinancialIndexQ d ON a.InnerCode = d.InnerCode
                AND b.EndDate = d.EndDate
                GROUP BY
                    b.InvestAdvisorCode
            ) z1
        LEFT JOIN (
            SELECT
                b.InvestAdvisorCode,
                sum(d.NetAssetsValue) AS StockAUM
            FROM
                zhijunfund.fund_information a
            JOIN SHZQ_PubCompRating b ON a.company_code = b.InvestAdvisorCode
            AND b.EndDate = (
                SELECT
                    max(EndDate)
                FROM
                    SHZQ_PubCompRating
            )
            JOIN zhijunfund.fund_type c ON a.InnerCode = c.innercode
            AND c.second_class_code IN (1010)
            LEFT JOIN jydb.MF_MainFinancialIndexQ d ON a.InnerCode = d.InnerCode
            AND b.EndDate = d.EndDate
            GROUP BY
                b.InvestAdvisorCode
        ) z2 ON z1.InvestAdvisorCode = z2.InvestAdvisorCode
        LEFT JOIN (
            SELECT
                b.InvestAdvisorCode,
                sum(d.NetAssetsValue) AS BondAUM
            FROM
                zhijunfund.fund_information a
            JOIN SHZQ_PubCompRating b ON a.company_code = b.InvestAdvisorCode
            AND b.EndDate = (
                SELECT
                    max(EndDate)
                FROM
                    SHZQ_PubCompRating
            )
            JOIN zhijunfund.fund_type c ON a.InnerCode = c.innercode
            AND c.second_class_code IN (1210)
            LEFT JOIN jydb.MF_MainFinancialIndexQ d ON a.InnerCode = d.InnerCode
            AND b.EndDate = d.EndDate
            GROUP BY
                b.InvestAdvisorCode
        ) z3 ON z1.InvestAdvisorCode = z3.InvestAdvisorCode
        LEFT JOIN (
            SELECT
                b.InvestAdvisorCode,
                sum(d.NetAssetsValue) AS UnMSBFNV
            FROM
                zhijunfund.fund_information a
            JOIN SHZQ_PubCompRating b ON a.company_code = b.InvestAdvisorCode
            AND b.EndDate = (
                SELECT
                    max(EndDate)
                FROM
                    SHZQ_PubCompRating
            )
            JOIN zhijunfund.fund_type c ON a.InnerCode = c.innercode
            AND c.first_class_code NOT IN (13)
            LEFT JOIN jydb.MF_MainFinancialIndexQ d ON a.InnerCode = d.InnerCode
            AND b.EndDate = d.EndDate
            GROUP BY
                b.InvestAdvisorCode
        ) z4 ON z1.InvestAdvisorCode = z4.InvestAdvisorCode
    ) d ON a.InvestAdvisorCode = d.InvestAdvisorCode
    WHERE
        a.EndDate = (
            SELECT
                max(EndDate)
            FROM
                SHZQ_PubCompRating
        )
    """
    df = pd.read_sql(sql, engine)
    flag, run_day, report_date = check_run(engine)
    logger.info(f'flag: {flag}  run_day: {run_day}')
    if flag:
        try:
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())



if __name__ == '__main__':
    cls_bd_fivestarcompany()
