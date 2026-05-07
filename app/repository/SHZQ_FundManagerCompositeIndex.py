import pandas as pd
import numpy as np
import datetime as dt
from app.utils import *
from app.common.log import logger


# 旗下基金经理获得4星及以上的人数
def top_managers_by_company():

    query = """
    select PersonalCode, company_code InvestAdvisorCode from fund_manager_information 
    where ListedState = 1
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data['InvestAdvisorCode'] = data['InvestAdvisorCode'].astype('int')

    query = """
    select PersonalCode, GValue_RankClass stars
    from SHZQ_FundManagerCompositeIndex
    where PeriodSize = 36
    and PeriodTag = (
    select max(PeriodTag) from SHZQ_FundManagerCompositeIndex
    where PeriodSize = 36)
    and GValue_RankClass in ('4级', '5级')
    """
    data_p = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    data_p = data_p.merge(data, on='PersonalCode', how='left')
    data_p = data_p.drop_duplicates(subset=['PersonalCode'], keep='first')

    data_p = data_p.groupby('InvestAdvisorCode')['stars'].count().sort_values(ascending=False).rename(
        'count').reset_index() \
        .merge(data_p, on='InvestAdvisorCode', how='left').drop_duplicates(subset=['InvestAdvisorCode'])

    return data_p


def top_managers_by_company_and_date(end_date):

    # query = """
    # select PersonalCode, company_code InvestAdvisorCode from fund_manager_information
    # """
    query = """
    select manager_code PersonalCode, end_date, company_code InvestAdvisorCode
    from manager_experience
    where begin_date <= '%s'
    """ % (end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data['end_date'] = data['end_date'].fillna(pd.to_datetime(dt.date.today()))
    data = data[data['end_date'] >= end_date]
    data = data.drop_duplicates(subset='PersonalCode', keep='first')
    data = data.drop('end_date', axis=1)
    # data['InvestAdvisorCode'] = data['InvestAdvisorCode'].astype('int')

    query = """
    select PersonalCode, GValue_RankClass stars
    from SHZQ_FundManagerCompositeIndex
    where PeriodSize = 36
    and PeriodTag = (
    select max(PeriodTag) from SHZQ_FundManagerCompositeIndex
    where PeriodSize = 36
    and EndDate <= '%s')
    and GValue_RankClass in ('4级', '5级')
    """ % (end_date)
    data_p = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    data_p = data_p.merge(data, on='PersonalCode', how='left')
    data_p = data_p.drop_duplicates(subset=['PersonalCode'], keep='first')

    data_p = data_p.groupby('InvestAdvisorCode')['stars'].count().sort_values(ascending=False).rename(
        'count').reset_index() \
        .merge(data_p, on='InvestAdvisorCode', how='left').drop_duplicates(subset=['InvestAdvisorCode'])

    return data_p

