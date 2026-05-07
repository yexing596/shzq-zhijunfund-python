# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金首页- 各类型收益率格子
@author: Administrator
"""
import pandas as pd
import datetime as dt
from app.repository.fund_labels import get_this_labels_fund
from app.repository.fund_type import get_fund_type
from app.repository.mf_return_orig import get_all_funds_returns
from app.repository.fund_label_category import get_theme_labels
from app.repository.QT_TradingDayNew import get_last_tradingday_before_date
from app.utils import *
from app.common.log import logger


def get_fund_mean_return_by_label():
    try:
        query = """
        select end_date, label, mean_return
        from fund_mean_return_by_label 
        where end_date = (select max(end_date) from fund_mean_return_by_label)
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def cal_rev_cell(request_id, type):
    rev = get_fund_mean_return_by_label()
    rev = rev.sort_values(by='mean_return', ascending=False)
    top8 = rev.head(8)
    bottom8 = rev.tail(8)
    df = top8.append(bottom8)
    df = df.drop_duplicates(subset=['label'], keep='first')
    df = df.reset_index(level=0, drop=True)
    df = df.rename(columns={'mean_return': 'simple_return'})
    date = rev['end_date'].iloc[0].strftime('%Y-%m-%d')

    return {'average_return': df, 'date': date}




if __name__ == '__main__':
    request_id = 111
    type = 222
    # ss = cal_rev_cell(request_id, type)
    print("V")
