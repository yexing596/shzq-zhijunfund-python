
import pandas as pd
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from app.repository import fund_type
from app.repository import MFE_PubFundRatingRank as frt
from app.repository import MF_PurchaseAndRedeem as MF_par
from app.repository import MF_FundNetValueRe as MF_fnv
from app.repository.fund_information import get_fund_secucodes
from app.repository.fund_hist_type import get_fund_type_by_date
import re
from functools import reduce
from app.utils import *

def cal_cos_corr(fund_code, data):
    cos_corr = cosine_similarity(np.array(data.T[[fund_code]].T), np.array(data))[0]
    return cos_corr


def get_maximum_drawdown(asset_return):
    if len(asset_return) > 1:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min()
    else:
        mdd = np.nan

    return mdd


# 夏普系数
def calculate_sharpe_ratio(asset_return):
    if len(asset_return) > 5:
        annualized_return = 252 * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(252)
        sharpe_ratio = (annualized_return - 0.03) / annualized_vol
    else:
        sharpe_ratio = np.nan

    return sharpe_ratio


def cal_size_and_return(data):
    nv_list = data['UnitNVRestored'].dropna()
    re_list = np.log(data['UnitNVRestored'].dropna() / data['UnitNVRestored'].dropna().shift(1))
    size_list = data['NV'].dropna().tolist()
    result = {'size': 0.01 if len(size_list) == 0 else size_list[-1],
              'annual_return': np.nan if len(nv_list) == 0 else nv_list.iloc[-1] / nv_list.iloc[0],
              'maximum_drawdown': get_maximum_drawdown(nv_list),
              'volatility': re_list.std() * (252 ** 0.5),
              'sharpe': calculate_sharpe_ratio(re_list)}
    return pd.DataFrame([result])


def get_funds_annual_return(fund_secucodes):
    try:
        query = """
        select ar.secucode, ar.annual_return_all annual_return
        from mf_annual_return ar
        join (select secucode, max(end_date) end_date
        from mf_annual_return
        where secucode in %s 
        and end_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_annual_return_by_date(fund_secucodes, end_date):
    try:
        query = """
        select ar.secucode, ar.annual_return_all annual_return
        from mf_annual_return ar
        join (select secucode, max(end_date) end_date
        from mf_annual_return
        where secucode in %s 
        and end_date >= DATE_SUB('%s', INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_maximum_drawdown(fund_secucodes):
    try:
        query = """
        select ar.secucode, ar.maximum_drawdown_all maximum_drawdown
        from mf_maximum_drawdown ar
        join (select secucode, max(end_date) end_date
        from mf_maximum_drawdown
        where secucode in %s 
        and end_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_maximum_drawdown_by_date(fund_secucodes, end_date):
    try:
        query = """
        select ar.secucode, ar.maximum_drawdown_all maximum_drawdown
        from mf_maximum_drawdown ar
        join (select secucode, max(end_date) end_date
        from mf_maximum_drawdown
        where secucode in %s 
        and end_date >= DATE_SUB('%s', INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_volatility(fund_secucodes):
    try:
        query = """
        select ar.secucode, ar.volatility_all volatility
        from mf_volatility ar
        join (select secucode, max(end_date) end_date
        from mf_volatility
        where secucode in %s 
        and end_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_volatility_by_date(fund_secucodes, end_date):
    try:
        query = """
        select ar.secucode, ar.volatility_all volatility
        from mf_volatility ar
        join (select secucode, max(end_date) end_date
        from mf_volatility
        where secucode in %s 
        and end_date >= DATE_SUB('%s', INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_sharpe(fund_secucodes):
    try:
        query = """
        select ar.secucode, ar.sharpe_all sharpe
        from mf_sharpe ar
        join (select secucode, max(end_date) end_date
        from mf_sharpe
        where secucode in %s 
        and end_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_sharpe_by_date(fund_secucodes, end_date):
    try:
        query = """
        select ar.secucode, ar.sharpe_all sharpe
        from mf_sharpe ar
        join (select secucode, max(end_date) end_date
        from mf_sharpe
        where secucode in %s 
        and end_date >= DATE_SUB('%s', INTERVAL 1 MONTH)
        group by secucode) d
        on ar.secucode = d.secucode
        and ar.end_date = d.end_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_size(fund_secucodes):
    try:
        query = """
        select fs.secucode, fs.size/100000000 size
        from fund_size fs
        join (select secucode, max(report_date) report_date
        from fund_size
        where secucode in %s 
        and report_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        group by secucode) d
        on fs.secucode = d.secucode
        and fs.report_date = d.report_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_size_by_date(fund_secucodes, end_date):
    try:
        query = """
        select fs.secucode, fs.size/100000000 size
        from fund_size fs
        join (select secucode, max(report_date) report_date
        from fund_size
        where secucode in %s 
        and report_date >= DATE_SUB('%s', INTERVAL 6 MONTH)
        group by secucode, report_date) d
        on fs.secucode = d.secucode
        and fs.report_date = d.report_date
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_by_type_and_date(fund_type, end_date):
    try:
        query = """
        select ft.secucode, ft.third_class_type
        from fund_hist_type ft join (
        select secucode, max(start_date) start_date
        from fund_hist_type
        where start_date < '%s'
        group by secucode, start_date) a
        on ft.secucode = a.secucode
        and ft.start_date = a.start_date 
        and ft.third_class_type = '%s'
        """ % (end_date, fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_start_date(secucodes):
    try:
        query = """
        select SecuCode, InnerCode, MainCode, ChiNameAbbr, StartDate
        from fund_information
        where SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_indicators_data(fund_secucode, fund_secucodes, indicators, end_date):
    try:

        query = """select max(end_date) as EndDate from mf_annual_return where secucode = '%s'
                and end_date <= '%s'""" % (fund_secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['EndDate'].isnull().all():
            return pd.DataFrame(columns=['InnerCode'])
        end_date = data['EndDate'].iloc[0]
        query = """select fi.InnerCode, fi.SecuCode, mf_a.%s, mf_m.%s, mf_v.%s, mf_s.%s, mf_p.%s
        from fund_information fi 
        left join mf_annual_return mf_a on mf_a.secucode = fi.SecuCode and mf_a.end_date = '%s'
        left join mf_maximum_drawdown mf_m on mf_m.secucode = fi.SecuCode and mf_m.end_date = '%s'
        left join mf_volatility mf_v on mf_v.secucode = fi.SecuCode and mf_v.end_date = '%s'
        left join mf_sharpe mf_s on mf_s.secucode = fi.SecuCode and mf_s.end_date = '%s'
        left join mf_positive_ratio mf_p on mf_p.secucode = fi.SecuCode and mf_p.end_date = '%s'
        where fi.secucode in %s
        """ % (indicators[0], indicators[1], indicators[2], indicators[3], indicators[4],
               end_date, end_date, end_date, end_date, end_date, str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund')).dropna()
        return data
    finally:
        pass


def get_fund_pool(fund_secucode, end_date):
    fund_type = get_fund_type_by_date(fund_secucode, end_date)
    if fund_type.empty:
        return pd.DataFrame(columns=['InnerCode'])
    fund_type = fund_type['third_class_type'].iloc[0]
    # fund_pool = fund_type.get_fund_type_jxj()
    same_type_funds = get_funds_by_type_and_date(fund_type, end_date)
    secucodes = same_type_funds['secucode'].tolist()
    fund_pool = get_funds_start_date(secucodes)
    fund_pool = fund_pool.assign(duration=lambda df: df.StartDate.apply(lambda s: (end_date - s).days))
    # fund_pool = fund_pool[['SecuCode', 'InnerCode', 'duration', 'MainCode', 'ChiNameAbbr', 'StartDate']]
    fund_pool.drop_duplicates(subset=['SecuCode'], inplace=True)

    fund_pool['groups'] = fund_pool['duration'].apply(
        lambda x: 0 if x/365 < 0.5 else 0.5 if x/365 < 1 else 1 if x/365 < 2 else 2 if x/365 < 3 else 3)
    target_fund = fund_pool[fund_pool['SecuCode'] == fund_secucode]
    fund_code = target_fund['InnerCode'].iloc[0]
    # fund_pool = fund_pool[fund_pool['third_class_type'] == target_fund['third_class_type'].iloc[0]]
    fund_list = frt.get_similar_funds_by_date(fund_code, end_date)
    if fund_list != 'no_rating':
        fund_pool = fund_pool[fund_pool['InnerCode'].isin(fund_list)]
    else:   # 无评级
        rating_funds = frt.get_fund_have_rating_by_date(end_date)
        fund_pool = fund_pool[-fund_pool['InnerCode'].isin(rating_funds['InnerCode'])]
        if target_fund['groups'].iloc[0] > 0:
            fund_pool = fund_pool[fund_pool['groups'] == target_fund['groups'].iloc[0]]
        else:     # 不满半年
            fund_pool = fund_pool[fund_pool['groups'] == target_fund['groups'].iloc[0]]
            codes = fund_pool['SecuCode'].tolist()
            fund_size = get_funds_size_by_date(codes, end_date)
            annual_return = get_funds_annual_return_by_date(codes, end_date)
            maximum_drawdown = get_funds_maximum_drawdown_by_date(codes, end_date)
            volatility = get_funds_volatility_by_date(codes, end_date)
            sharpe = get_funds_sharpe_by_date(codes, end_date)
            dfs = [fund_size, annual_return, maximum_drawdown, volatility, sharpe]
            data_use = reduce(lambda left, right: pd.merge(left, right,
                                    on=['secucode'], how='outer'), dfs)
            data_use['size'] = data_use['size'].fillna(0.01)
            data_use = data_use.rename(columns={'secucode': 'SecuCode'})
            fund_pool = pd.merge(fund_pool, data_use, on='SecuCode', how='inner')
    return fund_pool


# 相似基金接口
def find_similar_funds(request_id, type, fund_code, end_date):
    end_date = pd.to_datetime(end_date)
    fund_secucodes = get_fund_secucodes([fund_code])
    fund_secucode = fund_secucodes['SecuCode'].iloc[0]
    fund_pool = get_fund_pool(fund_secucode, end_date)
    if len(fund_pool[fund_pool['InnerCode'] == fund_code]) == 0:
        return pd.DataFrame()
    i = int(fund_pool['groups'].max() * 12)
    if i == 0:
        indicators = ['duration', 'size']
        cal_use = fund_pool[['InnerCode'] + indicators]
        cal_use.index = cal_use.InnerCode
        del cal_use['InnerCode']
        cos_corr = cal_cos_corr(fund_code, cal_use)
        fund_pool['cos_corr'] = cos_corr
        fund_pool = fund_pool.sort_values('cos_corr', ascending=False)
        fund_pool = fund_pool[fund_pool['InnerCode'] == fund_code].append(fund_pool)
        fund_pool = fund_pool.drop_duplicates(subset=['MainCode']).head(6)

        fund_pool = fund_pool[['InnerCode', 'StartDate', 'ChiNameAbbr',
                               'SecuCode', 'annual_return', 'maximum_drawdown',
                               'volatility', 'sharpe']]
        fund_pool['maximum_drawdown'] = -fund_pool['maximum_drawdown']
        fund_pool['stars'] = np.nan
        fund_pool = pd.merge(fund_pool, MF_par.get_purchase_status_by_date(fund_pool['InnerCode'], end_date),
                             on='InnerCode', how='left')
        return fund_pool
    else:
        indicators = ['annual_return', 'maximum_drawdown', 'volatility', 'sharpe', 'positive_ratio']
        indicators = [x + '_' + str(i) for x in indicators]
        fund_type_data = fund_pool[[
            'InnerCode', 'MainCode', 'StartDate', 'ChiNameAbbr']].drop_duplicates()
        fund_secucodes = fund_pool['SecuCode'].tolist()
        indicators_data = get_indicators_data(fund_secucode, fund_secucodes, indicators, end_date)
        if len(indicators_data[indicators_data['InnerCode'] == fund_code]) == 0:
            return pd.DataFrame()
        cal_use = indicators_data[['InnerCode'] + indicators]
        cal_use.index = cal_use.InnerCode
        del cal_use['InnerCode']
        cos_corr = cal_cos_corr(fund_code, cal_use)
        indicators_data['cos_corr'] = cos_corr
        indicators_data = pd.merge(fund_type_data, indicators_data, on='InnerCode', how='inner')
        indicators_data = indicators_data.sort_values('cos_corr', ascending=False)
        indicators_data = indicators_data[indicators_data['InnerCode'] == fund_code].append(indicators_data)
        indicators_data = indicators_data.drop_duplicates(subset=['MainCode']).head(6)
        # indicators_data = indicators_data.rename(columns={'stars': 'fundStarRrating'})
        indicators_data = pd.merge(indicators_data, frt.get_recent_rating_by_date(indicators_data['InnerCode'], end_date),
                                   on='InnerCode', how='left')
        indicators_data = pd.merge(indicators_data, MF_par.get_purchase_status_by_date(indicators_data['InnerCode'], end_date),
                                   on='InnerCode', how='left')
        columns = indicators_data.columns
        columns = [re.search('\\D+', x).group()[:-1] if x in indicators else x for x in columns]
        indicators_data.columns = columns
        indicators_data['maximum_drawdown'] = -indicators_data['maximum_drawdown']
        del indicators_data['MainCode']
        del indicators_data['positive_ratio']
        del indicators_data['cos_corr']
        return indicators_data


if __name__ == '__main__':
    request_id = '1111'
    type = '1111'
    fund_code = 38118
    end_date = '2022-05-27'
    df = find_similar_funds(request_id, type, fund_code, end_date)