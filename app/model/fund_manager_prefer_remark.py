# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金经理总结-基金经理偏好
@author: Administrator
"""
from datetime import datetime

from app.model import industry_distribution_change, max_stocks_changes, \
    bond_distribution_changes, max_bonds_changes
import pandas as pd
from app.model import fund_bond_style
from app.repository.manager_summary import *
from app.repository.fund_manager_information import get_manager_info
from app.repository import MF_FundManagerNew
from app.repository import fund_manager_type_topsis
import pandas.tseries.offsets as offsets
from app.repository import fund_manager_radar_chart
from multiprocessing import cpu_count
from concurrent.futures import ThreadPoolExecutor
import re
from dateutil.relativedelta import relativedelta
import numpy as np
from app.common.log import logger
from app.utils import *
from app.model.manager_platform_port import get_funds_under_management_by_date


def get_manager_max_port_date(personal_code, end_date):
    try:
        query = """
        select max(report_date) report_date
        from manager_assetallocation
        where manager_code = %s 
        and report_date <= '%s'
        """ % (personal_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[~data['report_date'].isnull()]
        if not data.empty:
            max_date = data['report_date'].iloc[0]
        else:
            return np.nan, np.nan
        start_date = max_date + relativedelta(years=-4)
        dates = pd.date_range(pd.to_datetime(start_date),
                              pd.to_datetime(max_date) + pd.offsets.QuarterBegin(1), freq='Q')
        dates = dates[-12:]
        min_date = min(dates)
        return min_date, max_date
    finally:
        pass


def get_manager_preferred_assettype(personal_code, start_date, end_date):
    try:
        query = """
        select report_date, asset_type, ratio_nv
        from manager_assetallocation
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (personal_code, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        date_count = len(data['report_date'].unique())
        ratio = data.groupby('asset_type')['ratio_nv'].sum()/date_count
        ratio = ratio.reset_index()
        # preferred_assettype = ratio[ratio['ratio_nv'] == ratio['ratio_nv'].max()]['asset_type'].iloc[0]
        return ratio
    finally:
        pass


def get_manager_preferred_bondtype(personal_code, start_date, end_date):
    try:
        query = """
        select report_date, bond_type, ratio_nv
        from manager_bondtype
        where manager_code = %s 
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (personal_code, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        date_count = len(data['report_date'].unique())
        ratio = data.groupby('bond_type')['ratio_nv'].sum()/date_count
        ratio = ratio.reset_index()
        ratio = ratio.sort_values(by='ratio_nv', ascending=False)
        preferred_bondtype = ratio['bond_type'].tolist()[0:3]
        return preferred_bondtype
    finally:
        pass


def get_manager_report_count(personal_code):
    try:
        query = """
        select count(distinct report_date) num from manager_summary where manager_code = %s
        """ % (personal_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        num = data['num'].iloc[0]
        return num
    finally:
        pass



def get_manager_max_dimission_date(manager_code):
    try:
        query = """
        select max(mf.dimission_date) dimission_date
        from manager_funds mf
        where mf.post_name = 1
        and mf.manager_code = %s
        """ % (manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['dimission_date'].iloc[0]
        return data
    finally:
        pass


def get_manager_max_stock_style(manager_code):
    try:
        query = """
        select style from manager_style_squared_up 
        where manager_code = %s and 
        end_date = (select max(end_date) from manager_style_squared_up where manager_code = %s)
        order by ratio desc limit 1
        """ % (manager_code, manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data['style'].iloc[0]
        return data
    finally:
        pass


def get_manager_preference_threading(personal_code, end_date):
    end_date = pd.to_datetime(end_date)
    manager_summary = get_manager_summary(personal_code, end_date)
    manager_info = get_manager_info(personal_code)
    manager_name = manager_info['ChineseName'].iloc[0]
    if manager_summary.empty:
        return ["该基金经理持仓偏好数据暂时无法获得。"]
    asset_type = manager_summary['asset_type'].iloc[0]
    # style = manager_summary['asset_style'].iloc[0]
    style = get_manager_max_stock_style(personal_code)
    # start, end = get_manager_max_port_date(personal_code, end_date)
    # t_now = datetime.today()
    # start = (pd.to_datetime(t_now) - pd.offsets.QuarterEnd(8)).strftime("%Y-%m-%d")
    # end = (pd.to_datetime(t_now) - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
    # ratio = get_manager_preferred_assettype(personal_code, start, end)
    num = get_manager_report_count(personal_code)

    # bond_ratio = ratio[ratio['asset_type'] == '债券']
    # if not bond_ratio.empty:
    #     bond_ratio = bond_ratio['ratio_nv'].iloc[0]
    # else:
    #     bond_ratio = 0
    # stock_ratio = ratio[ratio['asset_type'] == '股票']
    # if not stock_ratio.empty:
    #     stock_ratio = stock_ratio['ratio_nv'].iloc[0]
    # else:
    #     stock_ratio = 0
    funds_under_managements = get_funds_under_management_by_date(personal_code, end_date)
    if not funds_under_managements.empty:
        funds_under_management = funds_under_managements[((funds_under_managements['dimission_date'].isnull()) |
                                                          (funds_under_managements[
                                                               'dimission_date'] >= end_date)) &
                                                         (funds_under_managements['StartDate'] <= end_date) &
                                                         ((funds_under_managements['expire_date'] > end_date) |
                                                          (funds_under_managements['expire_date'].isnull()))]
        maincodes = funds_under_management['maincode'].unique().tolist()
        fn_under_management = len(maincodes)
    else:
        fn_under_management = None
    if fn_under_management is None:
        manager_max_dimission_date = get_manager_max_dimission_date(personal_code)
        date_str = str(manager_max_dimission_date)[:10]
        parts = date_str.split('-')
        manager_max_dimission_date = f"{parts[0]}年{parts[1].lstrip('0')}月{parts[2].lstrip('0')}日"

    if_stock = False
    if_bond = False
    if asset_type == "股票":
        if_stock = True
        major = '股票'
        if fn_under_management is not None:
            if num >= 20:
                s_1 = f"{manager_name}，近5年投资<b>偏重{major}</b>。"
            else:
                s_1 = f"{manager_name}投资<b>偏重{major}</b>。"
        else:
            if num >= 20:
                s_1 = f"截至{manager_max_dimission_date}，{manager_name}，近5年投资<b>偏重{major}</b>。"
            else:
                s_1 = f"截至{manager_max_dimission_date}，{manager_name}投资<b>偏重{major}</b>。"
    elif asset_type == "债券":
        if_bond = True
        major = '债券'
        if fn_under_management is not None:
            if num >= 20:
                s_1 = f"{manager_name}，近5年投资<b>偏重{major}</b>。"
            else:
                s_1 = f"{manager_name}投资<b>偏重{major}</b>。"
        else:
            if num >= 20:
                s_1 = f"截至{manager_max_dimission_date}，{manager_name}，近5年投资<b>偏重{major}</b>。"
            else:
                s_1 = f"截至{manager_max_dimission_date}，{manager_name}投资<b>偏重{major}</b>。"
    else:
        s_1 = ["其投资偏重其他。"]
        return s_1

    def threading_port(tag):
        if tag == 'r_2' and (if_stock or if_bond):
            s_2 = ""
            if if_stock:
                stability = manager_summary['industry_stability'].iloc[0]
                a_type = '股票行业分布'
            elif if_bond:
                stability = manager_summary['bond_stability'].iloc[0]
                a_type = '债券券种分布'
            if pd.notnull(stability):
                s_2 += f"{a_type}<b>{stability}</b>，"
            if if_stock:
                a_type = '行业'
                concentration = manager_summary['industry_concentration'].iloc[0]
                preference = manager_summary['industry_preference'].iloc[0]
            elif if_bond:
                a_type = '券种'
                concentration = manager_summary['bond_concentration'].iloc[0]
                preference = manager_summary['bond_preference'].iloc[0]
            if concentration == '分散':
                # note that for HHI to be less than 0.25, there must be more than 3 types
                # if fn_under_management is not None:
                #     s_2 += f"{a_type}偏好<b>{concentration}</b>，最新季度持仓前三大为<b>{preference}</b>。"
                # else:
                #     s_2 += f"{a_type}偏好<b>{concentration}</b>，最后一个季度持仓前三大为<b>{preference}</b>。"
                s_2 += f"{a_type}偏好<b>{concentration}</b>，前三大为<b>{preference}</b>。"
            elif concentration in ['较为集中', '高度集中']:
                # if fn_under_management is not None:
                #     s_2 += f"{a_type}偏好<b>{concentration}</b>，最新季度持仓主要为<b>{preference}</b>。"
                # else:
                #     s_2 += f"{a_type}偏好<b>{concentration}</b>，最后一个季度持仓主要为<b>{preference}</b>。"
                s_2 += f"{a_type}偏好<b>{concentration}</b>，主要为<b>{preference}</b>。"
            return s_2

        elif tag == 'r_3' and (if_stock or if_bond):
            # Already ordered desc by latest weight from SQL
            s_3 = ""
            if if_stock:
                holdingtime = manager_summary['stock_holdingtime'].iloc[0]
            elif if_bond:
                holdingtime = manager_summary['bond_holdingtime'].iloc[0]
            if pd.notnull(holdingtime):
                s_3 = f"重仓股票<b>持有时间{holdingtime}</b>。" if if_stock else f"重仓债券<b>持有时间{holdingtime}</b>。"
            if pd.notnull(style):
                if fn_under_management is not None:
                    s_3 += f"最新一期整体风格为<b>{style}</b>。"
                else:
                    s_3 += f"最后一期整体风格为<b>{style}</b>。"
            return s_3

        elif tag == 'r_4' and (if_stock or if_bond):
            s_4 = ""
            if if_stock:
                preference = manager_summary['bond_preference'].iloc[0]
                if pd.notnull(preference):
                    s_4 = f"债券投资中偏好的券种为{preference}。"
            elif if_bond:
                preference = manager_summary['industry_preference'].iloc[0]
                if pd.notnull(preference):
                    s_4 = f"股票投资中偏好的行业为{preference}。"
            return s_4

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
        res = list(executor.map(threading_port, ['r_2', 'r_3', 'r_4']))

    s_2 = res[0]
    s_3 = res[1]
    s_4 = res[2]
    if len(s_1 + s_2 + s_3 + s_4) != 0:
        return ['<p>' + s_1 + s_2 + s_3 + '</p><p>' + s_4 + '</p>']
    else:
        # return ["该基金经理数据暂时无法获得。"]
        return [""]


def manager_preference(personal_code, end_date):
    try:
        return get_manager_preference_threading(personal_code, end_date)
    except:
        # return ["该基金经理数据暂时无法获得。"]
        return [""]


# this is an interface for 'pian ai hang ye' on the right of manager radar chart
def get_preferred_industries(personal_code, manager_type, end_date):
    end_date = pd.to_datetime(end_date)
    start, end = get_manager_max_port_date(personal_code, end_date)
    manager_type = int(manager_type)
    try:
        if manager_type == 101:
            tmp = industry_distribution_change(personal_code, start, end, 'sw')
        elif manager_type in [102, 103]:
            tmp = bond_distribution_changes(personal_code, start, end, 'kind')
        else:
            return []
        # ReportDate is already ordered asc from SQL
        tmp = tmp.set_index('ReportDate').mean().sort_values(ascending=False)
        # HHI as a proxy for concentration
        concentration = '集中' if ((tmp/tmp.sum())**2).sum() >= 0.25 else '分散'
        # set cutting point
        if concentration == '分散':
            cutting = 3
        else:
            # set cutting point
            if tmp.shape[0] >= 3:
                cutting = 1 if tmp[0] > tmp[1] * 2 else 2 if tmp[1] > tmp[2] * 2 else 3
            elif tmp.shape[0] == 2:
                cutting = 1 if tmp[0] > tmp[1] * 2 else 2
            else:
                cutting = 1
        preference = [i for i in tmp[:cutting].index]
    except:
        return []

    return preference


if __name__ == '__main__':
    #personal_code = 101001704
    end_date = '2026-03-25'
    manager_type = 101
    personal_code = 101004491
    # mic = manager_preference(personal_code, end_date)
    # manager_type=1
    # mic = get_manager_preference_threading(personal_code, end_date)
    mic = manager_preference(personal_code, end_date)
    logger.info(mic)
    # start = time.time()