#! usr/bin/env python3
# -*- coding:utf-8 -*-

from datetime import date, timedelta
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *
import uuid

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def get_pf_distribution(nav_df, existing_dist_df):
    # 首先按fund_id分组，然后在每个基金内按price_date排序
    nav_df_sorted = nav_df.sort_values(['fund_id', 'price_date']).copy()

    # 在每个基金分组内计算上一条记录的price_date
    nav_df_sorted['prev_price_date'] = nav_df_sorted.groupby('fund_id')['price_date'].shift(1)
    nav_df_sorted['prev2_price_date'] = nav_df_sorted.groupby('fund_id')['price_date'].shift(2)

    # 4. 初步筛选 (distribution > 0.002 且不在现有分红表中)
    candidate_dist = nav_df_sorted[
        (nav_df_sorted['distribution'] > 0.002) &
        (~nav_df_sorted[['fund_id', 'price_date']].apply(tuple, 1).isin(
            existing_dist_df[['fund_id', 'distribute_date']].apply(tuple, 1))
         )
        ].copy()

    # 5. 添加额外筛选条件
    result_list = []
    for _, row in candidate_dist.iterrows():
        fund_id = row['fund_id']
        price_date = row['price_date']
        prev_price_date = row['prev_price_date']  # 这里就是实际的上一条记录日期
        prev2_price_date = row['prev2_price_date']  # 这里就是实际的上一条记录日期

        # 获取当前记录和前一天的记录
        fund_nav = nav_df_sorted[
            (nav_df_sorted['fund_id'] == fund_id) &
            (nav_df_sorted['price_date'].isin([prev_price_date, price_date]))].sort_values('price_date')

        # 条件1: 当前和前一天nav/cumulative_nav_withdrawal > 0
        if len(fund_nav) == 2:
            current = fund_nav.iloc[1]
            prev_day = fund_nav.iloc[0]

            # 检查正值条件
            nav_positive = (current['nav'] > 0) and (prev_day['nav'] > 0)
            cum_positive = (current['cumulative_nav_withdrawal'] > 0) and \
                           (prev_day['cumulative_nav_withdrawal'] > 0)

            # 计算前一天的分红结果
            prev_dist = (prev_day['cumulative_nav_withdrawal'] -
                         nav_df_sorted[(nav_df_sorted['fund_id'] == fund_id) &
                                (nav_df_sorted['price_date'] == prev2_price_date)]
                         ['cumulative_nav_withdrawal'].values[0] if not nav_df_sorted[
                (nav_df_sorted['fund_id'] == fund_id) &
                (nav_df_sorted['price_date'] == prev2_price_date)
                ].empty else np.nan) - \
                        (prev_day['nav'] - nav_df_sorted[
                            (nav_df_sorted['fund_id'] == fund_id) &
                            (nav_df_sorted['price_date'] == prev2_price_date)]
                        ['nav'].values[0] if not nav_df_sorted[
                            (nav_df_sorted['fund_id'] == fund_id) &
                            (nav_df_sorted['price_date'] == prev2_price_date)
                            ].empty else np.nan)

            # 条件2: 前一天分红结果 ≥ -0.002
            dist_condition = (pd.isna(prev_dist)) or (prev_dist >= -0.002)

            # 如果满足所有条件则保留
            if nav_positive and cum_positive and dist_condition:
                result_list.append({
                    'fund_id': fund_id,
                    'distribute_date': price_date,
                    'distribution': row['distribution'],
                    'distribute_type': 1,
                    'source_type': 3,
                    'creator_id': 1,
                    'updator_id': 1
                })

    result_df = pd.DataFrame(result_list)

    return result_df


def pf_distribution():
    """
    计算基金分红数据并应用所有筛选条件
    """
    logger.info(f'pf_distribution ------------------------------------------------')
    engine = DbUtil.get_engine('priv_fund')
    # 1. 从数据库获取原始NAV数据
    nav_query = """
    SELECT 
        fund_id, 
        price_date, 
        nav, 
        cumulative_nav_withdrawal,
        isvalid
    FROM ppw.NAV 
    WHERE isvalid = 1
    ORDER BY fund_id, price_date
    """
    nav_df = pd.read_sql(nav_query, engine)
    nav_df['price_date'] = pd.to_datetime(nav_df['price_date'])

    # 2. 计算distribution值
    nav_df['prev_cum_withdrawal'] = nav_df.groupby('fund_id')['cumulative_nav_withdrawal'].shift(1)
    nav_df['prev_nav'] = nav_df.groupby('fund_id')['nav'].shift(1)
    nav_df['distribution'] = (nav_df['cumulative_nav_withdrawal'] - nav_df['prev_cum_withdrawal']) - \
                             (nav_df['nav'] - nav_df['prev_nav'])

    dist_query = """
    SELECT 
        fund_id, 
        distribute_date 
    FROM priv_fund.distribution_review
    UNION
    select fund_id, 
        distribute_date 
    FROM priv_fund.distribution where source_type in (1,2)
    """
    existing_dist_df_review = pd.read_sql(dist_query, engine)
    existing_dist_df_review['distribute_date'] = pd.to_datetime(existing_dist_df_review['distribute_date'])
    df_review = get_pf_distribution(nav_df, existing_dist_df_review)

    if not df_review.empty:
        query = """
        SELECT fund_id, distribute_date FROM priv_fund.distribution where source_type in (1,2)
        """
        filter_df = pd.read_sql(query, engine)
        filter_df['distribute_date'] = pd.to_datetime(filter_df['distribute_date'])
        df_review = df_review.merge(filter_df, on=['fund_id', 'distribute_date'], how='left', indicator=True)
        df_review = df_review[df_review['_merge'] == 'left_only'].drop(['_merge'], axis=1)
        df_review = df_review.reset_index(drop=True)
        df_review = df_review.drop(columns=['creator_id', 'updator_id'])

        df_info = pd.read_sql("""
        select a.fund_id,a.fund_name,a.fund_short_name,a.trust_id manager_id,b.company_name manager_name,a.register_number 
        from pf_fund_info a
        left join ppw.PVN_COMPANY_INFO b
        on a.trust_id = b.company_id
        """, engine)
        df_review = pd.merge(df_review, df_info, on='fund_id', how='inner')

        nav_info = pd.read_sql("""
        SELECT 
            fund_id, 
            price_date, 
            nav unit_nv,  
            cumulative_nav_withdrawal accumulated_unit_nv    
        FROM ppw.NAV 
        WHERE isvalid = 1
        ORDER BY fund_id, price_date
        """, engine)
        nav_info['price_date'] = pd.to_datetime(nav_info['price_date'])
        df_review = pd.merge(df_review, nav_info, left_on=['fund_id', 'distribute_date'], right_on=['fund_id', 'price_date'], how='inner')
        df_review = df_review.drop(columns=['price_date'])

        df_review['create_user_name'] = 'superadmin'
        df_review['update_user_name'] = 'superadmin'
        df_review['update_nick_name'] = '系统账户'
        df_review['review_type'] = 1
        df_review['review_id'] = df_review.apply(lambda x: uuid.uuid4().hex, axis=1)
        df_review['last_update_uuid'] = df_review.apply(lambda x: uuid.uuid4().hex, axis=1)

        logger.info(df_review)
        DbHandleUtil.save('distribution_review', df_review, 'priv_fund', False)

    existing_dist_df = pd.read_sql(dist_query, engine)
    existing_dist_df['distribute_date'] = pd.to_datetime(existing_dist_df['distribute_date'])
    df = get_pf_distribution(nav_df, existing_dist_df)
    if not df.empty:
        logger.info(df)
        DbHandleUtil.save('distribution', df, 'priv_fund', False)


def check_distribution_issues(df1, df2):
    """
    检查分红数据的三种异常情况

    Parameters:
    df1: DataFrame, 包含基金净值数据
    df2: DataFrame, 包含分红数据

    Returns:
    DataFrame: 包含所有异常情况的记录
    """

    # 确保日期字段为datetime类型
    df1['price_date'] = pd.to_datetime(df1['price_date'])
    df2['distribute_date'] = pd.to_datetime(df2['distribute_date'])

    # 结果存储
    results = []

    # 情况一：检查重复分红
    # 计算每个fund_id在每个distribute_date的累计分红（小于等于当前日期的分红之和）
    df2_sorted = df2.sort_values(['fund_id', 'distribute_date'])

    # 为每个基金每个分红日期计算累计分红
    cumulative_distributions = []
    for fund_id in df2_sorted['fund_id'].unique():
        fund_data = df2_sorted[df2_sorted['fund_id'] == fund_id].copy()
        for i in range(len(fund_data)):
            current_date = fund_data.iloc[i]['distribute_date']
            cumulative_dist = fund_data[fund_data['distribute_date'] <= current_date]['distribution'].sum()
            cumulative_distributions.append({
                'fund_id': fund_id,
                'distribute_date': current_date,
                'cumulative_distribution': cumulative_dist
            })

    df2_cumulative = pd.DataFrame(cumulative_distributions)

    # 合并净值数据和分红数据
    merged = pd.merge(df1, df2, left_on=['fund_id', 'price_date'],
                      right_on=['fund_id', 'distribute_date'], how='inner')

    # 合并累计分红数据
    merged_with_cumulative = pd.merge(merged, df2_cumulative,
                                      on=['fund_id', 'distribute_date'],
                                      how='left')

    # 计算条件：(nav + 累计分红) - cumulative_nav_withdrawal > 0.002
    condition1 = (merged_with_cumulative['nav'] + merged_with_cumulative['cumulative_distribution'] -
                  merged_with_cumulative['cumulative_nav_withdrawal']) > 0.002

    # 筛选符合条件的记录
    case1_records = merged_with_cumulative[condition1].copy()

    # 只保留每个fund_id最早日期的记录
    if not case1_records.empty:
        case1_records = case1_records.sort_values(['fund_id', 'price_date'])
        case1_earliest = case1_records.groupby('fund_id').first().reset_index()

        for _, row in case1_earliest.iterrows():
            results.append({
                'fund_id': row['fund_id'],
                'abnormal_date': row['price_date'],
                'abnormal_type1': 1,
                'abnormal_type2': 0,
                'abnormal_type3': 0,
                'abnormal_description': '存在分红多录入的情况，（（单位净值+累计分红）-累计净值）>0.002',
                'source_type': 3,
                'distribute_type': 1,
                'distribute_date': row['distribute_date'],
                'distribution': row['distribution'],
                'unit_nv': row['nav'],
                'accumulated_unit_nv': row['cumulative_nav_withdrawal'],
            })

    # 情况二：检查分红异常（只检查有分红数据的情况）
    # 按fund_id和日期排序
    df1_sorted = df1.sort_values(['fund_id', 'price_date'])

    # 计算前一日的数据
    df1_sorted['prev_nav'] = df1_sorted.groupby('fund_id')['nav'].shift(1)
    df1_sorted['prev_cumulative_nav_withdrawal'] = df1_sorted.groupby('fund_id')['cumulative_nav_withdrawal'].shift(1)

    # 只合并有分红的数据（inner join）
    df1_with_dist = pd.merge(df1_sorted, df2,
                             left_on=['fund_id', 'price_date'],
                             right_on=['fund_id', 'distribute_date'],
                             how='inner')

    # 计算条件：只检查有分红数据的记录
    condition2 = (
                         (df1_with_dist['cumulative_nav_withdrawal'] - df1_with_dist[
                             'prev_cumulative_nav_withdrawal']) -
                         (df1_with_dist['nav'] - df1_with_dist['prev_nav']) -
                         df1_with_dist['distribution']
                 ) > 0.001

    # 筛选有前一日数据的记录（排除第一行）
    valid_records = df1_with_dist[df1_with_dist['prev_nav'].notna() & condition2]

    for _, row in valid_records.iterrows():
        results.append({
            'fund_id': row['fund_id'],
            'abnormal_date': row['price_date'],
            'abnormal_type1': 0,
            'abnormal_type2': 1,
            'abnormal_type3': 0,
            'abnormal_description': '已入库的分红与后台计算的分红存在较大差异，（（当日累计净值-上一日累计净值）-（当日单位净值-上一日单位净值）-当日分红）>0.001',
            'source_type': 3,
            'distribute_type': 1,
            'distribute_date': row['distribute_date'],
            'distribution': row['distribution'],
            'unit_nv': row['nav'],
            'accumulated_unit_nv': row['cumulative_nav_withdrawal'],
        })

    # 情况三：检查除权日（更精确的条件）
    # 首先处理分红日期的数据
    df1_sorted = df1.sort_values(['fund_id', 'price_date']).copy()

    # 合并分红数据，标记分红日期
    df1_with_dist_info = pd.merge(df1_sorted, df2,
                                  left_on=['fund_id', 'price_date'],
                                  right_on=['fund_id', 'distribute_date'],
                                  how='left')
    df1_with_dist_info['has_distribution'] = df1_with_dist_info['distribution'].notna()

    # 为每个记录添加上一日的nav和cumulative_nav_withdrawal
    df1_with_dist_info['prev_date'] = df1_with_dist_info.groupby('fund_id')['price_date'].shift(1)
    df1_with_dist_info['prev_nav'] = df1_with_dist_info.groupby('fund_id')['nav'].shift(1)
    df1_with_dist_info['prev_cumulative_nav_withdrawal'] = df1_with_dist_info.groupby('fund_id')[
        'cumulative_nav_withdrawal'].shift(1)

    # 筛选分红日期的记录
    dist_dates = df1_with_dist_info[df1_with_dist_info['has_distribution']].copy()

    # 条件1：分红当天及前一个date的nav和cumulative_nav_withdrawal不小于等于零
    condition3a = (
            (dist_dates['nav'] > 0) &
            (dist_dates['cumulative_nav_withdrawal'] > 0) &
            (dist_dates['prev_nav'] > 0) &
            (dist_dates['prev_cumulative_nav_withdrawal'] > 0)
    )

    # 条件2：根据分红日期的前一个date计算的值不能小于-0.002
    calc_value = (
            (dist_dates['cumulative_nav_withdrawal'] - dist_dates['prev_cumulative_nav_withdrawal']) -
            (dist_dates['nav'] - dist_dates['prev_nav'])
    )
    condition3b = calc_value >= -0.002

    # 条件3：计算除权日条件（当日无分红且变化大于0.002）
    # 首先找到所有无分红的日子
    no_dist_dates = df1_with_dist_info[~df1_with_dist_info['has_distribution']].copy()

    # 计算除权日条件
    ex_dividend_condition = (
                                    (no_dist_dates['cumulative_nav_withdrawal'] - no_dist_dates[
                                        'prev_cumulative_nav_withdrawal']) -
                                    (no_dist_dates['nav'] - no_dist_dates['prev_nav'])
                            ) > 0.002

    potential_ex_dividend = no_dist_dates[ex_dividend_condition & no_dist_dates['prev_nav'].notna()]

    # 创建分红日期集合用于快速查找（只包含满足条件的分红日期）
    valid_dist_dates = dist_dates[condition3a & condition3b]
    valid_dist_dates_set = set(zip(valid_dist_dates['fund_id'], valid_dist_dates['price_date']))

    # 检查除权日：当前日期无分红，且前一个price_date是有效的分红日期
    for _, row in potential_ex_dividend.iterrows():
        fund_id = row['fund_id']
        current_date = row['price_date']
        prev_date = row['prev_date']

        # 检查前一个price_date是否是有效的分红日期
        if prev_date and pd.notna(prev_date):
            prev_day_is_valid_dist = (fund_id, prev_date) in valid_dist_dates_set

            if prev_day_is_valid_dist:
                results.append({
                    'fund_id': fund_id,
                    'abnormal_date': current_date,
                    'abnormal_type1': 0,
                    'abnormal_type2': 0,
                    'abnormal_type3': 1,
                    'abnormal_description': '除权日单位净值或累计净值填写异常',
                    'source_type': 3,
                    'distribute_type': 1,
                    'distribute_date': row['distribute_date'],
                    'distribution': row['distribution'],
                    'unit_nv': row['nav'],
                    'accumulated_unit_nv': row['cumulative_nav_withdrawal'],
                })

    # 创建结果DataFrame
    result_df = pd.DataFrame(results)

    return result_df


def pf_distribution_abnormal():
    logger.info(f'pf_distribution_abnormal ------------------------------------------------')
    engine = DbUtil.get_engine('priv_fund')
    nav_query = """
    SELECT 
        fund_id, 
        price_date, 
        nav, 
        cumulative_nav_withdrawal
    FROM ppw.NAV 
    WHERE isvalid = 1
    ORDER BY fund_id, price_date
    """
    nav_df = pd.read_sql(nav_query, engine)
    nav_df['price_date'] = pd.to_datetime(nav_df['price_date'])

    dist_query = """
    SELECT d.fund_id, d.distribute_date, d.distribution FROM priv_fund.distribution d
    """
    existing_dist_df = pd.read_sql(dist_query, engine)
    existing_dist_df['distribute_date'] = pd.to_datetime(existing_dist_df['distribute_date'])

    df = check_distribution_issues(nav_df, existing_dist_df)

    if not df.empty:
        query = """
        SELECT fund_id, distribute_date FROM priv_fund.distribution where source_type in (1,2)
        """
        filter_df = pd.read_sql(query, engine)
        filter_df['distribute_date'] = pd.to_datetime(filter_df['distribute_date'])
        df = df.merge(filter_df, on=['fund_id', 'distribute_date'], how='left', indicator=True)
        df = df[df['_merge'] == 'left_only'].drop(['_merge', 'distribute_date'], axis=1)
        df = df.reset_index(drop=True)

        logger.info(df)

        DbHandleUtil.save('pvn_fund_distribution_abnormal', df, 'priv_fund', False, ext_sql="""
                                    delete from pvn_fund_distribution_abnormal""")


def pf_distribution_abnormal_single(request_id, type, fund_id):
    engine = DbUtil.get_engine('priv_fund')
    nav_query = f"""
    SELECT 
        fund_id, 
        price_date, 
        nav, 
        cumulative_nav_withdrawal
    FROM ppw.NAV 
    WHERE isvalid = 1 and fund_id = '{fund_id}'
    ORDER BY fund_id, price_date
    """
    nav_df = pd.read_sql(nav_query, engine)
    nav_df['price_date'] = pd.to_datetime(nav_df['price_date'])

    dist_query = f"""
    SELECT d.fund_id, d.distribute_date, d.distribution FROM priv_fund.distribution d
    where fund_id = '{fund_id}'
    """
    existing_dist_df = pd.read_sql(dist_query, engine)
    existing_dist_df['distribute_date'] = pd.to_datetime(existing_dist_df['distribute_date'])

    df = check_distribution_issues(nav_df, existing_dist_df)

    if not df.empty:
        query = """
        SELECT fund_id, distribute_date FROM priv_fund.distribution where source_type in (1,2)
        """
        filter_df = pd.read_sql(query, engine)
        filter_df['distribute_date'] = pd.to_datetime(filter_df['distribute_date'])
        df = df.merge(filter_df, on=['fund_id', 'distribute_date'], how='left', indicator=True)
        df = df[df['_merge'] == 'left_only'].drop(['_merge', 'distribute_date'], axis=1)
        df = df.reset_index(drop=True)

        logger.info(df)

        DbHandleUtil.save('pvn_fund_distribution_abnormal', df, 'priv_fund', False, ext_sql=f"""
                                    delete from pvn_fund_distribution_abnormal where fund_id = '{fund_id}'""")


if __name__ == '__main__':
    pf_distribution()
    pf_distribution_abnormal()
    request_id = 111
    type = 222
    fund_id = 'HF0000BBSP'
    ss = pf_distribution_abnormal_single(request_id, type, fund_id)
