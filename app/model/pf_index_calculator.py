import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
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


def get_pf_index_sample(index_code, date):
    try:
        query = """
        select index_code, end_date, innercode
        from pf_index_sample
        where index_code = '{index_code}'
        and end_date = (select max(end_date) from pf_index_sample
        where index_code = '{index_code}' and end_date < '{date}')
        """.format(index_code=index_code, date=date)
        df = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return df
    finally:
        pass


def get_pf_return_by_date_and_type(innercodes, end_date):
    query = """
    select innercode, weekly_return fund_return
    from pf_weekly_ret
    where source = 3 and abs(weekly_return) < 1
    and innercode in ('{innercodes}')
    and date = '{end_date}'
    """.format(innercodes="','".join(str(innercode) for innercode in innercodes),
               end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data


def get_pf_unitnv_by_date_and_type(innercodes, end_date):
    query = """
    select mr.innercode, mr.complexnv unitnv 
    from pf_weekly_ret mr join (
    select innercode, max(date) end_date
    from pf_weekly_ret
    where source = 3 and abs(weekly_return) < 1
    and innercode in ('{innercodes}')
    and date < '{end_date}'
    group by innercode) me
    on mr.innercode = me.innercode
    and mr.date = me.end_date
    where abs(mr.weekly_return) < 1
    """.format(innercodes="','".join(str(innercode) for innercode in innercodes),
               end_date=end_date)

    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data


def get_last_pf_index_close(index_code, date):
    query = """
    select index_code, end_date, close
    from pf_index_weekly_quote
    where index_code = '{index_code}'
    and end_date < '{date}'
    order by end_date desc 
    limit 1
    """.format(index_code=index_code, date=date)
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    if data.empty:
        close = 1000
    else:
        close = data['close'].iloc[0]
    return close


def get_last_pf_index_date(index_code, date):
    query = """
    select index_code, end_date
    from pf_index_weekly_quote
    where index_code = '{index_code}'
    and end_date < '{date}'
    order by end_date desc 
    limit 1
    """.format(index_code=index_code, date=date)
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    if not data.empty:
        date = data['end_date'].iloc[0]
    else:
        date = None
    return date


def get_last_pf_date_before_date(date):
    try:
        query = """
            SELECT date TradingDay
            FROM pf_weekly_ret
            WHERE source = 3 and date < '%s'
            ORDER BY date DESC
            limit 1  
        """ % (date)
        last_tradingday = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        last_tradingday = last_tradingday['TradingDay'].iloc[0]
        return last_tradingday
    finally:
        pass


class Params:
    def __init__(self, index_code, level, date, s1_code, s2_code):
        self.index_code = index_code
        self.level = level
        self.date = pd.to_datetime(date)
        self.s1_code = s1_code
        self.s2_code = s2_code
        # self.type_code = self.get_fund_type_code()
        self.last_date = get_last_pf_date_before_date(self.date)
        pass

    def verify(self):
        """
        验证运算所需要的入参格式、数量等，不满足则抛出异常
        :return:
        """
        return_num = len(self.funds_return)
        nv_num = len(self.last_nvs)
        # share_num = len(self.last_quarter_shares)
        nums = pd.DataFrame({'index_code': [self.index_code], 'end_date': [self.date],
                             'return_num': [return_num], 'nv_num': [nv_num]})
        engine = DbUtil.get_engine('priv_fund')
        nums.to_sql('pf_index_log', engine, if_exists='append', index=False)

        pass

    def prepare(self) -> None:
        """
        准备分类指数计算所需要的参数
        :return:
        """
        a = time.time()
        fund_pool = get_pf_index_sample(self.index_code, self.date) # 获取数据库里上一日期的样本
        b = time.time()
        logger.info(b-a)
        current_pool = self.get_fund_pool() # 获取最新样本
        c = time.time()
        logger.info(c - b)
        sample_codes = fund_pool['innercode'].unique().tolist()  # 样本基金
        if not current_pool.empty:
            current_codes = current_pool['innercode'].unique().tolist()  # 最新基金池
        else:
            current_codes = []
        expire_codes = np.setdiff1d(sample_codes, current_codes)  # 样本基金与最新基金池的差为该日到期的基金
        if len(expire_codes) > 0:
            new_pool = fund_pool[~fund_pool['innercode'].isin(expire_codes)]  # 从基金池中剔除到期基金，但不增加新满足成立3个月的基金
            new_pool['end_date'] = self.date
            engine = DbUtil.get_engine('priv_fund')
            new_pool.to_sql('pf_index_sample', engine, if_exists='append', index=False)
        if fund_pool.empty:
            return {}
        innercodes = fund_pool.innercode.tolist()
        d = time.time()
        self.funds_return = get_pf_return_by_date_and_type(innercodes, self.date)
        e = time.time()
        logger.info(e - d)
        self.last_nvs = get_pf_unitnv_by_date_and_type(innercodes, self.date)
        f = time.time()
        logger.info(f - e)
        self.preclose = get_last_pf_index_close(self.index_code, self.date)
        g = time.time()
        logger.info(g - f)
        # self.last_quarter_shares = get_latest_shares(secucodes, self.date)
        h = time.time()
        logger.info(h - g)
        return {'preclose': self.preclose, 'funds_return': self.funds_return, 'last_nvs': self.last_nvs}
        # raise "Should not call getArgs by base class, must be implemented in subclass"

    # def get_fund_type_code(self):
    #     if self.level == 1:
    #         type_code = int(self.index_code[2:4])
    #     elif self.level == 2:
    #         type_code = int(self.index_code[2:6])
    #     else:
    #         type_code = int(self.index_code[2:])
    #     return type_code

    def get_fund_pool(self):
        if self.index_code == 'PF000001':
            query = """
            select b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 1 and 10 <= self.s1_code <= 99:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.asset_type_code = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 1 and 0 <= self.s1_code <= 9:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 2:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 3 and len(str(int(self.s1_code))) == 4:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level1 = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 3 and len(str(int(self.s1_code))) == 6:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level2 = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 3 and len(str(int(self.s1_code))) == 8:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level3 = {self.s1_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 4 and len(str(int(self.s2_code))) == 4:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level1 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 4 and len(str(int(self.s2_code))) == 6:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level2 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 4 and len(str(int(self.s2_code))) == 8:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level3 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 5 and len(str(int(self.s2_code))) == 4:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level1 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 5 and len(str(int(self.s2_code))) == 6:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level2 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        elif self.level == 5 and len(str(int(self.s2_code))) == 8:
            query = f"""
            select distinct b.innercode,greatest(a.inception_date,b.date) StartDate,a.liquidate_date expire_date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
            SELECT innercode, MIN(date) AS min_date
            FROM pf_weekly_ret where source = 3
            GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {self.s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level3 = {self.s2_code}
            where a.nav_data_freq in (1,2)
            """
        fund_types = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        if fund_types.empty:
            return pd.DataFrame()
        fund_types['expire_date'] = fund_types['expire_date'].fillna(pd.to_datetime('2100-01-01'))
        logger.info(fund_types)

        fund_pool = fund_types[(fund_types['StartDate'] <= self.date + relativedelta(months=-3)) &
                              (fund_types['expire_date'] > self.date)]

        # fund_pool = fund_pool[['innercode', 'first_class_code', 'second_class_code', 'third_class_code',
        #                        'first_class_type', 'second_class_type', 'third_class_type']]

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
    def __init__(self, index_code: str, level: int, date: str, s1_code: int, s2_code: int):
        self.params = Params(index_code, level, date, s1_code, s2_code)
        self.result = None

    def cal(self):
        inputs = self.params.prepare()
        if len(inputs) == 0:
            return pd.DataFrame()
        preclose = inputs['preclose']
        funds_return = inputs['funds_return']
        # last_nvs = inputs['last_nvs']
        # last_quarter_shares = inputs['last_quarter_shares']
        self.params.verify()
        # dfs = [funds_return, last_nvs]
        # df = reduce(lambda left, right: pd.merge(left, right,
        #                                          on=['innercode'], how='right'), dfs)

        funds_return = funds_return.fillna(0)
        if len(funds_return) > 0:
            close = round(preclose * (1 + (funds_return['fund_return'].sum() / len(funds_return))), 2)
            growth = close - preclose
            growth_rate = growth / preclose
            sample_size = len(funds_return)
            daily_quote = pd.DataFrame({'end_date': [self.params.date], 'index_code': [self.params.index_code],
                                        'preclose': [preclose], 'close': [close], 'growth': [growth],
                                        'growth_rate': [growth_rate], 'sample_size': [sample_size]})
        else:
            daily_quote = pd.DataFrame({'end_date': [self.params.date], 'index_code': [self.params.index_code],
                                        'preclose': [preclose], 'close': [np.nan], 'growth': [np.nan],
                                        'growth_rate': [np.nan], 'sample_size': [np.nan]})
        # self.result = self.doCalc()
        return daily_quote

    def doCalc(self) -> Result:
        result = Result()
        pass


def get_pf_index_category():
    query = """
    select index_code, type, base_date, s1_code, s2_code
    from pf_index_category where base_date is not null and base_date <= CURRENT_DATE
    """
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data


def get_pf_indexs_category(index_code):
    query = """
    select index_code, type, base_date, s1_code, s2_code
    from pf_index_category where index_code in {} and base_date is not null
    """.format(str(tuple(index_code)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    return data


def get_last_pf_index_sample_date(index_code):
    try:
        query = """
        select max(end_date) end_date
        from pf_index_sample
        where index_code = '{index_code}'
        """.format(index_code=index_code)
        df = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        date = df['end_date'].iloc[0]
        return date
    finally:
        pass


def define_pf_index_sample(index_codes=None, init=False):
    if index_codes:
        indexes = get_pf_indexs_category(index_codes)
    else:
        indexes = get_pf_index_category()
    today = pd.to_datetime(pd.to_datetime('today').date())
    index_codes = indexes['index_code'].tolist()
    levels = indexes['type'].tolist()
    base_dates = indexes['base_date'].tolist()
    s1_codes = indexes['s1_code'].tolist()
    s2_codes = indexes['s2_code'].tolist()
    engine = DbUtil.get_engine('priv_fund')
    sql_del = """delete from pf_index_sample"""
    with engine.connect() as conn:
        conn.execute(sql_del)

    for i in np.arange(len(indexes)):
        index_code = index_codes[i]
        logger.info(index_code)
        level = levels[i]
        base_date = base_dates[i]
        s1_code = s1_codes[i]
        s2_code = s2_codes[i]

        if init:
            # engine = DbUtil.get_engine('priv_fund')
            # sql_del = f"""delete from pf_index_sample where index_code = '{index_code}'"""
            # with engine.connect() as conn:
            #     conn.execute(sql_del)
            for j in np.arange(500):
                date = base_date + pd.offsets.QuarterEnd(j)
                logger.info(date)
                if date > today:
                    break
                df = Params(index_code=index_code, level=level, date=date, s1_code=s1_code, s2_code=s2_code).define_sample()
                if not df.empty:
                    df['index_code'] = index_code
                    df['end_date'] = date
                    df = df[['index_code', 'end_date', 'innercode']]
                    engine = DbUtil.get_engine('priv_fund')
                    df.to_sql('pf_index_sample', engine, if_exists='append', index=False)
        else:
            last = get_last_pf_index_sample_date(index_code)
            if not last:
                break
            date = last + pd.offsets.QuarterEnd(1)
            if date > today:
                continue
            df = Params(index_code=index_code, level=level, date=date, s1_code=s1_code, s2_code=s2_code).define_sample()
            if not df.empty:
                df['index_code'] = index_code
                df['end_date'] = date
                df = df[['index_code', 'end_date', 'innercode']]
                engine = DbUtil.get_engine('priv_fund')
                df.to_sql('pf_index_sample', engine, if_exists='append', index=False)


def get_available_pf_dates(start, end):
    query = """
    SELECT distinct date TradingDay
    FROM pf_weekly_ret
    WHERE date > '%s' 
    AND date <= '%s'
    AND source = 3
    order by date
    """ % (start, end)
    tradingdays = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
    if tradingdays.empty:
        return pd.DataFrame()
    tradingdays = tradingdays.sort_values(by='TradingDay')
    return tradingdays


def calculate_pf_index_weekly_quote():
    indexes = get_pf_index_category()
    #indexes = indexes.iloc[3:]
    today = pd.to_datetime(pd.to_datetime('today').date())
    # second_date = get_second_last_tradingday(today)
    # third_date = get_third_last_tradingday(today)
    index_codes = indexes['index_code'].tolist()
    levels = indexes['type'].tolist()
    base_dates = indexes['base_date'].tolist()
    s1_codes = indexes['s1_code'].tolist()
    s2_codes = indexes['s2_code'].tolist()
    engine = DbUtil.get_engine('priv_fund')
    sql_del1 = """delete from pf_index_weekly_quote"""
    sql_del2 = """delete from pf_index_log"""
    with engine.connect() as conn:
        conn.execute(sql_del1)
        conn.execute(sql_del2)

    for i in np.arange(len(indexes)):
        index_code = index_codes[i]
        level = levels[i]
        base_date = base_dates[i]
        s1_code = s1_codes[i]
        s2_code = s2_codes[i]
        last_date = get_last_pf_index_date(index_code, today)
        # last_date = pd.to_datetime('2023-07-28')
        if not last_date:
            last_date = base_date
            df = pd.DataFrame({'index_code': [index_code], 'end_date': [last_date],
                               'close': [1000], 'preclose': [np.nan], 'growth': [np.nan],
                               'growth_rate': [np.nan], 'sample_size': [np.nan]})
            #samples = FundTypeIndexCalculator(index_code=index_code, level=level, date=base_date).params.define_sample()
            engine = DbUtil.get_engine('priv_fund')
            df.to_sql('pf_index_weekly_quote', engine, if_exists='append', index=False)
        dates = get_available_pf_dates(last_date, today)
        if dates.empty:
            continue
        dates = dates['TradingDay'].tolist()
        for date in dates:
            logger.info('index code: %s, date: %s' % (index_code, date))
            df = FundTypeIndexCalculator(index_code=index_code, level=level, date=date, s1_code=s1_code, s2_code=s2_code).cal()
            # samples = FundTypeIndexCalculator(index_code=index_code, level=level, date=date).params.define_sample()
            if not df.empty:
                engine = DbUtil.get_engine('priv_fund')
                df.to_sql('pf_index_weekly_quote', engine, if_exists='append', index=False)


def sync_hist_define_pf_index_sample():
    index_codes = ['PF000001', 'PF000002', 'PF000011', 'PF200001', 'PF300003', 'PF310001']
    define_pf_index_sample(index_codes=index_codes, init=True)


def sync_hist_calculate_pf_index_weekly_quote():
    calculate_pf_index_weekly_quote()


if __name__ == '__main__':
    #df = Params(index_code='SZ111020', level=3, date='2022-03-31').define_sample()
    # a = FundTypeIndexCalculator(index_code='SZ130000', level=1, date='2018-07-01').cal()
    # index_code = 'SZ151000'
    # level = 1
    # date = '2018-07-02'
    # Paramss = Params(index_code, level, date)
    # d = Paramss.prepare()
    d = calculate_pf_index_weekly_quote()
    # d = define_pf_index_sample(init=True)
    print(d)
    #a.to_excel('/Users/yunongwu/Desktop/a.xlsx')
    pass