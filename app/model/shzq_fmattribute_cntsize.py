#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import pdb
import pandas as pd
import traceback
from app.utils import DbUtil
from app.common.log import logger


# 20251202 对于没有规模的基金，也要纳入统计数量范围
# 20230627 基金经理属性标签下的基金数量和规模统计
# 每日更新：每日凌晨1点跑前一交易日的数据（节假日重复跑-覆盖老数据）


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


# 获取交易日：start之前的第n个交易日
def get_trading_day_nth_before(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate < '{start}' 
              order by TradingDate desc limit {n}
            '''  # 降序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 20230628 获取主代码基金
def get_main_fund(df_fund_target):
    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    # logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    # logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    return s


def fm_label_cnt_size():
    logger.info(f'fm_label_cnt_size -----------------------------')

    try:
        engine = DbUtil.get_engine('jywinnet')
        end_date = get_last_tradingday(engine)
        # # debug
        # end_date = '2023-06-30'
        logger.info(f'end_date: {end_date}')

        # 读取基金和基金经理的对应关系
        tn = 'jydb.MF_FundManagerNew'
        sql = f'''select distinct InnerCode, PersonalCode from {tn} 
                  where AccessionDate<='{end_date}' and (DimissionDate is null or DimissionDate>'{end_date}') 
                    and PostName=1        
        '''
        df_fm = pd.read_sql(sql, engine)
        logger.info(f'df_fm: {len(df_fm)}')

        # 剔除未成立的基金
        # 20240722 统计口径取已成立未终止的基金
        # 20251126 修改sql
        tn = 'jydb.MF_FundArchives'
        # sql = f'''select distinct InnerCode, EstablishmentDate, MainCode, SecuCode from {tn}
        # where EstablishmentDate <= '{end_date}' and (ExpireDate > '{end_date}' or ExpireDate is null)'''
        sql = f'''select distinct InnerCode, EstablishmentDate, MainCode, SecuCode from {tn} 
                  where ExpireDate > '{end_date}' or ExpireDate is null'''
        df_info = pd.read_sql(sql, engine)
        logger.info(f'df_info: {len(df_info)}')

        s_main = get_main_fund(df_info)
        logger.info(f's_main: {len(s_main)}')

        df_not_founded = df_info[df_info['EstablishmentDate'].isna()]
        logger.info(f'df_not_founded: {len(df_not_founded)}')

        df_fm = df_fm[~df_fm['InnerCode'].isin(df_not_founded['InnerCode'])]
        logger.info(f'[founded] df_fm: {len(df_fm)}')
        # pdb.set_trace()

        # 20230713 数量仅统计主代码基金
        df_fund_target = df_info[df_info['InnerCode'].isin(df_fm['InnerCode'])]
        logger.info(f'df_fund_target: {len(df_fund_target)}')

        # 添加成立日期
        df_fm = df_fm.join(df_info[['InnerCode', 'EstablishmentDate']].set_index('InnerCode'), on='InnerCode')

        # 读取基金产品属性标签
        tn = 'SHZQ_FundTagChange'
        sql = f'''select InnerCode, FundTag from {tn} 
                  where FundTag in (101810,101811,101812,101813,101814,101815,101816,101817,101818) 
                    and StartDate<='{end_date}' and (EndDate is null or EndDate>'{end_date}')      
        '''
        df_tag = pd.read_sql(sql, engine)
        logger.info(f'df_tag: {len(df_tag)}')

        # df_target: PersonalCode, InnerCode, FundTag, EstablishmentDate ---------------------------
        df_target = df_fm.join(df_tag.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df_target: {len(df_target)}')

        df_target = df_target[df_target['FundTag'].notna()]
        logger.info(f'[tag_not_null] df_target: {len(df_target)}')

        # REITS
        logger.info(f'REITS ---------------------')
        tn = 'jydb.MF_FundArchivesAttach'
        sql = f'''select distinct InnerCode from {tn} 
                  where TypeCode=84 and StartDate<='{end_date}' and (EndDate is null or EndDate>'{end_date}')'''
        df_reits = pd.read_sql(sql, engine)
        logger.info(f'df_reits: {len(df_reits)}')

        df_target_reits = df_target[df_target['InnerCode'].isin(df_reits['InnerCode'])]
        logger.info(f'df_target_reits: {len(df_target_reits)}')

        df_code = df_target_reits["InnerCode"].drop_duplicates()
        logger.info(f'[reits] df_code: {len(df_code)}')
        code_str = str(tuple(df_code)).replace(',)', ')')

        table_name = 'jydb.MF_NetValue'
        sql = f'''select a.InnerCode, a.NV from (
                    select InnerCode, NV, ROW_NUMBER() OVER (PARTITION BY InnerCode ORDER BY EndDate DESC) as row_num
                    from {table_name} where InnerCode in {code_str}
                    ) a
                  where a.row_num=1
            '''
        df_nv = pd.read_sql(sql, engine)
        logger.info(f'df_nv: {len(df_nv)}')

        df_target_reits = df_target_reits.join(df_nv.set_index('InnerCode'), on='InnerCode')
        df_reits_nv_null = df_target_reits[df_target_reits['NV'].isna()]
        # df_target_reits: PersonalCode, InnerCode, FundTag, NV
        df_target_reits = df_target_reits[df_target_reits['NV'].notna()]
        del df_target_reits['EstablishmentDate']

        df_target = df_target[~df_target['InnerCode'].isin(df_reits['InnerCode'])]
        logger.info(f'[not_reits] df_target: {len(df_target)}')
        del df_reits_nv_null['NV']
        df_target = df_target.append(df_reits_nv_null)  # NV为空的REITS基金合并到剩余部分
        logger.info(f'[append] df_target: {len(df_target)}')

        # --------------------------------------------
        # 获取最新基金规模 MF_SharesChange.EndShares * MF_NetValue.UnitNV
        table_name = 'jydb.MF_SharesChange'
        sql = f'''select a.InnerCode, a.EndShares, a.EndDate from ( 
                    select InnerCode, EndShares, EndDate, 
                            ROW_NUMBER() OVER (PARTITION BY InnerCode ORDER BY EndDate DESC) as row_num
                    from {table_name} where StatPeriod=993
                  ) a 
                  where a.row_num = 1
            '''
        df_shares = pd.read_sql(sql, engine)
        logger.info(f'df_shares: {len(df_shares)}')

        df_target = df_target.join(df_shares.set_index('InnerCode'), on='InnerCode')

        # df_target: PersonalCode, InnerCode, FundTag, EstablishmentDate, EndShares, EndDate
        # 拆分两部分，一部分是份额日期小于成立日期，另一部分大于等于成立日期
        df_target_p0 = df_target[pd.isna(df_target['EndDate'])]
        logger.info(f'df_target_p0: {len(df_target_p0)}')

        df_target_p1 = df_target[df_target['EndDate'] < df_target['EstablishmentDate']]
        df_target_p2 = df_target[df_target['EndDate'] >= df_target['EstablishmentDate']]
        logger.info(f'df_target_p1: {len(df_target_p1)}')
        logger.info(f'df_target_p2: {len(df_target_p2)}')
        del df_target_p1['EstablishmentDate']
        del df_target_p2['EstablishmentDate']

        # 处理第一部分：取最小EndDate对应的UnitNV
        logger.info(f'df_target_p1 -------------------------')
        df_code = df_target_p1["InnerCode"].drop_duplicates()
        logger.info(f'[df_target_p1] df_code: {len(df_code)}')
        code_str = str(tuple(df_code)).replace(',)', ')')

        table_name = 'jydb.MF_NetValue'
        sql = f'''select InnerCode, EndDate, UnitNV from {table_name}
                  where InnerCode in {code_str}
            '''
        df_nv = pd.read_sql(sql, engine)
        logger.info(f'df_nv: {len(df_nv)}')

        # 取最小EndDate下的单位净值
        s_tmp = df_nv.groupby('InnerCode').apply(lambda x: x[x['EndDate'] == x['EndDate'].min()]['UnitNV'].iloc[0])
        s_tmp.name = 'UnitNV'
        # df_target_p1: PersonalCode, InnerCode, FundTag, EndShares, EndDate, UnitNV
        df_target_p1 = df_target_p1.join(s_tmp, on='InnerCode')
        # print(df_target_p1.sample(5))

        s_unitnv_null = df_target_p1[df_target_p1["UnitNV"].isna()]["InnerCode"].drop_duplicates()
        logger.info(f'[df_target_p1] s_unitnv_null should be zero: {len(s_unitnv_null)}')

        # 处理第二部分：净值数据 取不早于 基金份额EndDate 的最新日期对应的净值
        logger.info(f'df_target_p2 -------------------------')
        s_cnt = df_target_p2['EndDate'].value_counts()
        date_most = s_cnt.idxmax()  # 获取最大数量对应的日期
        date_min = s_cnt.index.min()
        date_max = s_cnt.index.max()
        logger.info(f'date_most: {date_most}')
        logger.info(f'date_min:{date_min}')
        logger.info(f'date_max: {date_max}')

        # 对于第二部分，再次划分为两个小部分
        df_target_p21 = df_target_p2[df_target_p2['EndDate'] > date_most]
        df_target_p22 = df_target_p2[df_target_p2['EndDate'] <= date_most]

        logger.info(f'df_target_p21 -----------------')
        if not df_target_p21.empty:
            df_target_p21 = merge_unit_nv(df_target_p21, date_most, date_max, engine)
            logger.info(f'df_target_p21: {len(df_target_p21)}')
            logger.info(df_target_p21.sample(3))

        logger.info(f'df_target_p22 -----------------')
        start_day = get_trading_day_nth_before(date_most, 5, engine)  # 前推5个交易日
        logger.info(f'start_day: {start_day}')
        if not df_target_p22.empty:
            df_target_p22 = merge_unit_nv(df_target_p22, start_day, date_most, engine)
            logger.info(f'df_target_p22: {len(df_target_p22)}')
            logger.info(df_target_p22.sample(3))

        if df_target_p21.empty:
            df_target_p2 = df_target_p22
        elif df_target_p22.empty:
            df_target_p2 = df_target_p21
        else:
            df_target_p2 = df_target_p21.append(df_target_p22)
        logger.info(f'df_target_p2: {len(df_target_p2)}')

        s_unitnv_null = df_target_p2[df_target_p2["UnitNV"].isna()]["InnerCode"].drop_duplicates()
        null_cnt = len(s_unitnv_null)
        logger.info(f's_unitnv_null: {null_cnt}')

        # 补充查询单位净值为空的数据
        if null_cnt > 0:
            logger.info(f'unitnv_null supplement ------------------------')
            df_target_nv = df_target_p2[~df_target_p2['InnerCode'].isin(s_unitnv_null)]

            df_target_nullnv = df_target_p2[df_target_p2['InnerCode'].isin(s_unitnv_null)]
            df_target_nullnv = df_target_nullnv[['InnerCode', 'PersonalCode', 'FundTag', 'EndShares', 'EndDate']]
            logger.info(f'df_target_nullnv: {len(df_target_nullnv)}')

            start_day = get_trading_day_nth_before(date_min, 100, engine)  # 前推100个交易日
            logger.info(f'start_day: {start_day}')
            df_target_nullnv = merge_unit_nv(df_target_nullnv, start_day, date_max, engine)
            logger.info(f'df_target_nullnv: {len(df_target_nullnv)}')
            logger.info(df_target_nullnv.sample(3))

            df_target_p2 = df_target_nv.append(df_target_nullnv)
            logger.info(f'df_target_nv: {len(df_target_nv)}')
            logger.info(f'df_target_p2: {len(df_target_p2)}')

            s_unitnv_null = df_target_nullnv[df_target_nullnv["UnitNV"].isna()]["InnerCode"].drop_duplicates()
            logger.info(f's_unitnv_null should be zero: {len(s_unitnv_null)}')

        # 合并三部分
        logger.info(f'union -------------------------')
        df_target_p1['NV'] = df_target_p1['EndShares'] * df_target_p1['UnitNV']
        df_target_p2['NV'] = df_target_p2['EndShares'] * df_target_p2['UnitNV']
        df_target_p1 = df_target_p1[['PersonalCode', 'InnerCode', 'FundTag', 'NV']]
        df_target_p2 = df_target_p2[['PersonalCode', 'InnerCode', 'FundTag', 'NV']]
        df_target_p0 = df_target_p0[['PersonalCode', 'InnerCode', 'FundTag']]
        df_target_p0['NV'] = None

        df_all = df_target_reits.append([df_target_p0, df_target_p1, df_target_p2])
        logger.info(f'df_all: {len(df_all)}')
        logger.info(df_all.sample(3))

        # 基金数量和规模统计
        df = fund_stat(df_all, s_main)
        df['EndDate'] = end_date
        logger.info(df.sample(3))
        write_db(df)

    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


def fund_stat(df_all, s_main):

    rep_dict = {101810: 10103100, 101811: 10103101, 101812: 10103102, 101813: 10103103, 101814: 10103104,
                101815: 10103105, 101816: 10103106, 101817: 10103107, 101818: 10103108}
    df_all_mc = df_all[df_all['InnerCode'].isin(s_main)]
    logger.info(f'[main_code] df_all_mc: {len(df_all_mc)}')
    s_cnt = df_all_mc.groupby(['PersonalCode', 'FundTag'])['InnerCode'].count()
    s_cnt.name = 'FundCnt'
    logger.info(f's_cnt: {len(s_cnt)}')

    s_size = df_all.groupby(['PersonalCode', 'FundTag'])['NV'].sum(min_count=1)
    s_size.name = 'FundSize'
    logger.info(f's_size: {len(s_size)}')
    df = s_cnt.reset_index().join(s_size, on=['PersonalCode', 'FundTag'])
    df = df.replace({'FundTag': rep_dict})
    df = df.rename(columns={'FundTag': 'Attribute'})

    return df


def merge_unit_nv(df_target, start_day, end_day, engine):
    s_code = df_target["InnerCode"].drop_duplicates()
    logger.info(f's_code: {len(s_code)}')
    code_str = str(tuple(s_code)).replace(',)', ')')

    table_name = 'jydb.MF_NetValue'
    sql = f'''select InnerCode, EndDate, UnitNV from {table_name}
              where InnerCode in {code_str} and EndDate>='{start_day}' and EndDate<='{end_day}'
        '''
    df_nv = pd.read_sql(sql, engine)
    logger.info(f'df_nv: {len(df_nv)}')

    df_nv = df_nv.sort_values(by='EndDate')
    df = df_target.sort_values(by='EndDate')

    # df_target_p2: PersonalCode, InnerCode, FundTag, EndShares, EndDate, UnitNV
    df = pd.merge_asof(df, df_nv, on='EndDate', by='InnerCode')
    return df


def write_db(df):
    # EndDate, PersonalCode, Attribute, FundCnt, FundSize
    table_name = 'SHZQ_FMAttribute_FundCntSize'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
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


if __name__ == '__main__':
    fm_label_cnt_size()
