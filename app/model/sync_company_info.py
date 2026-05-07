import pandas as pd
import numpy as np
import datetime as dt
from functools import reduce
from dateutil.relativedelta import relativedelta

from app.repository.SHZQ_FundTagChange import get_all_funds_hist_tag
from app.utils import *
from app.common.log import logger
# from app.repository.MF_InvestAdvisorOutline import advisor_establishment_date
from app.repository.fund_company_information import get_fund_company_info, advisor_establishment_date
# from app.repository.MF_FundArchives import get_fund_expire_dates
from app.repository.fund_size import get_funds_historical_size
from app.repository.fund_information import get_funds_by_one_company, get_fund_secucodes, \
    get_fund_size, get_fund_type, get_fund_expire_dates, get_fund_issue_states
from app.repository.fund_type import get_funds_types
from app.repository.fund_change_new import *
from app.repository.manager_funds import get_fund_managers, get_fund_manager_hist
from app.repository.fund_style_squared_up import get_fund_style_label
from app.repository.MFE_PubFundRatingRank import get_fund_rating
from app.repository.mf_sharpe_1 import get_return_ind
from app.repository.fund_label_category import get_labels_category_by_type
from app.repository.fund_labels import get_fund_theme_label
from app.repository.fund_hist_type import get_all_funds_hist_type

def sync_company_info(request_id, type):
    company_list = get_fund_company_info()  # 获取市场上所有基金公司的代码、全称、简称
    fund_size_ranking = get_fund_size_ranking(company_list, start_date='1998-03-31')
    fund_size_ranking_by_label = get_fund_size_ranking_by_label(company_list, start_date='1998-03-31') #新增 按产品属性
    fund_number_ranking = get_fund_number_ranking(company_list)  # 计算基金公司当前在运行状态的基金数量与排名
    manager_number_ranking = get_manager_number_ranking(company_list)  # 统计当前基金经理数量与排名
    fund_number_by_year = calculate_fund_number_by_year(company_list)  # 计算基金公司近11年每一年年底的基金数量
    fund_number_by_year_and_label = calculate_fund_number_by_year_and_label(company_list)  # 计算基金公司近11年每一年年底的基金数量，新增 按产品属性
    industry_dist = get_company_industry_dist(company_list)
    theme_dist = get_company_theme_dist(company_list)
    style_label = get_company_style_label_dist(company_list)
    return {'if_success': 'success'}


def modify_last_quarter_total_size(company_sizes):
    date_list = sorted(pd.to_datetime(company_sizes['report_date'].unique()))
    columns = company_sizes.columns.tolist()
    max_date = date_list[-1]  # 最近1个季度末
    second_max_date = date_list[-2]
    last_2quarters_sizes = company_sizes[company_sizes['report_date'].isin([max_date, second_max_date])]
    if not 'first_class_type' in columns:
        if not 'label' in columns:
            last_quarter_sizes = last_2quarters_sizes.pivot_table(columns='InvestAdvisorCode',
                                                                  index='report_date', values='size').reset_index()
            last_quarter_sizes = last_quarter_sizes.sort_values(by='report_date')
        else:
            last_quarter_sizes = last_2quarters_sizes.pivot_table(columns=['InvestAdvisorCode', 'label'],
                                                                  index='report_date', values='size').reset_index()
            last_quarter_sizes = last_quarter_sizes.sort_values(by='report_date')
    else:
        last_quarter_sizes = last_2quarters_sizes.pivot_table(columns=['InvestAdvisorCode', 'first_class_type'],
                                                              index='report_date', values='size').reset_index()
        last_quarter_sizes = last_quarter_sizes.sort_values(by='report_date')
    last_quarter_sizes = last_quarter_sizes.ffill()
    if not 'first_class_type' in columns:
        if not 'label' in columns:
            last_quarter_sizes = pd.melt(last_quarter_sizes, id_vars='report_date',
                                         value_name='size', var_name='InvestAdvisorCode')
        else:
            last_quarter_sizes = pd.melt(last_quarter_sizes, id_vars='report_date',
                                         value_name='size', var_name=['InvestAdvisorCode', 'label'])
    else:
        last_quarter_sizes = pd.melt(last_quarter_sizes, id_vars='report_date',
                                     value_name='size', var_name=['InvestAdvisorCode', 'first_class_type'])
    last_quarter_sizes = last_quarter_sizes[last_quarter_sizes['report_date'] == max_date]
    company_sizes = company_sizes[company_sizes['report_date'] != max_date]
    company_sizes = company_sizes.append(last_quarter_sizes)
    if not 'first_class_type' in columns:
        if not 'label' in columns:
            company_sizes = company_sizes.sort_values(by=['InvestAdvisorCode', 'report_date'])
        else:
            company_sizes = company_sizes.sort_values(by=['InvestAdvisorCode', 'report_date', 'label'])

    else:
        company_sizes = company_sizes.sort_values(by=['InvestAdvisorCode', 'report_date', 'first_class_type'])

    return company_sizes


def modify_last_quarter_size(fund_historical_sizes):
    date_list = sorted(pd.to_datetime(fund_historical_sizes['report_date'].unique()))
    max_date = date_list[-1]  # 最近1个季度末
    if len(date_list) >= 2:
        second_max_date = date_list[-2]  # 倒数第2个季度末
        last_2quarters_sizes = fund_historical_sizes[(fund_historical_sizes['report_date']. \
                                                      isin([max_date, second_max_date])) & (
                                                         fund_historical_sizes['listed_state'].isin([1, 9]))]
        last_quarter_sizes = last_2quarters_sizes.pivot_table(columns='secucode',
                                                              index='report_date', values='size').reset_index()
        last_quarter_sizes = last_quarter_sizes.sort_values(by='report_date')
        last_quarter_sizes = last_quarter_sizes.ffill()
        last_quarter_sizes = pd.melt(last_quarter_sizes, id_vars='report_date',
                                     value_name='size', var_name='secucode')
        last_quarter_sizes = last_quarter_sizes[last_quarter_sizes['report_date'] == max_date]
        columns = np.setdiff1d(last_2quarters_sizes.columns, last_quarter_sizes.columns)
        last_quarter_sizes = last_quarter_sizes.merge(last_2quarters_sizes[['secucode'] + list(columns)].\
                                                      drop_duplicates(subset='secucode', keep='last'),
                                                      on='secucode', how='left')
        fund_historical_sizes = fund_historical_sizes[fund_historical_sizes['report_date'] != max_date]
        fund_historical_sizes = fund_historical_sizes.append(last_quarter_sizes)
        fund_historical_sizes = fund_historical_sizes.sort_values(by=['secucode', 'report_date'])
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
    hist_funds = get_all_hist_convert()
    hist_innercodes = hist_funds['last_innercode'].tolist()
    logger.info(hist_innercodes)
    convert_funds = get_fund_secucodes(hist_innercodes)
    convert_codes = convert_funds['SecuCode'].tolist()
    fund_all_types = get_all_funds_hist_type()
    fund_size_by_all_companies = pd.DataFrame()
    non_monetary_fund_size_by_all_companies = pd.DataFrame()
    fund_size_by_all_types_and_companies = pd.DataFrame()
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[~funds_by_company['SecuCode'].isin(convert_codes)]
        secucodes = funds_by_company['SecuCode'].tolist()
        fund_types_by_company = fund_all_types[fund_all_types['secucode'].isin(secucodes)]
        if len(secucodes) > 0:
            # fund_types = get_funds_types(secucodes)  # 获取基金的一级分类
            # fund_types = fund_types.rename(columns={'SecuCode': 'secucode'})
            fund_historical_sizes = get_funds_historical_size(secucodes, date=start_date)  # 获取基金在start_date以后的EndDate、NV
            # fund_historical_sizes = pd.merge(fund_historical_sizes, fund_types, on='secucode', how='left')
            funds_by_company = funds_by_company.rename(columns={'SecuCode': 'secucode', 'ListedState': 'listed_state'})
            fund_historical_sizes = pd.merge(fund_historical_sizes, funds_by_company[['secucode', 'listed_state']],
                                             on='secucode', how='left')
            fund_historical_sizes['temp'] = fund_historical_sizes['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            fund_historical_sizes['size'] = fund_historical_sizes.groupby('secucode')['size'].ffill()  # 将NV按日期往后回填
            fund_historical_sizes = fund_historical_sizes[
                fund_historical_sizes['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]  # 保留季度末的规模数据
            fund_historical_sizes = fund_historical_sizes.sort_values(by=['secucode', 'report_date'])

            if not fund_historical_sizes.empty:
                fund_historical_sizes = modify_last_quarter_size(fund_historical_sizes)
                report_dates = sorted(pd.to_datetime(fund_historical_sizes['report_date'].unique().tolist()))
                fund_sizes_all = list()
                for report_date in report_dates:
                    size_by_date = fund_historical_sizes[fund_historical_sizes['report_date'] == report_date]
                    types_by_date = fund_types_by_company[fund_types_by_company['start_date']<=report_date]
                    types_by_date = types_by_date.sort_values('start_date')
                    types_by_date = types_by_date.drop_duplicates(subset=['secucode'], keep='last')
                    size_by_date = size_by_date.merge(types_by_date, on='secucode', how='left')
                    size_by_date = size_by_date[['secucode', 'report_date', 'size',
                                                 'first_class_type', 'third_class_type']]
                    fund_sizes_all.append(size_by_date)
                fund_historical_sizes = pd.concat(fund_sizes_all, ignore_index=True, sort=False)
                # fund_historical_sizes = fund_historical_sizes.rename(columns={'size': 'NV', 'report_date': 'EndDate'})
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
    fund_size_by_all_companies = modify_last_quarter_total_size(fund_size_by_all_companies)
    # fund_size_by_all_companies = fund_size_by_all_companies.pivot_table(index='report_date', values='size', columns='InvestAdvisorCode')
    # fund_size_by_all_companies = fund_size_by_all_companies.ffill()
    # fund_size_by_all_companies = fund_size_by_all_companies.reset_index()
    # fund_size_by_all_companies = pd.melt(fund_size_by_all_companies,
    #                                      value_name='size', id_vars='report_date', var_name='InvestAdvisorCode')
    fund_size_by_all_companies = get_fund_size_rank_by_date(fund_size_by_all_companies)
    fund_size_by_all_companies['first_class_type'] = '全部类型'

    non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.drop('temp', axis=1)
    non_monetary_fund_size_by_all_companies = modify_last_quarter_total_size(non_monetary_fund_size_by_all_companies)
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.pivot_table(index='report_date', values='size',
    #                                                                     columns='InvestAdvisorCode')
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.ffill()
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.reset_index()
    # non_monetary_fund_size_by_all_companies = pd.melt(non_monetary_fund_size_by_all_companies,
    #                                      value_name='size', id_vars='report_date', var_name='InvestAdvisorCode')
    non_monetary_fund_size_by_all_companies = get_fund_size_rank_by_date(non_monetary_fund_size_by_all_companies)
    non_monetary_fund_size_by_all_companies['first_class_type'] = '非货币理财'

    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.drop('temp', axis=1)
    fund_size_by_all_types_and_companies = modify_last_quarter_total_size(fund_size_by_all_types_and_companies)
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.pivot_table(index='report_date', values='size',
    #                                                                     columns=['InvestAdvisorCode', 'first_class_type'])
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.ffill()
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.reset_index()
    # fund_size_by_all_types_and_companies = pd.melt(fund_size_by_all_types_and_companies,
    #                                      value_name='size', id_vars='report_date', var_name=['InvestAdvisorCode', 'first_class_type'])
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.dropna(subset=['size'])
    fund_size_by_all_types_and_companies = get_fund_size_rank_by_date_and_type(fund_size_by_all_types_and_companies)

    fund_size_by_all_companies = fund_size_by_all_companies.append(non_monetary_fund_size_by_all_companies)
    fund_size_by_all_companies = fund_size_by_all_companies.append(fund_size_by_all_types_and_companies)
    fund_size_by_all_companies = fund_size_by_all_companies[['InvestAdvisorCode', 'report_date', 'first_class_type',
                                                             'size', 'rank_num', 'rank_all_num']]
    fund_size_by_all_companies = fund_size_by_all_companies.rename(columns={'report_date': 'EndDate',
                                                                            'size': 'NV',
                                                                            'rank_all_num': 'all_num'})

    DbHandleUtil.save('fund_company_size', fund_size_by_all_companies, 'zhijunfund',
                      ext_sql="""delete from fund_company_size """)

    return {'if_success': 'success'}

def get_fund_size_ranking_by_label(company_list, start_date):
    """
    计算基金公司历史每个季度的总规模、按基金类型划分的规模、以及排名的分子和分母，并存入表fund_company_size中。

    Parameters
    ----------
    company_list
    start_date

    Returns
    -------

    """
    hist_funds = get_all_hist_convert()
    hist_innercodes = hist_funds['last_innercode'].tolist()
    logger.info(hist_innercodes)
    convert_funds = get_fund_secucodes(hist_innercodes)
    convert_codes = convert_funds['SecuCode'].tolist()
    fund_all_tags = get_all_funds_hist_tag()
    fund_size_by_all_companies = pd.DataFrame()
    non_monetary_fund_size_by_all_companies = pd.DataFrame()
    fund_size_by_all_types_and_companies = pd.DataFrame()
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[~funds_by_company['SecuCode'].isin(convert_codes)]
        secucodes = funds_by_company['SecuCode'].tolist()
        fund_tags_by_company = fund_all_tags[fund_all_tags['secucode'].isin(secucodes)]
        if len(secucodes) > 0:
            # fund_types = get_funds_types(secucodes)  # 获取基金的一级分类
            # fund_types = fund_types.rename(columns={'SecuCode': 'secucode'})
            fund_historical_sizes = get_funds_historical_size(secucodes, date=start_date)  # 获取基金在start_date以后的EndDate、NV
            # fund_historical_sizes = pd.merge(fund_historical_sizes, fund_types, on='secucode', how='left')
            funds_by_company = funds_by_company.rename(columns={'SecuCode': 'secucode', 'ListedState': 'listed_state'})
            fund_historical_sizes = pd.merge(fund_historical_sizes, funds_by_company[['secucode', 'listed_state']],
                                             on='secucode', how='left')
            fund_historical_sizes['temp'] = fund_historical_sizes['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            fund_historical_sizes['size'] = fund_historical_sizes.groupby('secucode')['size'].ffill()  # 将NV按日期往后回填
            fund_historical_sizes = fund_historical_sizes[
                fund_historical_sizes['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]  # 保留季度末的规模数据
            fund_historical_sizes = fund_historical_sizes.sort_values(by=['secucode', 'report_date'])

            if not fund_historical_sizes.empty:
                fund_historical_sizes = modify_last_quarter_size(fund_historical_sizes)
                report_dates = sorted(pd.to_datetime(fund_historical_sizes['report_date'].unique().tolist()))
                fund_sizes_all = list()
                for report_date in report_dates:
                    size_by_date = fund_historical_sizes[fund_historical_sizes['report_date'] == report_date]
                    types_by_date = fund_tags_by_company[fund_tags_by_company['start_date']<=report_date]
                    types_by_date = types_by_date.sort_values('start_date')
                    types_by_date = types_by_date.drop_duplicates(subset=['secucode'], keep='last')
                    size_by_date = size_by_date.merge(types_by_date, on='secucode', how='left')
                    size_by_date = size_by_date[['secucode', 'report_date', 'size', 'label']]
                                                # 'first_class_type', 'third_class_type']]
                    fund_sizes_all.append(size_by_date)
                fund_historical_sizes = pd.concat(fund_sizes_all, ignore_index=True, sort=False)
                # fund_historical_sizes = fund_historical_sizes.rename(columns={'size': 'NV', 'report_date': 'EndDate'})
                non_monetary_fund_historical_sizes = fund_historical_sizes[~
                                                fund_historical_sizes['label'].isin(['货币型'])]
                # 非货币短期理财债券基金基金
                fund_size_by_date = calculate_fund_size_by_date(fund_historical_sizes, advisor_code)
                # 基金公司每个季度末全部类型基金的规模
                non_monetary_fund_size_by_date = calculate_fund_size_by_date(non_monetary_fund_historical_sizes,
                                                                             advisor_code)
                # 基金公司每个季度末非货币短期理财债券基金基金的规模
                fund_size_by_date_and_type = calculate_fund_size_by_date_and_label(fund_historical_sizes, advisor_code)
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
    fund_size_by_all_companies = modify_last_quarter_total_size(fund_size_by_all_companies)
    # fund_size_by_all_companies = fund_size_by_all_companies.pivot_table(index='report_date', values='size', columns='InvestAdvisorCode')
    # fund_size_by_all_companies = fund_size_by_all_companies.ffill()
    # fund_size_by_all_companies = fund_size_by_all_companies.reset_index()
    # fund_size_by_all_companies = pd.melt(fund_size_by_all_companies,
    #                                      value_name='size', id_vars='report_date', var_name='InvestAdvisorCode')
    fund_size_by_all_companies_qualified = get_fund_size_rank_by_date(fund_size_by_all_companies)
    fund_size_by_all_companies = pd.merge(fund_size_by_all_companies, fund_size_by_all_companies_qualified,
                                          on=['InvestAdvisorCode', 'report_date', 'size'], how='left')
    fund_size_by_all_companies['label'] = '全部类型'

    non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.drop('temp', axis=1)
    non_monetary_fund_size_by_all_companies = modify_last_quarter_total_size(non_monetary_fund_size_by_all_companies)
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.pivot_table(index='report_date', values='size',
    #                                                                     columns='InvestAdvisorCode')
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.ffill()
    # non_monetary_fund_size_by_all_companies = non_monetary_fund_size_by_all_companies.reset_index()
    # non_monetary_fund_size_by_all_companies = pd.melt(non_monetary_fund_size_by_all_companies,
    #                                      value_name='size', id_vars='report_date', var_name='InvestAdvisorCode')
    non_monetary_fund_size_by_all_companies_qualified = get_fund_size_rank_by_date(non_monetary_fund_size_by_all_companies)
    non_monetary_fund_size_by_all_companies = pd.merge(non_monetary_fund_size_by_all_companies,
                                                       non_monetary_fund_size_by_all_companies_qualified,
                                                       on=['InvestAdvisorCode', 'report_date', 'size'],
                                                       how='left')
    non_monetary_fund_size_by_all_companies['label'] = '非货币理财'

    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.drop('temp', axis=1)
    fund_size_by_all_types_and_companies = modify_last_quarter_total_size(fund_size_by_all_types_and_companies)
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.pivot_table(index='report_date', values='size',
    #                                                                     columns=['InvestAdvisorCode', 'first_class_type'])
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.ffill()
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.reset_index()
    # fund_size_by_all_types_and_companies = pd.melt(fund_size_by_all_types_and_companies,
    #                                      value_name='size', id_vars='report_date', var_name=['InvestAdvisorCode', 'first_class_type'])
    # fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies.dropna(subset=['size'])
    fund_size_by_all_types_and_companies_qualified = get_fund_size_rank_by_date_and_label(fund_size_by_all_types_and_companies)
    fund_size_by_all_types_and_companies = pd.merge(fund_size_by_all_types_and_companies,
                                                    fund_size_by_all_types_and_companies_qualified,
                                                    on=['InvestAdvisorCode', 'report_date', 'label', 'size'],
                                                    how='left')

    fund_size_by_all_companies = fund_size_by_all_companies.append(non_monetary_fund_size_by_all_companies)
    fund_size_by_all_companies = fund_size_by_all_companies.append(fund_size_by_all_types_and_companies)
    fund_size_by_all_companies = fund_size_by_all_companies[['InvestAdvisorCode', 'report_date', 'label',
                                                             'size', 'rank_num', 'rank_all_num']]
    fund_size_by_all_companies = fund_size_by_all_companies.rename(columns={'report_date': 'EndDate',
                                                                            'size': 'NV',
                                                                            'rank_all_num': 'all_num'})

    DbHandleUtil.save('fund_company_size_by_label', fund_size_by_all_companies, 'zhijunfund',
                      ext_sql="""delete from fund_company_size_by_label """)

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
    if not fund_historical_sizes.empty:
        fund_size_by_date = fund_historical_sizes.groupby('report_date')['size'].sum().reset_index()
        fund_size_by_date['temp'] = fund_size_by_date['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
        fund_size_by_date = fund_size_by_date[fund_size_by_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        fund_size_by_date['size'] = fund_size_by_date['size'] / 100000000
        fund_size_by_date['InvestAdvisorCode'] = advisor_code
    else:
        fund_size_by_date = pd.DataFrame()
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
    fund_size_by_date = fund_historical_sizes.groupby(['report_date', 'first_class_type'])['size'].sum().reset_index()
    fund_size_by_date['temp'] = fund_size_by_date['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    fund_size_by_date = fund_size_by_date[fund_size_by_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    fund_size_by_date['size'] = fund_size_by_date['size'] / 100000000
    fund_size_by_date['InvestAdvisorCode'] = advisor_code

    return fund_size_by_date

def calculate_fund_size_by_date_and_label(fund_historical_sizes, advisor_code):
    """
    计算该基金公司每个季度末每种基金类型的规模，并将单位转换成亿。

    Parameters
    ----------
    fund_historical_sizes
    advisor_code

    Returns
    -------

    """
    fund_size_by_date = fund_historical_sizes.groupby(['report_date', 'label'])['size'].sum().reset_index()
    fund_size_by_date['temp'] = fund_size_by_date['report_date'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    fund_size_by_date = fund_size_by_date[fund_size_by_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    fund_size_by_date['size'] = fund_size_by_date['size'] / 100000000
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
    # 筛选持牌基金公司进行排名
    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_size_by_all_companies = fund_size_by_all_companies[fund_size_by_all_companies['InvestAdvisorCode'].isin(data['CompanyCode'])]
    fund_size_by_all_companies['rank_num'] = fund_size_by_all_companies.groupby(['report_date'])['size'].rank(ascending=False,
                                                                                                        method='min')
    # 这里method采用'min'的选项
    company_nums = fund_size_by_all_companies.groupby(['report_date'])['InvestAdvisorCode'].apply(
        lambda x: len(x)).reset_index()  # 计算每个季度末有规模数据的基金公司总数量
    company_nums = company_nums.rename(columns={'InvestAdvisorCode': 'rank_all_num'})
    fund_size_by_all_companies = pd.merge(fund_size_by_all_companies, company_nums, on='report_date', how='left')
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
    # 筛选持牌基金公司进行排名
    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies[
        fund_size_by_all_types_and_companies['InvestAdvisorCode'].isin(data['CompanyCode'])]
    fund_size_by_all_types_and_companies['rank_num'] = fund_size_by_all_types_and_companies.\
                            groupby(['report_date', 'first_class_type'])['size'].rank(ascending=False, method='min')
    # 这里method采用'min'的选项
    company_nums = fund_size_by_all_types_and_companies.groupby(['report_date', 'first_class_type'])['InvestAdvisorCode'].apply(
                                                                            lambda x: len(x)).reset_index()
    # 计算每个季度末各个基金类型有规模数据的基金公司总数量
    company_nums = company_nums.rename(columns={'InvestAdvisorCode': 'rank_all_num'})
    fund_size_by_all_types_and_companies = pd.merge(fund_size_by_all_types_and_companies, company_nums,
                                                    on=['report_date', 'first_class_type'], how='left')
    return fund_size_by_all_types_and_companies

def get_fund_size_rank_by_date_and_label(fund_size_by_all_types_and_companies):
    """
    计算各个季度每家基金公司按基金类型分类的规模排名。
    Parameters
    ----------
    fund_size_by_all_types_and_companies

    Returns
    -------

    """
    # 筛选持牌基金公司进行排名
    query = """
        select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
        """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_size_by_all_types_and_companies = fund_size_by_all_types_and_companies[
        fund_size_by_all_types_and_companies['InvestAdvisorCode'].isin(data['CompanyCode'])]
    fund_size_by_all_types_and_companies['rank_num'] = fund_size_by_all_types_and_companies.\
                            groupby(['report_date', 'label'])['size'].rank(ascending=False, method='min')
    # 这里method采用'min'的选项
    company_nums = fund_size_by_all_types_and_companies.groupby(['report_date', 'label'])['InvestAdvisorCode'].apply(
                                                                            lambda x: len(x)).reset_index()
    # 计算每个季度末各个基金类型有规模数据的基金公司总数量
    company_nums = company_nums.rename(columns={'InvestAdvisorCode': 'rank_all_num'})
    fund_size_by_all_types_and_companies = pd.merge(fund_size_by_all_types_and_companies, company_nums,
                                          on=['report_date', 'label'], how='left')
    return fund_size_by_all_types_and_companies


#%%
# =============================================================================
#                             计算基金公司当前基金数量与排名
# =============================================================================
def get_listed_funds():
    query = """
    select InnerCode, SecuCode, company, ChiNameAbbr, MainCode, Duration
    from fund_information
    where ListedState in (1, 9) and StartDate <= CURDATE() and (expire_date > CURDATE() or expire_date is null)
    """

    funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return funds_by_company


def get_fund_number_ranking(company_list):
    """
    计算基金公司当前在运行状态中的基金数量、按基金类型划分的基金数量、以及排名的分子和分母，并存入表fund_number_by_company中。

    Parameters
    ----------
    company_list

    Returns
    -------

    """
    #20240724 统计口径为已成立未终止
    funds_by_company = get_listed_funds()  # 获取当前市场上所有ListedState = 1的基金
    # company_list = company_list.rename(columns={'InvestAdvisorName': 'company'})
    funds_by_company = pd.merge(funds_by_company, company_list, on='company', how='left')
    secucodes = funds_by_company['SecuCode'].tolist()

    fund_types = get_funds_types(secucodes)  # 获取上市基金的基金类型
    fund_info = pd.merge(funds_by_company, fund_types, on='SecuCode', how='left')

    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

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
    non_monetary_fund_number = fund_info[~fund_info['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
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
# def get_manager_number_ranking(company_list):
#     """
#     利用基金公司当前在运行状态中的基金，统计当前基金经理数量与排名
#     Parameters
#     ----------
#     company_list
#
#     Returns
#     -------
#
#     """
#     funds_by_company = get_listed_funds()   # 获取当前市场上所有ListedState = 1的基金
#     # company_list = company_list.rename(columns={'InvestAdvisorName': 'company'})
#     funds_by_company = pd.merge(funds_by_company, company_list, on='company', how='left')
#     secucodes = funds_by_company['SecuCode'].tolist()
#
#     fund_types = get_funds_types(secucodes)  # 获取上市基金的基金类型
#     fund_info = pd.merge(funds_by_company, fund_types, on='SecuCode', how='left')
#     managers = get_fund_managers(secucodes)  # 获取基金当前的基金经理
#     fund_info = pd.merge(fund_info, managers, on='SecuCode', how='outer')  # 由于1只基金可由多个基金经理管理，用outer merge
#     # 以下模块计算基金公司旗下基金经理总数和排名
#     fund_manager_num_by_company = fund_info.groupby(['InvestAdvisorCode'])['PersonalCode']. \
#         apply(lambda x: len(x.unique())).reset_index()  # 统计各基金公司的基金经理数量
#     fund_manager_num_by_company = fund_manager_num_by_company.rename(columns={'PersonalCode': 'manager_number'})
#     fund_manager_num_by_company['rank_num'] = fund_manager_num_by_company['manager_number'].\
#                                                             rank(ascending=False, method='min')
#     fund_manager_num_by_company['all_num'] = len(fund_manager_num_by_company)
#     fund_manager_num_by_company['first_class_type'] = '全部类型'
#
#     # 以下模块计算管理非货币短期理财债券基金基金的基金经理数量和排名
#     non_monetary_managers = fund_info[~fund_info['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
#     non_monetary_managers_num_by_company = non_monetary_managers.groupby(['InvestAdvisorCode'])['PersonalCode']. \
#         apply(lambda x: len(x.unique())).reset_index()
#     non_monetary_managers_num_by_company = non_monetary_managers_num_by_company.rename(columns={'PersonalCode': 'manager_number'})
#     non_monetary_managers_num_by_company['rank_num'] = non_monetary_managers_num_by_company['manager_number']. \
#         rank(ascending=False, method='min')
#     non_monetary_managers_num_by_company['all_num'] = len(non_monetary_managers_num_by_company)
#     non_monetary_managers_num_by_company['first_class_type'] = '非货币理财'
#
#     # 以下模块计算各类型基金的基金经理数量和排名
#     fund_manager_num_by_type = fund_info.groupby(['InvestAdvisorCode', 'first_class_type'])['PersonalCode']. \
#         apply(lambda x: len(x.unique())).reset_index()
#     fund_manager_num_by_type = fund_manager_num_by_type.rename(columns={'PersonalCode': 'manager_number'})
#     fund_manager_num_by_type['rank_num'] = fund_manager_num_by_type.groupby(['first_class_type']) \
#                                                     ['manager_number'].rank(ascending=False, method='min')
#     all_num = fund_manager_num_by_type.groupby(['first_class_type'])['manager_number']. \
#                                                     apply(lambda x: len(x)).reset_index()
#     all_num = all_num.rename(columns={'manager_number': 'all_num'})
#     fund_manager_num_by_type = pd.merge(fund_manager_num_by_type, all_num, on='first_class_type', how='left')
#     # 以下模块将全部类型基金经理数量、非货币理财基金的基金经理数量、各类型基金的基金经理数量合并为1个df，存入fund_manager_number表中
#     fund_manager_num_by_company = fund_manager_num_by_company.append(non_monetary_managers_num_by_company)
#     fund_manager_num_by_company = fund_manager_num_by_company.append(fund_manager_num_by_type)
#     fund_manager_num_by_company['EndDate'] = dt.date.today()
#
#     fund_manager_num_by_company = fund_manager_num_by_company[['InvestAdvisorCode', 'EndDate', 'first_class_type',
#                                                                'manager_number', 'rank_num', 'all_num']]
#
#     DbHandleUtil.save('fund_manager_number', fund_manager_num_by_company, 'zhijunfund')
#
#     return {'if_success': 'success'}


def get_manager_number_ranking(company_list):
    today = pd.to_datetime(dt.date.today())
    start = pd.to_datetime('2008-12-31')
    date_list = list(pd.date_range(start,
                                   today + relativedelta(months=-1) + pd.offsets.QuarterBegin(1), freq='Q')) + [today]
    manager_number_by_year_and_company = list()
    establishment_dates = advisor_establishment_date()  # 获取基金公司成立日期
    hist_funds = get_all_hist_convert()
    hist_innercodes = hist_funds['last_innercode'].tolist()
    convert_funds = get_fund_secucodes(hist_innercodes)
    convert_codes = convert_funds['SecuCode'].tolist()
    fund_all_types = get_all_funds_hist_type()
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[~funds_by_company['SecuCode'].isin(convert_codes)]
        secucodes = funds_by_company['SecuCode'].tolist()
        fund_types_by_company = fund_all_types[fund_all_types['secucode'].isin(secucodes)]
        # innercodes = funds_by_company['InnerCode'].tolist()  # 获取基金公司旗下所有基金列表
        if len(secucodes) > 0:
            manager_hist = get_fund_manager_hist(secucodes)
            manager_number_by_company = pd.DataFrame()
            non_monetary_manager_number_by_company = pd.DataFrame()
            manager_number_by_type_and_company = pd.DataFrame()
            for j in np.arange(len(date_list)):
                # 循环计算每一年年末的时候基金公司旗下基金经理数量
                date = date_list[j]
                managers_by_date = manager_hist[(manager_hist['accession_date']<=date) &
                   ((manager_hist['dimission_date'] >= date) | (manager_hist['dimission_date'].isnull()))]
                if not managers_by_date.empty:
                    types_by_date = fund_types_by_company[fund_types_by_company['start_date'] <= date]
                    types_by_date = types_by_date.sort_values('start_date')
                    types_by_date = types_by_date.drop_duplicates(subset=['secucode'], keep='last')
                    managers_by_date = managers_by_date.merge(types_by_date, left_on='SecuCode',
                                                      right_on='secucode', how='left')
                    # 以下模块计算在指定日期仍在运行的全部类型的基金数量
                    manager_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                        'EndDate': [date],
                                                        'manager_number': [len(managers_by_date['manager_code'].unique().tolist())]})
                    manager_number_by_year['first_class_type'] = '全部类型'
                    manager_number_by_company = manager_number_by_company.append(manager_number_by_year)

                    non_monetary_manager_number = managers_by_date[
                        ~managers_by_date['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
                    non_monetary_manager_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                                     'EndDate': [date],
                                                                     'manager_number':
                                                                         [len(non_monetary_manager_number[
                                                                                  'manager_code'].unique().tolist())]})
                    non_monetary_manager_number_by_year['first_class_type'] = '非货币理财'
                    non_monetary_manager_number_by_company = non_monetary_manager_number_by_company.append(
                        non_monetary_manager_number_by_year)

                    manager_number_by_type = managers_by_date.groupby('first_class_type')['manager_code'].apply(lambda x: len(x.unique())). \
                        reset_index()
                    manager_number_by_type = manager_number_by_type.rename(columns={'manager_code': 'manager_number'})
                    #        fund_number_by_type['InvestAdvisorCode'] = advisor_code
                    manager_number_by_type['EndDate'] = date
                    manager_number_by_type_and_company = manager_number_by_type_and_company.append(manager_number_by_type)
            if not manager_number_by_type_and_company.empty:
                manager_number_by_type_and_company = manager_number_by_type_and_company.pivot_table(
                    columns='first_class_type',
                    values='manager_number', index='EndDate')
                columns_all = ['股票基金', '混合基金', '债券基金', 'QDII基金', '封闭式基金',
                               '货币市场基金', 'FOF', '其他基金']

                column_diff = np.setdiff1d(columns_all, manager_number_by_type_and_company.columns.tolist())
                if len(column_diff) > 0:
                    manager_number_by_type_and_company[column_diff] = pd.DataFrame([[np.nan] * len(column_diff)],
                                                                        index=manager_number_by_type_and_company.index)
                manager_number_by_type_and_company = manager_number_by_type_and_company.fillna(0)
                manager_number_by_type_and_company = manager_number_by_type_and_company.reset_index().rename_axis(None,
                                                                                                            axis=1)
                manager_number_by_type_and_company = pd.melt(manager_number_by_type_and_company, id_vars='EndDate',
                                                          value_name='manager_number', var_name='first_class_type')
                manager_number_by_type_and_company['InvestAdvisorCode'] = advisor_code

                # 以下模块将全部类型基金数量、非货币理财基金数量、各类型基金数量合并为1个df
            manager_number_by_year_and_company.append(manager_number_by_company)
            manager_number_by_year_and_company.append(non_monetary_manager_number_by_company)
            manager_number_by_year_and_company.append(manager_number_by_type_and_company)

    manager_number_by_year_and_company = pd.concat(manager_number_by_year_and_company, ignore_index=True, sort=False)
    # 以下模块是将基金公司成立日期与基金公司基金数量合并，只保留各基金公司成立以后的数据。此步骤之前过去11年每年基金公司都有数据。
    manager_number_by_year_and_company = pd.merge(manager_number_by_year_and_company, establishment_dates,
                                               on='InvestAdvisorCode', how='left')
    manager_number_by_year_and_company['EndDate'] = pd.to_datetime(manager_number_by_year_and_company['EndDate'])
    manager_number_by_year_and_company = manager_number_by_year_and_company[manager_number_by_year_and_company['EndDate'] >
                                                                      manager_number_by_year_and_company[
                                                                          'EstablishmentDate']]

    manager_number_by_year_and_company = manager_number_by_year_and_company[
        manager_number_by_year_and_company['first_class_type'] != '保本型']  # 不考虑保本型基金

    manager_number_by_year_and_company_ori=manager_number_by_year_and_company.copy()
    # 筛选持牌基金公司进行排名
    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    manager_number_by_year_and_company = manager_number_by_year_and_company[
        manager_number_by_year_and_company['InvestAdvisorCode'].isin(data['CompanyCode'])]


    manager_number_by_year_and_company['rank_num'] = \
    manager_number_by_year_and_company.groupby(['EndDate', 'first_class_type']) \
        ['manager_number'].rank(ascending=False, method='min')
    # 计算每个日期、按基金类型进行的基金数量排名（'全部类型'、'非货币理财'也作为1种基金类型）

    manager_company_number = manager_number_by_year_and_company.groupby(['EndDate', 'first_class_type']) \
        ['InvestAdvisorCode'].apply(lambda x: len(x)).reset_index()
    manager_company_number = manager_company_number.rename(columns={'InvestAdvisorCode': 'all_num'})
    # 计算每个日期、按基金类型划分的基金公司数量
    manager_number_by_year_and_company = pd.merge(manager_number_by_year_and_company, manager_company_number,
                                               on=['EndDate', 'first_class_type'], how='left')

    manager_number_by_year_and_company = pd.merge(manager_number_by_year_and_company_ori[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type', 'manager_number']], manager_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type',  'rank_num', 'all_num']],
                                               on=['InvestAdvisorCode','EndDate', 'first_class_type'], how='left')

    manager_number_by_year_and_company = manager_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                                                       'first_class_type', 'manager_number',
                                                                       'rank_num', 'all_num']]

    DbHandleUtil.save('fund_manager_number', manager_number_by_year_and_company, 'zhijunfund',
                      ext_sql="""truncate fund_manager_number""")

    return {'if_success': 'success'}

#%%
# =============================================================================
#                             计算基金公司近11年每一年年底的基金数量
# =============================================================================
def calculate_fund_number_by_year_and_label(company_list):
    """
    每日计算基金公司近11年年末的基金数量和排名，同时清空数据表，再存入最新的数据。表中总是只保留近11年的数据。
    Parameters
    ----------
    company_list

    Returns
    -------

    """
#    company_list = advisor()
    today = pd.to_datetime(dt.date.today())
    # start = today + relativedelta(years=-11)  # 获取11年前的日期
    # start_year_end = dt.date(start.year, 12, 31)  # 获取11年前的年末日期
    start = pd.to_datetime('1998-03-31')
    date_list = list(pd.date_range(start,
                  today + relativedelta(months=-1) + pd.offsets.QuarterBegin(1), freq='Q')) + [today]
    # date_list = [(start_year_end + relativedelta(years=i)) for i in np.arange(11)] + [today]
    # 获取最近11年年末的日期和当前日期
    fund_number_by_year_and_company = list()
    establishment_dates = advisor_establishment_date()  # 获取基金公司成立日期
    hist_funds = get_all_hist_convert()
    hist_innercodes = hist_funds['last_innercode'].tolist()
    convert_funds = get_fund_secucodes(hist_innercodes)
    convert_codes = convert_funds['SecuCode'].tolist()
    fund_all_tags = get_all_funds_hist_tag()
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]

        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        # funds_by_company = funds_by_company[~funds_by_company['SecuCode'].isin(convert_codes)]
        secucodes = funds_by_company['SecuCode'].tolist()
        fund_tags_by_company = fund_all_tags[fund_all_tags['secucode'].isin(secucodes)]
        # innercodes = funds_by_company['InnerCode'].tolist()  # 获取基金公司旗下所有基金列表
        if len(secucodes) > 0:
            expire_dates = get_fund_expire_dates(secucodes)  # 获取基金的起始日期、截止日期
            # fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            # expire_dates = pd.merge(expire_dates, fund_types, on='InnerCode', how='left')
            fund_number_by_company = pd.DataFrame()
            non_monetary_fund_number_by_company = pd.DataFrame()
            fund_number_by_type_and_company = pd.DataFrame()
            for j in np.arange(len(date_list)):
                # 循环计算每一年年末的时候基金公司旗下基金数量
                date = date_list[j]
                listed_funds = expire_dates[((expire_dates['orig_startdate'] < date) & (~expire_dates['orig_startdate'].isnull())) &
                             ((expire_dates['expire_date'] > date) | (expire_dates['expire_date'].isnull()))]
                # if j == len(date_list) - 1:
                #     issuing_funds = expire_dates[expire_dates['StartDate'].isnull()]
                #     issuing_codes = issuing_funds['SecuCode'].tolist()
                #     if len(issuing_codes) != 0:
                #         issue_states = get_fund_issue_states(issuing_codes)
                #         issuing_funds = issuing_funds.merge(issue_states, on='SecuCode', how='left')
                #         issuing_funds = issuing_funds[~issuing_funds['IssueState'].isin([2, 6])]
                #         listed_funds = listed_funds.append(issuing_funds.drop('IssueState', axis=1))
                # 同时满足 1）基金的起始日期小于指定日期，且起始日期不为空；2）基金的截止日期大于指定日期，或者基金的截止日期为空
                # 的基金为在指定日期时仍为在运行的基金。
                if not listed_funds.empty:
                    types_by_date = fund_tags_by_company[fund_tags_by_company['start_date'] <= date]
                    types_by_date = types_by_date.sort_values('start_date')
                    types_by_date = types_by_date.drop_duplicates(subset=['secucode'], keep='last')
                    listed_funds = listed_funds.merge(types_by_date, left_on='SecuCode',
                                                      right_on='secucode', how='left')
                    # 以下模块计算在指定日期仍在运行的全部类型的基金数量
                    fund_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                        'EndDate': [date],
                                                        'fund_number': [len(listed_funds['MainCode'].unique().tolist())]})

                    fund_number_by_year['label'] = '全部类型'
                    fund_number_by_company = fund_number_by_company.append(fund_number_by_year)

                    # 以下模块计算在指定日期仍在运行的非货币短期理财债券基金的基金数量
                    monetary_listed_funds = listed_funds[listed_funds['label'] == '货币型']
                    monetary_listed_funds_mainCode =monetary_listed_funds['MainCode'].unique().tolist()
                    non_monetary_listed_funds = listed_funds[~listed_funds['MainCode'].isin(monetary_listed_funds_mainCode)]
                    non_monetary_fund_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                                     'EndDate': [date],
                                                                     'fund_number':
                                                        [len(non_monetary_listed_funds['MainCode'].unique().tolist())]})
                    non_monetary_fund_number_by_year['label'] = '非货币理财'
                    non_monetary_fund_number_by_company = non_monetary_fund_number_by_company.append(
                        non_monetary_fund_number_by_year)

                    # 以下模块计算在指定日期仍在运行的各类型基金的数量
                    listed_funds = listed_funds.drop_duplicates(subset=['MainCode'], keep='first')
                    fund_number_by_type = listed_funds.groupby('label')['MainCode'].apply(lambda x: len(x)).\
                                                                            reset_index()
                    fund_number_by_type = fund_number_by_type.rename(columns={'MainCode': 'fund_number'})
            #        fund_number_by_type['InvestAdvisorCode'] = advisor_code
                    fund_number_by_type['EndDate'] = date
                    fund_number_by_type_and_company = fund_number_by_type_and_company.append(fund_number_by_type)

            if not fund_number_by_type_and_company.empty:
                # 以下模块的目的是使得基金公司在各个一级分类下都有数据。若基金公司某一类型的基金数量为空，填为0。
                fund_number_by_type_and_company = fund_number_by_type_and_company.pivot_table(columns='label',
                                                                      values='fund_number', index='EndDate')
                #columns_all = ['股票基金', '混合基金', '债券基金', 'QDII基金', '封闭式基金',
                #               '货币市场基金', 'FOF', '其他基金']
                columns_all = ['权益型', '偏债混合', '固收型', '权益指数型', '固收指数型', '货币型', 'FOF', 'QDII', '其他']

                column_diff = np.setdiff1d(columns_all, fund_number_by_type_and_company.columns.tolist())
                if len(column_diff) > 0:
                    fund_number_by_type_and_company[column_diff] = pd.DataFrame([[np.nan] * len(column_diff)],
                                                                    index=fund_number_by_type_and_company.index)
                fund_number_by_type_and_company = fund_number_by_type_and_company.fillna(0)
                fund_number_by_type_and_company = fund_number_by_type_and_company.reset_index().rename_axis(None, axis=1)
                fund_number_by_type_and_company = pd.melt(fund_number_by_type_and_company, id_vars='EndDate',
                                              value_name='fund_number', var_name='label')
                fund_number_by_type_and_company['InvestAdvisorCode'] = advisor_code

            # 以下模块将全部类型基金数量、非货币理财基金数量、各类型基金数量合并为1个df
            fund_number_by_year_and_company.append(fund_number_by_company)
            fund_number_by_year_and_company.append(non_monetary_fund_number_by_company)
            fund_number_by_year_and_company.append(fund_number_by_type_and_company)
    fund_number_by_year_and_company = pd.concat(fund_number_by_year_and_company, )
    # 以下模块是将基金公司成立日期与基金公司基金数量合并，只保留各基金公司成立以后的数据。此步骤之前过去11年每年基金公司都有数据。
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, establishment_dates,
                                               on='InvestAdvisorCode', how='left')
    fund_number_by_year_and_company['EndDate'] = pd.to_datetime(fund_number_by_year_and_company['EndDate'])
    fund_number_by_year_and_company = fund_number_by_year_and_company[fund_number_by_year_and_company['EndDate'] >
                                                                fund_number_by_year_and_company['EstablishmentDate']]

    # fund_number_by_year_and_company = fund_number_by_year_and_company[
    #                                         fund_number_by_year_and_company['third_class_type'] != '保本型基金']  # 不考虑保本型基金

    fund_number_by_year_and_company_ori = fund_number_by_year_and_company.copy()

    # 筛选持牌基金公司进行排名
    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_number_by_year_and_company = fund_number_by_year_and_company[
        fund_number_by_year_and_company['InvestAdvisorCode'].isin(data['CompanyCode'])]


    fund_number_by_year_and_company['rank_num'] = fund_number_by_year_and_company.groupby(['EndDate', 'label'])\
                                                    ['fund_number'].rank(ascending=False, method='min')
    # 计算每个日期、按基金类型进行的基金数量排名（'全部类型'、'非货币理财'也作为1种基金类型）


    fund_company_number = fund_number_by_year_and_company.groupby(['EndDate', 'label'])\
                                                    ['InvestAdvisorCode'].apply(lambda x: len(x)).reset_index()
    fund_company_number = fund_company_number.rename(columns={'InvestAdvisorCode': 'all_num'})
    # 计算每个日期、按基金类型划分的基金公司数量
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, fund_company_number,
                                               on=['EndDate', 'label'], how='left')

    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company_ori[['InvestAdvisorCode', 'EndDate',
                                        'label', 'fund_number']], fund_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'label',  'rank_num', 'all_num']],
                                               on=['InvestAdvisorCode','EndDate', 'label'], how='left')

    fund_number_by_year_and_company = fund_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'label', 'fund_number', 'rank_num', 'all_num']]

    DbHandleUtil.save('fund_number_by_year_and_company_label', fund_number_by_year_and_company, 'zhijunfund',
                      ext_sql="""truncate fund_number_by_year_and_company_label""")

    return fund_number_by_year_and_company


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
    today = pd.to_datetime(dt.date.today())
    # start = today + relativedelta(years=-11)  # 获取11年前的日期
    # start_year_end = dt.date(start.year, 12, 31)  # 获取11年前的年末日期
    start = pd.to_datetime('1998-03-31')
    date_list = list(pd.date_range(start,
                  today + relativedelta(months=-1) + pd.offsets.QuarterBegin(1), freq='Q')) + [today]
    # date_list = [(start_year_end + relativedelta(years=i)) for i in np.arange(11)] + [today]
    # 获取最近11年年末的日期和当前日期
    fund_number_by_year_and_company = list()
    establishment_dates = advisor_establishment_date()  # 获取基金公司成立日期
    hist_funds = get_all_hist_convert()
    hist_innercodes = hist_funds['last_innercode'].tolist()
    convert_funds = get_fund_secucodes(hist_innercodes)
    convert_codes = convert_funds['SecuCode'].tolist()
    fund_all_types = get_all_funds_hist_type()
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        # funds_by_company = funds_by_company[~funds_by_company['SecuCode'].isin(convert_codes)]
        secucodes = funds_by_company['SecuCode'].tolist()
        fund_types_by_company = fund_all_types[fund_all_types['secucode'].isin(secucodes)]
        # innercodes = funds_by_company['InnerCode'].tolist()  # 获取基金公司旗下所有基金列表
        if len(secucodes) > 0:
            expire_dates = get_fund_expire_dates(secucodes)  # 获取基金的起始日期、截止日期
            # fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            # expire_dates = pd.merge(expire_dates, fund_types, on='InnerCode', how='left')
            fund_number_by_company = pd.DataFrame()
            non_monetary_fund_number_by_company = pd.DataFrame()
            fund_number_by_type_and_company = pd.DataFrame()
            for j in np.arange(len(date_list)):
                # 循环计算每一年年末的时候基金公司旗下基金数量
                date = date_list[j]
                listed_funds = expire_dates[((expire_dates['orig_startdate'] < date) & (~expire_dates['orig_startdate'].isnull())) &
                             ((expire_dates['expire_date'] > date) | (expire_dates['expire_date'].isnull()))]
                # if j == len(date_list) - 1:
                #     issuing_funds = expire_dates[expire_dates['StartDate'].isnull()]
                #     issuing_codes = issuing_funds['SecuCode'].tolist()
                #     if len(issuing_codes) != 0:
                #         issue_states = get_fund_issue_states(issuing_codes)
                #         issuing_funds = issuing_funds.merge(issue_states, on='SecuCode', how='left')
                #         issuing_funds = issuing_funds[~issuing_funds['IssueState'].isin([2, 6])]
                #         listed_funds = listed_funds.append(issuing_funds.drop('IssueState', axis=1))
                # 同时满足 1）基金的起始日期小于指定日期，且起始日期不为空；2）基金的截止日期大于指定日期，或者基金的截止日期为空
                # 的基金为在指定日期时仍为在运行的基金。
                if not listed_funds.empty:
                    types_by_date = fund_types_by_company[fund_types_by_company['start_date'] <= date]
                    types_by_date = types_by_date.sort_values('start_date')
                    types_by_date = types_by_date.drop_duplicates(subset=['secucode'], keep='last')
                    listed_funds = listed_funds.merge(types_by_date, left_on='SecuCode',
                                                      right_on='secucode', how='left')
                    # 以下模块计算在指定日期仍在运行的全部类型的基金数量
                    fund_number_by_year = pd.DataFrame({'InvestAdvisorCode': [advisor_code],
                                                        'EndDate': [date],
                                                        'fund_number': [len(listed_funds['MainCode'].unique().tolist())]})

                    fund_number_by_year['first_class_type'] = '全部类型'
                    fund_number_by_company = fund_number_by_company.append(fund_number_by_year)

                    # 以下模块计算在指定日期仍在运行的非货币短期理财债券基金的基金数量
                    non_monetary_listed_funds = listed_funds[~listed_funds['third_class_type'].isin(['货币市场基金', '短期理财债券基金'])]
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
                columns_all = ['股票基金', '混合基金', '债券基金', 'QDII基金', '封闭式基金',
                               '货币市场基金', 'FOF', '其他基金']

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
            fund_number_by_year_and_company.append(fund_number_by_company)
            fund_number_by_year_and_company.append(non_monetary_fund_number_by_company)
            fund_number_by_year_and_company.append(fund_number_by_type_and_company)
    fund_number_by_year_and_company = pd.concat(fund_number_by_year_and_company, )
    # 以下模块是将基金公司成立日期与基金公司基金数量合并，只保留各基金公司成立以后的数据。此步骤之前过去11年每年基金公司都有数据。
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, establishment_dates,
                                               on='InvestAdvisorCode', how='left')
    fund_number_by_year_and_company['EndDate'] = pd.to_datetime(fund_number_by_year_and_company['EndDate'])
    fund_number_by_year_and_company = fund_number_by_year_and_company[fund_number_by_year_and_company['EndDate'] >
                                                                fund_number_by_year_and_company['EstablishmentDate']]

    # fund_number_by_year_and_company = fund_number_by_year_and_company[
    #                                         fund_number_by_year_and_company['third_class_type'] != '保本型基金']  # 不考虑保本型基金

    fund_number_by_year_and_company_ori = fund_number_by_year_and_company.copy()

    # 筛选持牌基金公司进行排名
    query = """
    select DISTINCT CompanyCode from jydb.LC_InstiQualCoRe where QualCode = 4006 and QualState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    fund_number_by_year_and_company = fund_number_by_year_and_company[
        fund_number_by_year_and_company['InvestAdvisorCode'].isin(data['CompanyCode'])]

    fund_number_by_year_and_company['rank_num'] = fund_number_by_year_and_company.groupby(['EndDate', 'first_class_type'])\
                                                    ['fund_number'].rank(ascending=False, method='min')


    # 计算每个日期、按基金类型进行的基金数量排名（'全部类型'、'非货币理财'也作为1种基金类型）
    fund_company_number = fund_number_by_year_and_company.groupby(['EndDate', 'first_class_type'])\
                                                    ['InvestAdvisorCode'].apply(lambda x: len(x)).reset_index()
    fund_company_number = fund_company_number.rename(columns={'InvestAdvisorCode': 'all_num'})
    # 计算每个日期、按基金类型划分的基金公司数量
    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company, fund_company_number,
                                               on=['EndDate', 'first_class_type'], how='left')


    fund_number_by_year_and_company = pd.merge(fund_number_by_year_and_company_ori[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type', 'fund_number']], fund_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type',  'rank_num', 'all_num']],
                                               on=['InvestAdvisorCode','EndDate', 'first_class_type'], how='left')



    fund_number_by_year_and_company = fund_number_by_year_and_company[['InvestAdvisorCode', 'EndDate',
                                        'first_class_type', 'fund_number', 'rank_num', 'all_num']]

    DbHandleUtil.save('fund_number_by_year_and_company', fund_number_by_year_and_company, 'zhijunfund',
                      ext_sql="""truncate fund_number_by_year_and_company""")

    return fund_number_by_year_and_company


#%%
# =============================================================================
#                          根据基金公司最近1个半年报/年报公布的持仓计算行业分布
# =============================================================================
def get_funds_industryallocation(secucodes, start, end):
    try:
        query = """
        select secucode, report_date, industry, market_value
        from fund_industryallocation
        where secucode in %s 
        and port_type = 1
        and standard = 24
        and report_date >= '%s'
        and report_date <= '%s'
        """ % (str(tuple(secucodes)).replace(',)', ')'), start, end)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_company_industry_dist(company_list):
    """
    根据基金公司最近1个半年报/年报公布的股票型、混合型基金的股票持仓，计算各个行业占股票持仓的权重
    Parameters
    ----------
    company_list

    Returns
    -------

    """
    today = dt.date.today()
    # 一般半年报在8月下旬公布，年报在3月底公布
    if today.month >= 9:
        date = dt.date(today.year, 6, 30)  # 若当前月份大于等于9，采用当年6月30日
    elif today.month >= 4 and today.month < 8:
        date = dt.date(today.year - 1, 12, 31)  # 若当前月份大于等于4，小于8，采用前一年12月31日
    else:
        date = dt.date(today.year - 1, 6, 30)  # 若当前月份大于等于1，小于3，采用前一年6月30日

    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[funds_by_company['ListedState'] == 1]  # 得到基金公司正在运行中的基金
        innercodes = funds_by_company['InnerCode'].tolist()  # 得到基金公司旗下正在运行的基金列表
        if len(innercodes) > 0:
            fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            funds_by_one_company = pd.merge(funds_by_company, fund_types, on='InnerCode', how='left')
            fund_by_type = funds_by_one_company[funds_by_one_company['first_class_type'].isin(['股票基金', '混合基金'])]
            fund_by_type = fund_by_type.drop_duplicates(subset=['MainCode'], keep='first')
            # 只保留股票型、混合型基金
            fund_secucodes = fund_by_type['SecuCode'].tolist()
            if len(fund_secucodes) > 0:
                industry_allocation = get_funds_industryallocation(fund_secucodes, start=date, end=date)
                if industry_allocation.empty:
                    continue
                industry_ratio = industry_allocation.groupby('industry')['market_value'].sum().reset_index()
                industry_ratio['ratio'] = industry_ratio['market_value']/industry_ratio['market_value'].sum()
                industry_ratio['InvestAdvisorCode'] = advisor_code
                industry_ratio['EndDate'] = date
                industry_ratio = industry_ratio.rename(columns={'industry': 'Industry'})
                industry_ratio = industry_ratio[['InvestAdvisorCode', 'EndDate', 'Industry', 'ratio']]
                DbHandleUtil.save('fund_company_industry_ratio', industry_ratio, 'zhijunfund')

    return {'if_success': 'success'}


#%%
# =============================================================================
#       计算基金公司旗下带风格标签的股票型、混合型基金按风格标签划分的数量和业绩表现
# =============================================================================
def get_company_style_label_dist(company_list):
    """
    计算基金公司旗下带风格标签的股票型、混合型基金按风格标签划分的数量和业绩表现
    Parameters
    ----------
    company_list

    Returns
    -------

    """
    styles = pd.DataFrame({'style_label': ['大盘-价值型', '大盘-平衡型', '大盘-成长型',
                                           '中盘-价值型', '中盘-平衡型', '中盘-成长型',
                                           '小盘-价值型', '小盘-平衡型', '小盘-成长型']})
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[funds_by_company['ListedState'] == 1]   # 得到基金公司正在运行中的基金
        innercodes = funds_by_company['InnerCode'].tolist()
        if len(innercodes) > 0:
            fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            funds_by_one_company = pd.merge(funds_by_company, fund_types, on='InnerCode', how='left')
            fund_by_type = funds_by_one_company[funds_by_one_company['first_class_type'].isin(['股票基金', '混合基金'])]
            # 只保留股票型、混合型基金
            fund_innercodes = fund_by_type['InnerCode'].tolist()
            if len(fund_innercodes) > 0:
                style_label = get_fund_style_label(fund_innercodes)  # 获取基金的风格标签

                if not style_label.empty:
                    fund_rating = get_fund_rating(fund_innercodes)  # 获取最近1个季度末的基金星级，包括3年星级和5年星级
                    fund_size = get_fund_size(fund_innercodes)
                    return_id = get_return_ind(fund_innercodes)  # 获取近1年、近3年基金的区间收益、夏普率
                    return_id = return_id.dropna(subset=['interval_return_36', 'sharpe_36'])  # 将不满3年的基金剔除
                    fund_by_type = pd.merge(fund_by_type, style_label, on='InnerCode', how='outer')
                    fund_by_type = pd.merge(fund_by_type, fund_rating, on='InnerCode', how='left')
                    fund_by_type = pd.merge(fund_by_type, return_id, on='InnerCode', how='left')

                    fund_by_type = pd.merge(fund_by_type, fund_size, on='InnerCode', how='inner')
                    fund_by_type = fund_by_type.dropna(subset=['style_label'])  # 将无风格标签的基金剔除
                    fund_by_type['ratio'] = fund_by_type['NV'] / fund_by_type['NV'].sum()

                    size_by_style = fund_by_type.groupby('style_label')['ratio'].sum().reset_index()

                    number_by_style = fund_by_type.groupby('style_label')['MainCode'].apply(
                        lambda x: len(x.unique())).reset_index()
                    number_by_style = number_by_style.rename(columns={'MainCode': 'fund_number'})
                    # 计算各个风格标签的基金数量，AC类算作1只基金
                    star3_by_style = fund_by_type.groupby('style_label')['stars_3'].apply(lambda x:
                                                                                          x.dropna().mean()).reset_index()
                    star5_by_style = fund_by_type.groupby('style_label')['stars_5'].apply(lambda x:
                                                                                          x.dropna().mean()).reset_index()
                    # 计算有3年星级的带风格标签的基金的平均3年星级 和 有5年星级的带风格标签的基金的平均5年星级
                    return_by_style = fund_by_type.groupby('style_label').apply(
                        lambda x: x[['interval_return_12', 'ir_12_rank', 'sharpe_12', 's_12_rank',
                                     'interval_return_36', 'ir_36_rank', 'sharpe_36',
                                     's_36_rank']].dropna().mean()).reset_index()
                    # 计算各个指标的平均值，只考虑有值的情况
                    dfs = [size_by_style, number_by_style, star3_by_style, star5_by_style, return_by_style]
                    equity_fund_style = reduce(lambda left, right: pd.merge(left, right,
                                                                            on=['style_label'], how='outer'), dfs)
                    equity_fund_style = pd.merge(equity_fund_style, styles, on='style_label', how='outer')
                    equity_fund_style['InvestAdvisorCode'] = advisor_code
                    equity_fund_style = equity_fund_style[['InvestAdvisorCode', 'style_label', 'ratio', 'fund_number',
                                                           'stars_3', 'stars_5',
                                                           'interval_return_12', 'ir_12_rank', 'sharpe_12', 's_12_rank',
                                                           'interval_return_36', 'ir_36_rank', 'sharpe_36', 's_36_rank']]
                    DbHandleUtil.save('fund_company_style_ratio', equity_fund_style, 'zhijunfund')

    return {'if_success': 'success'}


#%%
# =============================================================================
#                          计算基金公司旗下股票型、混合型基金的主题分布和业绩表现
# =============================================================================
def get_company_theme_dist(company_list):
    """
    计算基金公司旗下股票型、混合型基金的主题分布和业绩表现
    Parameters
    ----------
    company_list

    Returns
    -------

    """
    themes = get_labels_category_by_type('主题')  # 获取主题标签
    themes = themes.rename(columns={'label': 'theme_label'})
    themes = themes.append(pd.DataFrame({'theme_label': ['主题分散']}))  # 将'主题分散'也作为1个标签
    for i in np.arange(len(company_list)):
        company_name = company_list['company'].iloc[i]
        advisor_code = company_list['InvestAdvisorCode'].iloc[i]
        company_abbr = company_list['company_abbr'].iloc[i]
        logger.info(company_abbr)
        funds_by_company = get_funds_by_one_company(company_name)  # 根据公司全称获取该公司所有管理过的基金，不区分运行状态
        funds_by_company = funds_by_company[funds_by_company['ListedState'] == 1]  # 得到基金公司正在运行中的基金
        innercodes = funds_by_company['InnerCode'].tolist()
        if len(innercodes) > 0:
            fund_types = get_fund_type(innercodes)  # 获取基金的一级分类
            funds_by_one_company = pd.merge(funds_by_company, fund_types, on='InnerCode', how='left')
            fund_by_type = funds_by_one_company[funds_by_one_company['first_class_type'].isin(['股票基金', '混合基金'])]
            # 只保留股票型、混合型基金
            fund_innercodes = fund_by_type['InnerCode'].tolist()
            if len(fund_innercodes) > 0:
                theme_label = get_fund_theme_label(fund_innercodes)  # 获取基金的主题标签
                if not theme_label.empty:
                    fund_rating = get_fund_rating(fund_innercodes)  # 获取最近1个季度末的基金星级，包括3年星级和5年星级
                    fund_size = get_fund_size(fund_innercodes)  # 获取基金最新的规模
                    return_id = get_return_ind(fund_innercodes)  # 获取近1年、近3年基金的区间收益、夏普率
                    return_id = return_id.dropna(subset=['interval_return_36', 'sharpe_36'])  # 将不满3年的基金剔除
                    fund_by_type = pd.merge(fund_by_type, theme_label, on='InnerCode', how='outer')
                    fund_by_type = pd.merge(fund_by_type, fund_rating, on='InnerCode', how='left')
                    fund_by_type = pd.merge(fund_by_type, return_id, on='InnerCode', how='left')

                    fund_by_type.loc[fund_by_type['theme_label'].isnull(), 'theme_label'] = '主题分散'
                    # 将无主题标签的基金都设为主题分散，这里可能会导致新基金都被归为主题分散
                    fund_by_type = pd.merge(fund_by_type, fund_size, on='InnerCode', how='inner')
                    # 用inner merge的形式，将无规模数据的基金剔除
                    fund_by_type['ratio'] = fund_by_type['NV'] / fund_by_type['NV'].sum()
                    # 计算各个基金在基金池中的权重
                    size_by_theme = fund_by_type.groupby('theme_label')['ratio'].sum().reset_index()
                    # 按主题标签合并计算权重
                    number_by_theme = fund_by_type.groupby('theme_label')['MainCode'].apply(
                        lambda x: len(x.unique())).reset_index()
                    number_by_theme = number_by_theme.rename(columns={'MainCode': 'fund_number'})
                    # 按主题标签合并计算基金数量，AC类算作1只基金
                    star3_by_theme = fund_by_type.groupby('theme_label')['stars_3'].apply(lambda x:
                                                                                    x.dropna().mean()).reset_index()
                    star5_by_theme = fund_by_type.groupby('theme_label')['stars_5'].apply(lambda x:
                                                                                    x.dropna().mean()).reset_index()
                    # 计算有3年星级的基金的平均3年星级 和 有5年星级的基金的平均5年星级
                    return_by_theme = fund_by_type.groupby('theme_label').apply(
                        lambda x: x[['interval_return_12', 'ir_12_rank', 'sharpe_12', 's_12_rank',
                                     'interval_return_36', 'ir_36_rank', 'sharpe_36', 's_36_rank']].dropna().mean()).reset_index()
                    # 计算各个指标的平均值，只考虑有值的情况
                    dfs = [size_by_theme, number_by_theme, star3_by_theme, star5_by_theme, return_by_theme]
                    equity_fund_theme = reduce(lambda left, right: pd.merge(left, right,
                                                                            on=['theme_label'], how='outer'), dfs)
                    equity_fund_theme = pd.merge(equity_fund_theme, themes, on='theme_label', how='right')
                    equity_fund_theme['InvestAdvisorCode'] = advisor_code
                    equity_fund_theme = equity_fund_theme[['InvestAdvisorCode', 'theme_label', 'ratio', 'fund_number',
                                                           'stars_3', 'stars_5',
                                                           'interval_return_12', 'ir_12_rank', 'sharpe_12', 's_12_rank',
                                                           'interval_return_36', 'ir_36_rank', 'sharpe_36', 's_36_rank']]
                    DbHandleUtil.save('fund_company_theme_ratio', equity_fund_theme, 'zhijunfund')

    return {'if_success': 'success'}


if __name__ == '__main__':
    request_id = '1111'
    type = '222'
    company_list = get_fund_company_info()  # 获取市场上所有基金公司的代码、全称、简称
    #fund_size_ranking = get_fund_size_ranking(company_list, start_date='1998-03-31')
    #get_fund_size_ranking_by_attr = get_fund_size_ranking_by_label(company_list, start_date='1998-03-31')
    # calculate_fund_number_by_year_and_label(company_list)
    # calculate_fund_number_by_year(company_list)
    # get_manager_number_ranking(company_list)
    get_fund_number_ranking(company_list)
    #sync_company_info(request_id, type)
