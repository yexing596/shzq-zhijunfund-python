import pandas as pd
from app.utils import *


def get_similar_funds(fund_code):
    try:
        query = """select stars, month_date from fund_rating_topsis 
        where InnerCode = %s and period = 3 and IfQuarterEnd = 1
        order by month_date desc limit 1""" % fund_code
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if len(data) == 0:
            return 'no_rating'
        else:
            query = """select InnerCode from fund_rating_topsis 
            where period = 3 and month_date = '%s' and stars >= %s and stars <= %s
            """ % (data['month_date'].iloc[0], data['stars'].iloc[0] - 1, data['stars'].iloc[0] + 1)
            fund_pool = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            return fund_pool['InnerCode'].tolist()
    finally:
        pass


def get_recent_rating(fund_codes):  # added fundStarRrating for zonghexingji as per XiongCan's request. syl
    try:
        if len(fund_codes) == 1:
            fund_tuple = '(' + str(fund_codes.iloc[0]) + ')'
        else:
            fund_tuple = str(tuple(fund_codes))

        query = """select InnerCode, month_date, stars from fund_rating_topsis
                    where InnerCode in %s and period = 3 and IfQuarterEnd = 1
                """ % fund_tuple
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            return pd.DataFrame({'InnerCode': fund_codes, 'stars': [''] * len(fund_codes),
                                 'fundStarRrating': [''] * len(fund_codes)})

        query = """select InnerCode, month_date, stars fundStarRrating from fund_rating_topsis
                    where InnerCode in %s and period = 5 and IfQuarterEnd = 1
                """ % fund_tuple
        data_5yr = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        data = data.merge(data_5yr, on=['InnerCode', 'month_date'], how='left')
        data = data.groupby('InnerCode').apply(lambda x: x[x['month_date'] == x['month_date'].max()])\
            .reset_index(drop=True)

        data['fundStarRrating'] = data['fundStarRrating'].fillna(data['stars'])
        return data
    finally:
        pass


def get_fund_have_rating():
    try:
        query = """select distinct InnerCode from fund_rating_topsis"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_rating_label():
    try:
        query = """select frt.InnerCode, frt.SecuCode, frt.month_date, frt.stars, frt.period 
        from fund_rating_topsis frt inner join fund_information fi on fi.InnerCode = frt.InnerCode
        where fi.ListedState = 1 order by frt.InnerCode, frt.month_date"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fundrate_lfp(fund):
    try:
        query = """select * from fund_rating_topsis 
           where InnerCode = %s and period = 3  and IfQuarterEnd = 1
           order by month_date desc""" % fund
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fundrate_last_lfp():
    try:
        query = """select InnerCode, month_date, stars, fund_type, period from fund_rating_topsis 
           where month_date = (select max(month_date) from fund_rating_topsis)
           order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fundrate_lfp_alls():
    try:
        query = """select InnerCode, month_date, stars, fund_type, period, IfQuarterEnd from fund_rating_topsis 
           where period = 3
           order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fundrate_lfp_label():
    try:
        query = """select InnerCode,SecuCode, month_date, stars, fund_type, period, IfQuarterEnd from fund_rating_topsis 
           where period = 3
           order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def filter_universe_by_topsis_rating(fund_universe, date, rating):
    # 给定某总基金池（可能来自一级分类或者二级分类）得到属于某一rating的基金池
    #
    # 基金池fund_universe: list of fund InnerCode
    # 日期date: datetime object
    # 星级rating：int, 0 for all funds / 1-5 for topsis rating
    # return: filtered fund_universe

    fund_list_str = '(\'' + '\',\''.join(fund_universe) + '\')'
    query = """
                SELECT DISTINCT InnerCode, month_date, stars
                FROM  zhijunfund.fund_rating_topsis
                WHERE (InnerCode, month_date) IN
                (SELECT InnerCode, MAX(month_date)
                FROM  zhijunfund.fund_rating_topsis
                WHERE  InnerCode in %s and month_date <= '%s'
                GROUP BY InnerCode)
                AND stars = %s
            """ % (fund_list_str, date, rating)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    result = list(data["InnerCode"].astype(str).unique())
    return result


def get_fundrate_lfp_two_period():
    """
    研究基金评级近两期的变化，与项目无关
    :return:
    """
    try:
        query = """select InnerCode,SecuCode, month_date, stars, fund_type, period, IfQuarterEnd from fund_rating_topsis 
            where period = 3 and month_date > '2020-01-01'
            order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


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
    SELECT InnerCode, stars, period
    FROM zhijunfund.fund_rating_topsis
    WHERE InnerCode in %s
    AND month_date = (select max(month_date) month_date
    from zhijunfund.fund_rating_topsis
    where InnerCode in %s
    and IfQuarterEnd = 1)
    """ % (str(tuple(innercodes)).replace(',)', ')'),
        str(tuple(innercodes)).replace(',)', ')'))
    fund_rating = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    year_3_rating = fund_rating[fund_rating['period'] == 3][['InnerCode', 'stars']]
    year_5_rating = fund_rating[fund_rating['period'] == 5][['InnerCode', 'stars']]
    fund_rating = pd.merge(year_3_rating, year_5_rating, on='InnerCode', how='outer', suffixes=('_3', '_5'))

    return fund_rating


def get_fundrate_last():
    try:
        query = """select InnerCode, month_date, stars, fund_type, period from fund_rating_topsis 
           where month_date = '2020-09-30'
           order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass




if __name__ == '__main__':
    ss = get_fundrate_last_lfp()

