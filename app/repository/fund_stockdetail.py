import pandas as pd
import numpy as np

from app.utils import *

def get_last_stockdetail(secucode):

    query = """
    select report_date, stock_code, shares
    from fund_stockdetail
    where secucode = '%s'
    and report_date = (
    select max(report_date)
    from fund_stockdetail
    where secucode = '%s')
    """ % (secucode, secucode)

    last_stockdetail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_stockdetail


def get_funds_stock_details(secucodes, start_date, end_date):

    query = """
    SELECT secucode, report_date, stock_code, shares, market_value, ratio_nv, stock_abbr
    FROM fund_stockdetail
    WHERE secucode in %s
    AND report_date >= '%s' AND report_date <= '%s'
    """ % (str(tuple(secucodes)).replace(',)', ')'), start_date, end_date)
    stock_detail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return stock_detail


def get_funds_stock_details_all_dates(secucodes):

    query = """
    SELECT secucode, report_date, stock_code, shares, market_value, ratio_nv, stock_abbr
    FROM fund_stockdetail
    WHERE secucode in %s
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    stock_detail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return stock_detail


def get_fund_stockdetail_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fs.report_date, fs.secucode, fs.stock_code, fs.stock_abbr, fs.shares, fs.shares_change,
        fs.changes, fs.ratio_nv, fs.market_value, fs.industry
        from manager_funds mf
        left join fund_stockdetail fs on mf.fund_code = fs.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fs.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fs.report_date >= '{date}' 

        union 

        select qs.report_date, qs.secucode, qs.stock_code, qs.stock_abbr, qs.shares, qs.shares_change,
        qs.changes, qs.ratio_nv, qs.market_value, qs.industry
        from manager_funds mf
        left join qdii_stockdetail qs on mf.fund_code = qs.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and qs.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and qs.report_date >= '{date}' 
        """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data
    finally:
        pass



def get_fund_stockdetails_by_date(secucodes, date):

    query = """
    SELECT secucode, stock_innercode, report_date, stock_code, ratio_nv
    FROM fund_stockdetail
    WHERE secucode in %s
    AND report_date = '%s' 
    """ % (str(tuple(secucodes)).replace(',)', ')'), date)
    stock_detail = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return stock_detail


def read_fund_stock(code_list, date, report_type, if_init=False):
    # note: outdated records (earlier than one year before the quarter end of the specified date) are excluded
    assert (report_type in [0, 1]), "report_type only takes 1 or 0"
    if report_type == 1:
        tbl = 'fund_stockdetail'
    else:
        tbl = 'fund_keystock'

    if if_init:
        sub = "and report_date >= '2012-12-31'"  # note this setting is specifically for fund_industryallocation_zz
    else:
        sub = f"""
                and report_date > (  -- Note: >, not >=
                                select makedate(year('{date}') - 1, 1) 
                                + interval quarter('{date}') quarter 
                                - interval 1 day
                                    )
               """

    query = f"""
            select distinct secucode fund_code, report_date, stock_code, 
                            market_value, ratio_nv
            from zhijunfund.{tbl}
            where secucode in {str(tuple(code_list)).replace(',)', ')')}
            and report_date <= '{date}'
            {sub}
            """
    data = pd.read_sql(query, DbUtil.get_conn())

    if if_init:
        pass
    else:
        # select only the latest records for each fund
        data = data.groupby('fund_code').apply(lambda x: x[x['report_date'] == x['report_date'].max()]) \
            .reset_index(drop=True)
    return data


def read_fund_stockdetails(fund_code, current_date):
    query = f"""
            select distinct report_date, stock_code, 
                            stock_abbr, shares
            from zhijunfund.fund_stockdetail
            where secucode = '{fund_code}'
            and report_date <= '{current_date}'
            """
    data_all = pd.read_sql(query, DbUtil.get_conn())
    return data_all


def get_fund_stockdetail_by_code_and_date(secucode, date):
    query = """
    select stock_code, report_date, ratio_nv
    from fund_stockdetail
    where secucode = '%s'
    and report_date = '%s'
    """ % (secucode, date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_stockdetail_by_one_date(date):
    query = """
    select secucode, report_date, stock_code, ratio_nv
    from fund_stockdetail
    where report_date = '%s'
    """ % (date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_stockdetail_since_one_date(date):
    try:
        query = """
        select secucode, report_date, stock_code, ratio_nv
        from fund_stockdetail
        where report_date >= '{date}'
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
        """.format(date=date)

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass



