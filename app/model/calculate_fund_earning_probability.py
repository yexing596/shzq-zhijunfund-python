import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
import datetime as dt

from app.repository.fund_information import get_listed_funds
from app.repository.mf_return import *
from app.repository.QT_TradingDayNew import get_trading_days
from app.repository.fund_type import get_funds_types
from app.utils import *
from app.common.log import logger

df_dict = {
    'df_nvs': pd.DataFrame(),
    'df_tradingdays': pd.DataFrame(),
    'df_days': pd.DataFrame()}


class EarningProbCalc:
    def __init__(self, fund, end_date: str):
        self.secucode = fund.SecuCode
        self.end_date = pd.to_datetime(end_date)
        self.setup_date = pd.to_datetime(fund.StartDate)
        self.start = pd.to_datetime('1998-01-01')

    def prepare(self):
        if df_dict['df_nvs'].empty:
            df_dict['df_nvs'] = self.fetch_fund_return()
        if df_dict['df_tradingdays'].empty:
            df_dict['df_tradingdays'] = get_trading_days(start=self.start, end=self.end_date).set_index('TradingDay')
        if df_dict['df_days'].empty:
            df_dict['df_days'] = pd.DataFrame(pd.date_range(self.start, self.end_date),
                                              columns=['date']).set_index('date')

        self.fund_nvs = self.get_fund_nvs()
        self.threshold_date = df_dict['df_tradingdays'].index[-6]

    def fetch_fund_return(self):
        query = """
        select secucode, end_date, complex_log_return asset_return
        from mf_return
        where end_date <= '{date}'
        """.format(date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'end_date'])
        data = data.set_index('secucode')
        return data

    def get_fund_nvs(self):
        if self.secucode in df_dict['df_nvs'].index:
            fund_nvs = df_dict['df_nvs'].loc[self.secucode]
            if not isinstance(fund_nvs, pd.DataFrame):
                fund_nvs = fund_nvs.to_frame()
                fund_nvs = pd.DataFrame(fund_nvs.values.T, columns=fund_nvs.index)
            fund_nvs = fund_nvs.set_index('end_date')
        else:
            fund_nvs = pd.DataFrame()
        return fund_nvs

    def get_rolling_return(self, asset_return, tradingdays, date_list):
        # 识别周频数据，并进行相应处理
        asset_return = pd.merge(asset_return, date_list, left_index=True, right_index=True, how='right')
        asset_return = asset_return.fillna(0)
        periods_name = ['3', '6', '12', '36']
        periods = [92, 184, 367, 1098]
        # periods_time = [66, 126, 252, 756]
        earning_probs = []
        mean_returns = []
        data_starts = []
        data_ends = []
        for i in range(4):
            period_time = periods[i]
            rolling_return = np.exp(asset_return.rolling(int(period_time), min_periods=period_time).sum()) - 1
            rolling_return = rolling_return.merge(tradingdays, left_index=True, right_index=True, how='inner')
            rolling_return = rolling_return.dropna()
            if len(rolling_return) == 0:
                data_start = np.nan
                data_end = np.nan
            else:
                data_start = rolling_return.index[0]
                data_end = rolling_return.index[-1]

            #rolling_return = rolling_return.reset_index(drop=True)
            if not rolling_return.empty:
                total = len(rolling_return)
                earning_prob = len(rolling_return[rolling_return['asset_return'] > 0]) / total
                mean_return = rolling_return['asset_return'].mean()
                mean_returns.append(mean_return)
                earning_probs.append(earning_prob)
                data_starts.append(data_start)
                data_ends.append(data_end)
            else:
                earning_probs.append(np.nan)
                mean_returns.append(np.nan)
                data_starts.append(np.nan)
                data_ends.append(np.nan)
        df = pd.DataFrame({'holding_period': periods_name, 'probability': earning_probs,
                           'earning_avg': mean_returns, 'data_start': data_starts, 'data_end': data_ends})
        return df

    def calc(self):
        logger.info(self.secucode)
        if self.fund_nvs.empty:
            return pd.DataFrame()
        lastday = self.fund_nvs.index[-1]
        if lastday < self.threshold_date:
            return pd.DataFrame()
        firstday = self.fund_nvs.index[0]
        last_quarter_end = lastday - pd.offsets.QuarterEnd(1)
        # 循环每个时间区间计算
        earning_probs = list()
        periods = [12, 36, 60, 84, 120, 'all']
        for period in periods:
            if period in [12, 36, 60, 84, 120]:
                start = lastday + relativedelta(months=-period) + relativedelta(days=1)
            else:
                start = firstday
            if start < self.setup_date:
                continue
            asset_return = self.fund_nvs[self.fund_nvs.index >= start]
            tradingdays = df_dict['df_tradingdays'][(df_dict['df_tradingdays'].index >= start) &
                                (df_dict['df_tradingdays'].index <= lastday)]
            date_list = df_dict['df_days'][df_dict['df_days'].index >= asset_return.index[0]]
            df = self.get_rolling_return(asset_return, tradingdays, date_list)
            df['period'] = str(period)
            earning_probs.append(df)
        if len(earning_probs) > 0:
            earning_probs = pd.concat(earning_probs, ignore_index=True, sort=False)
            earning_probs['end_date'] = lastday
            earning_probs['secucode'] = self.secucode
            earning_probs = earning_probs.dropna(subset=['probability'])
            if not earning_probs.empty:
                DbHandleUtil.save('earning_probability', earning_probs, 'zhijunfund',
                            ext_sql="""delete from earning_probability where secucode = '%s'
                            and end_date >'%s'""" % (self.secucode, last_quarter_end))
        else:
            earning_probs = pd.DataFrame()
        return earning_probs


class EarningProbCalcJob:
    def __init__(self, end_date: str):
        self.end_date = pd.to_datetime(end_date)
        self.fund_list = None

    def getFundList(self):
        query = """
        select SecuCode, StartDate
        from fund_information
        where StartDate < '{date}'
        and (expire_date > '{date}' or expire_date is null)
        """.format(date=self.end_date)
        funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds['StartDate'] = funds['StartDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
        #fund_list = funds['SecuCode'].tolist()
        fund_list = list(funds.itertuples(name='Fund', index=False))
        return fund_list

    def getEarningProbByFund(self, fund):
        return EarningProbCalc(fund, end_date=self.end_date)

    def start(self):
        self.fund_list = self.getFundList()
        self.prob_list = list(map(self.getEarningProbByFund, self.fund_list))
        # probs = list()
        for prob in self.prob_list:
            prob.prepare()
        for prob in self.prob_list:
            earning_prob = prob.calc()
        # earning_probs = pd.DataFrame(probs)
        return {'if_success': 'success'}
        # return earning_probs

def calculate_fund_earning_probability(request_id, type):
    fs = EarningProbCalcJob(end_date=pd.to_datetime('today').strftime('%Y-%m-%d'))
    df = fs.start()
    # DbHandleUtil.save('earning_probability', earning_probs, 'zhijunfund')

if __name__ == '__main__':
    request_id = '111'
    type = '222'
    df = calculate_fund_earning_probability(request_id, type)