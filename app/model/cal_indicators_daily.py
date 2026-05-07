import pandas as pd
import numpy as np

from app.common.log import logger
from app.repository.fund_manager_index import get_manager_index_not_fill
from app.repository.fund_manager_index_topsis import get_manager_index_subclass
from app.repository import index_daily_quote as QT_index
from dateutil.relativedelta import relativedelta
from app.utils import *
from datetime import datetime
from app.model import manager_track_error_history as mteh
from app.repository.fund_type_category import get_fund_type_category

#回撤率
def max_retrace(net_list):

    max_data = ((np.maximum.accumulate(net_list) - net_list) / np.maximum.accumulate(net_list)).max()

    return max_data


def sharpe(relist):
    if np.std(np.log(relist + 1)) == 0:
        return np.nan
    else:
        std = (np.mean(np.log(relist + 1)) - 0.03 / 252) / np.std(np.log(relist + 1), ddof=1) * 252 ** 0.5
        return std if abs(std) <= 999 else std/abs(std) * 999

# for tracking error, run volatility() on manager_type==4. syl
def volatility(relist):
    return np.std(np.log(relist + 1), ddof=1) * 252 ** 0.5


def get_manager_type(manager_codes):
    try:
        query = """
        select mt.PersonalCode, mt.manager_type
        from fund_manager_type_topsis mt
        join (select PersonalCode, max(TradingDay) TradingDay
        from fund_manager_type_topsis where PersonalCode in %s 
        and TradingDay >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        group by PersonalCode) pt
        on mt.PersonalCode = pt.PersonalCode
        and mt.TradingDay = pt.TradingDay
        where mt.PersonalCode in %s 
        """ % (str(tuple(manager_codes)).replace(',)', ')'),
               str(tuple(manager_codes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def cal_indicators_1():
    indicator_list = ['annual_return_', 'ex_annual_return_', 'interval_return_',
                      'maximum_drawdown_', 'sharpe_', 'volatility_']
    neg_indicators = ['maximum_drawdown_', 'volatility_']
    begin = '2000-01-01'
    manager_data = get_manager_index_not_fill(begin)
    manager_codes = manager_data.PersonalCode.unique().tolist()
    latest_type = get_manager_type(manager_codes)
    # latest_type = manager_data.groupby('PersonalCode').apply(lambda x: x[x['TradingDay'] == x['TradingDay'].max()])['manager_type'].reset_index()
    manager_data = manager_data.merge(latest_type, on=['PersonalCode'])
    # manager_data = manager_data.drop(columns=['manager_type_x', 'level_1'])
    # manager_data = manager_data.rename(columns={'manager_type_y': 'manager_type'})
    index_data = QT_index.get_index_data('000300', manager_data['TradingDay'].min(), manager_data['TradingDay'].max())
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='inner')
    manager_data = manager_data.sort_values(['PersonalCode', 'manager_type', 'TradingDay'])
    date_today = manager_data['TradingDay'].max()
    date_yest = index_data.iloc[-2]['TradingDay']
    date_yy = index_data.iloc[-3]['TradingDay']

    def my_use(data_per):
        # 5和9类型公布净值晚1或2天
        if data_per['manager_type'].unique() == 5:
            data_per = data_per[data_per['TradingDay'] <= date_yest]
            if data_per['TradingDay'].max() != date_yest:
                return pd.DataFrame()
        elif data_per['manager_type'].unique() == 9:
            data_per = data_per[data_per['TradingDay'] <= date_yy]
            if data_per['TradingDay'].max() != date_yy:
                return pd.DataFrame()
        if data_per['TradingDay'].max() != date_today and (~np.isin(data_per['manager_type'].unique(), [5, 9])):
            # 没有更新不运行
            return pd.DataFrame()
        else:
            data_use = data_per.reset_index(drop=True)
            result = dict({})
            result['EndDate'] = data_use['TradingDay'].max()
            for i in [1, 3, 6, 12, 24, 36, 60, 0, 7, 100]:
                # 0为今年以来，100为成立以来，7为一周，查找折回日期前是否有数据，判定时长是否够
                if i == 0:
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= pd.to_datetime(datetime(date_today.year, 1, 1, 0, 0))].min())]
                elif i == 7:
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= date_today - relativedelta(weeks=1)].min())]
                elif i == 100:
                    temp = data_use[data_use['TradingDay'] <= data_use['TradingDay'].min()]
                else:
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= date_today - relativedelta(months=i)].min())]

                if len(temp) == 0:
                    result['annual_return_' + str(i)] = np.nan
                    result['ex_annual_return_' + str(i)] = np.nan
                    result['interval_return_' + str(i)] = np.nan
                    result['maximum_drawdown_' + str(i)] = np.nan
                    result['sharpe_' + str(i)] = np.nan
                    result['volatility_' + str(i)] = np.nan
                    continue
                index_use = len(temp)
                net_list = (data_use['manager_index_r'][index_use:] + 1).cumprod()
                base_list = (data_use['rf'][index_use:] + 1).cumprod()
                r_list = np.log(data_use['manager_index_r'][index_use:] + 1)
                if len(net_list) == 0:
                    # 预防中断导致的无净值情况
                    result['annual_return_' + str(i)] = np.nan
                    result['ex_annual_return_' + str(i)] = np.nan
                    result['interval_return_' + str(i)] = np.nan
                    result['maximum_drawdown_' + str(i)] = np.nan
                    result['sharpe_' + str(i)] = np.nan
                    result['volatility_' + str(i)] = np.nan
                    continue
                result['interval_return_' + str(i)] = net_list.iloc[-1] - 1
                result['maximum_drawdown_' + str(i)] = max_retrace(net_list)
                if i in [0, 7, 100]:
                    # 按照365天折算
                    day_count = (date_today - temp.TradingDay.max()).days
                    day_ratio = 365 / day_count
                else:
                    if (i > 1) & (len(net_list) < 20 * i * 0.8):
                        # 筛除净值缺失/周频数据
                        result['annual_return_' + str(i)] = np.nan
                        result['ex_annual_return_' + str(i)] = np.nan
                        result['sharpe_' + str(i)] = np.nan
                        result['volatility_' + str(i)] = np.nan
                        continue
                    day_count = (date_today - temp.TradingDay.max()).days
                    day_ratio = 365 / day_count
                result['annual_return_' + str(i)] = (net_list.iloc[-1] ** day_ratio - 1) if \
                    abs(net_list.iloc[-1] ** day_ratio - 1) <= 999 else np.nan
                result['ex_annual_return_' + str(i)] = net_list.iloc[-1] ** day_ratio - base_list.iloc[-1] ** day_ratio \
                    if abs(net_list.iloc[-1] ** day_ratio - base_list.iloc[-1] ** day_ratio) <= 999 else np.nan
                result['sharpe_'+str(i)] = sharpe(r_list)
                result['volatility_' + str(i)] = volatility(r_list)
            return pd.DataFrame([result])

    indicators_data = manager_data.groupby(['PersonalCode', 'ChineseName']).apply(my_use)
    indicators_data.reset_index(inplace=True)
    indicators_data = indicators_data.merge(latest_type, on=['PersonalCode'])
    for manager_type in [1, 2, 4, 5, 6, 8, 9, 10]:
        for indicator in indicator_list:
            columns = ['PersonalCode', 'ChineseName', 'manager_type', 'EndDate',
                       indicator+'1', indicator+'3', indicator+'6', indicator+'12', indicator+'24', indicator+'36', indicator+'60',
                       indicator+'0', indicator+'7', indicator+'100']
            data_temp = indicators_data[columns]
            data_temp = data_temp[data_temp['manager_type'] == manager_type]
            for period in ['1', '3', '6', '12', '24', '36', '60', '0', '7']:
                # 分情况排序
                if indicator in neg_indicators:
                    data_temp = data_temp.sort_values(indicator+period)
                else:
                    data_temp = data_temp.sort_values(indicator+period, ascending=False)
                data_temp['rank_' + period] = list(range(1, len(data_temp) + 1))
                data_temp['rank_all_num_'+period] = len(data_temp[-data_temp[indicator+period].isnull()])
                data_temp.loc[data_temp[indicator+period].isnull(), 'rank_'+period] = np.nan
            DbHandleUtil.save('mfm_'+indicator[:-1]+'_1', data_temp, 'zhijunfund')
    return "success"


def cal_tracking_error():  # syl
    indicator_list = ['tracking_error_']
    neg_indicators = ['tracking_error_']
    # begin = '2015-01-01'
    # manager_data = fmi.get_manager_index_not_fill_te(begin)

    # note: manager_track_error_history should be called for complete series.
    manager_data = mteh.manager_error_index()
    manager_data = manager_data[['PersonalCode', 'Name', 'manager_type',
                                 'TradingDay', 'manager_index_r']]
    manager_data = manager_data.rename(columns={'Name': 'ChineseName'})
    manager_data = manager_data.sort_values(['PersonalCode', 'TradingDay'])
    date_today = manager_data['TradingDay'].max()

    # for data sufficiency check
    index_data = QT_index.get_index_data('000300', manager_data['TradingDay'].min(), date_today)

    def my_use(data_per):
        # The original data sufficiency check ensures that
        # the last date in the selected period (that is, the current date) exist
        # and that there were records before the selected period.
        # Now a new filter is added to ensure that within the period
        # there are at least 85% valid dates w.r.t. CSI 300. syl
        if data_per['TradingDay'].max() != date_today:
            return
        else:
            data_use = data_per.reset_index(drop=True)
            result = dict({})
            result['EndDate'] = date_today
            for i in [1, 3, 5]:
                temp = data_use[data_use['TradingDay'] < date_today - relativedelta(years=i)]
                if len(temp) == 0:
                    result['tracking_error_' + str(i)] = np.nan
                    continue
                index_use = temp.index[-1] + 2
                # ensure at least 85% valid dates
                if index_data[index_data['TradingDay'] >=
                              data_use.iloc[index_use:]['TradingDay'].min()].shape[0] * 0.85 > \
                        data_use.iloc[index_use:].shape[0]:
                    result['tracking_error_' + str(i)] = np.nan
                    continue
                r_list = np.log(data_use['manager_index_r'][index_use:] + 1)
                result['tracking_error_' + str(i)] = volatility(r_list)
            return pd.DataFrame([result])

    indicators_data = manager_data.groupby(['PersonalCode', 'ChineseName', 'manager_type']).apply(my_use)
    indicators_data.reset_index(inplace=True)
    for manager_type in [6]:
        for indicator in indicator_list:
            columns = ['PersonalCode', 'ChineseName', 'manager_type', 'EndDate',
                       indicator+'1', indicator+'3', indicator+'5']
            data_temp = indicators_data[columns]
            data_temp = data_temp[data_temp['manager_type'] == manager_type]
            for period in ['1', '3', '5']:
                if indicator in neg_indicators:
                    data_temp = data_temp.sort_values(indicator+period)
                else:
                    data_temp = data_temp.sort_values(indicator+period, ascending=False)
                data_temp['rank_' + period] = list(range(1, len(data_temp) + 1))
                data_temp['rank_all_num_'+period] = len(data_temp[-data_temp[indicator+period].isnull()])
                data_temp.loc[data_temp[indicator+period].isnull(), 'rank_'+period] = np.nan
            DbHandleUtil.save('mfm_'+indicator[:-1], data_temp, 'zhijunfund')

    return "success"


def cal_indicators_subclass():
    logger.info("start exec cal_indicators_subclass ")
    indicator_list = ['annual_return_', 'maximum_drawdown_']
    neg_indicators = ['maximum_drawdown_']
    begin = '2000-01-01'
    manager_data = get_manager_index_subclass(begin)
    index_data = QT_index.get_index_data('000300', manager_data['TradingDay'].min(), manager_data['TradingDay'].max())
    manager_data = pd.merge(manager_data, index_data, on='TradingDay', how='inner')
    manager_data = manager_data.sort_values(['PersonalCode', 'manager_type', 'TradingDay'])
    date_today = manager_data['TradingDay'].max()

    def my_use(data_per):
        # note: if QDII & FOF managers are included, this would not be appropriate.
        if data_per['TradingDay'].max() != date_today:
            return pd.DataFrame()
        else:
            data_use = data_per.reset_index(drop=True)
            result = dict({})
            result['EndDate'] = data_use['TradingDay'].max()
            for i in [1, 3, 6, 12, 24, 36, 60, 0, 7, 100]:
                if i == 0:
                    #temp = data_use[data_use['TradingDay'] < pd.to_datetime(datetime(date_today.year, 1, 1, 0, 0))]
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= pd.to_datetime(datetime(date_today.year, 1, 1, 0, 0))].min())]
                elif i == 7:
                    #temp = data_use[data_use['TradingDay'] < date_today - relativedelta(weeks=1)]
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= date_today - relativedelta(weeks=1)].min())]
                elif i == 100:
                    temp = data_use[data_use['TradingDay'] <= data_use['TradingDay'].min()]
                else:
                    #temp = data_use[data_use['TradingDay'] < date_today - relativedelta(months=i)]
                    temp = data_use[data_use['TradingDay'] <= (index_data.TradingDay[index_data['TradingDay'] >= date_today - relativedelta(months=i)].min())]

                if len(temp) == 0:
                    result['annual_return_' + str(i)] = np.nan
                    result['maximum_drawdown_' + str(i)] = np.nan
                    continue
                index_use = len(temp)
                net_list = (data_use['manager_index_r'][index_use:] + 1).cumprod()
                base_list = (data_use['rf'][index_use:] + 1).cumprod()
                r_list = np.log(data_use['manager_index_r'][index_use:] + 1)
                if len(net_list) == 0:
                    result['annual_return_' + str(i)] = np.nan
                    result['maximum_drawdown_' + str(i)] = np.nan
                    continue
                result['maximum_drawdown_' + str(i)] = max_retrace(net_list)
                if i in [0, 7, 100]:
                    day_count = (date_today - temp.TradingDay.max()).days
                    day_ratio = 365 / day_count
                else:
                    if (i > 1) & (len(net_list) < 20 * i * 0.8):
                        result['annual_return_' + str(i)] = np.nan
                        continue
                    day_count = (date_today - temp.TradingDay.max()).days
                    day_ratio = 365 / day_count
                result['annual_return_' + str(i)] = (net_list.iloc[-1] ** day_ratio - 1) if \
                    abs(net_list.iloc[-1] ** day_ratio - 1) <= 999 else np.nan
            return pd.DataFrame([result])

    indicators_data = manager_data.groupby(['PersonalCode', 'ChineseName', 'manager_type']).apply(my_use)
    indicators_data.reset_index(inplace=True)
    # fund_types = get_fund_type_category()
    # fund_types = fund_types[fund_types['first_class_code'].isin([10, 11, 12, 14])]
    # manager_types = indicators_data['manager_type'].unique().tolist()
    manager_types = [101, 102, 103, 105]
    # indicators_data = indicators_data.merge(latest_type, on=['PersonalCode'])
    for manager_type in manager_types:
        for indicator in indicator_list:
            columns = ['PersonalCode', 'ChineseName', 'manager_type', 'EndDate',
                       indicator+'1', indicator+'3', indicator+'6', indicator+'12', indicator+'24', indicator+'36', indicator+'60',
                       indicator+'0', indicator+'7', indicator+'100']
            data_temp = indicators_data[columns]
            data_temp = data_temp[data_temp['manager_type'] == manager_type]
            for period in ['1', '3', '6', '12', '24', '36', '60', '0', '7']:
                if indicator in neg_indicators:
                    data_temp = data_temp.sort_values(indicator+period)
                else:
                    data_temp = data_temp.sort_values(indicator+period, ascending=False)
                data_temp['rank_' + period] = list(range(1, len(data_temp) + 1))
                data_temp['rank_all_num_'+period] = len(data_temp[-data_temp[indicator+period].isnull()])
                data_temp.loc[data_temp[indicator+period].isnull(), 'rank_'+period] = np.nan
            DbHandleUtil.save('mfm_'+indicator[:-1]+'_1', data_temp, 'zhijunfund')
    return "success"


if __name__ == '__main__':
    # cal_indicators()
    #mic = cal_indicators_subclass()
    pass

