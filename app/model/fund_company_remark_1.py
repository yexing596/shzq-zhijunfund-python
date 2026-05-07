# -*- coding: utf-8 -*-
"""
Created on 2024-01-03
基金公司总体评价-基本情况
@author: ZY
"""
from __future__ import division
from app.model.fund_company_remark_4 import get_company_abbr
import pandas as pd
from app.utils import *


def get_company_rating_star(company_code, end_date):
    try:
        query = """
        SELECT
	    CompositeRank as company_stars,
	    CompositeRankFlag as company_flag
        FROM SHZQ_PubCompRating
        WHERE EndDate = (SELECT max(EndDate) FROM SHZQ_PubCompRating where EndDate <= '%s') and
        InvestAdvisorCode = %s and IfEffected = 1
        """ % (end_date, company_code)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_stockholder_ratio(company_code, end_date):
    try:
        query = """
        SELECT
        IFNULL(b.ChiName,a.SHName) AS name,
        round(a.EquityRatio * 100, 2) AS ratio
        FROM
        MF_AdvisorSH a
        left join LC_InstiArchive b on a.InstitutionCode = b.CompanyCode
        WHERE
        a.InvestAdvisorCode = %s
        AND a.BeginDate <= '%s'
        AND (
        a.EndDate IS NULL
        OR a.EndDate > '%s'
        )
        ORDER BY a.EquityRatio DESC
        """ % (company_code, end_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def fund_company_remark_1(request_id, type, company_code, end_date):
    try:
        tmp = get_company_abbr(company_code)
        company_abbr = tmp['company_abbr'].iloc[0]
        company_date = tmp['start_date'].iloc[0]
        stars = get_company_rating_star(company_code, end_date)
        if stars['company_stars'].notna().any():
            company_stars = stars['company_stars'].iloc[0]
            company_flag = stars['company_flag'].iloc[0]
            if company_stars == 5 and company_flag == 0:
                star = "<span class='red'>★★★★★</span>"
            elif company_stars == 4 and company_flag == 0:
                star = "<span class='red'>★★★★</span>"
            elif company_stars == 3 and company_flag == 0:
                star = "<span class='red'>★★★</span>"
            elif company_stars == 2 and company_flag == 0:
                star = "<span class='red'>★★</span>"
            elif company_stars == 1 and company_flag == 0:
                star = "<span class='red'>★</span>"
            elif company_stars == 5 and company_flag == 1:
                star = "<span class='red'>☆☆☆☆☆</span>"
            elif company_stars == 4 and company_flag == 1:
                star = "<span class='red'>☆☆☆☆</span>"
            elif company_stars == 3 and company_flag == 1:
                star = "<span class='red'>☆☆☆</span>"
            elif company_stars == 2 and company_flag == 1:
                star = "<span class='red'>☆☆</span>"
            elif company_stars == 1 and company_flag == 1:
                star = "<span class='red'>☆</span>"

            s_1 = "{name}成立于{year}年{month}月，最新综合评级为{star}。"\
                .format(name=company_abbr, year=str(company_date)[:4], month=str(company_date)[5:7], star=star)
        else:
            s_1 = "{name}成立于{year}年{month}月。".\
                format(name=company_abbr, year=str(company_date)[:4], month=str(company_date)[5:7])

        tmp = get_stockholder_ratio(company_code, end_date)
        tmp['rank'] = tmp['ratio'].rank(method='min', ascending=False)
        tmp = tmp[tmp['rank'] <= 3]

        if not tmp.empty:
            s_2 = "公司前三大股东为"

            for index, row in tmp.iterrows():
                s_2 += f"{row['name']}（{row['ratio']}%）"

                if index < len(tmp) - 1:
                    s_2 += "、"
                else:
                    s_2 += "。"
        else:
            s_2 = ""

        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>']

    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    company_code = 235394
    end_date = '2025-06-09'
    ss = fund_company_remark_1(request_id, type, company_code, end_date)
    print(ss)
