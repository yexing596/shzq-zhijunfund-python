#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from dateutil.relativedelta import relativedelta



# 20231025 基金经理雷达能力评分
# 更新频率： 每季度更新一次，SHZQ_PubCompRating表为最新数据，则更新上一季度的数据；
# 范围：不限


# 获取SHZQ_PubCompRating最大截止日期
def get_max_reportdate():
    sql = f'''select max(EndDate) as ReportDate from SHZQ_PubCompRating'''
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql(sql, engine)
    result = df['ReportDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')
    year = run_day.year
    month = run_day.month

    if month < 3:
        report_date = str(year-1) + '-12-31'
    elif month < 6:
        report_date = str(year) + '-03-31'
    elif month < 9:
        report_date = str(year) + '-06-30'
    else:
        report_date = str(year) + '-09-30'

    # 运行日期要求：SHZQ_PubCompRating表为最新数据
    date_target = get_max_reportdate()  # %Y-%m-%d
    logger.info(f'max_reportdate: {date_target}')

    if report_date == date_target:
        flag = True

    return flag, run_day_str, report_date


def write_db(df, df2_capture):
    table_name = 'SHZQ_ManagerAbilityRadar'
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

    table2_name = 'SHZQ_ManagerAbilityData'
    n2 = len(df2_capture)
    logger.info(f'df2_capture_db: {n2}')
    if n2 > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date2 = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table2_name} where EndDate='{report_date2}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date2}')

        # 插入新数据
        df2_capture.to_sql(table2_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def create_date_range(year, end):
    end = datetime.datetime.strptime(end, '%Y-%m-%d')
    start = end + relativedelta(days=1) - relativedelta(months=12 * year)
    months = []
    for i in range(12 * year):
        months.append((start + relativedelta(months=i)).strftime('%Y-%m'))
    return year, start, end, months



def concat_df_list(df_list: list) -> pd.DataFrame:
    tmp_list = [d for d in df_list if d is not None]
    if len(tmp_list) == 0:
        return pd.DataFrame()
    return pd.concat(tmp_list)


def calc_rb(df, tag):
    df = df.copy()
    df.rename(columns={"monthly_return": "rb"}, inplace=True)
    if tag == "权益型":  # 000985 中证全指
        df = df[df["index_code"] == "000985"]
    elif tag == "固收型":  # H11001 中证全债
        df = df[df["index_code"] == "H11001"]
    elif tag == "偏债混合":  # 000300 沪深300 * 25% + H11001 中证全债 * 75%
        df_1 = df[df["index_code"] == "000300"]
        df_2 = df[df["index_code"] == "H11001"]
        df = pd.merge(df_1, df_2, on='MonthKey')
        df["rb"] = df["rb_x"] * .25 + df["rb_y"] * .75
    df["SpliceClass"] = tag
    return df[["MonthKey", "SpliceClass", "rb"]]


def calc_score(df_rb, df_rp, date_range):
    period, start, end, months = date_range
    period_dict = {1: "One", 3: "Three", 5: "Five"}
    print(f"进攻率分计算 周期: {period}, 范围: {start} ~ {end}")
    df_rb = df_rb[df_rb["MonthKey"].isin(months)]
    df_rp = df_rp[df_rp["MonthKey"].isin(months)]
    df = pd.merge(df_rp, df_rb, left_on=['MonthKey', 'SpliceClass'], right_on=['MonthKey', 'SpliceClass'])

    def calc_capture_score(df_1, tag, ascending, method):
        df_1 = df_1.groupby(["PersonalCode", "SpliceClass"]).agg(rp=("rp", "sum"), rb=("rb", "sum")).reset_index()
        df_1["period"] = period_dict.get(period, str(period))
        df_1["tag"] = tag
        df_1["EndDate"] = end
        df_1["Capture"] = df_1["rp"] / df_1["rb"]
        df_1 = df_1.sort_values('Capture', ascending=False)
        df_1['Rank'] = df_1.groupby(['SpliceClass'])['Capture'].rank(ascending=ascending, method=method)
        df_1['CaptureScore'] = df_1.groupby(['SpliceClass'])['Capture'].rank(ascending=ascending, method=method,
                                                                             pct=True) * 100
        return df_1
    # Down下行是倒序跟Up上行是正序
    df_list = [
        calc_capture_score(df[df["rb"] > 0], "Up", True, 'max'),
        calc_capture_score(df[df["rb"] < 0], "Down", False, 'min'),
    ]
    return concat_df_list(df_list)


def to_poivt(df: pd.DataFrame, column):
    result = df.pivot_table(index=['PersonalCode', 'SpliceClass', 'EndDate'], columns=['period', 'tag'], values=column, aggfunc='first')
    # 重命名生成的列
    result.columns = [f"{col[0]}{col[1]}{column}" for col in result.columns]
    # 重置索引
    result = result.reset_index().round(4)
    print(f"result of {column} =>\n{result}")
    return result


def manager_ability_radar():
    logger.info(f'manager_ability_radar ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    df = pd.read_sql("""select z.PersonalCode,z.ChineseName,z.EndDate,z.SpliceClass,z.PeriodSize,(1 - z.Alpha_PercentRank)*100 StockAbilityScore,
    (1 - z.TS_PercentRank)*100 TimingAbilityScore,(1 - z.Sharpe_PercentRank)*100 SharpRatioScore,
    z.CompanyCompositeRating,z.EmploymentAverage,z.EmploymentAll from 
    (select a.PersonalCode,b.ChineseName,a.EndDate,a.SpliceClass,a.PeriodSize,CASE
            WHEN a.Alpha_PercentRank < 0 THEN NULL
            ELSE a.Alpha_PercentRank
            end as Alpha_PercentRank,
    CASE
            WHEN a.TS_PercentRank < 0 THEN NULL
            ELSE a.TS_PercentRank
            end as TS_PercentRank,
    CASE
            WHEN a.Sharpe_PercentRank < 0 THEN NULL
            ELSE a.Sharpe_PercentRank
            end as Sharpe_PercentRank,c.CompositeRating CompanyCompositeRating,
        d.EmploymentAverage,d.EmploymentAll
        from SHZQ_FundManagerCompositeIndex a
        left join zhijunfund.fund_manager_information b
        on a.PersonalCode = b.PersonalCode
        left join SHZQ_PubCompRating c
        on b.company_code = c.InvestAdvisorCode and a.EndDate = c.EndDate
        left join SHZQ_FundManagerExperienceTime d
        on a.PersonalCode = d.PersonalCode and d.EndDate = (select max(EndDate) from SHZQ_FundManagerExperienceTime 
										where EndDate <= (select max(EndDate) from SHZQ_FundManagerCompositeIndex))
        where a.EndDate = (select max(EndDate) from SHZQ_FundManagerCompositeIndex) and a.PeriodSize in (12,36,60) and
        a.Sharpe_MissingRate <= 0.1
        order by a.PersonalCode,a.SpliceClass,a.PeriodSize) z
    """, engine)

    # 将小于0的值替换为空值
    # df[['StockAbilityScore', 'TimingAbilityScore', 'SharpRatioScore']] = df[['StockAbilityScore', 'TimingAbilityScore', 'SharpRatioScore']].applymap(lambda x: x if x >= 0 else np.nan)

    # 创建新的列，将相应periodsize下的值添加到新列中
    df['OneStockAbilityScore'] = df.apply(lambda row: row['StockAbilityScore'] if row['PeriodSize'] == 12 else np.nan,
                                          axis=1)
    df['OneTimingAbilityScore'] = df.apply(lambda row: row['TimingAbilityScore'] if row['PeriodSize'] == 12 else np.nan,
                                           axis=1)
    df['OneSharpRatioScore'] = df.apply(lambda row: row['SharpRatioScore'] if row['PeriodSize'] == 12 else np.nan,
                                        axis=1)

    df['ThreeStockAbilityScore'] = df.apply(lambda row: row['StockAbilityScore'] if row['PeriodSize'] == 36 else np.nan,
                                            axis=1)
    df['ThreeTimingAbilityScore'] = df.apply(
        lambda row: row['TimingAbilityScore'] if row['PeriodSize'] == 36 else np.nan, axis=1)
    df['ThreeSharpRatioScore'] = df.apply(lambda row: row['SharpRatioScore'] if row['PeriodSize'] == 36 else np.nan,
                                          axis=1)

    df['FiveStockAbilityScore'] = df.apply(lambda row: row['StockAbilityScore'] if row['PeriodSize'] == 60 else np.nan,
                                           axis=1)
    df['FiveTimingAbilityScore'] = df.apply(
        lambda row: row['TimingAbilityScore'] if row['PeriodSize'] == 60 else np.nan, axis=1)
    df['FiveSharpRatioScore'] = df.apply(lambda row: row['SharpRatioScore'] if row['PeriodSize'] == 60 else np.nan,
                                         axis=1)

    df['OneCompanyCompositeRating'] = df.apply(
        lambda row: row['CompanyCompositeRating'] if row['PeriodSize'] == 12 else np.nan, axis=1)
    df['OneEmploymentAverage'] = df.apply(lambda row: row['EmploymentAverage'] if row['PeriodSize'] == 12 else np.nan,
                                          axis=1)
    df['OneEmploymentAll'] = df.apply(lambda row: row['EmploymentAll'] if row['PeriodSize'] == 12 else np.nan, axis=1)

    df['ThreeCompanyCompositeRating'] = df.apply(
        lambda row: row['CompanyCompositeRating'] if row['PeriodSize'] == 36 else np.nan, axis=1)
    df['ThreeEmploymentAverage'] = df.apply(lambda row: row['EmploymentAverage'] if row['PeriodSize'] == 36 else np.nan,
                                            axis=1)
    df['ThreeEmploymentAll'] = df.apply(lambda row: row['EmploymentAll'] if row['PeriodSize'] == 36 else np.nan, axis=1)

    df['FiveCompanyCompositeRating'] = df.apply(
        lambda row: row['CompanyCompositeRating'] if row['PeriodSize'] == 60 else np.nan, axis=1)
    df['FiveEmploymentAverage'] = df.apply(lambda row: row['EmploymentAverage'] if row['PeriodSize'] == 60 else np.nan,
                                           axis=1)
    df['FiveEmploymentAll'] = df.apply(lambda row: row['EmploymentAll'] if row['PeriodSize'] == 60 else np.nan, axis=1)

    # 删除原来的列
    df = df.drop(['PeriodSize', 'StockAbilityScore', 'TimingAbilityScore', 'SharpRatioScore', 'CompanyCompositeRating',
                  'EmploymentAverage', 'EmploymentAll'], axis=1)

    # 将相同的personalcode和spliceclass下的数据合并为一行，并保留唯一值
    df = df.groupby(['PersonalCode', 'SpliceClass']).first().reset_index()

    # 计算CompanyCompositeRating的正序排名百分比
    df['OneCompanyCompositeScore'] = df.groupby(['SpliceClass'])['OneCompanyCompositeRating'].rank(ascending=True,
                                                                                                   method='max',
                                                                                                   pct=True) * 100
    df['ThreeCompanyCompositeScore'] = df.groupby(['SpliceClass'])['ThreeCompanyCompositeRating'].rank(ascending=True,
                                                                                                       method='max',
                                                                                                       pct=True) * 100
    df['FiveCompanyCompositeScore'] = df.groupby(['SpliceClass'])['FiveCompanyCompositeRating'].rank(ascending=True,
                                                                                                     method='max',
                                                                                                     pct=True) * 100

    # 计算EmploymentAverage的正序排名百分比
    df['OneEmploymentAverageScore'] = df.groupby(['SpliceClass'])['OneEmploymentAverage'].rank(ascending=True,
                                                                                               method='max',
                                                                                               pct=True) * 100
    df['ThreeEmploymentAverageScore'] = df.groupby(['SpliceClass'])['ThreeEmploymentAverage'].rank(ascending=True,
                                                                                                   method='max',
                                                                                                   pct=True) * 100
    df['FiveEmploymentAverageScore'] = df.groupby(['SpliceClass'])['FiveEmploymentAverage'].rank(ascending=True,
                                                                                                 method='max',
                                                                                                 pct=True) * 100

    # 计算EmploymentAll的正序排名百分比
    df['OneEmploymentAllScore'] = df.groupby(['SpliceClass'])['OneEmploymentAll'].rank(ascending=True, method='max',
                                                                                       pct=True) * 100
    df['ThreeEmploymentAllScore'] = df.groupby(['SpliceClass'])['ThreeEmploymentAll'].rank(ascending=True,
                                                                                           method='max', pct=True) * 100
    df['FiveEmploymentAllScore'] = df.groupby(['SpliceClass'])['FiveEmploymentAll'].rank(ascending=True, method='max',
                                                                                         pct=True) * 100

    df['OneScore'] = df[['OneStockAbilityScore', 'OneTimingAbilityScore', 'OneSharpRatioScore', 'OneEmploymentAllScore',
                         'OneEmploymentAverageScore', 'OneCompanyCompositeScore']].sum(axis=1)
    df['Onecount'] = df[['OneStockAbilityScore', 'OneTimingAbilityScore', 'OneSharpRatioScore', 'OneEmploymentAllScore',
                         'OneEmploymentAverageScore', 'OneCompanyCompositeScore']].count(axis=1)
    df['OneScore'] = df['OneScore'] / df['Onecount']

    df['ThreeScore'] = df[
        ['ThreeStockAbilityScore', 'ThreeTimingAbilityScore', 'ThreeSharpRatioScore', 'ThreeEmploymentAllScore',
         'ThreeEmploymentAverageScore', 'ThreeCompanyCompositeScore']].sum(axis=1)
    df['Threecount'] = df[
        ['ThreeStockAbilityScore', 'ThreeTimingAbilityScore', 'ThreeSharpRatioScore', 'ThreeEmploymentAllScore',
         'ThreeEmploymentAverageScore', 'ThreeCompanyCompositeScore']].count(axis=1)
    df['ThreeScore'] = df['ThreeScore'] / df['Threecount']

    df['FiveScore'] = df[
        ['FiveStockAbilityScore', 'FiveTimingAbilityScore', 'FiveSharpRatioScore', 'FiveEmploymentAllScore',
         'FiveEmploymentAverageScore', 'FiveCompanyCompositeScore']].sum(axis=1)
    df['Fivecount'] = df[
        ['FiveStockAbilityScore', 'FiveTimingAbilityScore', 'FiveSharpRatioScore', 'FiveEmploymentAllScore',
         'FiveEmploymentAverageScore', 'FiveCompanyCompositeScore']].count(axis=1)
    df['FiveScore'] = df['FiveScore'] / df['Fivecount']
    df['EndDate'] = df['EndDate'].dt.strftime('%Y-%m-%d')

    df_rb = pd.read_sql("""select index_code,`year`,`month`,monthly_return as rb from zhijunfund.index_monthly_ret
    where index_code in ('000985','H11001','000300') order by index_code,end_date desc
    """, engine)
    df_rb['MonthKey'] = df_rb.apply(lambda row: str(row['year']) + '-' + str(row['month']).zfill(2), axis=1)
    df_list = []
    df_list.append(calc_rb(df_rb, "权益型"))
    df_list.append(calc_rb(df_rb, "固收型"))
    df_list.append(calc_rb(df_rb, "偏债混合"))
    df_rb = concat_df_list(df_list)

    # "PersonalCode","SpliceClass","TradingDay","NVRDailyGrowthRate"
    df_rp = pd.read_sql("""SELECT DISTINCT
        a.PersonalCode,
        c.ChineseName AS Name,
        CASE
    WHEN a.SpliceClass = 10103100 THEN
        '权益型'
    WHEN a.SpliceClass = 10103101 THEN
        '固收型'
    WHEN a.SpliceClass = 10103102 THEN
        '偏债混合'
    ELSE
        NULL
    END AS SpliceClass,
     a.TradingDay,
     a.NVRDailyGrowthRate
    FROM
        SHZQ_FundSpliceNetValue_D a
    JOIN SHZQ_FundManagerCompositeIndex b ON a.PersonalCode = b.PersonalCode
    LEFT JOIN zhijunfund.fund_manager_information c ON a.PersonalCode = c.PersonalCode
    WHERE
        b.EndDate = (
            SELECT
                max(EndDate)
            FROM
                SHZQ_FundManagerCompositeIndex
        )
    AND b.PeriodSize IN (12, 36, 60)
    AND b.Sharpe_MissingRate <= 0.1
    AND (
        a.TradingDay > DATE_SUB(b.EndDate, INTERVAL 5 YEAR)
        AND a.TradingDay <= b.EndDate
    )
    AND a.SpliceClass IN (10103100, 10103101, 10103102)
    ORDER BY
        a.PersonalCode,
        SpliceClass,
        a.TradingDay
    """, engine)
    df_rp['MonthKey'] = df_rp['TradingDay'].dt.strftime('%Y-%m')
    df_rp['rp'] = 1 + df_rp['NVRDailyGrowthRate']
    # 按月汇总
    df_rp = df_rp.groupby(["PersonalCode", "Name", "SpliceClass", "MonthKey"]).agg(rp=("rp", "prod")).reset_index()
    df_rp["rp"] = df_rp["rp"] - 1

    df_list = []
    df_list.append(calc_score(df_rb, df_rp, create_date_range(1, df['EndDate'][0])))
    df_list.append(calc_score(df_rb, df_rp, create_date_range(3, df['EndDate'][0])))
    df_list.append(calc_score(df_rb, df_rp, create_date_range(5, df['EndDate'][0])))
    df2 = concat_df_list(df_list)
    df2_capture = to_poivt(df2, "Capture")

    df2_capturescore = to_poivt(df2, "CaptureScore")
    df2_capturescore = df2_capturescore.drop(['EndDate'], axis=1)

    df = pd.merge(df, df2_capturescore, on=['PersonalCode', 'SpliceClass'], how='left')
    df = df.rename(columns={'SpliceClass': 'ManagerTagName', 'ChineseName': 'Name'})

    # 创建匹配字典
    tag_mapping = {
        '权益型': 10100100,
        '偏债混合': 10100101,
        '固收型': 10100102
    }

    df['ManagerTagCode'] = df['ManagerTagName'].map(tag_mapping)
    df.replace({np.nan: None}, inplace=True)

    df = df[['PersonalCode', 'Name', 'EndDate', 'OneStockAbilityScore', 'OneTimingAbilityScore', 'OneUpCaptureScore',
             'OneDownCaptureScore', 'OneSharpRatioScore', 'OneEmploymentAllScore', 'OneEmploymentAverageScore',
             'OneCompanyCompositeScore', 'ThreeStockAbilityScore', 'ThreeTimingAbilityScore', 'ThreeSharpRatioScore',
             'ThreeEmploymentAllScore', 'ThreeEmploymentAverageScore', 'ThreeCompanyCompositeScore',
             'ThreeUpCaptureScore', 'ThreeDownCaptureScore', 'FiveStockAbilityScore', 'FiveTimingAbilityScore',
             'FiveSharpRatioScore', 'FiveEmploymentAllScore', 'FiveEmploymentAverageScore', 'FiveUpCaptureScore',
             'FiveDownCaptureScore', 'FiveCompanyCompositeScore', 'ManagerTagCode', 'ManagerTagName',
             'OneScore', 'ThreeScore', 'FiveScore']]

    flag, run_day, report_date = check_date()
    logger.info(f'flag: {flag}  run_day: {run_day}')

    if flag:
        try:
            logger.info(f'report_date: {report_date}')
            write_db(df, df2_capture)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    manager_ability_radar()
