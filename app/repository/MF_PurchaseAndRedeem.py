import pandas as pd
from app.utils import *


def get_purchase_status(fund_codes):
    try:
        result = pd.DataFrame()
        for fund_code in fund_codes:
            query = """select InnerCode, ApplyingType, RedeemType from MF_PurchaseAndRedeem
            where InnerCode = %s order by EndDate desc limit 1""" % fund_code
            temp = pd.read_sql(query, DbUtil.get_conn('jydb'))
            result = result.append(temp)
        return result
    finally:
        pass


def get_purchaseandredeem_updated_dates(innercodes, date):
    try:
        query = """
        select  EndDate end_date, RedeemType redeem_type, ApplyingType applying_type, 
    LargeApplyingMax large_applying_max, IfInsideTrade if_inside_trade from  MF_PurchaseAndRedeem        
        where InnerCode in %s
        and EndDate > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_mf_purchaseandredeem_updatetime(secucode):
    query = """
            select max(end_date) end_date
            from mf_purchaseandredeem where secucode = '{}'
            """.format(secucode)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    max_updatetime = str(max_updatetime['end_date'].tolist()[0])
    if max_updatetime == 'None':
        max_updatetime = '1998-1-1'
    return max_updatetime


def get_purchase_status_by_date(fund_codes, end_date):
    try:
        result = pd.DataFrame()
        for fund_code in fund_codes:
            query = """select InnerCode, ApplyingType, RedeemType from MF_PurchaseAndRedeem
            where InnerCode = %s and EndDate <= '%s' order by EndDate desc limit 1""" % (fund_code, end_date)
            temp = pd.read_sql(query, DbUtil.get_conn('jydb'))
            result = result.append(temp)
        return result
    finally:
        pass