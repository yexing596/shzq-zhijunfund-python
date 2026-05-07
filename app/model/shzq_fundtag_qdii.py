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
    table_name = 'SHZQ_FundTagChange_QDII'
    n = len(df)
    logger.info(f'{table_name} df_new: {n}')

    if n > 0:
        # 插入新数据
        engine = DbUtil.get_engine('jywinnet')

        df.to_sql(table_name, engine, if_exists='append', index=False)

        logger.info(f'{table_name} new_data write done')

    else:
        logger.info(f'{table_name} no data')


def process_group(group):
    max_pub = group['ExecuteDate'].max()
    min_pub_in_group = group['ExecuteDate'].min()

    latest_record = group[group['ExecuteDate'] == max_pub].iloc[0]

    processed = latest_record.copy()
    processed['ExecuteDate'] = min_pub_in_group

    return processed


def get_market_fundtag(df):
    market_rules = {
        121310: [22, 23, 25, 41, 42, 44, 47, 49, 51, 53, 58, 60, 61, 62, 4901, 4902, 6201, 6202],  # 新兴市场
        121311: [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 21, 39, 40],  # 大中华
        121312: [26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 43, 45, 48, 50, 54, 56, 57, 59, 2801, 3101, 3102, 3601,
                 3602, 3603, 3604, 3605, 5001, 5002],  # 欧美
        121313: [19, 20, 24, 37, 38, 46, 52, 4601, 4602, 4603],  # 亚太
        121314: [1, 18]  # 全球
    }
    df['CancelDate'] = df['CancelDate'].fillna('2099-12-31')

    mapping = {value: category for category, values in market_rules.items() for value in values}
    df.loc[df['FundTag'].isna(), 'FundTag'] = df['SecuMarket'].map(mapping)
    df['FundTag'] = df['FundTag'].fillna(121314)

    group_keys = ['InnerCode', 'ExecuteDate', 'CancelDate', 'IfExecuted', 'FundTag']
    grouped = df.groupby(group_keys, as_index=False)['TopInvestRatio'].sum()

    def process_inner_group(inner_df):
        # 找出Ratio≥0.6的记录
        valid_records = inner_df[inner_df['TopInvestRatio'] >= 0.6]

        if not valid_records.empty:
            # 返回Ratio最大的记录
            return valid_records.nlargest(1, 'TopInvestRatio')
        else:
            # 构造默认记录（保留第一个分组的其他字段值）
            default_record = inner_df.iloc[0:1].copy()
            default_record['FundTag'] = 121314
            default_record['TopInvestRatio'] = inner_df['TopInvestRatio'].iloc[0]
            return default_record

    # 应用处理逻辑
    result_df = grouped.groupby(
        ['InnerCode', 'ExecuteDate', 'CancelDate', 'IfExecuted'],
        group_keys=False
    ).apply(process_inner_group)

    result_df = result_df.groupby(['InnerCode', 'FundTag'], group_keys=False).apply(process_group)

    return result_df.reset_index(drop=True)


RULES_VERSION = {
    'v1': [  # 141020
        (121314, ['全球', '环球', '海外', '境外', '标普中国新经济']),
        (121310, ['新兴市场', '印度', '越南', '东南亚']),
        (121312, ['美国', '欧洲', '德国', '标普生物科技']),
        (121313, ['亚洲', '亚太', '沙特', '日经']),
        (121311, ['中华', '香港', '恒生', '中债', '中证综合债', '中证全债']),
    ],
    'v2': [  # 141010, 142010, 145010, 143010
        (121314, ['全球', '环球', '海外', '境外']),
        (121310, ['新兴市场', '印度', '越南', '东南亚']),
        (121312, ['美国', '欧洲', '德国', '纳斯达克', '纳指', '罗素', '标准普尔', '标普']),
        (121313, ['亚洲', '亚太', '日本', '韩国', '以色列', '澳大利亚', '沙特']),
        (121311, ['中华', '香港', '恒生', '金龙']),
    ]
}


def get_name_fundtag(name, rules_version='v1'):
    # 如果是Series输入（来自groupby），逐元素处理
    if isinstance(name, pd.Series):
        return name.apply(lambda x: get_name_fundtag(x, rules_version))

    name = str(name).strip()

    # v1版本优先匹配的特殊关键字列表
    v1_priority_keywords = [
        '中证香港美国上市中美科技人民币指数',
        '中证香港美国上市中美科技指数',
        '彭博巴克莱新兴市场美元债中国总回报指数',
        '彭博巴克莱新兴市场亚洲高等级美元信用债指数'
    ]

    # v1版本优先匹配逻辑
    if rules_version == 'v1':
        if any(priority_keyword in name for priority_keyword in v1_priority_keywords):
            return 121314  # 直接返回全局标签

    # 获取指定版本的规则
    try:
        name_rules = RULES_VERSION[rules_version]
    except KeyError:
        raise ValueError(f"未知规则版本: {rules_version}，可用版本: {list(RULES_VERSION.keys())}")

    matched_tags = []

    # 检查所有匹配规则
    for tag_id, keywords in name_rules:
        if any(keyword in name for keyword in keywords):
            matched_tags.append(tag_id)

    # 应用优先级逻辑
    if len(matched_tags) == 1:
        return matched_tags[0]
    else:
        return None


def shzq_fundtag_qdii():
    logger.info(f'shzq_fundtag_qdii ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql = """
    select DISTINCT a.InnerCode,a.FundType,a.StartDate,a.EndDate,d.ChiName,a.IfExecuted IfEffected,b.TracedIndexCode,
    SUBSTRING_INDEX(d1.ChiName, '(', 1) IndexName,c.SecuMarket,b.TopInvestRatio,b.ExecuteDate,b.CancelDate,b.IfExecuted
    from jywinnet.MFE_FundTypeChangeII a
    left join jydb.MF_InvestTargetCriterion b
    on a.InnerCode = b.InnerCode and b.InvestTarget = 90
    left join jydb.LC_IndexBasicInfo c 
    on b.TracedIndexCode = c.IndexCode
    join jydb.SecuMain d
    on a.InnerCode = d.InnerCode
    join jydb.SecuMain d1
    on b.TracedIndexCode = d1.InnerCode
    where a.FundType in (141010,141020,142010,143010,145010)
    order by a.InnerCode;
    """
    df = pd.read_sql(sql, engine)

    #QDII指数投资股票基金
    df_141020 = df.loc[df['FundType'] == 141020, :].drop_duplicates().copy().reset_index(drop=True)
    if not df_141020.empty:
        df_141020['CancelDate'] = df_141020['CancelDate'].fillna('2099-12-31')
        df_141020['FundTag'] = df_141020['IndexName'].apply(lambda x: get_name_fundtag(x, rules_version='v1'))
        df_141020 = get_market_fundtag(df_141020)
        df_141020 = df_141020[['InnerCode', 'ExecuteDate', 'CancelDate', 'IfExecuted', 'FundTag']]. \
            dropna(subset=['FundTag']).drop_duplicates(). \
            rename(columns={'ExecuteDate': 'StartDate', 'CancelDate': 'EndDate', 'IfExecuted': 'IfEffected'}). \
            reset_index(drop=True)

    else:
        df_141020 = pd.DataFrame()

    #QDII主动投资股票基金、QDII混合基金、其他QDII基金、QDII主动投资债券基金
    df_name = df.loc[df['FundType'] != 141020, :].drop_duplicates().copy().reset_index(drop=True)
    df_name['CancelDate'] = df_name['CancelDate'].fillna('2099-12-31')

    df_name['FundTag'] = df_name['ChiName'].apply(lambda x: get_name_fundtag(x, rules_version='v2'))
    df_nametag = df_name[['InnerCode', 'StartDate', 'EndDate', 'IfEffected', 'FundTag']]\
        .dropna(subset=['FundTag']).drop_duplicates().reset_index(drop=True)

    df_index_name = df_name[df_name['FundTag'].isna()].drop(columns=['FundTag']).reset_index(drop=True)

    if not df_index_name.empty:
        df_index_name['FundTag'] = df_index_name['IndexName'].apply(lambda x: get_name_fundtag(x, rules_version='v1'))
        df_index_nametag = get_market_fundtag(df_index_name)
        df_index_nametag = df_index_nametag[['InnerCode', 'ExecuteDate', 'CancelDate', 'IfExecuted', 'FundTag']].\
            dropna(subset=['FundTag']).drop_duplicates().\
            rename(columns={'ExecuteDate': 'StartDate', 'CancelDate': 'EndDate', 'IfExecuted': 'IfEffected'}).\
            reset_index(drop=True)
        df_rest = pd.concat([df_nametag, df_index_nametag], axis=0, ignore_index=True)
    else:
        df_rest = df_nametag

    df = pd.concat([df_141020, df_rest], axis=0, ignore_index=True)
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df.loc[df['EndDate'].dt.year == 2099, 'EndDate'] = None
    df = df.drop_duplicates()

    commodity_qdii = pd.read_sql("""
    select DISTINCT InnerCode from zhijunfund.fund_labels where label = '商品'
    """, engine)
    df = df[~df['InnerCode'].isin(commodity_qdii['InnerCode'])]

    mapping = {121310: '新兴市场', 121311: '大中华', 121312: '欧美', 121313: '亚太', 121314: '全球'}
    df['FundTagName'] = df['FundTag'].map(mapping)
    df['FundTag'] = df['FundTag'].astype(int)
    df['IfEffected'] = df['IfEffected'].astype(int)

    qdii_existed = pd.read_sql("""
    select InnerCode,FundTag,IfEffected
    from SHZQ_FundTagChange_QDII where left(FundTag,4) = 1213
    """, engine)
    diff = df.merge(qdii_existed, on=['InnerCode', 'IfEffected', 'FundTag'], how='left', indicator=True)
    df = diff[diff['_merge'] == 'left_only'].drop('_merge', axis=1)
    df = df[df['IfEffected'] == 1]

    try:
        write_db(df)
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_fundtag_qdii()
