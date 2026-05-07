import pandas as pd
import numpy as np
import datetime as dt
from app.repository.fund_information import get_all_hist_funds, get_main_innercode, get_main_secucode
from app.repository.fund_change_new import get_all_hist_convert, get_current_innercode
from app.repository.SecuMain import get_stock_info_with_hk
from app.repository.LC_ExgIndustry import get_industry_port_use_zhijunfund
from app.utils import *
from app.common.log import logger


def get_hist_innercodes(df, innercode):
    current = [innercode]
    hist = df[df['innercode'] == innercode]['last_innercode'].tolist()
    innercodes = current + hist
    # dic_new_to_old = df['innercode'].set_index(['innercode'])['last_innercode'].to_dict()
    # np_current = np.asarray(innercode)
    return innercodes


def get_main_innercodes(df, innercode):
    main_innercodes = list()
    hist_innercodes = get_hist_innercodes(df, innercode)
    for hist_innercode in hist_innercodes:
        main_innercode = get_main_innercode(hist_innercode)
        main_innercodes.append(main_innercode)

    return main_innercodes


def get_main_secucodes(secucodes):
    main_secucodes = list()
    for secucode in secucodes:
        main_secucode = get_main_secucode(secucode)
        main_secucodes.append(main_secucode)

    # main_secucodes = list(set(main_secucodes))
    main_secucodes = pd.DataFrame({'secucode': secucodes, 'maincode': main_secucodes})
    main_secucodes = main_secucodes.drop_duplicates(subset=['secucode'], keep='first')
    return main_secucodes


def get_top10_keyassets(df):
    df = df.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    df = df.groupby('report_date').apply(lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
    return df


def get_stock_info(df):
    stock_innercodes = df['stock_innercode'].unique().tolist()
    if len(stock_innercodes) > 0:
        stocks_info = get_stock_info_with_hk(stock_innercodes)
    else:
        stocks_info = pd.DataFrame()

    return stocks_info


def combine_keystock_info(df, standard):
    stocks_info = get_stock_info(df)
    df = pd.merge(df, stocks_info, on='stock_innercode', how='left')
    stock_innercodes = stocks_info['stock_innercode'].unique().tolist()
    stock_industries = get_industry_port_use_zhijunfund(standard=standard, innercodes=stock_innercodes)
    df = pd.merge(df, stock_industries, left_on='stock_innercode', right_on='innercode', how='left')
    df = df.drop(['innercode'], axis=1)

    return df


def fill_shares_changes_test(df, share_name, share_change, asset_name):
    df = df.sort_values(by='report_date')
    df[share_change] = df.groupby(asset_name)[share_name] \
        .apply(lambda x: x - x.shift(1))
    df.loc[df[share_change] > 0, 'changes'] = '增持'
    df.loc[df[share_change] < 0, 'changes'] = '减持'
    df.loc[df[share_change] == 0, 'changes'] = '不变'
    df.loc[df[share_change].isnull(), 'changes'] = '新进'

    return df


def fill_shares_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    if port_type == 0:
        df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    else:
        df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change] > 0, 'changes'] = '增持'
    df.loc[df[share_change] < 0, 'changes'] = '减持'
    df.loc[df[share_change] == 0, 'changes'] = '不变'
    df.loc[df[share_change].isnull(), 'changes'] = '新进'
    df.drop(columns='date_diff', inplace=True)
    return df


def get_top10_keybonds(df):
    df1 = df[df['if_in_convertible_term'] == 0]
    df2 = df[df['if_in_convertible_term'] == 1]
    df1 = df1.sort_values(['report_date', 'ratio_nv'], ascending=[1, 0])
    grouped = df1.groupby(['report_date']).head(10)
    df = pd.concat([df2, grouped]).sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    return df


def fill_volume_changes(df):
    df = df.sort_values(by='report_date')
    df['volume_change'] = df.groupby('bond_code')['volume'] \
        .apply(lambda x: x - x.shift(1))
    df.loc[df['volume_change'] > 0, 'changes'] = '增持'
    df.loc[df['volume_change'] < 0, 'changes'] = '减持'
    df.loc[df['volume_change'] == 0, 'changes'] = '不变'
    df.loc[df['volume_change'].isnull(), 'changes'] = '新进'
    return df


def get_last_reportdate(secucode, table_name):
    query = """
    select max(report_date) report_date
    from %s
    where secucode = '%s'
    """ % (table_name, secucode)
    last_reportdate = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    last_reportdate = last_reportdate[last_reportdate['report_date'].notnull()]
    return last_reportdate


def get_max_updatetime(secucode, table_name):
    query = """
    select max(update_time) update_time
    from %s
    where secucode = '%s'
    """ % (table_name, secucode)
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = max_updatetime[max_updatetime['update_time'].notnull()]
    return max_updatetime

def get_all_fund_size(table_name):
    query = """
    select * from %s
    """ % (table_name)
    all_fund_size = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return all_fund_size

def get_index_return(index_price):
    if not index_price.empty:
        index_price['log_return'] = np.log(index_price['close'] / index_price['close'].shift(1))
        #index_return = index_price.dropna()
        index_return = index_price
    else:
        index_return = pd.DataFrame(columns=['end_date', 'close', 'log_return'], dtype=object)
    return index_return


def get_fund_change_codes_o(hist_converts):
    c_innercode = np.asarray(hist_converts['innercode'])
    l_innercode = np.asarray(hist_converts['last_innercode'])
    for i in range(0, len(c_innercode)):
        t = c_innercode[i]
        while t in l_innercode:
            index = np.where(l_innercode == t)
            c_innercode[i] = c_innercode[index[0]]
            t = c_innercode[i]
    zipped = zip(c_innercode, l_innercode)
    dfa = pd.DataFrame(zipped, columns=['new_innercode', 'old_innercode'])
    hist_funds = get_all_hist_funds()
    dic_hist_funds = hist_funds.set_index(['innercode'])['secucode'].to_dict()  # innercode为key,secucode为值
    dfa['new_secucode'] = dfa['new_innercode'].map(dic_hist_funds)
    dfa['old_secucode'] = dfa['old_innercode'].map(dic_hist_funds)
    dict_secucode = dfa[['old_secucode', 'new_secucode']].set_index(['old_secucode'])['new_secucode'].to_dict()
    return dict_secucode, dfa

def get_fund_change_codes(hist_converts):
    # c_innercode = np.asarray(hist_converts['innercode'])
    # l_innercode = np.asarray(hist_converts['last_innercode'])
    # for i in range(0, len(c_innercode)):
    #     t = c_innercode[i]
    #     while t in l_innercode:
    #         index = np.where(l_innercode == t)
    #         c_innercode[i] = c_innercode[index[0]]
    #         t = c_innercode[i]
    # zipped = zip(c_innercode, l_innercode)
    # dfa = pd.DataFrame(zipped, columns=['new_innercode', 'old_innercode'])

    result = (
        hist_converts.sort_values('last_start_date', ascending=False)
        .drop_duplicates('last_innercode', keep='first')
        .sort_index()
    )
    dfa = result[['innercode', 'last_innercode']].rename(columns={
        'innercode': 'new_innercode', 'last_innercode': 'old_innercode'})
    dfa = dfa.drop_duplicates()

    hist_funds = get_all_hist_funds()
    dic_hist_funds = hist_funds.set_index(['innercode'])['secucode'].to_dict()  # innercode为key,secucode为值
    dfa['new_secucode'] = dfa['new_innercode'].map(dic_hist_funds)
    dfa['old_secucode'] = dfa['old_innercode'].map(dic_hist_funds)
    dict_secucode = dfa[['old_secucode', 'new_secucode']].set_index(['old_secucode'])['new_secucode'].to_dict()
    return dict_secucode, dfa


def fill_manager_shares_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    if port_type == 0:
        df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    else:
        df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change] > 0, 'changes'] = '增持'
    df.loc[df[share_change] < 0, 'changes'] = '减持'
    df.loc[df[share_change] == 0, 'changes'] = '不变'
    df.loc[df[share_change].isnull(), 'changes'] = '新进'
    df.loc[df[share_change].isnull(), share_change] = df[share_name]
    df.drop(columns='date_diff', inplace=True)
    return df


def fill_manager_ratio_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    if port_type == 0:
        df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    else:
        df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change].isnull(), share_change] = df[share_name]
    df.drop(columns='date_diff', inplace=True)
    return df


def if_table_empty(table_name):
    try:
        query = """
        select * from %s
        limit 1
        """ % (table_name)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_last_report_date(date):
    quarter = date.quarter
    if quarter == 1:
        return dt.datetime(date.year - 1, 12, 31).strftime('%Y-%m-%d')
    elif quarter == 2:
        return dt.datetime(date.year, 3, 31).strftime('%Y-%m-%d')
    elif quarter == 3:
        return dt.datetime(date.year, 6, 30).strftime('%Y-%m-%d')
    else:
        return dt.datetime(date.year, 9, 30).strftime('%Y-%m-%d')


def get_last_semi_report_date(date):
    quarter = date.quarter
    if quarter == 2:
        return dt.datetime(date.year - 1, 12, 31).strftime('%Y-%m-%d')
    else:
        return dt.datetime(date.year, 6, 30).strftime('%Y-%m-%d')


def fill_manager_asset_ratio_changes(df, share_name, share_change, asset_name):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    df.loc[df[share_change].isnull(), share_change] = df[share_name]
    df.drop(columns='date_diff', inplace=True)
    return df


def fill_fund_stock_ratio_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    if port_type == 0:
        df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    else:
        df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change].isnull(), share_change] = df[share_name]
    df.drop(columns='date_diff', inplace=True)
    return df