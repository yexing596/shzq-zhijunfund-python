import pandas as pd
import numpy as np
from app.repository.fund_hist_type import get_maincode_hist_types, get_maincode_hist_types_code
from app.utils import *
from app.common.log import logger

"""
Note: 
1. only quarter-end dates are considered relevant;
2. maincode is used so as not to inflate the crowding indicator;
3. for retention(), complete records for the last 3 quarter-end dates, i.e. 2 quarter pairs, are used;
4. for crowding(), complete records on the last 2 quarter-end dates are used.
"""


class KeystockStats:
    def __init__(self, **kwargs):
        current_date = kwargs.get('date', pd.to_datetime('today').strftime("%Y-%m-%d"))
        self.report_dates = pd.date_range(start='1990-12-31', end=current_date, freq='3M')[-3:].strftime(
            "%Y-%m-%d").tolist()

        query = f"""
                select distinct fi.MainCode maincode, fk.report_date, fk.stock_code
                from fund_keystock fk
                inner join
                fund_information fi
                on fk.secucode = fi.SecuCode
                where fk.report_date in {str(tuple(self.report_dates))}
                """
        self.data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        self.data = self.data.sort_values(by='report_date')
        # query = f"""
        #         select distinct maincode
        #         from fund_type
        #         where (first_class_code = 1) or (second_class_code in (1, 2))
        #         """
        # self.stockfund_list = pd.read_sql(query, DbUtil.get_conn())['maincode'].tolist()
        self.stockfund = self.data['maincode'].unique().tolist()
        self.fund_types = get_maincode_hist_types(self.stockfund)
        self.fund_types = self.fund_types.sort_values(by='start_date')
        self.data = pd.merge_asof(self.data, self.fund_types, by='maincode',
                                    left_on='report_date', right_on='start_date',
                                    direction='backward')
        self.data = self.data[self.data['fund_type'].isin(
            ['普通股票基金', '港股通股票基金', '偏股混合基金', '灵活配置混合基金', '港股通混合基金',
             '封闭式股票基金', '封闭式混合基金'])]
    def retention(self):
        # 1. for the last and penultimate quarters
        # list of funds with records in both dates
        fund_list = self.data[self.data['report_date'] == self.report_dates[-1]].merge(
            self.data[self.data['report_date'] == self.report_dates[-2]], on='maincode')['maincode'].unique().tolist()

        mean_stock_count = (self.data[(self.data['maincode'].isin(fund_list))  # average for each fund
                                      & (self.data['report_date'].isin(self.report_dates[-2:]))]
                            .groupby('maincode')['stock_code'].count() / 2).rename('count').reset_index()

        res_1 = self.data[self.data['report_date'] == self.report_dates[-1]].merge(
            self.data[self.data['report_date'] == self.report_dates[-2]], on=['maincode', 'stock_code'], how='left')
        res_1 = res_1[res_1['maincode'].isin(fund_list)]

        res_1 = res_1.groupby('maincode')['report_date_y'].count().rename('retention').reset_index() \
            .merge(mean_stock_count)
        res_1['retention'] /= res_1['count']
        res_1 = res_1.drop(columns='count')

        res_1 = res_1.replace([-np.inf, np.inf], np.nan).dropna()
        res_1['report_date'] = self.report_dates[-1]

        # 2. for the penultimate and antepenultimate quarters
        fund_list = self.data[self.data['report_date'] == self.report_dates[-2]].merge(
            self.data[self.data['report_date'] == self.report_dates[-3]], on='maincode')['maincode'].unique().tolist()

        mean_stock_count = (self.data[(self.data['maincode'].isin(fund_list))  # average for each fund
                                      & (self.data['report_date'].isin(self.report_dates[-3: -1]))]
                            .groupby('maincode')['stock_code'].count() / 2).rename('count').reset_index()

        res_2 = self.data[self.data['report_date'] == self.report_dates[-2]].merge(
            self.data[self.data['report_date'] == self.report_dates[-3]], on=['maincode', 'stock_code'], how='left')
        res_2 = res_2[res_2['maincode'].isin(fund_list)]

        res_2 = res_2.groupby('maincode')['report_date_y'].count().rename('retention').reset_index() \
            .merge(mean_stock_count)
        res_2['retention'] /= res_2['count']
        res_2 = res_2.drop(columns='count')

        res_2 = res_2.replace([-np.inf, np.inf], np.nan).dropna()
        res_2['report_date'] = self.report_dates[-2]

        res = pd.concat([res_1, res_2], ignore_index=True)
        res['report_date'] = pd.to_datetime(res['report_date'])
        res = res.sort_values(by='report_date')
        res = pd.merge_asof(res, self.fund_types, by='maincode',
                            left_on='report_date', right_on='start_date',
                            direction='backward')
        res = res.drop('start_date', axis=1)
        return res

    def crowding(self):
        """
        Note:
        crowding() is also processing data in 2 batches w.r.t. the latest 2 quartere-end dates (as retention() is),
        so that 'retention' and 'crowding' can be stored as one table without causing updating issues.
        """

        # filter out non-stock funds
        # self.data = self.data[self.data['maincode'].isin(self.stockfund_list)]

        # 1. for the last quarters
        data = self.data[self.data['report_date'] == self.report_dates[-1]]
        if data.empty:
            res_1 = pd.DataFrame()
        else:
            mean_stock_count = data.shape[0] / data['maincode'].unique().shape[0]  # average over all funds
            res_1 = data.groupby('maincode').apply(
                lambda x: data[data['stock_code'].isin(x['stock_code'].tolist())].shape[0]
                          / mean_stock_count).rename('crowding').reset_index()
            res_1['report_date'] = self.report_dates[-1]

        # 2. for the penultimate quarters
        data = self.data[self.data['report_date'] == self.report_dates[-2]]
        if data.empty:
            res_2 = pd.DataFrame()
        else:
            mean_stock_count = data.shape[0] / data['maincode'].unique().shape[0]  # average over all funds
            res_2 = data.groupby('maincode').apply(
                lambda x: data[data['stock_code'].isin(x['stock_code'].tolist())].shape[0]
                          / mean_stock_count).rename('crowding').reset_index()
            res_2['report_date'] = self.report_dates[-2]

        res = pd.concat([res_1, res_2], ignore_index=True)
        res['report_date'] = pd.to_datetime(res['report_date'])
        res = res.sort_values(by='report_date')
        res = pd.merge_asof(res, self.fund_types, by='maincode',
                                  left_on='report_date', right_on='start_date',
                                  direction='backward')
        res = res.drop('start_date', axis=1)
        return res


class KeyfundStats:
    def __init__(self, **kwargs):
        current_date = kwargs.get('date', pd.to_datetime('today').strftime("%Y-%m-%d"))
        self.report_dates = pd.date_range(start='1990-12-31', end=current_date, freq='3M')[-3:].strftime(
            "%Y-%m-%d").tolist()

        query = f"""
                select distinct fi.maincode, fk.report_date, fk.fund_code
                from fund_keyfund fk
                inner join
                fund_information fi
                on fk.secucode = fi.secucode
                where report_date in {str(tuple(self.report_dates))}
                """
        self.data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        self.data = self.data.sort_values(by='report_date')
        if not self.data.empty:

        # query = f"""
        #         select distinct maincode
        #         from funddata.fund_type
        #         where first_class_code = 9
        #         """
            self.foflist = self.data['maincode'].unique().tolist()

            self.fund_types = get_maincode_hist_types_code(self.foflist)
            self.fund_types = self.fund_types.sort_values(by='start_date')
            self.data = pd.merge_asof(self.data, self.fund_types, by='maincode',
                                      left_on='report_date', right_on='start_date',
                                      direction='backward')
            self.data = self.data[self.data['third_class_code'].isin(['152010', '152020', '152030', '152040', '152050',
                                                                      '153010', '153020', '153030', '153040', '153050',
                                                                      '153060', '153070', '153080', '153090', '153100',
                                                                      '154010', '154020', '154030'])]
            # self.data = self.data[self.data['fund_type'] == 'FOF']
            self.data = self.data.drop(columns={'third_class_code'})
            self.fund_types = self.fund_types.drop(columns={'third_class_code'})

    def retention(self):
        # 1. for the last and penultimate quarters
        # list of funds with records in both dates
        if self.data.empty:
            return pd.DataFrame()
        fund_list = self.data[self.data['report_date'] == self.report_dates[-1]].merge(
            self.data[self.data['report_date'] == self.report_dates[-2]], on='maincode')['maincode'].unique().tolist()

        mean_fund_count = (self.data[(self.data['maincode'].isin(fund_list))  # average for each fund
                                      & (self.data['report_date'].isin(self.report_dates[-2:]))]
                            .groupby('maincode')['fund_code'].count() / 2).rename('count').reset_index()

        res_1 = self.data[self.data['report_date'] == self.report_dates[-1]].merge(
            self.data[self.data['report_date'] == self.report_dates[-2]], on=['maincode', 'fund_code'], how='left')
        res_1 = res_1[res_1['maincode'].isin(fund_list)]

        res_1 = res_1.groupby('maincode')['report_date_y'].count().rename('retention').reset_index() \
            .merge(mean_fund_count)
        res_1['retention'] /= res_1['count']
        res_1 = res_1.drop(columns='count')

        res_1 = res_1.replace([-np.inf, np.inf], np.nan).dropna()
        res_1['report_date'] = self.report_dates[-1]

        # 2. for the penultimate and antepenultimate quarters
        fund_list = self.data[self.data['report_date'] == self.report_dates[-2]].merge(
            self.data[self.data['report_date'] == self.report_dates[-3]], on='maincode')['maincode'].unique().tolist()

        mean_fund_count = (self.data[(self.data['maincode'].isin(fund_list))  # average for each fund
                                      & (self.data['report_date'].isin(self.report_dates[-3: -1]))]
                            .groupby('maincode')['fund_code'].count() / 2).rename('count').reset_index()

        res_2 = self.data[self.data['report_date'] == self.report_dates[-2]].merge(
            self.data[self.data['report_date'] == self.report_dates[-3]], on=['maincode', 'fund_code'], how='left')
        res_2 = res_2[res_2['maincode'].isin(fund_list)]

        res_2 = res_2.groupby('maincode')['report_date_y'].count().rename('retention').reset_index() \
            .merge(mean_fund_count)
        res_2['retention'] /= res_2['count']
        res_2 = res_2.drop(columns='count')

        res_2 = res_2.replace([-np.inf, np.inf], np.nan).dropna()
        res_2['report_date'] = self.report_dates[-2]

        res = pd.concat([res_1, res_2], ignore_index=True)
        res['report_date'] = pd.to_datetime(res['report_date'])
        res = res.sort_values(by='report_date')
        res = pd.merge_asof(res, self.fund_types, by='maincode',
                            left_on='report_date', right_on='start_date',
                            direction='backward')
        res = res.drop('start_date', axis=1)
        return res

    def crowding(self):
        """
        Note:
        crowding() is also processing data in 2 batches w.r.t. the latest 2 quartere-end dates (as retention() is),
        so that 'retention' and 'crowding' can be stored as one table without causing updating issues.
        """

        # filter out non-stock funds
        # self.data = self.data[self.data['maincode'].isin(self.fof_list)]

        # 1. for the last quarters
        data = self.data[self.data['report_date'] == self.report_dates[-1]]
        if data.empty:
            res_1 = pd.DataFrame()
        else:
            mean_fund_count = data.shape[0] / data['maincode'].unique().shape[0]  # average over all funds
            res_1 = data.groupby('maincode').apply(
                lambda x: data[data['fund_code'].isin(x['fund_code'].tolist())].shape[0]
                          / mean_fund_count).rename('crowding').reset_index()
            res_1['report_date'] = self.report_dates[-1]

        # 2. for the penultimate quarters
        data = self.data[self.data['report_date'] == self.report_dates[-2]]
        if data.empty:
            res_2 = pd.DataFrame()
        else:
            mean_fund_count = data.shape[0] / data['maincode'].unique().shape[0]  # average over all funds
            res_2 = data.groupby('maincode').apply(
                lambda x: data[data['fund_code'].isin(x['fund_code'].tolist())].shape[0]
                          / mean_fund_count).rename('crowding').reset_index()
            res_2['report_date'] = self.report_dates[-2]

        res = pd.concat([res_1, res_2], ignore_index=True)
        res['report_date'] = pd.to_datetime(res['report_date'])
        res = res.sort_values(by='report_date')
        res = pd.merge_asof(res, self.fund_types, by='maincode',
                            left_on='report_date', right_on='start_date',
                            direction='backward')
        res = res.drop('start_date', axis=1)
        return res


def keystock_concentration(dates: list):
    # query = f"""
    #         select distinct secucode, report_date, ratio_nv
    #         from funddata.fund_assetallocation
    #         where asset_type_code = 10020
    #         and report_date in {str(tuple(dates)).replace(',)', ')')}
    #         """
    # data_asset = pd.read_sql(query, DbUtil.get_conn())

    query = f"""
            select distinct secucode, report_date, sum(ratio_nv) as concentration
            from fund_keystock
            where report_date in {str(tuple(dates)).replace(',)', ')')}
            group by secucode, report_date
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
            select distinct SecuCode secucode, MainCode maincode
            from fund_information
            """
    data_code = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    # data = data_asset.merge(data_keystock, on=['secucode', 'report_date'])
    # data['concentration'] = data['ratio_nv_keystock'] / data['ratio_nv']
    data = data.merge(data_code, on='secucode')
    data = data[['maincode', 'report_date', 'concentration']]
    data = data.drop_duplicates(subset=['maincode', 'report_date'])

    # 最新报告期入库新表 SHZQ_Fund_KeyStock_Concentration
    try:
        data_conc = data[data['report_date'] == dates[-1]]
        logger.info(f'data_conc: {len(data_conc)}')
        DbHandleUtil.save('SHZQ_Fund_KeyStock_Concentration', data_conc, 'jywinnet', has_jsid=False)
    except Exception as e:
        logger.error(e)

    return data


def keyfund_concentration(dates: list):
    # query = f"""
    #         select distinct secucode, report_date, ratio_nv
    #         from funddata.fund_assetallocation
    #         where asset_type_code = 10015
    #         and report_date in {str(tuple(dates)).replace(',)', ')')}
    #         """
    # data_asset = pd.read_sql(query, DbUtil.get_conn())

    query = f"""
            select distinct secucode, report_date, sum(ratio_nv) as concentration
            from fund_keyfund
            where report_date in {str(tuple(dates)).replace(',)', ')')}
            group by secucode, report_date
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
            select distinct secucode, maincode
            from fund_information
            """
    data_code = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    # data = data.merge(data_code, on='secucode')
    # data['concentration'] = data['ratio_nv_keyfund'] / data['ratio_nv']
    data = data.merge(data_code, on='secucode')
    data = data[['maincode', 'report_date', 'concentration']]
    data = data.drop_duplicates(subset=['maincode', 'report_date'])
    return data


# this is a light-weight task, and is recommended to run weekly
def keystock_stats_weekly(*args, init=False):
    # args could only contain one element: "params" (dict/JSON) from xxljob
    if args:
        init = args[0].get('init', False)

    if init:
        for i in range(500):  # Note: earliest record in fund_keystock is 1998-06-30
            date = (pd.to_datetime('1998-09-30') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
            logger.info(date)
            if date > pd.to_datetime('today').strftime("%Y-%m-%d"):  # Note: comparing strings
                break
            try:
                flag = 'keystocks'
                handle = KeystockStats(date=date)
                retention = handle.retention()
                crowding = handle.crowding()
                res = pd.merge(retention, crowding, on=['maincode', 'report_date', 'fund_type'], how='outer')
                # attach concentration
                concentration = keystock_concentration(pd.to_datetime(res['report_date'].unique().tolist()))
                res['report_date'] = pd.to_datetime(res['report_date'])
                res = res.merge(concentration, on=['maincode', 'report_date'])
                res = calculate_fund_keystock_stats_ranking(res)
                res_mean = res.groupby(['fund_type', 'report_date']) \
                    [['retention', 'crowding', 'concentration']].mean().reset_index()
                DbHandleUtil.save('fund_keystock_stats', res, 'zhijunfund')
                DbHandleUtil.save('fund_keystock_stats_mean', res_mean, 'zhijunfund')
                flag = 'keyfunds'
                handle = KeyfundStats(date=date)
                retention = handle.retention()
                if retention.empty:
                    continue
                crowding = handle.crowding()
                res = pd.merge(retention, crowding, on=['maincode', 'report_date', 'fund_type'], how='outer')
                # attach concentration
                concentration = keyfund_concentration(pd.to_datetime(res['report_date'].unique().tolist()))
                res['report_date'] = pd.to_datetime(res['report_date'])
                res = res.merge(concentration, on=['maincode', 'report_date'])
                res = calculate_fund_keystock_stats_ranking(res)
                DbHandleUtil.save('fund_keystock_stats', res, 'zhijunfund')
                res_mean = res.groupby(['fund_type', 'report_date']) \
                    [['retention', 'crowding', 'concentration']].mean().reset_index()
                if res_mean['report_date'].tolist:
                    res_mean['report_date'] = res_mean['report_date'].apply(lambda x: x.strftime('%Y-%m-%d'))
                    end_date_list_m = str(tuple(res_mean['report_date'].unique().tolist())).replace(',)', ')')

                    DbHandleUtil.save('fund_keystock_stats_mean', res_mean, 'zhijunfund',
                              ext_sql="""delete from fund_keystock_stats_mean 
                                                 where report_date in {} and fund_type like 'FOF'
                                                 """.format(end_date_list_m), del_data=False)
            except Exception as e:
                logger.error(f"keystock_stats() ({flag}) ({date}) failed: {e}")
                continue
    else:
        try:
            flag = 'keystocks'
            handle = KeystockStats()
            retention = handle.retention()
            crowding = handle.crowding()
            res = pd.merge(retention, crowding, on=['maincode', 'report_date', 'fund_type'], how='outer')
            # attach concentration
            concentration = keystock_concentration(pd.to_datetime(res['report_date'].unique().tolist()))
            res['report_date'] = pd.to_datetime(res['report_date'])
            res = res.merge(concentration, on=['maincode', 'report_date'])
            res = calculate_fund_keystock_stats_ranking(res)
            res_mean = res.groupby(['fund_type', 'report_date'])\
                        [['retention', 'crowding', 'concentration']].mean().reset_index()
            DbHandleUtil.save('fund_keystock_stats', res, 'zhijunfund')
            DbHandleUtil.save('fund_keystock_stats_mean', res_mean, 'zhijunfund')

            flag = 'keyfunds'
            handle = KeyfundStats()
            retention = handle.retention()
            crowding = handle.crowding()
            res = pd.merge(retention, crowding, on=['maincode', 'report_date', 'fund_type'], how='outer')

            # attach concentration
            concentration = keyfund_concentration(pd.to_datetime(res['report_date'].unique().tolist()))
            res['report_date'] = pd.to_datetime(res['report_date'])
            res = res.merge(concentration, on=['maincode', 'report_date'])
            res = calculate_fund_keystock_stats_ranking(res)
            res_mean = res.groupby(['fund_type', 'report_date']) \
                [['retention', 'crowding', 'concentration']].mean().reset_index()
            DbHandleUtil.save('fund_keystock_stats', res, 'zhijunfund')
            DbHandleUtil.save('fund_keystock_stats_mean', res_mean, 'zhijunfund')
        except Exception as e:
            logger.error(f"keystock_stats() ({flag}) failed: {e}")
    pass


def calculate_fund_keystock_stats_ranking(res):
    res['rank_num_ret'] = res.groupby(['report_date', 'fund_type'])['retention'].rank(method='min', ascending=False)
    rank_all_num_ret = res.groupby(['report_date', 'fund_type'])['retention'].apply(lambda x: len(x.dropna()))
    rank_all_num_ret = rank_all_num_ret.reset_index().rename(columns={'retention': 'rank_all_num_ret'})
    res = res.merge(rank_all_num_ret, on=['report_date', 'fund_type'], how='left')
    res['rank_num_cro'] = res.groupby(['report_date', 'fund_type'])['crowding'].rank(method='min', ascending=False)
    rank_all_num_cro = res.groupby(['report_date', 'fund_type'])['crowding'].apply(lambda x: len(x.dropna()))
    rank_all_num_cro = rank_all_num_cro.reset_index().rename(columns={'crowding': 'rank_all_num_cro'})
    res = res.merge(rank_all_num_cro, on=['report_date', 'fund_type'], how='left')
    res['rank_num_con'] = res.groupby(['report_date', 'fund_type'])['concentration'].rank(method='min', ascending=False)
    rank_all_num_con = res.groupby(['report_date', 'fund_type'])['concentration'].apply(lambda x: len(x.dropna()))
    rank_all_num_con = rank_all_num_con.reset_index().rename(columns={'concentration': 'rank_all_num_con'})
    res = res.merge(rank_all_num_con, on=['report_date', 'fund_type'], how='left')
    return res

def sync_hist_keystock_stats_weekly():
    keystock_stats_weekly(init=True)

if __name__ == '__main__':
    sync_hist_keystock_stats_weekly()
