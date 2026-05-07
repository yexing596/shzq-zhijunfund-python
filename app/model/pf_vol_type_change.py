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


# 年化波动率
def calculate_annualized_volatility(asset_return, freq):
    if len(asset_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        elif freq == 'daily':
            multiplier = 252
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol


# 计算年化波动率并分类
def calc_volatility(df):
    freq = df["freq"].iloc[0]
    value = calculate_annualized_volatility(df["r"], freq)
    return pd.Series({"value": value})


def calc_type(df: pd.DataFrame):
    df = df.copy()

    def get_type_code_1(value):
        if value < 0.07:
            type_code = 1
        elif value < 0.14:
            type_code = 2
        elif value < 0.21:
            type_code = 3
        elif value < 0.28:
            type_code = 4
        else:
            type_code = 5
        return type_code

    def get_type_code_2(prev_type_code, value):
        if prev_type_code == 1:
            if value <= 0.08:
                return 1
            else:
                return get_type_code_1(value)
        elif prev_type_code == 2:
            if 0.06 <= value <= 0.15:
                return 2
            else:
                return get_type_code_1(value)
        elif prev_type_code == 3:
            if 0.13 <= value <= 0.22:
                return 3
            else:
                return get_type_code_1(value)
        elif prev_type_code == 4:
            if 0.2 <= value <= 0.29:
                return 4
            else:
                return get_type_code_1(value)
        elif prev_type_code == 5:
            if value >= 0.27:
                return 5
            else:
                return get_type_code_1(value)

    types_code_list = []
    freq_dict = {}
    for _, row in df.iterrows():
        value = row["value"]
        freq = row["freq"]
        freq_dict[freq] = 1 + freq_dict.get(freq, 0)
        if freq_dict[freq] == 1:
            # 首个季度进行特殊处理
            type_code = get_type_code_1(value)
        else:
            type_code = get_type_code_2(types_code_list[-1], value)
        types_code_list.append(type_code)
    df['type_code'] = types_code_list
    return df


def create_quarter_dataframe(df: pd.DataFrame):
    quarters = []
    for _, row in df.iterrows():
        min_date = row['min_date']
        max_date = row['max_date']
        innercode = row['innercode']
        quarter_ends = pd.date_range(start=min_date, end=max_date, freq='Q')
        for end_date in quarter_ends:
            days = (end_date - min_date).days
            if days < 365:
                continue
            elif days < 365 * 3:  # 3年内取周数据
                start_date = min_date
                freq = "weekly"
            else:  # 大于3年取月数据
                start_date = end_date - pd.DateOffset(years=3)
                freq = "monthly"
            quarters.append({'innercode': innercode, 'start_date': start_date, 'end_date': end_date, 'days': days, 'freq': freq})

    return pd.DataFrame(quarters)


def pf_vol_type_change():
    logger.info(f'pf_vol_type_change ------------------------------------------------')

    engine = DbUtil.get_engine('priv_fund')
    df_weekly = pd.read_sql("""
    select innercode,date,weekly_return_log from pf_weekly_ret where source <> 1
    order by innercode,date
    """, engine)
    df_monthly = pd.read_sql("""
    select innercode,date,monthly_return_log from pf_monthly_ret where source <> 1
    order by innercode,date
    """, engine)
    df_weekly['date'] = pd.to_datetime(df_weekly['date'])
    df_monthly['date'] = pd.to_datetime(df_monthly['date'])

    df_weekly["r"] = df_weekly["weekly_return_log"]
    df_monthly["r"] = df_monthly["monthly_return_log"]

    df_weekly = df_weekly[df_weekly['r'].notna()]
    df_monthly = df_monthly[df_monthly['r'].notna()]

    df = df_weekly.groupby('innercode').agg(min_date=("date", "min"), max_date=("date", "max")).reset_index()
    df['days'] = (df['max_date'] - df['min_date']).dt.days
    df = df[df["days"] >= 365]
    # print(f"1.\n{df}")
    innercodes = df["innercode"].tolist()
    # # 1. 获取需要计算的innercode
    # df_weekly = df_weekly[df_weekly["innercode"].isin(innercodes)]
    # df_monthly = df_monthly[df_monthly["innercode"].isin(innercodes)]
    # print(f"2.\n{df}")
    df = create_quarter_dataframe(df)
    # print(f"3.\n{df}")

    filters = []
    filter_dict = {"weekly": df_weekly, "monthly": df_monthly}
    for k, v in filter_dict.items():
        t1 = df[df['freq'] == k]
        t2 = pd.merge(t1, v[["innercode", "date", "r"]], on='innercode')
        t3 = t2[(t2['date'] >= t2['start_date']) & (t2['date'] <= t2['end_date'])]
        filters.append(t3)

    # 合并结果
    final_result = pd.concat(filters, ignore_index=True)
    # print(f"4.\n{final_result}")
    # final_result.to_csv("t_1.csv", index=False)
    df1 = final_result.groupby(by=["innercode", "start_date", "end_date", "freq"]).apply(calc_volatility).reset_index()
    df1 = df1[df1['value'].notna()]
    # print(f"5.\n{df1}")
    # df1.to_csv("t_2.csv", index=False)

    df_list = []
    for innercode in innercodes:
        tmp_df = df1[df1["innercode"] == innercode].sort_values(by=["end_date"])
        df_list.append(calc_type(tmp_df))
    df1 = pd.concat(df_list, ignore_index=True).sort_values(by=["innercode", "end_date"])
    # print(f"6.\n{df1}")
    # df1.to_csv("t_3.csv", index=False)
    df2 = df1.copy()
    df2['prev'] = df2.groupby('innercode')['type_code'].shift(1)
    df2['next'] = df2.groupby('innercode')['type_code'].shift(-1)
    # df2.to_csv("t_4.csv", index=False)
    df2 = df2[df2['type_code'] != df2['prev']].copy().reset_index(drop=True)
    # startdate变为enddate+20天，enddate变为下一条记录的startdate
    df2['new_start_date'] = df2['end_date'] + + pd.Timedelta(days=20)
    df2['new_end_date'] = df2.groupby('innercode')['new_start_date'].shift(-1)
    df2['if_effected'] = 0
    # "innercode","type_code","start_date","end_date","if_effected"
    df2 = df2[["innercode", "type_code", "new_start_date", "new_end_date", "if_effected"]]
    df = df2.rename(columns={'new_start_date': 'start_date', 'new_end_date': 'end_date'})
    df.loc[df['end_date'].isna(), 'if_effected'] = 1
    # df.to_csv("result.csv", index=False)
    # print(f"final.\n{df}")

    # 插入新数据
    DbHandleUtil.save('pf_vol_type_change', df, 'priv_fund', has_jsid=False,
                      ext_sql="""delete from pf_vol_type_change""")
    return {'if_success': 'success'}


if __name__ == '__main__':
    pf_vol_type_change()
