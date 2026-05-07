# -*- coding: utf-8 -*-
"""
Created on 2024-01-03
基金公司总体评价-管理业绩
@author: ZY
"""
from __future__ import division
from app.model.fund_company_remark_4 import get_company_abbr
import pandas as pd
from app.utils import *


def get_latest_enddate(end_date):
    try:
        query = """
        SELECT
	    distinct EndDate
        FROM
	    SHZQ_InvestAdvisor_PerformanceST
        WHERE
	    EndDate = (
		SELECT
			max(EndDate) from SHZQ_InvestAdvisor_PerformanceST
		WHERE
			EndDate <= '%s')
        """ % (end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_company_gr_and_rank(company_code, end_date):
    try:
        query = """
        SELECT
	    SpliceClass,
	    Period,
        round(GrowthRate*100,2) GrowthRate,
	    GrowthRateRank
        FROM
	    SHZQ_InvestAdvisor_PerformanceST
        WHERE
	    InvestAdvisorCode = %s
        AND EndDate = (
	    SELECT max(EndDate) from SHZQ_InvestAdvisor_PerformanceST
	    WHERE EndDate <= '%s')
        AND SpliceClass IN (101810, 101812)
        AND Period IN (1, 2, 3, 4)
        """ % (company_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def fund_company_remark_3(request_id, type, company_code, end_date):
    try:
        name = get_company_abbr(company_code)
        company_abbr = name['company_abbr'].iloc[0]
        date = get_latest_enddate(end_date)
        end_date = date['EndDate'].iloc[0]
        end_date = end_date.strftime("%Y%m%d")
        df = get_company_gr_and_rank(company_code, end_date)
        columns_to_get = ['GrowthRate', 'GrowthRateRank']
        result_dict = {}

        for splice_class in [101810, 101812]:
            result_dict[splice_class] = {}
            for period in [1, 2, 3, 4]:
                result_dict[splice_class][period] = {}
                for column in columns_to_get:
                    try:
                        result_dict[splice_class][period][column] = \
                        df[(df['SpliceClass'] == splice_class) & (df['Period'] == period)][column].iloc[0]
                    except IndexError:
                        result_dict[splice_class][period][column] = None  # 如果找不到值，将其设置为 None 或其他适当的默认值

        gr1y = result_dict[101810][1]['GrowthRate']
        gr2y = result_dict[101810][2]['GrowthRate']
        gr3y = result_dict[101810][3]['GrowthRate']
        gr5y = result_dict[101810][4]['GrowthRate']
        Gr1y = result_dict[101812][1]['GrowthRate']
        Gr2y = result_dict[101812][2]['GrowthRate']
        Gr3y = result_dict[101812][3]['GrowthRate']
        Gr5y = result_dict[101812][4]['GrowthRate']
        rank1y = result_dict[101810][1]['GrowthRateRank']
        rank2y = result_dict[101810][2]['GrowthRateRank']
        rank3y = result_dict[101810][3]['GrowthRateRank']
        rank5y = result_dict[101810][4]['GrowthRateRank']
        Rank1y = result_dict[101812][1]['GrowthRateRank']
        Rank2y = result_dict[101812][2]['GrowthRateRank']
        Rank3y = result_dict[101812][3]['GrowthRateRank']
        Rank5y = result_dict[101812][4]['GrowthRateRank']

        # 判断是否展示权益型指数的内容
        if gr1y is not None:
            s = "截至{date}，{name}".format(date=end_date, name=company_abbr)

            s += "权益型基金近一年收益率{gr1y}%".format(gr1y=gr1y)
            if rank1y is not None:
                s += "（{rank1y}）".format(rank1y=rank1y)

            if gr2y is not None:
                s += "，近两年收益率{gr2y}%".format(gr2y=gr2y)
                if rank2y is not None:
                    s += "（{rank2y}）".format(rank2y=rank2y)

            if gr3y is not None:
                s += "，近三年收益率{gr3y}%".format(gr3y=gr3y)
                if rank3y is not None:
                    s += "（{rank3y}）".format(rank3y=rank3y)

            if gr5y is not None:
                s += "，近五年收益率{gr5y}%".format(gr5y=gr5y)
                if rank5y is not None:
                    s += "（{rank5y}）".format(rank5y=rank5y)

            if Gr1y is not None:
                s += "；" + '<p>' + "固收型基金近一年收益率{Gr1y}%".format(Gr1y=Gr1y)
                if Rank1y is not None:
                    s += "（{Rank1y}）".format(Rank1y=Rank1y)

            if Gr2y is not None:
                s += "，近两年收益率{Gr2y}%".format(Gr2y=Gr2y)
                if Rank2y is not None:
                    s += "（{Rank2y}）".format(Rank2y=Rank2y)

            if Gr3y is not None:
                s += "，近三年收益率{Gr3y}%".format(Gr3y=Gr3y)
                if Rank3y is not None:
                    s += "（{Rank3y}）".format(Rank3y=Rank3y)

            if Gr5y is not None:
                s += "，近五年收益率{Gr5y}%".format(Gr5y=Gr5y)
                if Rank5y is not None:
                    s += "（{Rank5y}）".format(Rank5y=Rank5y)
            s += "。"
            s += '</p>'

        if Gr1y is not None and gr1y is None:
            s = "截至{date}，{name}".format(date=end_date, name=company_abbr)

            s += "固收型基金近一年收益率{Gr1y}%".format(Gr1y=Gr1y)
            if Rank1y is not None:
                s += "（{Rank1y}）".format(Rank1y=Rank1y)

            if Gr2y is not None:
                s += "，近两年收益率{Gr2y}%".format(Gr2y=Gr2y)
                if Rank2y is not None:
                    s += "（{Rank2y}）".format(Rank2y=Rank2y)

            if Gr3y is not None:
                s += "，近三年收益率{Gr3y}%".format(Gr3y=Gr3y)
                if Rank3y is not None:
                    s += "（{Rank3y}）".format(Rank3y=Rank3y)

            if Gr5y is not None:
                s += "，近五年收益率{Gr5y}%".format(Gr5y=Gr5y)
                if Rank5y is not None:
                    s += "（{Rank5y}）".format(Rank5y=Rank5y)
            s += "。"

        return s

    except:
        return ["该基金公司数据暂时无法获得。"]


if __name__ == '__main__':
    request_id = 111
    type = 222
    company_code = 41511
    end_date = '2024-01-10'
    ss = fund_company_remark_3(request_id, type, company_code, end_date)
    print(ss)
