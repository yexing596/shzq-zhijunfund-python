#! usr/bin/env python3
# -*- coding:utf-8 -*-

from datetime import date, timedelta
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
    table_name = 'SHZQ_FundBasicRiskLevel'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('jywinnet')
        df.to_sql(table_name, engine, if_exists='append', index=False)

        sql_del = f'''
        delete from SHZQ_FundBasicRiskLevel
        where id in (select * from (select max(id) from SHZQ_FundBasicRiskLevel 
        group by InnerCode, FundTypeCode, BasicRiskLevel having count(ID) > 1) t)        
        '''
        with engine.connect() as conn:
            conn.execute(sql_del)

        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no data')


def shzq_fundbasicrisklevel():
    logger.info(f'shzq_fundbasicrisklevel ------------------------------------------------')

    engine = DbUtil.get_engine('jywinnet')

    sql_string1 = """
    SELECT
        a.InnerCode,
        e.SecurityCode,
        e.MainCode,
        e.EstablishmentDate,
        e.ShareProperties,
        e.FundType,
        e.InvestField,
        a.ChiName,
        a.SecuAbbr,
        d.InvestTarget,
        d.TopInvestRatio,
        c1.FundTypeCode AS FundTypeCode1,
        c1.FundTypeName AS FundTypeName1,
        c2.FundTypeCode AS FundTypeCode2,
        c2.FundTypeName AS FundTypeName2,
        b.FundType AS FundTypeCode3,
        c.FundTypeName AS FundTypeName3,
        f.RiskLevel 
    FROM
        jydb.SecuMain a
        JOIN MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode
        LEFT JOIN MFE_FundTypeII c ON b.FundType = c.FundTypeCode
        LEFT JOIN MFE_FundTypeII c2 ON c.FNodeCode = c2.FundTypeCode
        LEFT JOIN MFE_FundTypeII c1 ON c2.FNodeCode = c1.FundTypeCode
        LEFT JOIN jydb.MF_InvestTargetCriterion d ON a.InnerCode = d.InnerCode 
        AND d.InvestTarget = 20 
        AND d.IfExecuted = 1
        JOIN jydb.MF_FundArchives e ON a.InnerCode = e.InnerCode
        LEFT JOIN SHZQ_PubFundRiskLevel f ON e.MainCode = f.SecurityCode 
        AND f.EndDate = ( SELECT max( EndDate ) FROM SHZQ_PubFundRiskLevel ) 
        AND f.IfEffected = 1 
    WHERE
        a.SecuCategory IN ( 8, 13 ) 
        AND a.ListedState IN ( 1, 3, 9 ) 
        AND b.FundType NOT LIKE '18%%' 
        AND b.StartDate <= CURDATE() AND ( b.EndDate > CURDATE() 
        OR b.EndDate IS NULL 
        )
    """
    df_master = pd.read_sql(sql_string1, engine)  # 读完sql判断类型
    df_master.loc[:, 'InvestTarget'] = df_master.loc[:, 'InvestTarget'].astype(np.float64)

    sql_string11 = """
    select FundTypeCode,Level,Description from MFE_FundTypeRiskLevel where IfExecuted = 1
    """
    df_fundtyperisklevel = pd.read_sql(sql_string11, engine)

    df_master.sort_values(by=['MainCode'], inplace=True)
    df_master.reset_index(drop=True, inplace=True)
    print('===========预处理FundTypeCode3')
    # 14
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 14) &
                  (df_master.loc[:, 'FundTypeCode2'] == 1450) &
                  (df_master.loc[:, 'ChiName'].str.contains('黄金')), 'FundTypeCode3'] = 146030
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 14) &
                  (df_master.loc[:, 'FundTypeCode2'] == 1450) &
                  (df_master.loc[:, 'ChiName'].str.contains('原油|商品|通胀')), 'FundTypeCode3'] = 146020
    # 17
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 17) &
                  (df_master.loc[:, 'ChiName'].str.contains('上海金|黄金')), 'FundTypeCode3'] = 191030
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 17) &
                  (df_master.loc[:, 'ChiName'].str.contains('期货')), 'FundTypeCode3'] = 191020
    df_master.loc[(df_master.loc[:, 'FundTypeCode3'] == 174010), 'FundTypeCode3'] = 172010
    # 12
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 12) &
                  ((df_master.loc[:, 'ChiName'].str.contains('可交换债券')) | (
                      df_master.loc[:, 'ChiName'].str.contains('可转债'))) &
                  (df_master.loc[:, 'FundTypeCode2'] == 1220), 'FundTypeCode3'] = 122030

    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 12) &
                  ~(df_master.loc[:, 'ChiName'].str.contains('可转换债券')) &
                  (df_master.loc[:, 'ChiName'].str.contains('分级')) &
                  (df_master.loc[:, 'ShareProperties'] == 2), 'FundTypeCode3'] = 123030
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 12) &
                  ~(df_master.loc[:, 'ChiName'].str.contains('可转换债券')) &
                  (df_master.loc[:, 'ChiName'].str.contains('分级')) &
                  (df_master.loc[:, 'ShareProperties'] == 1), 'FundTypeCode3'] = 123050

    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 12) &
                  (df_master.loc[:, 'ChiName'].str.contains('可转换债券')) &
                  (df_master.loc[:, 'ChiName'].str.contains('分级')) &
                  (df_master.loc[:, 'ShareProperties'] == 2), 'FundTypeCode3'] = 123020
    df_master.loc[(df_master.loc[:, 'FundTypeCode1'] == 12) &
                  (df_master.loc[:, 'ChiName'].str.contains('可转换债券')) &
                  (df_master.loc[:, 'ChiName'].str.contains('分级')) &
                  (df_master.loc[:, 'ShareProperties'] == 1), 'FundTypeCode3'] = 123040

    print('===========拼接 InitialRiskLevel 和 InitialRiskLevelDesc')
    merged_df = pd.merge(
        left=df_master.rename(
            columns={'FundTypeCode3': 'FundTypeCode', }),
        right=df_fundtyperisklevel.rename(
            columns={'Level': 'InitialRiskLevel',
                     'Description': 'InitialRiskLevelDesc'}),
        how='left',
        on='FundTypeCode')

    level2desc_dict = {
        '高': 1, '较高': 2, '中等': 3, '较低': 4, '低': 5,
    }
    desc2level_dict = {
        1: '高', 2: '较高', 3: '中等', 4: '较低', 5: '低',
    }

    print('===========由 InitialRiskLevelDesc 获取 InitialRiskLevel')
    merged_df.loc[:, 'InitialRiskLevel'] = merged_df.loc[:, 'InitialRiskLevelDesc'].map(level2desc_dict)

    # 20251203 根据基金/业绩比较基准的权益仓位动态调整基础风险等级
    fund_adjust_level = pd.read_sql("""
       (select t.InnerCode,
       case when t.ratio >= 0.8 then 2
       when t.ratio <= 0.2 then 4
       else 3 end as FundAdjustLevel
       from
       (SELECT 
       b.InnerCode,
       a.secucode,
       CASE 
           WHEN COUNT(CASE WHEN a.asset_type = '股票' THEN a.ratio_nv END) = 0 THEN 0
           ELSE SUM(CASE WHEN a.asset_type = '股票' THEN a.ratio_nv ELSE 0 END) / 6 
       END AS ratio
       FROM zhijunfund.fund_assetallocation a 
       JOIN jydb.MF_FundArchives b
       ON a.secucode = b.SecuCode 
       AND b.EstablishmentDate <= DATE_SUB(CURDATE(), INTERVAL 18 MONTH)
       JOIN jywinnet.MFE_FundTypeChangeII c 
       ON b.InnerCode = c.InnerCode 
       AND (c.EndDate is null or c.EndDate > CURDATE())
       AND LEFT(c.FundType, 4) IN (1110, 1620)
       WHERE a.report_date >= DATE_SUB(CURDATE(), INTERVAL 17 MONTH)
       GROUP BY b.InnerCode, a.secucode)t
       join (select secucode,count(DISTINCT report_date) num from zhijunfund.fund_assetallocation group by secucode) t1
       on t.secucode = t1.secucode and t1.num >= 6)
       union
       (select tt.* from 
       (select t.InnerCode,
       case when t.stock_ratio >= 0.8 then 2
       when t.stock_ratio <= 0.2 and t.fund_ratio <= 0.2 then 4
       when t.stock_ratio <= 0.2 and t.fund_ratio > 0.2 then null
       else 3 end as FundAdjustLevel
       from
       (SELECT 
       b.InnerCode,
       a.secucode,
       CASE 
           WHEN COUNT(CASE WHEN a.asset_type = '股票及存托凭证' THEN a.ratio_nv END) = 0 THEN 0
           ELSE SUM(CASE WHEN a.asset_type = '股票及存托凭证' THEN a.ratio_nv ELSE 0 END) / 6 
       END AS stock_ratio,
       CASE 
           WHEN COUNT(CASE WHEN a.asset_type = '基金' THEN a.ratio_nv END) = 0 THEN 0
           ELSE SUM(CASE WHEN a.asset_type = '基金' THEN a.ratio_nv ELSE 0 END) / 6 
       END AS fund_ratio
       FROM zhijunfund.qdii_assetallocation a 
       JOIN jydb.MF_FundArchives b
       ON a.secucode = b.SecuCode 
       AND b.EstablishmentDate <= DATE_SUB(CURDATE(), INTERVAL 18 MONTH)
       JOIN jywinnet.MFE_FundTypeChangeII c 
       ON b.InnerCode = c.InnerCode 
       AND (c.EndDate is null or c.EndDate > CURDATE())
       AND LEFT(c.FundType, 4) IN (1420, 1450)
       WHERE a.report_date >= DATE_SUB(CURDATE(), INTERVAL 17 MONTH)
       GROUP BY b.InnerCode, a.secucode)t
       join (select secucode,count(DISTINCT report_date) num from zhijunfund.qdii_assetallocation group by secucode) t1
       on t.secucode = t1.secucode and t1.num >= 6) tt
       where tt.FundAdjustLevel is not null)
       """, engine)

    bm_adjust_level = pd.read_sql("""
       (select t.InnerCode,
       case when t.ratio >= 0.8 then 2
       when t.ratio <= 0.2 then 4
       else 3 end as BenchmarkAdjustLevel 
       from
       (select distinct a.InnerCode,sum(TopInvestRatio) ratio from jydb.MF_InvestTargetCriterion a
       join jydb.MF_FundArchives b
       on a.InnerCode = b.InnerCode and ((b.EstablishmentDate > date_sub(CURDATE(),interval 18 month) 
       and b.EstablishmentDate <= CURDATE()) or b.EstablishmentDate is null)
       join jydb.LC_IndexBasicInfo c 
       on a.TracedIndexCode = c.IndexCode and c.ComponentType in (1000,1001,1003,1004,1005)
       join jywinnet.MFE_FundTypeChangeII d 
       on a.InnerCode = d.InnerCode and (d.EndDate is null or d.EndDate > CURDATE()) and left(d.FundType,4) in (1110,1620,1420)
       where a.InvestTarget = 90 -- and a.IfExecuted = 1
       group by a.InnerCode
       order by sum(TopInvestRatio)) t)
       """, engine)

    merged_df = merged_df.merge(fund_adjust_level, on='InnerCode', how='left')
    merged_df['InitialRiskLevel'] = merged_df['FundAdjustLevel'].combine_first(merged_df['InitialRiskLevel'])
    merged_df = merged_df.merge(bm_adjust_level, on='InnerCode', how='left')
    merged_df['InitialRiskLevel'] = merged_df['BenchmarkAdjustLevel'].combine_first(merged_df['InitialRiskLevel'])

    print('===========BasicRiskLevel 默认值为 InitialRiskLevel')
    merged_df.loc[:, 'BasicRiskLevel'] = merged_df.loc[:, 'InitialRiskLevel']

    print('===========特殊处理 BasicRiskLevel 和 SpecialType')
    temp_condition = (
        (merged_df.loc[:, 'SecuAbbr'].str.contains('北交所'))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 4)
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
        (merged_df.loc[:, 'SecuAbbr'].str.contains('北证50'))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 4)
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
        (merged_df.loc[:, 'InvestField'].str.contains('新三板'))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = merged_df.loc[temp_condition, 'InitialRiskLevel'] - 1
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
            (merged_df.loc[:, 'InvestTarget'] == 20) &
            (merged_df.loc[:, 'TopInvestRatio'] <= 0.2)
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = merged_df.loc[temp_condition, 'InitialRiskLevel']
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
            (merged_df.loc[:, 'InvestTarget'] == 20) &
            (merged_df.loc[:, 'TopInvestRatio'] <= 0.2) &
            (merged_df.loc[:, 'FundTypeCode1'] == 12)
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = merged_df.loc[temp_condition, 'InitialRiskLevel'] - 1
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
            (merged_df.loc[:, 'InvestTarget'] == 20) &
            (merged_df.loc[:, 'TopInvestRatio'] > 0.2)
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = merged_df.loc[temp_condition, 'InitialRiskLevel'] - 1
    merged_df.loc[temp_condition, 'SpecialType'] = 2

    temp_condition = (
        (merged_df.loc[:, 'ChiName'].str.contains('同业存单'))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 2)
    merged_df.loc[temp_condition, 'SpecialType'] = 5

    temp_condition = (
        (merged_df.loc[:, 'ChiName'].str.contains('同业存单AAA指数'))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 1)
    merged_df.loc[temp_condition, 'SpecialType'] = 5

    temp_condition = (
        (merged_df.loc[:, 'ChiName'].str.contains('REIT', case=False))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 3)
    merged_df.loc[temp_condition, 'SpecialType'] = 3

    temp_condition = (
            (merged_df.loc[:, 'ChiName'].str.contains('REIT', case=False)) &
            (merged_df.loc[:, 'FundTypeCode1'] == 14)
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 4)
    merged_df.loc[temp_condition, 'SpecialType'] = 4

    temp_condition = (
        (merged_df.loc[:, 'ChiName'].str.contains('科创|科技创新|创业板')) &
        ~(merged_df.loc[:, 'FundTypeCode'].isin([121040, 173010, 121020, 131010, 122010, 121050, 121060, 163010, 152050, 122020, 143010]))
    )
    merged_df.loc[temp_condition, 'BasicRiskLevel'] = (6 - 4)
    merged_df.loc[temp_condition, 'SpecialType'] = 1

    print('===========基金公司主动调整旗下基金风险等级')
    special_innercode = [360198]
    special_condition = (merged_df.loc[:, 'InnerCode'].isin(special_innercode))
    merged_df.loc[special_condition, 'BasicRiskLevel'] = 4

    print('===========非主代码跟随主代码事后最新上证等级')
    df_change = pd.read_sql("""
    select DISTINCT InnerCode from zhijunfund.fund_change_new    
    """, engine)
    df_coderelationshipnew = pd.read_sql("""
    select RelatedInnerCode as InnerCode from jydb.MF_CodeRelationshipNew where IfEffected = 1 and CodeDefine = 37
    """, engine)

    merged_df1 = merged_df.merge(df_coderelationshipnew, on='InnerCode', how='inner')
    merged_df2 = merged_df[~merged_df['InnerCode'].isin(merged_df1['InnerCode'])]
    maincode_data = merged_df2[merged_df2['MainCode'] == merged_df2['SecurityCode']][['MainCode', 'BasicRiskLevel']]
    merged_df2 = merged_df2.merge(maincode_data, on='MainCode', how='left', suffixes=('', '_main'))
    merged_df2 = merged_df2.drop(columns=['BasicRiskLevel'])
    merged_df2 = merged_df2.rename(columns={'BasicRiskLevel_main': 'BasicRiskLevel'})
    mask = (merged_df2['SecurityCode'] != merged_df2['MainCode']) & (merged_df2['RiskLevel'].notna()) & \
           ((merged_df2['EstablishmentDate'] > '2024-06-30') | (merged_df2['EstablishmentDate'].isna())) & \
           (~(merged_df2['InnerCode'].isin(df_change['InnerCode'])))
    merged_df2.loc[mask, 'BasicRiskLevel'] = merged_df2.loc[mask, 'RiskLevel']
    merged_df = pd.concat([merged_df1, merged_df2], axis=0, ignore_index=True)
    merged_df['BasicRiskLevelDesc'] = merged_df['BasicRiskLevel'].map(desc2level_dict)
    merged_df['InitialRiskLevelDesc'] = merged_df['InitialRiskLevel'].map(desc2level_dict)

    merged_df.loc[:, 'EndDate'] = date.today() + timedelta(days=-1)

    max_date = pd.read_sql("""
    select distinct max(EndDate) max_date from jywinnet.SHZQ_PubFundRiskLevel where IfEffected = 1
    """, engine)
    max_date = max_date.iloc[0]['max_date']
    merged_df = merged_df[(merged_df['EstablishmentDate'] > '2025-09-30') | (merged_df['EstablishmentDate'].isna())]

    output_fields = ['InnerCode', 'EndDate', 'FundTypeCode', 'InitialRiskLevel',
                     'InitialRiskLevelDesc', 'BasicRiskLevel', 'BasicRiskLevelDesc', 'SpecialType']
    df = merged_df.loc[:, output_fields]
    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


def wechat_reminder():
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql("""
    SELECT distinct b.SecuAbbr,b.SecuCode
    FROM jywinnet.SHZQ_FundBasicRiskLevel a
    JOIN jydb.SecuMain b on a.InnerCode=b.InnerCode and b.SecuCategory in (8,13)
    join jydb.MF_FundArchives c on a.InnerCode = c.InnerCode and c.InvestAdvisorCode = 41512
    WHERE a.`Status` = 0 and a.ChangeDirection is null
    """, engine)

    if not df.empty:
        formatted_list = [f"{row['SecuAbbr']}({row['SecuCode']})" for _, row in df.iterrows()]
        prompt_text = f"国泰基金旗下新基金风险等级待审核：{'、'.join(formatted_list)}"
        return prompt_text
    else:
        return None


if __name__ == '__main__':
    shzq_fundbasicrisklevel()
    wechat_reminder()
