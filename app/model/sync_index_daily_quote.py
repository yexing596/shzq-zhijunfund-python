#coding:utf8
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from app.repository.SHZQ_CustomIndexDailyGR import get_shzq_custom_index, get_custom_index, get_custom_index_by_code
from app.utils import *

import pandas
import re
import sys

from app.common.log import logger


# get the datdabase connections for the furthur operations

def get_inner_code(code):
    query = """
        SELECT
            sm.InnerCode, ibi.PubOrgCode
        FROM
            SecuMain sm
        JOIN Index_RelatedOrg ibi 
        ON sm.InnerCode = ibi.IndexCode
        WHERE
            sm.SecuCode = '%s'
            AND sm.SecuCategory = 4
        """ % (code)
    result_set = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return result_set


def get_source_index_quote(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
            LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount,
            NegotiableMV negotiable_mv
        FROM
            QT_IndexQuote
        WHERE
            TradingDay >= '%s'
            AND InnerCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_sw_index_quote(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
            LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount
        FROM
            QT_SYWGIndexQuote
        WHERE
            TradingDay >= '%s'
            AND InnerCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    quote_df['negotiable_mv'] = np.nan
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_nh_index_quote(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
            LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount
        FROM
            QT_CommIndexQuote
        WHERE
            TradingDay >= '%s'
            AND InnerCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    quote_df['negotiable_mv'] = np.nan
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_os_index_quote(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
            LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount
        FROM
            QT_OSIndexQuote
        WHERE
            TradingDay >= '%s'
            AND IndexCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    quote_df['negotiable_mv'] = np.nan
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_index_quote_from_cbiq(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, IndexPrevClosePrice preclose, IndexClosePrice close
        FROM
            Bond_ChinaBondIndexQuote
        WHERE
            TradingDay >= '%s'
            AND InnerCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = np.nan
    quote_df['open'] = np.nan
    quote_df['high'] = np.nan
    quote_df['low'] = np.nan
    quote_df['volume'] = np.nan
    quote_df['amount'] = np.nan
    quote_df['negotiable_mv'] = np.nan
    # quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_index_quote_from_shqs(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, ClosePrice close
        FROM
            Bond_SCHIndexQuote
        WHERE
            TradingDay >= '%s'
            AND InnerCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = np.nan
    quote_df['open'] = np.nan
    quote_df['high'] = np.nan
    quote_df['low'] = np.nan
    quote_df['volume'] = np.nan
    quote_df['amount'] = np.nan
    quote_df['negotiable_mv'] = np.nan
    # quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df

def get_source_index_quote_from_csi(inner_code, start):
    query = """
        SELECT
            TradingDay end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
            LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount
        FROM
            QT_CSIIndexQuote
        WHERE
            TradingDay >= '%s'
            AND IndexCode = %s
        ORDER BY TradingDay ASC
        """ % (start, inner_code)
    quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if quote_df.empty:
        query = """
                SELECT
                    TradingDate end_date, PrevClosePrice preclose, OpenPrice open, HighPrice high,
                    LowPrice low, ClosePrice close, TurnoverVolume volume, TurnoverValue amount
                FROM
                    Bond_CSIBondIndicesQuote
                WHERE
                    TradingDate >= '%s'
                    AND InnerCode = %s
                ORDER BY TradingDate ASC
                """ % (start, inner_code)
        quote_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quote_df['growth'] = quote_df['close'] - quote_df['preclose']
    quote_df['growth_rate'] = quote_df['growth'] / quote_df['preclose']
    quote_df['change_range'] = (quote_df['high'] - quote_df['low']).astype('float') / quote_df['preclose']
    quote_df['negotiable_mv'] = np.nan
    logger.debug('get source quote for index %s from %s:\n%s', inner_code, start, quote_df)
    return quote_df


def get_closes(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    QT_IndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND InnerCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, ClosePrice
                        FROM
                            QT_IndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df

def get_os_closes(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    QT_OSIndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND IndexCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, ClosePrice
                        FROM
                            QT_OSIndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND IndexCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df

def get_sw_closes(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    QT_SYWGIndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND InnerCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, ClosePrice
                        FROM
                            QT_SYWGIndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df

def get_nh_closes(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    QT_CommIndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND InnerCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, ClosePrice
                        FROM
                            QT_CommIndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df


def get_closes_from_cbiq(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, IndexClosePrice ClosePrice
                FROM
                    Bond_ChinaBondIndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND InnerCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, IndexClosePrice ClosePrice
                        FROM
                            Bond_ChinaBondIndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df

def get_closes_from_shqs(inner_code, start):
    query = """
    SELECT
            t.TradingDay end_date, t.ClosePrice close
        FROM
            (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    Bond_SCHIndexQuote
                WHERE
                    TradingDay >= '%s'
                    AND InnerCode = %s
                UNION DISTINCT
                SELECT
                    p.TradingDay, p.ClosePrice
                FROM
                    (
                        SELECT
                            TradingDay, ClosePrice
                        FROM
                            Bond_SCHIndexQuote
                        WHERE
                            TradingDay < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDay DESC LIMIT 19
                    ) AS p
            ) AS t
        ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df

def get_closes_from_csi(inner_code, start):
    query = """
    SELECT
        t.TradingDay end_date, t.ClosePrice close
    FROM
        (
            SELECT
                TradingDay, ClosePrice
            FROM
                QT_CSIIndexQuote
            WHERE
                TradingDay >= '%s'
                AND IndexCode = %s

            UNION

            SELECT p.TradingDay, p.ClosePrice
            FROM (
                SELECT
                    TradingDay, ClosePrice
                FROM
                    QT_CSIIndexQuote
                WHERE
                    TradingDay < '%s'
                    AND IndexCode = %s
                ORDER BY TradingDay DESC LIMIT 19
                ) As p
        ) AS t
    ORDER BY t.TradingDay ASC
    """ % (start, inner_code, start, inner_code)
    precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if precloses_df.empty:
        query = """
            SELECT
                t.TradingDate end_date, t.ClosePrice close
            FROM
                (
                    SELECT
                        TradingDate, ClosePrice
                    FROM
                        Bond_CSIBondIndicesQuote
                    WHERE
                        TradingDate >= '%s'
                        AND InnerCode = %s

                    UNION

                    SELECT p.TradingDate, p.ClosePrice
                    FROM (
                        SELECT
                            TradingDate, ClosePrice
                        FROM
                            Bond_CSIBondIndicesQuote
                        WHERE
                            TradingDate < '%s'
                            AND InnerCode = %s
                        ORDER BY TradingDate DESC LIMIT 19
                        ) As p
                ) AS t
            ORDER BY t.TradingDate ASC
            """ % (start, inner_code, start, inner_code)
        precloses_df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    logger.debug('get precloses for index %s from %s:\n%s', inner_code, start, precloses_df)
    return precloses_df


def calculate_mas(inner_code, start, closes_df):
    closes_df = closes_df.copy()
    ma_df = pandas.DataFrame(closes_df['end_date'])

    closes_df['pre_1_close'] = closes_df['close'].shift(1)
    closes_df['pre_2_close'] = closes_df['close'].shift(2)
    closes_df['pre_3_close'] = closes_df['close'].shift(3)
    closes_df['pre_4_close'] = closes_df['close'].shift(4)

    ma_df['ma5'] = closes_df.mean(axis=1)

    closes_df['pre_5_close'] = closes_df['close'].shift(5)
    closes_df['pre_6_close'] = closes_df['close'].shift(6)
    closes_df['pre_7_close'] = closes_df['close'].shift(7)
    closes_df['pre_8_close'] = closes_df['close'].shift(8)
    closes_df['pre_9_close'] = closes_df['close'].shift(9)

    ma_df['ma10'] = closes_df.mean(axis=1)

    closes_df['pre_10_close'] = closes_df['close'].shift(10)
    closes_df['pre_11_close'] = closes_df['close'].shift(11)
    closes_df['pre_12_close'] = closes_df['close'].shift(12)
    closes_df['pre_13_close'] = closes_df['close'].shift(13)
    closes_df['pre_14_close'] = closes_df['close'].shift(14)
    closes_df['pre_15_close'] = closes_df['close'].shift(15)
    closes_df['pre_16_close'] = closes_df['close'].shift(16)
    closes_df['pre_17_close'] = closes_df['close'].shift(17)
    closes_df['pre_18_close'] = closes_df['close'].shift(18)
    closes_df['pre_19_close'] = closes_df['close'].shift(19)

    ma_df['ma20'] = closes_df.mean(axis=1)

    ma_df = ma_df[ma_df['end_date'] >= start].copy()
    ma_df.reset_index(drop=True, inplace=True)

    logger.debug('ma for index %s from %s:\n%s', inner_code, start, ma_df)
    return ma_df


def sync_index_quote(index_code, innercode, PubOrgCode, start):

    if PubOrgCode == 25407:
        quote_df = get_source_index_quote_from_csi(innercode, start)
        closes_df = get_closes_from_csi(innercode, start)
    elif PubOrgCode == 25406:
        quote_df = get_source_index_quote_from_cbiq(innercode, start)
        closes_df = get_closes_from_cbiq(innercode, start)
    elif PubOrgCode == 150088:
        quote_df = get_source_index_quote_from_shqs(innercode, start)
        closes_df = get_closes_from_shqs(innercode, start)
    elif PubOrgCode == 42442:
        quote_df = get_source_sw_index_quote(innercode, start)
        closes_df = get_sw_closes(innercode, start)
    elif PubOrgCode == 'hw':
        quote_df = get_source_os_index_quote(innercode, start)
        closes_df = get_os_closes(innercode, start)
    elif PubOrgCode == 'comm':
        quote_df = get_source_nh_index_quote(innercode, start)
        closes_df = get_nh_closes(innercode, start)
    else:
        quote_df = get_source_index_quote(innercode, start)
        closes_df = get_closes(innercode, start)

    logger.info(len(quote_df))
    if quote_df is None or quote_df.empty:
        logger.info('no quote found for index %s from %s', index_code, start)
        return {'no quote'}

    ma_df = calculate_mas(innercode, start, closes_df)
    quote_df = pandas.merge(quote_df, ma_df, on='end_date')

    logger.debug('quotes merged with ma for index %s from %s:\n%s', index_code, start, quote_df)
    # logger.info((code, org_code, quote_df))
    logger.info('success')
    save_index_quote(index_code, quote_df)
    return {'updated: %s' % (index_code)}


def save_index_quote(code, quote_df):
    quote_df['index_code'] = code

    for column_name in quote_df:
        column = quote_df[column_name]
        column[column == float('inf')] = float('nan')

    DbHandleUtil.save('index_daily_quote', quote_df)


def get_all_index_codes(types):
    if types != 'all':
        data_a = 'and SM.ListedState in (1,9) '
    else:
        data_a = ''
    #QT_IndexQuote
    query = """
    SELECT
                DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
            FROM
                QT_IndexQuote qt
            JOIN
                Index_RelatedOrg lcib
            ON
               qt.InnerCode = lcib.IndexCode
               and lcib.OrgType = 2
    join SecuMain SM on qt.InnerCode = SM.InnerCode
    %s
    """%(data_a)
    result_set = pd.read_sql(query, DbUtil.get_conn('jydb'))

    #需求的5张表
    querycsi = """
             SELECT
                DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
            FROM
                QT_CSIIndexQuote qt
            JOIN
                Index_RelatedOrg lcib
            ON
               qt.IndexCode = lcib.IndexCode
               and lcib.OrgType = 2
    join SecuMain SM on qt.IndexCode = SM.InnerCode
            %s
    """%(data_a)
    result_csi = pd.read_sql(querycsi, DbUtil.get_conn('jydb'))
    result_set = result_set.append(result_csi)

    querysw = """
                 SELECT
                    DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
                FROM
                    QT_SYWGIndexQuote qt
                JOIN
                    Index_RelatedOrg lcib
                ON
                   qt.InnerCode = lcib.IndexCode
                   and lcib.OrgType = 2
        join SecuMain SM on qt.InnerCode = SM.InnerCode
                %s
    """%(data_a)
    result_sw = pd.read_sql(querysw, DbUtil.get_conn('jydb'))
    result_set = result_set.append(result_sw)

    querybcsi = """
                 SELECT
                    DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
                FROM
                    Bond_CSIBondIndicesQuote qt
                JOIN
                    Index_RelatedOrg lcib
                ON
                   qt.InnerCode = lcib.IndexCode
                   and lcib.OrgType = 2
        join SecuMain SM on qt.InnerCode = SM.InnerCode
                %s
    """%(data_a)
    result_bcsi = pd.read_sql(querybcsi, DbUtil.get_conn('jydb'))
    result_set = result_set.append(result_bcsi)

    querycna = """
                 SELECT
                    DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
                FROM
                    Bond_ChinaBondIndexQuote qt
                JOIN
                    Index_RelatedOrg lcib
                ON
                   qt.InnerCode = lcib.IndexCode
                   and lcib.OrgType = 2
        join SecuMain SM on qt.InnerCode = SM.InnerCode
        and SM.ListedState = 1
                %s
    """%(data_a)
    result_cna = pd.read_sql(querycna, DbUtil.get_conn('jydb'))
    result_set = result_set.append(result_cna)

    querysh = """
                 SELECT
                    DISTINCT SM.InnerCode innercode, SM.SecuCode index_code,lcib.OrgCode PubOrgCode
                FROM
                    Bond_SCHIndexQuote qt
                JOIN
                    Index_RelatedOrg lcib
                ON
                   qt.InnerCode = lcib.IndexCode
                   and lcib.OrgType = 2
        join SecuMain SM on qt.InnerCode = SM.InnerCode
               %s
    """%(data_a)
    result_ch = pd.read_sql(querysh, DbUtil.get_conn('jydb'))
    result_set = result_set.append(result_ch)

    queryqt = """
             SELECT
                DISTINCT SM.InnerCode innercode, SM.SecuCode index_code
            FROM
                QT_OSIndexQuote qt
            JOIN
                Index_RelatedOrg lcib
            ON
               qt.IndexCode = lcib.IndexCode
               and lcib.OrgType = 2
    join SecuMain SM on qt.IndexCode = SM.InnerCode
            %s
        """ % (data_a)
    result_os = pd.read_sql(queryqt, DbUtil.get_conn('jydb'))
    result_os['PubOrgCode'] = 'hw'
    result_set = result_set[~(result_set['index_code'].isin(result_os['index_code'].tolist()))]
    result_set = result_set.append(result_os)

    ##南华指数
    querynh = """
             SELECT
                DISTINCT SM.InnerCode innercode, SM.SecuCode index_code -- ,lcib.OrgCode PubOrgCode
            FROM
                QT_CommIndexQuote qt
            JOIN
                Index_RelatedOrg lcib
            ON
               qt.InnerCode = lcib.IndexCode
               and lcib.OrgType = 2
    join SecuMain SM on qt.InnerCode = SM.InnerCode -- where lcib.OrgCode = 42636    
            %s
    """%(data_a)
    result_nh = pd.read_sql(querynh, DbUtil.get_conn('jydb'))
    result_nh['PubOrgCode'] = 'comm'
    result_set = result_set.append(result_nh)

    result_set = result_set.drop_duplicates(subset=['index_code','PubOrgCode']).dropna(axis=0, how='any')
    logger.info(result_set)
    return result_set


def sync_index_daily_quote(request_id, type):

    data_code = get_all_index_codes('day')
    logger.info('length of index codes: %s', len(data_code))
    for i in np.arange(len(data_code)):
        innercode = data_code['innercode'].iloc[i]
        index_code = data_code['index_code'].iloc[i]
        PubOrgCode = data_code['PubOrgCode'].iloc[i]
        query = """
                    select end_date from index_daily_quote
                    where index_code = '%s'
                    limit 1
                    """ % (index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            start_date = '1900-01-01'
        else:
            start_date = (datetime.today() - timedelta(days=20)).strftime('%Y-%m-%d')
        logger.info('sync index %s from date %s,number %s', index_code, start_date, i)
        df = sync_index_quote(index_code, innercode, PubOrgCode, start_date)

    shzq_codes = [100000011]
    for shzq_code in shzq_codes:
        df = sync_shzq_custom_index(shzq_code, start_date='2010-01-01')

    #自定义指数，全量更新
    sync_custom_index()

    return {'if_success': 'success'}

def sync_index_daily_all_quote(request_id, type):
    data_code = get_all_index_codes('all')
    logger.info('length of index codes: %s', len(data_code))
    for i in np.arange(len(data_code)):
        innercode = data_code['innercode'].iloc[i]
        index_code = data_code['index_code'].iloc[i]
        PubOrgCode = data_code['PubOrgCode'].iloc[i]
        start_date = '1900-01-01'
        logger.info('sync index %s from date %s,number %s', index_code, start_date, i)
        df = sync_index_quote(index_code, innercode, PubOrgCode, start_date)

    shzq_codes = [100000011]
    for shzq_code in shzq_codes:
        df = sync_shzq_custom_index(shzq_code, start_date='2010-01-01')

    # 自定义指数，全量更新
    sync_custom_index()
    return {'if_success': 'success'}

def sync_shzq_custom_index(shzq_code, start_date):

    df = get_shzq_custom_index(shzq_code, start_date)
    df['index_code'] = df['index_code'].astype('str')
    df['close'] = 1
    df_start = pd.DataFrame({'index_code': ['100000011'], 'end_date': [pd.to_datetime('2010-01-01')],
                             'close': [1], 'growth_rate': [0]})
    df = df_start.append(df)
    df['close'] = df['close']*np.cumprod(1+df['growth_rate'])
    df['preclose'] = df['close'].shift(1)
    df = df[df['end_date'] != '2010-01-01']
    df = df.reset_index(level=0, drop=True)
    DbHandleUtil.save('index_daily_quote', df, 'zhijunfund')

#自定义指数-新增
def sync_custom_index(index_code=None):
    if index_code is None:
        df = get_custom_index()
        ext_sql = """delete from index_daily_quote where index_code LIKE 'CI9%' """
    else:
        df = get_custom_index_by_code(index_code)

        ext_sql = """delete from index_daily_quote  where index_code = '%s' """ % (index_code)
    df['index_code'] = df['index_code'].astype('str')
    #df['preclose'] = df['close'].shift(1)
    df['preclose'] = df.groupby('index_code')['close'].apply(lambda x: x.shift(1))
    df = df.reset_index(level=0, drop=True)
    DbHandleUtil.save('index_daily_quote', df, 'zhijunfund', ext_sql=ext_sql)


if __name__ == '__main__':
    #sync_custom_index('CI900000042')
    sync_index_daily_quote("request_id", "type")
    # request_id = '11111'
    # type = '22222'
    # init = None
    # result1 = get_all_index_codes('all')[['innercode', 'PubOrgCode']]
    # logger.info(result1[result1['PubOrgCode'] == 25403])
    # logger.info(len(result1[result1['PubOrgCode'] == 25403]))
    # result1 = result1.groupby('innercode').count().reset_index()
    # logger.info(result1)
    # logger.info((result1[result1['PubOrgCode'] > 1]))
    # result2 = get_all_index_codes('alls')
    # logger.info(len(result2))

    # start_date = (datetime.today() - timedelta(days=20)).strftime('%Y-%m-%d')

    # if '801010' in k:
    #     print(123)
    # print(codes)
    # dcs = set(codes['index_code'].tolist())
    # logger.info('length of index codes: %s', len(dcs))
    # os_index_code = get_os_index_codes()
    # logger.info(123)
    # df = sync_index_quote('SPBCNCPT', '1900-1-1', os_index_code)