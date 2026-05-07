import pandas as pd
import numpy as np
from app.utils import *

def get_manager_ratings():
    """
    Select all records of monthly fund manager ratings,
    with month_date specifying target month (YYYY-mm).
    """

    query = """
            select distinct PersonalCode, Name, month_date, topsis,
                            size, manager_type, period
            from zhijunfund.fund_manager_rating_topsis_raw
            where month_date =
            (select MAX(month_date) 
            from zhijunfund.fund_manager_rating_topsis_raw)
            """

    data = pd.read_sql(query, DbUtil.get_conn())
    if data.empty:
        return pd.DataFrame()

    """
    Calculate size-weighted average ratings for managers, based on
    managers' topsis percentile in each manager_type and period categories.
    """
    res = pd.DataFrame()

    # take out manager_type 102 and 103
    mtype_lst = data.manager_type.unique().tolist()
    if 102 in mtype_lst:
        mtype_lst.remove(102)
    if 103 in mtype_lst:
        mtype_lst.remove(103)

    for mtype in mtype_lst:
        t_tmp = data[data.manager_type == mtype]
        for period in t_tmp.period.unique().tolist():
            p_tmp = t_tmp[t_tmp.period == period].copy()
            p_tmp = p_tmp.sort_values('topsis').reset_index(drop=True)
            p_tmp['percentile'] = p_tmp.index *100.0 / p_tmp.shape[0]

            res = res.append(p_tmp)

    result = pd.DataFrame()
    for pcode in res.PersonalCode.unique().tolist():
        tmp = res[res.PersonalCode == pcode].copy()
        tmp['total'] = tmp['size'].groupby(tmp['period']).transform(sum)
        tmp['w_percentile'] = tmp['size'] / tmp['total'] * tmp['percentile']
        tmp['rating'] = tmp['w_percentile'].groupby(tmp['period']).transform(sum)
        tmp = tmp[['PersonalCode', 'Name', 'month_date', 'period', 'rating']].drop_duplicates()
        #f = lambda x: 5 if x >= 0.9 else 4 if x >= 0.675 else 3 if x >= 0.325 else 2 if x >= 0.1 else 1
        #tmp['rating'] = tmp['rating'].apply(f)

        result = result.append(tmp)

    return result

def get_manager_ratings_composite():
    data = get_manager_ratings()
    if data.empty:
        return pd.DataFrame()

    tmp = data.groupby('PersonalCode')['period'].count()
    # for compatibility as an interim solution, only 3- and 5-year ratings are relevant
    # lst_1 = tmp[tmp==1].index.tolist()
    lst_2 = tmp[tmp == 2].index.tolist()
    lst_3 = tmp[tmp == 3].index.tolist()

    # note: managers with a 5-yr rating also need to include a separate 3-yr rating
    res = pd.DataFrame()
    if len(lst_2) != 0:
        temp = data[data.PersonalCode.isin(lst_2 + lst_3)].groupby('PersonalCode') \
            .apply(lambda x: (x.loc[x['period'] == 1, 'rating'].values[0] * 0.4
                              + x.loc[x['period'] == 3, 'rating'].values[0] * 0.6)) \
            .rename('stars').reset_index()
        temp['period'] = 3
        res = res.append(temp)

    if len(lst_3) != 0:
        temp = data[data.PersonalCode.isin(lst_3)].groupby('PersonalCode') \
            .apply(lambda x: (x.loc[x['period'] == 1, 'rating'].values[0] * 0.3
                              + x.loc[x['period'] == 3, 'rating'].values[0] * 0.3
                              + x.loc[x['period'] == 5, 'rating'].values[0] * 0.4)) \
            .rename('stars').reset_index()
        temp['period'] = 5
        res = res.append(temp)

    res['stars'] = res['stars'].apply(lambda x: round(x))

    data = data[['PersonalCode', 'Name', 'month_date']] \
        .drop_duplicates(subset=['PersonalCode', 'month_date'])

    res = res.merge(data, on='PersonalCode', how='left')

    # add column of manager_type, for compatibility
    manager_list = res.PersonalCode.unique().tolist()
    start_date = (res.month_date.min() - pd.offsets.DateOffset(months=4)).strftime('%Y-%m-%d')
    end_date = res.month_date.max().strftime('%Y-%m-%d')
    query = """
            select distinct PersonalCode, TradingDay, manager_type
            from zhijunfund.fund_manager_type_topsis
            where TradingDay >= '%s'
            and TradingDay <= '%s'
            and PersonalCode in %s
            order by TradingDay asc
            """ % (start_date, end_date, str(tuple(manager_list)).replace(',)', ')'))

    data = pd.read_sql(query, DbUtil.get_conn())
    data = data.loc[data.groupby('PersonalCode')['TradingDay'].idxmax()]

    res = res.merge(data[['PersonalCode', 'manager_type']], how='left')
    res['manager_type'] = res['manager_type'].fillna(0)

    return res

if __name__ == "__main__":
    data = get_manager_ratings()
    #data = get_manager_ratings_composite()