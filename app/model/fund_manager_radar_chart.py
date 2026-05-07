# -*- coding: utf-8 -*-
"""
Created on Fri Mar  5 16:02:01 2021
For fund fixed income style box
@author: shau
"""
from __future__ import division
import pandas as pd
import numpy as np
from app.utils import *
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.model import manager_platform_port as mpp
import pandas.tseries.offsets as offsets
from app.common.log import logger


# Run monthly (before fund_manager_radar_chart.monthly_run())
def save_manager_industry_change():
    """
    This is specifically for manager radar chart.
    All managers dubbed type1 (stock) or type2 (bond)
    will have their past 3 years' & 5 years' records of weight changes
    in industry(stock)/bond type saved.
    """

    # read the list of managers dubbed type1 and type2
    query = """
            select distinct PersonalCode
            from zhijunfund.fund_manager_type_topsis
            where manager_type in (1, 2)
            and TradingDay=
            (
            select max(TradingDay)
            from zhijunfund.fund_manager_type_topsis
            where manager_type in (1, 2)
            )
            """
    manager_list = pd.read_sql(query, DbUtil.get_conn())
    manager_list = manager_list['PersonalCode'].tolist()

    def _read_manager_industry_change_raw(personal_code):
        # note: there wouldn't be records on 1-year industry change
        res = pd.DataFrame()
        logger.info(personal_code)
        for i in [3, 5]:
            end_date = (pd.to_datetime('today') - offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
            start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(i * 4)).strftime("%Y-%m-%d")

            # zz for zhongzheng stock classification
            data_stock = mpp.industry_distribution_change(personal_code, start_date, end_date, 'zz')
            try:
                # only the latest 6 records for stocks
                data_stock = data_stock.sort_values('ReportDate', ascending=True).tail(6)
                data_stock = data_stock.set_index('ReportDate').stack().reset_index(name='ratio')
                data_stock = data_stock.rename(columns={'Industry': 'industry'})
                data_stock['if_stock'] = 1
            except:
                data_stock = pd.DataFrame()

            data_bond = mpp.bond_distribution_changes(personal_code, start_date, end_date, 'kind')
            try:
                # only the latest 12 records for bonds (quarterly reports)
                data_bond = data_bond.sort_values('ReportDate', ascending=True).tail(12)
                data_bond = data_bond.set_index('ReportDate').stack().reset_index(name='ratio')
                data_bond = data_bond.rename(columns={'BondType': 'industry'})
                data_bond['if_stock'] = 0
            except:
                data_bond = pd.DataFrame()

            data = data_stock.append(data_bond)
            data['period'] = i
            res = res.append(data)

        res['PersonalCode'] = personal_code

        return res

    with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
        temp = list(executor.map(_read_manager_industry_change_raw, manager_list))

    result = pd.concat([df for df in temp])
    DbHandleUtil.save('fund_manager_industry_change', result)

    pass


def _read_manager_topsis_indicators(period):
    # get the latest date of fund manager rating
    query = """
            select max(EndDate) as date
            from SHZQ_FundManagerCompositeIndex
            where PeriodSize in (36, 60)
            and date_format(EndDate, '%c-%e') in ('03-31','06-30','09-30','12-31') 
            """
    data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    end_date = data['date'].iloc[0]

    # get indicator values from sub-class manager indice
    query = """
            select distinct miv.PersonalCode, miv.Name, miv.TradingDay,
                            miv.ex_annual_return, miv.maximum_drawdown,
                            miv.sharpe, miv.down_std, miv.period, miv.manager_type, 
                            mit.size
            from zhijunfund.fund_manager_indicators_value miv
            inner join
            zhijunfund.fund_manager_index_topsis mit
            on mit.PersonalCode=miv.PersonalCode
            and mit.manager_type=miv.manager_type
            where miv.period={period}
            and miv.TradingDay='{date}'
            and mit.TradingDay=
                (
                select max(TradingDay)
                from zhijunfund.fund_manager_index_topsis
                where TradingDay<='{date}'
                )
            """.format(period=period, date=end_date)
    data = pd.read_sql(query, DbUtil.get_conn())
    data = data.dropna()

    return data


def _get_manager_industry_change(period):
    def _read_manager_industry_change(period):
        """
        It is designed to always return the latest records.
        A replica of period=3 will be used for period=1 for compatibility.
        """
        if period == 1:
            period = 3

        query = """
                select distinct PersonalCode, ReportDate,
                                industry, ratio, if_stock
                from zhijunfund.fund_manager_industry_change
                where period=%s
                order by PersonalCode asc, ReportDate asc
                """ % (period)
        data = pd.read_sql(query, DbUtil.get_conn())

        query = """
        select max(EndDate) as date
        from SHZQ_FundManagerCompositeIndex
        where PeriodSize in (36, 60)
        and date_format(EndDate, '%c-%e') in ('03-31','06-30','09-30','12-31') 
        """
        max_date = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        max_date = max_date['date'].iloc[0]
        query = """
                select distinct PersonalCode, manager_type
                from fund_manager_type_topsis
                where manager_type in (1, 2)
                and DATE_FORMAT(TradingDay,'%Y-%m')= '{date}'
                """.format(date=max_date.strftime('%Y-%m'))
        data_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        # match industry data in accordance with manager_type,
        # s.t. for stock managers, only stock industry changes are calculated,
        # and for bond managers, only bond class changes are calculated.
        data = data.merge(data_type, on='PersonalCode', how='left')
        data = data.query("(if_stock==1 and manager_type==1) or (if_stock==0 and manager_type==2)")

        return data

    data = _read_manager_industry_change(period)
    logger.info(data.head())
    # Note: manager-industry pairs with records only on one date will have NaNs,
    # because of a denominator of zero;
    # the corresponding warning can be safely ignored,
    # and the NaNs will be dropped.
    res = data.groupby(['PersonalCode', 'industry']) \
        .apply(lambda x: x['ratio'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
        .rename('delta').reset_index()
    res = res.dropna()

    res = res.groupby('PersonalCode')['delta'].sum().reset_index()

    res = res.sort_values('delta', ascending=False).reset_index(drop=True)
    res['delta_percentile'] = res.index
    res['delta_percentile'] /= res.shape[0]
    res = res[['PersonalCode', 'delta_percentile']]

    return res


def get_manager_radar_chart(period):
    data = _read_manager_topsis_indicators(period)
    if data.empty:
        return

    # get relative weights of sub-classes for a given manager
    data['weight'] = data['size'].groupby(data['PersonalCode']).apply(lambda x: x / x.sum())

    for i in ['sharpe', 'down_std', 'ex_annual_return', 'maximum_drawdown']:
        if i in ['sharpe', 'ex_annual_return']:
            data = data.sort_values(['manager_type', i], ascending=True).groupby('manager_type') \
                .apply(lambda x: x.reset_index(drop=True))
        elif i in ['down_std', 'maximum_drawdown']:
            data = data.sort_values(['manager_type', i], ascending=False).groupby('manager_type') \
                .apply(lambda x: x.reset_index(drop=True))

        data.index.names = ['manager_type_tbd', 'rank']
        data = data.reset_index().drop(columns=['manager_type_tbd'])
        # note the definition of percentile: e.g. 0.99 refers to the top 1%
        data[i + '_percentile'] = data['rank'].groupby(data['manager_type']).apply(lambda x: x / x.shape[0])
        data = data.drop(columns=['rank', i])
        # get weighted percentile
        data[i + '_percentile'] = data[i + '_percentile'] * data['weight']

    data = data.drop(columns=['Name', 'manager_type', 'size', 'weight'])

    data = data.groupby('PersonalCode').agg({
        'TradingDay': 'first', 'period': 'first',
        'sharpe_percentile': 'sum',
        'down_std_percentile': 'sum',
        'ex_annual_return_percentile': 'sum',
        'maximum_drawdown_percentile': 'sum'}).reset_index()

    # add delta_percentile for 'hang ye wen ding xing'
    res = _get_manager_industry_change(period)
    # Note: because get_manager_industry_change() automatically chooses
    # either stock or bond industry/type changes for each manager
    # in accordance to fund_manager_type_topsis, non-stock/bond managers
    # will not have delta_percentile.
    data = data.merge(res, on='PersonalCode', how='left')
    data = data.dropna()

    return data


# should be run after fundrating-python.cal_indicators_year.monthly_run()
# and save_manager_industry_change()
def monthly_run():
    for i in [1, 3, 5]:
        data = get_manager_radar_chart(i)

        DbHandleUtil.save('fund_manager_radar_chart', data)


if __name__ == '__main__':
    #mic = _get_manager_industry_change(3)
    pass
