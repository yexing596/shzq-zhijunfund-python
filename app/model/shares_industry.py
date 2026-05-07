#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import pandas as pd
from app.utils import *
import numpy as np
from flask import current_app
import polars as pl
from app.common.log import logger



# 港股三级代码，申万的industry_standard = 'sw'，中证港股没有分类
def get_hshares_industry3(codes, industry_standard):
    if industry_standard in ['zz', 'zx']:
        query = """
        select InnerCode, '其他-港股' as IndustryName
        from HK_SecuMain
        where InnerCode in ({InnerCode})
        """.format(InnerCode=','.join(str(code) for code in codes))
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 38
        else:                          # industry_standard == 'zjh':
            standard = 22
        query = """
        SELECT HKIN.InnerCode, HKIC.IndustryCode as Industry3Code, HKIC.IndustryName
        FROM (
        SELECT HKSM.InnerCode, HKEI.IndustryNum
        FROM HK_SecuMain HKSM
        JOIN HK_ExgIndustry HKEI ON HKSM.CompanyCode = HKEI.CompanyCode
        WHERE HKSM.InnerCode in (%s)
        AND HKEI.Standard = %s
        AND HKEI.CancelDate is NULL
        ) HKIN
        JOIN HK_IndustryCategory HKIC
        ON HKIN.IndustryNum = HKIC.IndustryNum
        """ % (",".join(str(i) for i in codes), standard)
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return hshares_industry3


# 一级代码行业名称
def get_industry_name(IndustryCodes, standard):
    query = """
    SELECT IndustryCode, IndustryName
    from HK_IndustryCategory
    where IndustryCode in ('%s')
    and Standard = %s
    """ % ("','".join(str(code) for code in IndustryCodes), standard)
    industry_name = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return industry_name


# 取三级代码，将三级代码转换成一级代码，申万三级代码的前三个字符就是一级代码
def get_hshares_industry(codes, industry_standard):
    hshares_industry3 = get_hshares_industry3(codes, industry_standard)
    if industry_standard in ['sw', 'zjh']:
        if industry_standard == 'sw':
            hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:3] + '000')
            stock_industry = hshares_industry3[hshares_industry3['Industry3Code'] == hshares_industry3['IndustryCode']]
            stock_industry = stock_industry.rename(columns={'IndustryName': 'h_Industry'})[
                ['InnerCode', 'h_Industry']].reset_index(drop=True)
        else:                  # industry_standard == 'zjh'
            standard = 22
            hshares_industry3 = hshares_industry3.rename(columns={'IndustryName': 'Industry3Name'})
            hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:1])
            IndustryCodes = hshares_industry3['IndustryCode'].unique()
            Industries = get_industry_name(IndustryCodes, standard)
            stock_industry = hshares_industry3.merge(Industries, on='IndustryCode', how='left')
            stock_industry = stock_industry[['InnerCode', 'IndustryName']]
            stock_industry = stock_industry.rename(columns={'IndustryName': 'h_Industry'})
    else:       # industry_standard == 'zz':
        stock_industry = hshares_industry3.rename(columns={'IndustryName': 'h_Industry'})
    return stock_industry


#%%
# 科创版行业分类，同样申万有科创版行业分类，中证没有科创版行业分类
def get_kcshares_industry(codes, industry_standard):
    if industry_standard == 'zz':
        query = """
        select InnerCode, '其他-科创板' as kc_Industry
        from SecuMain
        where InnerCode in ({InnerCode})
        and ListedSector = 7
        """.format(InnerCode=",".join(str(i) for i in codes))
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 38
        elif industry_standard == 'zx':
            standard = 37
        else:                             # industry_standard == 'zjh':
            standard = 22
        query = """
        SELECT SM.InnerCode, LCSE.FirstIndustryName as kc_Industry
        FROM SecuMain SM
        JOIN LC_STIBExgIndustry LCSE
        ON SM.CompanyCode = LCSE.CompanyCode
        WHERE SM.InnerCode in (%s)
        AND SM.ListedSector = 7
        AND LCSE.Standard = %s
        AND CancelDate is NULL
        """ % (",".join(str(i) for i in codes), standard)
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return kcshares_industry


#%%
# a股行业分类
def get_astock_industry(codes, industry_standard):
    if industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zjh':
        standard = 22
    elif industry_standard == 'zx':
        standard = 37
    else:            # industry_standard == 'sw'
        standard = 38
    query = """
    SELECT SM.InnerCode, LCEI.FirstIndustryName as Industry
    FROM SecuMain SM
    JOIN LC_ExgIndustry LCEI ON SM.CompanyCode = LCEI.CompanyCode
    WHERE SM.InnerCode in %s
    AND SM.SecuCategory = 1
    AND LCEI.Standard = %s
    AND LCEI.CancelDate is NULL
    """ % (str(tuple(codes)).replace(',)', ')'), standard)
    ashares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return ashares_industry


#%%
# a股中文简称
def get_astock_chinames(codes):
    query = """
    SELECT SecuCode, SecuAbbr
    FROM SecuMain
    WHERE SecuCategory = 1
    AND SecuMarket in (83, 90)
    AND InnerCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    ashares_chinames = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return ashares_chinames


# 港股中文简称
def get_hstock_chinames(codes):
    query = """
    SELECT SecuCode, SecuAbbr
    FROM HK_SecuMain
    WHERE InnerCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    hshares_chinames = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return hshares_chinames


# 科创版中文简称
def get_kcstock_chinames(codes):
    query = """
    SELECT SecuCode, SecuAbbr as ChiNameAbbr
    FROM SecuMain
    WHERE ListedSector = 7
    AND InnerCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    kcshares_chinames = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return kcshares_chinames


#%%
# 债券评级
def get_bond_credit_rating(codes):
    query = """
    SELECT BC.SecuCode, BC.SecuAbbr, CG.CRDate, CG.CRDesc, CG.UpdateTime
    FROM Bond_Code BC
    JOIN Bond_BDCreditGrading CG
    ON BC.MainCode = CG.MainCode
    WHERE BC.InnerCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    bond_credit_rating = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return bond_credit_rating


# 债券简称
def get_bond_chinames(codes):
    query = """
    SELECT SecuCode, SecuAbbr
    FROM Bond_Code
    WHERE SecuCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    bond_chinames = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return bond_chinames


#%%
# 债券种类
def get_bond_natures(bond_codes):
    query = """
    SELECT BC.SecuCode, BC.SecuAbbr, SC.MS as BondNature
    FROM Bond_Code BC
    JOIN CT_SystemConst SC
    ON BC.BondNature = SC.DM
    WHERE BC.SecuCode in %s
    AND SC.LB = 1243
    """ % (str(tuple(bond_codes)).replace(',)', ')'))
    bond_natures = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return bond_natures

def get_astock_and_kcstock_return(codes, start_date, end_date):
    path = current_app.config.get('FILE_SAVE_PATH')
    stock_data = pd.read_parquet(path + 'stock_daily_quote.snappy.parquet')
    stock_data = stock_data[(stock_data['EndDate'] >= start_date) & (stock_data['EndDate'] <= end_date)]

    #astock
    query = """
                select InnerCode, SecuCode code
                from SecuMain
                where InnerCode in ({InnerCode})
                and SecuMarket in (83, 90)
                and SecuCategory = 1
                """.format(InnerCode=','.join(str(code) for code in codes))
    secumain_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    astock_price = stock_data.merge(secumain_data, on='code', how='inner')

    astock_price['a_return'] = astock_price.groupby('InnerCode')['close'].apply(
        lambda close: close / close.shift(1))
    astock_return = astock_price[['InnerCode', 'EndDate', 'a_return']].fillna(1).reset_index(drop=True)

    #kcstock
    query2 = """
                select InnerCode, SecuCode code
                from SecuMain
                where InnerCode in ({InnerCode})
                """.format(InnerCode=','.join(str(code) for code in codes))
    secumain_data2 = pd.read_sql(query2, DbUtil.get_conn('jydb'))

    kcstock_price = stock_data.merge(secumain_data2, on='code', how='inner')

    kcstock_price['kc_return'] = kcstock_price.groupby('InnerCode')['close'].apply(
        lambda close: close / close.shift(1))
    kcstock_return = kcstock_price[['InnerCode', 'EndDate', 'kc_return']].fillna(1)

    return astock_return, kcstock_return

def get_astock_return(codes, start_date, end_date):
    path = current_app.config.get('FILE_SAVE_PATH')
    stock_data = pd.read_parquet(path + 'stock_daily_quote.snappy.parquet')
    query = """
            select InnerCode, SecuCode code
            from SecuMain
            where InnerCode in ({InnerCode})
            and SecuMarket in (83, 90)
            and SecuCategory = 1
            """.format(InnerCode=','.join(str(code) for code in codes))
    secumain_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    stock_data = stock_data[(stock_data['EndDate'] >= start_date) & (stock_data['EndDate'] <= end_date)]
    astock_price = stock_data.merge(secumain_data, on='code', how='inner')
    #astock_price = astock_price[(astock_price['EndDate'] >= start_date) & (astock_price['EndDate'] <= end_date)]

    # query = """
    # select SM.InnerCode, stock_price.date as EndDate, stock_price.close
    # from zhijunfund.stock_daily_quote stock_price
    # left join SecuMain SM
    # on stock_price.code = SM.SecuCode
    # where SM.InnerCode in ({InnerCode})
    # and SM.SecuMarket in (83, 90)
    # and SM.SecuCategory = 1
    # and stock_price.date >= '{start_date}'
    # and stock_price.date <= '{end_date}'
    # order by SM.InnerCode, stock_price.date asc
    # """.format(InnerCode=','.join(str(code) for code in codes),
    #            start_date=start_date, end_date=end_date)
    # print(query)
    # astock_price = pd.read_sql(query, DbUtil.get_conn('jydb'))
    astock_price['a_return'] = astock_price.groupby('InnerCode')['close'].apply(
        lambda close: close / close.shift(1))
    astock_return = astock_price[['InnerCode', 'EndDate', 'a_return']].fillna(1).reset_index(drop=True)
    return astock_return


def get_kcstock_return(codes, start_date, end_date):
    path = current_app.config.get('FILE_SAVE_PATH')
    stock_data = pd.read_parquet(path +'stock_daily_quote.snappy.parquet')
    query = """
                select InnerCode, SecuCode code
                from SecuMain
                where InnerCode in ({InnerCode})
                """.format(InnerCode=','.join(str(code) for code in codes))
    secumain_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    stock_data = stock_data[(stock_data['EndDate'] >= start_date) & (stock_data['EndDate'] <= end_date)]
    kcstock_price = stock_data.merge(secumain_data, on='code', how='inner')
    #kcstock_price = kcstock_price[(kcstock_price['EndDate'] >= start_date) & (kcstock_price['EndDate'] <= end_date)]
    #
    # query = """
    # select SM.InnerCode, sq.date as EndDate, sq.close
    # from zhijunfund.stock_daily_quote sq
    # left join SecuMain SM
    # on sq.code = SM.SecuCode
    # where SM.InnerCode in ({InnerCode})
    # and sq.date >= '{start_date}'
    # and sq.date <= '{end_date}'
    # """.format(InnerCode=','.join(str(code) for code in codes),
    #            start_date=start_date, end_date=end_date)
    # kcstock_price = pd.read_sql(query, DbUtil.get_conn('jydb'))
    kcstock_price['kc_return'] = kcstock_price.groupby('InnerCode')['close'].apply(
        lambda close: close / close.shift(1))
    kcstock_return = kcstock_price[['InnerCode', 'EndDate', 'kc_return']].fillna(1)
    return kcstock_return


def get_hstock_return(codes, start_date, end_date):
    path = current_app.config.get('FILE_SAVE_PATH')
    stock_data = pd.read_parquet(path + 'stock_hk_daily_quote.snappy.parquet')
    hstock_price = stock_data[(stock_data['code'].isin(','.join(str(code) for code in codes)))
                     & (stock_data['EndDate'] >= start_date) & (stock_data['EndDate'] <= end_date)]

    # query = """
    # select InnerCode, TradingDay as EndDate, ClosePrice as close
    # from QT_HKBefRehDQuote
    # where InnerCode in ({InnerCode})
    # and TradingDay >= '{start_date}'
    # and TradingDay <= '{end_date}'
    # """.format(InnerCode=','.join(str(code) for code in codes),
    #            start_date=start_date, end_date=end_date)
    # hstock_price = pd.read_sql(query, DbUtil.get_conn('jydb'))
    hstock_price['h_return'] = hstock_price.groupby('InnerCode')['close'].apply(
        lambda close: close / close.shift(1))
    hstock_return = hstock_price[['InnerCode', 'EndDate', 'h_return']].fillna(1)
    return hstock_return

import polars as pl
if __name__ =='__main__':

    query = "select InnerCode code,TradingDay EndDate,ClosePrice close from QT_HKBefRehDQuote"
    df = pl.read_sql(
        query, 'mysql://zhijun:shzq-123@10.2.1.169/jydb'
    )
    df = df.sort(
        [pl.col("code"), pl.col("EndDate")],
        reverse=[False, False],
    )
    print(123)
    df.write_parquet('C:/Users/yuw/PycharmProjects/pythonProject/shzq-fund-compute/' + "stock_hk_daily_quote.snappy.parquet", compression='snappy')