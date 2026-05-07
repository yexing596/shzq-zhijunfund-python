#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def write_db(df):
    table_name = 'SHZQ_FundRiskLevelLatest'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('jywinnet')
        sql_del = f'''
        delete from SHZQ_FundRiskLevelLatest
        '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no new data')


def shzq_fundrisklevel_latest():
    logger.info(f'shzq_fundrisklevel_latest ------------------------------------------------')

    engine = DbUtil.get_engine('jywinnet')

    df_fundrisklevel = pd.read_sql("""
    (SELECT * from jydb.MF_FundRiskLevel)
    """, engine)

    OfficialChangeDirection_reference = pd.DataFrame()
    df_fundrisklevel_gb_on_InnerCode = df_fundrisklevel.groupby(['InnerCode'])
    length_of_df_fundrisklevel_gb_on_InnerCode = len(df_fundrisklevel_gb_on_InnerCode)
    i = 1
    for innercode_value, df_fundrisklevel_gbdf_on_InnerCode in df_fundrisklevel_gb_on_InnerCode:
        temp_df = df_fundrisklevel_gbdf_on_InnerCode.sort_values(by=['BeginDate'], ascending=False)[:2]  # 最新+次新
        unique_risklevel_list = temp_df.loc[:, 'RiskLevel'].unique().tolist()
        if len(unique_risklevel_list) != 1:  # 存在最新+次新
            print(f'\r{i}/{length_of_df_fundrisklevel_gb_on_InnerCode}--{innercode_value}'
                  f'--RiskLevel多值{unique_risklevel_list}', end='')
            delta_risklevel = unique_risklevel_list[0] - unique_risklevel_list[-1]
            if delta_risklevel > 0:
                temp_df.loc[:, 'OfficialChangeDirection'] = 1
            elif delta_risklevel < 0:
                temp_df.loc[:, 'OfficialChangeDirection'] = -1
            else:
                temp_df.loc[:, 'OfficialChangeDirection'] = np.nan
        else:
            print(f'\r{i}/{length_of_df_fundrisklevel_gb_on_InnerCode}--{innercode_value}'
                  f'--RiskLevel单值{unique_risklevel_list}', end='')
            temp_df.loc[:, 'OfficialChangeDirection'] = np.nan
        temp_df = temp_df.loc[:, ['InnerCode', 'OfficialChangeDirection']].iloc[[-1], :]
        OfficialChangeDirection_reference = pd.concat([OfficialChangeDirection_reference, temp_df])
        i += 1

    #全量新基金
    df = pd.read_sql(f"""
        SELECT
        a.InnerCode,
        a.FundTypeCode AS FundType,
        b.SecuCode AS SecurityCode,
        d.ApplyingCodeBack,
        b.SecuAbbr,
        c.FirstCategory,
        c.FirstCategoryName,
        c.SecondCategory,
        c.SecondCategoryName,
        c.FundTypeName,
        d.EstablishmentDate,
        DATE_FORMAT( a.PubDate, '%%Y-%%m-%%d 00:00:00' ) AS EndDate,
        CASE
            
            WHEN a.BasicRiskLevel = 1 THEN
            5 
            WHEN a.BasicRiskLevel = 2 THEN
            4 
            WHEN a.BasicRiskLevel = 4 THEN
            2 
            WHEN a.BasicRiskLevel = 5 THEN
            1 ELSE a.BasicRiskLevel 
        END AS RiskLevel,
        a.BasicRiskLevelDesc AS RiskLevelName,
        f.ChangeDate,
        f.ChangeDirection,
        f.ChangeReason,
        g.EndDate_quarter,
        g.RiskLevel_quarter,
        g.RiskLevelName_quarter,
        g.ChangeDate_quarter,
        g.ChangeDirection_quarter,
        g.ChangeReason_quarter,
        e.RiskLevel AS OfficialRiskLevel,
    CASE
            
            WHEN e.RiskLevel = 1 THEN
            '低' 
            WHEN e.RiskLevel = 2 THEN
            '较低' 
            WHEN e.RiskLevel = 3 THEN
            '中等' 
            WHEN e.RiskLevel = 4 THEN
            '较高' 
            WHEN e.RiskLevel = 5 THEN
            '高' 
        END AS OfficialRiskLevelName,
        e.BeginDate AS OfficialChangeDate
    FROM
        jywinnet.SHZQ_PubFundBasicRiskLevel a
        LEFT JOIN jydb.SecuMain b ON a.InnerCode = b.innercode
        LEFT JOIN jywinnet.MFE_FundTypeRiskLevel c ON a.FundTypeCode = c.FundTypeCode 
        AND c.IfExecuted = 1
        LEFT JOIN jydb.MF_FundArchives d ON a.InnerCode = d.InnerCode
        LEFT JOIN jydb.MF_FundRiskLevel e ON a.InnerCode = e.InnerCode 
        AND e.IfEffected = 1 
        AND e.InfoSource <> '聚源规则定义'
        LEFT JOIN (
        SELECT
            t1.InnerCode,
            t1.EndDate AS ChangeDate,
            t1.ChangeDirection,
            t1.ChangeReason 
        FROM
            jywinnet.SHZQ_PubFundBasicRiskLevel t1
            JOIN (
            SELECT
                InnerCode,
                max( EndDate ) max_date 
            FROM
                jywinnet.SHZQ_PubFundBasicRiskLevel 
            WHERE
                IfEffected = 1 
                AND ChangeDirection is not null 
            GROUP BY
                InnerCode 
            ) t2 ON t1.InnerCode = t2.InnerCode 
            AND t1.EndDate = t2.max_date 
        WHERE
            t1.IfEffected = 1 
        ) f ON a.InnerCode = f.innercode 
        
        left join (SELECT
        a.InnerCode,
        DATE_FORMAT( a.PubDate, '%%Y-%%m-%%d 00:00:00' ) EndDate_quarter,
    CASE
            
            WHEN a.RiskLevel = 1 THEN
            5 
            WHEN a.RiskLevel = 2 THEN
            4 
            WHEN a.RiskLevel = 4 THEN
            2 
            WHEN a.RiskLevel = 5 THEN
            1 ELSE a.RiskLevel 
        END AS RiskLevel_quarter,
        a.RiskLevelName RiskLevelName_quarter,
        c.ChangeDate ChangeDate_quarter,
        c.ChangeDirection ChangeDirection_quarter,
        c.ChangeReason ChangeReason_quarter
    FROM
        jywinnet.SHZQ_PubFundRiskLevel a
        LEFT JOIN (
        SELECT
            t1.InnerCode,
            t1.EndDate AS ChangeDate,
            t1.ChangeDirection,
            t1.ChangeReason 
        FROM
            jywinnet.SHZQ_PubFundRiskLevel t1
            JOIN (
            SELECT
                InnerCode,
                max( EndDate ) max_date 
            FROM
                jywinnet.SHZQ_PubFundRiskLevel 
            WHERE
                IfEffected = 1 
                AND ChangeDirection <> 0
            GROUP BY
                InnerCode 
            ) t2 ON t1.InnerCode = t2.InnerCode 
            AND t1.EndDate = t2.max_date 
        WHERE
            t1.IfEffected = 1 
        ) c ON a.InnerCode = c.InnerCode 
    WHERE
        a.EndDate = ( SELECT max( EndDate ) FROM jywinnet.SHZQ_PubFundRiskLevel ) 
        AND a.IfEffected = 1 
        AND a.InnerCode IN (
        SELECT
            a.InnerCode 
        FROM
            jydb.SecuMain a
            JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode 
            JOIN jydb.MF_IssueAndListing c ON a.InnerCode = c.InnerCode 
        WHERE
            (c.IssueState NOT IN (2, 6, 7) OR c.IssueState IS NULL)            
            and a.SecuCategory IN ( 8, 13 ) 
            AND a.ListedState IN ( 1, 3, 9 ) 
            AND b.FundType NOT LIKE '18%%' 
            AND b.StartDate <= DATE_FORMAT( NOW(), '%%Y-%%m-%%d' ) AND ( b.EndDate > DATE_FORMAT( NOW(), '%%Y-%%m-%%d' ) 
                OR b.EndDate IS NULL 
            ))) g on a.InnerCode = g.InnerCode
    WHERE
        a.IfEffected = 1 
         
        AND a.InnerCode IN (
        SELECT
            a.InnerCode 
        FROM
            jydb.SecuMain a
            JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode 
            JOIN jydb.MF_IssueAndListing c ON a.InnerCode = c.InnerCode 
        WHERE
            (c.IssueState NOT IN (2, 6, 7) OR c.IssueState IS NULL)            
            and a.SecuCategory IN ( 8, 13 ) 
            AND a.ListedState IN ( 1, 3, 9 ) 
            AND b.FundType NOT LIKE '18%%' 
            AND b.StartDate <= DATE_FORMAT( NOW(), '%%Y-%%m-%%d' ) AND ( b.EndDate > DATE_FORMAT( NOW(), '%%Y-%%m-%%d' ) 
            OR b.EndDate IS NULL 
        ))
    """, engine)
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['EndDate_quarter'] = pd.to_datetime(df['EndDate_quarter'])
    df['ChangeDate'] = pd.to_datetime(df['ChangeDate'])
    df['ChangeDate_quarter'] = pd.to_datetime(df['ChangeDate_quarter'])

    df['max_enddate'] = df[['EndDate', 'EndDate_quarter']].max(axis=1)
    df['max_risklevel'] = df.apply(
        lambda row: row['RiskLevel_quarter'] if row['max_enddate'] == row['EndDate_quarter'] else row['RiskLevel'],
        axis=1
    )
    df['max_risklevelname'] = df.apply(
        lambda row: row['RiskLevelName_quarter'] if row['max_enddate'] == row['EndDate_quarter'] else row['RiskLevelName'],
        axis=1
    )
    df['max_changedate'] = df[['ChangeDate', 'ChangeDate_quarter']].max(axis=1)
    df['max_changedirection'] = df.apply(
        lambda row: row['ChangeDirection_quarter'] if row['max_changedate'] == row['ChangeDate_quarter'] else row['ChangeDirection'],
        axis=1
    )
    df['max_changereason'] = df.apply(
        lambda row: row['ChangeReason_quarter'] if row['max_changedate'] == row['ChangeDate_quarter'] else row['ChangeReason'],
        axis=1
    )
    df = df[['InnerCode', 'FundType', 'SecurityCode', 'ApplyingCodeBack', 'SecuAbbr', 'FirstCategory', 'FirstCategoryName',
             'SecondCategory', 'SecondCategoryName', 'FundTypeName', 'EstablishmentDate', 'OfficialRiskLevel', 'OfficialRiskLevelName',
             'OfficialChangeDate', 'max_enddate', 'max_risklevel', 'max_risklevelname', 'max_changedate',
             'max_changedirection', 'max_changereason']]\
        .rename(columns={'max_enddate': 'EndDate', 'max_risklevel': 'RiskLevel', 'max_risklevelname': 'RiskLevelName',
                         'max_changedate': 'ChangeDate', 'max_changedirection': 'ChangeDirection',
                         'max_changereason': 'ChangeReason'})

    df = pd.merge(left=df,
                  right=OfficialChangeDirection_reference,
                  how='left',
                  on='InnerCode')

    df['HigherRiskLevel'] = df[['RiskLevel', 'OfficialRiskLevel']].max(axis=1)

    df['HigherRiskLevelName'] = df['HigherRiskLevel'].map({
        1: '低', 2: '较低', 3: '中等', 4: '较高', 5: '高',
    }).reset_index(drop=True)

    #20240909 临时手动修改国泰基金等级
    # df.loc[df['InnerCode'].isin([106120, 115914, 636479]), ['ChangeDate', 'ChangeReason']] = \
    #     ['2024-09-09 00:00:00', '基础风险等级变更，规模下降']

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_fundrisklevel_latest()
