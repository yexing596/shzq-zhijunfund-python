# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""
from __future__ import division
from app.repository.fund_information import get_fund_company, get_fund_secucodes
from app.repository.fund_company_size import get_company_size_all_type_latest, get_company_size_all_type_by_date
from app.repository.MF_InvestAdvisorOutline import advisor_establishment_date
from app.repository.MFE_PubFundRatingRank import top_fund_by_company, top_fund_by_company_by_date
from app.repository.fund_number_by_company import get_company_fund_num, get_company_fund_num_by_date
from app.repository.fund_manager_number import get_fund_manager_number_by_date
import numpy as np
import pandas as pd
from app.utils import *


# def get_fund_manager_number_by_date(company_code, end_date):
#     try:
#         query = """
#         select count(distinct manager_code) number from manager_funds mf join
#         (select secucode from fund_information where company_code = %s and StartDate <= '%s'
#         and (expire_date >= '%s' or expire_date is null)) f
#         on mf.fund_code = f.secucode
#         where mf.post_name = 1
#         and mf.accession_date <= '%s' and (mf.dimission_date >= '%s' or mf.dimission_date is null)
#         """ % (company_code, end_date, end_date, end_date, end_date)
#         data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         return data
#     finally:
#         pass


def get_manager_number_by_quarter(company_code, end_date):
    try:
        query = """
        select first_class_type, manager_number, rank_num, all_num
        from fund_manager_number
        where EndDate = (select max(EndDate) from fund_manager_number
        where InvestAdvisorCode = %s and EndDate <= '%s')
        and InvestAdvisorCode = %s
        and first_class_type = '全部类型'
        """ % (company_code, end_date, company_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def fund_remark_4(request_id, type, fund_innercode, end_date):
    try:
        end_date = pd.to_datetime(end_date)
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        # inner_code = fund_innercode
        data = get_fund_company(fund_innercode)
        company_code = int(data['company_code'][0])
        tmp = advisor_establishment_date()
        company_name = tmp.loc[tmp['InvestAdvisorCode'] == company_code, 'InvestAdvisorName'].iloc[0]
        company_date = tmp.loc[tmp['InvestAdvisorCode'] == company_code, 'EstablishmentDate'].iloc[0]

        tmp = get_company_size_all_type_by_date(company_code, end_date)
        company_size = tmp.loc[tmp['label'] == '非货币理财', 'NV'].iloc[0]
        company_size = int(company_size) if company_size >= 100 else round(company_size, 2)
        size_percentile = tmp.loc[tmp['label'] == '非货币理财', 'rank_num'].iloc[0] \
                          / tmp.loc[tmp['label'] == '非货币理财', 'all_num'].iloc[0]
        adj = '较大' if size_percentile <= 0.3 and company_size < 10000 \
            else '巨大' if company_size >= 10000 \
            else '中等' if size_percentile <= 0.7 else '较小'
        s_1 = "{name}成立于{date}年，当前非货基金管理规模为{size}亿元，规模<b>{adj}</b>。" \
            .format(name=company_name, date=str(company_date)[:4], size=company_size, adj=adj)

        total = get_company_fund_num_by_date(company_code, end_date)
        num = total['number'].iloc[0]
        # num = total.loc[total['label'] == '全部类型', 'fund_number'].values[0]
        tmp = tmp[~tmp['label'].isin(['全部类型', '非货币理财'])]
        type_largest = tmp.loc[tmp['NV'].idxmax()]['label']
        s_2 = "旗下管理基金一共{num}只，以<b>{type}</b>为主。" \
            .format(num=num, type=type_largest)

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
            s_3_sub = ""
        else:
            s_3_sub = f"在上海证券基金评级中获得4星及以上的有{top_count}只，"
            s_3_sub += "数量<b>较多</b>。" if top_percentile <= 0.3 else "数量<b>中等</b>。" if top_percentile <= 0.7 \
                else "数量<b>较少</b>。"
        s_3 = "{sub}".format(sub=s_3_sub)

        # tmp = top_managers_by_company()
        total = get_fund_manager_number_by_date(company_code, end_date)
        num = total['manager_number'].iloc[0]
        # ranking = get_manager_number_by_quarter(company_code, end_date)
        num_percentile = total['rank_num'].iloc[0] / total['all_num'].iloc[0]
        adj = '<b>庞大</b>' if num_percentile <= 0.3 else '<b>中等</b>' if num_percentile <= 0.7 else '<b>较小</b>'
        s_4 = "旗下基金经理共{total}名，团队{adj}。".format(total=num, adj=adj)

        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + s_3 + '</p>' + '<p>' + s_4 + '</p>']
    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    fund_innercode = 2516
    end_date = '2025-11-17'
    ss = fund_remark_4(request_id, type, fund_innercode, end_date)
    print(ss)