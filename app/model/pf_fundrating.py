#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n, engine):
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
    engine = DbUtil.get_engine('priv_fund')

    # 月度截止日期
    month_date = pd.date_range(end=run_day, periods=1, freq='M')
    month_date = str(month_date.tolist()[0])[:10]
    logger.info(f'month_date: {month_date}')

    # 运行日期要求：月度结束后的第10个工作日
    date_target = get_trading_day_nth(month_date, 10, engine)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 20230712 或者第10个工作日后，当期数据为空的情况
        table_name = 'pf_fundrating'
        sql = f'''
        select count(*) as cnt from {table_name} where end_date ='{month_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, month_date


def check_input_data(df1, df_weekly, df_monthly, df3, calculation_date):
    """
    检查输入数据的完整性和格式
    """
    print("=== 输入数据检查 ===")
    print(f"计算日期: {calculation_date}")
    print(f"df1 形状: {df1.shape}, 列名: {df1.columns.tolist()}")
    print(f"df_weekly 形状: {df_weekly.shape}, 列名: {df_weekly.columns.tolist()}")
    print(f"df_monthly 形状: {df_monthly.shape}, 列名: {df_monthly.columns.tolist()}")
    print(f"df3 形状: {df3.shape}, 列名: {df3.columns.tolist()}")

    # 检查必要的列
    required_cols_df1 = ['innercode', 'start_date']
    required_cols_df_weekly = ['innercode', 'end_date']
    required_cols_df_monthly = ['innercode', 'end_date']
    required_cols_df3 = ['innercode', 'end_date', 'interval_return_12', 'interval_return_36', 'interval_return_60',
                         'fund_type']

    for col in required_cols_df1:
        if col not in df1.columns:
            print(f"错误: df1 缺少 {col} 列")
            return False

    for col in required_cols_df_weekly:
        if col not in df_weekly.columns:
            print(f"错误: df_weekly 缺少 {col} 列")
            return False

    for col in required_cols_df_monthly:
        if col not in df_monthly.columns:
            print(f"错误: df_monthly 缺少 {col} 列")
            return False

    for col in required_cols_df3:
        if col not in df3.columns:
            print(f"错误: df3 缺少 {col} 列")
            return False

    return True


def filter_fund_samples(df1, df_weekly, df_monthly, df3, calculation_date, period):
    """
    筛选符合条件的基金样本
    period: 12, 36, 60 分别对应一年期、三年期、五年期
    """
    print(f"开始筛选 {period} 月期基金样本...")

    # 转换为日期对象
    calc_date = pd.to_datetime(calculation_date, format='%Y%m%d')

    # 根据期别设置不同的筛选条件
    if period == 12:
        # 一年期使用周频数据
        df2 = df_weekly
        data_freq = "周频"
        start_date_threshold = calc_date - pd.DateOffset(months=15)
        min_data_points = 49  # 最小周数要求
        lookback_years = 1
    elif period == 36:
        # 三年期使用月频数据
        df2 = df_monthly
        data_freq = "月频"
        start_date_threshold = calc_date - pd.DateOffset(months=39)  # 36+3个月缓冲
        min_data_points = 35  # 最小月数要求
        lookback_years = 3
    elif period == 60:
        # 五年期使用月频数据
        df2 = df_monthly
        data_freq = "月频"
        start_date_threshold = calc_date - pd.DateOffset(months=63)  # 60+3个月缓冲
        min_data_points = 58  # 最小月数要求
        lookback_years = 5

    print(f"期别: {period}个月")
    print(f"数据频率: {data_freq}")
    print(f"计算日期: {calc_date}")
    print(f"起始日期阈值: {start_date_threshold}")
    print(f"最小{data_freq}数据要求: {min_data_points}条")

    # 筛选df1中start_date符合条件的基金
    df1_filtered = df1[df1['start_date'] <= start_date_threshold]
    valid_innercodes_step1 = df1_filtered['innercode'].unique()
    print(f"df1筛选后基金数量: {len(valid_innercodes_step1)}")

    # 计算时间区间
    lookback_start = calc_date - pd.DateOffset(years=lookback_years)

    # 筛选df2中符合条件的记录
    df2_filtered = df2[
        (df2['innercode'].isin(valid_innercodes_step1)) &
        (df2['end_date'] > lookback_start) &
        (df2['end_date'] <= calc_date)
        ]
    print(f"df2筛选后记录数: {len(df2_filtered)}")

    # 统计每个基金的数据点数
    fund_data_counts = df2_filtered.groupby('innercode').size()
    print(f"基金{data_freq}数据点数统计范围: {fund_data_counts.min()} - {fund_data_counts.max()}")

    # 筛选数据点数 >= 要求的基金
    valid_innercodes_step2 = fund_data_counts[fund_data_counts >= min_data_points].index.tolist()
    print(f"df2数据点数筛选后基金数量: {len(valid_innercodes_step2)}")

    # 筛选df3中对应期别return不为空的基金
    return_col = f'interval_return_{period}'
    df3_filtered = df3[
        (df3['innercode'].isin(valid_innercodes_step2)) &
        # (df3['end_date'] == calculation_date) &
        (df3[return_col].notna())
        ]
    print(f"df3中在计算日期有{return_col}数据的基金数量: {len(df3_filtered)}")

    # 获取最终的基金列表
    final_funds = df3_filtered['innercode'].unique().tolist()
    print(f"最终符合条件的{period}月期基金数量: {len(final_funds)}")

    return final_funds


def calculate_metrics(df_weekly, df_monthly, df3, valid_funds, calculation_date, period):
    """
    计算核心指标
    period: 12, 36, 60
    """
    print(f"开始计算 {period} 月期指标...")
    print(f"待计算基金数量: {len(valid_funds)}")

    calc_date = pd.to_datetime(calculation_date, format='%Y%m%d')

    # 根据期别选择数据源和设置回看年限
    if period == 12:
        # 一年期使用周频数据
        df2 = df_weekly
        data_freq = "周频"
        lookback_years = 1
    elif period == 36:
        # 三年期使用月频数据
        df2 = df_monthly
        data_freq = "月频"
        lookback_years = 3
    elif period == 60:
        # 五年期使用月频数据
        df2 = df_monthly
        data_freq = "月频"
        lookback_years = 5

    lookback_start = calc_date - pd.DateOffset(years=lookback_years)

    results = []

    for i, innercode in enumerate(valid_funds):
        if i % 100 == 0:
            print(f"处理第 {i} 只基金...")

        try:
            # a) 超额收益得分
            excess_data = df3[
                (df3['innercode'] == innercode)
                # & (df3['end_date'] == calculation_date)
                ]

            if len(excess_data) == 0:
                print(f"警告: 基金 {innercode} 在df3中找不到数据，使用默认值")
                excess_return = 0
            else:
                return_col = f'interval_return_{period}'
                excess_return = excess_data[return_col].iloc[0] - 0.01

            # b) 收益稳定性得分
            fund_period_data = df2[
                (df2['innercode'] == innercode) &
                (df2['end_date'] > lookback_start) &
                (df2['end_date'] <= calc_date)
                ]

            if len(fund_period_data) == 0:
                print(f"基金 {innercode} 在{data_freq}数据中找不到数据")
                stability_score = 0
            else:
                # 查找收益率列
                return_col_period = None
                for col in fund_period_data.columns:
                    if 'ret' in col.lower() or 'return' in col.lower():
                        return_col_period = col
                        break

                if return_col_period is None:
                    print(f"基金 {innercode} 找不到收益率列，可用列: {fund_period_data.columns.tolist()}")
                    stability_score = 0
                else:
                    positive_periods = fund_period_data[fund_period_data[return_col_period] > 0]
                    total_periods = len(fund_period_data)
                    stability_score = len(positive_periods) / total_periods if total_periods > 0 else 0

            # c) 风险管理得分
            if len(fund_period_data) == 0 or return_col_period is None:
                risk_score = 0
            else:
                positive_returns = fund_period_data[fund_period_data[return_col_period] > 0][return_col_period]
                negative_returns = fund_period_data[fund_period_data[return_col_period] < 0][return_col_period]

                avg_positive = positive_returns.mean() if len(positive_returns) > 0 else 0
                avg_negative = negative_returns.mean() if len(negative_returns) > 0 else 0

                if avg_positive != 0 and (avg_positive - avg_negative) != 0:
                    risk_score = avg_positive / (avg_positive - avg_negative)
                else:
                    risk_score = 0

            results.append({
                'innercode': innercode,
                f'excess_earning_score_{period}': excess_return,
                f'return_stability_score_{period}': stability_score,
                f'risk_management_score_{period}': risk_score
            })

        except Exception as e:
            print(f"处理基金 {innercode} 时出错: {str(e)}")
            continue

    metrics_df = pd.DataFrame(results)
    print(f"成功计算{period}月期指标的基金数量: {len(metrics_df)}")

    return metrics_df


def standardize_and_score(metrics_df, df3, period):
    """
    标准化指标并计算总分
    period: 12, 36, 60
    """
    print(f"开始标准化 {period} 月期指标...")

    # 检查必要的列是否存在
    required_cols = [f'excess_earning_score_{period}', f'return_stability_score_{period}',
                     f'risk_management_score_{period}']
    missing_cols = [col for col in required_cols if col not in metrics_df.columns]

    if missing_cols:
        print(f"错误: 缺少必要列: {missing_cols}")
        return metrics_df

    if len(metrics_df) == 0:
        print("警告: 输入数据为空")
        return metrics_df

    # 合并基金类型信息
    fund_types = df3[['innercode', 'fund_type']].drop_duplicates()
    metrics_with_type = metrics_df.merge(fund_types, on='innercode', how='left')
    metrics_with_type['fund_type'] = metrics_with_type['fund_type'].fillna('Unknown')

    # Z-score标准化
    standardized_metrics = metrics_with_type.copy()

    for metric in required_cols:
        print(f"正在标准化指标: {metric}")

        standardized_values = []

        for fund_type in standardized_metrics['fund_type'].unique():
            type_mask = standardized_metrics['fund_type'] == fund_type
            type_data = standardized_metrics.loc[type_mask, metric]

            if len(type_data) > 1 and type_data.std() > 0:
                z_scores = (type_data - type_data.mean()) / type_data.std()
                standardized_values.extend(z_scores.tolist())
            else:
                standardized_values.extend([0] * len(type_data))

        standardized_metrics[f'standard_{metric}'] = standardized_values

    # 计算总分（使用标准化后的指标值）
    standardized_metrics[f'comprehensive_rating_score_{period}'] = (
            0.4 * standardized_metrics[f'standard_excess_earning_score_{period}'] +
            0.3 * standardized_metrics[f'standard_return_stability_score_{period}'] +
            0.3 * standardized_metrics[f'standard_risk_management_score_{period}']
    )

    print(f"{period}月期标准化完成")
    return standardized_metrics


def assign_star_ratings(standardized_df, period):
    """
    分配星级评级
    period: 12, 36, 60
    """
    print(f"开始分配 {period} 月期星级评级...")

    if len(standardized_df) == 0:
        return standardized_df

    rated_df = standardized_df.copy()

    # 定义星级划分函数
    def get_star_num(rank):
        if rank >= 0.9:
            return 5
        elif rank >= 0.65:
            return 4
        elif rank >= 0.35:
            return 3
        elif rank >= 0.1:
            return 2
        else:
            return 1

    # 按基金类型分组计算排名和星级
    metrics_to_rate = [
        f'standard_excess_earning_score_{period}',
        f'standard_return_stability_score_{period}',
        f'standard_risk_management_score_{period}',
        f'comprehensive_rating_score_{period}'
    ]

    for metric in metrics_to_rate:
        if metric not in rated_df.columns:
            continue

        # 计算百分位排名（按基金类型分组）
        rated_df[f'{metric}_rank'] = rated_df.groupby('fund_type')[metric].rank(pct=True)

        # 分配星级
        star_column = f"{metric.replace(f'_score_{period}', '')}_star_num_{period}"
        rated_df[star_column] = rated_df[f'{metric}_rank'].apply(get_star_num)
        print(f"已分配星级字段: {star_column}")

    return rated_df


def merge_all_periods(results_12, results_36, results_60, calculation_date):
    """
    合并所有期别的结果
    """
    print("开始合并所有期别结果...")

    # 创建一个基础DataFrame，包含所有基金的innercode和fund_type
    all_innercodes = set()
    all_fund_data = []

    # 收集所有基金的innercode和fund_type
    for period_results in [results_12, results_36, results_60]:
        if not period_results.empty:
            fund_info = period_results[['innercode', 'fund_type']].drop_duplicates()
            all_fund_data.append(fund_info)
            all_innercodes.update(period_results['innercode'].unique())

    if not all_fund_data:
        print("警告: 所有期别都没有结果")
        return pd.DataFrame()

    # 创建基础DataFrame
    base_df = pd.concat(all_fund_data, ignore_index=True).drop_duplicates('innercode')
    base_df['end_date'] = calculation_date

    # 合并各期别数据
    periods_data = {}
    for period, period_results in zip([12, 36, 60], [results_12, results_36, results_60]):
        if not period_results.empty:
            # 选择需要的列（去掉innercode和fund_type，因为基础DataFrame已经有了）
            # 同时去掉排名列，只保留指标值和星级
            period_cols = [col for col in period_results.columns
                           if col not in ['innercode', 'fund_type', 'end_date']
                           and not col.endswith('_rank')]
            periods_data[period] = period_results[['innercode'] + period_cols]
            print(f"{period}月期可用字段: {period_cols}")

    # 合并到基础DataFrame
    final_df = base_df.copy()
    for period, period_data in periods_data.items():
        final_df = final_df.merge(period_data, on='innercode', how='left')
        print(f"已合并{period}月期数据")

    # 重新排列列的顺序，让同期的指标在一起
    column_order = ['innercode', 'end_date', 'fund_type']

    # 添加各期别的指标和星级
    for period in [12, 36, 60]:
        # 指标字段
        indicator_columns = [
            f'excess_earning_score_{period}',
            f'return_stability_score_{period}',
            f'risk_management_score_{period}',
            f'standard_excess_earning_score_{period}',
            f'standard_return_stability_score_{period}',
            f'standard_risk_management_score_{period}',
            f'comprehensive_rating_score_{period}'
        ]

        # 星级字段
        star_columns = [
            f'standard_excess_earning_star_num_{period}',
            f'standard_return_stability_star_num_{period}',
            f'standard_risk_management_star_num_{period}',
            f'comprehensive_rating_star_num_{period}'
        ]

        # 只添加实际存在的列
        for col in indicator_columns + star_columns:
            if col in final_df.columns:
                column_order.append(col)

    final_output = final_df[column_order]

    print(f"合并完成，总记录数: {len(final_output)}")
    print(f"最终输出字段: {final_output.columns.tolist()}")

    return final_output


def monthly_fund_rating_calculation(df1, df_weekly, df_monthly, df3, calculation_date):
    """
    月度基金评级完整流程 - 多期别版本
    """
    print(f"开始计算 {calculation_date} 的多期别基金评级...")

    # 检查输入数据
    if not check_input_data(df1, df_weekly, df_monthly, df3, calculation_date):
        print("输入数据检查失败，退出计算")
        return pd.DataFrame()

    try:
        # 分别计算三个期别
        periods = [12, 36, 60]
        period_results = {}

        for period in periods:
            print(f"\n{'=' * 50}")
            print(f"处理 {period} 月期评级")
            print(f"{'=' * 50}")

            # 1. 筛选合格基金样本
            valid_funds = filter_fund_samples(df1, df_weekly, df_monthly, df3, calculation_date, period)

            if len(valid_funds) == 0:
                print(f"没有找到符合条件的{period}月期基金")
                period_results[period] = pd.DataFrame()
                continue

            # 2. 计算基础指标
            metrics_df = calculate_metrics(df_weekly, df_monthly, df3, valid_funds, calculation_date, period)

            if len(metrics_df) == 0:
                print(f"指标计算后没有有效数据({period}月期)")
                period_results[period] = pd.DataFrame()
                continue

            # 3. 标准化并计算总分
            standardized_df = standardize_and_score(metrics_df, df3, period)

            # 4. 分配星级评级
            final_result = assign_star_ratings(standardized_df, period)

            period_results[period] = final_result
            print(f"{period}月期处理完成: {len(final_result)} 只基金")
            if not final_result.empty:
                print(f"{period}月期包含的字段: {final_result.columns.tolist()}")

        # 5. 合并所有期别结果
        final_output = merge_all_periods(
            period_results.get(12, pd.DataFrame()),
            period_results.get(36, pd.DataFrame()),
            period_results.get(60, pd.DataFrame()),
            calculation_date
        )

        print(f"\n多期别计算完成！")
        print(f"一年期基金数量: {len(period_results.get(12, pd.DataFrame()))}")
        print(f"三年期基金数量: {len(period_results.get(36, pd.DataFrame()))}")
        print(f"五年期基金数量: {len(period_results.get(60, pd.DataFrame()))}")
        print(f"总输出记录数: {len(final_output)}")

        return final_output

    except Exception as e:
        print(f"计算过程中出现错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def pf_fundrating():
    """
    计算私募基金评级月频
    """
    logger.info(f'pf_fundrating ------------------------------------------------')
    flag, run_day, month_date = check_date()
    logger.info(f'flag: {flag}  run_day: {run_day}')

    if flag:
        engine = DbUtil.get_engine('priv_fund')
        calculation_date = pd.to_datetime(month_date)

        fund_pool_query = """
        select a.inner_code innercode,
        greatest(COALESCE(MIN(a.inception_date), '1000-01-01'),
                COALESCE(MIN(b.end_date), '1000-01-01'),
                COALESCE(MIN(c.start_date), '1000-01-01')) start_date
        from pf_fund_info a 
        join pf_weekly_ret b 
        on a.inner_code = b.innercode
        left join pf_strategy_type_change c 
        on a.inner_code = c.innercode
        where a.p_fund_id = a.fund_id or a.p_fund_id is null
        group by a.inner_code
        """
        fund_pool = pd.read_sql(fund_pool_query, engine)
        fund_pool['start_date'] = pd.to_datetime(fund_pool['start_date'])

        weekly_ret_query = """
        select innercode,date end_date,weekly_return `return` from pf_weekly_ret where weekly_return is not null
        """
        weekly_ret = pd.read_sql(weekly_ret_query, engine)
        weekly_ret['end_date'] = pd.to_datetime(weekly_ret['end_date'])

        monthly_ret_query = """
        select innercode,date end_date,monthly_return `return` from pf_monthly_ret where monthly_return is not null
        """
        monthly_ret = pd.read_sql(monthly_ret_query, engine)
        monthly_ret['end_date'] = pd.to_datetime(monthly_ret['end_date'])

        interval_ret_query = f"""
        select innercode,end_date,interval_return_12,interval_return_36,interval_return_60,fund_type 
        from pf_interval_return 
        where category = 2 and interval_return_12 is not null and fund_type != '' and
        end_date = (select max(end_date) from pf_interval_return where end_date <= '{calculation_date}')     
        """
        interval_ret = pd.read_sql(interval_ret_query, engine)
        interval_ret['end_date'] = pd.to_datetime(interval_ret['end_date'])

        df = monthly_fund_rating_calculation(fund_pool, weekly_ret, monthly_ret, interval_ret, calculation_date)

        # logger.info(df)

        DbHandleUtil.save('pf_fundrating', df, 'priv_fund', False, ext_sql=f"""
                                                        DELETE from pf_fundrating where end_date = '{calculation_date}'""")


if __name__ == '__main__':
    pf_fundrating()