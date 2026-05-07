#! usr/bin/env python3
# -*- coding:utf-8 -*-

import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *
from datetime import datetime
from typing import List, Set, Tuple


pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def generate_benchmark_change_statement(df):
    """
    生成基金业绩比较基准变更的话术，支持多次变更
    """
    result_data = []

    # 按基金名称分组
    for fund_name, group in df.groupby('SecuAbbr'):
        # 按执行日期排序
        group_sorted = group.sort_values('ExecuteDate')

        # 获取所有不同的执行日期（变更时间点）
        unique_dates = group_sorted['ExecuteDate'].unique()

        # 对每个变更时间点生成话术（从第二个时间点开始，因为第一个是最初的基准）
        for i in range(1, len(unique_dates)):
            change_date = unique_dates[i]

            # 获取变更前的记录（上一个时间点的记录）
            prev_date = unique_dates[i - 1]
            old_records = group_sorted[group_sorted['ExecuteDate'] == prev_date]

            # 获取变更后的记录（当前时间点的记录）
            new_records = group_sorted[group_sorted['ExecuteDate'] == change_date]

            # 构建变更前基准描述
            old_benchmark = build_benchmark_description(old_records)

            # 构建变更后基准描述
            new_benchmark = build_benchmark_description(new_records)

            # 格式化日期输出
            date_str = str(change_date)[:10]
            parts = date_str.split('-')
            formatted_date = f"{parts[0]}年{parts[1].lstrip('0')}月{parts[2].lstrip('0')}日"

            # 生成话术
            statement = (f"{fund_name}基金于{formatted_date}"
                         f"业绩比较基准发生变更，由“{old_benchmark}”变为“{new_benchmark}”。")

            # 为每条记录创建DataFrame行
            for _, record in new_records.iterrows():
                result_data.append({
                    'InnerCode': record['InnerCode'],
                    'SecuCode': record['SecuCode'],
                    'SecuAbbr': fund_name,
                    'EndDate': change_date,
                    'AbnormalTypeCode': 1009,
                    'AbnormalType': '业绩比较基准的变更',
                    'AbnormalNote': statement,
                    'Level1Code': record['first_class_code'],
                    'Level2Code': record['second_class_code'],
                    'Level3Code': record['third_class_code'],
                    'Level1Name': record['first_class_type'],
                    'Level2Name': record['second_class_type'],
                    'Level3Name': record['third_class_type'],
                    'PubDate': record['PubDate']
                })

    # 创建DataFrame
    result_df = pd.DataFrame(result_data)

    # 去重（避免同一变更日期多条记录导致的重复）
    result_df = result_df.drop_duplicates(subset=['InnerCode', 'EndDate'])

    return result_df


def build_benchmark_description(records):
    """
    构建基准描述，包括指数名称和比例
    """
    if len(records) == 1:
        # 单一基准
        record = records.iloc[0]
        if record['Ratio'] == 1.0:
            return record['IndexName']
        else:
            return f"{record['Ratio']}*{record['IndexName']}"
    else:
        # 多个基准组合
        components = []
        for _, record in records.iterrows():
            if record['Ratio'] == 1.0:
                components.append(record['IndexName'])
            else:
                # 将比例转换为更友好的格式（去掉多余的0）
                ratio_str = str(record['Ratio']).rstrip('0').rstrip('.') if '.' in str(record['Ratio']) else str(
                    record['Ratio'])
                ratio_float = float(ratio_str)
                components.append(f"{int(ratio_float*100)}%*{record['IndexName']}")

        return "+".join(components)


def get_fund_warning_1009():
    query = """
        select a.InnerCode,c.SecuCode,c.SecuAbbr,b.SecuAbbr IndexName,a.ExecuteDate,a.CancelDate,a.TopInvestRatio Ratio,
        e.first_class_code,e.second_class_code,e.third_class_code,e.first_class_type,e.second_class_type,e.third_class_type,a.InfoPublDate PubDate
        from jydb.MF_InvestTargetCriterion a
        join jydb.SecuMain b on a.TracedIndexCode = b.InnerCode
        join jydb.SecuMain c on a.InnerCode = c.InnerCode
        join jydb.MF_FundArchives d on a.InnerCode = d.InnerCode and a.ExecuteDate <= CURDATE()
        left join zhijunfund.fund_type_orig e on a.InnerCode = e.InnerCode
        where a.InnerCode in (
        select DISTINCT InnerCode from MF_InvestTargetCriterion 
        where InvestTarget = 90 group by InnerCode having count(DISTINCT ExecuteDate) > 1)
        and a.InvestTarget = 90
        order by a.InnerCode,a.ExecuteDate desc,a.TopInvestRatio desc
        """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['ExecuteDate'] = pd.to_datetime(df['ExecuteDate'])
    df['CancelDate'] = pd.to_datetime(df['CancelDate'], errors='coerce')  # 处理空值
    df = generate_benchmark_change_statement(df)

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1009""")
    return 'success'


def get_trading_day_nth(start, n):
    sql = f'''
    select TradingDate PubDate
    from jydb.QT_TradingDayNew 
    where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
    order by TradingDate limit {n}
    '''  # 升序，取最后一个日期
    df = pd.read_sql(sql, DbUtil.get_conn('jydb'))
    result = df['PubDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


def generate_coverage_change_statements(df):
    """
    生成基金主题重仓股覆盖度变化的话术
    根据Value1的EndDate推导出其他Value对应的季度日期
    """
    result_data = []

    # 按主题、基金分组处理
    grouped = df.groupby(['ThemeName', 'InnerCode', 'SecuCode', 'ChiNameAbbr'])

    for (theme_name, inner_code, secu_code, chi_name), group in grouped:
        # 按EndDate降序排列，确保最新的日期在前
        group_sorted = group.sort_values('EndDate', ascending=False)

        # 处理每条记录
        for _, current_row in group_sorted.iterrows():
            current_end_date = current_row['EndDate']  # Value1对应的EndDate

            # 推导出其他Value对应的EndDate
            value_dates = calculate_quarter_dates(current_end_date)

            # 检查每个Value列与上一季度的比较
            for i in range(1, 13):  # 从Value2到Value12
                value_col = f'Value{i}'
                if value_col not in current_row or pd.isna(current_row[value_col]):
                    continue

                # 当前季度的值
                current_value = current_row[value_col]

                # 上一季度的值（Value{i+1}）
                prev_value_col = f'Value{i + 1}'
                if prev_value_col not in current_row or pd.isna(current_row[prev_value_col]):
                    continue

                previous_value = current_row[prev_value_col]

                # 跳过无效值
                if previous_value == 0:
                    continue

                # 计算变化率
                change_rate = (current_value - previous_value) / previous_value

                # 检查是否超过阈值0.3
                if abs(change_rate) >= 0.3:
                    # 获取当前季度和上一季度的日期
                    current_quarter_date = value_dates[i - 1]  # Value2对应索引0，以此类推
                    previous_quarter_date = value_dates[i]  # Value3对应索引1，以此类推
                    pubdate = get_trading_day_nth(current_quarter_date, 17)

                    # 格式化季度描述
                    current_quarter_str = format_date_to_chinese_quarter(current_quarter_date)
                    previous_quarter_str = format_date_to_chinese_quarter(previous_quarter_date)

                    # 格式化百分比值
                    current_percent = format_percentage(current_value)
                    previous_percent = format_percentage(previous_value)

                    # 生成话术
                    note = (f"{chi_name}基金{current_quarter_str}{theme_name}主题重仓股覆盖度"
                            f"相较上一季度由{previous_percent}%变为{current_percent}%。")

                    # 添加到结果
                    result_data.append({
                        'InnerCode': inner_code,
                        'SecuCode': secu_code,
                        'SecuAbbr': chi_name,
                        'EndDate': current_quarter_date,
                        'PubDate': pubdate,
                        'AbnormalTypeCode': 1023,
                        'AbnormalType': '重仓股主题覆盖度大幅变动',
                        'AbnormalNote': note,
                        'Level1Code': current_row['first_class_code'],
                        'Level2Code': current_row['second_class_code'],
                        'Level3Code': current_row['third_class_code'],
                        'Level1Name': current_row['first_class_type'],
                        'Level2Name': current_row['second_class_type'],
                        'Level3Name': current_row['third_class_type'],
                    })

    # 创建结果DataFrame
    result_df = pd.DataFrame(result_data)
    return result_df


def calculate_quarter_dates(base_date):
    """
    根据基准日期推导出前11个季度的末日期
    返回列表：[当前季度, 上一季度, 上上季度, ..., 前11个季度]
    """
    try:
        # 转换为datetime对象
        if isinstance(base_date, str):
            base_dt = datetime.strptime(base_date, '%Y-%m-%d')
        else:
            base_dt = pd.Timestamp(base_date)

        quarter_dates = []

        # 基准日期本身就是第一个季度末
        current_dt = base_dt

        for i in range(12):  # 推导12个季度日期（包括基准季度）
            quarter_dates.append(current_dt)

            # 计算上一个季度末
            if current_dt.month in [1, 2, 3]:  # 一季度 -> 去年四季度
                prev_quarter = datetime(current_dt.year - 1, 12, 31)
            elif current_dt.month in [4, 5, 6]:  # 二季度 -> 一季度
                prev_quarter = datetime(current_dt.year, 3, 31)
            elif current_dt.month in [7, 8, 9]:  # 三季度 -> 二季度
                prev_quarter = datetime(current_dt.year, 6, 30)
            else:  # 四季度 -> 三季度
                prev_quarter = datetime(current_dt.year, 9, 30)

            current_dt = prev_quarter

        return quarter_dates

    except Exception as e:
        print(f"计算季度日期错误: {e}")
        return []


def calculate_semi_annual_dates(base_date):
    """
    根据基准日期推导出前5个半年度末和年度末日期
    返回列表：[当前半年度末, 上一个半年度末, 上一个年度末, 再上一个半年度末...]
    举例 base_date=2025-06-30，推导出：
    [2025-06-30, 2024-12-31, 2024-06-30, 2023-12-31, 2023-06-30, 2022-12-31]
    """
    try:
        # 转换为datetime对象
        if isinstance(base_date, str):
            base_dt = datetime.strptime(base_date, '%Y-%m-%d')
        else:
            base_dt = pd.Timestamp(base_date)

        dates = []
        current_dt = base_dt

        for i in range(6):  # 推导6个日期
            dates.append(current_dt)

            # 根据当前日期类型推导前一个日期
            if current_dt.month == 6 and current_dt.day == 30:
                # 如果是6月30日（半年度末），前一个是去年12月31日（年度末）
                prev_date = datetime(current_dt.year - 1, 12, 31)
            elif current_dt.month == 12 and current_dt.day == 31:
                # 如果是12月31日（年度末），前一个是同年6月30日（半年度末）
                prev_date = datetime(current_dt.year, 6, 30)
            else:
                # 如果不是标准的半年度末或年度末，按规则推算
                if current_dt.month <= 6:
                    # 上半年 -> 去年年度末
                    prev_date = datetime(current_dt.year - 1, 12, 31)
                else:
                    # 下半年 -> 同年半年度末
                    prev_date = datetime(current_dt.year, 6, 30)

            current_dt = prev_date

        return dates

    except Exception as e:
        print(f"计算半年度日期错误: {e}")
        return []


def format_date_to_chinese_quarter(date_obj):
    """
    将日期格式化为中文季度描述
    例如：2025-03-31 -> "2025年一季度"
    """
    try:
        if isinstance(date_obj, str):
            dt = datetime.strptime(date_obj, '%Y-%m-%d')
        elif hasattr(date_obj, 'year'):
            dt = date_obj
        else:
            dt = pd.Timestamp(date_obj)

        year = dt.year
        month = dt.month

        # 确定季度
        if month in [1, 2, 3]:
            quarter = "一季度"
        elif month in [4, 5, 6]:
            quarter = "二季度"
        elif month in [7, 8, 9]:
            quarter = "三季度"
        else:
            quarter = "四季度"

        return f"{year}年{quarter}"

    except:
        return str(date_obj)


def format_date_to_chinese_period(date_obj):
    """
    将日期格式化为中文半年度末或年度末描述
    例如：2025-06-30 -> "2025年半年度末"
          2024-12-31 -> "2024年末"
    """
    try:
        if isinstance(date_obj, str):
            dt = datetime.strptime(date_obj, '%Y-%m-%d')
        elif hasattr(date_obj, 'year'):
            dt = date_obj
        else:
            dt = pd.Timestamp(date_obj)

        year = dt.year
        month = dt.month
        day = dt.day

        # 判断是半年度末还是年度末
        if month == 6 and day == 30:
            return f"{year}半年"
        elif month == 12 and day == 31:
            return f"{year}年度末"
        else:
            # 如果不是标准的半年度末或年度末，根据月份判断
            if month <= 6:
                return f"{year}半年"
            else:
                return f"{year}年度末"

    except:
        return str(date_obj)


def format_percentage(value):
    """
    格式化百分比值，保留2位小数
    """
    try:
        percentage = float(value) * 100
        # 去掉多余的0和小数点
        if percentage.is_integer():
            return str(int(percentage))
        else:
            formatted = f"{percentage:.2f}"
            # 去掉末尾的0
            if '.' in formatted:
                formatted = formatted.rstrip('0').rstrip('.')
            return formatted
    except:
        return str(value)


def get_fund_warning_1023():
    query = """
        select b.ThemeName,a.InnerCode,a.SecuCode,a.ChiNameAbbr,a.EndDate,Value1,Value2,Value3,Value4,Value5,Value6,
        Value7,Value8,Value9,Value10,Value11,Value12,c.first_class_code,c.first_class_type,c.second_class_code,
        c.second_class_type,c.third_class_code,c.third_class_type from jywinnet.SHZQ_ThemeFund_CoverRatio a
        join jywinnet.SHZQ_ThemeFund_BasicInfo b
        on a.ThemeId = b.ThemeId and b.IfEffected = 1 and b.ThemeSource = 1 and b.IfSystemPublic = 1
        left join zhijunfund.fund_type_orig c
        on a.InnerCode = c.innercode
        where a.ReportType = 1
        """
    df = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df = generate_coverage_change_statements(df)

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1023""")
    return 'success'


def generate_coverage_change_statements_all(df):
    """
    生成基金主题全持仓覆盖度变化的话术
    根据Value1的EndDate推导出其他Value对应的季度日期
    """
    result_data = []

    # 按主题、基金分组处理
    grouped = df.groupby(['ThemeName', 'InnerCode', 'SecuCode', 'ChiNameAbbr'])

    for (theme_name, inner_code, secu_code, chi_name), group in grouped:
        # 按EndDate降序排列，确保最新的日期在前
        group_sorted = group.sort_values('EndDate', ascending=False)

        # 处理每条记录
        for _, current_row in group_sorted.iterrows():
            current_end_date = current_row['EndDate']  # Value1对应的EndDate

            # 推导出其他Value对应的EndDate
            value_dates = calculate_semi_annual_dates(current_end_date)

            # 检查每个Value列与上一期的比较
            for i in range(1, 7):  # 从Value2到Value6
                value_col = f'Value{i}'
                if value_col not in current_row or pd.isna(current_row[value_col]):
                    continue

                # 当前日期的值
                current_value = current_row[value_col]

                # 上一期的值（Value{i+1}）
                prev_value_col = f'Value{i + 1}'
                if prev_value_col not in current_row or pd.isna(current_row[prev_value_col]):
                    continue

                previous_value = current_row[prev_value_col]

                # 跳过无效值
                if previous_value == 0:
                    continue

                # 计算变化率
                change_rate = (current_value - previous_value) / previous_value

                # 检查是否超过阈值0.3
                if abs(change_rate) >= 0.3:
                    # 获取当前日期和前一个日期
                    current_semi_annual_date = value_dates[i - 1]  # Value2对应索引0，以此类推
                    previous_semi_annual_date = value_dates[i]  # Value3对应索引1，以此类推

                    def get_pub_date(date):
                        year = date.year + (0 if date.month == 6 else 1)
                        month = 8 if date.month == 6 else 3
                        return datetime(year, month, 31)

                    pub_date = get_pub_date(current_semi_annual_date)
                    pub_date = get_trading_day_nth(pub_date, 2)
                    # 格式化日期描述
                    current_semi_annual_str = format_date_to_chinese_period(current_semi_annual_date)
                    previous_semi_annual_str = format_date_to_chinese_period(previous_semi_annual_date)

                    # 格式化百分比值
                    current_percent = format_percentage(current_value)
                    previous_percent = format_percentage(previous_value)

                    # 生成话术
                    note = (f"{chi_name}基金{current_semi_annual_str}{theme_name}主题全持仓覆盖度"
                            f"相较上一期由{previous_percent}%变为{current_percent}%。")

                    # 添加到结果
                    result_data.append({
                        'InnerCode': inner_code,
                        'SecuCode': secu_code,
                        'SecuAbbr': chi_name,
                        'EndDate': current_semi_annual_date,
                        'PubDate': pub_date,
                        'AbnormalTypeCode': 1024,
                        'AbnormalType': '全持仓主题覆盖度大幅变动',
                        'AbnormalNote': note,
                        'Level1Code': current_row['first_class_code'],
                        'Level2Code': current_row['second_class_code'],
                        'Level3Code': current_row['third_class_code'],
                        'Level1Name': current_row['first_class_type'],
                        'Level2Name': current_row['second_class_type'],
                        'Level3Name': current_row['third_class_type'],
                    })

    # 创建结果DataFrame
    result_df = pd.DataFrame(result_data)
    return result_df


def get_fund_warning_1024():
    query = """
        select b.ThemeName,a.InnerCode,a.SecuCode,a.ChiNameAbbr,a.EndDate,Value1,Value2,Value3,Value4,Value5,Value6,
        c.first_class_code,c.first_class_type,c.second_class_code,
        c.second_class_type,c.third_class_code,c.third_class_type from jywinnet.SHZQ_ThemeFund_CoverRatio a
        join jywinnet.SHZQ_ThemeFund_BasicInfo b
        on a.ThemeId = b.ThemeId and b.IfEffected = 1 and b.ThemeSource = 1 and b.IfSystemPublic = 1
        left join zhijunfund.fund_type_orig c
        on a.InnerCode = c.innercode
        where a.ReportType = 2
        """
    df = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df = generate_coverage_change_statements_all(df)

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1024""")
    return 'success'


# 增强版：处理可能的多主题情况
def detect_theme_changes_enhanced(df):
    """
    增强版主题变化检测，处理更复杂的情况
    """
    df_processed = preprocess_data_enhanced(df)
    result_data = []

    # 按基金分组，然后按主题处理
    for (inner_code, secu_code, secu_abbr), fund_group in df_processed.groupby(['InnerCode', 'SecuCode', 'SecuAbbr']):

        # 再按主题分组
        for theme_name, theme_group in fund_group.groupby('ThemeName'):
            theme_sorted = theme_group.sort_values('ReportDateAll')

            if len(theme_sorted) < 2:
                continue

            changes = detect_changes_enhanced(theme_sorted)

            for change in changes:
                note = generate_enhanced_statement(secu_abbr, theme_name, change)
                current_semi_annual_date = change['current_date']
                current_semi_annual_date = pd.Timestamp(current_semi_annual_date)

                def get_pub_date(date):
                    year = date.year + (0 if date.month == 6 else 1)
                    month = 8 if date.month == 6 else 3
                    return datetime(year, month, 31)

                pub_date = get_pub_date(current_semi_annual_date)
                pub_date = get_trading_day_nth(pub_date, 2)

                result_data.append({
                    'InnerCode': inner_code,
                    'SecuCode': secu_code,
                    'SecuAbbr': secu_abbr,
                    'EndDate': current_semi_annual_date,
                    'PubDate': pub_date,
                    'AbnormalTypeCode': 1025,
                    'AbnormalType': '全持仓股票主题级别发生变动',
                    'AbnormalNote': note,
                    'Level1Code': theme_sorted['first_class_code'].iloc[0],
                    'Level2Code': theme_sorted['second_class_code'].iloc[0],
                    'Level3Code': theme_sorted['third_class_code'].iloc[0],
                    'Level1Name': theme_sorted['first_class_type'].iloc[0],
                    'Level2Name': theme_sorted['second_class_type'].iloc[0],
                    'Level3Name': theme_sorted['third_class_type'].iloc[0],
                })

    return pd.DataFrame(result_data)


def preprocess_data_enhanced(df):
    """增强版数据预处理"""
    df_processed = df.copy()

    # 处理日期
    df_processed['ReportDateAll'] = pd.to_datetime(df_processed['ReportDateAll'])
    df_processed['Year'] = df_processed['ReportDateAll'].dt.year

    # 确定期间类型
    df_processed['Month'] = df_processed['ReportDateAll'].dt.month
    df_processed['Day'] = df_processed['ReportDateAll'].dt.day
    df_processed['PeriodType'] = df_processed.apply(
        lambda x: '半年度末' if (x['Month'] == 6 and x['Day'] == 30) or x['Month'] <= 6 else '年度末',
        axis=1
    )

    # 处理主题级别
    df_processed['ThemeLevel'] = df_processed['ThemeLevel'].fillna('无主题')

    # 映射百分比
    theme_mapping = {
        '主题基金': '80%',
        '主题特征': '60%',
        '主题倾向': '30%',
        '无主题': '0%'
    }
    df_processed['ThemeLevelPercent'] = df_processed['ThemeLevel'].map(theme_mapping).fillna('0%')

    return df_processed


def detect_changes_enhanced(group_sorted):
    """增强版变化检测"""
    changes = []
    dates = sorted(group_sorted['ReportDateAll'].unique())

    for i in range(1, len(dates)):
        current_data = group_sorted[group_sorted['ReportDateAll'] == dates[i]]
        previous_data = group_sorted[group_sorted['ReportDateAll'] == dates[i - 1]]

        if len(current_data) == 1 and len(previous_data) == 1:
            current_level = current_data['ThemeLevel'].iloc[0]
            previous_level = previous_data['ThemeLevel'].iloc[0]

            if current_level != previous_level:
                changes.append({
                    'current_date': dates[i],
                    'previous_date': dates[i - 1],
                    'current_level': current_level,
                    'previous_level': previous_level,
                    'current_percent': current_data['ThemeLevelPercent'].iloc[0],
                    'previous_percent': previous_data['ThemeLevelPercent'].iloc[0],
                    'period_type': current_data['PeriodType'].iloc[0],
                    'year': current_data['Year'].iloc[0]
                })

    return changes


def generate_enhanced_statement(secu_abbr, theme_name, change):
    """生成增强版话术"""

    # 有主题变为无主题
    if change['current_level'] == '无主题':
        return (f"{secu_abbr}基金{change['year']}年{change['period_type']}{theme_name}主题级别"
                f"相较上一期由{change['previous_level']}（连续两期全持仓占比超{change['previous_percent']}）"
                f"变为无主题倾向。")

    # 无主题变为有主题
    elif change['previous_level'] == '无主题':
        return (f"{secu_abbr}基金{change['year']}年{change['period_type']}{theme_name}主题级别"
                f"相较上一期由无主题倾向"
                f"变为{change['current_level']}（连续两期全持仓占比超{change['current_percent']}）。")

    # 有主题之间的变化
    else:
        return (f"{secu_abbr}基金{change['year']}年{change['period_type']}{theme_name}主题级别"
                f"相较上一期由{change['previous_level']}（连续两期全持仓占比超{change['previous_percent']}）"
                f"变为{change['current_level']}（连续两期全持仓占比超{change['current_percent']}）。")


def get_fund_warning_1025():
    query = """
    select DISTINCT a.InnerCode,a.SecuCode,a1.SecuAbbr,b.ThemeName,a.ReportDateAll,a.ThemeLevel,a2.first_class_code,
    a2.first_class_type,a2.second_class_code,a2.second_class_type,a2.third_class_code,a2.third_class_type
    from SHZQ_ThemeFund_Cls_ResultFund_History a
    join jydb.SecuMain a1 on a.InnerCode = a1.InnerCode
    join zhijunfund.fund_type_orig a2 on a.InnerCode = a2.innercode
    join SHZQ_ThemeFund_BasicInfo b
    on a.ThemeID = b.ThemeID and b.IfEffected = 1 and b.ThemeSource = 1 and b.IfSystemPublic = 1
    where a.ReportDateAll is not null
    order by a.InnerCode,b.ThemeName,a.ReportDateAll desc
    """
    df = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    df['ReportDateAll'] = pd.to_datetime(df['ReportDateAll'])
    df = detect_theme_changes_enhanced(df)

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1025""")
    return 'success'


# 增强版：处理特殊情况
def process_manager_penalties_enhanced(df):
    """
    增强版处罚记录处理，包含更多验证和格式化
    """
    # 复制数据
    df_processed = df.copy()

    # 预处理所有字段
    df_processed = preprocess_manager_enhanced(df_processed)

    # 定义分组字段
    groupby_columns = ['InnerCode', 'SecuCode', 'SecuAbbr', 'PersonalCode', 'ChineseName', 'EndDate', 'EventCode',
                       'Level1Code', 'Level1Name', 'Level2Code', 'Level2Name', 'Level3Code', 'Level3Name']

    # 确保分组字段存在
    available_groupby_columns = [col for col in groupby_columns if col in df_processed.columns]

    # 按指定字段分组并生成话术
    grouped_results = []

    for group_key, group_data in df_processed.groupby(available_groupby_columns):
        # 生成话术
        event_note = generate_manager_penalties_statement(group_data)

        # 创建结果行（使用分组的第一行数据）
        first_row = group_data.iloc[0]
        result_row = {
            'InnerCode': first_row.get('InnerCode'),
            'SecuCode': first_row.get('SecuCode'),
            'SecuAbbr': first_row.get('SecuAbbr'),
            'EndDate': first_row.get('EndDate'),
            'PubDate': first_row.get('PubDate'),
            'AbnormalNote': event_note,
            'Level1Code': first_row.get('Level1Code'),
            'Level1Name': first_row.get('Level1Name'),
            'Level2Code': first_row.get('Level2Code'),
            'Level2Name': first_row.get('Level2Name'),
            'Level3Code': first_row.get('Level3Code'),
            'Level3Name': first_row.get('Level3Name'),
        }

        grouped_results.append(result_row)

    result_df = pd.DataFrame(grouped_results)

    return result_df


def preprocess_manager_enhanced(df):
    """增强版数据预处理"""
    df_processed = df.copy()

    # 处理日期
    if 'EndDate' in df_processed.columns:
        df_processed['EndDate'] = pd.to_datetime(df_processed['EndDate'], errors='coerce')

    # 处理文本字段，去除前后空格和引号
    text_columns = ['ChineseName', 'PenalTypeNew', 'IllegalType']
    for col in text_columns:
        if col in df_processed.columns:
            df_processed[col] = df_processed[col].astype(str).str.strip().str.strip('"\'')

    # 填充空值
    df_processed['ChineseName'] = df_processed['ChineseName'].fillna('未知基金经理')
    df_processed['PenalTypeNew'] = df_processed['PenalTypeNew'].fillna('未知处罚')
    df_processed['IllegalType'] = df_processed['IllegalType'].fillna('未知违规类型')

    return df_processed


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


def generate_manager_penalties_statement(group):
    """生成增强版话术 - 针对分组数据"""
    try:
        # 获取分组的第一行数据用于基本信息
        first_row = group.iloc[0]

        # 日期格式化
        date_info = format_date_to_chinese(first_row.get('EndDate'))

        # 获取基本信息
        manager_name = first_row.get('ChineseName', '未知基金经理')
        fund_name = first_row.get('SecuAbbr', '未知基金')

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
            statement = f"{date_info}{fund_name}基金在管基金经理{manager_name}受到\"{penalty}\"处罚，违规类型为\"{illegal_text}\"。"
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
            statement = f"{date_info}{fund_name}基金在管基金经理{manager_name}受到{penalties_text}。"

        return statement

    except Exception as e:
        print(f"生成话术错误，分组数据: {group.head(1).to_dict()}, 错误: {e}")
        return "生成话术时发生错误"


def get_fund_warning_1026():
    query = """
    select DISTINCT b.ChineseName,a.BeginDate EndDate,a.InsertTime PubDate,c.DM PenalCode,c.MS PenalTypeNew,e.DM IllegalCode,
    e.MS IllegalType,a.EventCode,h.InnerCode,h.SecuCode,h.SecuAbbr,
    f.first_class_code Level1Code,f.first_class_type Level1Name,f.second_class_code Level2Code,
    f.second_class_type Level2Name,f.third_class_code Level3Code,f.third_class_type Level3Name
    from MF_Violations a
    join MF_PersonalInfo b
    on a.PartyCode = b.PersonalCode
    join CT_SystemConst c
    on a.PenalTypeNew = c.DM and c.LB = 2475
    join MF_Violations_SE d
    on a.ID = d.ID and d.TypeCode = 2
    join CT_SystemConst e
    on d.`Code` = e.DM and e.LB = 2474
    join zhijunfund.manager_funds g
    on a.PartyCode = g.manager_code and g.post_name = 1
    join SecuMain h
    on g.fund_code = h.SecuCode and h.SecuCategory in (8,13)
    join zhijunfund.fund_type_orig f
    on h.SecuCode = f.secucode
    where a.PartyType = 1  
    order by b.ChineseName,a.BeginDate,a.EventCode,c.DM,e.DM
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df = process_manager_penalties_enhanced(df)
    df['AbnormalTypeCode'] = 1026
    df['AbnormalType'] = '在管基金经理受到违规处罚'

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1026""")
    return 'success'


# 增强版：处理特殊情况
def process_company_penalties_enhanced(df):
    """
    增强版处罚记录处理，包含更多验证和格式化
    """
    # 复制数据
    df_processed = df.copy()

    # 预处理所有字段
    df_processed = preprocess_company_enhanced(df_processed)

    # 定义分组字段
    groupby_columns = ['InnerCode', 'SecuCode', 'SecuAbbr', 'InvestAdvisorAbbrName', 'EndDate', 'EventCode',
                       'Level1Code', 'Level1Name', 'Level2Code', 'Level2Name', 'Level3Code', 'Level3Name']

    # 确保分组字段存在
    available_groupby_columns = [col for col in groupby_columns if col in df_processed.columns]

    # 按指定字段分组并生成话术
    grouped_results = []

    for group_key, group_data in df_processed.groupby(available_groupby_columns):
        # 生成话术
        event_note = generate_company_enhanced_statement(group_data)

        # 创建结果行（使用分组的第一行数据）
        first_row = group_data.iloc[0]
        result_row = {
            'InnerCode': first_row.get('InnerCode'),
            'SecuCode': first_row.get('SecuCode'),
            'SecuAbbr': first_row.get('SecuAbbr'),
            'EndDate': first_row.get('EndDate'),
            'PubDate': first_row.get('PubDate'),
            'AbnormalNote': event_note,
            'Level1Code': first_row.get('Level1Code'),
            'Level1Name': first_row.get('Level1Name'),
            'Level2Code': first_row.get('Level2Code'),
            'Level2Name': first_row.get('Level2Name'),
            'Level3Code': first_row.get('Level3Code'),
            'Level3Name': first_row.get('Level3Name'),
        }

        grouped_results.append(result_row)

    result_df = pd.DataFrame(grouped_results)

    return result_df


def preprocess_company_enhanced(df):
    """增强版数据预处理"""
    df_processed = df.copy()

    # 处理日期
    if 'EndDate' in df_processed.columns:
        df_processed['EndDate'] = pd.to_datetime(df_processed['EndDate'], errors='coerce')

    # 处理文本字段，去除前后空格和引号
    text_columns = ['PenalTypeNew', 'IllegalType', 'InvestAdvisorAbbrName']
    for col in text_columns:
        if col in df_processed.columns:
            df_processed[col] = df_processed[col].astype(str).str.strip().str.strip('"\'')

    # 填充空值
    df_processed['InvestAdvisorAbbrName'] = df_processed['InvestAdvisorAbbrName'].fillna('未知基金公司')
    df_processed['PenalTypeNew'] = df_processed['PenalTypeNew'].fillna('未知处罚')
    df_processed['IllegalType'] = df_processed['IllegalType'].fillna('未知违规类型')

    return df_processed


def generate_company_enhanced_statement(group):
    """生成增强版话术 - 针对分组数据"""
    try:
        # 获取分组的第一行数据用于基本信息
        first_row = group.iloc[0]

        # 日期格式化
        date_info = format_date_to_chinese(first_row.get('EndDate'))

        # 获取基本信息
        name = first_row.get('InvestAdvisorAbbrName', '未知基金公司')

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
            statement = f"{date_info}基金管理人{name}受到\"{penalty}\"处罚，违规类型为\"{illegal_text}\"。"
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
            statement = f"{date_info}基金管理人{name}受到{penalties_text}。"

        return statement

    except Exception as e:
        print(f"生成话术错误，分组数据: {group.head(1).to_dict()}, 错误: {e}")
        return "生成话术时发生错误"


def get_fund_warning_1027():
    query = """
    select DISTINCT b.InvestAdvisorAbbrName,a.BeginDate EndDate,a.InsertTime PubDate,c.DM PenalCode,c.MS PenalTypeNew,e.MS IllegalType,
    e.DM IllegalCode,a.EventCode,b1.InnerCode,b1.SecuCode,b1.ChiNameAbbr SecuAbbr,
    b2.first_class_code Level1Code,b2.first_class_type Level1Name,b2.second_class_code Level2Code,
    b2.second_class_type Level2Name,b2.third_class_code Level3Code,b2.third_class_type Level3Name
    from MF_Violations a
    join MF_InvestAdvisorOutline b
    on a.PartyCode = b.InvestAdvisorCode
    join zhijunfund.fund_information b1 
    on b.InvestAdvisorCode = b1.company_code
    join zhijunfund.fund_type_orig b2
    on b1.InnerCode = b2.innercode
    join CT_SystemConst c
    on a.PenalTypeNew = c.DM and c.LB = 2475
    join MF_Violations_SE d
    on a.ID = d.ID and d.TypeCode = 2
    join CT_SystemConst e
    on d.`Code` = e.DM and e.LB = 2474
    where a.PartyType = 2
    order by b.InvestAdvisorAbbrName,a.BeginDate,a.EventCode,c.DM,e.DM
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df = process_company_penalties_enhanced(df)
    df['AbnormalTypeCode'] = 1027
    df['AbnormalType'] = '基金管理人受到违规处罚'

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1027""")
    return 'success'


def analyze_fund_style_changes(df):
    """
    分析基金风格变化并生成话术

    Parameters:
    df1: 基金风格数据，包含 innercode, secuabbr, end_date, style

    Returns:
    包含风格变化话术的DataFrame
    """
    # # 预处理数据
    # df1 = preprocess_df1(df1)
    # df2 = preprocess_df2(df2)

    # 按基金代码分组分析风格变化
    result_data = []

    for innercode, fund_group in df.groupby('InnerCode'):
        # 按日期排序
        fund_group = fund_group.sort_values('EndDate')
        secucode = fund_group['SecuCode'].iloc[0]
        secuabbr = fund_group['SecuAbbr'].iloc[0]
        logger.info(secucode)

        # 检查相邻日期的风格变化
        for i in range(1, len(fund_group)):
            current_row = fund_group.iloc[i]
            previous_row = fund_group.iloc[i - 1]

            current_style = current_row['Style']
            previous_style = previous_row['Style']
            current_date = current_row['EndDate']
            previous_date = previous_row['EndDate']

            # 如果风格发生变化
            if current_style != previous_style:
                # 单独检查每期style是否包含"均衡"二字
                current_contains_equilibrium = '均衡' in str(current_style)
                previous_contains_equilibrium = '均衡' in str(previous_style)

                # 获取当前期和上期的持仓占比
                current_style_ratio = get_ratio_from_df2(innercode, current_date, current_style)
                current_style_last_ratio = get_ratio_from_df2(innercode, previous_date, current_style)

                previous_style_ratio = get_ratio_from_df2(innercode, current_date, previous_style)
                previous_style_last_ratio = get_ratio_from_df2(innercode, previous_date, previous_style)

                # # 获取上上期的数据用于变化计算
                # previous_previous_ratio_current = None
                # previous_previous_ratio_previous = None

                # if i >= 2:
                #     previous_previous_row = fund_group.iloc[i - 2]
                #     previous_previous_date = previous_previous_row['EndDate']
                #     previous_previous_style = previous_previous_row['Style']
                #
                #     # 获取上上期对应当期style的持仓占比
                #     previous_previous_ratio_current = get_ratio_from_df2(
                #         innercode, previous_previous_date, current_style, df2
                #     )
                #     # 获取上上期对应上期style的持仓占比
                #     previous_previous_ratio_previous = get_ratio_from_df2(
                #         innercode, previous_previous_date, previous_style, df2
                #     )

                # 生成话术
                note = generate_style_change_note(
                    secuabbr, current_date, previous_style, current_style,
                    previous_contains_equilibrium, current_contains_equilibrium,
                    previous_style_ratio, current_style_ratio,
                    previous_style_last_ratio, current_style_last_ratio
                )

                result_data.append({
                    'InnerCode': innercode,
                    'SecuCode': secucode,
                    'SecuAbbr': secuabbr,
                    'EndDate': current_date,
                    'AbnormalNote': note
                })

    # 创建结果DataFrame
    result_df = pd.DataFrame(result_data)
    return result_df


def generate_style_change_note(secuabbr, end_date, last_style, current_style,
                               last_contains_equilibrium, current_contains_equilibrium,
                               previous_style_ratio, current_style_ratio,
                               previous_style_last_ratio, current_style_last_ratio):
    """
    生成完整的风格变化话术
    """
    # 格式化日期
    date_str = format_date_to_chinese(end_date)

    # 基础话术部分
    base_note = f"{secuabbr}基金{date_str}全持仓股票风格相较上一期由{last_style}转为{current_style}"

    # 收集所有需要展示的持仓占比变化话术
    ratio_notes = []

    # 检查是否需要展示上期style的持仓占比变化
    if not last_contains_equilibrium:
        previous_previous_ratio_str = f"{previous_style_last_ratio:.2f}" \
            if isinstance(previous_style_last_ratio, (int, float)) else str(previous_style_last_ratio)
        last_ratio_str = f"{previous_style_ratio:.2f}" if isinstance(previous_style_ratio, (int, float)) \
            else str(previous_style_ratio)
        ratio_notes.append(f"{last_style}持仓占比由{previous_previous_ratio_str}%变为{last_ratio_str}%")

    # 检查是否需要展示当期style的持仓占比变化
    if not current_contains_equilibrium:
        previous_previous_ratio_str = f"{current_style_last_ratio:.2f}" \
            if isinstance(current_style_last_ratio, (int, float)) else str(current_style_last_ratio)
        current_ratio_str = f"{current_style_ratio:.2f}" if isinstance(current_style_ratio, (int, float)) \
            else str(current_style_ratio)
        ratio_notes.append(f"{current_style}持仓占比由{previous_previous_ratio_str}%变为{current_ratio_str}%")

    # 组合完整话术
    if ratio_notes:
        ratio_text = ",".join(ratio_notes)
        full_note = f"{base_note},{ratio_text}"
    else:
        full_note = base_note

    return full_note


def get_ratio_from_df2(innercode, end_date, style):
    """
    从df2中获取指定基金、日期、风格的持仓占比
    """
    try:
        query = """
            select 100*Ratio Ratio 
            from zhijunfund.fund_style_squared_up_all_stock 
            where InnerCode = %s and EndDate = '%s' and Style = '%s'
            """ % (innercode, end_date, style)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            return data['Ratio'].iloc[0]
        else:
            return 0
    except:
        return 0


def get_fund_warning_1016():
    query = """
    select DISTINCT b.InnerCode,b.SecuCode,b.ChiNameAbbr SecuAbbr,a.report_date EndDate,a.style Style 
    from zhijunfund.fund_stock_style_label a
    join zhijunfund.fund_information b
    on a.maincode = b.MainCode
    where a.port_type = 1 and a.report_date >= (SELECT report_date FROM zhijunfund.fund_stock_style_label 
    WHERE port_type = 1 and report_date < (SELECT MAX(report_date) FROM zhijunfund.fund_stock_style_label)
    ORDER BY report_date DESC 
    LIMIT 1)
    order by b.InnerCode,a.report_date
    """
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])

    df = analyze_fund_style_changes(df)

    query = """
    select InnerCode,first_class_code Level1Code,first_class_type Level1Name,second_class_code Level2Code,
    second_class_type Level2Name,third_class_code Level3Code,third_class_type Level3Name
    from zhijunfund.fund_type_orig 
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    df['AbnormalTypeCode'] = 1016
    df['AbnormalType'] = '全持仓股票风格发生变动'

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1016 and
                                                    EndDate = (select max(report_date) from zhijunfund.fund_stock_style_label)""")
    return 'success'


def analyze_fund_type_changes(df):
    """
    分析基金分类变化并生成话术

    Parameters:
    df: 基金分类数据，包含 InnerCode, SecuAbbr, StartDate, FundTypeName

    Returns:
    包含分类变化话术的DataFrame
    """
    # 按基金代码分组分析分类变化
    result_data = []

    for inner_code, fund_group in df.groupby('InnerCode'):
        # 按开始日期排序
        fund_group = fund_group.sort_values('StartDate')
        secucode = fund_group['SecuCode'].iloc[0]
        secuabbr = fund_group['SecuAbbr'].iloc[0]
        logger.info(secucode)

        # 检查相邻日期的分类变化
        for i in range(1, len(fund_group)):
            current_row = fund_group.iloc[i]
            previous_row = fund_group.iloc[i - 1]

            current_fund_type = current_row['FundTypeName']
            previous_fund_type = previous_row['FundTypeName']
            current_start_date = current_row['StartDate']

            # 如果基金分类发生变化
            if current_fund_type != previous_fund_type:
                # 生成话术
                note = generate_fund_type_change_note(
                    secuabbr, current_start_date, previous_fund_type, current_fund_type
                )

                result_data.append({
                    'InnerCode': inner_code,
                    'SecuCode': secucode,
                    'SecuAbbr': secuabbr,
                    'EndDate': current_start_date,
                    'PubDate': current_start_date,
                    'AbnormalNote': note
                })

    # 创建结果DataFrame并按日期排序
    result_df = pd.DataFrame(result_data)
    if not result_df.empty:
        result_df = result_df.sort_values('EndDate')

    return result_df


def generate_fund_type_change_note(secuabbr, end_date, previous_fund_type, current_fund_type):
    """
    生成基金分类变化话术
    """
    # 格式化日期
    date_str = format_date_to_chinese(end_date)

    # 生成话术
    note = f"{secuabbr}基金于{date_str}基金分类由{previous_fund_type}变为{current_fund_type}"

    return note


def get_fund_warning_1010():
    query = """
    select a.InnerCode,b.SecuCode,b.ChiNameAbbr SecuAbbr,a.StartDate,a.FundType,b.FundTypeName 
    from MFE_FundTypeChangeII a
    join MFE_FundTypeII b on a.FundType = b.FundTypeCode
    join zhijunfund.fund_information b on a.InnerCode = b.InnerCode
    where left(a.FundType,2) != 18 and
    a.InnerCode in 
    (select DISTINCT InnerCode from MFE_FundTypeChangeII 
    where left(FundType,2) != 18
    group by InnerCode having count(distinct FundType) > 1)
    order by a.InnerCode,a.StartDate
    """
    df = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    df['StartDate'] = pd.to_datetime(df['StartDate'])

    df = analyze_fund_type_changes(df)

    query = """
    select InnerCode,first_class_code Level1Code,first_class_type Level1Name,second_class_code Level2Code,
    second_class_type Level2Name,third_class_code Level3Code,third_class_type Level3Name
    from zhijunfund.fund_type_orig 
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    df['AbnormalTypeCode'] = 1010
    df['AbnormalType'] = '基金类别发生变更'

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1010""")
    return 'success'


def create_redemption_note(secu_abbr, end_date):
    """
    为单条记录创建巨额赎回话术
    """
    try:
        # 处理基金名称
        fund_name = str(secu_abbr) if pd.notna(secu_abbr) else "某基金"

        # 格式化日期
        date_str = format_date_to_chinese(end_date)

        # 构建话术
        statement = f"{fund_name}基金于{date_str}发生巨额赎回"

        return statement

    except Exception as e:
        print(f"生成话术错误: 基金={secu_abbr}, 日期={end_date}, 错误: {e}")
        return f"{secu_abbr if pd.notna(secu_abbr) else '某基金'}基金于某日期发生巨额赎回"


def get_fund_warning_1007():
    query = """
    select DISTINCT a.InnerCode,b.SecuCode,b.ChiNameAbbr SecuAbbr,a.LargeRedemptionDate EndDate,a.InfoPublDate PubDate
    from MF_LargeRedemption a
    join zhijunfund.fund_information b on a.InnerCode = b.InnerCode
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])

    df['AbnormalNote'] = df.apply(
        lambda row: create_redemption_note(row['SecuAbbr'], row['EndDate']),
        axis=1
    )

    query = """
    select InnerCode,first_class_code Level1Code,first_class_type Level1Name,second_class_code Level2Code,
    second_class_type Level2Name,third_class_code Level3Code,third_class_type Level3Name
    from zhijunfund.fund_type_orig 
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    df['AbnormalTypeCode'] = 1007
    df['AbnormalType'] = '基金巨额赎回'

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1007""")
    return 'success'


def get_fund_warning_1028():
    query = """
    select a.InnerCode,b.ChiNameAbbr SecuAbbr,b.SecuCode,a.ExecuteDate EndDate,a.InfoPublDate PubDate,
    a.ActualRatioAfterTax,a.ReDate,a.ExRightDate 
    from MF_Dividend a 
    join SecuMain b on a.InnerCode = b.InnerCode
    where a.ExecuteDate is not null and a.IfDistributed = 1
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['ReDate'] = pd.to_datetime(df['ReDate'])
    df['ExRightDate'] = pd.to_datetime(df['ExRightDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    def create_1028_note(secu_abbr, end_date, ratio, redate, exright_date):
        fund_name = str(secu_abbr) if pd.notna(secu_abbr) else "某基金"
        end_date = format_date_to_chinese(end_date)
        redate = format_date_to_chinese(redate)
        exright_date = format_date_to_chinese(exright_date)
        statement = f"{fund_name}基金于{end_date}派发红利，每10份基金份额派发红利{ratio}元。权益登记日为：{redate}，除息日为：{exright_date}。"
        return statement

    df['AbnormalNote'] = df.apply(
        lambda row: create_1028_note(row['SecuAbbr'], row['EndDate'], row['ActualRatioAfterTax'], row['ReDate'], row['ExRightDate']),
        axis=1
    )
    df = df[['InnerCode', 'EndDate', 'PubDate', 'SecuAbbr', 'SecuCode', 'AbnormalNote']]
    df['AbnormalTypeCode'] = 1028
    df['AbnormalType'] = '基金分红'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1028""")
    return 'success'


def get_fund_warning_1029():
    query = """
    select a.InnerCode,b.ChiNameAbbr SecuAbbr,b.SecuCode,a.ChangeDate EndDate,a.InsertTime PubDate
    from MF_ListStatus a 
    join SecuMain b on a.InnerCode = b.InnerCode
    where a.ChangeType = 1
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    def create_1029_note(secu_abbr, end_date):
        fund_name = str(secu_abbr) if pd.notna(secu_abbr) else "某基金"
        end_date = format_date_to_chinese(end_date)
        statement = f"{fund_name}基金于{end_date}上市交易。"
        return statement

    df['AbnormalNote'] = df.apply(
        lambda row: create_1029_note(row['SecuAbbr'], row['EndDate']),
        axis=1
    )
    df = df[['InnerCode', 'EndDate', 'PubDate', 'SecuAbbr', 'SecuCode', 'AbnormalNote']]
    df['AbnormalTypeCode'] = 1029
    df['AbnormalType'] = '基金上市'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1029""")
    return 'success'


def get_fund_warning_1030():
    query = """
    select a.InnerCode,b.ChiNameAbbr SecuAbbr,b.SecuCode,a.ChangeDate EndDate,a.InsertTime PubDate
    from MF_ListStatus a 
    join SecuMain b on a.InnerCode = b.InnerCode
    where a.ChangeType = 4
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    def create_1030_note(secu_abbr, end_date):
        fund_name = str(secu_abbr) if pd.notna(secu_abbr) else "某基金"
        end_date = format_date_to_chinese(end_date)
        statement = f"{fund_name}基金于{end_date}终止上市。"
        return statement

    df['AbnormalNote'] = df.apply(
        lambda row: create_1030_note(row['SecuAbbr'], row['EndDate']),
        axis=1
    )
    df = df[['InnerCode', 'EndDate', 'PubDate', 'SecuAbbr', 'SecuCode', 'AbnormalNote']]
    df['AbnormalTypeCode'] = 1030
    df['AbnormalType'] = '基金终止上市'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1030""")
    return 'success'


def get_fund_warning_1031():
    query = """
    select a.InnerCode,b.ChiNameAbbr SecuAbbr,b.SecuCode,a.ActualSplitDay EndDate,a.InfoPublDate PubDate,a.AFSplitRatio
    from MF_SharesSplit a 
    join SecuMain b on a.InnerCode = b.InnerCode
    where a.ActualSplitDay is not null
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    def create_1031_note(secu_abbr, end_date, ratio):
        fund_name = str(secu_abbr) if pd.notna(secu_abbr) else "某基金"
        end_date = format_date_to_chinese(end_date)
        statement = f"{fund_name}基金于{end_date}进行拆分折算，拆分折算比例为{round(ratio,3)}。"
        return statement

    df['AbnormalNote'] = df.apply(
        lambda row: create_1031_note(row['SecuAbbr'], row['EndDate'], row['AFSplitRatio']),
        axis=1
    )
    df = df[['InnerCode', 'EndDate', 'PubDate', 'SecuAbbr', 'SecuCode', 'AbnormalNote']]
    df['AbnormalTypeCode'] = 1031
    df['AbnormalType'] = '基金拆分折算'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1031""")
    return 'success'


def get_fund_warning_1032():
    query = """
    select a.InnerCode,c.SecuCode,c.ChiNameAbbr SecuAbbr,a.InfoPublDate PubDate,a.AccessionDate,a.DimissionDate,
    a.`Name`,b.EstablishmentDate,b.ExpireDate from MF_FundManagerNew a 
    join MF_FundArchives b on a.InnerCode = b.InnerCode
    join SecuMain c on a.InnerCode = c.InnerCode
    where a.PostName = 1
    order by a.InnerCode,a.AccessionDate,a.DimissionDate
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EstablishmentDate'] = pd.to_datetime(df['EstablishmentDate'])
    df['ExpireDate'] = pd.to_datetime(df['ExpireDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])
    df['AccessionDate'] = pd.to_datetime(df['AccessionDate'])
    df['DimissionDate'] = pd.to_datetime(df['DimissionDate'])

    # 按 InnerCode 分组处理
    results = []
    for inner_code, group in df.groupby('InnerCode'):
        # 获取该基金的简称和代码（从第一条记录取）
        secu_abbr = group.iloc[0]['SecuAbbr']
        secu_code = group.iloc[0]['SecuCode']

        # 获取基金的成立日和终止日
        establishment_dates = group['EstablishmentDate'].dropna()
        fund_establishment_date = establishment_dates.iloc[0] if not establishment_dates.empty else None

        # 如果没有成立日期，跳过（理论上不应该发生）
        if not fund_establishment_date:
            continue

        # 收集所有相关的事件日期（入职和离职）
        all_dates = set()
        for _, row in group.iterrows():
            if row['AccessionDate']:
                all_dates.add(row['AccessionDate'])
            if row['DimissionDate']:
                all_dates.add(row['DimissionDate'])

        # 按时间排序所有日期，并过滤掉空的日期
        sorted_dates = sorted([d for d in all_dates if d is not None])

        if len(sorted_dates) < 1:
            continue

        # 创建一个字典，存储每个日期对应的PubDate
        date_to_pub = {}
        for _, row in group.iterrows():
            if row['AccessionDate'] and row['AccessionDate'] in all_dates and row['DimissionDate'] is None:
                date_to_pub[row['AccessionDate']] = row['PubDate']
            else:
                date_to_pub[row['AccessionDate']] = row['AccessionDate']
            if row['DimissionDate'] and row['DimissionDate'] in all_dates:
                date_to_pub[row['DimissionDate']] = row['PubDate']

        # 对于每个事件日期，计算变更前和变更后的团队
        for change_date in sorted_dates:
            # 计算变更前的团队（在变更日期之前在职的经理）
            prev_team = set()
            for _, row in group.iterrows():
                accession = row['AccessionDate']
                dimission = row['DimissionDate']
                name = row['Name']

                # 入职日期 < change_date
                if accession and accession < change_date:
                    # 离职日期为空，或者离职日期 >= change_date（当天还在职）
                    if pd.isna(dimission) or dimission >= change_date:
                        prev_team.add(name)

            # 计算变更后的团队（在变更日期及之后在职的经理）
            curr_team = set()
            for _, row in group.iterrows():
                accession = row['AccessionDate']
                dimission = row['DimissionDate']
                name = row['Name']

                # 入职日期 <= change_date
                if accession and accession <= change_date:
                    # 离职日期为空，或者离职日期 > change_date（当天已离职的不算）
                    if pd.isna(dimission) or dimission > change_date:
                        curr_team.add(name)

            # 如果团队发生变化，记录变更
            if prev_team != curr_team:
                # 获取变更公告日期
                pub_date = date_to_pub.get(change_date)
                pub_date_str = pub_date.strftime("%Y-%m-%d") if pub_date else None

                # 格式化日期
                formatted_date = format_date_to_chinese(change_date)

                # 构建话术
                prev_list = sorted(list(prev_team))
                curr_list = sorted(list(curr_team))

                prev_str = ','.join(prev_list) if prev_list else ""
                curr_str = ','.join(curr_list) if curr_list else ""

                # 确保前后团队都不为空
                if not prev_str or not curr_str:
                    continue

                note = f"{secu_abbr}基金于{formatted_date}基金经理由{prev_str}变为{curr_str}"

                results.append({
                    'InnerCode': inner_code,
                    'SecuCode': secu_code,
                    'SecuAbbr': secu_abbr,
                    'EndDate': change_date.strftime("%Y-%m-%d"),
                    'PubDate': pub_date_str,
                    'AbnormalNote': note
                })

    # 创建结果DataFrame
    result_df = pd.DataFrame(results)

    # 再次过滤掉EndDate为空的记录（双重保险）
    result_df = result_df[result_df['EndDate'].notna()]

    # 按InnerCode和EndDate排序
    df = result_df.sort_values(['InnerCode', 'EndDate']).reset_index(drop=True)

    df['AbnormalTypeCode'] = 1032
    df['AbnormalType'] = '基金经理变更'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1032""")
    return 'success'


def get_fund_warning_1008():
    query = """
    select a.InnerCode,b.SecuCode,b.ChiNameAbbr SecuAbbr,a.ChangeDate EndDate,a.ChangeType,a.InsertTime PubDate 
    from MF_ListStatus a
    join SecuMain b on a.InnerCode = b.InnerCode
    where a.ChangeType in (71,72) order by a.InnerCode,a.ChangeDate
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['EndDate'] = pd.to_datetime(df['EndDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    # 按InnerCode分组处理
    result_list = []

    for inner_code, group in df.groupby('InnerCode'):
        group = group.sort_values('PubDate').reset_index(drop=True)

        # 检查是否有恢复运作的记录
        has_resume = any(group['ChangeType'] == 72)
        if not has_resume:
            continue

        # 遍历查找暂停和恢复配对
        pause_date = None
        for idx, row in group.iterrows():
            if row['ChangeType'] == 71:  # 暂停
                pause_date = row['EndDate']
            elif row['ChangeType'] == 72 and pause_date is not None:  # 恢复且前一个暂停存在
                result_list.append({
                    'InnerCode': row['InnerCode'],
                    'SecuCode': row['SecuCode'],
                    'SecuAbbr': row['SecuAbbr'],
                    'EndDate': row['EndDate'],
                    'PubDate': row['PubDate'],
                    'AbnormalNote': f"{row['SecuAbbr']}基金自{format_date_to_chinese(pause_date)}暂停运作，将于{format_date_to_chinese(row['EndDate'])}恢复运作。"
                })
                pause_date = None  # 重置，寻找下一对

    df = pd.DataFrame(result_list)
    df['AbnormalTypeCode'] = 1008
    df['AbnormalType'] = '基金恢复运作'
    query = """
    select InnerCode, \
           first_class_code  Level1Code, \
           first_class_type  Level1Name, \
           second_class_code Level2Code,
           second_class_type Level2Name, \
           third_class_code  Level3Code, \
           third_class_type  Level3Name
    from zhijunfund.fund_type_orig \
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(df1, on='InnerCode', how='left')

    DbHandleUtil.save('SHZQ_FundWarning', df, 'jywinnet', False, ext_sql=f"""
                                                    DELETE from SHZQ_FundWarning where AbnormalTypeCode = 1008""")
    return 'success'


def shzq_fund_warning():
    logger.info(f'shzq_fund_warning ------------------------------------------------')

    df_1007 = get_fund_warning_1007()
    logger.info(df_1007)

    df_1008 = get_fund_warning_1008()
    logger.info(df_1008)

    df_1009 = get_fund_warning_1009()
    logger.info(df_1009)

    df_1010 = get_fund_warning_1010()
    logger.info(df_1010)

    # df_1016 = get_fund_warning_1016()
    # logger.info(df_1016)

    df_1023 = get_fund_warning_1023()
    logger.info(df_1023)

    df_1024 = get_fund_warning_1024()
    logger.info(df_1024)

    df_1025 = get_fund_warning_1025()
    logger.info(df_1025)

    df_1026 = get_fund_warning_1026()
    logger.info(df_1026)

    df_1027 = get_fund_warning_1027()
    logger.info(df_1027)

    df_1028 = get_fund_warning_1028()
    logger.info(df_1028)

    df_1029 = get_fund_warning_1029()
    logger.info(df_1029)

    df_1030 = get_fund_warning_1030()
    logger.info(df_1030)

    df_1031 = get_fund_warning_1031()
    logger.info(df_1031)

    df_1032 = get_fund_warning_1032()
    logger.info(df_1032)

if __name__ == '__main__':
    shzq_fund_warning()
