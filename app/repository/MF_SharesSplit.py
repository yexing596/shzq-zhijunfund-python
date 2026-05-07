import pandas as pd
from app.utils import *

def get_fund_split_ratio(fund_innercode, date):

    try:
        query = """
        select InnerCode innercode, SplitDay tradingDay, AFSplitRatio SplitRatio
        from MF_SharesSplit
        where InnerCode = %s
        and SplitDay >= '%s'
        and AFSplitRatio is not null
        """ % (fund_innercode, date)
        split_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
        split_ratio = split_ratio.sort_values(by='tradingDay')
        return split_ratio
    finally:
        pass


def get_funds_split_ratio(fund_innercodes, date):

    try:
        query = """
        select InnerCode innercode, SplitDay tradingDay, AFSplitRatio SplitRatio
        from MF_SharesSplit
        where InnerCode in %s
        and SplitDay >= '%s'
        and AFSplitRatio is not null
        """ % (str(tuple(fund_innercodes)).replace(',)', ')'), date)
        split_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
        split_ratio = split_ratio.sort_values(by=['innercode', 'tradingDay'])
        return split_ratio
    finally:
        pass


def get_split(InnerCode, start_date, today):
    try:
        query = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from MF_SharesSplit 
        where innercode = %s
        and ActualSplitDay between '%s' and '%s'
        and AFSplitRatio is not null
        """ % (InnerCode, start_date, today)
        split = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return split
    finally:
        pass


def get_daily_split(InnerCode, start_date, yesterday):
    try:
        query = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from MF_SharesSplit 
        where innercode = %s
        and ActualSplitDay > '%s' 
        and ActualSplitDay <= '%s'
        and AFSplitRatio is not null
        """ % (InnerCode, start_date, yesterday)
        daily_split = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return daily_split
    finally:
        pass


def get_splits(fund_innercodes, start_date, today):
    try:
        query = """
        select InnerCode, ActualSplitDay, AFSplitRatio
        from MF_SharesSplit 
        where innercode in %s
        and ActualSplitDay between '%s' and '%s'
        and AFSplitRatio is not null
        """ % (str(tuple(fund_innercodes)).replace(',)', ')'), start_date, today)
        split = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return split
    finally:
        pass