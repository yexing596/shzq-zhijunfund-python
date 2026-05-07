# -*- coding: utf-8 -*-
"""
Created on Mon Nov  9 16:02:01 2020

@author: shau
"""
import pandas as pd
from app.repository.fund_hist_type import get_maincode_hist_types
from app.utils import *
from app.common.log import logger


"""
fund_stock_valuation_new

Major differences with fund_stock_valuation:
1. only quarterly/semi-anually data are stored;
2. stock valuation data are the latest w.r.t. keystock/stockdetail disclosure date (report_date);
   (hence, the column of 'calc_date' is not needed)
3. data source is changed to funddata.
"""


def fund_valuation(semi=False, **kwargs):
    """
    data_type: 0 for keystock, 1 for stockdetail
    """

    """
    1. fund positions
    """
    db = 'fund_stockdetail' if semi else 'fund_keystock'

    current_date = kwargs.get('date', pd.to_datetime('today').strftime("%Y-%m-%d"))
    if semi:
        start_date = (pd.to_datetime(current_date) - pd.offsets.DateOffset(months=10)).strftime("%Y-%m-%d")
    else:
        start_date = (pd.to_datetime(current_date) - pd.offsets.DateOffset(months=5)).strftime("%Y-%m-%d")

    query = f"""
            select distinct fk.secucode, fk.stock_code, fk.ratio_nv, fk.report_date
            from {db} fk join fund_information fi on fk.secucode = fi.SecuCode
            where fk.report_date >= '{start_date}'
            and fk.report_date <= '{current_date}'
            and fi.StartDate <= '{current_date}'
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        return
    # select latest date for each
    data = data.merge(data.groupby('secucode')['report_date'].max().reset_index())
    logger.info(data)
    """
    2. fund valuation
    """
    # weight is scaled up to 100%
    data['weight'] = data['ratio_nv'] / data.groupby('secucode')['ratio_nv'].transform('sum')
    stock_list = data['stock_code'].dropna().unique().tolist()

    query = f"""
            select distinct secucode as stock_code, tradingday, pe as pe_ttm, pb, psttm as ps_ttm
            from stock_valuation
            where tradingday >= '{start_date}'
            and tradingday <= '{current_date}'
            and secucode in {str(tuple(stock_list)).replace(',)', ')')}
            """
    data_v = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    # select the latest date for each stock within each fund (process in chunks to ease memory load)
    res = pd.DataFrame()
    fund_list = data['secucode'].unique().tolist()
    chunk_size = 50
    for i in range(10000):
        tmp = data[data['secucode'].isin(fund_list[i * chunk_size: (i+1) * chunk_size])].merge(data_v)
        if tmp.empty:
            break
        tmp = tmp[tmp['tradingday'] <= tmp['report_date']]
        tmp = tmp.merge(tmp.groupby(['secucode', 'stock_code'])['tradingday'].max().reset_index())
        tmp = tmp.drop(columns={'tradingday'})
        res = pd.concat([res, tmp], ignore_index=True)
    logger.info(res)
    res['pe_ttm'] *= res['weight']
    res['pb'] *= res['weight']
    res['ps_ttm'] *= res['weight']
    # note: each secucode has only one unique (latest) report_date
    res = res.groupby(['secucode', 'report_date']).agg({'pe_ttm': 'sum', 'pb': 'sum', 'ps_ttm': 'sum'}).reset_index()
    res['port_type'] = int(semi)
    resc = res.copy()
    resc['report_date'] = resc['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    report_dates = resc['report_date'].unique().tolist()

    DbHandleUtil.save('fund_stock_valuation', res, 'zhijunfund',
                          ext_sql="""delete from fund_stock_valuation 
                                             where port_type = {} and report_date in {}
                                             """.format(int(semi), str(tuple(report_dates)).replace(',)', ')')),
                      del_data=False)

    mean = calculate_fund_valuation_mean(res)
    mean['report_date'] = mean['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
    report_datec = mean['report_date'].unique().tolist()
    logger.info(report_datec)
    DbHandleUtil.save('fund_valuation_mean', mean, 'zhijunfund',
                          ext_sql="""delete from fund_valuation_mean
                                             where port_type = {} and report_date in {}
                                             """.format(int(semi), str(tuple(report_datec)).replace(',)', ')')),
                      del_data=False)

    pass


def calculate_fund_valuation_mean(df):
    secucodes = df['secucode'].unique().tolist()
    query = """
        select SecuCode secucode, MainCode maincode, main_secucode
        from fund_information
        where SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.merge(data, on='secucode', how='left')
    df = df[df['secucode'] == df['main_secucode']]
    df = df.sort_values(by=['report_date'])
    maincodes = df['maincode'].unique().tolist()
    fund_types = get_maincode_hist_types(maincodes)
    fund_types = fund_types.sort_values(by='start_date')
    df = pd.merge_asof(df, fund_types, by='maincode',
                        left_on='report_date', right_on='start_date',
                        direction='backward')
    mean = df.groupby(['report_date', 'fund_type', 'port_type']).mean().reset_index()
    return mean

# this is a light-weight task, and is recommended to run weekly
def fund_valuation_weekly(*args, init=False):
    # args could only contain one element: "params" (dict/JSON) from xxljob
    if args:
        init = args[0].get('init', False)

    if init:
        date = (pd.to_datetime('today') - pd.offsets.QuarterEnd(0)).strftime("%Y-%m-%d")
        for _ in range(500):  # Note: earliest record in fund_keystock / stockdetail is 1998-06-30
            date = (pd.to_datetime(date) - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
            if date < '1998-06-30':  # Note: comparing strings
                break
            try:
                flag = 'top-10 stocks'
                fund_valuation(semi=False, date=date)
                if date[5:7] in ['06', '12']:
                    flag = 'all stocks'
                    fund_valuation(semi=True, date=date)
            except Exception as e:
                logger.error(f"fund_valuation() ({flag}, {date}) failed: {e}")
                continue
    else:
        try:
            flag = 'top-10 stocks'
            fund_valuation(semi=False)
            flag = 'all stocks'
            fund_valuation(semi=True)
        except Exception as e:
            logger.error(f"fund_valuation() ({flag}) failed: {e}")
    pass

def sync_hist_fund_valuation_weekly():
    fund_valuation_weekly(init=True)

if __name__ == '__main__':
    sync_hist_fund_valuation_weekly()
