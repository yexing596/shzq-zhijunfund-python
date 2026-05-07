# -*- coding: utf-8 -*-
"""
Created on Mon Nov  9 16:02:01 2020

@author: shau
"""
from __future__ import division
from app.repository.fund_manager_information import get_manager_info
from app.repository.fund_company_size import get_company_size_all_type_latest, get_company_size_all_type_by_date
from app.repository.MF_InvestAdvisorOutline import advisor_establishment_date
from app.repository.SHZQ_FundManagerCompositeIndex import top_managers_by_company, top_managers_by_company_and_date
from app.repository.fund_manager_number import get_fund_manager_number, get_fund_manager_number_by_date
from app.repository.fund_company_information import get_company_information
from app.repository.fund_number_by_company import get_company_fund_num_by_date
from app.repository.MFE_PubFundRatingRank import top_fund_by_company_by_date
import numpy as np
import pandas as pd
import datetime as dt
from app.utils import *
from app.common.log import logger


def get_manager_experience_by_date(personal_code, end_date):
    try:
        query = """
        select company_code, begin_date, end_date
        from manager_experience
        where manager_code = %s 
        and begin_date <= '%s'
        """ % (personal_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['end_date'] = data['end_date'].fillna(pd.to_datetime(dt.date.today()))
        datas = data[data['end_date'] >= end_date]
        if not datas.empty:
            company_code = datas['company_code'].iloc[0]
        else:
            company_code = data[data['end_date'] == data['end_date'].max()]['company_code'].iloc[0]
        return company_code
    finally:
        pass


def get_manager_company(personal_code, end_date):
    company_code = get_manager_experience_by_date(personal_code, end_date)
    if pd.isnull(company_code):
        return ["该经理此时暂未就职任何基金公司。"]
    # tmp = advisor_establishment_date()
    tmp = get_company_information(company_code)
    company_name = tmp['company'].iloc[0]
    company_date = tmp['start_date'].iloc[0]
    s_1 = "{name}成立于{date}年。".format(name=company_name, date=str(company_date)[:4])

    # tmp = get_company_size_all_type_latest(company_code)
    tmp = get_company_size_all_type_by_date(company_code, end_date)
    company_size = tmp.loc[tmp['label'] == '非货币理财', 'NV'].iloc[0]
    company_size = int(company_size) if company_size >= 100 else round(company_size, 2)
    size_percentile = tmp.loc[tmp['label'] == '非货币理财', 'rank_num'].iloc[0] \
        / tmp.loc[tmp['label'] == '非货币理财', 'all_num'].iloc[0]
    adj = '较大' if size_percentile <= 0.3 and company_size < 10000 \
        else '巨大' if company_size >= 10000 \
        else '中等' if size_percentile <= 0.7 else '较小'

    tmp = tmp[~tmp['label'].isin(['全部类型', '非货币理财'])]
    type_largest = tmp.loc[tmp['NV'].idxmax()]['label']
    type_ratio = int(tmp.loc[tmp['NV'].idxmax()]['NV'] / company_size * 100)

    num = get_company_fund_num_by_date(company_code, end_date)
    num = num['number'].iloc[0]

    s_2 = "当前非货基金管理规模为{size}亿元，规模<b>{adj}</b>。".format(size=company_size, adj=adj)

    data_5y, data_3y = top_fund_by_company_by_date()
    filter_data_5y = data_5y[data_5y['company_code'] == company_code]
    filter_data_3y = data_3y[data_3y['company_code'] == company_code]

    if len(filter_data_5y) > 0 and filter_data_5y['stars_5y'].iloc[0] > 0:
        top_count = filter_data_5y['stars_5y'].iloc[0]
        top_percentile = (np.where(data_5y['company_code'] == company_code)[0][0] + 1) / data_5y.shape[0]
    elif (len(filter_data_5y) > 0 and filter_data_5y['stars_5y'].iloc[0] == 0) or \
            (len(filter_data_5y) == 0 and len(filter_data_3y) > 0 and filter_data_3y['stars_3y'].iloc[0] > 0):
        top_count = filter_data_3y['stars_3y'].iloc[0]
        top_percentile = (np.where(data_3y['company_code'] == company_code)[0][0] + 1) / data_3y.shape[0]
    else:
        top_count = 0

    if top_count == 0:
        s_2_sub = ""
    else:
        s_2_sub = f"旗下管理基金一共{num}只，以<b>{type_largest}</b>为主。在上海证券基金评级中获得4星及以上的有{top_count}只，"
        s_2_sub += "数量<b>较多</b>。" if top_percentile <= 0.3 else "数量<b>中等</b>。" if top_percentile <= 0.7 \
            else "数量<b>较少</b>。"
    # s_2 += "{sub}".format(sub=s_3_sub)

    # tmp = top_managers_by_company()
    tmp = top_managers_by_company_and_date(end_date)
    # total = get_fund_manager_number(company_code)
    total = get_fund_manager_number_by_date(company_code, end_date)
    num = total['manager_number'][0]
    num_percentile = total['rank_num'][0] / total['all_num'][0]
    adj = '<b>庞大</b>' if num_percentile <= 0.3 else '<b>中等</b>' if num_percentile <= 0.7 else '<b>较小</b>'
    if company_code in tmp['InvestAdvisorCode'].tolist():
        top_count = tmp.loc[tmp['InvestAdvisorCode'] == company_code, 'count'].iloc[0]
        # note: result from top_manager_by_company() is ordered desc by 'count'.
        top_percentile = (np.where(tmp['InvestAdvisorCode'] == company_code)[0][0] + 1) / tmp.shape[0]
    else:
        top_count = 0

    if top_count == 0:
        s_3_sub = "暂无经理在上海证券经理评级中获得4星或5星。"
    else:
        s_3_sub = f"在上海证券经理评级中获得4星及以上的有{top_count}人，"
        s_3_sub += "数量<b>较多</b>。" if top_percentile <= 0.3 else "数量<b>中等</b>。" if top_percentile <= 0.7\
            else "数量<b>较少</b>。"

    s_3 = "旗下基金经理共{total}名，团队{adj}。".format(total=num, adj=adj)

    return ['<p>' + s_1 + s_2 + '</p>' + '<p>' + s_2_sub + '</p>' + '<p>' + s_3 + '</p>']


def manager_company(personal_code, end_date):
    try:
        return get_manager_company(personal_code, end_date)
    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    # miccheck = fund_manager_risk(1, 1, 101004739, 5)
    personal_code = 101002064
    end_date = '2022-07-04'
    mic = get_manager_company(personal_code=101001757, end_date='2025-11-17')
    print(mic)

