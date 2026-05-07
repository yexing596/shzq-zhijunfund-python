#! usr/bin/env python3
# -*- coding:utf-8 -*-

import numpy as np
import pandas as pd
import traceback
import pdb
from app.utils import DbUtil
from app.common.log import logger

pd.set_option('display.max_columns', 20)
pd.set_option('display.width', 200)

# 20230706 基金经理属性标签-基金到任日期
# 每日更新：每日23点跑前一交易日的数据（增删改机制，非全量覆盖）


def fm_label_accession():
    logger.info(f'fm_label_accession -----------------------------')
    try:
        engine = DbUtil.get_engine('jywinnet')
        df = read_data(engine)
        df = process_date(df)
        update_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


def read_data(engine):

    # 读取基金产品属性标签 --------------------------------
    tn = 'SHZQ_FundTagChange'
    sql = f'''select InnerCode, FundTag, StartDate, EndDate from {tn} 
              where FundTag in (101810,101811,101812,101813,101814,101815,101816,101817,101818)    
        '''
    df_tag = pd.read_sql(sql, engine)
    logger.info(f'df_tag: {len(df_tag)}')

    df_tag = combine_period(df_tag)
    logger.info(f'[combine_period] df_tag: {len(df_tag)}')
    # pdb.set_trace()

    # 读取基金和基金经理的对应关系 -----------------------
    tn = 'jydb.MF_FundManagerNew'
    sql = f'''select distinct InnerCode, PersonalCode, AccessionDate, DimissionDate from {tn} 
              where PostName=1        
    '''
    df_fm = pd.read_sql(sql, engine)
    logger.info(f'df_fm: {len(df_fm)}')

    # 剔除未成立的基金
    tn = 'jydb.MF_FundArchives'
    sql = f'''select distinct InnerCode, EstablishmentDate from {tn} '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')
    df_not_founded = df_info[df_info['EstablishmentDate'].isna()]
    logger.info(f'df_not_founded: {len(df_not_founded)}')

    df_fm = df_fm[~df_fm['InnerCode'].isin(df_not_founded['InnerCode'])]
    logger.info(f'[founded] df_fm: {len(df_fm)}')

    # 合并 -------------------------------------------------------------
    # df_fm:  InnerCode, PersonalCode, AccessionDate, DimissionDate
    # df_tag: InnerCode, FundTag, StartDate, EndDate
    df_target = df_fm.join(df_tag.set_index('InnerCode'), on='InnerCode')
    logger.info(f'df_target: {len(df_target)}')

    df_target = df_target[df_target['FundTag'].notna()]
    logger.info(f'[with_tag] df_target: {len(df_target)}')
    logger.info(df_target.sample(3))

    return df_target


def combine_period(df_tag):
    # df_tag: InnerCode, FundTag, StartDate, EndDate
    tmp = df_tag.groupby(['InnerCode', 'FundTag'])['StartDate'].count()
    tmp.name = 'cnt'
    df_tag = df_tag.join(tmp, on=['InnerCode', 'FundTag'])
    df_tag1 = df_tag[df_tag['cnt'] == 1]
    logger.info(f'df_tag1: {len(df_tag1)}')
    df_tag2 = df_tag[df_tag['cnt'] > 1]
    logger.info(f'df_tag2: {len(df_tag2)}')
    del df_tag1['cnt']
    del df_tag2['cnt']

    def combine(df):
        df_tmp = df.sort_values(by='StartDate')
        merged = [(df_tmp['StartDate'].iloc[0], df_tmp['EndDate'].iloc[0])]
        for i in range(1, len(df_tmp)):
            start = df_tmp['StartDate'].iloc[i]
            end = df_tmp['EndDate'].iloc[i]
            if start == merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))

        merged_df = pd.DataFrame(merged, columns=['StartDate', 'EndDate'])
        return merged_df

    df_combine = df_tag2.groupby(['InnerCode', 'FundTag']).apply(combine).reset_index()
    df_combine = df_combine[['InnerCode', 'FundTag', 'StartDate', 'EndDate']]
    logger.info(f'df_combine: {len(df_combine)}')

    df_combine = df_tag1.append(df_combine)
    return df_combine


def process_date(df_target):
    # InnerCode, PersonalCode, AccessionDate, DimissionDate, FundTag, StartDate, EndDate
    rep_dict = {101810: 10103100, 101811: 10103101, 101812: 10103102, 101813: 10103103, 101814: 10103104,
                101815: 10103105, 101816: 10103106, 101817: 10103107, 101818: 10103108}
    df_target = df_target.replace({'FundTag': rep_dict})
    df_target = df_target.rename(columns={'FundTag': 'Attribute'})

    TMP_DATE = pd.to_datetime('2199-12-30', format='%Y-%m-%d')
    df_target = df_target.fillna({'DimissionDate': TMP_DATE})

    # 剔除没有时间交集的数据
    cond = (df_target['AccessionDate'] < df_target['EndDate']) & (df_target['DimissionDate'] > df_target['StartDate'])
    # logger.info(df_target[~cond].sample(5))
    df_target = df_target[cond]
    logger.info(f'[with_overlap] df_target: {len(df_target)}')
    # logger.info(df_target.sample(5))

    # tmp = df_target[df_target["AccessionDate"] < df_target["StartDate"]]
    # logger.info(f'AccessionDate < StartDate: {len(tmp)}')
    # logger.info(tmp.sample(5))
    # logger.info(df_target[df_target['PersonalCode']==101013755])

    # df_target['AccessionDate'] = np.where(df_target['AccessionDate'] < df_target['StartDate'], df_target['StartDate'],
    #                                       df_target['AccessionDate'])
    df_target['AccessionDate'] = df_target.apply(lambda x: max(x['AccessionDate'], x['StartDate']), axis=1)
    df_target['DimissionDate'] = df_target.apply(lambda x: min(x['DimissionDate'], x['EndDate']), axis=1)
    # logger.info(df_target.sample(5))
    # logger.info(df_target[df_target['PersonalCode'] == 101013755])
    df_target = df_target.replace({'DimissionDate': {TMP_DATE: pd.NaT}})
    logger.info(f'df_target: {len(df_target)}')
    df_target = df_target[['PersonalCode', 'Attribute', 'InnerCode', 'AccessionDate', 'DimissionDate']]
    df_target = df_target.drop_duplicates()
    logger.info(f'[drop_duplicates] df_target: {len(df_target)}')
    # pdb.set_trace()

    return df_target


# 增删改 ----------------------------------------------
def update_db(df):
    # PersonalCode, Attribute, InnerCode, AccessionDate, DimissionDate
    table_name = 'SHZQ_FMAttribute_FundAccession'
    engine = DbUtil.get_engine('jywinnet')

    # 查询表中的老数据
    sql = f'''select PersonalCode, Attribute, InnerCode, AccessionDate, DimissionDate
              from {table_name}      
        '''
    df_old = pd.read_sql(sql, engine)
    cnt_old = len(df_old)
    logger.info(f'df_old: {cnt_old}')

    if cnt_old == 0:
        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        if len(df) > 0:
            df_old['AccessionDate'] = pd.to_datetime(df_old['AccessionDate'])
            df_old['DimissionDate'] = pd.to_datetime(df_old['DimissionDate'])
            # 对比新老数据，增删改操作
            key_fields = ['PersonalCode', 'Attribute', 'InnerCode', 'AccessionDate']
            df_old_k = df_old[key_fields].drop_duplicates()
            df_k = df[key_fields].drop_duplicates()
            logger.info(f'df_old_k: {len(df_old_k)}')
            logger.info(f'df_k: {len(df_k)}')

            # 删除
            logger.info(f'delete -------------------------')
            df_del = pd.merge(df_old_k, df_k, how='outer', indicator=True).loc[lambda x: x['_merge'] == 'left_only']
            df_del = df_del.drop('_merge', axis=1)
            logger.info(f'df_del: {len(df_del)}')

            if len(df_del) > 0:
                logger.info(df_del.sample(1))
                tuple_str = str(tuple(df_del.to_records(index=False))).replace(',)', ')')
                key_str = str(tuple(key_fields)).replace("'", '')
                sql_del = f'''delete from {table_name} where {key_str} in {tuple_str} '''
                with engine.connect() as conn:
                    conn.execute(sql_del)
                logger.info(f'old_data delete done')

            # 新增
            logger.info(f'insert -------------------------')
            df_insert = pd.merge(df_k, df_old_k, how='outer', indicator=True).loc[lambda x: x['_merge'] == 'left_only']
            df_insert = df_insert.drop('_merge', axis=1)
            logger.info(f'df_insert: {len(df_insert)}')

            if len(df_insert) > 0:
                df_insert = df_insert.join(df.set_index(key_fields), on=key_fields)
                logger.info(f'[db] df_insert: {len(df_insert)}')
                logger.info(df_insert.sample(1))
                df_insert.to_sql(table_name, engine, if_exists='append', index=False)
                logger.info(f'new_data insert done')

            # 更新
            logger.info(f'update -------------------------')
            df_intersection = pd.merge(df_old_k, df_k, how='inner')
            df = df_intersection.join(df.set_index(key_fields), on=key_fields)
            df_old = df_intersection.join(df_old.set_index(key_fields), on=key_fields)

            # df['DimissionDate'] = df['DimissionDate'].astype('datetime64[ns]')
            # logger.info(df.dtypes)
            # logger.info(df.sample(3))
            # logger.info(df_old.dtypes)
            # logger.info(df_old.sample(3))

            df_update = pd.merge(df, df_old, how='outer', indicator=True).loc[lambda x: x['_merge'] == 'left_only']
            df_update = df_update.drop('_merge', axis=1)
            logger.info(f'df_update: {len(df_update)}')

            if len(df_update) > 0:
                logger.info(df_update.sample(1))
                with engine.connect() as conn:
                    for (PersonalCode, Attribute, InnerCode, AccessionDate, DimissionDate) in tuple(df_update.to_records(index=False)):
                        if pd.isna(DimissionDate):
                            sql_update = f'''update {table_name} set DimissionDate=null
                                                where PersonalCode={PersonalCode} and Attribute={Attribute} 
                                                and InnerCode={InnerCode} and AccessionDate = '{AccessionDate}'
                                        '''
                        else:
                            sql_update = f'''update {table_name} set DimissionDate='{DimissionDate}'
                                    where PersonalCode={PersonalCode} and Attribute={Attribute} 
                                    and InnerCode={InnerCode} and AccessionDate = '{AccessionDate}'
                            '''
                        conn.execute(sql_update)
                logger.info(f'update done')

        else:
            logger.info(f'no new_data')


if __name__ == '__main__':
    fm_label_accession()
