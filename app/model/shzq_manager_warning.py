#! usr/bin/env python3
# -*- coding:utf-8 -*-

import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *
from datetime import datetime


pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def calculate_all_change_scale_chunked(df1, df2, chunk_size=1000):
    """分块处理大规模数据"""

    # 获取所有唯一的变更记录
    unique_changes = df1[['PersonalCode', 'ChangeDate']].drop_duplicates()

    # 分块处理
    chunks = [unique_changes[i:i + chunk_size] for i in range(0, len(unique_changes), chunk_size)]

    scale_results = []

    for i, chunk in enumerate(chunks):
        print(f"处理第 {i + 1}/{len(chunks)} 块，共 {len(chunk)} 条记录")

        chunk_result = process_chunk_scale(chunk, df1, df2)
        scale_results.append(chunk_result)

    # 合并所有结果
    total_scale_df = pd.concat(scale_results, ignore_index=True)

    # 合并回原始数据
    df1_with_scale = df1.merge(total_scale_df, on=['PersonalCode', 'ChangeDate'], how='left')
    df1_with_scale['total_scale_at_change'] = df1_with_scale['total_scale_at_change'].fillna(0)

    return df1_with_scale


def process_chunk_scale(chunk, df1, df2):
    """处理单个数据块"""
    # 获取这个块中所有经理的基金信息
    personal_codes = chunk['PersonalCode'].unique()
    manager_funds_chunk = df1[df1['PersonalCode'].isin(personal_codes)][['PersonalCode', 'SecuCode']].drop_duplicates()

    # 合并规模数据
    merged_chunk = chunk.merge(manager_funds_chunk, on='PersonalCode', how='left') \
        .merge(df2, left_on='SecuCode', right_on='secucode', how='left')

    # 筛选有效数据
    merged_chunk = merged_chunk[
        (merged_chunk['end_date'] <= merged_chunk['ChangeDate']) &
        (merged_chunk['size'].notna())
        ]

    # 找到每个基金在变更日期前的最新规模
    latest_scale_chunk = merged_chunk.sort_values(['PersonalCode', 'SecuCode', 'ChangeDate', 'end_date']) \
        .groupby(['PersonalCode', 'SecuCode', 'ChangeDate']) \
        .tail(1)

    # 计算总规模
    total_scale_chunk = latest_scale_chunk.groupby(['PersonalCode', 'ChangeDate'])['size'] \
        .sum() \
        .reset_index() \
        .rename(columns={'size': 'total_scale_at_change'})

    return total_scale_chunk


def identify_influential_fund_manager_changes(df1, df2, df3):
    """
    识别影响力较大的基金经理变更

    Parameters:
    df1: 基金经理变更数据，包含 PersonalCode, Name, SecuAbbr, SecuCode, AccessionDate, DimissionDate
    df2: 规模数据，包含 PersonalCode, size_no_MF
    df3: 获奖数据，包含 PersonalCode, appraisal_org_code, year, award_name, winner_type

    Returns:
    包含异动说明的DataFrame
    """
    # 预处理数据
    df1 = preprocess_df1(df1)
    df2 = preprocess_df2(df2)
    df3 = preprocess_df3(df3)

    # 预先计算所有变更记录在变更时点的规模
    df1_with_scale = calculate_all_change_scale_chunked(df1, df2)
    df1_with_scale['is_earliest'] = (
        df1_with_scale[df1_with_scale['ChangeType'] == '增聘']
        .sort_values('ChangeDate')
        .groupby('PersonalCode')['ChangeDate']
        .transform(lambda x: x == x.min())
    )
    df1_with_scale.loc[df1_with_scale['is_earliest'] == True, 'total_scale_at_change'] = 0
    df1_with_scale = df1_with_scale.drop('is_earliest', axis=1)

    df1_with_award = df1_with_scale.copy()
    df1_with_scale = df1_with_scale[df1_with_scale['total_scale_at_change'] >= 100]

    # 获取影响力较大的基金经理 - 基于预先计算的规模
    # influential_managers = get_influential_managers(df1_with_scale, df3)
    df1_with_scale_columns = df1_with_scale.columns.tolist()
    df1_with_award['change_date_year'] = df1_with_award['ChangeDate'].dt.year
    df1_with_award = df1_with_award.merge(df3, on='PersonalCode', how='inner')
    df1_with_award = df1_with_award[(df1_with_award['change_date_year'] > df1_with_award['year']) &
                                              (df1_with_award['change_date_year'] <= df1_with_award[
                                                  'year'] + 3)]
    df1_with_award = df1_with_award[df1_with_scale_columns].drop_duplicates()
    result = pd.concat([df1_with_scale, df1_with_award], ignore_index=True, sort=False)
    influential_changes = result.drop_duplicates(keep='first')

    # 筛选影响力较大的变更记录
    # influential_changes = df1_with_scale[df1_with_scale['PersonalCode'].isin(influential_managers)].copy()

    if influential_changes.empty:
        return pd.DataFrame()

    # 生成异动说明
    result_data = []

    # 按经理和ChangeDate分组
    grouped = influential_changes.groupby(['PersonalCode', 'ChangeDate'])

    for (personal_code, change_date), manager_group in grouped:
        # 确保manager_group是DataFrame
        if isinstance(manager_group, pd.Series):
            manager_group = manager_group.to_frame().T

        manager_name = manager_group['Name'].iloc[0]

        # 直接从manager_group中获取规模，无需重复计算
        total_scale = manager_group['total_scale_at_change'].iloc[0]

        # 获取变更类型和基金信息
        change_types = []
        funds_info_list = []

        for _, row in manager_group.iterrows():
            change_types.append(row['ChangeType'])
            funds_info = generate_single_fund_info(row, row['ChangeType'])
            funds_info_list.append(funds_info)

        # 获取获奖信息（不包含规模）
        manager_info = get_manager_info(personal_code, total_scale, df3)

        # 构建异动说明
        statement = build_change_statement(manager_name, change_date, change_types, funds_info_list, manager_info)

        # 添加到结果
        result_data.append({
            'PersonalCode': personal_code,
            'FundManager': manager_name,
            'EndDate': change_date,
            'PubDate': manager_group['PubDate'].iloc[0],
            'InvestAdvisorCode': manager_group['company_code'].iloc[
                0] if 'company_code' in manager_group.columns else '',
            'InvestAdvisorName': manager_group['company_simple'].iloc[
                0] if 'company_simple' in manager_group.columns else '',
            'AbnormalTypeCode': 2001,
            'AbnormalType': '影响力较大的基金经理变更',
            'AbnormalNote': statement,
        })

    # 创建结果DataFrame并按日期排序
    result_df = pd.DataFrame(result_data)
    result_df = result_df.sort_values('EndDate')

    return result_df


def preprocess_df1(df1):
    """预处理基金经理变更数据"""
    df = df1.copy()

    # 处理日期字段
    date_columns = ['AccessionDate', 'DimissionDate']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')

    # 创建变更记录（增聘和离任分开）
    accession_records = df[(df['AccessionDate'].notna()) & (df['AccessionDate'] >= df['EstablishmentDate'])].copy()
    accession_records['ChangeDate'] = accession_records['AccessionDate']
    accession_records['ChangeType'] = '增聘'
    accession_records.loc[accession_records['DimissionDate'] != '2099-12-31', 'PubDate'] = accession_records['AccessionDate']

    dimission_records = df[(df['DimissionDate'].notna()) & (df['DimissionDate'] <= df['ExpireDate'])].copy()
    dimission_records['ChangeDate'] = dimission_records['DimissionDate']
    dimission_records['ChangeType'] = '离任'

    # 合并
    all_changes = pd.concat([accession_records, dimission_records], ignore_index=True)

    return all_changes


def preprocess_df2(df2):
    """预处理规模数据 - 新的结构"""
    df = df2.copy()
    # 确保规模是数值类型
    if 'size' in df.columns:
        df['size'] = pd.to_numeric(df['size'], errors='coerce')

    # 确保日期字段正确
    if 'end_date' in df.columns:
        df['end_date'] = pd.to_datetime(df['end_date'], errors='coerce')

    return df


def preprocess_df3(df3):
    """预处理获奖数据"""
    df = df3.copy()
    # 筛选三大奖项
    award_codes = [16666, 16667, 14561]  # 金牛奖、金基金奖、明星基金奖
    df = df[df['appraisal_org_code'].isin(award_codes)]

    # 映射奖项代码到中文名称
    award_mapping = {
        16666: '金牛奖',
        16667: '金基金奖',
        14561: '明星基金奖'
    }
    df['award_type'] = df['appraisal_org_code'].map(award_mapping)

    return df


def get_influential_managers(df1_with_scale, df3):
    """获取影响力较大的基金经理列表"""
    influential_managers = set()

    # 条件I：规模大于100亿
    large_scale_managers = df1_with_scale[
        df1_with_scale['total_scale_at_change'] >= 100
        ]['PersonalCode'].unique()
    influential_managers.update(large_scale_managers)

    # 条件II：获奖基金经理
    if not df3.empty:
        award_managers = df3['PersonalCode'].unique()
        influential_managers.update(award_managers)

    return list(influential_managers)


def get_manager_info(personal_code, total_scale, df3):
    """获取基金经理的详细信息 - 简化版本，规模作为参数传入"""
    info = {
        'scale': total_scale,  # 直接使用传入的规模
        'awards': {
            'fund_awards': [],
            'manager_awards': []
        }
    }

    # 只处理获奖信息
    if not df3.empty:
        awards_info = df3[df3['PersonalCode'] == personal_code]

        for _, award in awards_info.iterrows():
            award_desc = f"{award['award_type']}（{award['award_name']}）"
            award_record = {
                'year': award['year'],
                'award_desc': award_desc,
                'winner_type': award['winner_type']
            }

            if award['winner_type'] == 2:  # 在管基金获奖
                info['awards']['fund_awards'].append(award_record)
            elif award['winner_type'] == 3:  # 基金经理获奖
                info['awards']['manager_awards'].append(award_record)

    # 按年份排序获奖记录
    for award_type in ['fund_awards', 'manager_awards']:
        info['awards'][award_type].sort(key=lambda x: x['year'], reverse=True)

    return info


def generate_single_fund_info(row, change_type):
    """生成单条记录的基金信息"""
    # 安全地获取数据
    if hasattr(row, 'get'):
        secu_abbr = row.get('SecuAbbr', '未知基金')
        secu_code = row.get('SecuCode', '')
    else:
        secu_abbr = getattr(row, 'SecuAbbr', '未知基金')
        secu_code = getattr(row, 'SecuCode', '')

    if secu_code and pd.notna(secu_code) and secu_code != '':
        return f"{secu_abbr}({secu_code})"
    else:
        return secu_abbr


def build_change_statement(manager_name, change_date, change_type, funds_info, manager_info):
    """构建完整的异动说明"""
    # 格式化日期
    if isinstance(change_date, pd.Timestamp):
        date_str = change_date.strftime('%Y-%m-%d')
        date_str = str(date_str)[:10]
        parts = date_str.split('-')
        date_str = f"{parts[0]}年{parts[1].lstrip('0')}月{parts[2].lstrip('0')}日"
    else:
        date_str = str(change_date)[:10]
        parts = date_str.split('-')
        date_str = f"{parts[0]}年{parts[1].lstrip('0')}月{parts[2].lstrip('0')}日"

    # 处理异动类型和对应的基金信息
    change_type_funds = {}
    for change_type, funds_info in zip(change_type, funds_info):
        if change_type not in change_type_funds:
            change_type_funds[change_type] = []
        change_type_funds[change_type].append(funds_info)

    # 构建异动说明
    if len(change_type_funds) == 1:
        # 单一异动类型
        change_type = list(change_type_funds.keys())[0]
        funds_info = "、".join(change_type_funds[change_type])

        if change_type == '增聘':
            action = "增聘为"
        else:
            action = "不再担任"

        statement = f"{manager_name}于{date_str}{action}{funds_info}的基金经理"
    else:
        # 多种异动类型
        statements = []

        # 按特定顺序处理异动类型（先增聘后不再担任）
        for change_type in ['增聘', '离任']:
            if change_type in change_type_funds:
                funds_info = "、".join(change_type_funds[change_type])

                if change_type == '增聘':
                    action = "增聘为"
                else:
                    action = "不再担任"

                statements.append(f"{action}{funds_info}的基金经理")

        # 安全地构建语句
        if len(statements) > 1:
            statement = f"{manager_name}于{date_str}{statements[0]}，{statements[1]}"
        else:
            statement = f"{manager_name}于{date_str}{statements[0]}"

    # 添加规模信息
    if manager_info['scale'] is not None:
        statement += f"；该基金经理变更前在管非货基金规模{manager_info['scale']:.0f}亿元"

    # 添加获奖信息
    fund_awards = manager_info['awards']['fund_awards']
    manager_awards = manager_info['awards']['manager_awards']

    if fund_awards:
        fund_award_text = format_awards_by_year(fund_awards, "在管基金获奖经历")
        statement += f"；{fund_award_text}"

    if manager_awards:
        manager_award_text = format_awards_by_year(manager_awards, "基金经理获奖经历")
        statement += f"；{manager_award_text}"

    return statement


def format_awards_by_year(awards, prefix):
    """按年份格式化获奖信息"""
    if not awards:
        return ""

    # 按年份分组
    year_groups = {}
    for award in awards:
        year = award['year']
        if year not in year_groups:
            year_groups[year] = []
        year_groups[year].append(award['award_desc'])

    # 构建年份描述
    year_descriptions = []
    for year in sorted(year_groups.keys(), reverse=True):
        awards_str = "、".join(year_groups[year])
        year_descriptions.append(f"{year}年曾获得{awards_str}")

    return f"{prefix}：{'，'.join(year_descriptions)}"


def get_manager_warning_2001():
    query = """
    select b.SecuCode,b.SecuAbbr,a.PersonalCode,a.Name,a.AccessionDate,a.DimissionDate,c.company_code,c.company_simple,
    d.EstablishmentDate,case when d.ExpireDate is null then '2099-12-31' else d.ExpireDate end as ExpireDate,a.InfoPublDate PubDate
    from jydb.MF_FundManagerNew a
    join jydb.SecuMain b on a.InnerCode = b.InnerCode
    left join zhijunfund.fund_manager_information c
    on a.PersonalCode = c.PersonalCode
    join jydb.MF_FundArchives d
    on a.InnerCode = d.InnerCode 
    where a.PostName = 1
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df1['AccessionDate'] = pd.to_datetime(df1['AccessionDate'])
    df1['DimissionDate'] = pd.to_datetime(df1['DimissionDate'])
    df1['EstablishmentDate'] = pd.to_datetime(df1['EstablishmentDate'])
    df1['ExpireDate'] = pd.to_datetime(df1['ExpireDate'])
    df1['PubDate'] = pd.to_datetime(df1['PubDate'])

    query = """
    select secucode,report_date end_date,size/100000000 size from fund_size     
    """
    df2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select manager_code PersonalCode,appraisal_org_code,YEAR(year) year,award_name,winner_type 
    from zhijunfund.manager_awards    
    """
    df3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    df = identify_influential_fund_manager_changes(df1, df2, df3)

    DbHandleUtil.save('SHZQ_ManagerWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_ManagerWarning where AbnormalTypeCode = 2001""")
    return 'success'


# 增强版：处理可能的数据缺失情况
def generate_departure_statements_enhanced(df):
    """
    增强版离任话术生成，处理数据缺失情况
    """
    df_processed = preprocess_departure_data_enhanced(df)

    result_data = []

    for _, row in df_processed.iterrows():
        note = generate_enhanced_departure_statement(row)

        result_data.append({
            'PersonalCode': row['PersonalCode'],
            'FundManager': row['ChineseName'],
            'InvestAdvisorCode': row.get('company_code', ''),
            'InvestAdvisorName': row.get('company_simple', ''),
            'EndDate': row['DimissionDate'],
            'PubDate': row['PubDate'],
            'AbnormalTypeCode': 2002,
            'AbnormalType': '基金经理在管产品全部离任',
            'AbnormalNote': note,
        })

    return pd.DataFrame(result_data)


def format_date_to_chinese(date_obj):
    """
    将日期格式化为中文年月日格式
    例如：2023-12-31 -> "2023年12月31日"
    """
    if pd.isna(date_obj):
        return "未知日期"

    try:
        if isinstance(date_obj, str):
            dt = datetime.strptime(date_obj, '%Y-%m-%d')
        elif hasattr(date_obj, 'strftime'):
            dt = date_obj
        else:
            dt = pd.Timestamp(date_obj)

        # 去除前导零
        year = dt.year
        month = str(dt.month).lstrip('0')
        day = str(dt.day).lstrip('0')

        return f"{year}年{month}月{day}日"
    except:
        return str(date_obj)


def preprocess_departure_data_enhanced(df):
    """增强版数据预处理"""
    df_processed = df.copy()

    # 处理日期字段
    if 'DimissionDate' in df_processed.columns:
        df_processed['DimissionDate'] = pd.to_datetime(df_processed['DimissionDate'], errors='coerce')
    else:
        df_processed['DimissionDate'] = pd.NaT

    if 'LastReportDate' in df_processed.columns:
        df_processed['LastReportDate'] = pd.to_datetime(df_processed['LastReportDate'], errors='coerce')
    else:
        df_processed['LastReportDate'] = pd.NaT

    # 处理数值字段，设置默认值
    if 'FundNumber' not in df_processed.columns:
        df_processed['FundNumber'] = pd.NA
    else:
        df_processed['FundNumber'] = pd.to_numeric(df_processed['FundNumber'], errors='coerce')

    if 'LastReportSize' not in df_processed.columns:
        df_processed['LastReportSize'] = pd.NA
    else:
        df_processed['LastReportSize'] = pd.to_numeric(df_processed['LastReportSize'], errors='coerce')

    # 处理姓名
    if 'ChineseName' not in df_processed.columns:
        df_processed['ChineseName'] = '未知基金经理'

    return df_processed


def generate_enhanced_departure_statement(row):
    """生成增强版离任话术，处理数据缺失"""
    # 获取基金经理姓名
    manager_name = row.get('ChineseName', '未知基金经理')

    # 格式化离任日期
    if pd.isna(row['DimissionDate']):
        dimission_date_str = "未知日期"
    else:
        dimission_date_str = format_date_to_chinese(row['DimissionDate'])

    # 格式化最近报告日期
    if pd.isna(row['LastReportDate']):
        last_report_date_str = "未知日期"
    else:
        last_report_date_str = format_date_to_chinese(row['LastReportDate'])

    # 处理基金数量
    if pd.isna(row['FundNumber']):
        fund_number_str = "未知"
    else:
        fund_number = int(row['FundNumber'])
        fund_number_str = f"{fund_number}"

    # 处理规模
    if pd.isna(row['LastReportSize']):
        size_str = "未知"
    else:
        size = float(row['LastReportSize'])
        if size.is_integer():
            size_str = f"{int(size)}"
        else:
            size_str = f"{size:.2f}".rstrip('0').rstrip('.')
            if size_str.endswith('.'):
                size_str = size_str[:-1]

    # 生成话术
    statement = (f"{manager_name}基金经理于{dimission_date_str}其在管产品全部离任，"
                 f"截止最近一期季报时点（{last_report_date_str}）"
                 f"该基金经理在管产品按主代码计算有{fund_number_str}只、在管规模合计为{size_str}亿元。")

    return statement


def get_manager_warning_2002():
    query = """
    select distinct a.*,b.FundNumber,c.LastReportDate,c.LastReportSize,d.ChineseName,d.company_code,d.company_simple,
    e.InfoPublDate PubDate from
    (select PersonalCode, Max(DimissionDate) as DimissionDate from jydb.MF_FundManagerNew 
    where PostName = 1
    group by PersonalCode HAVING SUM(CASE when DimissionDate is null then 1 else 0 END) = 0) a
    join
    (select t.* from 
    (select Count(distinct c.MainCode) as FundNumber, PersonalCode from jydb.MF_FundManagerNew a
    join
    (select manager_code, Max(report_date) as report_date from zhijunfund.manager_size group by manager_code) b
    on a.PersonalCode = b.manager_code
    join jydb.MF_FundArchives c
    on a.InnerCode = c.InnerCode
    where a.PostName = 1 and a.AccessionDate <= b.report_date and (a.DimissionDate > b.report_date or a.DimissionDate is null)
    group by a.PersonalCode) t
    where t.FundNumber > 1) b 
    on a.PersonalCode = b.PersonalCode
    join
    (select a.manager_code as PersonalCode, a.report_date as LastReportDate, round(a.size/100000000, 2) as LastReportSize 
    from zhijunfund.manager_size a 
    join (select manager_code, Max(report_date) as report_date from zhijunfund.manager_size group by manager_code) b 
    on a.report_date=b.report_date and a.manager_code=b.manager_code) c
    on a.PersonalCode = c.PersonalCode
    join zhijunfund.fund_manager_information d
    on a.PersonalCode = d.PersonalCode    
    join jydb.MF_FundManagerNew e 
    on a.PersonalCode = e.PersonalCode and a.DimissionDate = e.DimissionDate
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['DimissionDate'] = pd.to_datetime(df['DimissionDate'])
    df['LastReportDate'] = pd.to_datetime(df['LastReportDate'])

    df = generate_departure_statements_enhanced(df)

    DbHandleUtil.save('SHZQ_ManagerWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_ManagerWarning where AbnormalTypeCode = 2002""")
    return 'success'


# 增强版：处理特殊情况
def process_penalties_enhanced(df):
    """
    增强版处罚记录处理，包含更多验证和格式化
    """
    # 复制数据
    df_processed = df.copy()

    # 预处理所有字段
    df_processed = preprocess_enhanced(df_processed)

    # 定义分组字段
    groupby_columns = ['PersonalCode', 'ChineseName', 'company_code', 'company_simple', 'BeginDate', 'EventCode']

    # 确保分组字段存在
    available_groupby_columns = [col for col in groupby_columns if col in df_processed.columns]

    # 按指定字段分组并生成话术
    grouped_results = []

    for group_key, group_data in df_processed.groupby(available_groupby_columns):
        # 生成话术
        event_note = generate_enhanced_statement(group_data)

        # 创建结果行（使用分组的第一行数据）
        first_row = group_data.iloc[0]
        result_row = {
            'PersonalCode': first_row.get('PersonalCode'),
            'ChineseName': first_row.get('ChineseName'),
            'company_code': first_row.get('company_code'),
            'company_simple': first_row.get('company_simple'),
            'BeginDate': first_row.get('BeginDate'),
            'PubDate': first_row.get('PubDate'),
            'AbnormalNote': event_note
        }

        grouped_results.append(result_row)

    result_df = pd.DataFrame(grouped_results)

    return result_df


def preprocess_enhanced(df):
    """
    增强版数据预处理
    """
    df_processed = df.copy()

    # 确保必要的字段存在，如果不存在则创建默认值
    required_columns = {
        'PenalTypeNew': '未知处罚',
        'IllegalType': '未知违规类型',
        'ChineseName': '未知基金经理'
    }

    for col, default_value in required_columns.items():
        if col not in df_processed.columns:
            df_processed[col] = default_value

    # 处理编码字段，确保为数值类型用于排序
    code_columns = ['PenalCode', 'IllegalCode']
    for col in code_columns:
        if col in df_processed.columns:
            # 将编码转换为数值，无法转换的设为最大值（排在最后）
            df_processed[col] = pd.to_numeric(df_processed[col], errors='coerce')
            df_processed[col] = df_processed[col].fillna(999999)
        else:
            # 如果编码字段不存在，创建默认编码（按出现顺序）
            df_processed[col] = range(1, len(df_processed) + 1)

    return df_processed


def generate_enhanced_statement(group):
    """生成增强版话术 - 针对分组数据"""
    try:
        # 获取分组的第一行数据用于基本信息
        first_row = group.iloc[0]

        # 日期格式化
        date_info = format_date_to_chinese(first_row.get('BeginDate'))

        # 获取基本信息
        name = first_row.get('ChineseName', '未知基金经理')

        # 处理多条记录的情况 - 按处罚类型分组
        penalty_dict = {}

        # 按PenalCode和IllegalCode排序
        sorted_group = group.sort_values(['PenalCode', 'IllegalCode'])

        for _, row in sorted_group.iterrows():
            penalty = row.get('PenalTypeNew', '未知处罚')
            illegal = row.get('IllegalType', '未知违规类型')
            illegal_code = row.get('IllegalCode', 999999)

            # 按处罚类型分组，记录违规类型及其对应的编码
            if penalty not in penalty_dict:
                penalty_dict[penalty] = []

            # 添加违规类型和编码的元组
            penalty_dict[penalty].append((illegal_code, illegal))

            # 对每个处罚类型下的违规类型按IllegalCode排序并去重
        final_penalty_dict = {}
        for penalty, illegal_list in penalty_dict.items():
            # 按IllegalCode排序
            sorted_illegal_list = sorted(illegal_list, key=lambda x: x[0])
            # 去重（保持顺序）
            seen_illegals = set()
            unique_illegals = []
            for illegal_code, illegal in sorted_illegal_list:
                if illegal not in seen_illegals:
                    seen_illegals.add(illegal)
                    unique_illegals.append(illegal)
            final_penalty_dict[penalty] = unique_illegals

        # 构建话术
        if len(final_penalty_dict) == 1:
            # 单条记录（只有一个处罚类型）
            penalty, illegal_list = list(final_penalty_dict.items())[0]
            illegal_text = "；".join(illegal_list)
            statement = f"{date_info}基金经理{name}受到\"{penalty}\"处罚，违规类型为\"{illegal_text}\"。"
        else:
            # 多条记录（多个处罚类型）
            penalty_descriptions = []

            # 按PenalCode排序处罚类型
            penalty_codes = {}
            for penalty in final_penalty_dict.keys():
                # 找到该处罚类型对应的最小PenalCode
                penalty_code = sorted_group[sorted_group['PenalTypeNew'] == penalty]['PenalCode'].min()
                penalty_codes[penalty] = penalty_code

            # 按PenalCode排序处罚类型
            sorted_penalties = sorted(final_penalty_dict.keys(), key=lambda x: penalty_codes[x])

            for penalty in sorted_penalties:
                illegal_list = final_penalty_dict[penalty]
                illegal_text = "；".join(illegal_list)
                penalty_descriptions.append(f"\"{penalty}\"处罚，违规类型为\"{illegal_text}\"")

            # 拼接所有处罚描述
            penalties_text = "；受到".join(penalty_descriptions)
            statement = f"{date_info}基金经理{name}受到{penalties_text}。"

        return statement

    except Exception as e:
        print(f"生成话术错误，分组数据: {group.head(1).to_dict()}, 错误: {e}")
        return "生成话术时发生错误"


def get_manager_warning_2003():
    query = """
    select distinct b.PersonalCode,b.ChineseName,a.BeginDate,c.DM PenalCode,c.MS PenalTypeNew,e.DM IllegalCode,
    e.MS IllegalType,a.EventCode,f.company_code,f.company_simple,a.InsertTime PubDate 
    from MF_Violations a
    join MF_PersonalInfo b
    on a.PartyCode = b.PersonalCode
    join CT_SystemConst c
    on a.PenalTypeNew = c.DM and c.LB = 2475
    join MF_Violations_SE d
    on a.ID = d.ID and d.TypeCode = 2
    join CT_SystemConst e
    on d.`Code` = e.DM and e.LB = 2474
    join zhijunfund.fund_manager_information f
    on a.PartyCode = f.PersonalCode
    where a.PartyType = 1   
    order by b.PersonalCode,a.BeginDate,a.EventCode,c.DM,e.DM
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['BeginDate'] = pd.to_datetime(df['BeginDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    df = process_penalties_enhanced(df)
    df = df.rename(columns={'ChineseName': 'FundManager', 'company_code': 'InvestAdvisorCode',
                            'company_simple': 'InvestAdvisorName', 'BeginDate': 'EndDate'})

    df['AbnormalTypeCode'] = 2003
    df['AbnormalType'] = '基金经理受到违规处罚'

    DbHandleUtil.save('SHZQ_ManagerWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_ManagerWarning where AbnormalTypeCode = 2003""")
    return 'success'


def shzq_manager_warning():
    logger.info(f'shzq_manager_warning ------------------------------------------------')

    df_2001 = get_manager_warning_2001()
    logger.info(df_2001)

    df_2002 = get_manager_warning_2002()
    logger.info(df_2002)

    df_2003 = get_manager_warning_2003()
    logger.info(df_2003)


if __name__ == '__main__':
    shzq_manager_warning()
