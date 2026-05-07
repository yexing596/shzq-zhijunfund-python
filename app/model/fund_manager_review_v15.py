import pandas as pd

from app.common.log import logger
from app.model.shares_industry import *
import datetime as dt
import time
from app.repository import MF_FundManagerNew as MF_fn
from app.repository import MF_AssetAllocation as MF_Asset
from app.repository import fund_manager_index as fmi
from app.repository import MF_QDIIAssetAllocation as MF_QDAsset
from app.repository.index_daily_quote import get_indexes_data
from app.model.hk_stock_interval_return import hk_stock_interval_return_1
from app.repository.QT_TradingDayNew import *
from app.repository.SHZQ_MarketScene import get_shzq_scenarios_by_type
# %%
# 情景分析

def get_manager_scenarios_return(request_id, type, personal_id, manager_type, start_date, end_date, scenario_type):
    """
    scenario_type: 1-涨跌市; 2-大小盘; 3-价值成长
    """
    if manager_type == 0:
        result = {'fund_index_cum_return': pd.DataFrame(),
                  'scenarios_return': pd.DataFrame()}
        return result
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    if scenario_type == 1:
        scene_code = 101
    elif scenario_type == 2:
        scene_code = 102
    elif scenario_type == 3:
        scene_code = 103
    else:
        scene_code = 201

    scenarios = get_shzq_scenarios_by_type(scene_code)
    scenarios['EndDate'] = scenarios['EndDate'].fillna(pd.to_datetime(dt.date.today()))
    scenarios = scenarios[(scenarios['EndDate'] >= start_date) & (scenarios['StartDate'] <= end_date)]

    start, end = scenarios['StartDate'].min(), scenarios['EndDate'].max()
    if scenario_type in [1, 4]:
        index_codes = ['000300', '000016', '000905', '000985', 'H11001', 'Y00050JJ', 'CBA00201', 'H11025']
    elif scenario_type == 2:
        index_codes = ['000852', '399903']
    elif scenario_type == 3:
        index_codes = ['399370', '399371']

    cum_manager_r, missing_rate = manager_index_curve(personal_id, manager_type, index_codes, max(start, pd.to_datetime(start_date)),
                                                      min(end, pd.to_datetime(end_date)))
    if len(cum_manager_r) <= 1:
        result = {'fund_index_cum_return': pd.DataFrame(),
                  'scenarios_return': pd.DataFrame(),
                  'missing_rate': pd.DataFrame()}
        return result
    cum_manager_r = cum_manager_r.set_index('TradingDay')
    cum_manager_r = cum_manager_r.rename(columns={'manager_index': 'cum_manager_r'})
    manager_start, manager_end = cum_manager_r.index[1], cum_manager_r.index[-1]
    scenarios = scenarios[(scenarios['EndDate'] > manager_start) & (scenarios['StartDate'] <= manager_end)]
    scenarios_return = []
    # column_r = ['index', 'cum_manager_r'] + index_codes + ['start_date', 'end_date']
    for start in scenarios['StartDate']:
        scenario = scenarios[scenarios['StartDate'] == start]
        end, scenario_name = scenario['EndDate'].iloc[0], scenario['SceneName'].iloc[0]
        r_temp = cum_manager_r[cum_manager_r.index < start]
        if not r_temp.empty:
            start_temp = r_temp.index.max()
        else:
            start_temp = start
        period_return = cum_manager_r[(cum_manager_r.index >= start_temp) & (cum_manager_r.index <= end)] + 1
        if len(period_return) <= 1:
            # scenarios_return.append(pd.DataFrame([[scenario_name] + [np.nan] * (len(index_codes)+1) + [start, end]], columns=column_r))
            continue
        scenario_return = period_return.iloc[-1] / period_return.iloc[0] - 1
        scenario_return['start_date'] = period_return.index[1]
        scenario_return['end_date'] = period_return.index[-1]
        scenario_return = pd.DataFrame(scenario_return, columns=[scenario_name]).T.reset_index()
        scenarios_return.append(scenario_return)
    scenarios_return = pd.concat(scenarios_return).reset_index(drop=True)
    cum_manager_r = cum_manager_r.reset_index().rename(columns={'TradingDay': 'EndDate'})

    result = {'fund_index_cum_return': cum_manager_r,
              'scenarios_return': scenarios_return,
              'missing_rate': missing_rate}
    return result


def get_fund_scenarios(start_date, end_date):
    query = """SELECT Scenario, Start_Date, End_Date FROM Scenarios_Record WHERE End_Date >= '{start_date}'
    AND Start_Date <= '{end_date}' ORDER BY Start_Date asc""".format(start_date=start_date, end_date=end_date)
    scenarios = pd.read_sql(query, DbUtil.get_conn())
    return scenarios


# %%
# 前十大重仓股票
def get_manager_keystock(personal_id, end_date):
    try:
        query = """
        select stock_code SecuCode, stock_abbr ChiNameAbbr, 
        changes, ratio_nv ratio_in_nv, fund_number, total_number, industry Industry, shares_change
        from manager_keystock
        where manager_code = %s 
        and report_date = '%s'
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_top10_stock(request_id, type, personal_id, end_date):

    data_use = get_manager_keystock(personal_id, end_date)
    if data_use.empty:
        return pd.DataFrame()
    data_use = data_use.rename(columns={'changes': 'change'})
    logger.info('get_manager_keystock finish')
    # 取近一年收益率
    stock_return = get_three_month_stock_return(data_use['SecuCode'].to_list(), end_date)
    data_use = data_use.merge(stock_return[['SecuCode', 'return_12']], on='SecuCode', how='left')
    logger.info('get stock return finish')
    # 取PE
    stock_ratio = get_stock_ratio(data_use['SecuCode'].to_list(), end_date)
    data_use = data_use.merge(stock_ratio[['SecuCode', 'PE']], on='SecuCode', how='left')
    logger.info('get stock PE finish')
    all_ratio = data_use['ratio_in_nv'].sum()
    data_use['count'] = data_use['fund_number'].apply(lambda x: str(x)) + '/' + \
                        data_use['total_number'].apply(lambda x: str(x))
    share_changes = data_use['shares_change'].sum()
    if share_changes > 0:
        change_all = '上升'
    elif share_changes == 0:
        change_all = '不变'
    else:
        change_all = '下降'
    data_use = data_use[['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change', 'count', 'return_12', 'PE', 'Industry']]
    data_use = data_use.sort_values(by='ratio_in_nv', ascending=False)
    data_use0 = pd.DataFrame([['--', '--', all_ratio, change_all, '--', '--', '--', '--']], columns=data_use.columns)
    return data_use.append(data_use0)


# def get_manager_top10_stock(request_id, type, personal_id, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(pd.datetime.now())
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     a_port_data = MF_ksp.get_funds_key_stocks(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                               fund_pool['EndDate'].max())
#     qd_port_data = MF_QDpd.get_qd_funds_key_stock(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
#                                                   fund_pool['EndDate'].max())
#     port_data = pd.concat([a_port_data, qd_port_data])
#     port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
#     if len(port_data) == 0:
#         return pd.DataFrame()
#     port_data['MarketValue'] /= 100000000
#     size_data, _ = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
#     data_use = port_data[port_data['ReportDate'] == end_date]
#     if len(data_use) == 0:
#         return pd.DataFrame()
#     # data_use['SecuCode'] = data_use['SecuCode'].apply(lambda x: x.replace(' ', ''))
#     # 取基本信息和权重
#     data_use = get_stock_weight(data_use, 1).rename(columns={0: 'ratio_in_nv'})
#     data_use['ratio_in_nv'] = data_use['ratio_in_nv'] / size_data[end_date]
#     data_use = data_use.sort_values('ratio_in_nv', ascending=False).reset_index().head(10)
#     all_ratio = data_use['ratio_in_nv'].sum()
#     port_change, change_all = get_port_change(port_data)
#     data_use = data_use.merge(port_change, on='ChiNameAbbr', how='left')
#     # 取近一年收益率
#     stock_return = get_stock_return(data_use['SecuCode'].to_list())
#     data_use = data_use.merge(stock_return[['SecuCode', 'return_12']], on='SecuCode', how='left')
#     # 取PE
#     stock_ratio = get_stock_ratio(data_use['SecuCode'].to_list())
#     data_use = data_use.merge(stock_ratio[['SecuCode', 'PE']], on='SecuCode', how='left')
#     # 取行业
#     kcstock_industry = get_kcshares_industry(data_use['SecuCode'].to_list(), 'sw')
#     hstock_industry = get_hshares_industry(data_use['SecuCode'].to_list(), 'sw')
#     astock_industry = get_astock_industry(data_use['SecuCode'].to_list(), 'sw')
#     stock_industry = pd.concat([astock_industry, kcstock_industry, hstock_industry])
#     data_use = data_use.merge(stock_industry, on='SecuCode', how='left')
#     data_use0 = pd.DataFrame([['--', '--', all_ratio, '--', change_all, '--', '--', '--']], columns=data_use.columns)
#     return data_use.append(data_use0)


def period_cleaning(fund_data, fund_time):
    code_column = 'fundcode' if 'fundcode' in fund_data.columns else 'InnerCode'
    times1 = fund_time['BeginDate'][fund_data[code_column].iloc[0]]
    times2 = fund_time['EndDate'][fund_data[code_column].iloc[0]]
    try:
        times_data = fund_data[(fund_data['ReportDate'] >= times1) & (fund_data['ReportDate'] <= times2)]
    except:
        times_data = []
        for i in range(len(times1)):
            begin, end = times1.iloc[i], times2.iloc[i]
            times_data.append(fund_data[(fund_data['ReportDate'] >= begin) & (fund_data['ReportDate'] <= end)])
        times_data = pd.concat(times_data)
    return times_data


def manager_size(personal_id, begin_date, end_date):
    fund_pool = MF_fn.get_fund_pool(personal_id)
    fund_pool['EndDate'] = fund_pool['EndDate'].fillna(pd.datetime.now())
    fund_time = dict(fund_pool.set_index('InnerCode'))
    a_size_data = MF_Asset.get_funds_size_data(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                               fund_pool['EndDate'].max())
    qd_size_data = MF_QDAsset.get_funds_size_data(fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(),
                                                  fund_pool['EndDate'].max())
    size_data = pd.concat([a_size_data, qd_size_data])
    size_data = size_data.groupby('InnerCode').apply(lambda x: period_cleaning(x, fund_time))
    size_data = size_data.reset_index(drop=True)
    if len(size_data) == 0:
        return pd.DataFrame()
    result = size_data.groupby('ReportDate').apply(lambda x: x['MarketValue'].sum() / 100000000)
    result = pd.DataFrame(result, columns=['MarketValue']).reset_index().sort_values('ReportDate')
    result['change_rate'] = result['MarketValue'] / result['MarketValue'].shift(1) - 1
    result = result[(result['ReportDate'] >= begin_date) & (result['ReportDate'] <= end_date)]
    if len(result) == 0:
        return pd.DataFrame()
    funds_size_data = size_data[['InnerCode', 'ReportDate', 'MarketValue']]
    funds_size_data = funds_size_data.merge(result[['ReportDate', 'MarketValue']], on='ReportDate', how='inner')
    funds_size_data['ratio'] = funds_size_data['MarketValue_x'] / (funds_size_data['MarketValue_y'] * 100000000)
    return result.reset_index(drop=True), funds_size_data[['InnerCode', 'ReportDate', 'ratio']].rename(
        columns={'InnerCode': 'fundcode'})


def get_stock_weight(port_data, times):
    """
    获取基金基本信息数据
    :param port_data: 持仓数据
    :param times: 期数，做截止日期数据的提取还是所有数据的提取
    :return: 返回整理完成数据，单期包括：股票代码，股票简称，持仓比例，持有基金个数
    """
    port_data1 = port_data[port_data['InnerCode'].isna()]
    port_data2 = port_data[~port_data['InnerCode'].isna()]
    if times == 1:
        if port_data1.empty:
            total1 = pd.DataFrame()
            total1_funds = list()
        else:
            total1 = port_data1.groupby('SecuCode').apply(lambda x: x['MarketValue'].sum()).reset_index()
            total1 = total1.merge(port_data[['SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['SecuCode'], keep='first'), on='SecuCode', how='left')
            count1 = port_data1.groupby('SecuCode')['ChiNameAbbr'].count().reset_index().rename(
                columns={'ChiNameAbbr': 'count'})
            total1 = total1.merge(count1, on='SecuCode', how='left')
            total1_funds = port_data1['fundcode'].to_list()
        if port_data2.empty:
            total2 = pd.DataFrame()
            total2_funds = list()
        else:
            total2 = port_data2.groupby('InnerCode').apply(lambda x: x['MarketValue'].sum()).reset_index()
            total2 = total2.merge(port_data[['InnerCode', 'SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['InnerCode'], keep='first'), on='InnerCode', how='left')
            count2 = port_data2.groupby('InnerCode')['ChiNameAbbr'].count().reset_index().rename(
                columns={'ChiNameAbbr': 'count'})
            total2 = total2.merge(count2, on='InnerCode', how='left')
            total2_funds = port_data2['fundcode'].to_list()
        total = total1.append(total2)
        total = total.groupby(['SecuCode', 'ChiNameAbbr']).agg({0: 'sum', 'count': 'last'})
        total_num = len(set(total1_funds + total2_funds))
        total['count'] = total['count'].apply(lambda x: str(x) + '/' + str(total_num))
    else:
        if port_data1.empty:
            total1 = pd.DataFrame()
        else:
            total1 = port_data1.groupby(['ReportDate', 'SecuCode']).apply(
                lambda x: x['MarketValue'].sum()).reset_index()
            total1 = total1.merge(port_data[['SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['SecuCode'], keep='first'), on='SecuCode', how='left')
        if port_data2.empty:
            total2 = pd.DataFrame()
        else:
            total2 = port_data2.groupby(['ReportDate', 'InnerCode']).apply(
                lambda x: x['MarketValue'].sum()).reset_index()
            total2 = total2.merge(port_data[['InnerCode', 'SecuCode', 'ChiNameAbbr']].drop_duplicates(
                subset=['InnerCode'], keep='first'), on='InnerCode', how='left').drop(['InnerCode'], axis=1)
        total = total1.append(total2).rename(columns={0: 'MarketValue'})
        total = total.groupby(['ReportDate', 'SecuCode', 'ChiNameAbbr'])['MarketValue'].sum().reset_index()
    return total


def get_port_change(port_data):
    """:arg基金增减持数据"""
    pivot_port = port_data.pivot_table(columns='ChiNameAbbr', index='ReportDate',
                                       values='SharesHolding', aggfunc='sum').fillna(0)
    if len(pivot_port) < 2:
        return pd.DataFrame(columns=['ChiNameAbbr', 'change']), np.nan
    pivot_port = pivot_port.sort_index()
    last_time = pivot_port.index[-1]
    port_last = pivot_port.iloc[-1].reset_index()
    port_change = (pivot_port - pivot_port.shift(1)).iloc[-1].reset_index()
    port_change = port_change.merge(port_last, on='ChiNameAbbr', how='left')
    port_change.loc[(port_change[str(last_time)+'_x'] < port_change[str(last_time)+'_y'])
                    & (port_change[str(last_time)+'_x'] > 0), 'change'] = '增持'
    port_change.loc[(port_change[str(last_time)+'_x'] == port_change[str(last_time)+'_y'])
                    & (port_change[str(last_time)+'_x'] > 0), 'change'] = '新进'
    port_change.loc[port_change[str(last_time)+'_x'] < 0, 'change'] = '减持'
    port_change.loc[port_change[str(last_time)+'_x'] == 0, 'change'] = '不变'
    port_change_all = pivot_port.sum(axis=1)
    if port_change_all.iloc[-1] - port_change_all.iloc[-2] > 0:
        change_all = '上升'
    elif port_change_all.iloc[-1] - port_change_all.iloc[-2] == 0:
        change_all = '不变'
    else:
        change_all = '下降'
    return port_change[['ChiNameAbbr', 'change']], change_all


def get_three_month_stock_return(codes, end_date):
    query = """
    select InnerCode, SecuCode
    from SecuMain
    where SecuCode in %s
    and SecuCategory = 1
    """ % (str(tuple(codes)).replace(',)', ')'))
    stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    innercodes = stock_info['InnerCode'].tolist()
    logger.info('start to get A stock return')
    if len(innercodes) > 0:
        # A股
        query = """select QT.InnerCode, QT.TradingDay, QT.ChangePCTR3M / 100 return_12 from QT_Performance QT
        join (select InnerCode, max(TradingDay) TradingDay from QT_Performance
        where InnerCode in ({innercodes}) and TradingDay <= '{date}'
        group by InnerCode) dt
        on QT.InnerCode = dt.InnerCode
        and QT.TradingDay = dt.TradingDay
        where QT.InnerCode in ({innercodes})
        """.format(innercodes=','.join(str(InnerCode) for InnerCode in innercodes), date=end_date)
        astock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if not astock_return.empty:
            # astock_return = astock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
            astock_return = astock_return.reset_index(drop=True)
        else:
            astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        a_innercodes = astock_return['InnerCode'].unique().tolist()
        kc_innercodes = np.setdiff1d(innercodes, a_innercodes)
        if len(kc_innercodes) > 0:
            # 科创板
            query = """select LC.InnerCode, LC.TradingDay, LC.ChangePCTRMThree / 100 return_12 from LC_STIBPerformance LC
            join
            (
            select InnerCode, max(TradingDay) TradingDay from LC_STIBPerformance
            where InnerCode in ({innercodes}) and TradingDay <= '{date}'
            group by InnerCode) dt
            on LC.InnerCode = dt.InnerCode
            and LC.TradingDay = dt.TradingDay
            where LC.InnerCode in ({innercodes})
            """.format(innercodes=','.join(str(InnerCode) for InnerCode in kc_innercodes), date=end_date)
            kcstock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
            if not kcstock_return.empty:
                # kcstock_return = kcstock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
                kcstock_return = kcstock_return.reset_index(drop=True)
            else:
                kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        else:
            kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    else:
        astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])

    # 港股
    query = """
        select InnerCode, SecuCode
        from HK_SecuMain
        where SecuCode in %s
        and SecuMarket = 72
        and SecuCategory = 51
        """ % (str(tuple(codes)).replace(',)', ')'))
    hk_stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    hk_innercodes = hk_stock_info['InnerCode'].tolist()
    if len(hk_innercodes) > 0:
        logger.info('start to get H stock return')
        # hkstock_return = list()
        hkstock_return = hk_stock_interval_return_1(request_id='111', type='hk_stock_interval_return_1',
                                                    fund_innercode=hk_innercodes, interval='3', end_date=end_date)
        if hkstock_return.empty:
            hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        # for hk_innercode in hk_innercodes:
        #     return_12 = hk_stock_interval_return_1(request_id='111', type='hk_stock_interval_return_1',
        #                                            fund_innercode=hk_innercode, interval='3', end_date=end_date)
        #     if not isinstance(return_12, pd.DataFrame):
        #         return_12 = pd.DataFrame({'InnerCode': [hk_innercode],
        #                                   'TradingDay': [end_date], 'return_12': [return_12]})
        #         hkstock_return.append(return_12)
        # if len(hkstock_return) > 0:
        #     hkstock_return = pd.concat(hkstock_return, ignore_index=True, sort=False)
        # else:
        #     hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    else:
        hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    logger.info(hkstock_return)
    df = pd.concat([astock_return, kcstock_return, hkstock_return])
    infos = stock_info.append(hk_stock_info)
    df = df.merge(infos, on='InnerCode', how='left')
    return df


def get_six_month_stock_return(codes, end_date):
    query = """
    select InnerCode, SecuCode
    from SecuMain
    where SecuCode in %s
    and SecuCategory = 1
    """ % (str(tuple(codes)).replace(',)', ')'))
    stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    innercodes = stock_info['InnerCode'].tolist()
    logger.info('start to get A stock return')
    if len(innercodes) > 0:
        # A股
        query = """select QT.InnerCode, QT.TradingDay, QT.ChangePCTR6M / 100 return_12 from QT_Performance QT
        join (select InnerCode, max(TradingDay) TradingDay from QT_Performance
        where InnerCode in ({innercodes}) and TradingDay <= '{date}'
        and TradingDay >= date_sub('{date}',INTERVAL  15 DAY )
        group by InnerCode) dt
        on QT.InnerCode = dt.InnerCode
        and QT.TradingDay = dt.TradingDay
        where QT.InnerCode in ({innercodes})
        """.format(innercodes=','.join(str(InnerCode) for InnerCode in innercodes), date=end_date)
        astock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if not astock_return.empty:
            # astock_return = astock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
            astock_return = astock_return.reset_index(drop=True)
        else:
            astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        a_innercodes = astock_return['InnerCode'].unique().tolist()
        kc_innercodes = np.setdiff1d(innercodes, a_innercodes)
        if len(kc_innercodes) > 0:
            # 科创板
            query = """select LC.InnerCode, LC.TradingDay, LC.ChangePCTRMSix / 100 return_12 from LC_STIBPerformance LC
            join
            (
            select InnerCode, max(TradingDay) TradingDay from LC_STIBPerformance
            where InnerCode in ({innercodes}) and TradingDay <= '{date}'
            and TradingDay >= date_sub('{date}',INTERVAL  15 DAY )
            group by InnerCode) dt
            on LC.InnerCode = dt.InnerCode
            and LC.TradingDay = dt.TradingDay
            where LC.InnerCode in ({innercodes})
            """.format(innercodes=','.join(str(InnerCode) for InnerCode in kc_innercodes), date=end_date)
            kcstock_return = pd.read_sql(query, DbUtil.get_conn('jydb'))
            if not kcstock_return.empty:
                # kcstock_return = kcstock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
                kcstock_return = kcstock_return.reset_index(drop=True)
            else:
                kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        else:
            kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    else:
        astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
        kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])

    # 港股
    query = """
        select InnerCode, SecuCode
        from HK_SecuMain
        where SecuCode in %s
        and SecuMarket = 72
        and SecuCategory = 51
        """ % (str(tuple(codes)).replace(',)', ')'))
    hk_stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    hk_innercodes = hk_stock_info['InnerCode'].tolist()
    if len(hk_innercodes) > 0:
        logger.info('start to get H stock return')
        # hkstock_return = list()
        hkstock_return = hk_stock_interval_return_1(request_id='111', type='hk_stock_interval_return_1',
                                                    fund_innercode=hk_innercodes, interval='6', end_date=end_date)
        if hkstock_return.empty:
            hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    #     for hk_innercode in hk_innercodes:
    #         return_12 = hk_stock_interval_return_1(request_id='111', type='hk_stock_interval_return_1',
    #                                                fund_innercode=hk_innercode, interval='6', end_date=end_date)
    #         if not isinstance(return_12, pd.DataFrame):
    #             return_12 = pd.DataFrame({'InnerCode': [hk_innercode],
    #                                       'TradingDay': [end_date], 'return_12': [return_12]})
    #             hkstock_return.append(return_12)
    #
    #     if len(hkstock_return) > 0:
    #         hkstock_return = pd.concat(hkstock_return, ignore_index=True, sort=False)
    #     else:
    #         hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    else:
        hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
    df = pd.concat([astock_return, kcstock_return, hkstock_return])
    infos = stock_info.append(hk_stock_info)
    df = df.merge(infos, on='InnerCode', how='left')
    return df


# def get_stock_return(codes):
#     query = """
#     select InnerCode, SecuCode
#     from SecuMain
#     where SecuCode in %s
#     and SecuCategory = 1
#     """ % (str(tuple(codes)).replace(',)', ')'))
#     stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     innercodes = stock_info['InnerCode'].tolist()
#     logger.info('start to get A stock return')
#     if len(innercodes) > 0:
#         astock_return = list()
#         for innercode in innercodes:
#             logger.info(innercode)
#             query = """
#             select * from (select InnerCode, ChangePCTR12M / 100 return_12
#             from QT_Performance
#             where InnerCode = %s
#             and TradingDay >= date_sub(CURDATE(), INTERVAL 15 DAY)
#             order by TradingDay desc) r
#             limit 1
#             """ % (innercode)
#             data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#             astock_return.append(data)
#         if len(astock_return) > 0:
#             astock_return = pd.concat(astock_return, ignore_index=True, sort=False)
#         else:
#             astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#         a_innercodes = astock_return['InnerCode'].unique().tolist()
#         kc_innercodes = np.setdiff1d(innercodes, a_innercodes)
#         if len(kc_innercodes) > 0:
#             kcstock_return = list()
#             for kc_innercode in kc_innercodes:
#                 logger.info(kc_innercode)
#                 query = """
#                 select * from (select InnerCode, ChangePCTRY / 100 return_12
#                 from LC_STIBPerformance
#                 where InnerCode = %s
#                 and TradingDay >= date_sub(CURDATE(), INTERVAL 15 DAY)
#                 order by TradingDay desc) r
#                 limit 1
#                 """ % (kc_innercode)
#                 data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#                 kcstock_return.append(data)
#             if len(kcstock_return) > 0:
#                 kcstock_return = pd.concat(kcstock_return, ignore_index=True, sort=False)
#             else:
#                 kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#         else:
#             kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#     else:
#         astock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#         kcstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#     logger.info('get a stock return finish')
#     # 港股
#     query = """
#         select InnerCode, SecuCode
#         from HK_SecuMain
#         where SecuCode in %s
#         and SecuMarket = 72
#         and SecuCategory = 51
#         """ % (str(tuple(codes)).replace(',)', ')'))
#     hk_stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     hk_innercodes = hk_stock_info['InnerCode'].tolist()
#     if len(hk_innercodes) > 0:
#         logger.info('start to get H stock return')
#         hkstock_return = list()
#         for hk_innercode in hk_innercodes:
#             logger.info(hk_innercode)
#             return_12 = hk_stock_interval_return_1(request_id, type, hk_innercode, end_date=pd.datetime.today())
#             if not isinstance(return_12, pd.DataFrame):
#                 return_12 = pd.DataFrame({'InnerCode': [hk_innercode],
#                                           'TradingDay': [pd.datetime.today()], 'return_12': [return_12]})
#                 hkstock_return.append(return_12)
#         if len(hkstock_return) > 0:
#             hkstock_return = pd.concat(hkstock_return, ignore_index=True, sort=False)
#         else:
#             hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#     else:
#         hkstock_return = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'return_12'])
#     df = pd.concat([astock_return, kcstock_return, hkstock_return])
#     infos = stock_info.append(hk_stock_info)
#     df = df.merge(infos, on='InnerCode', how='left')
#     return df


def get_astock_industry(codes, industry_standard):
    if industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zjh':
        standard = 22
    else:            # industry_standard == 'sw'
        standard = 24
    query = """
    SELECT SM.SecuCode, LCEI.FirstIndustryName as Industry
    FROM SecuMain SM
    JOIN LC_ExgIndustry LCEI ON SM.CompanyCode = LCEI.CompanyCode
    WHERE SM.SecuCode in %s
    AND SM.SecuCategory = 1
    AND LCEI.Standard = %s
    AND LCEI.CancelDate is NULL
    """ % (str(tuple(codes)).replace(',)', ')'), standard)
    ashares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return ashares_industry


def get_kcshares_industry(codes, industry_standard):
    if industry_standard == 'zz':
        query = """
        select SecuCode, '其他-科创板' as Industry
        from SecuMain
        where InnerCode in ({InnerCode})
        and ListedSector = 7
        """.format(InnerCode=str(codes)[1:-1])
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 24
        else:                             # industry_standard == 'zjh':
            standard = 22
        query = """
        SELECT SM.SecuCode, LCSE.FirstIndustryName as Industry
        FROM SecuMain SM
        JOIN LC_STIBExgIndustry LCSE
        ON SM.CompanyCode = LCSE.CompanyCode
        WHERE SM.SecuCode in (%s)
        AND SM.ListedSector = 7
        AND LCSE.Standard = %s
        """ % (str(codes)[1:-1], standard)
        kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return kcshares_industry


def get_hshares_industry3(codes, industry_standard):
    if industry_standard == 'zz':
        query = """
        select SecuCode, '其他-港股' as IndustryName
        from HK_SecuMain
        where InnerCode in ({InnerCode})
        """.format(InnerCode=str(codes)[1:-1])
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    else:
        if industry_standard == 'sw':
            standard = 38
        else:                          # industry_standard == 'zjh':
            standard = 22
        query = """
        select HKSM.SecuCode, HKEI2.FirstIndustryName IndustryName
        from HK_SecuMain HKSM join HK_ExgIndustry HKEI
        on HKSM.CompanyCode = HKEI.CompanyCode
        AND HKEI.CancelDate is NULL
        and HKEI.Standard = %s
        join CT_IndustryType HKEI2
        on HKEI.IndustryNum = HKEI2.IndustryNum
        and HKEI2.IfEffected = 1
        and HKSM.InnerCode in %s
        """ % (standard, str(tuple(codes)).replace(',)', ')'))
        hshares_industry3 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return hshares_industry3


# 一级代码行业名称
def get_industry_name(IndustryCodes, standard):
    query = """
    SELECT IndustryCode, IndustryName
    from HK_IndustryCategory
    where IndustryCode in ('%s')
    and Standard = %s
    """ % ("','".join(str(code) for code in IndustryCodes), standard)
    industry_name = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return industry_name


# 取三级代码，将三级代码转换成一级代码，申万三级代码的前三个字符就是一级代码
def get_hshares_industry(codes, industry_standard):
    hshares_industry3 = get_hshares_industry3(codes, industry_standard)
    if industry_standard in ['sw', 'zjh']:
        if industry_standard == 'sw':
            # hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:3] + '000')
            # stock_industry = hshares_industry3[hshares_industry3['Industry3Code'] == hshares_industry3['IndustryCode']]
            stock_industry = hshares_industry3.rename(columns={'IndustryName': 'Industry'})[
                ['SecuCode', 'Industry']].reset_index(drop=True)
        else:                  # industry_standard == 'zjh'
            standard = 22
            hshares_industry3 = hshares_industry3.rename(columns={'IndustryName': 'Industry3Name'})
            hshares_industry3['IndustryCode'] = hshares_industry3['Industry3Code'].apply(lambda x: x[:1])
            IndustryCodes = hshares_industry3['IndustryCode'].unique()
            Industries = get_industry_name(IndustryCodes, standard)
            stock_industry = hshares_industry3.merge(Industries, on='IndustryCode', how='left')
            stock_industry = stock_industry[['InnerCode', 'IndustryName']]
            stock_industry = stock_industry.rename(columns={'IndustryName': 'Industry'})
    else:       # industry_standard == 'zz':
        stock_industry = hshares_industry3.rename(columns={'IndustryName': 'Industry'})
    return stock_industry


# PE
# def get_stock_ratio(codes):
#     query = """select SM.SecuCode, LC.TradingDay, LC.PE from LC_DIndicesForValuation LC inner join SecuMain SM
#     on SM.InnerCode = LC.InnerCode where SM.SecuCode in ({codes}) and TradingDay >= '{start}'""".format(
#         codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
#     stock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     if not stock_ratio.empty:
#         stock_ratio = stock_ratio.groupby('SecuCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
#         stock_ratio = stock_ratio.reset_index(drop=True)
#     else:
#         stock_ratio = pd.DataFrame(columns=['SecuCode', 'TradingDay', 'PE'])
#     query = """select SM.SecuCode, LC.TradingDay, LC.PETTM PE from LC_STIBDIndiForValue LC inner join SecuMain SM
#     on SM.InnerCode = LC.InnerCode where SM.SecuCode in ({codes}) and TradingDay >= '{start}'""".format(
#         codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
#     kcstock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     if not kcstock_ratio.empty:
#         kcstock_ratio = kcstock_ratio.groupby('SecuCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
#         kcstock_ratio = kcstock_ratio.reset_index(drop=True)
#     else:
#         kcstock_ratio = pd.DataFrame(columns=['SecuCode', 'TradingDay', 'PE'])
#     query = """select SM.SecuCode, LC.TradingDay, LC.PETTM PE from QT_HKDailyQuoteIndex LC inner join HK_SecuMain SM
#     on SM.InnerCode = LC.InnerCode where SM.SecuCode in ({codes}) and TradingDay >= '{start}'""".format(
#         codes=str(codes)[1:-1], start=pd.datetime.today() - pd.DateOffset(days=15))
#     hstock_ratio = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     if not hstock_ratio.empty:
#         hstock_ratio = hstock_ratio.groupby('SecuCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
#         hstock_ratio = hstock_ratio.reset_index(drop=True)
#     else:
#         hstock_ratio = pd.DataFrame(columns=['SecuCode', 'TradingDay', 'PE'])
#     return pd.concat([stock_ratio, kcstock_ratio, hstock_ratio])

'''
def get_stock_ratio(codes):
    query = """
        select InnerCode, SecuCode
        from SecuMain
        where SecuCode in %s
        and SecuCategory = 1
        """ % (str(tuple(codes)).replace(',)', ')'))
    stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    innercodes = stock_info['InnerCode'].tolist()
    logger.info('start to get A stock PE')
    if len(innercodes) > 0:
        astock_pe = list()
        for innercode in innercodes:
            logger.info(innercode)
            query = """
            select InnerCode, TradingDay, PE
            from LC_DIndicesForValuation
            where InnerCode = %s
            order by TradingDay desc 
            limit 1
            """ % (innercode)
            data = pd.read_sql(query, DbUtil.get_conn('jydb'))
            astock_pe.append(data)
        if len(astock_pe) > 0:
            astock_pe = pd.concat(astock_pe, ignore_index=True, sort=False)
        else:
            astock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        a_innercodes = astock_pe['InnerCode'].unique().tolist()
        kc_innercodes = np.setdiff1d(innercodes, a_innercodes)
        if len(kc_innercodes) > 0:
            kcstock_pe = list()
            for kc_innercode in kc_innercodes:
                logger.info(kc_innercode)
                query = """
                select InnerCode, TradingDay, PETTM PE
                from LC_STIBDIndiForValue
                where InnerCode = %s
                order by TradingDay desc
                limit 1
                """ % (kc_innercode)
                data = pd.read_sql(query, DbUtil.get_conn('jydb'))
                kcstock_pe.append(data)
            if len(kcstock_pe) > 0:
                kcstock_pe = pd.concat(kcstock_pe, ignore_index=True, sort=False)
            else:
                kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        else:
            kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    else:
        astock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    logger.info('get a stock pe finish')
    # 港股
    query = """
        select InnerCode, SecuCode
        from HK_SecuMain
        where SecuCode in %s
        and SecuMarket = 72
        and SecuCategory = 51
        """ % (str(tuple(codes)).replace(',)', ')'))
    hk_stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    hk_innercodes = hk_stock_info['InnerCode'].tolist()
    if len(hk_innercodes) > 0:
        logger.info('start to get H stock PE')
        hkstock_pe = list()
        for hk_innercode in hk_innercodes:
            logger.info(hk_innercode)
            query = """
            select InnerCode, TradingDay, PETTM PE 
            from QT_HKDailyQuoteIndex
            where InnerCode = %s
            order by TradingDay desc 
            limit 1
            """ % (hk_innercode)
            data = pd.read_sql(query, DbUtil.get_conn('jydb'))
            hkstock_pe.append(data)
        if len(hkstock_pe) > 0:
            hkstock_pe = pd.concat(hkstock_pe, ignore_index=True, sort=False)
        else:
            hkstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    else:
        hkstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    return pd.concat([astock_pe, kcstock_pe, hkstock_pe])
'''

def get_stock_ratio(codes, end_date):
    query = """
        select InnerCode, SecuCode
        from SecuMain
        where SecuCode in %s
        and SecuCategory = 1
        """ % (str(tuple(codes)).replace(',)', ')'))
    stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    innercodes = stock_info['InnerCode'].tolist()
    logger.info('start to get A stock PE')
    if len(innercodes) > 0:
        query = """
        select QT.innercode InnerCode, QT.tradingday TradingDay, QT.pe PE from stock_valuation QT
        join (select innercode InnerCode, max(tradingday) TradingDay from stock_valuation
        where innercode in ({innercodes}) and tradingday <= '{date}'
        and tradingday >= date_sub('{date}',INTERVAL  15 DAY )
        group by innercode) dt
        on QT.innercode = dt.InnerCode
        and QT.tradingday = dt.TradingDay
        where QT.innercode in ({innercodes})
        """.format(innercodes=','.join(str(InnerCode) for InnerCode in innercodes), date=end_date)
        astock_pe = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not astock_pe.empty:
            # astock_return = astock_return.groupby('InnerCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])
            astock_pe = astock_pe.reset_index(drop=True)
        else:
            astock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        a_innercodes = astock_pe['InnerCode'].unique().tolist()
        kc_innercodes = np.setdiff1d(innercodes, a_innercodes)
        if len(kc_innercodes) > 0:
            query = """select LC.innercode InnerCode, LC.tradingday TradingDay, LC.pe PE from stock_valuation LC
                        join
                        (
                        select innercode InnerCode, max(tradingday) TradingDay from stock_valuation
                        where innercode in ({innercodes}) and tradingday <= '{date}'
                        and tradingday >= date_sub('{date}',INTERVAL  15 DAY )
                        group by innercode) dt
                        on LC.innercode = dt.InnerCode
                        and LC.tradingday = dt.TradingDay
                        where LC.innercode in ({innercodes})
                        """.format(innercodes=','.join(str(InnerCode) for InnerCode in kc_innercodes), date=end_date)
            kcstock_pe = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            if kcstock_pe.empty:
                kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        else:
            kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    else:
        astock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
        kcstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])

    logger.info('get a stock pe finish')
    # 港股
    query = """
        select InnerCode, SecuCode
        from HK_SecuMain
        where SecuCode in %s
        and SecuMarket = 72
        and SecuCategory = 51
        """ % (str(tuple(codes)).replace(',)', ')'))
    hk_stock_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    hk_innercodes = hk_stock_info['InnerCode'].tolist()
    if len(hk_innercodes) > 0:
        logger.info('start to get H stock PE')
        query = """
        select LC.innercode InnerCode, LC.tradingday TradingDay, LC.pe PE from stock_valuation LC
        join
        (
        select innercode, max(tradingday) TradingDay from stock_valuation
        where innercode in ({innercodes}) and tradingday <= '{date}'
        and tradingday >= date_sub('{date}',INTERVAL  15 DAY )
        group by innercode) dt
        on LC.innercode = dt.InnerCode
        and LC.tradingday = dt.TradingDay
        where LC.innercode in ({innercodes})
        """.format(innercodes=','.join(str(InnerCode) for InnerCode in hk_innercodes), date=end_date)
        hkstock_pe = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if hkstock_pe.empty:
            hkstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    else:
        hkstock_pe = pd.DataFrame(columns=['InnerCode', 'TradingDay', 'PE'])
    df = pd.concat([astock_pe, kcstock_pe, hkstock_pe])
    infos = stock_info.append(hk_stock_info)
    df = df.merge(infos, on='InnerCode', how='left')
    return df

# %%
# 前五大重仓债券
def get_manager_keybond(personal_id, end_date):
    try:
        query = """
        select bond_code SecuCode, bond_abbr ChiNameAbbr, 
        changes, ratio_nv ratio_in_nv, volume_change
        from manager_keybond
        where manager_code = %s 
        and report_date = '%s'
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_top5_bond(request_id, type, personal_id, end_date):
    data_use = get_manager_keybond(personal_id, end_date)
    data_use = data_use.rename(columns={'changes': 'change'})
    all_ratio = data_use['ratio_in_nv'].sum()
    bond_codes = data_use['SecuCode'].unique().tolist()
    if len(bond_codes) == 0:
        return pd.DataFrame()
    last4_port = get_last4_bond_port(personal_id, bond_codes, end_date)
    data_use = data_use.merge(last4_port, on='SecuCode', how='left')
    volume_changes = data_use['volume_change'].sum()
    if volume_changes > 0:
        change_all = '上升'
    elif volume_changes == 0:
        change_all = '不变'
    else:
        change_all = '下降'
    data_use0 = pd.DataFrame([['--', '--', all_ratio, change_all]],
                             columns=['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change'])
    data_use = data_use.sort_values(by='ratio_in_nv', ascending=False)
    data_use = data_use.append(data_use0)
    data_use = data_use.replace({None: np.nan})
    data_use1 = data_use[['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change']].reset_index(drop=True)
    data_use2 = data_use[['last_{i}'.format(i=i) for i in range(4, 0, -1)]].values

    data_use = {k: dict(v) for k, v in data_use1.items()}
    data_use2 = {k: list(v) for k, v in dict(enumerate(data_use2)).items()}
    data_use['last'] = data_use2

    return data_use


# def get_manager_top5_bond(request_id, type, personal_id, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(pd.datetime.now())
#     port_data = pd.DataFrame()
#     for i in fund_pool.index:
#         port_data = port_data.append(MF_bpd.get_key_bonds(
#             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#         port_data = port_data.append(MF_QDpd.get_key_bonds(
#             fund_pool['InnerCode'][i], fund_pool['BeginDate'][i], fund_pool['EndDate'][i]))
#     if len(port_data) == 0:
#         return pd.DataFrame()
#     port_data['MarketValue'] /= 100000000
#     size_data, funds_size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
#     data_use = port_data[port_data['ReportDate'] == end_date]
#     if len(data_use) == 0:
#         return pd.DataFrame()
#     # 取基本信息和权重
#     data_use0 = data_use.groupby('SecuCode')['MarketValue'].sum().reset_index()
#     data_use = data_use0.merge(data_use[['SecuCode', 'ChiNameAbbr']].drop_duplicates(subset=['SecuCode'], keep='first'),
#                                on='SecuCode', how='left')
#     data_use['ratio_in_nv'] = data_use['MarketValue'] / size_data[end_date]
#     data_use = data_use.sort_values('ratio_in_nv', ascending=False).reset_index(drop=True).head(5)
#     all_ratio = data_use['ratio_in_nv'].sum()
#     port_change, change_all = get_port_change(port_data)
#     data_use = data_use.merge(port_change, on='ChiNameAbbr', how='left')
#     # 近四期走势
#     port_data = port_data.reset_index(drop=True).merge(funds_size_data, on=['fundcode', 'ReportDate'], how='inner')
#     last4_port = get_last4_port(port_data[port_data['SecuCode'].isin(data_use['SecuCode'].to_list())])
#     data_use = data_use.merge(last4_port, on='ChiNameAbbr', how='left')
#     data_use0 = pd.DataFrame([['--', '--', '--', all_ratio, change_all, '--', '--', '--', '--']],
#                              columns=data_use.columns)
#     data_use = data_use.append(data_use0)
#     data_use1 = data_use[['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change']].reset_index(drop=True)
#     data_use2 = data_use[['last_{i}'.format(i=i) for i in range(4, 0, -1)]].values
#     data_use = {k: dict(v) for k, v in data_use1.items()}
#     data_use2 = {k: list(v) for k, v in dict(enumerate(data_use2)).items()}
#     data_use['last'] = data_use2
#     return data_use


def get_manager_stockdetail_by_dates(stock_codes, report_dates, manager_code):
    try:
        query = """
        select stock_code SecuCode, report_date, ratio_nv
        from manager_stockdetail
        where stock_code in %s 
        and manager_code = %s 
        and report_date in %s
        """ % (str(tuple(stock_codes)).replace(',)', ')'), manager_code, str(tuple(report_dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['report_date', 'SecuCode'])
        return data
    finally:
        pass


def get_manager_keybonds_by_dates(bond_codes, report_dates, manager_code):
    try:
        query = """
        select bond_code SecuCode, report_date, ratio_nv
        from manager_keybond
        where bond_code in %s 
        and manager_code = %s 
        and report_date in %s
        """ % (str(tuple(bond_codes)).replace(',)', ')'), manager_code, str(tuple(report_dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['report_date', 'SecuCode'])
        return data
    finally:
        pass


def get_last4_port(manager_code, stock_codes, end_date):
    end_date = pd.to_datetime(end_date)
    month = end_date.month
    if month == 6:
        report_dates = pd.to_datetime([dt.date(end_date.year - 2, 12, 31), dt.date(end_date.year - 1, 6, 30), \
                                       dt.date(end_date.year - 1, 12, 31), end_date])
    elif month == 12:
        report_dates = pd.to_datetime([dt.date(end_date.year - 1, 6, 30), dt.date(end_date.year - 1, 12, 31), \
                                       dt.date(end_date.year, 6, 30), end_date])
    data = get_manager_stockdetail_by_dates(stock_codes, report_dates, manager_code)
    pivot_port = data.pivot_table(columns='SecuCode', index='report_date',
                                  values='ratio_nv', aggfunc='sum').fillna(0)
    pivot_port = pivot_port.sort_index()
    pivot_port = pivot_port.iloc[-4:]
    all_time = ['last_{i}'.format(i=i) for i in range(4, 0, -1)]
    if len(pivot_port) < 4:
        prev_port = pd.DataFrame(columns=pivot_port.columns, index=all_time[:4 - len(pivot_port)]).fillna(0)
        pivot_port.index = all_time[4 - len(pivot_port):]
        pivot_port = prev_port.append(pivot_port)
    else:
        pivot_port.index = all_time
    return pivot_port.T.reset_index()


def get_last4_bond_port(manager_code, bond_codes, end_date):
    end_date = pd.to_datetime(end_date)
    month = end_date.month
    if month == 3:
        report_dates = pd.to_datetime([dt.date(end_date.year - 1, 6, 30), dt.date(end_date.year - 1, 9, 30), \
                                       dt.date(end_date.year - 1, 12, 31), end_date])
    elif month == 6:
        report_dates = pd.to_datetime([dt.date(end_date.year - 1, 9, 30), dt.date(end_date.year - 1, 12, 31), \
                                       dt.date(end_date.year, 3, 31), end_date])
    elif month == 9:
        report_dates = pd.to_datetime([dt.date(end_date.year - 1, 12, 31), dt.date(end_date.year, 3, 31), \
                                       dt.date(end_date.year, 6, 30), end_date])
    elif month == 12:
        report_dates = pd.to_datetime([dt.date(end_date.year, 3, 31), dt.date(end_date.year, 6, 30), \
                                       dt.date(end_date.year, 9, 30), end_date])
    data = get_manager_keybonds_by_dates(bond_codes, report_dates, manager_code)
    pivot_port = data.pivot_table(columns='SecuCode', index='report_date',
                                  values='ratio_nv', aggfunc='sum').fillna(0)
    pivot_port = pivot_port.sort_index()
    pivot_port = pivot_port.iloc[-4:]
    all_time = ['last_{i}'.format(i=i) for i in range(4, 0, -1)]
    if len(pivot_port) < 4:
        prev_port = pd.DataFrame(columns=pivot_port.columns, index=all_time[:4 - len(pivot_port)]).fillna(0)
        pivot_port.index = all_time[4 - len(pivot_port):]
        pivot_port = prev_port.append(pivot_port)
    else:
        pivot_port.index = all_time
    return pivot_port.T.reset_index()

# def get_last4_port(port_data):
#     port_data['RatioInNV'] = port_data['RatioInNV'] * port_data['ratio']
#     pivot_port = port_data.pivot_table(columns='ChiNameAbbr', index='ReportDate',
#                                        values='RatioInNV', aggfunc='sum').fillna(0)
#     pivot_port = pivot_port.sort_index()
#     pivot_port = pivot_port.iloc[-4:]
#     all_time = ['last_{i}'.format(i=i) for i in range(4, 0, -1)]
#     if len(pivot_port) < 4:
#         prev_port = pd.DataFrame(columns=pivot_port.columns, index=all_time[:4 - len(pivot_port)]).fillna(0)
#         pivot_port.index = all_time[4 - len(pivot_port):]
#         pivot_port = prev_port.append(pivot_port)
#     else:
#         pivot_port.index = all_time
#     return pivot_port.T.reset_index()


# 全部持仓
def get_manager_stockdetail(personal_id, end_date):
    try:
        query = """
        select stock_code SecuCode, stock_abbr ChiNameAbbr, 
        changes, ratio_nv ratio_in_nv,  industry Industry, shares_change
        from manager_stockdetail
        where manager_code = %s 
        and report_date = '%s'
        """ % (personal_id, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager_all_stock(request_id, type, personal_id, end_date):
    a = time.time()
    data_use = get_manager_stockdetail(personal_id, end_date)
    if data_use.empty:
        return pd.DataFrame()
    data_use = data_use.rename(columns={'changes': 'change'})
    b = time.time()
    stock_codes = data_use['SecuCode'].tolist()
    logger.info('number of stocks: %s' % (len(stock_codes)))
    logger.info('get_manager_stockdetail finish, time: %s' % (b-a))
    # 取近一年收益率
    a = time.time()
    stock_return = get_six_month_stock_return(data_use['SecuCode'].to_list(), end_date)
    data_use = data_use.merge(stock_return[['SecuCode', 'return_12']], on='SecuCode', how='left')
    b = time.time()
    logger.info('get stock return finish, time: %s' % (b-a))
    # 取PE
    a = time.time()
    stock_ratio = get_stock_ratio(data_use['SecuCode'].to_list(), end_date)
    data_use = data_use.merge(stock_ratio[['SecuCode', 'PE']], on='SecuCode', how='left')
    b = time.time()
    logger.info('get stock PE finish, time: %s' % (b-a))
    a = time.time()
    last4_port = get_last4_port(personal_id, stock_codes, end_date)
    b = time.time()
    logger.info('get last4_portn finish, time: %s' % (b - a))
    data_use = data_use.merge(last4_port, on='SecuCode', how='left')
    data_use = data_use.sort_values(by='ratio_in_nv', ascending=False)
    data_use = data_use.replace({None: np.nan})
    data_use1 = data_use[['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change',
                          'return_12', 'PE', 'Industry']].reset_index(drop=True)
    data_use2 = data_use[['last_{i}'.format(i=i) for i in range(4, 0, -1)]].values
    data_use = {k: dict(v) for k, v in data_use1.items()}
    data_use2 = {k: list(v) for k, v in dict(enumerate(data_use2)).items()}
    data_use['last'] = data_use2


    return data_use



# def get_manager_all_stock(request_id, type, personal_id, end_date):
#     fund_pool = MF_fn.get_fund_pool(personal_id)
#     fund_pool['EndDate'] = fund_pool['EndDate'].fillna(pd.datetime.now())
#     fund_time = dict(fund_pool.set_index('InnerCode'))
#     port_data = MF_spd.get_funds_stock_details(
#         fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
#     qd_port_data = MF_QDpd.get_funds_stock_details(
#         fund_pool['InnerCode'].to_list(), fund_pool['BeginDate'].min(), fund_pool['EndDate'].max())
#     port_data = port_data.append(qd_port_data)
#     if len(port_data) == 0:
#         return pd.DataFrame()
#     port_data = port_data.groupby('fundcode').apply(lambda x: period_cleaning(x, fund_time))
#     port_data['MarketValue'] /= 100000000
#     size_data, funds_size_data = manager_size(personal_id, port_data['ReportDate'].min(), end_date)
#     if len(size_data) == 0:
#         return pd.DataFrame()
#     size_data = pd.Series(size_data.MarketValue.tolist(), index=size_data.ReportDate)
#     data_use = port_data[port_data['ReportDate'] == end_date]
#     if len(data_use) == 0:
#         return pd.DataFrame()
#     # 取基本信息和权重
#     data_use = get_stock_weight(data_use, 1).rename(columns={0: 'ratio_in_nv'})
#     data_use['ratio_in_nv'] = data_use['ratio_in_nv'] / size_data[end_date]
#     data_use = data_use.sort_values('ratio_in_nv', ascending=False).reset_index()
#     port_change, change_all = get_port_change(port_data)
#     data_use = data_use.merge(port_change, on='ChiNameAbbr', how='left')
#     # 取近一年收益率
#     stock_return = get_stock_return(data_use['SecuCode'].to_list())
#     data_use = data_use.merge(stock_return[['SecuCode', 'return_12']], on='SecuCode', how='left')
#     # 取PE
#     stock_ratio = get_stock_ratio(data_use['SecuCode'].to_list())
#     data_use = data_use.merge(stock_ratio[['SecuCode', 'PE']], on='SecuCode', how='left')
#     # 取行业
#     kcstock_industry = get_kcshares_industry(data_use['SecuCode'].to_list(), 'sw')
#     hstock_industry = get_hshares_industry(data_use['SecuCode'].to_list(), 'sw')
#     astock_industry = get_astock_industry(data_use['SecuCode'].to_list(), 'sw')
#     stock_industry = pd.concat([astock_industry, kcstock_industry, hstock_industry])
#     data_use = data_use.merge(stock_industry, on='SecuCode', how='left')
#     # 近四期走势
#     port_data = port_data.reset_index(drop=True).merge(funds_size_data, on=['fundcode', 'ReportDate'], how='inner')
#     last4_port = get_last4_port(port_data[port_data['SecuCode'].isin(data_use['SecuCode'].to_list())])
#     data_use = data_use.merge(last4_port, on='ChiNameAbbr', how='left')
#     data_use1 = data_use[['SecuCode', 'ChiNameAbbr', 'ratio_in_nv', 'change',
#                           'return_12', 'PE', 'Industry']].reset_index(drop=True)
#     data_use2 = data_use[['last_{i}'.format(i=i) for i in range(4, 0, -1)]].values
#     data_use = {k: dict(v) for k, v in data_use1.items()}
#     data_use2 = {k: list(v) for k, v in dict(enumerate(data_use2)).items()}
#     data_use['last'] = data_use2
#     return data_use


def get_manager_power(request_id, type, personal_id, manager_type, end_date):
    end_date = pd.to_datetime(end_date)
    manager_year = get_manager_year(personal_id, end_date)
    manager_size0 = get_manager_size(personal_id, end_date)
    return {** manager_year, ** manager_size0}


def get_manager_year(personal_id, end_date):
    today = pd.to_datetime(dt.date.today())
    if end_date == today:
        query1 = """select EmploymentAll / 12 years,EndDate,Incumbent  from MF_ManagerExperience where PersonalCode = {id}
        """.format(id=personal_id)
        year0 = pd.read_sql(query1, DbUtil.get_conn('jydb'))
        years = year0[year0['Incumbent'] == 1]
        if years.empty:
            year0 = year0[(year0['Incumbent'] == 0) & (year0['EndDate'] == year0['EndDate'].max())]
            if year0.empty:
                return {}
            query2 = """
            select PersonalCode, EmploymentAll / 12 years from MF_ManagerExperience where Incumbent = 1
            union
            select mf.PersonalCode, mf.EmploymentAll / 12 years from MF_ManagerExperience  mf join
                (select PersonalCode, max(EndDate) EndDate from MF_ManagerExperience where Incumbent = 0 group by PersonalCode) sc
                on mf.PersonalCode = sc.PersonalCode and mf.EndDate = sc.EndDate and mf.Incumbent = 0
            """
        else:
            year0 = years
            query2 = """select PersonalCode, EmploymentAll / 12 years from MF_ManagerExperience where Incumbent = 1"""

        years = pd.read_sql(query2, DbUtil.get_conn('jydb'))
        date = end_date.strftime('%Y-%m-%d')
    else:
        query1 = """
        select end_date, management_time/365 years from manager_termtime
        where end_date = (select max(end_date) from manager_termtime where end_date <= '%s'
        and manager_code = %s)
        and manager_code = %s
        """ % (end_date, personal_id, personal_id)
        year0 = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        if year0.empty:
            return {}
        query2 = """
        select end_date, management_time/365 years from manager_termtime
        where end_date = (select max(end_date) from manager_termtime where end_date <= '%s'
        and manager_code = %s)
        """ % (end_date, personal_id)
        years = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
        date = years['end_date'].iloc[0].strftime('%Y-%m-%d')

    year0 = year0['years'].iloc[0]
    if year0 < 1:
        manager_year = '0_1'
    elif year0 < 3:
        manager_year = '1_3'
    elif year0 < 5:
        manager_year = '3_5'
    elif year0 < 7:
        manager_year = '5_7'
    elif year0 < 10:
        manager_year = '7_10'
    else:
        manager_year = '100'
    count01 = len(years[years['years'] < 1])
    count13 = len(years[(years['years'] >= 1) & (years['years'] < 3)])
    count35 = len(years[(years['years'] >= 3) & (years['years'] < 5)])
    count57 = len(years[(years['years'] >= 5) & (years['years'] < 7)])
    count710 = len(years[(years['years'] >= 7) & (years['years'] < 10)])
    count10 = len(years[years['years'] >= 10])
    return {'count': [count01, count13, count35, count57, count710, count10],
            'manager_year': manager_year, 'year_date': date}


def get_manager_size(personal_id, end_date):
    today = pd.to_datetime(dt.date.today())
    if end_date == today:
        query1 = """select size / 100000000 years,ListedState from fund_manager_information
        where  PersonalCode = {id}""".format(id=personal_id)
        query2 = """select PersonalCode, size / 100000000 years from fund_manager_information where ListedState = 1"""
        year0 = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        if year0.empty:
            return {}
        ListedState = year0['ListedState'].iloc[0]
        if ListedState == 0:
            query2 = """select PersonalCode, size / 100000000 years from fund_manager_information"""
        years = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    else:
        query1 = """
        select manager_code PersonalCode, size/100000000 years
        from manager_size
        where report_date = (select max(report_date) from manager_size where manager_code = %s 
        and report_date <= '%s')
        and manager_code = %s
        """ % (personal_id, end_date, personal_id)
        query2 = """
        select report_date, manager_code PersonalCode, size/100000000 years
        from manager_size
        where report_date = (select max(report_date) from manager_size where manager_code = %s 
        and report_date <= '%s')
        """ % (personal_id, end_date)
        year0 = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        years = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    year0 = year0['years'].iloc[0]
    if year0 is None:
        querys = """SELECT size / 100000000 years
            FROM manager_size
            WHERE manager_code = {} order by report_date desc  limit 1""".format(personal_id)
        year0 = pd.read_sql(querys, DbUtil.get_conn('zhijunfund'))['years'].iloc[0]
    if end_date == today:
        date = end_date.strftime('%Y-%m-%d')
    else:
        date = years['report_date'].iloc[0].strftime('%Y-%m-%d')
    if year0 < 10:
        manager_year = '0_10'
    elif year0 < 20:
        manager_year = '10_20'
    elif year0 < 50:
        manager_year = '20_50'
    elif year0 < 100:
        manager_year = '50_100'
    elif year0 < 300:
        manager_year = '100_300'
    else:
        manager_year = '1000'
    count01 = len(years[years['years'] < 10])
    count13 = len(years[(years['years'] >= 10) & (years['years'] < 20)])
    count35 = len(years[(years['years'] >= 20) & (years['years'] < 50)])
    count57 = len(years[(years['years'] >= 50) & (years['years'] < 100)])
    count710 = len(years[(years['years'] >= 100) & (years['years'] < 300)])
    count10 = len(years[years['years'] >= 300])
    return {'count_size': [count01, count13, count35, count57, count710, count10],
            'manager_size': manager_year, 'size_date': date}


# def index_price(codes, sdate, edate):
#     query = """
#         select distinct s.SecuCode, s.SecuAbbr, q.ClosePrice, q.TradingDay, q.PrevClosePrice
#         from QT_IndexQuote q inner join SecuMain s on q.InnerCode=s.InnerCode and s.SecuCode in (%s)
#         and q.Tradingday<='%s' and q.Tradingday>='%s' order by Tradingday;
#         """ % (str(codes)[1:-1], edate, sdate)
#     index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     return index_data


def manager_index_curve(personal_id, manager_type, index_codes, begin, end):
    manager_type = int(manager_type)
    manager_data = fmi.get_manager_index(personal_id, manager_type)
    if len(manager_data) == 0:
        return pd.DataFrame()
    # manager_sub = manager_data[manager_data['TradingDay'] < begin]
    # if not manager_sub.empty:
    begin = get_last_tradingday_before_date(manager_data[manager_data['TradingDay'] >= begin]['TradingDay'].min())
    index_data = get_indexes_data(index_codes, begin, manager_data['TradingDay'].max())
    tradingdays = get_trading_days(begin, manager_data['TradingDay'].max())
    index_data = index_data.merge(tradingdays, on='TradingDay', how='inner')
    index_data = index_data.sort_values(by=['SecuCode', 'TradingDay'])
    index_data['r_base'] = index_data.groupby('SecuCode')['ClosePrice'].apply(lambda x: x/x.shift(1) - 1)
    # index_data = index_price(index_codes, manager_data['TradingDay'].min(), manager_data['TradingDay'].max())
    index_data['r_base'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
    index_data = index_data.pivot_table(index='TradingDay', columns='SecuCode', values='r_base')
    manager_data = pd.merge(manager_data, index_data.reset_index(), on='TradingDay', how='right')
    # manager_data = manager_data.fillna(0)
    manager_data = manager_data[(manager_data['TradingDay'] > begin) &
                                (manager_data['TradingDay'] <= end)]
    total_length = len(manager_data)
    if manager_data.empty:
        return pd.DataFrame()
    manager_data = manager_data.set_index('TradingDay')
    manager_begin = pd.DataFrame(data=0, columns=manager_data.columns, index=[begin])
    manager_data = manager_data.append(manager_begin)
    manager_data.index.name = 'TradingDay'
    manager_data = manager_data.sort_index().reset_index()

    # manager_data.loc[manager_data.index[0], ['manager_index_r'] + list(index_data.columns)] = 0
    manager_data['manager_index'] = (manager_data['manager_index_r'] + 1).cumprod() - 1
    manager_data[index_data.columns] = (manager_data[index_data.columns] + 1).cumprod() - 1
    manager_data = manager_data[['TradingDay', 'manager_index'] + list(index_data.columns)]
    missing_rate = len(manager_data[manager_data['manager_index'].isnull()]) / total_length
    return manager_data, missing_rate


if __name__ == '__main__':
    end_date= "2025-09-05"
    request_id = 111
    type = 222
    exec_type = "sync"
    manager_type = 102
    personal_id=101013749
    scenario_type= 4
    start_date ="2019-02-25"
    import time
    a = time.time()
    # df = get_manager_top10_stock(request_id, type, personal_id, end_date)
    df = get_manager_scenarios_return(request_id, type, personal_id, manager_type, start_date, end_date, scenario_type)
    print(df)
    b = time.time()
    print(b-a)