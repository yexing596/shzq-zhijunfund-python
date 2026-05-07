import pandas as pd
from app.utils import *


def get_max_update_time():
    query = """
       select max(update_time) as update_time
       from fund_shareschange 
       """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_time = max_time[~max_time['update_time'].isnull()]
    if max_time.empty:
        max_updatetime = pd.to_datetime('1998-01-01')
    else:
        max_updatetime = max_time['update_time'].iloc[0]
    return max_updatetime


def get_fund_shareschange(max_updata, yesterday):
    query = """
    SELECT InnerCode innercode, InfoSource info_source, InfoPublDate info_date, StartDate start_date, EndDate end_date,
    StatPeriod stat_period, StartShares start_shares, ApplyingShares applying_shares, RedeemShares redeem_shares,
    EndShares end_shares, FloatShares float_shares, SharesChange shares_change, 
    RateOfSharesChange shareschange_rate
    FROM MF_SharesChange
    where XGRQ > '{}' and XGRQ <= '{}'
    """.format(max_updata, yesterday)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data



