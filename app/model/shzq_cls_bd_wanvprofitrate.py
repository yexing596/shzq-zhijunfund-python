#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230517 基金榜单-公募基金评价榜-投资者回报
# 更新频率： 半年度更新，08-30之后的第2个工作日更新06-30的数据，03-31之后的第2个工作日更新上一年12-31的数据
# 范围：不限 (20230518：WANVProfitRate 字段值不为空的基金)
# 20231101 基金样本剔除 FOF(15)/货币市场基金(13)/其他基金(17)/其他QDII基金(145010)


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    engine = DbUtil.get_engine('jywinnet')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')

    year = run_day.year
    month = run_day.month

    if 3 < month < 9:
        report_date = str(year - 1) + '-12-31'
        d = str(year) + '-03-31'
    elif month >= 9:
        report_date = str(year) + '-06-30'
        d = str(year) + '-08-30'
    else:
        report_date = str(year - 1) + '-06-30'
        d = str(year-1) + '-08-30'

    # 运行日期要求：每年3月31日、8月30日之后的第2个工作日
    date_target = get_trading_day_nth(d, 2)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 当期数据为空的情况
        engine = DbUtil.get_engine('jywinnet')
        table_name = 'SHZQ_CLS_BD_WANVProfitRate'
        sql = f'''select count(*) as cnt from {table_name} where EndDate='{report_date}'
            '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


# 20230628 获取主代码基金
def get_main_fund(df_target):
    df_fund_target = df_target.rename(columns={'EstablishDate': 'EstablishmentDate'})
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund: {len(s)}')
    return s


# 计算年平均规模
def compute_avg_asset(df_nav, report_date):
    # df_nav： InnerCode, EndDate, NetAssetsValue
    # report_date: 年末日期
    logger.info(f'compute_avg_asset: {report_date}')
    start = str(int(report_date[:4]) - 1) + '-12-31'
    df = df_nav[(df_nav['EndDate'] >= start) & (df_nav['EndDate'] <= report_date)]
    logger.info(f'df: {len(df)}')
    s_cnt = df.groupby('InnerCode')['NetAssetsValue'].count()
    s_cnt.name = 'cnt'
    df = df.join(s_cnt, on='InnerCode')
    df = df[df['cnt'] == 5]
    logger.info(f'[have_5] df: {len(df)}')

    s_mean = df.groupby('InnerCode')['NetAssetsValue'].mean()
    df_mean = s_mean.reset_index()
    size = 2 * 10 ** 8  # 2亿
    s_asset = df_mean[df_mean['NetAssetsValue'] >= size]['InnerCode']
    logger.info(f's_asset: {len(s_asset)}')

    # 20230703 近5期季度末资产净值任意一期小于5000万不参与排名
    df_5k = df.groupby('InnerCode')['NetAssetsValue'].apply(lambda x: (x > 5 * 10 ** 7).all()).reset_index()
    s_5k = df_5k[~df_5k['NetAssetsValue']]['InnerCode']  # 任意一期小于5000万

    s_asset = set(s_asset).difference(set(s_5k))  # 剔除
    logger.info(f'[del_5k] s_asset: {len(s_asset)}')
    return s_asset


def read_data(report_date):
    report_date_t_1 = str(int(report_date[:4]) - 1) + '-12-31'
    report_date_t_2 = str(int(report_date[:4]) - 2) + '-12-31'
    logger.info(f'report_date_t_1: {report_date_t_1}')
    logger.info(f'report_date_t_2: {report_date_t_2}')

    engine = DbUtil.get_engine('jywinnet')

    table_name = 'jydb.MF_MainFinancialIndex'
    sql = f'''select InnerCode, EndDate, WANVProfitRate
              from {table_name} 
              where EndDate in ('{report_date}', '{report_date_t_1}', '{report_date_t_2}')
                  and BulletinType in (5,6) and WANVProfitRate is not null
    '''
    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    logger.info(f'df: {len(df)}')

    # 20230628 年平均规模数据-5个季度的平均规模小于2亿，则不参与排名
    report_date_start = str(int(report_date[:4]) - 3) + '-12-31'
    table_name = 'jydb.MF_MainFinancialIndexQ'
    sql = f'''select InnerCode, EndDate, NetAssetsValue
              from {table_name} 
              where EndDate >= '{report_date_start}' and EndDate <= '{report_date}' and NetAssetsValue is not null
        '''
    df_nav = pd.read_sql(sql, engine)
    df_nav['EndDate'] = df_nav['EndDate'].astype(str).str[:10]
    logger.info(f'df_nav: {len(df_nav)}')

    # 合并基础信息
    tn_fund = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate as EstablishDate, a.ExpireDate,
                b.InvestAdvisorAbbrName  
              from {tn_fund} a
              left join {tn_advisor} b on b.InvestAdvisorCode=a.InvestAdvisorCode 
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    # 20231101 基金经理 取数逻辑修改
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as Manager from {tn_manager} 
              where PostName=1 and AccessionDate <= '{report_date}' and (DimissionDate is null or DimissionDate > '{report_date}')
          '''
    df_manager = pd.read_sql(sql, engine)
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager = df_manager.groupby('InnerCode').apply(lambda x: ','.join(x['Manager']))
    df_manager.name = 'Manager'
    df_manager = df_manager.to_frame()
    logger.info(f'[str_join] df_manager: {len(df_manager)}')

    df_info = df_info.join(df_manager, on='InnerCode')

    df = df.join(df_info[['InnerCode', 'ExpireDate', 'EstablishDate', 'Manager', 'InvestAdvisorAbbrName']].set_index('InnerCode'), on='InnerCode')

    # 20230703 仅取主代码
    df_tmp = df[['InnerCode', 'EstablishDate']].join(df_info[['InnerCode', 'SecuCode', 'MainCode']].set_index('InnerCode'), on='InnerCode')
    df_tmp = df_tmp.drop_duplicates()
    s_main = get_main_fund(df_tmp)
    df = df[df['InnerCode'].isin(s_main)]
    logger.info(f'[main_code] df: {len(df)}')

    df_target = df[df['EndDate'] == report_date].rename(columns={'WANVProfitRate': 'WANVProfitRateYTD'})
    logger.info(f'df_target: {len(df_target)}')

    df_target = df_target[pd.isna(df_target['ExpireDate']) | (df_target['ExpireDate'] > report_date)]
    logger.info(f'[del_expire] df_target: {len(df_target)}')
    df_target = df_target.join(df_info[['InnerCode', 'SecuCode', 'MainCode']].set_index('InnerCode'), on='InnerCode')

    # # 20230628 仅主代码参与排名
    # s_main = get_main_fund(df_target[['InnerCode', 'EstablishDate', 'SecuCode', 'MainCode']])
    #
    # # 20230629 不展示非主代码
    # df_target = df_target[df_target['InnerCode'].isin(s_main)]
    # logger.info(f'[main_code] df_target: {len(df_target)}')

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
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {tn_type_change} a 
              left join {tn_type} b on b.FundTypeCode=a.FundType
              left join {tn_type} c on c.FundTypeCode=b.FNodeCode
              left join {tn_type} d on d.FundTypeCode=c.FNodeCode
              where a.StartDate <= '{report_date}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')
    df_target = df_target[~df_target['FundTypeLevel1'].isin(['FOF', '货币市场基金', '其他基金'])]  # 剔除
    df_target = df_target[df_target['FundTypeCode'] != 145010]  # 剔除 其他QDII基金
    logger.info(f'[del_type] df_target: {len(df_target)}')

    # 20230531 运作满整年的才参与当年的排名
    # 排名 RankYTD
    if report_date.endswith('12-31'):
        year_start = report_date[:4] + '-01-01'
        df_tmp = df_target[df_target['EstablishDate'] <= year_start][['InnerCode', 'FundTypeCode', 'WANVProfitRateYTD']]

        s_asset = compute_avg_asset(df_nav, report_date)
        df_tmp = df_tmp[df_tmp['InnerCode'].isin(s_asset)]

        df_tmp['rank'] = df_tmp.groupby('FundTypeCode')['WANVProfitRateYTD'].rank(ascending=False, method='min')
        s = df_tmp.groupby('FundTypeCode')['WANVProfitRateYTD'].count()
        s.name = 'cnt'
        df_cnt = s.to_frame()
        df_tmp = df_tmp.join(df_cnt, on='FundTypeCode')
        df_tmp['rank'] = df_tmp.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
        df_tmp = df_tmp.rename(columns={'rank': 'RankYTD'})
        df_target = df_target.join(df_tmp[['InnerCode', 'RankYTD']].set_index('InnerCode'), on='InnerCode')
        df_target['RankYTD'] = df_target['RankYTD'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)

    # T-1年数据 -----------------------------------------------
    df_t_1 = df[df['EndDate'] == report_date_t_1].rename(columns={'WANVProfitRate': 'WANVProfitRateYM1'})
    logger.info(f'df_t_1: {len(df_t_1)}')
    df_t_1 = df_t_1[pd.isna(df_t_1['ExpireDate']) | (df_t_1['ExpireDate'] > report_date_t_1)]
    logger.info(f'[del_expire] df_t_1: {len(df_t_1)}')
    # df_t_1 = df_t_1[df_t_1['InnerCode'].isin(df_target['InnerCode'])]
    # logger.info(f'[target] df_t_1: {len(df_t_1)}')

    # 合并基金类型
    sql = f'''select InnerCode, FundType as FundTypeCode
              from {tn_type_change} 
              where StartDate <= '{report_date_t_1}' and (EndDate is null or EndDate > '{report_date_t_1}')
        '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'[T-1] df_type: {len(df_type)}')

    df_t_1 = df_t_1.join(df_type.set_index('InnerCode'), on='InnerCode')

    # T-1 排名
    year_start = report_date_t_1[:4] + '-01-01'
    df_tmp = df_t_1[df_t_1['EstablishDate'] <= year_start][['InnerCode', 'FundTypeCode', 'WANVProfitRateYM1']]

    s_asset = compute_avg_asset(df_nav, report_date_t_1)
    df_tmp = df_tmp[df_tmp['InnerCode'].isin(s_asset)]

    df_tmp['rank'] = df_tmp.groupby('FundTypeCode')['WANVProfitRateYM1'].rank(ascending=False, method='min')
    s = df_tmp.groupby('FundTypeCode')['WANVProfitRateYM1'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()
    df_tmp = df_tmp.join(df_cnt, on='FundTypeCode')
    df_tmp['RankYM1'] = df_tmp.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    df_t_1 = df_t_1.join(df_tmp[['InnerCode', 'RankYM1']].set_index('InnerCode'), on='InnerCode')

    df_target = df_target.join(df_t_1[['InnerCode', 'WANVProfitRateYM1', 'RankYM1']].set_index('InnerCode'), on='InnerCode')

    # T-2年数据 -----------------------------------------------
    df_t_2 = df[df['EndDate'] == report_date_t_2].rename(columns={'WANVProfitRate': 'WANVProfitRateYM2'})
    logger.info(f'df_t_2: {len(df_t_2)}')
    df_t_2 = df_t_2[pd.isna(df_t_2['ExpireDate']) | (df_t_2['ExpireDate'] > report_date_t_2)]
    logger.info(f'[del_expire] df_t_2: {len(df_t_2)}')
    # df_t_2 = df_t_2[df_t_2['InnerCode'].isin(df_target['InnerCode'])]
    # logger.info(f'[target] df_t_2: {len(df_t_2)}')

    # 合并基金类型
    sql = f'''select InnerCode, FundType as FundTypeCode
              from {tn_type_change} 
              where StartDate <= '{report_date_t_2}' and (EndDate is null or EndDate > '{report_date_t_2}')
        '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'[T-2] df_type: {len(df_type)}')

    df_t_2 = df_t_2.join(df_type.set_index('InnerCode'), on='InnerCode')

    # T-2 排名
    year_start = report_date_t_2[:4] + '-01-01'
    df_tmp = df_t_2[df_t_2['EstablishDate'] <= year_start][['InnerCode', 'FundTypeCode', 'WANVProfitRateYM2']]

    s_asset = compute_avg_asset(df_nav, report_date_t_2)
    df_tmp = df_tmp[df_tmp['InnerCode'].isin(s_asset)]

    df_tmp['rank'] = df_tmp.groupby('FundTypeCode')['WANVProfitRateYM2'].rank(ascending=False, method='min')
    s = df_tmp.groupby('FundTypeCode')['WANVProfitRateYM2'].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()

    df_tmp = df_tmp.join(df_cnt, on='FundTypeCode')
    # logger.info(f'df_tmp: {df_tmp[df_tmp["FundTypeCode"] == 151010].sort_values(by="rank")}')  # debug

    df_tmp['RankYM2'] = df_tmp.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    df_t_2 = df_t_2.join(df_tmp[['InnerCode', 'RankYM2']].set_index('InnerCode'), on='InnerCode')

    df_target = df_target.join(df_t_2[['InnerCode', 'WANVProfitRateYM2', 'RankYM2']].set_index('InnerCode'), on='InnerCode')

    # 20230605 对于单一类型下参与排名的样本不超过10的，不进行排名
    df_target['RankYM1'] = df_target['RankYM1'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)
    df_target['RankYM2'] = df_target['RankYM2'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)

    # # 首字母小写
    # cols = [c[0].lower() + c[1:] for c in df_target.columns]
    # df_target = df_target.rename(columns=dict(zip(df_target.columns, cols)))

    logger.info(f'df_target: {len(df_target)}')
    logger.info(df_target.head())

    return df_target


def write_db(df):
    table_name = 'SHZQ_CLS_BD_WANVProfitRate'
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


def cls_bd_wanvprofitrate():
    logger.info(f'cls_bd_wanvprofitrate -----------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'flag: {flag}  run_day: {run_day}')
    logger.info(f'report_date: {report_date}')
    # # debug
    # flag = True
    # run_day = '2023-04-04'

    if flag:
        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_wanvprofitrate()
