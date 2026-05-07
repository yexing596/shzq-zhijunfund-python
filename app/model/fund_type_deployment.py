# -*- coding: utf-8 -*-
"""
Created on Wed Apr 29 13:20:24 2020
基金灵活分类-部署任务-基金投顾业务
@author: Administrator
"""
from __future__ import division
import pandas as pd
import numpy as np
from app.repository.fund_information import get_fund_info_by_innercodes, get_all_hist_funds
from app.repository.fund_change_new import get_all_hist_convert
from app.repository.MFE_FundTypeChangeNew import get_all_fund_types
from app.repository.MFE_FundType import get_fund_type_category
from app.utils import *
from app.common.log import logger


def get_convert_fund_type(hist_converts, innercodes_diff, df, all_funds):
    diff_type = list()
    hist_converts = hist_converts.sort_values(by=['innercode', 'start_date'])
    hist_converts = hist_converts.drop_duplicates(subset='innercode', keep='last')
    convert_diff = hist_converts[hist_converts['innercode'].isin(innercodes_diff)]['innercode'].tolist()
    hist_diff = hist_converts[hist_converts['innercode'].isin(innercodes_diff)]['last_innercode'].tolist()
    if len(convert_diff) > 0:
        for i in np.arange(len(convert_diff)):
            current_code = convert_diff[i]
            last_code = hist_diff[i]
            convert_type = df[(df['innercode'] == last_code) & (df['first_class_code'] != 18)] \
                [['first_class_code', 'second_class_code', 'third_class_code',
                  'first_class_type', 'second_class_type', 'third_class_type',
                  'if_executed']]
            if not convert_type.empty:
                convert_type['innercode'] = current_code
                convert_type['secucode'] = all_funds[all_funds['innercode'] == current_code]['secucode'].iloc[0]
                convert_type['maincode'] = all_funds[all_funds['innercode'] == current_code]['maincode'].iloc[0]
                convert_type['listed_state'] = all_funds[all_funds['innercode'] == current_code]['listed_state'].iloc[0]
                diff_type.append(convert_type)
    if len(diff_type) > 0:
        diff_type = pd.concat(diff_type, ignore_index=True, sort=False)
    else:
        diff_type = pd.DataFrame()
    return diff_type


def get_main_fund_type(innercodes_diff, df, all_funds):
    diff_type2 = all_funds[all_funds['innercode'].isin(innercodes_diff)]
    main_funds = diff_type2['maincode'].unique().tolist()
    main_funds_types = df[df['maincode'].isin(main_funds)][['first_class_code', 'first_class_type', 'if_executed',
                                                            'maincode', 'second_class_code', 'second_class_type',
                                                            'third_class_code', 'third_class_type']]
    diff_type2 = diff_type2.merge(main_funds_types, on='maincode', how='inner')
    diff_type2 = diff_type2.drop_duplicates(subset=['innercode'], keep='first')

    return diff_type2


def get_fund_hist_type(df_0, innercodes, all_innercodes, hist_converts, all_funds):
    df = df_0.copy()
    query = """
    select mf.InnerCode innercode, sm.SecuCode secucode, mf.MainCode maincode, 
    sm.ListedState listed_state
    from MF_FundArchives mf join SecuMain sm 
    on mf.InnerCode = sm.InnerCode
    where mf.InnerCode in %s
    """ % (str(tuple(innercodes)).replace(',)', ')'))
    fund_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df = pd.merge(df, fund_info, on='innercode', how='left')
    df = df.dropna()
    innercodes_diff = np.setdiff1d(all_innercodes, df['innercode'].unique().tolist())
    diff_type = get_convert_fund_type(hist_converts, innercodes_diff, df, all_funds)
    df = df.append(diff_type)

    innercodes_diff = np.setdiff1d(all_innercodes, df['innercode'].unique().tolist())
    diff_type2 = get_main_fund_type(innercodes_diff, df, all_funds)
    df = df.append(diff_type2)
    a = hist_converts.copy()
    a = a.rename(columns={'innercode': 'current_innercode'})
    df = df.rename(columns={'start_date': 'type_start_date'})
    test = a.merge(df, left_on='last_innercode', right_on='innercode', how='left')
    test = test[test['first_class_code'] != 18]
    test = test.drop(['last_innercode', 'innercode', 'start_date', 'secucode', 'maincode'], axis=1)
    test = test.rename(columns={'current_innercode': 'innercode'})
    test = test.merge(fund_info[['innercode', 'secucode', 'maincode']], on='innercode', how='left')
    df = df.append(test)
    df = df.drop('listed_state', axis=1)
    df = df.rename(columns={'type_start_date': 'start_date'})
    df = df.sort_values(by=['secucode', 'start_date'])
    df = df.drop_duplicates(subset=['secucode', 'start_date', 'first_class_code', 'second_class_code', 'third_class_code'],
                            keep='first')
    df = df.dropna()
    df = df.reset_index(level=0, drop=True)

    return df

def keep_latest_fund_type(df_0, innercodes, all_innercodes, hist_converts, all_funds):
    df = df_0.copy()
    df = df.drop_duplicates(subset=['innercode'], keep='last')
    query = """
        select mf.InnerCode innercode, sm.SecuCode secucode, mf.MainCode maincode, 
        sm.ListedState listed_state
        from MF_FundArchives mf join SecuMain sm 
        on mf.InnerCode = sm.InnerCode
        where mf.InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
    fund_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df = pd.merge(df, fund_info, on='innercode', how='left')

    # df = df.drop('start_date', axis=1)
    df = df.dropna()
    innercodes_diff = np.setdiff1d(all_innercodes, df['innercode'].unique().tolist())
    diff_type = get_convert_fund_type(hist_converts, innercodes_diff, df, all_funds)
    df = df.append(diff_type)

    innercodes_diff = np.setdiff1d(all_innercodes, df['innercode'].unique().tolist())
    diff_type2 = get_main_fund_type(innercodes_diff, df, all_funds)
    df = df.append(diff_type2)

    df = df.drop_duplicates(subset=['innercode'], keep='first')
    df = df.drop('start_date', axis=1)
    return df


def sync_fund_type(request_id, type):
    # 加载基本信息
    query = """
    select mf.InnerCode innercode, sm.SecuCode secucode, mf.MainCode maincode, mf.StartDate start_date,
    sm.ListedState listed_state
    from MF_FundArchives mf join SecuMain sm 
    on mf.InnerCode = sm.InnerCode
    """
    all_funds = pd.read_sql(query, DbUtil.get_conn('jydb'))
    #all_funds = all_funds.drop('main_secucode', axis=1)
    hist_converts = get_all_hist_convert()
    all_innercodes = all_funds['innercode'].tolist()

    df_0 = get_all_fund_types()
    innercodes = df_0['innercode'].unique().tolist()
    if len(innercodes) == 0:
        return {'if_success': 'shzq_sql_null'}
    df_0 = df_0.sort_values(by=['innercode', 'start_date'])
    df = get_fund_hist_type(df_0, innercodes, all_innercodes, hist_converts, all_funds)
    if not df.empty:
        DbHandleUtil.save('fund_hist_type', df, 'zhijunfund', ext_sql="""delete from fund_hist_type""")
    df = keep_latest_fund_type(df_0, innercodes, all_innercodes, hist_converts, all_funds)
    if not df.empty:
        DbHandleUtil.save('fund_type', df, 'zhijunfund', ext_sql="""delete from fund_type""")
    df_0 = df_0[df_0['first_class_code'] != 18]
    df = keep_latest_fund_type(df_0, innercodes, all_innercodes, hist_converts, all_funds)
    if not df.empty:
        DbHandleUtil.save('fund_type_orig', df, 'zhijunfund', ext_sql="""delete from fund_type_orig""")

    return {'if_success': 'success'}


def sync_fund_type_category(request_id, type):
    df = get_fund_type_category()
    df = df[~df['third_class_code'].isin([103010, 103020, 113010, 113020, 114010, 121010, 151010,
                                          123010, 123020, 124010, 144010, 144020])]

    DbHandleUtil.save('fund_type_category', df, 'zhijunfund', ext_sql="""delete from fund_type_category""")
    return {'if_success': 'success'}


if __name__ == '__main__':
    df = sync_fund_type(request_id='111', type='111')
    print("V")
