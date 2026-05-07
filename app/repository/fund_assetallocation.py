import pandas as pd
import numpy as np

from app.utils import *

def get_last_assetallocation(secucode):

    query = """
    select max(report_date) report_date
    from fund_assetallocation
    where secucode = '%s'
    """ % (secucode)

    last_assetallocation = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return last_assetallocation


def get_max_updatetime_for_manager(table_name, secucodes, update_time):
    try:
        query = """
        select min(report_date) report_date
        from {table_name}
        where date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        and secucode in {secucodes}
        and update_time > '{update_time}'
        """.format(table_name=table_name, secucodes=str(tuple(secucodes)).replace(',)', ')'),
               update_time=update_time)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[~data['report_date'].isnull()]
        if not data.empty:
            data = data['report_date'].iloc[0]
        else:
            data = np.nan
        return data
    finally:
        pass


def get_fund_assetallocation_by_manager_and_date(manager_code, date):
    try:
        query = """
        select fa.report_date, fa.secucode, fa.asset_type, fa.ratio_asset, fa.ratio_nv, fa.market_value
        from manager_funds mf
        left join fund_assetallocation fa on mf.fund_code = fa.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and fa.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and fa.report_date >= '{date}' and mf.post_name = 1
        
        UNION 
        
        select qa.report_date, qa.secucode, 'QDII' as asset_type, qa.ratio_asset, qa.ratio_nv, qa.market_value
        from manager_funds mf
        left join qdii_assetallocation qa on mf.fund_code = qa.secucode 
        where date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        and qa.report_date between mf.accession_date 
        and if(mf.dimission_date is null, current_date(), mf.dimission_date)
        and mf.manager_code = {manager_code}
        and qa.report_date >= '{date}' and mf.post_name = 1
        """.format(manager_code=manager_code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_equity_assetallocations(secucodes, date):
    try:
        query = """
        select secucode, report_date, ratio_nv equity_ratio
        from fund_assetallocation
        where secucode in %s 
        and report_date >= '%s'
        and asset_type_code = 10020
        """ % (str(tuple(secucodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'report_date'])
        return data
    finally:
        pass


def get_stock_ratio_by_date(secucode, date):
    try:
        query = """
        select secucode, report_date, ratio_nv equity_ratio
        from fund_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from fund_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 10020
        
        union
        
        select secucode, report_date, ratio_nv equity_ratio
        from qdii_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from qdii_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 10
        """ % (secucode, secucode, date, secucode, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['report_date']==data['report_date'].max()]
        return data
    finally:
        pass


def get_bond_ratio_by_date(secucode, date):
    try:
        query = """
        select secucode, report_date, ratio_nv equity_ratio
        from fund_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from fund_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 10010

        union

        select secucode, report_date, ratio_nv equity_ratio
        from qdii_assetallocation
        where secucode = '%s'
        and report_date = (select max(report_date) from qdii_assetallocation where secucode = '%s'
        and report_date <= '%s')
        and asset_type_code = 30
        """ % (secucode, secucode, date, secucode, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['report_date'] == data['report_date'].max()]
        return data
    finally:
        pass


def get_stock_and_bond_ratio_by_date(secucode, date):
    try:
        query = """
        select asset_type_code,asset_type,avg(ratio_nv) as avg_ratio
        FROM fund_assetallocation 
        WHERE secucode = '%s'  
        and report_date >= '%s'
        AND asset_type_code IN (10020,10010)
        group by asset_type_code,asset_type
        
        union all
        
        select asset_type_code,asset_type,avg(ratio_nv) as avg_ratio
        FROM qdii_assetallocation 
        WHERE secucode = '%s'  
        and report_date >= '%s'
        AND asset_type_code IN (10,30)
        group by asset_type_code,asset_type
        
        """ % (secucode, date, secucode, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
