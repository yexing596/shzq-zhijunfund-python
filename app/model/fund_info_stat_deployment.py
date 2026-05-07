# -*- coding: utf-8 -*-
"""
定时任务-统计各家基金公司信息，包括
规模，基金个数，基金经理个数等信息
@author: Administrator
"""
import pandas as pd
import numpy as np
from app.common.log import logger
from app.repository.MF_FundArchives import Get_FoundedSize
from app.repository.MF_FundManagerNew import get_basic_manager_information
from app.repository.MF_InvestAdvisorOutline import advisor_establishment_date
from app.repository.fund_information import get_funds_by_company
from app.repository.fund_type import get_first_type_lfp
from app.utils import *

if __name__ == '__main__':
    # 获取基金公司上市时间
    fund_advisor_estime = advisor_establishment_date().rename(
        columns={'InvestAdvisorCode': 'company_code', 'InvestAdvisorName': 'company'})
    # 获取基金信息
    fund_info = get_funds_by_company()
    # 获取基金类型数据
    fund_type = get_first_type_lfp()
    # 统计每只基金公司的基金个数
    fund_info_type = fund_info.merge(fund_type[['InnerCode', 'first_class_type', 'ListedState']], on='InnerCode')
    fund_info_type_listed = fund_info_type.query("ListedState==1")
    advisors_fundnums = fund_info_type_listed[['company_code', 'company', 'ListedState']].groupby(
        ['company_code', 'company']).count().reset_index().rename(columns={'ListedState': 'fund_nums'})
    # 统计基金经理个数
    fund_managers_info = get_basic_manager_information()
    fund_managers_info_listed = fund_info_type_listed[['InnerCode', 'company_code', 'company', 'ListedState']].merge(
        fund_managers_info)
    manager_num = fund_managers_info_listed[['company_code', 'company', 'PersonalCode']].groupby(
        ['company_code', 'company']).count().reset_index().rename(columns={'PersonalCode': 'manager_nums'})
    # 统计基金规模
    nv_nan = fund_info_type_listed[~(fund_info_type_listed['size'] > 0)]
    nv_nan_foundedsize = Get_FoundedSize(nv_nan.InnerCode)
    nv_nan = nv_nan.merge(nv_nan_foundedsize[['InnerCode', 'FoundedSize']], on='InnerCode')
