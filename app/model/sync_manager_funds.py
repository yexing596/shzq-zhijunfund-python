import pandas as pd
import numpy as np
import datetime as dt
import time
from app.repository.mf_return import *
from app.repository.mf_mfreturn import *
from app.repository.fund_type import get_fund_first_type
from app.repository.fund_change_new import *
from app.repository.MF_FundManagerNew import *
from app.repository.MF_PersonalInfo import *

from app.utils import *


def get_manager_funds(df, dfa):
    # 举例：
    # 葛兰：2015/1/29 - 2016/4/22、2018/7/12 - 至今 两个不同时间段管理 中欧明睿新起点，算作2条记录
    # 谢治宇：旗下 兴全合润混合 在2021/1/1 发生转型，应合并为1条记录
    # 徐皓：旗下 国泰国证新能源汽车 曾发生过2次转型，应合并为1条记录

    # 将new_secucode更新到df的secucode中
    dfa = dfa.rename(columns={'old_innercode': 'innercode', 'new_secucode': 'secucode'}).set_index(['innercode'])
    df = df.set_index(["innercode"])
    df.update(dfa)

    dup_secucodes = df[df.duplicated('secucode')]['secucode'].unique().tolist()  # 提取重复值，并去重，转型过的secucode
    non_dup = df[~df['secucode'].isin(dup_secucodes)]  # 提取非重复secucode，未转型过的secucode
    dup = pd.DataFrame()
    # 将转型前后的secucode数据合并
    for secucode in dup_secucodes:
        df3 = df[df['secucode']==secucode].sort_values(by='accession_date')  # 转型secucode数据
        for i in np.arange(len(df3) - 1):
            # 将转型过的secucode，accession_date和info_date修改为转型前最早的日期
            if df3.iloc[i+1]['accession_date']==df3['dimission_date'].iloc[i]:
                df3['accession_date'].iloc[i+1] = df3['accession_date'].iloc[i]
                df3['info_date'].iloc[i+1] = df3['info_date'].iloc[i]
        #df3.loc[df3['accession_date']==df3['dimission_date'].shift(1), 'accession_date'] = df3['accession_date'].shift(1)
        df3 = df3.drop_duplicates(subset=['accession_date'], keep='last')
        dup = dup.append(df3)
    manager_funds = non_dup.append(dup)  # 添加转型secucode数据到非转型数据中
    # 设置未结束secucode时间为今天
    manager_funds['dimission_date_temp'] = manager_funds['dimission_date']
    manager_funds['dimission_date_temp'] = manager_funds['dimission_date_temp'].fillna(pd.to_datetime(dt.date.today()))

    return manager_funds


def get_manager_funds_performance(manager_funds):
    funds_performance = list()
    for i in np.arange(len(manager_funds)):
        logger.info(i)
        secucode = manager_funds['secucode'].iloc[i]
        start_date = manager_funds['accession_date'].iloc[i]
        end_date = manager_funds['dimission_date_temp'].iloc[i]
        fund_type = manager_funds['fund_type'].iloc[i]
        # if pd.isnull(end_date):
        #     end_date = dt.date.today()

        # 获取该只基金的complex_log_return
        if fund_type not in ['货币市场基金', '短期理财债券基金']:
            df = get_fund_ret_exclude_start_date(secucode, start_date, end_date)
        else:
            df = get_mfund_ret_exclude_start_date(secucode, start_date, end_date)
        if not df.empty:
            performance = np.exp(df['complex_log_return'].cumsum().iloc[-1]) - 1
        else:
            performance = np.nan
        funds_performance.append(performance)
    manager_funds['performance'] = funds_performance
    return manager_funds


def get_manager_priv_funds_performance(manager_funds):
    funds_performance = list()
    for i in np.arange(len(manager_funds)):
        logger.info(i)
        innercode = manager_funds['innercode'].iloc[i]
        start_date = manager_funds['accession_date'].iloc[i]
        end_date = manager_funds['dimission_date_temp'].iloc[i]

        df = get_priv_fund_ret_exclude_start_date(innercode, start_date, end_date)
        if not df.empty:
            performance = np.exp(df['weekly_return_log'].cumsum().iloc[-1]) - 1
        else:
            performance = np.nan
        funds_performance.append(performance)
    manager_funds['performance'] = funds_performance
    return manager_funds


def get_fund_change_codes_o(hist_converts):
    c_innercode = np.asarray(hist_converts['innercode'])
    l_innercode = np.asarray(hist_converts['last_innercode'])
    for i in range(0, len(c_innercode)):
        t = c_innercode[i]
        try:
            if t in l_innercode:
                index = np.where(l_innercode == t)
                c_innercode[i] = c_innercode[index[0]]
        except Exception as e:
            logger.info(e)
            continue
    zipped = zip(c_innercode, l_innercode)
    dfa = pd.DataFrame(zipped, columns=['new_innercode', 'old_innercode'])
    dfa = dfa.drop_duplicates()
    return dfa

def get_fund_change_codes(hist_converts):
    result = (
        hist_converts.sort_values('last_start_date', ascending=False)
        .drop_duplicates('last_innercode', keep='first')
        .sort_index()
    )
    dfa = result[['innercode','last_innercode']].rename(columns={
            'innercode': 'new_innercode', 'last_innercode': 'old_innercode'})
    dfa = dfa.drop_duplicates()
    return dfa

def sync_manager_funds(request_id, type):
    # today = pd.to_datetime(dt.date.today())
    # manager_code,manager_name,info_date,innercode,secucode,accession_date,dimission_date,post_name
    funds_all = get_funds_all_for_managers()
    #hist_converts = get_all_hist_convert()
    #hist_converts = hist_converts.rename(columns={'InnerCode': 'innercode', 'LastInnerCode': 'last_innercode',
    #                                              'StartDate': 'start_date'})

    hist_converts = get_all_hist_convert_last()
    #hist_converts = hist_converts.rename(columns={'InnerCode': 'innercode', 'LastInnerCode': 'last_innercode',
    #                                              'LastStartDate': 'last_start_date'})
    # hist_converts = hist_converts[hist_converts['start_date'] < today]
    dfa = get_fund_change_codes(hist_converts)

    dic_hist_funds = funds_all.set_index(['innercode'])['secucode'].to_dict()  # innercode为key,secucode为值
    dfa['new_secucode'] = dfa['new_innercode'].map(dic_hist_funds)
    dfa['old_secucode'] = dfa['old_innercode'].map(dic_hist_funds)
    # 此时dfa[new_innercode,old_innercode,new_secucode,old_secucode]

    # df = funds_all[funds_all['manager_code']==101001501]
    # df = funds_all[funds_all['manager_code'].isin([101001175, 101001185, 101001615, 101001501])]

    # manager_funds中数据为每个基金经理的secucode数据（转型过的secucode进行数据合并）
    manager_funds = funds_all.groupby('manager_code').apply(lambda x: get_manager_funds(x, dfa)).\
        reset_index(level=0, drop=True)
    # 获取每只基金业绩表现
    fund_types = get_fund_first_type()
    manager_funds = pd.merge(manager_funds, fund_types[['secucode', 'fund_type']], on='secucode', how='left')
    manager_funds = get_manager_funds_performance(manager_funds)
    manager_funds = manager_funds.drop('fund_type', axis=1)
    # 计算基金被管理的时间天数，manager_funds['dimission_date_temp']在前两步get_manager_funds中生成
    manager_funds['management_time'] = (manager_funds['dimission_date_temp'] - manager_funds['accession_date']).dt.days
    manager_funds = manager_funds.drop(['dimission_date_temp'], axis=1)
    # 判断基金是否结束
    manager_funds['incumbent'] = manager_funds.apply(lambda row: 0 if pd.notnull(row.dimission_date)
                                    else 1, axis=1)
    manager_funds = manager_funds.rename(columns={'secucode': 'fund_code'})
    DbHandleUtil.save('manager_funds', manager_funds, 'zhijunfund', ext_sql="""delete from manager_funds""")
    return {'if_success': 'success'}


def sync_manager_funds_priv(request_id, type):
    manager_funds = get_priv_funds_all_for_managers()
    # 设置未结束innercode时间为今天
    manager_funds['dimission_date_temp'] = manager_funds['dimission_date']
    manager_funds['dimission_date_temp'] = manager_funds['dimission_date_temp'].fillna(pd.to_datetime(dt.date.today()))
    manager_funds = get_manager_priv_funds_performance(manager_funds)
    manager_funds['management_time'] = (manager_funds['dimission_date_temp'] - manager_funds['accession_date']).dt.days
    manager_funds = manager_funds.drop(['dimission_date_temp'], axis=1)
    # 判断基金是否结束
    manager_funds['incumbent'] = manager_funds.apply(lambda row: 0 if pd.notnull(row.dimission_date)
                                    else 1, axis=1)

    # 插入新数据
    DbHandleUtil.save('manager_priv_funds', manager_funds, 'priv_fund', has_jsid=False,
                      ext_sql="""delete from manager_priv_funds""")
    return {'if_success': 'success'}


if __name__ == '__main__':
    # sync_manager_funds("request_id", "type")
    #request_id = 1
    #type = 1
    dc = sync_manager_funds_priv("request_id", "type")
    logger.info(dc)
    #pass