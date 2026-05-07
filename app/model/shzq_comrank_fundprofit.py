#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from typing import Dict, List, Set
from dateutil.relativedelta import relativedelta
import re


# 20241210 基金公司单一指标排名：基金公司下辖公募基金利润合计排名
# 更新频率： 每季度更新一次，每季度结束后的第17个工作日更新上一季度的数据


pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期
    engine = DbUtil.get_engine('jywinnet')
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

    if month < 3:
        report_date = str(year-1) + '-12-31'
    elif month < 6:
        report_date = str(year) + '-03-31'
    elif month < 9:
        report_date = str(year) + '-06-30'
    else:
        report_date = str(year) + '-09-30'

    # 运行日期要求：季度结束后的第17个工作日
    date_target = get_trading_day_nth(report_date, 17)  # %Y-%m-%d
    logger.info(f'SHZQ_ComRank_FundProfit date_target: {date_target}')

    if run_day_str == date_target:
        flag = True

    return flag, run_day_str, report_date


def write_db(df):
    table_name = 'SHZQ_ComRank_FundProfit'
    n = len(df)
    logger.info(f'SHZQ_ComRank_FundProfit df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_ComRank_FundProfit old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_ComRank_FundProfit new_data write done')
    else:
        logger.info(f'SHZQ_ComRank_FundProfit no new_data')


def generate_fund_types(func_type_code):
    yield "全市场（含货）"
    code_int = int(func_type_code)
    if code_int not in [131010, 124010]:
        yield "全市场（非货）"
    if code_int in [131010, 121020, 121030, 111030, 122010, 122020, 163010, 143010, 121040, 121050, 121060, 124010, 114010]:
        yield "固定收益类（含货）"
    if code_int in [121020, 121030, 111030, 122010, 122020, 163010, 143010, 121040, 121050, 121060, 114010, 124010]:
        yield "固定收益类（去货）"
    if code_int in [101010, 101020, 102010, 102020, 111010, 111020, 111040, 161010, 162010, 141010, 142010, 141020, 112010]:
        yield "权益类"
    if code_int in [141020, 102010, 122010, 102020, 122020, 112010]:
        yield "被动指数类"
    if code_int in [101010, 101020, 111010, 111020, 111040, 161010, 162010, 141010, 142010]:
        yield "主动权益类"


def create_date_range(suffix, end):
    if suffix == "YTD":  # 当年
        return end.replace(month=1, day=1), end
    matches = re.findall(r'YM(\d+)', suffix)  # T-1年
    if matches:
        if not (end.month == 12 and end.day == 31):
            end = end.replace(month=12, day=31, year=end.year - 1)
        year = int(matches[0])
        start = end.replace(month=1, day=1, year=end.year - year + 1)
        return start, end
    matches = re.findall(r'R(\d+)M', suffix)  # 近n月
    if matches:
        month = int(matches[0])
        return (end + relativedelta(days=1) - relativedelta(months=month)), end
    matches = re.findall(r'R(\d+)Y', suffix)  # 近n年
    if matches:
        year = int(matches[0])
        return (end + relativedelta(days=1) - relativedelta(years=year)), end


def calc_profit(df, suffix, end_date):
    start, end = create_date_range(suffix, end_date)
    logger.info(f"基金利润及排名计算 周期: {suffix}, 范围: {start} ~ {end}")
    c1 = (df['FundMinDate'] <= start) & (start <= df['FundMaxDate'])
    c2 = (df['FundMinDate'] <= end) & (end <= df['FundMaxDate'])
    unique_c1 = df[c1][["InvestAdvisorCode", "FundType"]].drop_duplicates()
    unique_c2 = df[c2][["InvestAdvisorCode", "FundType"]].drop_duplicates()
    intersection = pd.merge(unique_c1, unique_c2, on=["InvestAdvisorCode", "FundType"])
    df = df.merge(intersection, on=["InvestAdvisorCode", "FundType"])
    # df.to_csv('C:\\Users\\53182\\Desktop\\易方达_test1.csv', index=False)

    df = df[(df["MinDate"] <= start) & (df["MaxDate"] > end) &
            (df["ReportDate"] >= start) & (df["ReportDate"] <= end)].copy()

    df["EndDate"] = end_date
    matches = re.findall(r'R(\d+)Y', suffix)
    df["Period"] = int(matches[0])
    # df.to_csv('C:\\Users\\53182\\Desktop\\中信保诚_test2.csv', index=False)

    keys = ["InvestAdvisorCode", "InvestAdvisorNameAbbr", "FundType", "EndDate", "Period"]
    df = df.groupby(keys).agg(TotalProfit=("TotalProfit", "sum")).reset_index()
    if suffix != "YTD":
        rank_keys = ["FundType"]
        df_1 = df.groupby(rank_keys).agg(Total=("TotalProfit", "count"))
        df['Rank'] = df.groupby(rank_keys)['TotalProfit'].rank(method='min', ascending=False)
        df = pd.merge(df, df_1, left_on=rank_keys, right_on=rank_keys)
        df['Rank'] = df['Rank'].astype(int).astype(str) + '/' + df['Total'].astype(str)
        df = df[df["Total"] >= 10]
        df = df.drop("Total", axis=1)
    return df


def get_quarter_dates(date: datetime.datetime):
    # 获取月份
    month = date.month
    # 确定季度开始和结束日期
    if 1 <= month <= 3:
        start_date = datetime.datetime(date.year, 1, 1)  # 第一季度开始
        end_date = datetime.datetime(date.year, 3, 31)  # 第一季度结束
    elif 4 <= month <= 6:
        start_date = datetime.datetime(date.year, 4, 1)  # 第二季度开始
        end_date = datetime.datetime(date.year, 6, 30)  # 第二季度结束
    elif 7 <= month <= 9:
        start_date = datetime.datetime(date.year, 7, 1)  # 第三季度开始
        end_date = datetime.datetime(date.year, 9, 30)  # 第三季度结束
    else:
        start_date = datetime.datetime(date.year, 10, 1)  # 第四季度开始
        end_date = datetime.datetime(date.year, 12, 31)  # 第四季度结束
    return start_date, end_date


def get_quarter_end(date: datetime.datetime):
    # 季度末的下一天是 1.1,4.1,7.1,10.1
    next_day = date + datetime.timedelta(days=1)
    return next_day.month in [1, 4, 7, 10] and next_day.day == 1


def is_changed(prev, curr):
    # 转型后FundType一致才需要增补数据
    prev_fund_type = prev["FundType"]
    curr_fund_type = curr["FundType"]
    prev_report_date = prev["ReportDate"]
    return prev_fund_type == curr_fund_type and not get_quarter_end(prev_report_date)


def copy_df(df: pd.DataFrame, row):
    change_columns = ["ReportDate", "TotalProfit"]
    # 创建 df 的拷贝
    df_copy = df.copy()
    # 遍历 df 的列，更新不在 change_columns 中的列
    for column in df_copy.columns:
        if column not in change_columns and column in row:
            # 将非 change_columns 列的值更新为 row 中的相应值
            df_copy[column] = row.get(column, df_copy[column])
    return df_copy


def read_data(report_date):
    engine = DbUtil.get_engine('jywinnet')
    df_1 = pd.read_sql(f"""    
    select z1.InnerCode,
	z1.SecuCode,
	z1.MainCode,
	z1.Fund_StartDate,
	z1.Fund_EndDate,
	z1.Fund_StartDate_Qrt,
    z1.Fund_EndDate_Qrt,
    z1.InvestAdvisorCode,
	z1.InvestAdvisorNameAbbr,
	z1.FundTypeCode,
	z1.FundTypeName,
	z1.ReportDate,
	z1.TotalProfit 
    from (
    SELECT
	z.InnerCode,
	z.SecuCode,
	z.MainCode,
	z.Fund_StartDate,
	z.Fund_EndDate,
	DATE_FORMAT(z.Fund_StartDate, '%%Y-%%m-01 00:00:00') AS Fund_StartDate_Qrt,
		CASE 
        WHEN QUARTER(z.Fund_EndDate) = 1 THEN CONCAT(YEAR(z.Fund_EndDate), '-03-31')
        WHEN QUARTER(z.Fund_EndDate) = 2 THEN CONCAT(YEAR(z.Fund_EndDate), '-06-30')
        WHEN QUARTER(z.Fund_EndDate) = 3 THEN CONCAT(YEAR(z.Fund_EndDate), '-09-30')
        WHEN QUARTER(z.Fund_EndDate) = 4 THEN CONCAT(YEAR(z.Fund_EndDate), '-12-31')
    END AS Fund_EndDate_Qrt,
	z.InvestAdvisorCode,
	z.InvestAdvisorNameAbbr,
	z.FundTypeCode,
	z.FundTypeName,
	z.ReportDate,
	z.TotalProfit 
    FROM
	(
	SELECT
		a.InnerCode,
		a1.SecurityCode SecuCode,
		a1.MainCode,
		greatest( a1.EstablishmentDate, b.StartDate ) AS Fund_StartDate,
	CASE
			WHEN b.EndDate IS NULL THEN
			STR_TO_DATE( '2100-01-01', '%%Y-%%m-%%d' ) ELSE b.EndDate 
		END AS Fund_EndDate,
		a.company_code AS InvestAdvisorCode,
		aa1.InvestAdvisorAbbrName InvestAdvisorNameAbbr,
	    b.FundType AS FundTypeCode,
		d.FundTypeName,
        c.EndDate AS ReportDate,
        c.TotalProfit 
			FROM
				zhijunfund.fund_information a
				left join jydb.MF_InvestAdvisorOutline aa1 on a.company_code = aa1.InvestAdvisorCode
				JOIN jydb.MF_FundArchives a1 ON a.InnerCode = a1.InnerCode
				JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode
				LEFT JOIN jywinnet.MFE_FundTypeII d ON b.FundType = d.FundTypeCode
				LEFT JOIN jydb.MF_MainFinancialIndexQ c ON a.InnerCode = c.InnerCode
				LEFT JOIN zhijunfund.fund_change_new e ON e.LastInnerCode = a.InnerCode
				LEFT JOIN jywinnet.MFE_FundTypeChangeII f ON f.InnerCode = e.InnerCode 
				AND LEFT ( f.FundType, 2 ) <> 18
				LEFT JOIN jywinnet.MFE_FundTypeII g ON f.FundType = g.FundTypeCode 
			WHERE
				LEFT ( b.FundType, 2 ) <> 18 
				AND a1.EstablishmentDate <= '{report_date}' 
				  -- AND a.company_code = 42746 
			ORDER BY
				a.company_code,
				a.innercode 
			) z ) z1
		 WHERE (z1.InnerCode NOT IN (
                SELECT
                    InnerCode
                FROM
                    zhijunfund.fund_change_new
            ))
        AND (z1.InnerCode NOT IN (
            SELECT
                LastInnerCode
            FROM
                zhijunfund.fund_change_new
        ))
        AND (z1.InnerCode NOT IN (
            SELECT
                InnerCode
            FROM
                jywinnet.MFE_FundTypeChangeII
            WHERE
                LEFT (FundType, 2) <> 18
            GROUP BY
                InnerCode
            HAVING
                count(InnerCode) > 1
        )) AND (z1.InnerCode NOT IN (
            SELECT
                InnerCode
            FROM
                jywinnet.MFE_FundTypeChangeII
            WHERE
                LEFT (FundType, 2) = 18
        )) AND
		 z1.ReportDate BETWEEN z1.Fund_StartDate AND z1.Fund_EndDate
    """, engine)

    df_2 = pd.read_sql(f"""    
    select z1.InnerCode,
    z1.SecuCode,
    z1.MainCode,
    z1.Fund_StartDate,
    z1.Fund_EndDate,
    z1.Fund_StartDate_Qrt,
    z1.Fund_EndDate_Qrt,
    z1.InvestAdvisorCode,
    z1.InvestAdvisorNameAbbr,
    z1.FundTypeCode,
    z1.FundTypeName,
    z1.ReportDate,
    z1.TotalProfit 
    from (
    SELECT
    z.InnerCode,
    z.SecuCode,
    z.MainCode,
    z.Fund_StartDate,
    z.Fund_EndDate,
    DATE_FORMAT(z.Fund_StartDate, '%%Y-%%m-01 00:00:00') AS Fund_StartDate_Qrt,
        CASE 
        WHEN QUARTER(z.Fund_EndDate) = 1 THEN CONCAT(YEAR(z.Fund_EndDate), '-03-31')
        WHEN QUARTER(z.Fund_EndDate) = 2 THEN CONCAT(YEAR(z.Fund_EndDate), '-06-30')
        WHEN QUARTER(z.Fund_EndDate) = 3 THEN CONCAT(YEAR(z.Fund_EndDate), '-09-30')
        WHEN QUARTER(z.Fund_EndDate) = 4 THEN CONCAT(YEAR(z.Fund_EndDate), '-12-31')
    END AS Fund_EndDate_Qrt,
    z.InvestAdvisorCode,
    z.InvestAdvisorNameAbbr,
    z.FundTypeCode,
    z.FundTypeName,
    z.ReportDate,
    z.TotalProfit 
    FROM
    (
    SELECT
        a.InnerCode,
        a1.SecurityCode SecuCode,
        a1.MainCode,
        greatest( a1.EstablishmentDate, b.StartDate ) AS Fund_StartDate,
    CASE
            WHEN b.EndDate IS NULL THEN
            STR_TO_DATE( '2100-01-01', '%%Y-%%m-%%d' ) ELSE b.EndDate 
        END AS Fund_EndDate,
        a.company_code AS InvestAdvisorCode,
        aa1.InvestAdvisorAbbrName InvestAdvisorNameAbbr,
        b.FundType AS FundTypeCode,
        d.FundTypeName,
        c.EndDate AS ReportDate,
        c.TotalProfit 
            FROM
                zhijunfund.fund_information a
                left join jydb.MF_InvestAdvisorOutline aa1 on a.company_code = aa1.InvestAdvisorCode
                JOIN jydb.MF_FundArchives a1 ON a.InnerCode = a1.InnerCode
                JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode
                LEFT JOIN jywinnet.MFE_FundTypeII d ON b.FundType = d.FundTypeCode
                LEFT JOIN jydb.MF_MainFinancialIndexQ c ON a.InnerCode = c.InnerCode
                LEFT JOIN zhijunfund.fund_change_new e ON e.LastInnerCode = a.InnerCode
                LEFT JOIN jywinnet.MFE_FundTypeChangeII f ON f.InnerCode = e.InnerCode 
                AND LEFT ( f.FundType, 2 ) <> 18
                LEFT JOIN jywinnet.MFE_FundTypeII g ON f.FundType = g.FundTypeCode 
            WHERE
                LEFT ( b.FundType, 2 ) <> 18 
                AND a1.EstablishmentDate <= '{report_date}' 
                   -- AND a.company_code = 42746 
            ORDER BY
                a.company_code,
                a.innercode 
            ) z ) z1
        WHERE (z1.InnerCode IN (
                SELECT
                    InnerCode
                FROM
                    zhijunfund.fund_change_new
            )
        OR z1.InnerCode IN (
            SELECT
                LastInnerCode
            FROM
                zhijunfund.fund_change_new
        )
        OR z1.InnerCode IN (
            SELECT
                InnerCode
            FROM
                jywinnet.MFE_FundTypeChangeII
            WHERE
                LEFT (FundType, 2) <> 18
            GROUP BY
                InnerCode
            HAVING
                count(InnerCode) > 1
        )
        OR z1.InnerCode IN (
            SELECT
                InnerCode
            FROM
                jywinnet.MFE_FundTypeChangeII
            WHERE
                LEFT (FundType, 2) = 18
        )) AND
         z1.ReportDate BETWEEN z1.Fund_StartDate_Qrt AND z1.Fund_EndDate_Qrt
    """, engine)

    df_1 = pd.concat([df_1, df_2], axis=0, ignore_index=True).drop_duplicates(subset=['InnerCode', 'ReportDate'])

    # 转换数据类型
    for column in [c for c in df_1.columns if "Date" in c]:
        df_1[column] = pd.to_datetime(df_1[column])
    df_1['TotalProfit'] = pd.to_numeric(df_1['TotalProfit'], errors='coerce')

    def process_group(group):
        # 提取 secucode = maincode 的记录
        same_record = group[group["MainCode"] == group["SecuCode"]]
        if same_record.empty:
            return pd.DataFrame()  # 如果没有 secucode = maincode 的记录，丢弃整个组

        # 获取有效的字段值
        start_date = same_record.iloc[0]["Fund_StartDate"]
        end_date = same_record.iloc[0]["Fund_EndDate"]
        start_date_qrt = same_record.iloc[0]["Fund_StartDate_Qrt"]
        end_date_qrt = same_record.iloc[0]["Fund_EndDate_Qrt"]
        valid_reportdates = set(same_record["ReportDate"])  # 获取有效的 reportdate 集合

        # 替换 secucode ≠ maincode 的 Fund_StartDate 和 Fund_EndDate
        group.loc[group["MainCode"] != group["SecuCode"], "Fund_StartDate"] = start_date
        group.loc[group["MainCode"] != group["SecuCode"], "Fund_EndDate"] = end_date
        group.loc[group["MainCode"] != group["SecuCode"], "Fund_StartDate_Qrt"] = start_date_qrt
        group.loc[group["MainCode"] != group["SecuCode"], "Fund_EndDate_Qrt"] = end_date_qrt

        # 仅保留有效的 reportdate
        group = group[group["ReportDate"].isin(valid_reportdates)]
        return group

    # 按 maincode 分组处理
    df_1 = df_1.groupby("MainCode", group_keys=False).apply(process_group)

    df_fund_type = pd.DataFrame({"FundTypeCode": df_1["FundTypeCode"].unique()})
    df_fund_type["FundType"] = df_fund_type["FundTypeCode"].apply(lambda x: list(generate_fund_types(x)))
    df_fund_type = df_fund_type.explode('FundType')

    df_1 = pd.merge(df_1, df_fund_type, left_on=["FundTypeCode"], right_on=["FundTypeCode"])

    # 转型后属于同一大类需计算完整季度
    # df_1['SecuCodeNumber'] = df_1['SecuCode'].str.extract(r'(\d+)')
    # df_1 = df_1.sort_values(by=["InvestAdvisorCode", "SecuCodeNumber", "ReportDate"])
    # df_sorted = df_1.sort_values(by=["InvestAdvisorCode", "SecuCodeNumber", "ReportDate"])
    # tmp_group_df = df_sorted.groupby(by=["InvestAdvisorCode", "SecuCodeNumber"])['SecuCode'].unique().reset_index()
    # tmp_group_df = tmp_group_df.rename(columns={"SecuCode": "SecuCodeList"})
    # tmp_group_df["SecuCodeSize"] = tmp_group_df["SecuCodeList"].apply(len)
    # df_1 = df_1.merge(tmp_group_df, on=["InvestAdvisorCode", "SecuCodeNumber"], how="inner")
    # df_list = []
    # # 第一步将不需要处理的直接加入到df_list中
    # df_list.append(df_1[df_1["SecuCodeSize"] <= 1].drop(columns=["SecuCodeList", "SecuCodeSize"]))
    # # 第二步处理产生变化的数据
    # grouped = df_1[df_1["SecuCodeSize"] > 1].groupby(["InvestAdvisorCode", "SecuCodeNumber"])
    # total = len(grouped)
    # count = 0
    # for (InvestAdvisorCode, SecuCodeNumber), group in grouped:
    #     count += 1
    #     SecuCodeList = group.iloc[0]['SecuCodeList']
    #     group = group.drop(columns=['SecuCodeList', 'SecuCodeSize'])
    #     df_list.append(group[group['SecuCode'] == SecuCodeList[0]])
    #     for i in range(1, len(SecuCodeList)):
    #         prev = group[group['SecuCode'] == SecuCodeList[i - 1]]
    #         curr = group[group['SecuCode'] == SecuCodeList[i]]
    #
    #         prev_last_row = prev.iloc[-1]
    #         curr_first_row = curr.iloc[0]
    #
    #         quarter_start_date, quarter_end_date = get_quarter_dates(curr_first_row['ReportDate'])
    #
    #         # 变化后 FundType 一致才需要增补数据
    #         if is_changed(prev_last_row, curr_first_row):
    #             print(f"{count} / {total}: InvestAdvisorCode={InvestAdvisorCode}, SecuCodeNumber={SecuCodeNumber}, "
    #                   f"SecuCodeList={SecuCodeList}, Number={len(group)}")
    #             # 下个季度开始时间
    #             next_quarter_start_date = quarter_end_date + datetime.timedelta(days=1)
    #             quarter_curr_df = curr[
    #                 (curr["ReportDate"] >= quarter_start_date) & (curr["ReportDate"] < next_quarter_start_date)]
    #             quarter_prev_df = prev[
    #                 (prev["ReportDate"] >= quarter_start_date) & (prev["ReportDate"] < next_quarter_start_date)]
    #             # 将本期的修改下添加上上期结尾， 将上期的修改下添加到本期开头
    #             df_list.append(copy_df(quarter_curr_df, prev_last_row))
    #             df_list.append(copy_df(quarter_prev_df, curr_first_row))
    #         df_list.append(curr)
    #
    # df_1 = pd.concat(df_list).reset_index(drop=True)

    keys_company = ["InvestAdvisorCode", "InvestAdvisorNameAbbr", "FundType"]
    keys_maincode = ["InvestAdvisorCode", "InvestAdvisorNameAbbr", "FundType", "MainCode"]

    df_2_company = df_1.groupby(keys_company).agg(MinDate=("Fund_StartDate", "min"),
                                                  MaxDate=("Fund_EndDate", "max")).reset_index()
    df_2 = df_1.groupby(keys_maincode).agg(FundMinDate=("Fund_StartDate_Qrt", "min"),
                                           FundMaxDate=("Fund_EndDate_Qrt", "max")).reset_index()

    df = pd.merge(df_1, df_2, left_on=keys_maincode, right_on=keys_maincode)
    df = pd.merge(df, df_2_company, left_on=keys_company, right_on=keys_company)

    df = df[['InnerCode', 'SecuCode', 'MainCode', 'InvestAdvisorCode', 'InvestAdvisorNameAbbr', 'ReportDate',
             'TotalProfit', 'FundType', 'FundMinDate', 'FundMaxDate', 'MinDate', 'MaxDate']].drop_duplicates()

    #导出按主代码合并后的各季度利润
    # df = df[df["ReportDate"]<='2024-09-30'].groupby(["MainCode", "ReportDate", "InvestAdvisorNameAbbr"]).agg(TotalProfit=("TotalProfit", "sum")).reset_index()
    # df = df.pivot(index="MainCode", columns="ReportDate", values="TotalProfit")
    # df = df[sorted(df.columns, reverse=True)].reset_index()
    # df.to_csv('C:\\Users\\53182\\Desktop\\中银基金.csv', index=False)
    # exit(0)

    df_list = list()
    end_date = datetime.datetime.strptime(report_date, '%Y-%m-%d')

    for i in range(10):
        df_list.append(calc_profit(df, f"R{i + 1}Y", end_date))
    # df_list = calc_profit(df, f"R{7}Y", end_date)
    result_keys = ["InvestAdvisorCode", "InvestAdvisorNameAbbr", "FundType", "EndDate", "Period", "TotalProfit", "Rank"]

    df = None
    for tmp_df in df_list:
        if df is None:
            df = tmp_df
        else:
            df = pd.merge(df, tmp_df, left_on=result_keys, right_on=result_keys, how="outer")

    return df


def shzq_comrank_fundprofit():
    logger.info(f'SHZQ_ComRank_FundProfit ------------------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'SHZQ_ComRank_FundProfit flag: {flag} run_day: {run_day} report_date: {report_date}')

    if flag:
        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())

    # df = read_data('2024-12-31')
    # write_db(df)


if __name__ == '__main__':
    shzq_comrank_fundprofit()
