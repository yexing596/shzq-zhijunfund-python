import numpy as np
import pandas as pd
import time
from collections import OrderedDict
from dateutil.relativedelta import relativedelta
from functools import reduce
from app.model.ptfpy import Portfolio
from app.utils import *
from app.common.log import logger
from app.repository.QT_TradingDayNew import *
import datetime

from datetime import timedelta

df_dict = {
    'df_stock_ret': pd.DataFrame(),
    'df_index_components': pd.DataFrame(),
    'df_stock_ind': pd.DataFrame(),
    'df_keystock': pd.DataFrame(),
    'df_stockdetail': pd.DataFrame(),
    'df_fund_type': pd.DataFrame()
}

class FundBrinson:
    def __init__(self, fund: str, secucode: str, fund_start_date: str, end_date: str,
                 index_codes: list, standards: list, port_types: list):
        self.maincode = fund
        self.secucode = secucode
        self.start_date = pd.to_datetime('2017-01-01')
        self.fund_start_date = pd.to_datetime(fund_start_date)
        self.end_date = pd.to_datetime(end_date)
        self.index_codes = index_codes
        self.standards = standards
        self.port_types = port_types

    def prepare(self):
        logger.info(self.secucode)
        if df_dict['df_stock_ret'].empty:
            logger.info('start to fetch stock ret')
            df_dict['df_stock_ret'] = self.fetch_stock_ret()
            logger.info('stock ret fetched')
        if df_dict['df_index_components'].empty:
            df_dict['df_index_components'] = self.fetch_index_components()
        if len(df_dict['df_stock_ind']) == 0:
            df_dict['df_stock_ind'] = self.fetch_stock_industry()
        if df_dict['df_keystock'].empty:
            logger.info('start to fetch fund key stock')
            df_dict['df_keystock'] = self.fetch_fund_keystocks()
            logger.info('fund key stock fetched')
        if df_dict['df_stockdetail'].empty:
            logger.info('start to fetch fund stock detail')
            df_dict['df_stockdetail'] = self.fetch_fund_stockdetail()
            logger.info('fund stock detail fetched')
        if df_dict['df_fund_type'].empty:
            df_dict['df_fund_type'] = self.fetch_fund_hist_type()

        self.keystocks = self.get_fund_keystocks()
        self.stockdetail = self.get_fund_stockdetail()
        self.fund_type = self.get_fund_type()

    def fetch_stock_ret(self):
        """
        stock return data cacher:
        incl. stock_daily_quote and stock_hk_daily_quote
        """
        query = """
            select distinct date as end_date, code, simple_return as ret
            from stock_daily_quote
            where date >= '{start}'
            and date <= '{end}'
            """.format(start=self.start_date, end=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.set_index('code')
        # data = data.drop_duplicates(subset=['end_date', 'code'], keep='last')
        # transform to pivot table and save to file
        # data = data.pivot(index='end_date', columns='code', values='ret').reset_index()
        return data

    def fetch_index_components(self):
        query = """
        select distinct index_code, end_date as report_date, stock_code, weight as ratio_nv
        from index_components_weight
        where index_code in ({index_code})
        and end_date > '{start}'
        and end_date <= '{end}'
        """.format(index_code=','.join(index_code for index_code in self.index_codes),
                   start=self.start_date, end=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data

    def fetch_stock_industry(self):
        query = """
        select distinct secucode stock_code, first_industry, standard
        from stock_industry
        where standard in ({standard})
        and if_executed = 1
        -- another column is needed to filtered out non-stock assets
        """.format(standard=','.join(str(standard) for standard in self.standards))
        ind_dict = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        #ind_dict = {k: v.tolist() for k, v in ind_dict.groupby('first_industry')['secucode']}
        return ind_dict

    def fetch_fund_keystocks(self):
        query = """
        select secucode, report_date, stock_code, ratio_nv
        from fund_keystock
        where report_date > '{start}'
        and report_date <= '{end}'
        """.format(start=self.start_date, end=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.set_index('secucode')
        return data

    def fetch_fund_stockdetail(self):
        query = """
        select secucode, report_date, stock_code, ratio_nv
        from fund_stockdetail
        where report_date > '{start}'
        and report_date <= '{end}'
        """.format(start=self.start_date, end=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.set_index('secucode')
        return data

    def fetch_fund_hist_type(self):
        query = """
        select secucode, start_date, third_class_type
        from fund_hist_type
        where start_date < '{date}'
        and first_class_code in (10, 11, 12, 16)
        """.format(date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['secucode', 'start_date'])
        data = data.set_index('secucode')
        return data

    def get_fund_keystocks(self):
        if self.secucode in df_dict['df_keystock'].index:
            df = df_dict['df_keystock'].loc[self.secucode]
            if not isinstance(df, pd.DataFrame):
                df = df.to_frame()
                df = pd.DataFrame(df.values.T, columns=df.index)
            df = df.set_index('report_date')
        else:
            df = pd.DataFrame()
        return df

    def get_fund_stockdetail(self):
        if self.secucode in df_dict['df_stockdetail'].index:
            df = df_dict['df_stockdetail'].loc[self.secucode]
            if not isinstance(df, pd.DataFrame):
                df = df.to_frame()
                df = pd.DataFrame(df.values.T, columns=df.index)
            df = df.set_index('report_date')
        else:
            df = pd.DataFrame()
        return df

    def get_main_port(self, port_type, start):
        if port_type == 0:
            main_port = self.keystocks[self.keystocks.index >= start - relativedelta(months=12)]
        else:
            main_port = self.stockdetail[self.stockdetail.index >= start - relativedelta(months=12)]
        if not main_port.empty:
            main_port['ratio_nv'] = main_port['ratio_nv'].astype('float')
            main_port = main_port.pivot_table(index='report_date', columns='stock_code', values='ratio_nv')
        else:
            main_port = pd.DataFrame()
        return main_port

    def get_fund_type(self):
        if self.secucode in df_dict['df_fund_type'].index:
            df = df_dict['df_fund_type'].loc[self.secucode]
            if not isinstance(df, pd.DataFrame):
                df = df.to_frame()
                df = pd.DataFrame(df.values.T, columns=df.index)
            fund_type = df['third_class_type'].iloc[-1]
        else:
            fund_type = None
        return fund_type

    def get_base_port(self, index_code, start, port_type):
        if port_type == 0:
            months = [3, 6, 9, 12]
        else:
            months = [6, 12]
        df = df_dict['df_index_components'][df_dict['df_index_components']['index_code'] == index_code]
        df = df[df['report_date'] >= start - relativedelta(months=12)]
        df['month'] = df['report_date'].dt.month
        df = df[df['month'].isin(months)]
        df = df.pivot_table(index='report_date', columns='stock_code', values='ratio_nv')
        return df



    # def industry_decomp(self, start, end, standard, keystock=True, rebalance=True):
    #     if keystock:
    #         schema = self.keystocks[self.keystocks.index > start + relativedelta(months=-12)]
    #     else:
    #         schema = self.stockdetail[self.stockdetail.index > start + relativedelta(months=-12)]
    #     schema = schema.pivot(index='report_date', columns='stock_code', values='ratio_nv')
    #     stock_list = schema.columns.tolist()
    #     try:
    #         begin_date = max([i for i in schema.index if i <= pd.to_datetime(start)])
    #     except ValueError:  # in case there aren't any date earlier than 'start', abort
    #         return
    #     schema.loc[pd.to_datetime(start), :] = schema.loc[begin_date, :]
    #     schema = schema[schema.index >= pd.to_datetime(start)]
    #
    #     schema = OrderedDict({k.to_pydatetime(): {i: j for i, j in v.items() if pd.notnull(j)}
    #                           for k, v in schema.T.to_dict().items()})
    #     # end mark
    #     schema[pd.to_datetime(end).to_pydatetime()] = {}
    #     # order by date
    #     schema = OrderedDict(sorted(schema.items()))
    #
    #     data = df_dict['df_stock_ret'][df_dict['df_stock_ret'].index.isin(stock_list)]
    #     data = data[(data['end_date'] >= start) & (data['end_date'] <= end)]
    #     data = data.reset_index()
    #     data = data.pivot(index='end_date', columns='code', values='ret')
    #
    #     res = Portfolio(data,
    #                     schema,
    #                     schema_type='weight',
    #                     price_data=False,
    #                     rebalance=rebalance,
    #                     silent=True)
    #     # note: the values in 'res' are cumulative returns, so is the final result.
    #     res = res.return_decomp(cumulative=True)
    #     result = pd.DataFrame(index=res.index)
    #     stock_ind = self.df['df_stock_ind'][[self.df['df_stock_ind']['standard'] == standard]]
    #     for i in stock_ind.keys():
    #         tmp = res.loc[:, res.columns.isin(stock_ind[i])].sum(axis=1).rename(i)
    #         result = pd.concat([result, tmp], axis=1)
    #     return result

    def brinson_attribution(self, index_code, start, end, standard, port_type):
        """
        1. get schemas for the fund and the index (benchmark)
        """
        a = time.time()
        main_port = self.get_main_port(port_type, start)
        if main_port.empty:
            return pd.DataFrame()
        b = time.time()
        logger.info('get main port time: %s' % (b-a))
        base_port = self.get_base_port(index_code, start, port_type)
        c = time.time()
        logger.info('get base port time: %s' % (c - b))
        # logger.info('main port: %s' % main_port)
        # logger.info('base port: %s' % base_port)
        sw_inds = ['银行', '房地产', '医药生物', '公用事业', '综合', '机械设备', '建筑装饰', '建筑材料', '家用电器',
                   '汽车', '食品饮料', '电子', '计算机', '交通运输', '轻工制造', '通信', '社会服务', '传媒', '农林牧渔',
                   '商贸零售', '基础化工', '有色金属', '非银金融', '电力设备', '国防军工', '煤炭', '纺织服饰', '钢铁',
                   '环保', '石油石化', '美容护理']
        # note: the industry classification is ONLY based on the latest information
        ind_dict = df_dict['df_stock_ind'][df_dict['df_stock_ind']['standard'] == standard]
        if standard == 38:
            ind_dict = ind_dict[ind_dict['first_industry'].isin(sw_inds)]
        ind_dict = {k: v.tolist() for k, v in ind_dict.groupby('first_industry')['stock_code']}
        stock_list = base_port.columns.tolist()  # for reading stock returns from db
        # truncate, and match the first date to 'start'
        min_date = base_port[base_port.index <= pd.to_datetime(start)].index.max()
        base_port = base_port.reset_index()
        base_port.loc[base_port['report_date'] == min_date, 'report_date'] = start
        base_port = base_port.set_index('report_date')
        base_port = base_port[base_port.index >= pd.to_datetime(start)]
        base_min = base_port.index.min()
        # the composition of a fund is discrete w/ rebalancing ONLY on quarterly/semi-annually dates

        tmp_list = main_port.columns.tolist()  # for reading stock returns from db
        stock_list = list(set(stock_list + tmp_list))
        # truncate, and match the first date to 'start'
        main_port = main_port.reset_index()
        main_port.loc[main_port['report_date'] == min_date, 'report_date'] = start
        main_port = main_port.set_index('report_date')
        main_port = main_port[main_port.index >= pd.to_datetime(start)]
        main_min = main_port.index.min()
        min_start = max(base_min, main_min)
        main_port = main_port[main_port.index >= min_start]
        base_port = base_port[base_port.index >= min_start]
        # keep dates compatible in both index_schema and fund_schema
        # Note: the first date in both schemas is 'start'
        fund_schema = main_port.sort_index()
        index_schema = base_port.sort_index()
        idx = fund_schema.index.union(index_schema.index)
        fund_schema = fund_schema.reindex(idx, method='ffill')
        index_schema = index_schema.reindex(idx, method='ffill')

        """
        2. loop to result

        1st loop: start/end pairs;
        2nd loop: industries;
        Note:
        1. if the fund/index has no stock in an industry, the schema will be empty;
        """
        data = df_dict['df_stock_ret'][df_dict['df_stock_ret'].index.isin(stock_list)]
        data = data[(data['end_date'] >= start) & (data['end_date'] <= end)]
        data = data.reset_index()
        data = data.pivot(index='end_date', columns='code', values='ret')
        columns = list(np.setdiff1d(stock_list, data.columns.tolist()))
        if len(columns) > 0:
            data = data.reset_index()
            data[columns] = pd.DataFrame([[0] * len(columns)], index=data.index)
            data = data.set_index('end_date')
        # logger.info('data: %s' % (data.head()))
        fund_cumret = 1
        index_cumret = 1
        result = pd.DataFrame(index=ind_dict.keys(),
                              columns=['excess_effect',
                                       'selection_effect',
                                       'allocation_effect']).fillna(0)
        d = time.time()
        logger.info('prepare for cal: %s' % (d - c))
        for _start, _end in zip(list(fund_schema.index), list(fund_schema.index[1:]) + [pd.to_datetime(end)]):
            """
            fund return as a whole
            Note: it might not be the same as sum(fund_subret), 
            because some stocks might not belong to any industry.
            """
            logger.info('start: %s' % _start)
            a = time.time()
            fund_schema_ = fund_schema.loc[_start, :].copy()  # note the underscore!
            index_schema_ = index_schema.loc[_start, :].copy()
            # logger.info(fund_schema_)
            # logger.info(index_schema_)
            """
            convert to OrderedDict schema
            """
            # fund
            fund_schema_ = OrderedDict({k.to_pydatetime(): {i: j for i, j in v.items() if pd.notnull(j)}
                                        for k, v in fund_schema_.to_frame().to_dict().items()})
            fund_schema_[pd.to_datetime(_end).to_pydatetime()] = {}
            fund_schema_ = OrderedDict(sorted(fund_schema_.items()))

            index_schema_ = OrderedDict({k.to_pydatetime(): {i: j for i, j in v.items() if pd.notnull(j)}
                                         for k, v in index_schema_.to_frame().to_dict().items()})
            index_schema_[pd.to_datetime(_end).to_pydatetime()] = {}
            index_schema_ = OrderedDict(sorted(index_schema_.items()))
            # aa = time.time()
            fund_ptf = Portfolio(data,
                                 fund_schema_,
                                 schema_type='weight',
                                 price_data=False,
                                 rebalance=True,
                                 silent=True)
            # bb = time.time()
            # logger.info('get_fund_ptf: %s' % (bb-aa))
            fund_ret = fund_ptf.ret.add(1).prod() - 1
            fund_cumret *= (fund_ret + 1)
            # aaa = time.time()
            index_ptf = Portfolio(data,
                                  index_schema_,
                                  schema_type='weight',
                                  price_data=False,
                                  rebalance=True,
                                  silent=True)
            # bbb = time.time()
            # logger.info('get_index_ptf: %s' % (bbb - aaa))
            index_ret = index_ptf.ret.add(1).prod() - 1
            index_cumret *= (index_ret + 1)
            # a = 0
            aaaa = time.time()
            for i in ind_dict.keys():
                logger.info('i: %s' % i)
                # industry filter
                index_schema_sub = index_schema.loc[_start, index_schema.columns.isin(ind_dict[i])].copy()
                fund_schema_sub = fund_schema.loc[_start, fund_schema.columns.isin(ind_dict[i])].copy()
                # industry weights
                index_weight = index_schema_sub.sum()
                fund_weight = fund_schema_sub.sum()
                # scale up schema weights to add up to 1
                index_schema_sub /= index_weight
                fund_schema_sub /= fund_weight
                """
                convert to OrderedDict schema
                """
                # fund
                fund_schema_sub = OrderedDict({k.to_pydatetime(): {i: j for i, j in v.items() if pd.notnull(j)}
                                               for k, v in fund_schema_sub.to_frame().to_dict().items()})
                fund_schema_sub[pd.to_datetime(_end).to_pydatetime()] = {}
                fund_schema_sub = OrderedDict(sorted(fund_schema_sub.items()))

                # benchmark
                index_schema_sub = OrderedDict({k.to_pydatetime(): {i: j for i, j in v.items() if pd.notnull(j)}
                                                for k, v in index_schema_sub.to_frame().to_dict().items()})
                index_schema_sub[pd.to_datetime(_end).to_pydatetime()] = {}
                index_schema_sub = OrderedDict(sorted(index_schema_sub.items()))

                """
                get cumulative returns
                """
                a = time.time()
                index_subptf = Portfolio(data,
                                         index_schema_sub,
                                         schema_type='weight',
                                         price_data=False,
                                         rebalance=True,
                                         silent=True)
                index_subret = index_subptf.ret.add(1).prod() - 1

                fund_subptf = Portfolio(data,
                                        fund_schema_sub,
                                        schema_type='weight',
                                        price_data=False,
                                        rebalance=True,
                                        silent=True)
                fund_subret = fund_subptf.ret.add(1).prod() - 1
                b = time.time()
                logger.info('each ind: %s' % (b-a))
                # single period brinson attribution for each industry
                excess = fund_weight * fund_subret - index_weight * index_subret
                selection = (fund_weight - index_weight) * fund_subret
                allocation = index_weight * (fund_subret - index_subret)
                result.loc[i, 'excess_effect'] = (result.loc[i, 'excess_effect'] * (1 + fund_ret)
                                                  + (index_cumret / (index_ret + 1)) * excess)
                result.loc[i, 'allocation_effect'] = (result.loc[i, 'allocation_effect'] * (1 + fund_ret)
                                                      + (index_cumret / (index_ret + 1)) * allocation)
                result.loc[i, 'selection_effect'] = (result.loc[i, 'selection_effect'] * (1 + fund_ret)
                                                     + (index_cumret / (index_ret + 1)) * selection)

            b = time.time()
            # logger.info('for end: %s' % (b - aaaa))
            logger.info('each round: %s' % (b-a))
        e = time.time()
        logger.info('cal: %s' % (e - d))
        result = result.sort_values(by='excess_effect', ascending=False)
        result_sum = pd.DataFrame(result[['excess_effect', 'selection_effect', 'allocation_effect']].sum()).T
        result_sum.index = ['合计']
        result = result_sum.append(result)
        result = result.reset_index()
        return result

    def calc(self):
        a = time.time()
        logger.info('secucode: %s' % (self.secucode))
        periods = [12, 36, 60]
        df4 = list()
        for index_code in self.index_codes:
            #logger.info(index_code)
            df3 = list()
            for port_type in self.port_types:
                logger.info('port_type: %s' % port_type)
                df2 = list()
                for standard in self.standards:
                    logger.info('standard: %s' % standard)
                    df1 = list()
                    for period in periods:
                        logger.info('period: %s' % period)
                        if period in [12, 36, 60, 84, 120]:
                            start = self.end_date + relativedelta(months=-period)
                        else:
                            start = self.fund_start_date
                        if self.fund_start_date < start:
                            result = self.brinson_attribution(index_code, start, self.end_date, standard, port_type)
                            result['period'] = str(period)
                            df1.append(result)
                        else:
                            continue
                    if len(df1) > 0:
                        df1 = pd.concat(df1, ignore_index=True, sort=False)
                        df1['industry_standard'] = standard
                        df2.append(df1)
                    else:
                        continue
                if len(df2) > 0:
                    df2 = pd.concat(df2, ignore_index=True, sort=False)
                    df2['port_type'] = port_type
                    df3.append(df2)
                else:
                    continue
            if len(df3) > 0:
                df3 = pd.concat(df3, ignore_index=True, sort=False)
                # df3['index_code'] = index_code
                df4.append(df3)
            else:
                continue
        if len(df4) > 0:
            df4 = pd.concat(df4, ignore_index=True, sort=False)
            df4['maincode'] = self.maincode
            df4['fund_type'] = self.fund_type
            df4['end_date'] = self.end_date
            df4 = df4.rename(columns={'index': 'industry'})
        else:
            df4 = pd.DataFrame()
        b = time.time()
        logger.info('time: %s' % (b-a))
        return df4


class FundBrinsonCalcJob:
    def __init__(self, end_date: str, index_codes: list, standards: list, port_types: list):
        self.end_date = pd.to_datetime(end_date)
        self.fund_list = None
        self.index_codes = index_codes
        self.standards = standards
        self.port_types = port_types

    def getFundList(self):
        query = """
                select distinct MainCode maincode, SecuCode secucode, StartDate start_date
                from fund_information
                where secucode = main_secucode
                and StartDate < '{date}'
                and (expire_date > '{date}' or expire_date is null)
                """.format(date=self.end_date)
        funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        query = """
        select fh.maincode from fund_hist_type fh
        join (select maincode,max(start_date) start_date from fund_hist_type
        where start_date < '{date}' group by maincode)  ft
        on ft.maincode = fh.maincode and ft.start_date = fh.start_date          
        and   (fh.first_class_code in (10, 11)
        or fh.third_class_code in (161010, 162010))
        """.format(date=self.end_date)
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type_codes = fund_type['maincode'].unique().tolist()
        # funds = funds.iloc[0:50]
        # fund_list = list(set(funds['maincode'].tolist()) & set(fund_type_codes))
        query = """
        select distinct maincode
        from fund_brinson
        where end_date = '{date}'
        """.format(date=self.end_date)
        no_funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        left_list = no_funds['maincode'].unique().tolist()
        funds = funds[funds['maincode'].isin(fund_type_codes)]
        funds = funds[~funds['maincode'].isin(left_list)]
        funds = funds.reset_index(level=0, drop=True)
        funds['start_date'] = funds['start_date'].apply(lambda x: x.strftime('%Y-%m-%d'))

        fund_list = funds['maincode'].tolist()
        secucode_list = funds['secucode'].tolist()
        fund_start_dates = funds['start_date'].tolist()

        return fund_list, secucode_list, fund_start_dates

    def getBrinsonByFund(self, fund, secucode, fund_start_date):
        return FundBrinson(fund, secucode, fund_start_date, end_date=self.end_date, index_codes=self.index_codes,
                           standards=self.standards, port_types=self.port_types)

    def start(self):
        self.fund_list, self.secucoode_list, self.fund_start_dates = self.getFundList()
        logger.info('number of fund: %s' % (len(self.fund_list)))
        self.brinson_list = list(map(self.getBrinsonByFund, self.fund_list, self.secucoode_list, self.fund_start_dates))
        # probs = list()
        for brinson in self.brinson_list:
            brinson.prepare()
        logger.info('data prepare finished')
        for brinson in self.brinson_list:
            brinson_result = brinson.calc()
            if not brinson_result.empty:
                DbHandleUtil.save('fund_brinson', brinson_result, 'zhijunfund')
        # earning_probs = pd.DataFrame(probs)
        return {'if_success': 'success'}

    def get_ranking(self):
        query = """
        select maincode, end_date, industry, industry_standard, excess_effect,
        allocation_effect, selection_effect, fund_type, port_type, period
        from fund_brinson
        where end_date = '{date}'
        """.format(date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # fund_types = data['fund_type'].unique().tolist()
        # period_list = ['12', '36', '60', '84', '120']
        # port_types = [0, 1]
        # standards = self.standards
        cols = ['excess_effect', 'allocation_effect', 'selection_effect']
        rank_nums = ['excess_rank_num', 'allocation_rank_num', 'selection_rank_num']
        all_nums = ['excess_rank_all_num', 'allocation_rank_all_num', 'selection_rank_all_num']
        dfs = list()
        for i in np.arange(len(cols)):
            ret = list()
            indicator = cols[i]
            rank_num = rank_nums[i]
            all_num = all_nums[i]
            for idx, group_ in data.groupby(['fund_type', 'port_type', 'period', 'industry_standard', 'industry']):
                temp = group_.copy()
                temp[rank_num] = temp.loc[:, indicator].rank(method='min', ascending=False)
                temp[all_num] = len(temp.dropna())
                ret.append(temp)
            result = pd.concat(ret)
            dfs.append(result[['maincode', 'end_date', 'fund_type', 'port_type', 'period', 'industry_standard',
                               'industry', indicator, rank_num, all_num]])
        df = reduce(lambda left, right: pd.merge(left, right,
                                                 on=['maincode', 'end_date', 'fund_type', 'port_type', 'period', 'industry_standard', 'industry'], how='outer'), dfs)

        DbHandleUtil.save('fund_brinson', df, 'zhijunfund')


def get_brinson_max_time():
    query = """
                select max(end_date) end_date
                from fund_brinson
                """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if not data.empty:
        data_time = pd.to_datetime(data['end_date'].iloc[0]).strftime('%Y-%m-%d')
    else:
        data_time = pd.to_datetime('2023-01-31').strftime('%Y-%m-%d')
    return data_time


def getMonthIter(start_month, end_month):
    out_month_arr = []
    dt_date = pd.to_datetime(start_month)

    while dt_date < pd.to_datetime(end_month):
        dt_date = dt_date + relativedelta(days=1) + relativedelta(months=1) + relativedelta(days=-1)
        out_month_arr.append(dt_date)
    return out_month_arr


def calculate_hist_fund_brinson(end_date):
    fs = FundBrinsonCalcJob(end_date=end_date, index_codes=['000300'], standards=[38],
                            port_types=[1])
    fs.start()
    fs.get_ranking()

def calculate_fund_brinson():
    today = pd.to_datetime('today')
    tomonth = '-'.join(today.strftime('%Y-%m-%d').split('-')[:-1] + ['01'])
    three_time = get_three_tradingday(tomonth)
    logger.info("three_time :{}".format(three_time))
    brinson_max_time = get_brinson_max_time()
    datatimes_lis = getMonthIter(brinson_max_time, today)
    if len(datatimes_lis) == 0:
        return
    if today.strftime('%Y-%m-%d') >= three_time and brinson_max_time < datatimes_lis[0].strftime('%Y-%m-%d') \
            and today.strftime('%Y-%m-%d') > datatimes_lis[0].strftime('%Y-%m-%d'):

        logger.info(datatimes_lis[0].strftime('%Y-%m-%d'))
        fs = FundBrinsonCalcJob(end_date=datatimes_lis[0].strftime('%Y-%m-%d'), index_codes=['000300'], standards=[38],
                                port_types=[1])
        fs.start()
        fs.get_ranking()

if __name__ == '__main__':
    calculate_fund_brinson()
    # fs = FundBrinsonCalcJob(end_date='2022-07-31', index_codes=['000300'], standards=[38],
    #                         port_types=[1])
    # df = fs.getBrinsonByFund(fund='240002')
    # df.prepare()
    # result = df.calc()
    pass
    # day = [(c[i] - b[i]).days for i in np.arange(len(b))]
    # e = np.arange(len(b)) + day
    # np.arange(len(b))