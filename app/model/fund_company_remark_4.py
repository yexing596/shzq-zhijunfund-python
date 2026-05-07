# -*- coding: utf-8 -*-
"""
Created on 2024-01-03
基金公司总体评价-团队情况
@author: ZY
"""
from __future__ import division
from app.repository.fund_manager_number import get_fund_manager_number_by_date
from app.repository.SHZQ_FundManagerCompositeIndex import top_managers_by_company_and_date
import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger


def get_company_abbr(company_code):
    try:
        query = """
        select InvestAdvisorAbbrName as company_abbr, EstablishmentDate as start_date
        from MF_InvestAdvisorOutline
        where InvestAdvisorCode = %s and EstablishmentDate is not null
        """ % (company_code)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_qualified_company():
    try:
        query = """
        select CompanyCode as InvestAdvisorCode from jydb.LC_InstiQualCoRe where QualCode = 4006
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def fund_company_remark_4(request_id, type, company_code, end_date):
    try:
        total = get_fund_manager_number_by_date(company_code, end_date)
        num = total['manager_number'][0]
        tmp = get_company_abbr(company_code)
        company_abbr = tmp['company_abbr'].iloc[0]
        if not total[(total['rank_num'].notna()) & (total['rank_num'].notna())].empty:
            num_percentile = total['rank_num'][0] / total['all_num'][0]
            adj = '规模<b>庞大</b>' if num_percentile <= 0.3 else '规模<b>中等</b>' if num_percentile <= 0.7 else '规模<b>较小</b>'
            s_1 = "{name}旗下在任的基金经理共{total}名，{adj}。".format(name=company_abbr, total=num, adj=adj)
        else:
            s_1 = "{name}旗下在任的基金经理共{total}名。".format(name=company_abbr, total=num)

        tmp = top_managers_by_company_and_date(end_date)
        if company_code in tmp['InvestAdvisorCode'].tolist():
            top_count = tmp.loc[tmp['InvestAdvisorCode'] == company_code, 'count'].iloc[0]
            top_percentile = (np.where(tmp['InvestAdvisorCode'] == company_code)[0][0] + 1) / tmp.shape[0]
        else:
            top_count = 0

        df_list = get_qualified_company()
        if top_count == 0 and company_code in df_list['InvestAdvisorCode'].tolist():
            s_2 = "旗下暂无基金经理在上海证券基金经理评级中获得4星或5星。"
        elif top_count > 0 and company_code in df_list['InvestAdvisorCode'].tolist():
            s_2 = f"在上海证券基金经理评级中获得4星及以上的有{top_count}人，"
            s_2 += "数量<b>较多</b>。" if top_percentile <= 0.3 else "数量<b>中等</b>。" if top_percentile <= 0.7 \
                else "数量<b>较少</b>。"
        else:
            s_2 = ""

        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>']

    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    company_code = 41511
    end_date = '2024-01-04'
    ss = fund_company_remark_4(request_id, type, company_code, end_date)
    print(ss)
