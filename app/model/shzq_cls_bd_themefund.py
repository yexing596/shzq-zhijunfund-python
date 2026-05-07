#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import pandas as pd
from app.utils import DbUtil
from app.common.log import logger

# 20230605 基金榜单-主题基金
# 20230703 更新频率： 每日更新截至上一个交易日的数据  定时任务 crontab： 30 8 * * *
# 20231026 增加ETF主题基金榜单-SP6
# 范围：财联社板块筛选的主题基金


# 获取上一个交易日
def get_last_tradingday(engine):
    run_day = datetime.date.today().strftime('%Y-%m-%d')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate<'{run_day}'
              order by TradingDate desc limit 1
    '''
    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 20230720 取数改为 SHZQ_ThemeFund_FilterFund —> SHZQ_ThemeFund_FundResult
# 20230720 主题级别 只取 1 主题基金 2 主题特征   # and a.ThemeLevelCode in (1,2)
# 20230913 主题级别 in (1,2,3); CoverageLatestKey -> Coverage1YKey; 增加 Correlation
def read_data(end_date, engine):
    sql = f'''select a.ThemeID, b.ThemeName, b.PlateID, b.PlateCode, a.InnerCode, a.SecuCode, 
                a.PerformEndDate as ReportDate, a.Coverage1YKey as CoverRatio, c.Correlation1Y as Correlation
              from SHZQ_ThemeFund_FundResult a 
              left join SHZQ_ThemeFund_BasicInfo b on b.ThemeId=a.ThemeId
              left join SHZQ_ThemeFund_NVCorrST c on a.ThemeId=c.ThemeId and a.InnerCode=c.InnerCode
                and c.EndDate=(select max(EndDate) from SHZQ_ThemeFund_NVCorrST)
              where b.ThemeSource=2 and a.ThemeLevelCode in (1,2,3)
    '''
    df_target = pd.read_sql(sql, engine)
    logger.info(f'df_target: {len(df_target)}')

    # 合并基础信息
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, MainCode, EstablishmentDate as EstablishDate, ExpireDate 
              from {tn_fund} 
     '''
    df_tmp = pd.read_sql(sql, engine)
    logger.info(f'df_fund: {len(df_tmp)}')
    df_target = df_target.join(df_tmp.set_index('InnerCode'), on='InnerCode')

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].drop_duplicates().astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')
    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 合并基金类型
    tn_type = 'MFE_FundTypeII'
    tn_type_change = 'MFE_FundTypeChangeII'
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                         c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
                  from {tn_type_change} a
                  left join {tn_type} b on b.FundTypeCode=a.FundType
                  left join {tn_type} c on c.FundTypeCode=b.FNodeCode
                  left join {tn_type} d on d.FundTypeCode=c.FNodeCode
                  where a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}')
        '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')

    # 收益率数据
    table_name = 'zhijunfund.mf_interval_return'
    sql = f'''select SecuCode, interval_return_1, interval_return_6, interval_return_12
              from {table_name} 
              where end_date='{end_date}'    
        '''
    df_return = pd.read_sql(sql, engine)
    logger.info(f'df_return: {len(df_return)}')
    df_return = df_return.rename(columns={'interval_return_1': 'Return1M',
                                          'interval_return_6': 'Return6M',
                                          'interval_return_12': 'Return1Y'})
    df_target = df_target.join(df_return.set_index('SecuCode'), on='SecuCode')

    # 20230627: 本周收益率（自然周）
    # 本周一
    friday = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    friday = friday - datetime.timedelta(days=friday.weekday())
    friday = friday.strftime('%Y-%m-%d')
    logger.info(f'friday: {friday}')

    sql = f'''select InnerCode, NVRDailyGrowthRate/100 as DailyGrowthRate
              from jydb.MF_FundNetValueRe
              where TradingDay<='{end_date}' and TradingDay>='{friday}' 
                    and NVRDailyGrowthRate is not null 
        '''
    df_return_daily = pd.read_sql(sql, engine)
    logger.info(f'df_return_daily: {len(df_return_daily)}')

    def compute_1w(s):
        ytd = 1
        for i in s:
            ytd = ytd * (1 + i)
        ytd = ytd - 1
        return ytd

    df_1w = df_return_daily.groupby('InnerCode')['DailyGrowthRate'].apply(compute_1w)
    df_1w.name = 'Return1W'
    df_1w = df_1w.to_frame()
    logger.info(f'df_1w: {len(df_1w)}')
    df_target = df_target.join(df_1w, on='InnerCode')

    # 20230612 截至周最后一个交易日已终止的基金不展示
    df_target = df_target[df_target['FundTypeCode'].apply(lambda x: str(x)[:2]) != '18']
    logger.info(f'[del_terminated] df_target: {len(df_target)}')

    # 20230620 剔除基金净值异常数据
    date_tmp = datetime.datetime.strptime(end_date, '%Y-%m-%d') + datetime.timedelta(days=1)
    date_lastyear = str(date_tmp.year - 1) + date_tmp.strftime('%Y-%m-%d')[4:]
    logger.info(f'date_lastyear: {date_lastyear}')

    table_name = 'SHZQ_FundNavAbnormal'
    sql = f'''select distinct InnerCode
              from {table_name}
              where IfEffected=1 and TradingDay <= '{end_date}' and TradingDay >= '{date_lastyear}'
        '''
    df_abnormal = pd.read_sql(sql, engine)
    logger.info(f'df_abnormal: {len(df_abnormal)}')

    df_target = df_target[~df_target['InnerCode'].isin(df_abnormal['InnerCode'])]
    logger.info(f'[del_abnormal] df_target: {len(df_target)}')

    # 20231122 删除过期的基金
    df_target = df_target[pd.isna(df_target['ExpireDate']) | (df_target['ExpireDate'] >= end_date)]
    logger.info(f'[del_expire] df_target: {len(df_target)}')

    df_target['EndDate'] = end_date
    logger.info(df_target.head())

    return df_target


# 获取ETF基金
def get_etf(df, end_date, engine):
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode from {tn_fund} where Type=4 '''
    df_tmp = pd.read_sql(sql, engine)
    df_tmp = df_tmp.drop_duplicates()
    logger.info(f'fund_etf: {len(df_tmp)}')

    df_etf = df[df['InnerCode'].isin(df_tmp['InnerCode'])]
    logger.info(f'df_etf: {len(df_etf)}')

    del df_etf['SecuAbbr']
    # 20231129 合并基金名称 ChiNameAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = str(tuple(df_etf['InnerCode'])).replace(',)', ')')
    sql = f'''select InnerCode, ChiNameAbbr from {tn_abbr} where InnerCode in {fund_lst}'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')
    df_etf = df_etf.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    df_etf = df_etf.drop(columns=['FundTypeLevel1', 'FundTypeLevel2', 'FundType', 'FundTypeCode'])
    # 合并基金类型
    tn_type = 'SHZQ_ETFType'
    tn_type_change = 'SHZQ_ETFTypeChange'
    sql = f'''select a.InnerCode, a.TypeCodeLevel3 as FundTypeCode, b.TypeName as FundType,
                     c.TypeName as FundTypeLevel2, d.TypeName as FundTypeLevel1
              from {tn_type_change} a
              left join {tn_type} b on b.TypeCode=a.TypeCodeLevel3 and b.IfLatest=1
              left join {tn_type} c on c.TypeCode=a.TypeCodeLevel2 and c.IfLatest=1
              left join {tn_type} d on d.TypeCode=a.TypeCodeLevel1 and d.IfLatest=1
              where a.IfLatest=1 and a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}') 
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_etf = df_etf.join(df_type.set_index('InnerCode'), on='InnerCode')

    return df_etf


def write_db(df, table_name, engine):

    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        end_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{end_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {end_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')

# 主方法
def cls_bd_themefund():
    logger.info(f'cls_bd_themefund -------------------------------------------')

    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    end_date = get_last_tradingday(engine)
    logger.info(f'end_date: {end_date}')

    try:
        df = read_data(end_date, engine)
        write_db(df, 'SHZQ_CLS_BD_ThemeFund', engine)

        df_etf = get_etf(df, end_date, engine)
        write_db(df_etf, 'SHZQ_CLS_BD_ThemeFund_ETF', engine)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_themefund()
