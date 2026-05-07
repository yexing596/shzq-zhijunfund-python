import pandas as pd
import datetime as dt
from app.repository.fund_hist_type import get_maincode_hist_types, get_funds_type_by_date
from app.utils import *
from app.common.log import logger

"""
mf_turnover_new

Major differences with mf_turnover:
1. turnover is defined as per shzq;
2. data source is changed to funddata.

Turnover here is defined as per the request of shzq.
Note: 
1. only semi-annual dates are included;
2. if date is YYYY-12-31, then type is dependent on semi; if date is YYYY-06-30, then type is always semi=True;
3. funds must have all relevant quarter-end records to be included
"""


def fund_turnover(semi=True, **kwargs):
    """
    semi: if True, takes half-year trading volume and average of 2 quarterly market values
    """
    # get the last semi-annual date
    last_semi_date = kwargs.get('date', pd.to_datetime('today').strftime("%Y-%m-%d"))
    last_semi_date = pd.date_range(start='1990-12-31', end=last_semi_date, freq='6M')[-1].strftime("%Y-%m-%d")

    if not semi and last_semi_date[5: 7] != '12':
        print("semi=False is only applicable for year-end dates")
        return

    """
    1. fund equity holdings
    """
    if semi:
        report_dates = pd.date_range(start='1990-12-31', end=last_semi_date, freq='3M')[-2:].strftime(
            "%Y-%m-%d").tolist()
    else:
        report_dates = pd.date_range(start='1990-12-31', end=last_semi_date, freq='3M')[-4:].strftime(
            "%Y-%m-%d").tolist()

    query = f"""
            select distinct fa.secucode, fi.maincode, fa.report_date, fa.market_value, fa.asset_type_code
            from fund_assetallocation fa
            inner join
            fund_information fi
            on fa.secucode = fi.secucode
            where fa.report_date in {str(tuple(report_dates))}

            union

            select distinct qa.secucode, fi.maincode, qa.report_date, qa.market_value, qa.asset_type_code
            from qdii_assetallocation qa
            inner join
            fund_information fi
            on qa.secucode = fi.secucode
            where qa.report_date in {str(tuple(report_dates))}
            """
    data_equity = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data_equity.empty:
        return
    data_equity['market_value'].fillna(0, inplace=True)
    date_num = data_equity.groupby('maincode')['report_date'].apply(lambda x: len(x.drop_duplicates())).reset_index()
    date_num = date_num.rename(columns={'report_date': 'date_num'})
    data_equity = data_equity.sort_values(by='report_date')
    # keep only funds with all relevant quarter-end dates
    fund_list = data_equity[['secucode', 'report_date']].drop_duplicates().groupby('secucode').count()
    fund_list = fund_list[fund_list == len(report_dates)].index.tolist()
    fund_types = get_maincode_hist_types(fund_list)
    fund_types = fund_types.sort_values(by='start_date')
    data_equity = pd.merge_asof(data_equity, fund_types, by='maincode',
                                left_on='report_date', right_on='start_date',
                                direction='backward')
    data_equity = data_equity.drop(['start_date'], axis=1)
    data_equity.loc[(data_equity['fund_type'].isin(['标准指数股票基金', '增强指数股票基金']))
                    & (data_equity['asset_type_code'] == 10015), 'asset_type_code'] = 10020
    data_equity.loc[data_equity['asset_type_code'] == 10, 'asset_type_code'] = 10020
    data_equity = data_equity[data_equity['asset_type_code'] == 10020].drop(columns='asset_type_code')
    data_equity = data_equity[data_equity['secucode'].isin(fund_list)]
    data_equity = data_equity.drop_duplicates(subset=['maincode', 'report_date', 'market_value'])
    data_equity = data_equity.groupby('maincode')['market_value'].sum().reset_index()
    data_equity = data_equity.merge(date_num, on='maincode', how='left')
    data_equity['market_value'] = data_equity['market_value'] / data_equity['date_num']
    data_equity = data_equity.drop('date_num', axis=1)
    """
    2. fund trading volume
    """
    # if semi=False but date is year-end, need to subtract first half-year trading volume from year-end value
    if semi and report_dates[-1][5: 7] == '12':
        # query = f"""
        #     select distinct fa.MainCode maincode, ft.ReportDate as report_date_prev,
        #                     ft.BuyingCost as buying_cost_prev,
        #                     ft.SellingIncome as selling_income_prev
        #     from MF_FundTradeInfo ft
        #     join MF_FundArchives fa
        #     on fa.InnerCode = ft.InnerCode
        #     where ft.ReportDate = '{(pd.to_datetime(report_dates[-1]) - pd.offsets.QuarterEnd(2)).strftime("%Y-%m-%d")}'
        #     """
        query = f"""
        select maincode, report_date report_date_prev, buying_cost buying_cost_prev, selling_income selling_income_prev
        from mf_fundtradeinfo
        where report_date = '{(pd.to_datetime(report_dates[-1]) - pd.offsets.QuarterEnd(2)).strftime("%Y-%m-%d")}'
        """
        data_trade_prev = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # data_trade_prev['maincode'] = data_trade_prev['maincode'].str[0:6]
        if data_trade_prev.empty:
            return
        data_trade_prev.fillna({'buying_cost_prev': 0, 'selling_income_prev': 0}, inplace=True)
        # query = f"""
        #     select distinct fa.MainCode maincode, ft.ReportDate as report_date, ft.BuyingCost buying_cost,
        #     ft.SellingIncome selling_income
        #     from MF_FundTradeInfo ft
        #     join MF_FundArchives fa
        #     on ft.InnerCode = fa.InnerCode
        #     where ft.ReportDate = '{report_dates[-1]}'
        #     """
        query = f"""
        select maincode, report_date, buying_cost, selling_income
        from mf_fundtradeinfo
        where report_date = '{report_dates[-1]}'
        """
        data_trade = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # data_trade['maincode'] = data_trade['maincode'].str[0:6]
        data_trade.fillna({'buying_cost': 0, 'selling_income': 0}, inplace=True)

        # subtract first half-year volume
        # Note: funds with only one record are abandoned, as the second half-year volume cannot be determined
        data_trade = data_trade.merge(data_trade_prev, on='maincode', how='left')
        data_trade.fillna({'buying_cost_prev': 0, 'selling_income_prev': 0}, inplace=True)
        data_trade['buying_cost_after'] = data_trade['buying_cost'] - data_trade['buying_cost_prev']
        data_trade['selling_income_after'] = data_trade['selling_income'] - data_trade['selling_income_prev']
        data_trade.loc[data_trade['buying_cost_after'] < 0, 'buying_cost_after'] = data_trade['buying_cost']
        data_trade.loc[data_trade['selling_income_after'] < 0, 'selling_income_after'] = data_trade['selling_income']
        data_trade = data_trade.drop(['buying_cost', 'selling_income'], axis=1)
        data_trade = data_trade.rename(
            columns={'buying_cost_after': 'buying_cost', 'selling_income_after': 'selling_income'})
        data_trade = data_trade[['maincode', 'report_date', 'buying_cost', 'selling_income']]

    else:
        # query = f"""
        #         select distinct fa.MainCode maincode, ft.ReportDate as report_date, ft.BuyingCost buying_cost,
        #         ft.SellingIncome selling_income
        #         from MF_FundTradeInfo ft
        #         join MF_FundArchives fa
        #         on ft.InnerCode = fa.InnerCode
        #         where ft.ReportDate = '{report_dates[-1]}'
        #         """
        query = f"""
        select maincode, report_date, buying_cost, selling_income
        from mf_fundtradeinfo
        where report_date = '{report_dates[-1]}'
        """
        data_trade = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # data_trade['maincode'] = data_trade['maincode'].str[0:6]
        if data_trade.empty:
            return
        data_trade.fillna({'buying_cost': 0, 'selling_income': 0}, inplace=True)

    # take the larger of buying_cost and selling_income
    data_trade['trade_max'] = data_trade[['buying_cost', 'selling_income']].max(axis=1)
    data_trade = data_trade.drop(columns={'buying_cost', 'selling_income'})
    # data_trade = data_trade[data_trade['trade_max'] > 0]  # sanity check

    res = data_equity.merge(data_trade)
    res['turnover'] = res['trade_max'] / res['market_value']
    res = res[['maincode', 'report_date', 'turnover']]

    codes = res['maincode'].unique().tolist()

    if not semi:
        res = modify_turnover_year_end(codes, res, report_dates[-1])
    # else:
    #     res2 = modify_turnover_mid_year(codes, res, report_dates[-1])
    res = calculate_turnover_ranking(codes, res, semi)
    res['report_dated'] = res['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    report_datess = res['report_dated'].tolist()
    res = res.drop(['report_dated'], axis=1)
    logger.info(res['data_type'].unique().tolist())
    DbHandleUtil.save('mf_turnover', res, 'zhijunfund')
    res_mean = res.groupby(['fund_type', 'report_date', 'data_type'])['turnover'].mean().reset_index()
    res_mean['report_date'] = res_mean['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    report_dates = res_mean['report_date'].tolist()
    logger.info(res_mean)
    DbHandleUtil.save('fund_turnover_mean', res_mean, 'zhijunfund')
    if semi and report_dates[-1][5: 7] == '06':
        res['semi_year'] = res['report_date'].dt.year
        res['semi_month'] = res['report_date'].dt.month
        res.loc[res['semi_month'] == 6,
                'report_date'] = res['semi_year'].apply(lambda x: dt.datetime(x, 12, 31))
        res.loc[res['semi_month'] == 6,
                'turnover'] = 2 * res['turnover']
        res = res.drop(['semi_year', 'semi_month'], axis=1)
        res['data_type'] = 0
        res['report_dated'] = res['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
        report_datesc = res['report_dated'].tolist()
        res = res.drop(['report_dated'], axis=1)
        DbHandleUtil.save('mf_turnover', res, 'zhijunfund')
        res_mean = res.groupby(['fund_type', 'report_date', 'data_type'])['turnover'].mean().reset_index()
        if res_mean['report_date'].tolist():
            res_mean['report_date'] = res_mean['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
            report_datec = res_mean['report_date'].tolist()
            DbHandleUtil.save('fund_turnover_mean', res_mean, 'zhijunfund')
    pass


def calculate_turnover_ranking(codes, res, semi):
    fund_types = get_maincode_hist_types(codes)

    fund_types = fund_types.sort_values(by='start_date')
    res = pd.merge_asof(res, fund_types, by='maincode',
                        left_on='report_date', right_on='start_date',
                        direction='backward')
    res = res.drop(['start_date'], axis=1)

    res['data_type'] = int(semi)
    res['rank_num'] = res.groupby(['fund_type', 'report_date', 'data_type'])['turnover'].rank(method='min',
                                                                                              ascending=True)
    rank_all_num = res.groupby(['fund_type', 'report_date', 'data_type'])['turnover'].apply(
        lambda x: x.dropna().count()).reset_index()
    rank_all_num = rank_all_num.rename(columns={'turnover': 'rank_all_num'})
    res = res.merge(rank_all_num, on=['fund_type', 'report_date', 'data_type'], how='left')
    return res


def modify_turnover_year_end(codes, res, date):
    query = """
    select mt.maincode, mt.turnover as whole_turnover, md.whole_min_date
    from mf_turnover mt join (
    select maincode, min(report_date) whole_min_date
    from mf_turnover
    where maincode in %s 
    and data_type = 0
    group by maincode) md
    on mt.maincode = md.maincode 
    and mt.report_date = md.whole_min_date
    where mt.data_type = 0
    """ % (str(tuple(codes)).replace(',)', ')'))
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # if data1.empty:
    #     data1 = res.copy()
    #     data1 = data1.rename(columns={'turnover': 'whole_turnover', 'report_date': 'whole_min_date'})

    query = """
    select mt.maincode, mt.turnover as semi_turnover, md.semi_min_date
    from mf_turnover mt join (
    select maincode, min(report_date) semi_min_date
    from mf_turnover
    where maincode in %s 
    and data_type = 1
    group by maincode) md 
    on mt.maincode = md.maincode 
    and mt.report_date = md.semi_min_date
    where data_type = 1
    """ % (str(tuple(codes)).replace(',)', ')'))
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data2.merge(data1, on='maincode', how='left')
    # 第一次跑会有whole_min_date为NaT情况，导致全年的数据用的初始值
    data['whole_min_date'] = data['whole_min_date'].fillna(data['semi_min_date'])
    data = data[data['whole_min_date'] == date]
    data.loc[data['whole_min_date'] == data['semi_min_date'], 'whole_turnover'] = 2 * data['semi_turnover']
    data = data[['maincode', 'whole_min_date', 'whole_turnover']]
    data_min = data.rename(columns={'whole_min_date': 'report_date', 'whole_turnover': 'turnover'})
    # data_min = data_min[data_min['report_date'] == date]
    code_list = data_min['maincode'].unique().tolist()
    logger.info('number to modify on %s: %s' % (date, len(code_list)))
    res = res[~res['maincode'].isin(code_list)]
    res = res.append(data_min)
    res = res.reset_index(level=0, drop=True)

    return res


def modify_turnover_mid_year(codes, res, date):
    query = """
        select mt.maincode, mt.turnover as whole_turnover, md.whole_max_date
        from mf_turnover mt join (
        select maincode, max(report_date) whole_max_date
        from mf_turnover
        where maincode in %s 
        and data_type = 0
        group by maincode) md
        on mt.maincode = md.maincode 
        and mt.report_date = md.whole_max_date
        where mt.data_type = 0
        """ % (str(tuple(codes)).replace(',)', ')'))
    data3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data3.empty:
        data3 = res.copy()
        data3 = data3.rename(columns={'turnover': 'whole_turnover', 'report_date': 'whole_max_date'})

    query = """
        select mt.maincode, mt.turnover as semi_turnover, md.semi_max_date
        from mf_turnover mt join (
        select maincode, max(report_date) semi_max_date
        from mf_turnover
        where maincode in %s 
        and data_type = 1
        group by maincode) md 
        on mt.maincode = md.maincode 
        and mt.report_date = md.semi_max_date
        where data_type = 1
        """ % (str(tuple(codes)).replace(',)', ')'))
    data4 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data4.merge(data3, on='maincode', how='left')
    data['semi_year'] = data['semi_max_date'].dt.year
    data['semi_month'] = data['semi_max_date'].dt.month
    data.loc[(data['semi_month'] == 6) & (data['semi_max_date'] > data['whole_max_date']),
             'whole_max_date'] = data['semi_year'].apply(lambda x: dt.datetime(x, 12, 31))
    data.loc[(data['semi_month'] == 6) & (data['semi_max_date'] > data['whole_max_date']),
             'whole_turnover'] = 2 * data['semi_turnover']

    return data


# this is a light-weight task, and is recommended to run weekly
def fund_turnover_weekly(*args, init=False):
    # args could only contain one element: "params" (dict/JSON) from xxljob
    if args:
        init = args[0].get('init', False)

    if init:
        date = pd.to_datetime('2004-03-31') + pd.offsets.QuarterEnd(0)
        # date = (pd.to_datetime('today') - pd.offsets.QuarterEnd(0)).strftime("%Y-%m-%d")
        for _ in range(500):  # Note: earliest record in fund_tradeinfo is 2008-06-30
            date = pd.to_datetime(date) + pd.offsets.QuarterEnd(1)
            logger.info(date)
            if date > pd.to_datetime('today'):  # Note: comparing strings
                break
            try:
                date = date.strftime("%Y-%m-%d")
                flag = 'half-year'
                fund_turnover(semi=True, date=date)
                if date[5:7] in ['12']:
                    flag = 'whole-year'
                    fund_turnover(semi=False, date=date)
            except Exception as e:
                logger.error(f"fund_turnover() ({flag}, {date}) failed: {e}")
                continue
    else:
        try:
            flag = 'half-year'
            fund_turnover(semi=True)
            flag = 'whole-year'
            fund_turnover(semi=False)
        except Exception as e:
            logger.error(f"fund_turnover() ({flag}) failed: {e}")
    pass


def sync_hist_fund_turnover_weekly():
    fund_turnover_weekly(init=True)


if __name__ == '__main__':
    sync_hist_fund_turnover_weekly()
