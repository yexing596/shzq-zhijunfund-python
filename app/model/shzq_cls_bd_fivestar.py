#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230511 基金榜单-公募基金评价榜-五星榜
# 更新频率： 每季度最新基金评级数据上传到发布库后（一般在季度结束后2周内）， 所有数据截至评级日期
# 范围：发布库评级表中所有基金


# 检查是否满足运行要求: 季度末后两个月内，每日检查评级表是否更新，如果更新并且目标表里没有当期数据，则运行
def check_run(engine):
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month < 4:
        report_date = str(year - 1) + '-12-31'
        report_date_last = str(year-1) + '-09-30'
    elif month < 7:
        report_date = str(year) + '-03-31'
        report_date_last = str(year - 1) + '-12-31'
    elif month < 10:
        report_date = str(year) + '-06-30'
        report_date_last = str(year) + '-03-31'
    else:
        report_date = str(year) + '-09-30'
        report_date_last = str(year) + '-06-30'

    table_name = 'SHZQ_CLS_BD_FiveStar'
    sql = f'''select count(*) as cnt from {table_name} where EndDate='{report_date}'
    '''
    df = pd.read_sql(sql, engine)
    cnt_target = df.iloc[0]['cnt']

    table_name = 'MFE_PubFundRatingRank'
    sql = f'''select count(*) as cnt from {table_name} 
              where EndDate='{report_date}' and IfEffected=1 and StatisticInterval in (3,4)
    '''
    df = pd.read_sql(sql, engine)
    cnt_rank = df.iloc[0]['cnt']

    if cnt_target == 0 and cnt_rank > 0:
        flag = True

    return flag, run_day_str, report_date, report_date_last


def read_data(report_date, engine, report_date_last):
    logger.info(f'report_date: {report_date}  report_date_last: {report_date_last}')

    # 20230517 需求改动：删除了5个字段
    tn_rating_rank = 'jywinnet.MFE_PubFundRatingRank'
    sql = f'''select InnerCode, StatisticInterval, EndDate, Rank_CompositeRating
                from {tn_rating_rank} 
                where EndDate='{report_date}' and IfEffected=1 and StatisticInterval in (3,4)
    '''
    # sql = f'''select InnerCode, StatisticInterval, date_format(EndDate, '%Y-%m-%d') as EndDate,
    #                  Rank_StockPicking, Rank_Timing, Rank_CompositeRating, Rank_SharpRatio
    #             from {tn_rating_rank}
    #             where EndDate in ('{report_date}', '{report_date_last}') and StatisticInterval in (3,4)
    # '''
    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    logger.info(f'df: {len(df)}')

    # field_mapping = {'Rank_StockPicking': 'threeYearSSAbility',
    #                  'Rank_Timing': 'threeYearTSAbility',
    #                  'Rank_CompositeRating': 'threeYearGMAbility',
    #                  'Rank_SharpRatio': 'threeYearRMAbility',
    #                  }

    # 三年评级数据
    # df_target = df[(df['EndDate'] == report_date) & (df['StatisticInterval'] == 3)]
    df_target = df[df['StatisticInterval'] == 3]
    del df_target['StatisticInterval']
    df_target = df_target.rename(columns={'Rank_CompositeRating': 'ThreeYearGMAbility'})
    logger.info(f'df_target: {len(df_target)}')

    # 合并五年评级
    # df_5 = df[(df['EndDate'] == report_date) & (df['StatisticInterval'] == 4)][['InnerCode', 'Rank_CompositeRating']]
    df_5 = df[df['StatisticInterval'] == 4][['InnerCode', 'Rank_CompositeRating']]
    logger.info(f'df_5: {len(df_5)}')

    df_target = df_target.join(df_5.set_index('InnerCode'), on='InnerCode').rename(columns={'Rank_CompositeRating': 'FiveYearGMAbility'})
    logger.info(df_target.head())

    # # 合并上一期数据
    # df_last_3 = df[(df['EndDate'] == report_date_last) & (df['StatisticInterval'] == 3)][['InnerCode', 'Rank_CompositeRating']]
    # logger.info(f'df_last_3: {len(df_last_3)}')
    # df_target = df_target.join(df_last_3.set_index('InnerCode'), on='InnerCode').rename(columns={'Rank_CompositeRating': 'lastThreeYearGMAbility'})
    #
    # df_last_5 = df[(df['EndDate'] == report_date_last) & (df['StatisticInterval'] == 4)][['InnerCode', 'Rank_CompositeRating']]
    # logger.info(f'df_last_5: {len(df_last_5)}')
    # df_target = df_target.join(df_last_5.set_index('InnerCode'), on='InnerCode').rename(columns={'Rank_CompositeRating': 'lastFiveYearGMAbility'})

    # 合并基础信息
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate, ExpireDate from {tn_fund} '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    df_target = df_target.join(df_info.set_index('InnerCode'), on='InnerCode').rename(columns={'EstablishmentDate': 'EstablishDate'})

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')

    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 合并基金类型
    tn_type = 'MFE_FundTypeII'
    tn_type_change = 'MFE_FundTypeChangeII'
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType
              from {tn_type_change} a 
              left join {tn_type} b on b.FundTypeCode=a.FundType
              where a.StartDate <= '{report_date}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')

    # 是否第一次入选 三年五星、五年五星
    sql = f'''select InnerCode, StatisticInterval, min(EndDate) as EndDate
                from {tn_rating_rank} 
                where Rank_CompositeRating=5 and StatisticInterval in (3,4) and IfEffected=1
                group by InnerCode, StatisticInterval
    '''
    df_first = pd.read_sql(sql, engine)
    df_first['EndDate'] = df_first['EndDate'].astype(str).str[:10]
    logger.info(f'df_first: {len(df_first)}')

    df_first['FirstFlag'] = np.where(df_first['EndDate'] == report_date, 1, 2)
    logger.info(df_first.head())

    df_first_3 = df_first[df_first['StatisticInterval'] == 3][['InnerCode', 'FirstFlag']]
    df_target = df_target.join(df_first_3.set_index('InnerCode'), on='InnerCode').rename(columns={'FirstFlag': 'IfFirstTime3Y'})
    df_first_5 = df_first[df_first['StatisticInterval'] == 4][['InnerCode', 'FirstFlag']]
    df_target = df_target.join(df_first_5.set_index('InnerCode'), on='InnerCode').rename(columns={'FirstFlag': 'IfFirstTime5Y'})

    df_target = df_target.fillna(value={'IfFirstTime3Y': 2, 'IfFirstTime5Y': 2})

    # 季度收益率
    year = int(report_date[:4])
    quarter = {3: 1, 6: 2, 9: 3, 12: 4}.get(int(report_date[5:7]))
    logger.info(f'year:{year} quarter:{quarter}')
    tn_return = 'zhijunfund.mf_quarterly_ret'
    sql = f'''select secucode, quarterly_return as Return1Q from {tn_return} where year={year} and quarter={quarter} '''
    df_return = pd.read_sql(sql, engine)
    logger.info(f'df_return: {len(df_return)}')

    df_target = df_target.join(df_return.set_index('secucode'), on='SecuCode')

    # 最新管理规模（元）
    tn_size = 'jydb.MF_MainFinancialIndexQ'
    sql = f'''select InnerCode, NetAssetsValue as TotalAUM from {tn_size} where EndDate='{report_date}' '''
    df_size = pd.read_sql(sql, engine)
    logger.info(f'df_size: {len(df_size)}')

    df_target = df_target.join(df_size.set_index('InnerCode'), on='InnerCode')

    # 基金经理
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as FundManager from {tn_manager} 
              where PostName=1 and AccessionDate <= '{report_date}' and (DimissionDate is null or DimissionDate > '{report_date}')
          '''
    df_manager = pd.read_sql(sql, engine)
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager = df_manager.groupby('InnerCode').apply(lambda x: ','.join(x['FundManager']))
    df_manager.name = 'FundManager'
    df_manager = df_manager.to_frame()
    logger.info(f'[join] df_manager: {len(df_manager)}')

    df_target = df_target.join(df_manager, on='InnerCode')

    # 20230620 基金净值异常数据
    table_name = 'SHZQ_FundNavAbnormal'
    sql = f'''select distinct InnerCode
              from {table_name}
              where IfEffected=1 and TradingDay <= '{report_date}' and TradingDay > '{report_date_last}'
        '''
    df_abnormal = pd.read_sql(sql, engine)
    logger.info(f'df_abnormal: {len(df_abnormal)}')

    logger.info(f'df_target: {len(df_target)}')
    df_target = df_target[~df_target['InnerCode'].isin(df_abnormal['InnerCode'])]
    logger.info(f'[del_abnormal] df_target: {len(df_target)}')
    logger.info(df_target.head())

    # # 首字母小写
    # cols = [c[0].lower() + c[1:] for c in df_target.columns]
    # df_target = df_target.rename(columns=dict(zip(df_target.columns, cols)))

    return df_target


def write_db(df):
    table_name = 'SHZQ_CLS_BD_FiveStar'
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


def cls_bd_fivestar():
    logger.info(f'cls_bd_fivestar ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    flag, run_day, report_date, report_date_last = check_run(engine)

    # flag, report_date, report_date_last = True, '2023-06-30', '2023-03-31'  # debug

    logger.info(f'flag: {flag}  run_day: {run_day}')
    if flag:
        try:
            df = read_data(report_date, engine, report_date_last)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_fivestar()
