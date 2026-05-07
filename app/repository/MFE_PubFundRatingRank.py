import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_good_funds_by_date(date):
    try:
        query = """
        select InnerCode, EndDate, Rank_CompositeRating Stars
        from MFE_PubFundRatingRank
        where StatisticInterval = 3
        and Rank_CompositeRating = 5
        and EndDate = '%s'
        and IfEffected = 1
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_good_funds_all_dates():
    try:
        query = """
        select distinct EndDate 
        from MFE_PubFundRatingRank
        where StatisticInterval = 3
        and Rank_CompositeRating = 5
        and IfEffected = 1
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_good_funds_from_date(date):
    try:
        query = """
        select InnerCode, EndDate, Rank_CompositeRating Stars
        from MFE_PubFundRatingRank
        where StatisticInterval = 3
        and Rank_CompositeRating = 5
        and EndDate > '%s'
        and IfEffected = 1
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_similar_funds(fund_code):
    try:
        query = """
        select Rank_CompositeRating stars, EndDate month_date 
        from MFE_PubFundRatingRank 
        where InnerCode = %s and StatisticInterval = 3
        and Rank_CompositeRating != 0
        and IfEffected = 1
        order by EndDate desc
        limit 1""" % fund_code
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        if len(data) == 0:
            return 'no_rating'
        else:
            query = """
            select InnerCode 
            from MFE_PubFundRatingRank 
            where StatisticInterval = 3 
            and EndDate = '%s' 
            and IfEffected = 1
            and Rank_CompositeRating >= %s and Rank_CompositeRating <= %s
            and Rank_CompositeRating != 0 
            """ % (data['month_date'].iloc[0], data['stars'].iloc[0] - 1, data['stars'].iloc[0] + 1)
            fund_pool = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
            return fund_pool['InnerCode'].tolist()
    finally:
        pass


def get_fund_have_rating():
    try:
        query = """select distinct InnerCode from MFE_PubFundRatingRank where Rank_CompositeRating != 0 and IfEffected = 1 """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_fund_have_rating_by_date(date):
    try:
        query = """select distinct InnerCode from MFE_PubFundRatingRank 
        where Rank_CompositeRating != 0 and IfEffected = 1
        and EndDate <= '%s'""" % (date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_recent_rating(fund_codes):  # added fundStarRrating for zonghexingji as per XiongCan's request. syl
    try:
        if len(fund_codes) == 1:
            fund_tuple = '(' + str(fund_codes.iloc[0]) + ')'
        else:
            fund_tuple = str(tuple(fund_codes))

        query = """select InnerCode, EndDate month_date, Rank_CompositeRating fundStarRrating from MFE_PubFundRatingRank
                    where InnerCode in %s and StatisticInterval = 3 and Rank_CompositeRating != 0 and IfEffected = 1
                """ % fund_tuple
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        data = data.groupby('InnerCode').apply(lambda x: x[x['month_date'] == x['month_date'].max()]).reset_index(drop=True)
        if data.empty:
            return pd.DataFrame({'InnerCode': fund_codes, 'stars': [''] * len(fund_codes),
                                 'fundStarRrating': [''] * len(fund_codes)})

        # query = """select InnerCode, EndDate month_date, Rank_CompositeRating fundStarRrating from MFE_PubFundRatingRank
        #             where InnerCode in %s and StatisticInterval = 4 and Rank_CompositeRating != 0
        #         """ % fund_tuple
        # data_5yr = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        #
        # data = data.merge(data_5yr, on=['InnerCode', 'month_date'], how='left')
        # data = data.groupby('InnerCode').apply(lambda x: x[x['month_date'] == x['month_date'].max()])\
        #     .reset_index(drop=True)
        #
        # data['fundStarRrating'] = data['fundStarRrating'].fillna(data['stars'])
        return data
    finally:
        pass


def get_recent_rating_by_date(fund_codes, end_date):  # added fundStarRrating for zonghexingji as per XiongCan's request. syl
    try:
        if len(fund_codes) == 1:
            fund_tuple = '(' + str(fund_codes.iloc[0]) + ')'
        else:
            fund_tuple = str(tuple(fund_codes))

        query = """select InnerCode, EndDate month_date, Rank_CompositeRating fundStarRrating from MFE_PubFundRatingRank
                    where InnerCode in %s and StatisticInterval = 3 and Rank_CompositeRating != 0 and EndDate <= '%s' and IfEffected = 1
                """ % (fund_tuple, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        data = data.groupby('InnerCode').apply(lambda x: x[x['month_date'] == x['month_date'].max()]).reset_index(drop=True)
        if data.empty:
            return pd.DataFrame({'InnerCode': fund_codes, 'stars': [''] * len(fund_codes),
                                 'fundStarRrating': [''] * len(fund_codes)})

        return data
    finally:
        pass


def top_fund_by_company():
    query = """
    select InnerCode, company_code InvestAdvisorCode from fund_information
    where ListedState in (1, 9)
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
            select InnerCode, EndDate, Rank_CompositeRating stars
            from MFE_PubFundRatingRank
            where StatisticInterval = 3
            and Rank_CompositeRating in (4, 5)
            and IfEffected = 1
            and EndDate = (select max(EndDate) from MFE_PubFundRatingRank where IfEffected = 1)
            """
    data_p = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    data_p = data_p.merge(data, on='InnerCode', how='left')

    data_p = data_p.groupby('InvestAdvisorCode')['stars'].count().sort_values(ascending=False).rename('count').reset_index()\
            . merge(data_p, on='InvestAdvisorCode', how='left').drop_duplicates(subset=['InvestAdvisorCode'])

    return data_p


def top_fund_by_company_by_date():
    query = """
    select b.company_code,a.EndDate,count(a.Rank_CompositeRating) stars_5y from MFE_PubFundRatingRank a
    join zhijunfund.fund_information b
    on a.InnerCode = b.InnerCode
    where a.EndDate = (select max(EndDate) from MFE_PubFundRatingRank where IfEffected = 1) 
    and a.StatisticInterval = 4 and a.Rank_CompositeRating in (4,5)
    group by b.company_code,a.EndDate
    order by sum(a.Rank_CompositeRating) desc
    """
    data_5y = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    query = """
    select b.company_code,a.EndDate,count(a.Rank_CompositeRating) stars_3y from MFE_PubFundRatingRank a
    join zhijunfund.fund_information b
    on a.InnerCode = b.InnerCode
    where a.EndDate = (select max(EndDate) from MFE_PubFundRatingRank where IfEffected = 1) 
    and a.StatisticInterval = 3 and a.Rank_CompositeRating in (4,5)
    group by b.company_code,a.EndDate
    order by sum(a.Rank_CompositeRating) desc
    """
    data_3y = pd.read_sql(query, DbUtil.get_conn('jywinnet'))

    return data_5y, data_3y


def get_fund_rating(innercodes):
    """
    获取基金最新一期评级

    Parameters
    ----------
    innercodes : TYPE
        DESCRIPTION.

    Returns
    -------
    fund_rating : TYPE
        DESCRIPTION.

    """

    query = """
    select InnerCode, Rank_CompositeRating stars, StatisticInterval period
    from MFE_PubFundRatingRank
    where InnerCode in %s 
    and EndDate = (select max(EndDate) EndDate from MFE_PubFundRatingRank 
    where InnerCode in %s and Rank_CompositeRating != 0 and IfEffected = 1)
    and Rank_CompositeRating != 0
    and IfEffected = 1
    """ % (str(tuple(innercodes)).replace(',)', ')'),
           str(tuple(innercodes)).replace(',)', ')'))

    fund_rating = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    year_3_rating = fund_rating[fund_rating['period'] == 3][['InnerCode', 'stars']]
    year_5_rating = fund_rating[fund_rating['period'] == 4][['InnerCode', 'stars']]
    fund_rating = pd.merge(year_3_rating, year_5_rating, on='InnerCode', how='outer', suffixes=('_3', '_5'))

    return fund_rating


def get_similar_funds_by_date(fund_code, end_date):
    try:
        query = """
        select Rank_CompositeRating stars, EndDate month_date 
        from MFE_PubFundRatingRank 
        where InnerCode = %s and StatisticInterval = 3
        and Rank_CompositeRating != 0
        and EndDate <= '%s'
        and IfEffected = 1
        order by EndDate desc
        limit 1""" % (fund_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        if len(data) == 0:
            return 'no_rating'
        else:
            query = """
            select InnerCode 
            from MFE_PubFundRatingRank 
            where StatisticInterval = 3 
            and EndDate = '%s' 
            and Rank_CompositeRating >= %s and Rank_CompositeRating <= %s
            and Rank_CompositeRating != 0 
            and IfEffected = 1
            """ % (data['month_date'].iloc[0], data['stars'].iloc[0] - 1, data['stars'].iloc[0] + 1)
            fund_pool = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
            return fund_pool['InnerCode'].tolist()
    finally:
        pass
