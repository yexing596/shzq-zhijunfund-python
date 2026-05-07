import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
import datetime as dt

from app.model.fund_indicators_calculator_single import get_tradingday
from app.model.shzq_index_section import get_index_return_rolling_distribute
from app.model.sync_fund_industryallocation import sync_index_industryallocation
from app.repository.SHZQ_CustomIndexDailyGR import get_main_index_code, get_index_invest_cost_effect, \
    get_index_stock_style_by_date, get_index_style_squared_up_by_date, get_index_invest_cost_effect_old, \
    get_index_code_new, get_index_indicators_ranking_return_risk, get_index_indicators_ranking_earning_probability, get_index_indicators_ranking_effect
from app.repository.fund_information import get_listed_funds
from app.repository.index_daily_quote import get_index_baseDate
from app.repository.mf_return import *
from app.repository.QT_TradingDayNew import get_trading_days
from app.repository.fund_type import get_funds_types
from app.utils import *
from app.common.log import logger
from app.repository.QT_Trading_DayNew import get_last_tradingday
from datetime import datetime, timedelta
import sys
from app.model.return_attribution import get_period_tradingdays

df_dict = {
    'df_nvs': pd.DataFrame(),
    'df_tradingdays': pd.DataFrame(),
    'df_days': pd.DataFrame()}


class EarningProbCalc:
    def __init__(self, fund, end_date: str):
        self.secucode = fund #fund.SecuCode
        self.end_date = pd.to_datetime(end_date)
        self.setup_date = pd.to_datetime(self.get_start_date(fund))
        self.start = pd.to_datetime('1998-01-01')

    def get_start_date(self, index_code):
        query = """
                select MIN(end_date) start_date 
                from index_daily_quote
                where index_code = '{index_code}'
                """.format(index_code=index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        start_date = data['start_date'].tolist()[0]
        return start_date

    def prepare(self):
        #if df_dict['df_nvs'].empty:
        df_dict['df_nvs'] = self.fetch_fund_return()
        if df_dict['df_tradingdays'].empty:
            df_dict['df_tradingdays'] = get_trading_days(start=self.start, end=self.end_date).set_index('TradingDay')
        if df_dict['df_days'].empty:
            df_dict['df_days'] = pd.DataFrame(pd.date_range(self.start, self.end_date),
                                              columns=['date']).set_index('date')

        self.fund_nvs = self.get_fund_nvs()
        self.threshold_date = df_dict['df_tradingdays'].index[-6]

    def fetch_fund_return_old(self):
        query = """
        select secucode, end_date, complex_log_return asset_return
        from mf_return
        where end_date <= '{date}'
        """.format(date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'end_date'])
        data = data.set_index('secucode')
        return data
    def fetch_fund_return(self):
        query = """
        SELECT index_code secucode, end_date, LOG(growth_rate+1)  asset_return
        FROM index_daily_quote
        WHERE end_date <= '{date}' AND index_code = '{index_code}'
        """.format(date=self.end_date,  index_code=self.secucode)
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
        #asset_return = pd.merge(asset_return, date_list, left_index=True, right_index=True, how='right')
        asset_return = asset_return[1:]
        asset_return = asset_return.fillna(0)
        periods_name = ['3', '6', '12', '36']
        #periods = [92, 184, 367, 1098]
        periods = [66, 126, 252, 756]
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
        mapping = {'90_d': '3', '180_d': '6', '360_d': '12', '1080_d': '36'}
        for period in periods:
            if period in [12, 36, 60, 84, 120]:
                start = lastday + relativedelta(months=-period) + relativedelta(days=1)
            else:
                #start = firstday
                start_date_base = get_index_baseDate(self.secucode)
                #print(start_date_base)
                #if pd.to_datetime(start_date) == pd.to_datetime(start_date_base):
                #start = (pd.to_datetime(start_date_base) + relativedelta(days=1))#.strftime('%Y-%m-%d')

                #if start < self.setup_date:
                if start_date_base is None:
                    continue
                start = pd.to_datetime(start_date_base)

            res = get_index_return_rolling_distribute(self.secucode, start, lastday)
            df = res['fund_table']
            df = df.dropna()
            df['holding_period'] = df['holding_period'].map(mapping)
            df = df.rename(columns={'return_mean': 'earning_avg', 'earning_probability': 'probability'})
            # asset_return = self.fund_nvs[self.fund_nvs.index >= start]
            # tradingdays = df_dict['df_tradingdays'][(df_dict['df_tradingdays'].index >= start) &
            #                     (df_dict['df_tradingdays'].index <= lastday)]
            # date_list = df_dict['df_days'][df_dict['df_days'].index >= asset_return.index[0]]
            # df = self.get_rolling_return(asset_return, tradingdays, date_list)
            df['period'] = str(period)
            df['data_start'] = start
            df['data_end'] = lastday
            earning_probs.append(df)
        if len(earning_probs) > 0:
            earning_probs = pd.concat(earning_probs, ignore_index=True, sort=False)
            earning_probs['end_date'] = lastday
            earning_probs['secucode'] = self.secucode
            earning_probs = earning_probs.dropna(subset=['probability'])
            if not earning_probs.empty:
                DbHandleUtil.save('earning_probability_index', earning_probs, 'zhijunfund',False,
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

        # 重点指数 SHZQ_IndexType_TracedIndex
        main_index_codes = get_main_index_code()
        main_index_lst = main_index_codes['index_code'].tolist()

        #query = """
        #select SecuCode, StartDate
        #from fund_information
        #where StartDate < '{date}'
        #and (expire_date > '{date}' or expire_date is null)
        #""".format(date=self.end_date)
        #funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        #funds['StartDate'] = funds['StartDate'].apply(lambda x: x.strftime('%Y-%m-%d'))
        ##fund_list = funds['SecuCode'].tolist()
        #fund_list = list(funds.itertuples(name='Fund', index=False))
        #return fund_list

        return main_index_lst

    def getEarningProbByFund(self, fund):
        return EarningProbCalc(fund, end_date=self.end_date)

    def start(self):
        self.fund_list = self.getFundList()
        #self.fund_list = ['000300']  #930709
        #self.prob_list = list(map(self.getEarningProbByFund, self.fund_list))
        # probs = list()
        for prob in self.fund_list:
            prob = self.getEarningProbByFund(prob)
            prob.prepare()
            prob.calc()
        #for prob in self.prob_list:
        #    earning_prob = prob.calc()
        # earning_probs = pd.DataFrame(probs)
        return {'if_success': 'success'}
        # return earning_probs

def calculate_index_earning_probability_task(request_id, type,baseDate=None ):
    if baseDate is None:
        today = dt.datetime.today()
        baseDate = str(today)[:10]
    lastday = get_last_tradingday(baseDate)

    #fs = EarningProbCalcJob(end_date=baseDate)
    #df = fs.start()
    # DbHandleUtil.save('earning_probability', earning_probs, 'zhijunfund')

    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['index_code'].tolist()
    #main_index_lst = ['000300'] # ['FISAULM',"000300"]
    #main_index_lst = ['704843C']
    for index_code in main_index_lst:
        logger.info(index_code)
        earning_probs = list()
        periods = [12, 36, 60, 84, 120, 'all']
        mapping = {'90_d': '3', '180_d': '6', '360_d': '12', '1080_d': '36'}
        start_date_base = get_index_baseDate(index_code)
        for period in periods:
            if period in [12, 36, 60, 84, 120]:
                start = lastday + relativedelta(months=-period) + relativedelta(days=1)
            if period == 'all':
                if start_date_base is None:
                    start_date_base = '1990-01-01'
                start = pd.to_datetime(start_date_base)
            try:
                res = get_index_return_rolling_distribute(index_code, start, lastday)
                df = res['fund_table']
                df = df.dropna()
                df['holding_period'] = df['holding_period'].map(mapping)
                df = df.rename(columns={'return_mean': 'earning_avg', 'earning_probability': 'probability'})

                df['period'] = str(period)
                df['data_start'] = start
                df['data_end'] = lastday
                earning_probs.append(df)
            except Exception as e:
                continue
        if len(earning_probs) > 0:
            earning_probs = pd.concat(earning_probs, ignore_index=True, sort=False)
            earning_probs['end_date'] = lastday
            earning_probs['secucode'] = index_code
            earning_probs = earning_probs.dropna(subset=['probability'])
            if not earning_probs.empty:
                DbHandleUtil.save('earning_probability_index', earning_probs, 'zhijunfund',False)

def calculate_index_invest_cost_effect_old(request_id, type):
    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['InnerCode'].tolist()
    out = pd.DataFrame()
    for inner_code in main_index_lst:
        logger.info(inner_code)
        index_invest_cost_effect = get_index_invest_cost_effect_old(inner_code, pd.to_datetime('today').strftime('%Y-%m-%d'))
        if len(index_invest_cost_effect)>0:
            out = pd.concat([out, index_invest_cost_effect])

    if len(out) > 0:
        out = out.replace({None: np.nan})
        out.rename(columns={'IndexCode': 'InnerCode'}, inplace=True)
        out['PE_p'] = out.groupby('period')['PE_TTM'].rank(pct=True).round(4)
        out['PB_p'] = out.groupby('period')['PB_MRQ'].rank(pct=True).round(4)
        out['ERP_p'] = out.groupby('period')['ERP'].rank(pct=True).round(4)

        DbHandleUtil.save('index_invest_cost_effect', out, 'zhijunfund',False)

def calculate_index_invest_cost_effect(request_id, type,baseDate=None):

    if baseDate is None:
        today = dt.datetime.today()
        baseDate = str(today)[:10]


    # 重点指数 SHZQ_IndexType_TracedIndex
    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['InnerCode'].tolist()
    out = pd.DataFrame()

    #main_index_lst = [47062] #3171
    for inner_code in main_index_lst:
        logger.info(inner_code)
        index_invest_cost_effect = get_index_invest_cost_effect(inner_code, baseDate)

        if index_invest_cost_effect is not None and len(index_invest_cost_effect) > 0:
            index_invest_cost_effect = index_invest_cost_effect.replace({None: np.nan})
            index_invest_cost_effect['PE_p'] = index_invest_cost_effect.groupby('period')['PE_TTM'].rank(pct=True).round(4)
            index_invest_cost_effect['PB_p'] = index_invest_cost_effect.groupby('period')['PB_MRQ'].rank(pct=True).round(4)
            index_invest_cost_effect['ERP_p'] = index_invest_cost_effect.groupby('period')['ERP'].rank(pct=True).round(4)

            index_invest_cost_effect = index_invest_cost_effect[
                index_invest_cost_effect['end_date'] == index_invest_cost_effect['end_date'].max()]

            out = pd.concat([out, index_invest_cost_effect])

    if len(out) > 0:
        out = out.replace({None: np.nan})
        DbHandleUtil.save('index_invest_cost_effect', out, 'zhijunfund',False)

def calculate_index_stock_style_by_date(request_id, type,end_date=None):
    if end_date is None:
        today = dt.datetime.today()
        end_date = str(today)[:10]

    main_index_codes = get_main_index_code()
    main_index_lst = main_index_codes['InnerCode'].tolist()
    out = pd.DataFrame()
    out_squared = pd.DataFrame()
    for inner_code in main_index_lst:
        logger.info(inner_code)
        index_stock_style = get_index_stock_style_by_date(inner_code, end_date)
        if len(index_stock_style) > 0:
            out = pd.concat([out, index_stock_style])

        index_style_squared_up = get_index_style_squared_up_by_date(inner_code, end_date)
        if len(index_style_squared_up) > 0:
            out_squared = pd.concat([out_squared, index_style_squared_up])

    end_date = get_last_tradingday(end_date)
    out['end_date'] = end_date
    out_squared['EndDate'] = end_date

    if len(out) > 0:
        out = out.replace({None: np.nan})
        DbHandleUtil.save('index_stock_style', out, 'zhijunfund', False)

    if len(out_squared) > 0:
        DbHandleUtil.save('index_style_squared_up', out_squared, 'zhijunfund', False)

def calculate_index_indicators_ranking_task(request_id, type):
    get_index_indicators_ranking_return_risk()
    logger.info("get_index_indicators_ranking_return_risk over")

    get_index_indicators_ranking_earning_probability()
    logger.info("get_index_indicators_ranking_earning_probability over")

    get_index_indicators_ranking_effect()
    logger.info("get_index_indicators_ranking_effect over")



def calculate_index_indicators_single_month(request_id, type):

    # 每天
    calculate_index_earning_probability_task(request_id, type)
    # 每天
    calculate_index_invest_cost_effect(request_id, type)

    #月初第一天
    start = dt.datetime.today().replace(day=1) #- dt.timedelta(days=1)
    #查询交易表当月的前五个交易日
    start = str(start)[:10]
    tradingday = get_tradingday(start, 5)

    Runday = str(dt.datetime.today())[:10]

    #logger.info("现在重跑：" + str(Runday))
    # 指数行业权重
    sync_index_industryallocation('request_id', 'type')
    # 指数分类
    calculate_index_stock_style_by_date(request_id, type)

    # if Runday in tradingday:
    #
    #     logger.info("现在重跑：" + str(Runday))
    #     # 指数行业权重
    #     sync_index_industryallocation('request_id', 'type')
    #     # 指数分类
    #     calculate_index_stock_style_by_date(request_id, type)
    # else:
    #     logger.info("指数行业权重和分类不在重跑时间段（每个月前五个交易日）：" + str(Runday))



if __name__ == '__main__':

    calculate_index_indicators_ranking_task('request_id', 'type')
    input()
    #calculate_index_invest_cost_effect('request_id', 'type',baseDate='2025-07-15')
    #input()

    request_id = '111'
    type = '222'
    # 每天
    calculate_index_earning_probability_task(request_id, type)
    input()
    # # 每天
    # calculate_index_invest_cost_effect(request_id, type)
    # # 每月 指数分类
    #calculate_index_stock_style_by_date(request_id, type)
    # # 每月 指数行业权重
    # sync_index_industryallocation(request_id, type)

    ## 补calculate_index_earning_probability，calculate_index_invest_cost_effect

    arguments = sys.argv
    start_date = None
    end_date = None

    start_date = '2025-06-01'
    end_date = '2025-07-17'

    if len(arguments) > 1:
        start_date = arguments[1]
    if len(arguments) > 2:
        end_date = arguments[2]



    # sql = '''select TradingDate from jydb.QT_TradingDayNew
    #           where SecuMarket=83 and IfTradingDay=1 and TradingDate >= '{start}' and TradingDate <= '{end}'
    #           order by TradingDate
    #         '''.format(start=start_date, end=end_date)
    # engine = DbUtil.get_engine('jydb')
    # df = pd.read_sql(sql, engine)
    # result = df['TradingDate'].tolist()
    #
    # #start = datetime.strptime(start_date, "%Y-%m-%d")
    # #end = datetime.strptime(end_date, "%Y-%m-%d")
    #
    # for date in result:
    #     current_date = date.strftime('%Y-%m-%d')
    #     print(current_date)
    #     print("-----------calculate_index_invest_cost_effect---------------")
    #     calculate_index_invest_cost_effect('request_id', 'type',current_date)

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    current_date = start
    while current_date <= end:
        print(current_date.strftime("%Y-%m-%d"))

        #print("-----------calculate_index_earning_probability-------------")
        #calculate_index_earning_probability_task('request_id', 'type',current_date)

        print("-----------calculate_index_invest_cost_effect---------------")
        calculate_index_invest_cost_effect('request_id', 'type',current_date)

        current_date += timedelta(days=1)


