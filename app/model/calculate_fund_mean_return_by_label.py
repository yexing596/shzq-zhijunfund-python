import pandas as pd
import datetime as dt
from app.repository.fund_labels import get_this_labels_fund
from app.repository.fund_type import get_fund_type
from app.repository.mf_return_orig import get_all_funds_returns
from app.repository.fund_label_category import get_theme_labels
from app.repository.QT_TradingDayNew import get_last_tradingday_before_date
from app.utils import *
from app.common.log import logger

def calculate_fund_mean_return_by_label(request_id, type):
    theme_type_lst = get_theme_labels()
    theme_type_lst = theme_type_lst['label'].tolist()
    today = pd.to_datetime(dt.datetime.today().date())
    date = get_last_tradingday_before_date(today)
    # 获取全基金日收益率
    funds = get_this_labels_fund(theme_type_lst)
    secucodes = funds['SecuCode'].unique().tolist()
    all_rev = get_all_funds_returns(secucodes, date)
    funds = funds[['SecuCode', 'label']].merge(all_rev[['SecuCode', 'simple_return']], on='SecuCode', how='left')
    funds = funds.dropna()
    rev = funds.groupby('label')['simple_return'].mean().reset_index()
    rev = rev.rename(columns={'simple_return': 'mean_return'})
    rev = rev.sort_values(by='mean_return', ascending=False)
    rev['end_date'] = date
    DbHandleUtil.save('fund_mean_return_by_label', rev, 'zhijunfund')
    return {'if_success: success'}

def calculate_fund_mean_return_by_label_test(request_id, type):
    theme_type_lst = get_theme_labels()
    theme_type_lst = theme_type_lst['label'].tolist()
    today = pd.to_datetime(dt.datetime.today().date())
    date = get_last_tradingday_before_date(today)
    # 获取全基金日收益率
    funds = get_this_labels_fund(theme_type_lst)
    secucodes = funds['SecuCode'].unique().tolist()
    all_rev = get_all_funds_returns(secucodes, date)
    funds = funds[['SecuCode', 'label']].merge(all_rev[['SecuCode', 'simple_return']], on='SecuCode', how='left')
    funds = funds.dropna()
    rev = funds.groupby('label')['simple_return'].mean().reset_index()
    rev = rev.rename(columns={'simple_return': 'mean_return'})
    rev = rev.sort_values(by='mean_return', ascending=False)
    rev['end_date'] = date
    DbHandleUtil.save('fund_mean_return_by_label', rev, 'tmp')
    return {'if_success: success'}