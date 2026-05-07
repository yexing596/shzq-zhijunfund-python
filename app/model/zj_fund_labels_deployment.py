import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta
# from app.repository.earning_probability import get_earning_probability
from app.repository.fund_information import *
from app.repository.fund_summary import get_fund_summary_industry_preference
from app.repository.fund_type import get_funds_types
from app.repository.fund_size import get_funds_historical_size
from app.repository.manager_funds import *
from app.repository.mf_interval_return import get_indicators_and_ranking
from app.repository.fund_assetallocation import get_funds_equity_assetallocations
from app.repository.qdii_assetallocation import get_qdii_equity_assetallocations
from app.repository.fund_keystock import *
from app.repository.qdii_keystock import get_qdii_keystock_ratio
from app.repository.fund_preference import get_fund_preference
from app.repository.fund_rating_portfolio_analysis import get_portfolio_label_hold_time
from app.utils import *


# from app.repository.fund_stock_style import get_fund_stock_style_since_date

from app.utils import *
from app.common.log import logger
#
def duration_fund(x):
    if x < 365 * 0.5:
        return '存续时间<6个月'
    elif x < 365:
        return '存续时间6个月-1年'
    elif x < 365 * 3:
        return '存续时间1-3年'
    else:
        return '存续时间>3年'
#
#
def size_fund(x):
    if x < 0.5:
        return '规模<5千万'
    elif x < 1:
        return '规模0.5-1亿'
    elif x < 5:
        return '规模1-5亿'
    elif x < 10:
        return '规模5-10亿'
    elif x > 10:
        return '规模>10亿'
    else:
        return ''


def stock_concentration(x):
    if x > 0.6:
        return '持股集中度高'
    elif x < 0.3:
        return '持股集中度低'

#
# def get_earning_probability_label():
#     data = get_earning_probability()
#     positive_earning_prob = data.groupby('secucode')['fund_probability'].sum().reset_index()
#     positive_funds = positive_earning_prob[positive_earning_prob['fund_probability'] > 0.85]
#     positive_funds['label'] = '过去3年盈利概率高'
#     return positive_funds

#

def get_max_date_data(df):
    ret = list()
    for idx, group in df.groupby('SecuCode'):
        temp = group.sort_values(by='report_date').tail(1)
        b = temp['report_date'].iloc[0]
        tmp = group[group['report_date'] == b]
        ret.append(tmp)
    return pd.concat(ret)


def findday(day):
    if day != 0:
        today = datetime.today()
        return str(today - relativedelta(months=day))[:10]
    else:
        today = datetime.today()
        return str(today - relativedelta(weeks=1))[:10]
#
#
def create_duration_label(funds, end_date):
    duration_label = funds[['SecuCode', 'InnerCode', 'duration']].dropna()
    duration_label['label'] = duration_label['duration'].apply(duration_fund)
    del duration_label['duration']
    duration_label['EndDate'] = end_date
    duration_label.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', duration_label, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_size_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    date = pd.to_datetime(end_date) - relativedelta(months=6)
    fund_sizes = get_funds_historical_size(secucodes, date)
    fund_sizes = fund_sizes.drop_duplicates(subset=['secucode'], keep='last')
    fund_sizes['size'] = fund_sizes['size']/100000000
    size_label = fund_sizes[['secucode', 'size']].dropna()
    size_label['label'] = size_label['size'].apply(size_fund)
    del size_label['size']
    size_label['EndDate'] = end_date
    size_label = size_label.merge(funds[['SecuCode', 'InnerCode']],
                                  left_on='secucode', right_on='SecuCode', how='left')
    size_label = size_label[['SecuCode', 'InnerCode', 'EndDate', 'label']]
    size_label.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', size_label, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_institution_ratio_label(funds, end_date):
    inst_ratio_label = funds[['SecuCode', 'InnerCode', 'institution_ratio', 'individual_ratio']]
    inst_ratio_label['label'] = np.nan
    inst_ratio_label.loc[inst_ratio_label['institution_ratio'] > 0.75, 'label'] = '机构投资者为主'
    inst_ratio_label.loc[inst_ratio_label['individual_ratio'] > 0.75, 'label'] = '个人投资者为主'
    inst_ratio_label = inst_ratio_label[['SecuCode', 'InnerCode', 'label']]
    inst_ratio_label['EndDate'] = end_date
    inst_ratio_label.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', inst_ratio_label, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_manager_number_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    managers = get_fund_managers(secucodes)
    manager_num = managers.groupby('SecuCode')['PersonalCode'].count().reset_index()
    manager_num['label'] = np.nan
    manager_num.loc[manager_num['PersonalCode'] == 1, 'label'] = '1个基金经理'
    manager_num.loc[manager_num['PersonalCode'] == 2, 'label'] = '2个基金经理'
    manager_num.loc[manager_num['PersonalCode'] > 2, 'label'] = '多个基金经理'
    # 统计基金经理个数
    del manager_num['PersonalCode']
    manager_num['EndDate'] = end_date
    manager_num = manager_num.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    manager_num.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', manager_num, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_manager_change_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    months = [0, 3, 6, 12]
    for m in months:
        p = findday(m)
        tmp = get_manager_changes(secucodes, p)
        tmp['dimission_date'] = tmp['dimission_date'].fillna('1000-01-01')
        tmp['dimission_date'] = tmp['dimission_date'].apply(lambda s: str(s)[:10])
        tmp = tmp[tmp['dimission_date'] < end_date]
        codes = tmp.SecuCode.tolist()
        if len(codes) == 0:
            continue
        manager_hist = get_fund_manager_hist(codes)
        manager_hist = manager_hist.drop_duplicates(subset=['SecuCode'], keep='first')
        manager_hist = manager_hist.rename(columns={'accession_date': 'f_day'})
        tmp = tmp.merge(manager_hist[['SecuCode', 'f_day']], on='SecuCode', how='left')
        tmp = tmp[~((tmp.accession_date == tmp.f_day) & (tmp.dimission_date == '1000-01-01'))]
        tmp = tmp.drop_duplicates(subset=['SecuCode'])
        if m == 0:
            tmp['label'] = '近1周变更过基金经理'
        else:
            tmp['label'] = "近%s个月变更过基金经理" % m
        tmp['EndDate'] = end_date
        tmp = tmp.merge(funds[['InnerCode', 'SecuCode']], on='SecuCode', how='left')
        tmp.dropna(inplace=True)
        DbHandleUtil.save('fund_labels_zj', tmp[['InnerCode', 'SecuCode', 'label', 'EndDate']], 'zhijunfund',
                          ext_sql="""delete from fund_labels_zj where EndDate < '%s'""" % (end_date))

    return {'if_success': 'success'}


def create_annual_return_label(end_date):
    indicator_data = get_indicators_and_ranking(indicator='annual_return')
    indicator_data['ratio_3'] = indicator_data['rank_3'] / indicator_data['rank_all_num_3']
    indicator_data['ratio_36'] = indicator_data['rank_36'] / indicator_data['rank_all_num_36']

    indicator_label1 = indicator_data[['secucode', 'annual_return_3', 'ratio_3']]
    indicator_label1['label'] = np.nan
    indicator_label1.loc[(indicator_label1['ratio_3'] < 0.1) &
                         (indicator_label1['annual_return_3'] > 0.1), 'label'] = '短期收益高'
    indicator_label1.loc[(indicator_label1['ratio_3'] > 0.9) &
                         (indicator_label1['annual_return_3'] < -0.1), 'label'] = '短期收益低'
    indicator_label1 = indicator_label1[~indicator_label1['label'].isnull()]
    indicator_label1 = indicator_label1[['secucode', 'label']]
    indicator_label1['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label1, 'zhijunfund')

    indicator_label2 = indicator_data[['secucode', 'annual_return_36', 'ratio_36']]
    indicator_label2['label'] = np.nan
    indicator_label2.loc[(indicator_label2['ratio_36'] < 0.1) &
                         (indicator_label2['annual_return_36'] > 0.1), 'label'] = '长期收益高'
    indicator_label2.loc[(indicator_label2['ratio_36'] > 0.9) &
                         (indicator_label2['annual_return_36'] < -0.1), 'label'] = '长期收益低'
    indicator_label2 = indicator_label2[~indicator_label2['label'].isnull()]
    indicator_label2 = indicator_label2[['secucode', 'label']]
    indicator_label2['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label2, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_volatility_label(end_date):
    indicator_data = get_indicators_and_ranking(indicator='volatility')
    indicator_data['ratio_3'] = indicator_data['rank_3'] / indicator_data['rank_all_num_3']
    indicator_data['ratio_36'] = indicator_data['rank_36'] / indicator_data['rank_all_num_36']

    indicator_label1 = indicator_data[['secucode', 'volatility_3', 'ratio_3']]
    indicator_label1['label'] = np.nan
    indicator_label1.loc[(indicator_label1['ratio_3'] < 0.1) &
                         (indicator_label1['volatility_3'] < 0.05), 'label'] = '短期波动低'
    indicator_label1.loc[(indicator_label1['ratio_3'] > 0.9) &
                         (indicator_label1['volatility_3'] > 0.2), 'label'] = '短期波动高'
    indicator_label1 = indicator_label1[~indicator_label1['label'].isnull()]
    indicator_label1 = indicator_label1[['secucode', 'label']]
    indicator_label1['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label1, 'zhijunfund')

    indicator_label2 = indicator_data[['secucode', 'volatility_36', 'ratio_36']]
    indicator_label2['label'] = np.nan
    indicator_label2.loc[(indicator_label2['ratio_36'] < 0.1) &
                         (indicator_label2['volatility_36'] < 0.05), 'label'] = '长期波动低'
    indicator_label2.loc[(indicator_label2['ratio_36'] > 0.9) &
                         (indicator_label2['volatility_36'] > 0.2), 'label'] = '长期波动高'
    indicator_label2 = indicator_label2[~indicator_label2['label'].isnull()]
    indicator_label2 = indicator_label2[['secucode', 'label']]
    indicator_label2['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label2, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_maximum_drawdown_label(end_date):
    indicator_data = get_indicators_and_ranking(indicator='maximum_drawdown')
    indicator_data['ratio_3'] = indicator_data['rank_3'] / indicator_data['rank_all_num_3']
    indicator_data['ratio_36'] = indicator_data['rank_36'] / indicator_data['rank_all_num_36']

    indicator_label1 = indicator_data[['secucode', 'maximum_drawdown_3', 'ratio_3']]
    indicator_label1['label'] = np.nan
    indicator_label1.loc[(indicator_label1['ratio_3'] < 0.1) &
                         (indicator_label1['maximum_drawdown_3'] < 0.05), 'label'] = '短期回撤小'
    indicator_label1.loc[(indicator_label1['ratio_3'] > 0.9) &
                         (indicator_label1['maximum_drawdown_3'] > 0.1), 'label'] = '短期回撤大'
    indicator_label1 = indicator_label1[~indicator_label1['label'].isnull()]
    indicator_label1 = indicator_label1[['secucode', 'label']]
    indicator_label1['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label1, 'zhijunfund')

    indicator_label2 = indicator_data[['secucode', 'maximum_drawdown_36', 'ratio_36']]
    indicator_label2['label'] = np.nan
    indicator_label2.loc[(indicator_label2['ratio_36'] < 0.1) &
                         (indicator_label2['maximum_drawdown_36'] < 0.15), 'label'] = '长期回撤小'
    indicator_label2.loc[(indicator_label2['ratio_36'] > 0.9) &
                         (indicator_label2['maximum_drawdown_36'] > 0.3), 'label'] = '长期回撤大'
    indicator_label2 = indicator_label2[~indicator_label2['label'].isnull()]
    indicator_label2 = indicator_label2[['secucode', 'label']]
    indicator_label2['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label2, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_sharpe_label(end_date):
    indicator_data = get_indicators_and_ranking(indicator='sharpe')
    indicator_data['ratio_3'] = indicator_data['rank_3'] / indicator_data['rank_all_num_3']
    indicator_data['ratio_36'] = indicator_data['rank_36'] / indicator_data['rank_all_num_36']

    indicator_label1 = indicator_data[['secucode', 'sharpe_6', 'ratio_6']]
    indicator_label1['label'] = np.nan
    indicator_label1.loc[(indicator_label1['ratio_6'] < 0.25) &
                         (indicator_label1['sharpe_6'] > 1), 'label'] = '短期收益稳'
    indicator_label1 = indicator_label1[~indicator_label1['label'].isnull()]
    indicator_label1 = indicator_label1[['secucode', 'label']]
    indicator_label1['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label1, 'zhijunfund')

    indicator_label2 = indicator_data[['secucode', 'sharpe_36', 'ratio_36']]
    indicator_label2['label'] = np.nan
    indicator_label2.loc[(indicator_label2['ratio_36'] < 0.25) &
                         (indicator_label2['sharpe_36'] > 1), 'label'] = '长期收益稳'
    indicator_label2 = indicator_label2[~indicator_label2['label'].isnull()]
    indicator_label2 = indicator_label2[['secucode', 'label']]
    indicator_label2['end_date'] = end_date
    DbHandleUtil.save('fund_labels_zj', indicator_label2, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_stock_concentration_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    fund_types = get_funds_types(secucodes)
    # fund_types = fund_types.rename(columns={'SecuCode': 'secucode'})
    qdii_funds = fund_types[fund_types['first_class_type'] == 'QDII基金']
    qdii_codes = qdii_funds['SecuCode'].tolist()
    non_qdii_funds = fund_types[fund_types['first_class_type'] != 'QDII基金']
    non_qdii_codes = non_qdii_funds['SecuCode'].tolist()
    start = pd.to_datetime(end_date) - relativedelta(months=6)
    qdii_assets = get_qdii_equity_assetallocations(qdii_codes, start)
    qdii_assets = qdii_assets.drop_duplicates(subset=['secucode'], keep='last')
    non_qdii_assets = get_funds_equity_assetallocations(non_qdii_codes, start)
    non_qdii_assets = non_qdii_assets.drop_duplicates(subset=['secucode'], keep='last')
    equity_assets = qdii_assets.append(non_qdii_assets)

    fund_keystock_ratio = get_fund_keystock_ratio(non_qdii_codes, start)
    fund_keystock_ratio = fund_keystock_ratio.drop_duplicates(subset=['secucode'], keep='last')
    qdii_keystock_ratio = get_qdii_keystock_ratio(qdii_codes, start)
    qdii_keystock_ratio = qdii_keystock_ratio.drop_duplicates(subset=['secucode'], keep='last')
    keystock_ratio = fund_keystock_ratio.append(qdii_keystock_ratio)

    stock_concentration = equity_assets.merge(keystock_ratio, on=['secucode', 'report_date'], how='inner')
    stock_concentration['concentration'] = stock_concentration['ratio_nv']/stock_concentration['equity_ratio']
    stock_concentration['label'] = np.nan
    stock_concentration.loc[stock_concentration['concentration'] > 0.6, 'label'] = '持股集中度高'
    stock_concentration.loc[stock_concentration['concentration'] < 0.3, 'label'] = '持股集中度低'
    stock_concentration = stock_concentration.dropna()
    stock_concentration['EndDate'] = end_date
    stock_concentration = stock_concentration.rename(columns={'secucode': 'SecuCode'})
    stock_concentration = stock_concentration.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    stock_concentration.dropna(inplace=True)
    stock_concentration = stock_concentration[['SecuCode', 'InnerCode', 'EndDate', 'label']]
    DbHandleUtil.save('fund_labels_zj', stock_concentration, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def create_industry_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    industry_concentration = get_fund_summary_industry_preference(secucodes, end_date)

    industry_concentration.dropna(inplace=True)
    industry_concentration['EndDate'] = end_date
    logger.info(industry_concentration)
    industry_concentration.loc[industry_concentration['label'] == '集中', 'label'] = '行业集中度高'
    industry_concentration.loc[industry_concentration['label'] == '分散', 'label'] = '行业集中度低'
    DbHandleUtil.save('fund_labels_zj', industry_concentration, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}

get_fund_preference
def create_bond_type_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    start = pd.to_datetime(end_date) - relativedelta(months=6)

    preference = get_fund_preference(secucodes, start, preference_type='券种', freq=0)
    preference = get_max_date_data(preference)
    preference['EndDate'] = end_date
    preference = preference.rename(columns={'preference': 'label'})
    bond_type = preference[['EndDate', 'SecuCode', 'label']]
    bond_type = bond_type.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    DbHandleUtil.save('fund_labels_zj', bond_type, 'zhijunfund')

    bond_concentration = preference.drop_duplicate(subset=['SecuCode'], keep='first')
    bond_concentration['label'] = np.nan
    bond_concentration.loc[bond_concentration['concentration']=='集中', 'label'] = '券种偏好集中'
    bond_concentration.loc[bond_concentration['concentration']=='分散', 'label'] = '券种偏好分散'
    bond_concentration = bond_concentration[['EndDate', 'InnerCode', 'SecuCode', 'label']]
    DbHandleUtil.save('fund_labels_zj', bond_concentration, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def get_stock_holding_time(port_data, period_list):

    def my_use2(data):
        result = {'ratio_nv': data['ratio_nv'].sum(), 'holding_time': len(data)/4}
        return pd.DataFrame([result])

    def my_use(data):
        date_list = data['report_date'].drop_duplicates().tolist()
        date_list.sort()
        result = pd.DataFrame()
        for period in [x for x in period_list if x < len(date_list)/4]:
            result_temp = pd.DataFrame()
            for i in range(period*4 - 1, len(date_list)):
                temp = data[(data['report_date'] <= date_list[i]) & (data['report_date'] >= date_list[i-(period*4-1)])]
                temp = temp.groupby('stock_code').apply(lambda x: my_use2(x))
                temp.sort_values('ratio_nv', inplace=True)
                temp = temp.tail(3)['holding_time'].mean()
                temp = pd.DataFrame([date_list[i], temp], index=['report_date', 'holding_time']).T
                result_temp = result_temp.append(temp)
            result_temp['period'] = period
            result = result.append(result_temp)
        return result

    label_data = port_data.groupby(['secucode']).apply(my_use)
    label_data.reset_index(inplace=True)
    del label_data['level_1']
    label_data = label_data.dropna(how='all', thresh=5)
    label_data = label_data.sort_values(by=['secucode', 'report_date'])
    label_data = label_data.drop_duplicates(subset=['secucode'], keep='last')
    return label_data


def create_stock_change_freq_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    start = pd.to_datetime(end_date) - relativedelta(months=14)
    # fund_keystocks = get_fund_keystocks_since_date(secucodes, start)
    # holding_time = get_stock_holding_time(fund_keystocks, period_list=[1])
    holding_time = get_portfolio_label_hold_time(secucodes)
    holding_time['label'] = np.nan
    holding_time.loc[holding_time['holding_time'] > 0.9, 'label'] = '调仓频率低'
    holding_time.loc[holding_time['holding_time'] < 0.6, 'label'] = '调仓频率高'
    holding_time['EndDate'] = end_date
    holding_time = holding_time[['EndDate', 'SecuCode', 'label']]
    holding_time = holding_time.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    holding_time.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', holding_time, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


# def create_fund_stock_style_label(funds, end_date):
#     secucodes = funds['secucode'].tolist()
#     start = pd.to_datetime(end_date) - relativedelta(months=6)
#     fund_stock_style = get_fund_stock_style_since_date(secucodes, start, port_type=0)
#     fund_stock_style = fund_stock_style.drop_duplicates(subset=['secucode'], keep='last')
#     fund_stock_style['label'] = np.nan
#     fund_stock_style['end_date'] = end_date
#     fund_stock_style = fund_stock_style[['end_date', 'secucode', 'label']]
#     DbHandleUtil.save('fund_labels_zj', fund_stock_style, 'zhijunfund')

def create_keystock_change_label(funds, end_date):
    secucodes = funds['SecuCode'].tolist()
    # start_date = (datetime.datetime.now() - relativedelta(months=12)).strftime('%Y-%m-%d')
    start = pd.to_datetime(end_date) - relativedelta(months=12)
    top_10_ratio = list()
    df = get_fund_keystocks_since_date(secucodes, start)

    top_10_ratio = df.groupby('secucode')['stock_code'].apply(lambda x: x.value_counts().head(10).sum()/
                                                                        (x.value_counts().sum()))
    top_10_ratio = pd.DataFrame(top_10_ratio).reset_index()
    top10_df = top_10_ratio.rename(columns={'stock_code': 'ratio'})
    # for secucode in secucodes:
    #     top_list = list()
    #     print(str(secucode) + ' is get key_holds')
    #     tmp = get_key_stocks(start, secucode)
    #     top10 = tmp.copy()
    #     if len(tmp) > 0:
    #         top10_stat = top10.stock_code.value_counts().reset_index()
    #         top10_ratio = top10_stat.head(10).stock_code.sum() / top10_stat.stock_code.sum()
    #         top_list.append(secucode)
    #         top_list.append(top10_ratio)
    #         top_10_ratio.append(top_list)
    # # 重仓股的变更频率
    # top10_df = pd.DataFrame(top_10_ratio, columns=['InnerCode', 'ratio'])
    top10_df['label'] = np.nan
    top10_df.loc[top10_df['ratio'] > 0.7, 'label'] = '重仓股不轻易改变'
    top10_df.loc[top10_df['ratio'] < 0.3, 'label'] = '重仓股变更频繁'
    top10_df = top10_df[['secucode', 'label']]
    top10_df = top10_df.rename(columns={'secucode': 'SecuCode'})
    top10_df['EndDate'] = end_date
    top10_df = top10_df.merge(funds[['SecuCode', 'InnerCode']], on='SecuCode', how='left')
    top10_df.dropna(inplace=True)
    DbHandleUtil.save('fund_labels_zj', top10_df, 'zhijunfund', ext_sql="""delete from fund_labels_zj
    where EndDate < '%s'""" % (end_date))
    return {'if_success': 'success'}


def sync_fund_labels_zj(request_id, type):
    logger.info("start exec cal_fund_labels_zj")
    funds = get_fund_duration_and_ratio_info()

    end_date = datetime.now().strftime('%Y-%m-%d')

    duration = create_duration_label(funds, end_date)  # 存续时间
    logger.info("duration label finished")
    size = create_size_label(funds, end_date)  # 规模
    logger.info("size label finished")
    inst_ratio = create_institution_ratio_label(funds, end_date)  # 机构占比
    logger.info("inst_ratio label finished")
    manager_num = create_manager_number_label(funds, end_date)  # 基金经理人数
    logger.info("manager_num label finished")
    manager_change = create_manager_change_label(funds, end_date)  # 基金经理变更
    logger.info("manager_change label finished")
    # annual_return = create_annual_return_label(end_date)
    # volatility = create_volatility_label(end_date)
    # maximum_drawdown = create_maximum_drawdown_label(end_date)
    # sharpe = create_sharpe_label(end_date)

    stock_concentration = create_stock_concentration_label(funds, end_date)
    logger.info("stock_concentration label finished")
    industry = create_industry_label(funds, end_date)
    logger.info("industry label finished")
    # bond_type = create_bond_type_label(funds, end_date)
    stock_change_freq = create_stock_change_freq_label(funds, end_date)
    logger.info("stock_change_freq label finished")
    # fund_stock_style = create_fund_stock_style_label(funds, end_date)
    keystock_change = create_keystock_change_label(funds, end_date)
    logger.info("keystock_change label finished")
    return {'if_success': 'success'}



if __name__ == '__main__':

    funds = get_fund_duration_and_ratio_info()
    end_date = datetime.now().strftime('%Y-%m-%d')
    industry = create_industry_label(funds, end_date)
    # df = sync_fund_labels_zj(request_id='111', type='111')
    print("V")

