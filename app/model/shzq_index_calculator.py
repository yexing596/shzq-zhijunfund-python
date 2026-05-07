import pandas as pd
import numpy as np
from functools import reduce
from dateutil.relativedelta import relativedelta
from app.repository.fund_change_new import get_all_hist_convert
from app.repository.fund_hist_type import get_funds_by_date_and_type_code
from app.repository.fund_information import get_listed_date
from app.repository.mf_return import get_funds_return_by_date_and_type, get_funds_unitnv_by_date_and_type
from app.repository.QT_TradingDayNew import get_last_tradingday_before_date, get_second_last_tradingday, \
    get_available_tradingdays, get_third_last_tradingday
from app.repository.shzq_index_daily_quote import get_last_shzq_index_close, get_last_shzq_index_date
from app.repository.shzq_index_category import get_shzq_index_category, get_shzq_indexs_category
from app.repository.shzq_index_sample import get_last_index_sample_date, get_shzq_index_sample
from app.repository.fund_shareschange import get_latest_shares
from app.utils import *
from app.common.log import logger
import time

class Result:
    def __init__(self, index_code: str, date: str, close: float, sample_size: int):
        self.index_code = index_code  # 分类指数代码
        self.date = date  # 日期
        self.close = close  # 收盘价
        self.sample_size = sample_size  # 样本大小
        pass


class Params:
    def __init__(self, index_code, level, date):
        self.index_code = index_code
        self.level = level
        self.date = pd.to_datetime(date)
        self.type_code = self.get_fund_type_code()
        self.last_date = get_last_tradingday_before_date(self.date)
        pass

    def verify(self):
        """
        验证运算所需要的入参格式、数量等，不满足则抛出异常
        :return:
        """
        return_num = len(self.funds_return)
        nv_num = len(self.last_nvs)
        share_num = len(self.last_quarter_shares)
        nums = pd.DataFrame({'index_code': [self.index_code], 'end_date': [self.date],
                             'return_num': [return_num], 'nv_num': [nv_num],
                             'share_num': [share_num]})
        DbHandleUtil.save('shzq_index_log', nums, 'zhijunfund')

        pass

    def prepare(self) -> None:
        """
        准备分类指数计算所需要的参数
        :return:
        """
        a = time.time()
        fund_pool = get_shzq_index_sample(self.index_code, self.date) # 获取数据库里上一日期的样本
        b = time.time()
        logger.info(b-a)
        current_pool = self.get_fund_pool() # 获取最新样本
        c = time.time()
        logger.info(c - b)
        sample_codes = fund_pool['secucode'].unique().tolist()  # 样本基金
        if not current_pool.empty:
            current_codes = current_pool['secucode'].unique().tolist()  # 最新基金池
        else:
            current_codes = []
        expire_codes = np.setdiff1d(sample_codes, current_codes)  # 样本基金与最新基金池的差为该日到期的基金
        if len(expire_codes) > 0:
            new_pool = fund_pool[~fund_pool['secucode'].isin(expire_codes)]  # 从基金池中剔除到期基金，但不增加新满足成立3个月的基金
            new_pool['end_date'] = self.date
            DbHandleUtil.save('shzq_index_sample', new_pool, 'zhijunfund')
        if fund_pool.empty:
            return {}
        secucodes = fund_pool.secucode.tolist()
        d = time.time()
        self.funds_return = get_funds_return_by_date_and_type(secucodes, self.date, self.type_code)
        e = time.time()
        logger.info(e - d)
        self.last_nvs = get_funds_unitnv_by_date_and_type(secucodes, self.date, self.type_code)
        f = time.time()
        logger.info(f - e)
        self.preclose = get_last_shzq_index_close(self.index_code, self.date)
        g = time.time()
        logger.info(g - f)
        self.last_quarter_shares = get_latest_shares(secucodes, self.date)
        h = time.time()
        logger.info(h - g)
        return {'preclose': self.preclose, 'funds_return': self.funds_return, 'last_nvs': self.last_nvs,
                'last_quarter_shares': self.last_quarter_shares}
        # raise "Should not call getArgs by base class, must be implemented in subclass"

    def get_fund_type_code(self):
        if self.level == 1:
            type_code = int(self.index_code[2:4])
        elif self.level == 2:
            type_code = int(self.index_code[2:6])
        else:
            type_code = int(self.index_code[2:])
        return type_code

    def get_fund_pool(self):
        fund_types = get_funds_by_date_and_type_code(self.type_code, self.date, self.level)
        if fund_types.empty:
            return pd.DataFrame()
        secucodes = fund_types['secucode'].tolist()
        start_dates = get_listed_date(secucodes)
        start_dates['expire_date'] = start_dates['expire_date'].fillna(pd.to_datetime('2100-01-01'))
        logger.info(start_dates)
        start_dates = start_dates.rename(columns={'SecuCode': 'secucode'})
        hist_converts = get_all_hist_convert()
        fund_pool = fund_types.merge(start_dates, on='secucode', how='inner')
        fund_pool = fund_pool.merge(hist_converts, on='innercode', how='left')

        dsf = fund_pool[~(fund_pool['last_innercode'].isnull())]
        logger.info(dsf)
        if not dsf[['secucode', 'last_innercode']].empty:
            for x in dsf.values.tolist():
                fund_pool.loc[fund_pool['innercode'] == x[1], 'secucode'] = x[0]

        fund_pool.loc[~(fund_pool['last_innercode'].isnull()), 'StartDate'] = fund_pool['start_date']

        fund_pool = fund_pool[(fund_pool['StartDate'] <= self.date + relativedelta(months=-3)) &
                              (fund_pool['expire_date'] > self.date)]

        fund_pool = fund_pool[['secucode', 'innercode', 'first_class_code', 'second_class_code', 'third_class_code',
                               'first_class_type', 'second_class_type', 'third_class_type']]

        return fund_pool

    def define_sample(self):
        fund_pool = self.get_fund_pool()
        # fund_pool['index_code'] = self.index_code
        # fund_pool['end_date'] = self.date
        # fund_pool = fund_pool[['index_code', 'end_date', 'secucode']]
        logger.info(len(fund_pool))
        if fund_pool.empty:
            return pd.DataFrame()
        #secucodes = fund_pool.secucode.tolist()
        #last_quarter_shares = get_last_quarter_shares(secucodes, self.date)

        return fund_pool


class FundTypeIndexCalculator:
    def __init__(self, index_code: str, level: int, date: str):
        self.params = Params(index_code, level, date)
        self.result = None

    def cal(self):
        inputs = self.params.prepare()
        if len(inputs) == 0:
            return pd.DataFrame()
        preclose = inputs['preclose']
        funds_return = inputs['funds_return']
        last_nvs = inputs['last_nvs']
        last_quarter_shares = inputs['last_quarter_shares']
        self.params.verify()
        dfs = [funds_return, last_nvs, last_quarter_shares]
        df = reduce(lambda left, right: pd.merge(left, right,
                                                 on=['secucode'], how='right'), dfs)

        df = df.fillna(0)
        close = round(preclose * (1 + ((df['fund_return'] * df['unitnv'] * df['end_shares'])/ \
                                       ((df['unitnv'] * df['end_shares']).sum())).sum()), 2)
        growth = close - preclose
        growth_rate = growth / preclose
        sample_size = len(df)
        daily_quote = pd.DataFrame({'end_date': [self.params.date], 'index_code': [self.params.index_code],
                                    'preclose': [preclose], 'close': [close], 'growth': [growth],
                                    'growth_rate': [growth_rate], 'sample_size': [sample_size]})
        # self.result = self.doCalc()
        return daily_quote

    def doCalc(self) -> Result:
        result = Result()
        pass


def define_shzq_index_sample(index_codes=None, init=False):
    if index_codes:
        indexes = get_shzq_indexs_category(index_codes)
    else:
        indexes = get_shzq_index_category()
    today = pd.to_datetime(pd.to_datetime('today').date())
    index_codes = indexes['index_code'].tolist()
    levels = indexes['level'].tolist()
    base_dates = indexes['base_date'].tolist()

    for i in np.arange(len(indexes)):
        index_code = index_codes[i]
        logger.info(index_code)
        level = levels[i]
        base_date = base_dates[i]
        if init:
            for j in np.arange(500):
                date = base_date + pd.offsets.QuarterEnd(j)
                logger.info(date)
                if date > today:
                    break
                df = Params(index_code=index_code, level=level, date=date).define_sample()
                if not df.empty:
                    df['index_code'] = index_code
                    df['end_date'] = date
                    df = df[['index_code', 'end_date', 'secucode']]
                    DbHandleUtil.save('shzq_index_sample', df, 'zhijunfund',
                                      ext_sql="""delete from shzq_index_sample
                                             where end_date = '{}' and index_code = '{}'""".format(date, index_code))
        else:
            last = get_last_index_sample_date(index_code)
            if not last:
                break
            date = last + pd.offsets.QuarterEnd(1)
            if date > today:
                continue
            df = Params(index_code=index_code, level=level, date=date).define_sample()
            if not df.empty:
                df['index_code'] = index_code
                df['end_date'] = date
                df = df[['index_code', 'end_date', 'secucode']]
                DbHandleUtil.save('shzq_index_sample', df, 'zhijunfund')


def calculate_shzq_index_daily_quote():
    indexes = get_shzq_index_category()
    #indexes = indexes.iloc[3:]
    today = pd.to_datetime(pd.to_datetime('today').date())
    second_date = get_second_last_tradingday(today)
    third_date = get_third_last_tradingday(today)
    index_codes = indexes['index_code'].tolist()
    levels = indexes['level'].tolist()
    base_dates = indexes['base_date'].tolist()
    for i in np.arange(len(indexes)):
        index_code = index_codes[i]
        level = levels[i]
        base_date = base_dates[i]
        last_date = get_last_shzq_index_date(index_code, today)
        # last_date = pd.to_datetime('2023-07-28')
        if not last_date:
            last_date = base_date
            df = pd.DataFrame({'index_code': [index_code], 'end_date': [last_date],
                               'close': [1000], 'preclose': [np.nan], 'growth': [np.nan],
                               'growth_rate': [np.nan], 'sample_size': [np.nan]})
            #samples = FundTypeIndexCalculator(index_code=index_code, level=level, date=base_date).params.define_sample()
            DbHandleUtil.save('shzq_index_daily_quote', df, 'zhijunfund')
            #DbHandleUtil.save('shzq_index_sample', samples, 'zhijunfund')
        if index_code not in ['SZ140000', 'SZ150000', 'SZ141000', 'SZ142000', 'SZ143000', 'SZ141010', 'SZ141020',
                              'SZ151050', 'SZ152020', 'SZ152030', 'SZ152040', 'SZ152050', 'SZ152060', 'SZ153010',
                              'SZ151000', 'SZ152000', 'SZ153000', 'SZ143010', 'SZ143020', 'SZ151010', 'SZ151020',
                              'SZ151030', 'SZ151040', 'SZ153020', 'SZ153030', 'SZ152010', 'SZ152070',
                              'SZ152080']:

            dates = get_available_tradingdays(last_date, second_date)
        else:
            dates = get_available_tradingdays(last_date, third_date)
        if dates.empty:
            continue
        dates = dates['TradingDay'].tolist()
        for date in dates:
            logger.info('index code: %s, date: %s' % (index_code, date))
            df = FundTypeIndexCalculator(index_code=index_code, level=level, date=date).cal()
            # samples = FundTypeIndexCalculator(index_code=index_code, level=level, date=date).params.define_sample()
            if not df.empty:
                DbHandleUtil.save('shzq_index_daily_quote', df, 'zhijunfund')

def sync_hist_define_shzq_index_sample():
    # index_codes =['SZ151000', 'SZ152000', 'SZ153000', 'SZ171000', 'SZ172000', 'SZ121040',
    #               'SZ121050', 'SZ121060', 'SZ143010', 'SZ151010', 'SZ151020', 'SZ151030',
    #               'SZ152020', 'SZ152030', 'SZ152040', 'SZ152050', 'SZ152060', 'SZ153010',
    #               'SZ153020', 'SZ153030', 'SZ151050']
    index_codes = ['SZ172000']
    define_shzq_index_sample(index_codes=index_codes, init=True)


if __name__ == '__main__':
    #df = Params(index_code='SZ111020', level=3, date='2022-03-31').define_sample()
    # a = FundTypeIndexCalculator(index_code='SZ130000', level=1, date='2018-07-01').cal()
    index_code = 'SZ151000'
    level = 1
    date = '2018-07-02'
    Paramss = Params(index_code, level, date)
    d = Paramss.prepare()
    print(d)
    #a.to_excel('/Users/yunongwu/Desktop/a.xlsx')
    pass