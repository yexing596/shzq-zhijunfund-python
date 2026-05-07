# -*- coding: utf-8 -*-
"""
Created on Mon Nov  9 16:02:01 2020

@author: shau
"""
# from __future__ import division
import pandas as pd
import numpy as np
from app.repository.fund_manager_rating_topsis import get_topsis_summary_syl
from app.repository.fund_manager_type_topsis import get_latest_manager_type
from app.repository.fund_manager_information import get_manager_info
from app.repository.MF_FundManagerNew import read_active_periods
from app.repository.fund_information import get_fund_size, get_fund_innercodes
from app.repository.manager_funds import get_funds_under_management_by_date
from app.model.sync_manager_funds import get_manager_funds_performance
from app.repository.fund_hist_type import get_funds_type_by_date
from app.repository.fund_size import get_last_funds_size_by_date
from app.model.manager_platform_port import get_manager_information_by_date
from app.utils import *
from app.common.log import logger


def get_managed_fund_size(manager_list):
    """
    Return fund size and other info for each manager.
    Note: both currently and previously managed funds are considered.

    Parameters
    ----------
    manager_list : list of PersonalCode

    Returns
    -------
    dataframe
        index : reset
        ['InnerCode'] : int
        ['PersonalCode'] : int
        ['Name'] : str
        ['AccessionDate'] : datetime
        ['DimissionDate'] : datetime
            note: NaT is preserved
        ['Incumbent'] : int
        ['first_class_code'] : int
            zhijun code
        ['NV'] : float
        ['weight'] : float
            for each manager
    """

    result_manager = read_active_periods(manager_list=manager_list)
    # fund_list contains both currently and previously managed funds
    fund_list = result_manager['InnerCode'].unique().tolist()
    # always use the current date for the purpose at stake
    date = pd.to_datetime('today').strftime('%Y-%m-%d')
    """
    ### deprecated, use fund_information.get_fund_size() instead
    
    result_fundsize = read_fund_nv(fund_list, date)
    # fillna using immediately previous NV for each InnerCode
    result_fundsize = result_fundsize.groupby('InnerCode'). \
        apply(lambda x: x.sort_values(['EndDate'], ascending=True).fillna(method='ffill')). \
        reset_index(drop=True)
    # select only the latest records
    result_fundsize = result_fundsize.groupby('InnerCode'). \
        apply(lambda x: x[x.EndDate == x['EndDate'].max()][['InnerCode', 'NV']]). \
        reset_index(drop=True)
    """
    result_fundsize = get_fund_size(fund_list)
    # inner join two dfs on InnerCode
    result = pd.merge(result_manager, result_fundsize)
    # get weight of each fund for each manager
    result['weight'] = result['NV'] / result.groupby('PersonalCode')['NV'].transform('sum')

    return result


def format_size(size):
    """
    根据数值大小格式化显示
    """
    if size >= 100000000:  # 大于等于1亿
        return f"{size / 100000000:.2f}亿元"
    elif size >= 10000:    # 1万到1亿之间
        return f"{size / 10000:.2f}万元"
    else:                  # 小于1万
        return f"{size:.2f}元"


def get_manager_type(manager_code):
    try:
        query = f"""
        select DISTINCT b.ManagerTagName manager_type,a.StartDate from SHZQ_FundManagerTagChange a 
        join SHZQ_FundManagerTag b
        on a.ManagerTagCode = b.ManagerTagCode
        where a.PersonalCode = {manager_code} and a.IfEffected = 1 and left(a.ManagerTagCode,5) = 10103
        order by a.StartDate
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        data = data['manager_type'].unique().tolist()
        return data
    finally:
        pass


def get_manager_longest_type(manager_code, end_date):
    query = f"""
    select t.label from
    (select t.label,sum(mf.management_time) time
    from manager_funds mf
    join fund_information fi
    on mf.fund_code = fi.secucode
    left join (
    select a.InnerCode,b.FundTagName label from jywinnet.SHZQ_FundTagChange a 
    join jywinnet.MFE_FundTag b on a.FundTag = b.FundTagCode
    where left(a.FundTag,4) = 1018) t
    on fi.InnerCode = t.InnerCode
    where mf.manager_code = {manager_code}
    and mf.post_name = 1
    and mf.accession_date <= '{end_date}'
    and (mf.dimission_date >= '{end_date}' or mf.dimission_date is null)
    group by t.label) t
    order by t.time desc limit 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if len(data) > 0:
        data = data['label'].iloc[0]
    else:
        data = None
    return data


def fund_manager_profile(request_id, type, personal_id, end_date):
    try:
        # today = pd.to_datetime('today').strftime('%Y-%m-%d')
        """
        manager_rating = ""
        manager_stars, flag = get_topsis_summary_syl(personal_id)
        # if latest rating not available
        if flag == 0:
            manager_rating += ""
        else:
            if len(manager_stars) == 0:
                manager_rating += ""
            else:
                f = lambda x: "<span class='red'>" + str(x) + "星</span>" if x > 3 \
                            else "<span class='green'>" + str(x) + "星</span>" if x < 3 \
                            else "<b>" + str(x) + "星</b>"
                stars = f(manager_stars[0])
                if len(manager_stars) == 2:
                    if manager_stars[0] > manager_stars[1]:
                        manager_rating += "最新评级%s，较上一季度<span class='red'>升高%s星</span>。"\
                                       % (stars, manager_stars[0] - manager_stars[1])
                    elif manager_stars[0] < manager_stars[1]:
                        manager_rating += "最新评级%s，较上一季度<span class='green'>下降%s星</span>。"\
                                       % (stars, manager_stars[1] - manager_stars[0])
                    else:
                        manager_rating += "最新评级%s，较上一季度<b>持平</b>。"\
                                          % stars
                elif len(manager_stars) == 1:
                    manager_rating += "最新评级%s。" % stars

        if len(manager_rating) == 0:
            pass
        else:
            manager_rating = '<p>' + manager_rating + '</p>'
        """
        df = get_manager_information_by_date(request_id, type, personal_id, end_date)

        manager_types = get_manager_type(personal_id)
        manager_type = '、'.join(manager_types)

        if len(df) > 0:
            year_count = df['managementTime']
            fn_under_management = df['fundsUnderManagement']
            fn_total = df['fundsInTotal']
            manager_size = df['size']
            manager_size_unit = format_size(manager_size)
            represent_fund = df['representFund']
            size_type = df['majorType']
            time_type = get_manager_longest_type(personal_id, end_date)

        if fn_under_management > 0:
            if len(manager_types) > 1:
                manager_r_1 = "公募基金管理年限%s年，按初始代码统计目前在管数量%s只，在管规模%s，在管产品属性包括<b>%s</b>，" \
                              "其中管理时间最长的为<b>%s</b>，规模最大的为<b>%s</b>。" % (
                    year_count, fn_under_management, manager_size_unit, manager_type, time_type, size_type)
            else:
                manager_r_1 = "公募基金管理年限%s年，按初始代码统计目前在管数量%s只，在管规模%s，在管产品属性均为<b>%s</b>。" % (
                    year_count, fn_under_management, manager_size_unit, manager_type)
        else:
            manager_r_1 = "公募基金管理年限%s年，按初始代码统计历史管理数量%s只，当前无在管基金。" % (
                year_count, fn_total)
        # Create a new line for better display.
        if not pd.isnull(represent_fund):
            r_1_sub = "代表基金：<b>%s</b>。" % represent_fund
            manager_r_1 = "<p>" + manager_r_1 + "</p><p>" + r_1_sub + "</p>"
        else:
            pass

        # manager_r_2 = ""
        # if not pd.isnull(major_type):
        #     manager_r_2 += ("主要在管基金类型为<b>%s</b>。") % (major_type)
        # else:
        #     pass
        # manager_r_2 = "<p>"+manager_r_2+"</p>"
        # if df['fundsUnderManagement'] == 0:
        #     manager_r_1 = manager_r_1.replace('目前在管', '历史管理').replace('在管规模', '历史管理规模')
        return [manager_r_1]

    except:
        return ["该基金经理数据不足，暂无评价。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    personal_id = 101018826
    end_date = '2025-11-20'
    miccheck = fund_manager_profile(request_id, type, personal_id, end_date)
    print(miccheck)