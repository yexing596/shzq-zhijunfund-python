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


# 20230525 基金榜单-基金公司评价榜-基金利润
# 更新频率： 每季度更新一次，每季度结束后的第17个工作日更新上一季度的数据；
# 范围：不限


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
    logger.info(f'SHZQ_CLS_BD_CompanyProfit date_target: {date_target}')

    if run_day_str == date_target:
        flag = True

    return flag, run_day_str, report_date


def write_db(df):
    table_name = 'SHZQ_CLS_BD_CompanyProfit'
    n = len(df)
    logger.info(f'SHZQ_CLS_BD_CompanyProfit df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'SHZQ_CLS_BD_CompanyProfit old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'SHZQ_CLS_BD_CompanyProfit new_data write done')
    else:
        logger.info(f'SHZQ_CLS_BD_CompanyProfit no new_data')


def generate_fund_types(func_type_code):
    yield "全市场（含货）"
    code_int = int(func_type_code)
    if code_int not in [131010, 124010]:
        yield "全市场（非货）"
    if code_int in [131010, 121020, 121030, 111030, 122010, 122020, 163010, 143010, 121040, 121050, 121060, 124010]:
        yield "固定收益类（含货）"
    if code_int in [121020, 121030, 111030, 122010, 122020, 163010, 143010, 121040, 121050, 121060]:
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
    # print(f"基金利润及排名计算 周期: {suffix}, 范围: {start} ~ {end}")
    df = df[(df["MinDate"] < start) & (df["MaxDate"] >= end) & (df["ReportDate"] >= start) & (df["ReportDate"] <= end)].copy()
    df["EndDate"] = end_date
    keys = ["InvestAdvisorCode", "InvestAdvisorName", "FundType", "EndDate"]
    df = df.groupby(keys).agg(TotalProfit=("TotalProfit", "sum")).reset_index()
    renames = {"TotalProfit": f"TotalProfit{suffix}"}
    if suffix != "YTD":
        rank_keys = ["FundType"]
        df_1 = df.groupby(rank_keys).agg(Total=("TotalProfit", "count"))
        df['Rank'] = df.groupby(rank_keys)['TotalProfit'].rank(method='min', ascending=False)
        df = pd.merge(df, df_1, left_on=rank_keys, right_on=rank_keys)
        df['Rank'] = df['Rank'].astype(int).astype(str) + '/' + df['Total'].astype(str)
        renames["Rank"] = f"Rank{suffix}"
        df = df.drop("Total", axis=1)
    df = df.rename(columns=renames)
    return df

class Tree:
  def __init__(self):
    self.map: Dict[str, Dict[str, List[str]]] = dict()
    self.root: Dict[str, str] = dict()

  def add_item(self, node_id, parent_id):
    for x in [node_id, parent_id]:
      if x not in self.map:
        self.map[x] = {"parent": [], "children": []}
    children = self.map[parent_id]["children"]
    if node_id not in children:
      children.append(node_id)
    parent = self.map[node_id]["parent"]
    if parent_id not in parent:
      parent.append(parent_id)

  def solve(self):
    for node_id in self.map:
      if node_id in self.root:
        continue
      # 分组计算
      group: Set[str] = set()
      stack: List[str] = [node_id]
      while len(stack) > 0:
        curr_id = stack.pop()
        group.add(curr_id)
        parent, children = self.map[curr_id]["parent"], self.map[curr_id]["children"]
        for next_ids in [parent, children]:
          for next_id in next_ids:
            if next_id not in group:
              stack.append(next_id)
      root_id = str(min([int(x) for x in group]))
      # print(f"{root_id}: {group}")
      for item_id in group:
        self.root[item_id] = root_id

  def get_root_id(self, node_id):
    return self.root.get(node_id, node_id)


def read_tree() -> Tree:
  engine = DbUtil.get_engine('jywinnet')
  df_2 = pd.read_sql("""select InnerCode,LastInnerCode from zhijunfund.fund_change_new
  """, engine)
  # 计算树形结构
  tree = Tree()
  for index, row in df_2.iterrows():
    node_id = row["InnerCode"]
    parent_id = row["LastInnerCode"]
    tree.add_item(node_id, parent_id)
  tree.solve()
  return tree


def read_data(report_date):
    engine = DbUtil.get_engine('jywinnet')
    df_1 = pd.read_sql(f"""
    SELECT
        z.InnerCode,
        z.SecuCode,
        z.MainCode,
        greatest(z.EstablishmentDate,
            z.Fund_StartDate) AS EstablishmentDate,
        MAKEDATE(
            YEAR (
                GREATEST(
                    z.EstablishmentDate,
                    z.Fund_StartDate
                )
            ),
            1
        ) + INTERVAL QUARTER (
            GREATEST(
                z.EstablishmentDate,
                z.Fund_StartDate
            )
        ) + 1 QUARTER - INTERVAL 1 DAY AS Fund_StartDate_NextQrt,
        MAKEDATE(YEAR(z.Fund_EndDate), 1) + INTERVAL QUARTER (z.Fund_EndDate) - 1 QUARTER - INTERVAL 1 DAY AS Fund_EndDate_LastQrt,
        z.InvestAdvisorCode,
        z.InvestAdvisorName,
        z.FundTypeCode,
        z.FundTypeName,
        z.ReportDate,
        z.TotalProfit
    FROM
        (
            SELECT
                a.InnerCode,
                a.SecuCode,
                a1.MainCode,
            case when a.SecuCode <> a1.MainCode then (select t1.EstablishmentDate from jydb.MF_FundArchives t1
            where t1.MainCode = a1.MainCode and t1.MainCode = t1.SecuCode LIMIT 1) else a1.EstablishmentDate end as EstablishmentDate,
            case when a.SecuCode <> a1.MainCode then (select t2.StartDate from MFE_FundTypeChangeII t2
            join jydb.MF_FundArchives t3 on t2.InnerCode = t3.InnerCode
            where t3.MainCode = a1.MainCode and t3.MainCode = t3.SecuCode LIMIT 1) else b.StartDate end as Fund_StartDate,
                CASE
            WHEN b.EndDate IS NULL THEN
                STR_TO_DATE('2100-01-01', '%%Y-%%m-%%d')
            ELSE
                b.EndDate
            END AS Fund_EndDate,
            a.company_code AS InvestAdvisorCode,
            a.company AS InvestAdvisorName,
            b.FundType AS FundTypeCode,
            d.FundTypeName,
            c.EndDate AS ReportDate,
            c.TotalProfit
        FROM
            zhijunfund.fund_information a
        JOIN jydb.MF_FundArchives a1 ON a.InnerCode = a1.InnerCode
        JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode
        LEFT JOIN jywinnet.MFE_FundTypeII d ON b.FundType = d.FundTypeCode
        LEFT JOIN jydb.MF_MainFinancialIndexQ c ON a.InnerCode = c.InnerCode
        WHERE LEFT (b.FundType, 2) <> 18
              AND a1.EstablishmentDate <= '{report_date}'
        ) z
    WHERE (z.InnerCode NOT IN (
                SELECT
                    InnerCode
                FROM
                    zhijunfund.fund_change_new
            ))
        AND (z.InnerCode NOT IN (
            SELECT
                LastInnerCode
            FROM
                zhijunfund.fund_change_new
        ))
        AND (z.InnerCode NOT IN (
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
        )) AND (
        z.ReportDate BETWEEN (
            MAKEDATE(
                YEAR (
                    GREATEST(
                        z.EstablishmentDate,
                        z.Fund_StartDate
                    )
                ),
                1
            ) + INTERVAL QUARTER (
                GREATEST(
                    z.EstablishmentDate,
                    z.Fund_StartDate
                )
            ) + 1 QUARTER - INTERVAL 1 DAY
        )
    AND (
        MAKEDATE(YEAR(z.Fund_EndDate), 1) + INTERVAL QUARTER (z.Fund_EndDate) - 1 QUARTER - INTERVAL 1 DAY
    ) and z.SecuCode = z.MainCode
    ) or z.SecuCode <> z.MainCode
    ORDER BY
        z.InvestAdvisorCode,
        z.InnerCode
    """, engine)
    df_2 = pd.read_sql(f"""
    SELECT
        z.InnerCode,
        z.SecuCode,
        z.MainCode,
        greatest(
                z.EstablishmentDate,
                z.Fund_StartDate
            ) AS EstablishmentDate,
        MAKEDATE(
            YEAR (
                GREATEST(
                    z.EstablishmentDate,
                    z.Fund_StartDate
                )
            ),
            1
        ) + INTERVAL QUARTER (
            GREATEST(
                z.EstablishmentDate,
                z.Fund_StartDate
            )
        ) + 1 QUARTER - INTERVAL 1 DAY AS Fund_StartDate_NextQrt,
        MAKEDATE(YEAR(z.Fund_EndDate), 1) + INTERVAL QUARTER (z.Fund_EndDate) - 1 QUARTER - INTERVAL 1 DAY AS Fund_EndDate_LastQrt,
        z.InvestAdvisorCode,
        z.InvestAdvisorName,
        z.FundTypeCode,
        z.FundTypeName,
        z.ReportDate,
        z.TotalProfit
    FROM
        (
            SELECT
                a.InnerCode,
                a.SecuCode,
                a1.MainCode,
            case when a.SecuCode <> a1.MainCode then (select t1.EstablishmentDate from jydb.MF_FundArchives t1
            where t1.MainCode = a1.MainCode and t1.MainCode = t1.SecuCode LIMIT 1) else a1.EstablishmentDate end as EstablishmentDate,
            case when a.SecuCode <> a1.MainCode then (select t2.StartDate from MFE_FundTypeChangeII t2
            join jydb.MF_FundArchives t3 on t2.InnerCode = t3.InnerCode
            where t3.MainCode = a1.MainCode and t3.MainCode = t3.SecuCode LIMIT 1) else b.StartDate end as Fund_StartDate,
                CASE
            WHEN b.EndDate IS NULL THEN
                STR_TO_DATE('2100-01-01', '%%Y-%%m-%%d')
            ELSE
                b.EndDate
            END AS Fund_EndDate,
            a.company_code AS InvestAdvisorCode,
            a.company AS InvestAdvisorName,
            b.FundType AS FundTypeCode,
            d.FundTypeName,
            c.EndDate AS ReportDate,
            c.TotalProfit
        FROM
            zhijunfund.fund_information a
        JOIN jydb.MF_FundArchives a1 ON a.InnerCode = a1.InnerCode
        JOIN jywinnet.MFE_FundTypeChangeII b ON a.InnerCode = b.InnerCode
        LEFT JOIN jywinnet.MFE_FundTypeII d ON b.FundType = d.FundTypeCode
        LEFT JOIN jydb.MF_MainFinancialIndexQ c ON a.InnerCode = c.InnerCode
        WHERE LEFT (b.FundType, 2) <> 18
    AND a1.EstablishmentDate <= '{report_date}'
        ) z
    WHERE (z.InnerCode IN (
                SELECT
                    InnerCode
                FROM
                    zhijunfund.fund_change_new
            )
        OR z.InnerCode IN (
            SELECT
                LastInnerCode
            FROM
                zhijunfund.fund_change_new
        )
        OR z.InnerCode IN (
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
        )) AND
        z.ReportDate BETWEEN GREATEST(
            z.EstablishmentDate,
            z.Fund_StartDate
        )
    AND z.Fund_EndDate
    ORDER BY
        z.InvestAdvisorCode,
        z.InnerCode
    """, engine)
    df_1 = pd.concat([df_1, df_2], axis=0, ignore_index=True).drop_duplicates(subset=['InnerCode', 'ReportDate'])

    # 转换数据类型
    for column in [c for c in df_1.columns if "Date" in c]:
        df_1[column] = pd.to_datetime(df_1[column])
    df_1['TotalProfit'] = pd.to_numeric(df_1['TotalProfit'], errors='coerce')
    tree = read_tree()

    df_root = pd.DataFrame({"InnerCode": df_1["InnerCode"].unique()})
    df_root["RootInnerCode"] = df_root["InnerCode"].apply(lambda x: tree.get_root_id(x))

    df_fund_type = pd.DataFrame({"FundTypeCode": df_1["FundTypeCode"].unique()})
    df_fund_type["FundType"] = df_fund_type["FundTypeCode"].apply(lambda x: list(generate_fund_types(x)))
    df_fund_type = df_fund_type.explode('FundType')

    df_1 = pd.merge(df_1, df_root, left_on=["InnerCode"], right_on=["InnerCode"])
    df_1 = pd.merge(df_1, df_fund_type, left_on=["FundTypeCode"], right_on=["FundTypeCode"])

    keys_company = ["InvestAdvisorCode", "InvestAdvisorName", "FundType"]
    keys = ["InvestAdvisorCode", "InvestAdvisorName", "FundType", "RootInnerCode"]
    keys_maincode = ["InvestAdvisorCode", "InvestAdvisorName", "FundType", "MainCode"]
    df_1 = df_1[keys + ["MainCode", "EstablishmentDate", "ReportDate", "Fund_StartDate_NextQrt", "Fund_EndDate_LastQrt",
                        "TotalProfit"]]
    df_2_company = df_1.groupby(keys_company).agg(MinDate=("EstablishmentDate", "min"),
                                                  MaxDate=("Fund_EndDate_LastQrt", "max")).reset_index()
    df_2 = df_1.groupby(keys).agg(FundMinDate1=("Fund_StartDate_NextQrt", "min"),
                                  FundMaxDate1=("Fund_EndDate_LastQrt", "max")).reset_index()

    df_3 = pd.merge(df_1, df_2, left_on=keys, right_on=keys)
    df_3 = df_3.groupby(keys_maincode).agg(FundMinDate=("FundMinDate1", "min"),
                                           FundMaxDate=("FundMaxDate1", "max")).reset_index()
    df = pd.merge(df_1, df_3, left_on=keys_maincode, right_on=keys_maincode)
    df = pd.merge(df, df_2_company, left_on=keys_company, right_on=keys_company)

    columns_to_drop = ["Fund_StartDate_NextQrt", "Fund_EndDate_LastQrt"]
    df.drop(columns=columns_to_drop, inplace=True)

    df = df[(df["ReportDate"] >= df["FundMinDate"]) & (df["ReportDate"] <= df["FundMaxDate"])].copy()

    df_list = list()
    end_date = datetime.datetime.strptime(report_date, '%Y-%m-%d')
    df_list.append(calc_profit(df, "YTD", end_date))
    for i in range(3):
        df_list.append(calc_profit(df, f"YM{i + 1}", end_date))
    df_list.append(calc_profit(df, "R6M", end_date))
    for i in range(10):
        df_list.append(calc_profit(df, f"R{i + 1}Y", end_date))

    result_keys = ["InvestAdvisorCode", "InvestAdvisorName", "FundType", "EndDate"]
    df = None
    for tmp_df in df_list:
        if df is None:
            df = tmp_df
        else:
            df = pd.merge(df, tmp_df, left_on=result_keys, right_on=result_keys, how="outer")

    return df


def cls_bd_companyprofit():
    logger.info(f'cls_bd_companyprofit ------------------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'cls_bd_companyprofit flag: {flag} run_day: {run_day} report_date: {report_date}')

    if flag:
        try:
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_companyprofit()
