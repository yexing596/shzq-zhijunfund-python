# -*- coding: utf-8 -*-
"""
Created on 2024-01-03
基金公司总体评价-管理规模
@author: ZY
"""
from __future__ import division
from app.model.fund_company_remark_4 import get_company_abbr
import numpy as np
import pandas as pd
from datetime import datetime
from app.utils import *


def get_company_size_and_rank_alltype(company_code, end_date):
    try:
        query = """
        SELECT
	    round(NV,2) as NV,
	    rank_num,
	    all_num
        FROM
	    fund_company_size
        WHERE
	    InvestAdvisorCode = %s
        AND first_class_type = '全部类型'
        AND EndDate = (SELECT max(EndDate) FROM fund_company_size WHERE EndDate <= '%s')
        """ % (company_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_company_size_and_rank_noncurrency(company_code, end_date):
    try:
        query = """
        SELECT
	    round(NV,2) as NV,
	    rank_num,
	    all_num
        FROM
	    fund_company_size
        WHERE
	    InvestAdvisorCode = %s
        AND first_class_type = '非货币理财'
        AND EndDate = (SELECT max(EndDate) FROM fund_company_size WHERE EndDate <= '%s')
        """ % (company_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def fund_company_remark_2(request_id, type, company_code, end_date):
    try:
        tmp = get_company_abbr(company_code)
        company_abbr = tmp['company_abbr'].iloc[0]
        end_date = datetime.strptime(end_date, "%Y-%m-%d")
        end_date = end_date.strftime("%Y%m%d")
        tmp = get_company_size_and_rank_alltype(company_code, end_date)
        nv = tmp['NV'].iloc[0]
        rank_num = tmp['rank_num'].iloc[0]
        all_num = tmp['all_num'].iloc[0]
        if rank_num is None:
            s_1 = "截至{date}，{name}公募基金规模{size}亿元。".format(date=end_date, name=company_abbr, size=nv)
        else:
            s_1 = "截至{date}，{name}公募基金规模{size}亿元，行业排名第{rank_num}/{all_num}。".format(date=end_date,
                                                                                    name=company_abbr,
                                                                                    size=nv,
                                                                                    rank_num=rank_num,
                                                                                    all_num=all_num)

        tmp = get_company_size_and_rank_noncurrency(company_code, end_date)
        nv = tmp['NV'].iloc[0]
        rank_num = tmp['rank_num'].iloc[0]
        all_num = tmp['all_num'].iloc[0]
        if rank_num is None:
            s_2 = "其中非货基金管理规模{size}亿元。".format(size=nv, rank_num=rank_num, all_num=all_num)
        else:
            s_2 = "其中非货基金管理规模{size}亿元，行业排名第{rank_num}/{all_num}。".format(size=nv, rank_num=rank_num, all_num=all_num)

        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>']

    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    company_code = 41511
    end_date = '2024-01-04'
    ss = fund_company_remark_2(request_id, type, company_code, end_date)
    print(ss)
