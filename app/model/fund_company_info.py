from typing import Dict

import pandas as pd
import numpy as np
import datetime as dt
from functools import reduce
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.common.log import logger
from app.repository.MF_InvestAdvisorOutline import advisor, advisor_establishment_date
from app.repository.MF_NetValue import get_funds_historical_size
from app.repository.fund_information import get_funds_by_one_company, get_fund_type, get_listed_funds, get_fund_size
from app.repository.MF_FundManagerNew import get_fund_managers, get_funds_managers
from app.repository.fund_manager_information import get_all_fund_managers
from app.repository.MF_FundArchives import get_fund_expire_dates, get_funds
from app.repository.fund_change_new import *

#%%
# =============================================================================
#            计算基金公司的规模、基金数量、经理人数、持仓偏好等数据的定时任务
# =============================================================================
def update_fund_company_info(request_id, type):
    """
    该定时任务每日同步全市场所有基金公司的数据，包括公司规模、经理人数、持仓分布等。

    Parameters
    ----------
    request_id
    type

    Returns
    -------

    """

    company_list = advisor()  # 获取市场上所有基金公司的代码、全称、简称

    fund_size_ranking = get_fund_size_ranking(company_list, start_date='2008-12-31')  # 计算基金公司2009年以来的规模与排名
    fund_number_ranking = get_fund_number_ranking(company_list)  # 计算基金公司当前在运行状态的基金数量与排名
    manager_number_ranking = get_manager_number_ranking(company_list)  # 统计当前基金经理数量与排名
    manager_types = get_fund_manager_types()  #  计算基金经理当前在管基金类型
    fund_number_by_year = calculate_fund_number_by_year(company_list)  # 计算基金公司近11年每一年年底的基金数量

    return {'if_success': 'success'}

#%%
# =============================================================================
#                             计算基金公司历史规模与排名
# =============================================================================
def fill_in_transit_fund_size(fund_historical_sizes, max_date, second_max_date):
    """
    将在最近1个季度内转型，且NV数据为空的基金的规模填成转型前的最后1个规模。

    Parameters
    ----------
    fund_historical_sizes
    max_date
    second_max_date

    Returns
    -------

    """
    last_null_nv_funds = get_null_size_by_date(fund_historical_sizes, max_date)  # 最近1个季度末规模为空的基金
    if len(last_null_nv_funds) > 0:
        for code in last_null_nv_funds:
            last_innercode = get_last_innercode(code)  # 获取基金最后1次转型前的innercode
            if not last_innercode.empty:
                last_innercode = last_innercode['LastInnerCode'].iloc[0]
                logger.info(last_innercode)
                if not fund_historical_sizes[(fund_historical_sizes['InnerCode'] == last_innercode) &
                                              (fund_historical_sizes['EndDate'] == second_max_date) &
                                              (~fund_historical_sizes['NV'].isnull())].empty:
                    fund_historical_sizes.loc[(fund_historical_sizes['InnerCode'] == code) &
                                              (fund_historical_sizes['EndDate'] == max_date), 'NV'] = \
                        fund_historical_sizes.loc[(fund_historical_sizes['InnerCode'] == last_innercode) &
                                                  (fund_historical_sizes['EndDate'] == second_max_date), 'NV'].values
                # 如果转型前的基金在倒数第2个季度末有规模数据，则将转型后的基金在最近1个季度的规模填为转型前的基金在倒数第2个季度末的规模。
    return fund_historical_sizes


def get_null_size_by_date(fund_historical_sizes, max_date):
    """
    获取最近1个季度末规模为空的基金。

    Parameters
    ----------
    fund_historical_sizes
    max_date

    Returns
    -------

    """
    last_enddate_size = fund_historical_sizes[fund_historical_sizes['EndDate'] == max_date]
    last_null_nv = last_enddate_size[last_enddate_size['NV'].isnull()]  # 最近1个季度末规模为空的基金
    last_null_nv_funds = last_null_nv['InnerCode'].tolist()

    return last_null_nv_funds


def fill_in_founded_size(fund_historical_sizes, max_date, second_max_date):
    """
    若在倒数第2个季度和最近1个季度之间成立的基金没有规模数据，用募集规模填充。

    Parameters
    ----------
    fund_historical_sizes
    max_date
    second_max_date

    Returns
    -------

    """
    last_null_nv_funds = get_null_size_by_date(fund_historical_sizes, max_date)  # 最近1个季度末规模为空的基金
    if len(last_null_nv_funds) > 0:
        founded_sizes = get_fund_expire_dates(last_null_nv_funds)  # 获取基金的募集规模
        founded_sizes = founded_sizes[(founded_sizes['StartDate'] > second_max_date) &
                                      (founded_sizes['StartDate'] <= max_date)]
        # 只考虑成立时间在倒数第2个季度和最近1个季度之间成立的基金的募集规模
        for code in last_null_nv_funds:
            founded_size_by_code = founded_sizes[founded_sizes['InnerCode'] == code]
            if not founded_size_by_code.empty:
                fund_historical_sizes.loc[(fund_historical_sizes['InnerCode'] == code) &
                                      (fund_historical_sizes['EndDate'] == max_date), 'NV'] = \
                    founded_sizes.loc[founded_sizes['InnerCode'] == code, 'FoundedSize'].values
            # 将这些基金在最近1个季度的规模填成募集规模
    return fund_historical_sizes


def get_fund_size_ranking(company_list, start_date):
    """
    计算基金公司历史每个季度的总规模、按基金类型划分的规模、以及排名的分子和分母，并存入表fund_company_size中。

    Parameters
    ----------
    company_list
    start_date

    Returns
    -------

    """
    fund_size_by_all_companies = pd.DataFrame()
    non_monetary_fund_size_by_all_companies = pd.DataFrame()
    fund_size_by_all_types_and_companies = pd.DataFrame()
    for i in np.arange(len(company_list)):
        company_name = company_list['InvestAdvisorName'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['InvestAdvisorAbbrName'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        innercodes = funds_by_company['InnerCode'].tolist()
        if len(innercodes) > 0:
            fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            fund_historical_sizes = get_funds_historical_size(innercodes, start_date=start_date)  # 获取基金在start_date以后的EndDate、NV
            fund_historical_sizes = pd.merge(fund_historical_sizes, fund_types, on='InnerCode', how='left')
            fund_historical_sizes['temp'] = fund_historical_sizes['EndDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            fund_historical_sizes['NV'] = fund_historical_sizes.groupby('InnerCode')['NV'].ffill()  # 将NV按日期往后回填
            fund_historical_sizes = fund_historical_sizes[
                fund_historical_sizes['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]  # 保留季度末的规模数据
            fund_historical_sizes = fund_historical_sizes.sort_values(by=['InnerCode', 'EndDate'])

            date_list = sorted(fund_historical_sizes['EndDate'].unique())
         #   fund_historical_sizes = fund_historical_sizes.dropna(subset=['NV'])
            if not fund_historical_sizes.empty:

                max_date = date_list[-1]  # 最近1个季度末
                if len(date_list) >= 2:
                    second_max_date = date_list[-2]  # 倒数第2个季度末
                    fund_historical_sizes = fill_in_transit_fund_size(fund_historical_sizes, max_date, second_max_date)
                    # 先排查最近1个季度规模缺失的基金是否有转型的基金，有的话按照转型前的规模填充。
                    fund_historical_sizes = fill_in_founded_size(fund_historical_sizes, max_date, second_max_date)
                    # 若还有基金最近1个季度规模缺失，且是在倒数第2个季度末和最近1个季度末之间成立的，按募集规模填充规模。
                fund_historical_sizes = fund_historical_sizes.dropna()  # 将规模仍为空的基金剔除。
                if not fund_historical_sizes.empty:
                    non_monetary_fund_historical_sizes = fund_historical_sizes[~
                                                    fund_historical_sizes['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
                    # 非货币短期理财债券基金基金
                    fund_size_by_date = calculate_fund_size_by_date(fund_historical_sizes, advisor_code)
                    # 基金公司每个季度末全部类型基金的规模
                    non_monetary_fund_size_by_date = calculate_fund_size_by_date(non_monetary_fund_historical_sizes,
                                                                                 advisor_code)
                    # 基金公司每个季度末非货币短期理财债券基金基金的规模
                    fund_size_by_date_and_type = calculate_fund_size_by_date_and_type(fund_historical_sizes, advisor_code)
                    # 基金公司每个季度末每种基金类型的规模
                    fund_size_by_all_companies = fund_size_by_all_companies.append(fund_size_by_date)
                    # 将每家基金公司的全部类型基金规模历史数据拼接在一起
                    non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.append(
                                                                non_monetary_fund_size_by_date)
                    # 将每家基金公司的非货币理财基金规模历史数据拼接在一起
                    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.append(
                                                                fund_size_by_date_and_type)
                    # 将每家基金公司的各类型基金规模历史数据拼接在一起

    fund_size_by_all_companies = fund_size_by_all_companies.drop('temp', axis=1)
    fund_size_by_all_companies = get_fund_size_rank_by_date(fund_size_by_all_companies)
    fund_size_by_all_companies['first_class_type'] = '全部类型'
    non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.drop('temp', axis=1)
    non_monetary_fund_size_by_all_companies = get_fund_size_rank_by_date(non_monetary_fund_size_by_all_companies)
    non_monetary_fund_size_by_all_companies['first_class_type'] = '非货币理财'
    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.drop('temp', axis=1)
    fund_size_by_all_types_and_companies = get_fund_size_rank_by_date_and_type(fund_size_by_all_types_and_companies)

    fund_size_by_all_companies = fund_size_by_all_companies.append(non_monetary_fund_size_by_all_companies)
    fund_size_by_all_companies = fund_size_by_all_companies.append(fund_size_by_all_types_and_companies)
    fund_size_by_all_companies = fund_size_by_all_companies[['InvestAdvisorCode', 'EndDate', 'first_class_type',
                                                             'NV', 'rank_num', 'all_num']]

    DbHandleUtil.save('fund_company_size', fund_size_by_all_companies, 'zhijunfund')

    return {'if_success': 'success'}


def calculate_fund_size_by_date(fund_historical_sizes, advisor_code):
    """
    计算该基金公司每个季度末的规模，并将单位转换成亿。

    Parameters
    ----------
    fund_historical_sizes
    advisor_code

    Returns
    -------

    """
    fund_size_by_date = fund_historical_sizes.groupby('EndDate')['NV'].sum().reset_index()
    fund_size_by_date['temp'] = fund_size_by_date['EndDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    fund_size_by_date = fund_size_by_date[fund_size_by_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    fund_size_by_date['NV'] = fund_size_by_date['NV'] / 100000000
    fund_size_by_date['InvestAdvisorCode'] = advisor_code

    return fund_size_by_date


def calculate_fund_size_by_date_and_type(fund_historical_sizes, advisor_code):
    """
    计算该基金公司每个季度末每种基金类型的规模，并将单位转换成亿。

    Parameters
    ----------
    fund_historical_sizes
    advisor_code

    Returns
    -------

    """
    fund_size_by_date = fund_historical_sizes.groupby(['EndDate', 'first_class_type'])['NV'].sum().reset_index()
    fund_size_by_date['temp'] = fund_size_by_date['EndDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    fund_size_by_date = fund_size_by_date[fund_size_by_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    fund_size_by_date['NV'] = fund_size_by_date['NV'] / 100000000
    fund_size_by_date['InvestAdvisorCode'] = advisor_code

    return fund_size_by_date


def get_fund_size_rank_by_date(fund_size_by_all_companies):
    """
    计算各个季度每家基金公司的规模排名。

    Parameters
    ----------
    fund_size_by_all_companies

    Returns
    -------

    """
    fund_size_by_all_companies['rank_num'] = fund_size_by_all_companies.groupby(['EndDate'])['NV'].rank(ascending=False,
                                                                                                        method='min')
    # 这里method采用'min'的选项
    company_nums = fund_size_by_all_companies.groupby(['EndDate'])['InvestAdvisorCode'].apply(
        lambda x: len(x)).reset_index()  # 计算每个季度末有规模数据的基金公司总数量
    company_nums = company_nums.rename(columns={'InvestAdvisorCode': 'all_num'})
    fund_size_by_all_companies = pd.merge(fund_size_by_all_companies, company_nums, on='EndDate', how='left')
    return fund_size_by_all_companies


def get_fund_size_rank_by_date_and_type(fund_size_by_all_types_and_companies):
    """
    计算各个季度每家基金公司按基金类型分类的规模排名。
    Parameters
    ----------
    fund_size_by_all_types_and_companies

    Returns
    -------

    """
    fund_size_by_all_types_and_companies['rank_num'] = fund_size_by_all_types_and_companies.\
                            groupby(['EndDate', 'first_class_type'])['NV'].rank(ascending=False, method='min')
    # 这里method采用'min'的选项
    company_nums = fund_size_by_all_types_and_companies.groupby(['EndDate', 'first_class_type'])['InvestAdvisorCode'].apply(
                                                                            lambda x: len(x)).reset_index()
    # 计算每个季度末各个基金类型有规模数据的基金公司总数量
    company_nums = company_nums.rename(columns={'InvestAdvisorCode': 'all_num'})
    fund_size_by_all_types_and_companies = pd.merge(fund_size_by_all_types_and_companies, company_nums,
                                          on=['EndDate', 'first_class_type'], how='left')
    return fund_size_by_all_types_and_companies


#%%
# =============================================================================
#                             计算基金公司当前基金数量与排名
# =============================================================================
def get_fund_number_ranking(company_list):
    """
    计算基金公司当前在运行状态中的基金数量、按基金类型划分的基金数量、以及排名的分子和分母，并存入表fund_number_by_company中。

    Parameters
    ----------
    company_list

    Returns
    -------

    """
    funds_by_company = get_listed_funds()  # 获取当前市场上所有ListedState = 1的基金
    company_list = company_list.rename(columns={'InvestAdvisorName': 'company'})
    funds_by_company = pd.merge(funds_by_company, company_list, on='company', how='left')
    innercodes = funds_by_company['InnerCode'].tolist()

    fund_types = get_fund_type(innercodes)  # 获取上市基金的基金类型
    fund_info = pd.merge(funds_by_company, fund_types, on='InnerCode', how='left')
    # 以下模块计算全部类型基金数量的排名。
    fund_number_by_company = fund_info.groupby('InvestAdvisorCode')['MainCode'].apply(lambda x: len(x.unique()))
    # 计算每家公司的基金数量，用MainCode来统计，A类和C类会算作1只基金。
    fund_number_by_company = fund_number_by_company.reset_index()
    fund_number_by_company = fund_number_by_company.rename(columns={'MainCode': 'fund_number'})
    fund_number_by_company['rank_num'] = fund_number_by_company['fund_number'].rank(ascending=False, method='min')
    # 这里method采用'min'的选项
    fund_number_by_company['all_num'] = len(fund_number_by_company)
    fund_number_by_company['first_class_type'] = '全部类型'
    # 以下模块计算非货币理财基金数量的排名。
    non_monetary_fund_number = fund_info[~fund_info['first_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
    non_monetary_fund_number_by_company = non_monetary_fund_number.groupby('InvestAdvisorCode')['MainCode'].\
        apply(lambda x: len(x.unique())).reset_index()
    non_monetary_fund_number_by_company = non_monetary_fund_number_by_company.rename(columns={'MainCode': 'fund_number'})
    non_monetary_fund_number_by_company['rank_num'] = non_monetary_fund_number_by_company['fund_number'].\
                                                            rank(ascending=False, method='min')
    non_monetary_fund_number_by_company['all_num'] = len(non_monetary_fund_number_by_company)
    non_monetary_fund_number_by_company['first_class_type'] = '非货币理财'
    # 以下模块计算各类型基金数量的排名
    fund_number_by_type_and_company = fund_info.groupby(['InvestAdvisorCode', 'first_class_type'])['MainCode'].\
                        apply(lambda x: len(x.unique()))
    fund_number_by_type_and_company = fund_number_by_type_and_company.reset_index()
    fund_number_by_type_and_company = fund_number_by_type_and_company.rename(columns={'MainCode': 'fund_number'})
    fund_number_by_type_and_company['rank_num'] = fund_number_by_type_and_company.groupby(['first_class_type'])\
                                                            ['fund_number'].rank(ascending=False, method='min')
    all_num = fund_number_by_type_and_company.groupby(['first_class_type'])['fund_number'].\
        apply(lambda x: len(x)).reset_index()
    all_num = all_num.rename(columns={'fund_number': 'all_num'})
    fund_number_by_type_and_company = pd.merge(fund_number_by_type_and_company, all_num, on='first_class_type', how='left')
    # 以下模块将全部类型基金数量、非货币理财基金数量、各类型基金数量合并为1个df，存入fund_number_by_company表中
    fund_number_by_company = fund_number_by_company.append(non_monetary_fund_number_by_company)
    fund_number_by_company = fund_number_by_company.append(fund_number_by_type_and_company)
    fund_number_by_company['EndDate'] = dt.date.today()
    fund_number_by_company = fund_number_by_company[['InvestAdvisorCode', 'EndDate', 'first_class_type',
                                                     'fund_number', 'rank_num', 'all_num']]
    DbHandleUtil.save('fund_number_by_company', fund_number_by_company, 'zhijunfund')

    return {'if_success': 'success'}


#%%
# =============================================================================
#                             计算基金公司当前基金经理数量与排名
# =============================================================================
def get_manager_number_ranking(company_list):
    """
    利用基金公司当前在运行状态中的基金，统计当前基金经理数量与排名
    Parameters
    ----------
    company_list

    Returns
    -------

    """
    funds_by_company = get_listed_funds()   # 获取当前市场上所有ListedState = 1的基金
    company_list = company_list.rename(columns={'InvestAdvisorName': 'company'})
    funds_by_company = pd.merge(funds_by_company, company_list, on='company', how='left')
    innercodes = funds_by_company['InnerCode'].tolist()

    fund_types = get_fund_type(innercodes)  # 获取上市基金的基金类型
    fund_info = pd.merge(funds_by_company, fund_types, on='InnerCode', how='left')
    managers = get_fund_managers(innercodes)  # 获取基金当前的基金经理
    fund_info = pd.merge(fund_info, managers, on='InnerCode', how='outer')  # 由于1只基金可由多个基金经理管理，用outer merge
    # 以下模块计算基金公司旗下基金经理总数和排名
    fund_manager_num_by_company = fund_info.groupby(['InvestAdvisorCode'])['PersonalCode']. \
        apply(lambda x: len(x.unique())).reset_index()  # 统计各基金公司的基金经理数量
    fund_manager_num_by_company = fund_manager_num_by_company.rename(columns={'PersonalCode': 'manager_number'})
    fund_manager_num_by_company['rank_num'] = fund_manager_num_by_company['manager_number'].\
                                                            rank(ascending=False, method='min')
    fund_manager_num_by_company['all_num'] = len(fund_manager_num_by_company)
    fund_manager_num_by_company['first_class_type'] = '全部类型'

    # 以下模块计算管理非货币短期理财债券基金基金的基金经理数量和排名
    non_monetary_managers = fund_info[~fund_info['first_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
    non_monetary_managers_num_by_company = non_monetary_managers.groupby(['InvestAdvisorCode'])['PersonalCode']. \
        apply(lambda x: len(x.unique())).reset_index()
    non_monetary_managers_num_by_company = non_monetary_managers_num_by_company.rename(columns={'PersonalCode': 'manager_number'})
    non_monetary_managers_num_by_company['rank_num'] = non_monetary_managers_num_by_company['manager_number']. \
        rank(ascending=False, method='min')
    non_monetary_managers_num_by_company['all_num'] = len(non_monetary_managers_num_by_company)
    non_monetary_managers_num_by_company['first_class_type'] = '非货币理财'

    # 以下模块计算各类型基金的基金经理数量和排名
    fund_manager_num_by_type = fund_info.groupby(['InvestAdvisorCode', 'first_class_type'])['PersonalCode']. \
        apply(lambda x: len(x.unique())).reset_index()
    fund_manager_num_by_type = fund_manager_num_by_type.rename(columns={'PersonalCode': 'manager_number'})
    fund_manager_num_by_type['rank_num'] = fund_manager_num_by_type.groupby(['first_class_type']) \
                                                    ['manager_number'].rank(ascending=False, method='min')
    all_num = fund_manager_num_by_type.groupby(['first_class_type'])['manager_number']. \
                                                    apply(lambda x: len(x)).reset_index()
    all_num = all_num.rename(columns={'manager_number': 'all_num'})
    fund_manager_num_by_type = pd.merge(fund_manager_num_by_type, all_num, on='first_class_type', how='left')
    # 以下模块将全部类型基金经理数量、非货币理财基金的基金经理数量、各类型基金的基金经理数量合并为1个df，存入fund_manager_number表中
    fund_manager_num_by_company = fund_manager_num_by_company.append(non_monetary_managers_num_by_company)
    fund_manager_num_by_company = fund_manager_num_by_company.append(fund_manager_num_by_type)
    fund_manager_num_by_company['EndDate'] = dt.date.today()

    fund_manager_num_by_company = fund_manager_num_by_company[['InvestAdvisorCode', 'EndDate', 'first_class_type',
                                                               'manager_number', 'rank_num', 'all_num']]

    DbHandleUtil.save('fund_manager_number', fund_manager_num_by_company, 'zhijunfund')

    return {'if_success': 'success'}


#%%
# =============================================================================
#                             计算基金经理当前在管基金类型
# =============================================================================
def get_fund_manager_types():
    """
    每日计算基金经理当前在管基金类型，清空数据表，再存入最新的数据。
    Returns
    -------

    """
    funds_by_company = get_listed_funds()  # 获取当前市场上所有ListedState = 1的基金
    innercodes = funds_by_company['InnerCode'].tolist()
    fund_types = get_fund_type(innercodes)  # 获取上市基金的基金类型
    fund_managers = get_fund_managers(innercodes)  # 获取基金当前的基金经理
    fund_managers = pd.merge(fund_managers[['PersonalCode', 'Name', 'InnerCode']], fund_types,
                             on='InnerCode', how='outer')
    fund_managers.loc[fund_managers['first_class_type'].isin(['股票型', '混合型']), 'first_class_type'] = '权益类'
    # 将有管理股票型、混合型基金的基金经理归为权益类
    fund_managers.loc[fund_managers['first_class_type']=='债券型', 'first_class_type'] = '债券类'
    # 将有管理债券型基金的基金经理归为债券类
    fund_managers.loc[fund_managers['first_class_type']=='指数型', 'first_class_type'] = '指数类'
    # 将有管理指数型基金的基金经理归为指数类
    fund_managers.loc[fund_managers['first_class_type'].isin(['货币市场基金', '短期理财债券基金']), 'first_class_type'] = '货币类'
    # 将有管理货币市场基金、短期理财债券基金基金的基金经理归为货币类
    fund_managers = fund_managers.dropna(subset=['first_class_type'])  # 剔除旗下管理的基金均无一级分类的基金经理
    fund_managers = fund_managers.rename(columns={'first_class_type': 'manager_type'})
    fund_manager_types = fund_managers.drop_duplicates(subset=['PersonalCode', 'manager_type'], keep='first')
    # 同一名基金经理和同一个基金经理类型只需保留一条数据
    fund_manager_types = fund_manager_types.dropna(subset=['PersonalCode'])
    fund_manager_types = fund_manager_types.drop('InnerCode', axis=1)

    # 以下模块首先将旧的基金经理在管基金类型数据清除（不能用replace，因为可能出现历史管理过某类基金，但是后来不再管理），
    # 再存入新的基金经理当前在管基金类型数据。
    conn = DbUtil.get_conn('zhijunfund')
    conn.autocommit(False)
    cursor = conn.cursor()
    try:
        cursor.execute("""
                        delete from fund_manager_types 
                        """)
        conn.commit()
    except Exception as e:
        conn.rollback()
        #            raise e
        return 0
    finally:
        cursor.close()

    DbHandleUtil.save('fund_manager_types', fund_manager_types, 'zhijunfund')
    
    return {'if_success': 'success'}


#%%
# =============================================================================
#                             计算基金公司近11年每一年年底的基金数量
# =============================================================================
def calculate_fund_number_by_year(company_list):
    """
    每日计算基金公司近11年年末的基金数量和排名，同时清空数据表，再存入最新的数据。表中总是只保留近11年的数据。
    Parameters
    ----------
    company_list

    Returns
    -------

    """
#    company_list = advisor()
    today = dt.date.today()
    start = today + relativedelta(years=-11)  # 获取11年前的日期
    start_year_end = dt.date(start.year, 12, 31)  # 获取11年前的年末日期
    date_list = [(start_year_end + relativedelta(years=i)) for i in np.arange(11)] + [today]
    # 获取最近11年年末的日期和当前日期
    fund_number_by_year_and_company = pd.DataFrame()
    establishment_dates = advisor_establishment_date()  # 获取基金公司成立日期
    for i in np.arange(len(company_list)):
        company_name = company_list['InvestAdvisorName'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['InvestAdvisorAbbrName'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        innercodes = funds_by_company['InnerCode'].tolist()  # 获取基金公司旗下所有基金列表
        if len(innercodes) > 0:
            expire_dates = get_fund_expire_dates(innercodes)  # 获取基金的起始日期、截止日期
            fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            expire_dates = pd.merge(expire_dates, fund_types, on='InnerCode', how='left')
            fund_number_by_company = pd.DataFrame()
            non_monetary_fund_number_by_company = pd.DataFrame()
            fund_number_by_type_and_company = pd.DataFrame()
            for j in np.arange(len(date_list)):
                # 循环计算每一年年末的时候基金公司旗下基金数量
                date = date_list[j]
                listed_funds = expire_dates[((expire_dates['StartDate'] < date) & (~expire_dates['StartDate'].isnull())) &
                             ((expire_dates['ExpireDate'] > date) | (expire_dates['ExpireDate'].isnull()))]
                # 同时满足 1）基金的起始日期小于指定日期，且起始日期不为空；2）基金的截止日期大于指定日期，或者基金的截止日期为空
                # 的基金为在指定日期时仍为在运行的基金。
                if not listed_funds.empty:
                    # 以下模块计算在指定日期仍在运行的全部类型的基金数量
                    fund_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                        'EndDate': [date],
                                                        'fund_number': [len(listed_funds['MainCode'].unique().tolist())]})

                    fund_number_by_year['first_class_type'] = '全部类型'
                    fund_number_by_company = fund_number_by_company.append(fund_number_by_year)

                    # 以下模块计算在指定日期仍在运行的非货币短期理财债券基金的基金数量
                    non_monetary_listed_funds = listed_funds[~listed_funds['first_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
                    non_monetary_fund_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                                     'EndDate': [date],
                                                                     'fund_number':
                                                        [len(non_monetary_listed_funds['MainCode'].unique().tolist())]})
                    non_monetary_fund_number_by_year['first_class_type'] = '非货币理财'
                    non_monetary_fund_number_by_company = non_monetary_fund_number_by_company.append(
                        non_monetary_fund_number_by_year)

                    # 以下模块计算在指定日期仍在运行的各类型基金的数量
                    listed_funds = listed_funds.drop_duplicates(subset=['MainCode'], keep='first')
                    fund_number_by_type = listed_funds.groupby('first_class_type')['MainCode'].apply(lambda x: len(x)).\
                                                                            reset_index()
                    fund_number_by_type = fund_number_by_type.rename(columns={'MainCode': 'fund_number'})
            #        fund_number_by_type['InvestAdvisorCode'] = advisor_code
                    fund_number_by_type['EndDate'] = date
                    fund_number_by_type_and_company = fund_number_by_type_and_company.append(fund_number_by_type)

            if not fund_number_by_type_and_company.empty:
                # 以下模块的目的是使得基金公司在各个一级分类下都有数据。若基金公司某一类型的基金数量为空，填为0。
                fund_number_by_type_and_company = fund_number_by_type_and_company.pivot_table(columns='first_class_type',
                                                                      values='fund_number', index='EndDate')
                columns_all = ['股票型', '混合型', '债券型', 'QDII', '指数型',
                               '货币市场基金', 'ETF联接', '短期理财债券基金', 'FOF', '分级基金']

                column_diff = np.setdiff1d(columns_all, fund_number_by_type_and_company.columns.tolist())
                if len(column_diff) > 0:
                    fund_number_by_type_and_company[column_diff] = pd.DataFrame([[np.nan] * len(column_diff)],
                                                                    index=fund_number_by_type_and_company.index)
                fund_number_by_type_and_company = fund_number_by_type_and_company.fillna(0)
                fund_number_by_type_and_company = fund_number_by_type_and_company.reset_index().rename_axis(None, axis=1)
                fund_number_by_type_and_company = pd.melt(fund_number_by_type_and_company, id_vars='EndDate',
                                              value_name='fund_number', var_name='first_class_type')
                fund_number_by_type_and_company['InvestAdvisorCode'] = advisor_code

            # 以下模块将全部类型基金数量、非货币理财基金数量、各类型基金数量合并为1个df
            fund_number_by_year_and_company = fund_number_by_year_and_company.append(fund_number_by_company)
            fund_number_by_year_and_company = fund_number_by_year_and_company.append(non_monetary_fund_number_by_company)
            fund_number_by_year_and_company = fund_number_by_year_and_company.append(fund_number_by_type_and_company)
    # 以下模块是将基金公司成立日期与基金公司基金数量合并，只保留各基金公司成立以后的数据。此步骤之前过去11年每年基金公司都有数据。
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, establishment_dates,
                                               on='InvestAdvisorCode', how='left')
    fund_number_by_year_and_company['EndDate'] = pd.to_datetime(fund_number_by_year_and_company['EndDate'])
    fund_number_by_year_and_company = fund_number_by_year_and_company[fund_number_by_year_and_company['EndDate'] >
                                                                fund_number_by_year_and_company['EstablishmentDate']]

    fund_number_by_year_and_company = fund_number_by_year_and_company[
                                            fund_number_by_year_and_company['first_class_type'] != '保本型']  # 不考虑保本型基金
    fund_number_by_year_and_company['rank_num'] = fund_number_by_year_and_company.groupby(['EndDate', 'first_class_type'])\
                                                    ['fund_number'].rank(ascending=False, method='min')
    # 计算每个日期、按基金类型进行的基金数量排名（'全部类型'、'非货币理财'也作为1种基金类型）


    fund_company_number = fund_number_by_year_and_company.groupby(['EndDate', 'first_class_type'])\
                                                    ['InvestAdvisorCode'].apply(lambda x: len(x)).reset_index()
    fund_company_number = fund_company_number.rename(columns={'InvestAdvisorCode': 'all_num'})
    # 计算每个日期、按基金类型划分的基金公司数量
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, fund_company_number,
                                               on=['EndDate', 'first_class_type'], how='left')

    fund_number_by_year_and_company = fund_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type', 'fund_number', 'rank_num', 'all_num']]

    # 以下模块首先将旧的基金公司近11年年末的基金数量清除，再存入新计算的基金公司数量数据，只保留最近11年年末的数据。
    conn = DbUtil.get_conn('zhijunfund')
    conn.autocommit(False)
    cursor = conn.cursor()
    try:
        cursor.execute("""
                            delete from fund_number_by_year_and_company
                            """)
        conn.commit()
    except Exception as e:
        conn.rollback()
        #            raise e
        return 0
    finally:
        cursor.close()

    DbHandleUtil.save('fund_number_by_year_and_company', fund_number_by_year_and_company, 'zhijunfund')

    return fund_number_by_year_and_company






if __name__ == '__main__':

    request_id = '111111111111111111'
    type = 'update_fund_company_info'
#    if_success = update_fund_company_info(request_id, type)
#    fund_manager_types = get_fund_manager_types()
#    result = update_fund_company_info(request_id, type)
#    a = get_fund_manager_types()
    company_list = advisor()
#    a = get_company_industry_label_dist(company_list)
#    fund_number_by_year_and_company = calculate_fund_number_by_year()
