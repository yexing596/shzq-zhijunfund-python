import pandas as pd
from app.utils import *


def get_manager_topsis(personal_list):
    try:
        query = """select PersonalCode, month_date, stars, period, manager_type 
        from fund_manager_rating_topsis where PersonalCode in %s
        order by PersonalCode, manager_type, month_date""" % str(tuple(personal_list))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def topsis_summary(personal_code, manager_type):
    try:
        query = """select month_date, stars 
        from fund_manager_rating_topsis where PersonalCode = %s 
        and manager_type = %s and period = 3 and IfQuarterEnd = 1
        order by month_date desc limit 2;
        """ % (str(personal_code), str(manager_type))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data['stars'].tolist()
    finally:
        pass


def get_managerate_lfp_label():
    try:
        query = """select Name, month_date, stars, period, IfQuarterEnd from fund_manager_rating_topsis 
           where period = 3 and IfQuarterEnd = 1
           order by month_date desc"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_topsis_summary_lfp(personal_code,type):
    try:
        query = """select month_date, stars,manager_type
        from fund_manager_rating_topsis where PersonalCode = %s
        and period = 3 and IfQuarterEnd = 1
        order by month_date desc limit 2;
        """ % str(personal_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return [data['stars'].tolist(), data['manager_type'].tolist()]
    finally:
        pass


def get_topsis_summary_syl(personal_code):
    # return latest 2 quarterend ratings (if possible),
    # along with a flag signifying whether the latest quarterend is existent.
    try:
        # get the latest 2 quarterend dates
        query = """
            select distinct month_date
            from fund_manager_rating_topsis
            where IfQuarterEnd=1
            and period in (3, 5)
            order by month_date desc
            limit 2
        """
        date_list = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        latest = date_list['month_date'].max()
        date_list = date_list['month_date'].dt.strftime('%Y-%m-%d').tolist()

        query = """select month_date, stars, period
        from fund_manager_rating_topsis where PersonalCode = %s
        and period in (3, 5) and IfQuarterEnd = 1
        and month_date in %s
        order by month_date desc limit 4;
        """ % (str(personal_code), str(tuple(date_list)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        flag = 1 if data['month_date'].max() == latest else 0
        if data[data['period'] == 5].shape[0] == 2:
            return data[data['period'] == 5]['stars'].tolist(), flag
        elif data[data['period'] == 5].shape[0] == 0:
            return data[data['period'] == 3]['stars'].tolist(), flag
        elif data[data['period'] == 5].shape[0] == 1:
            res = []
            # Note the fact that if 5-yr rating exists, so does 3-yr rating, but not vice versa.
            res.append(data.loc[data['period'] == 5, 'stars'].iloc[0])
            res.append(data.loc[(data['period'] == 3), 'stars'].iloc[1])
            return res, flag
    finally:
        pass


if __name__ == '__main__':
    t, flag = get_topsis_summary_syl(101000733)

    pass
