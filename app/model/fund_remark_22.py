# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""

from __future__ import division
import numpy as np
from datetime import datetime
import pandas as pd
from dateutil.relativedelta import relativedelta

from app.repository.fund_information import get_fund_secucodes
from app.repository.fund_hist_type import get_fund_type_by_date, get_non_end_fund_type_by_date
from app.repository.fund_assetallocation import get_stock_ratio_by_date, get_stock_and_bond_ratio_by_date
from app.repository.fund_summary import get_fund_summary

from app.utils import *


def get_fund_size_by_date(fund_secucode, end_date):
    try:
        query = """
        select size, total_size, report_date
        from fund_size
        where secucode = '%s'
        and report_date <= '%s'
        order by report_date desc 
        limit 1
        """ % (fund_secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_bond_style_by_date(fund_maincode, end_date):
    try:
        query = """
        select maincode, report_date, style
        from fund_bond_style_label
        where maincode = '%s'
        and report_date = (select max(report_date) from fund_bond_style_label
        where maincode = '%s' and report_date <= '%s')
        """ % (fund_maincode, fund_maincode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_bond_ratio_by_date(secucode, date):
    try:
        query = """
        select secucode, report_date, ratio_nv equity_ratio
        from fund_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from fund_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 10010

        union

        select secucode, report_date, ratio_nv equity_ratio
        from qdii_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from qdii_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 30
        """ % (secucode, secucode, date, secucode, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['report_date'] == data['report_date'].max()]
        return data
    finally:
        pass


def fund_remark_2(request_id, type, fund_innercode, end_date):
    try:
        end_date = pd.to_datetime(end_date)
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        fund_maincode = fund_secucodes['MainCode'].iloc[0]
        fund_num = fund_secucodes['fund_num'].iloc[0]
        #20240821 改为取终止前最近的分类
        fund_type = get_non_end_fund_type_by_date(fund_secucode, end_date)
        fund_type = fund_type['third_class_type'].iloc[0]
        fund_summary = get_fund_summary(fund_maincode, end_date)
        ft_size = get_fund_size_by_date(fund_secucode, end_date)
        fund_size = ft_size['size'].iloc[0]
        total_size = ft_size['total_size'].iloc[0]
        report_date = ft_size['report_date'].iloc[0]
        if fund_size > pow(10, 10):
            fund_size = round(fund_size / pow(10, 8))
        else:
            fund_size = round(fund_size / pow(10, 8), 2)

        if total_size > pow(10, 10):
            total_size = round(total_size / pow(10, 8))
        else:
            total_size = round(total_size / pow(10, 8), 2)
        # 基金投资侧重和风格
        #stock_ratio = 0
        #bond_ratio = 0

        try:
            fund_st = fund_summary['asset_type'].iloc[0]
        except:
            fund_st = ""

        # try:
        #     # 基金类型
        #     s_1 = ""
        #     s_1 += "该基金属于<b>%s</b>。" % fund_type
        # except:
        #     s_1 = ""
        s_1 = ""

        try:
            # 最新规模
            s_2 = ""
            if fund_size == None or np.isnan(fund_size):
                #s_2 += "。"
                s_2 = ""
            else:
                if fund_num == None or fund_num <= 1:
                    s_2 += "截至%s" % datetime.strftime(report_date, '%Y%m%d')
                    s_2 += "，最新规模为%s亿元。" % fund_size
                else:
                    s_2 += "截至%s" % datetime.strftime(report_date,'%Y%m%d')
                    s_2 += "，最新规模为%s亿元" % fund_size
                    s_2 += "，同一主代码下的基金规模合计为%s亿元。" % total_size
        except:
            s_2 = ""

        try:

            # 投资侧重和风格
            s_3 = ""
            if_stock = False
            if_bond = False
            if fund_st == "股票":
                major = "股票"
                if_stock = True
                #style = get_funds_stock_style_by_code_and_date(fund_innercode, end_date)
                style = fund_summary['asset_style'].iloc[0]
                stock_ratio = get_stock_ratio_by_date(fund_secucode, end_date)
                if len(stock_ratio) > 0:
                    stock_ratio_value = stock_ratio['equity_ratio'].iloc[0]
                else:
                    stock_ratio_value = 0
                value = f"，持股比例为{round(stock_ratio_value * 100, 2)}%"
                if stock_ratio_value >= 0.9:
                    ratio = "，持股比例较高"
                elif (stock_ratio_value >= 0.5) & (stock_ratio_value < 0.9):
                    ratio = "，持股比例中等"
                else:
                    ratio = "，持股比例较低"
                if str(style) == 'None':
                    s_3 += f"最新一期投资偏重<b>{major}</b>。"
                else:
                    s_3 += f"最新一期投资偏重<b>{major}</b>，整体风格为<b>{style}</b>{value}{ratio}。"
            elif fund_st == "债券":
                major = "债券"
                if_bond = True
                tmp2 = get_fund_bond_style_by_date(fund_maincode, end_date)
                bond_ratio = get_bond_ratio_by_date(fund_secucode, end_date)
                if len(bond_ratio) > 0:
                    bond_ratio_value = bond_ratio['equity_ratio'].iloc[0]
                else:
                    bond_ratio_value = 0
                value = f"，持债比例为{round(bond_ratio_value * 100, 2)}%"
                if tmp2.empty:
                    s_3 += f"最新一期投资偏重<b>{major}</b>。"
                else:
                    style = tmp2['style'].iloc[0]
                    if '均衡-均衡' == style:
                        style = '均衡型'
                    elif '-均衡' in style:
                        style = style.replace('-均衡', '型')
                    elif '均衡-' in style:
                        style = style.replace('均衡-', '') + '型'
                    s_3 += f"最新一期投资偏重<b>{major}</b>，整体风格为<b>{style}</b>{value}。"
            else:
                s_3 = ""
        except:
            s_3 = ""
        try:
            s_4 = ""
            if if_stock:
                # 股票偏好集中度和偏好行业
                concentration = fund_summary['industry_concentration'].iloc[0]
                preference = fund_summary['industry_preference'].iloc[0]
                if concentration == '集中':
                    s_4 += f"股票行业偏好<b>{concentration}</b>，最新季度持仓主要为<b>{preference}</b>。"
                elif pd.notnull(concentration) and concentration != "":
                    s_4 += f"股票行业偏好<b>{concentration}</b>，最新季度持仓前三大为<b>{preference}</b>。"
                # 股票重仓股情况和投资风格
                stock_holdingtime = fund_summary['stock_holdingtime'].iloc[0]
                if pd.notnull(stock_holdingtime) and stock_holdingtime != "":
                    s_4 += f"重仓股票<b>持有时间{stock_holdingtime}</b>。"
                industry_stability = fund_summary['industry_stability'].iloc[0]
                if pd.notnull(industry_stability) and industry_stability != "":
                    s_4 += f"行业分布<b>{industry_stability}</b>。"
                # 债券投资偏好
                bond_preference = fund_summary['bond_preference'].iloc[0]
                if pd.notnull(bond_preference) and bond_preference != "":
                    s_4 += f"最新季度债券投资中偏好的券种为<b>{bond_preference}</b>。"

            elif if_bond:
                concentration = fund_summary['bond_concentration'].iloc[0]
                preference = fund_summary['bond_preference'].iloc[0]
                if concentration == '集中':
                    s_4 += f"债券券种偏好<b>{concentration}</b>，最新季度持仓主要为<b>{preference}</b>。"
                elif pd.notnull(concentration) and concentration != "":
                    s_4 += f"债券券种偏好<b>{concentration}</b>，最新季度持仓前三大为<b>{preference}</b>。"

                # 债券重仓情况和投资风格
                bond_stability = fund_summary['bond_stability'].iloc[0]
                bond_holdingtime = fund_summary['bond_holdingtime'].iloc[0]
                stock_preference = fund_summary['industry_preference'].iloc[0]
                if pd.notnull(bond_holdingtime) and bond_holdingtime != "":
                    s_4 += f"重仓债券<b>持有时间{bond_holdingtime}</b>。"
                if pd.notnull(bond_stability) and bond_stability != "":
                    s_4 += f"券种分布<b>{bond_stability}</b>。"
                if pd.notnull(stock_preference) and stock_preference != "":
                    s_4 += f"最新季度股票投资中偏好的行业为<b>{stock_preference}</b>。"
            else:
                s_4 += ""
        except:
            s_4 = ""
        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>' + '<p>' + s_3 + '</p>' + '<p>' + s_4 + '</p>']
    except:
        return ["该基金数据不足，暂无总结。"]

if __name__ == '__main__':
    request_id = 111
    type = 222
    fund_innercode = 244402
    end_date = '2025-08-20'
    ss = fund_remark_2(request_id, type, fund_innercode, end_date)

    print(ss)
