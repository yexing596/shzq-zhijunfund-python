from datetime import datetime

import pandas as pd
import numpy as np
import warnings
from collections import namedtuple
from dateutil.relativedelta import relativedelta

from app.model import fund_bond_style
from app.model.fund_manager_prefer_remark import get_manager_preferred_assettype
from app.utils import *
from app.common.log import logger
warnings.filterwarnings('ignore')

Result = namedtuple('Result', """manager_code, report_date, asset_type, asset_style, industry_concentration,  \
industry_preference, industry_stability, stock_holdingtime, bond_concentration, bond_preference,  \
bond_stability, bond_holdingtime""")

df_dict = {
    'df_asset_type': pd.DataFrame(),
    'df_asset_style': pd.DataFrame(),
    'df_ind_allocation': pd.DataFrame(),
    'df_ind_stability': pd.DataFrame(),
    'df_keystock': pd.DataFrame(),
    'df_bond_type': pd.DataFrame(),
    'df_bond_stability': pd.DataFrame(),
    'df_keybond': pd.DataFrame()
}

class ManagerSummarize:
    def __init__(self, manager_code: int, end_date: str):
        self.manager_code = manager_code
        self.end_date = pd.to_datetime(end_date)
        self.stock_ratio, self.bond_ratio = self.get_manager_stock_bond_ratio()

    def prepare(self):
        if df_dict['df_asset_type'].empty:
           df_dict['df_asset_type'] = self.fetch_asset_type()
        if df_dict['df_asset_style'].empty:
            df_dict['df_asset_style'] = self.fetch_asset_style()
        if df_dict['df_ind_allocation'].empty:
            df_dict['df_ind_allocation'] = self.fetch_manager_industryallocation()
        if df_dict['df_ind_stability'].empty:
            df_dict['df_ind_stability'] = self.fetch_ind_stability()
        if df_dict['df_keystock'].empty:
            df_dict['df_keystock'] = self.fetch_keystock()
        if df_dict['df_bond_type'].empty:
            df_dict['df_bond_type'] = self.fetch_bondtype()
        if df_dict['df_bond_stability'].empty:
            df_dict['df_bond_stability'] = self.fetch_bond_stability()
        if df_dict['df_keybond'].empty:
            df_dict['df_keybond'] = self.fetch_keybond()

        self.asset_type = self.get_manager_asset_type()
        # self.asset_style = self.get_manager_asset_style()
        # self.industry_preference, self.industry_concentration = self.get_manager_ind_concentration()
        # self.industry_stability = self.get_manager_stability()
        # self.stock_holdingtime = self.get_stock_holdingtime()
        # self.bond_preference, self.bond_concentration = self.get_bond_concentration()
        # self.bond_stability = self.get_manager_bond_stability()
        # self.bond_holdingtime = self.get_bond_holdingtime()

        # self.asset_type = self.get_manager_asset_type_new()

        if self.asset_type == '债券':
            tmp = fund_bond_style.BondStyle().get_manager_bond_style(self.manager_code)
            if not tmp.empty:
                style = tmp['Style'].iloc[0]
                self.asset_style = style
            else:
                self.asset_style = np.nan
        else:
            self.asset_style = self.get_manager_asset_style()



        if self.asset_type == '股票' or (self.asset_type == '债券' and self.stock_ratio > 0.2):
            self.industry_preference, self.industry_concentration = self.get_manager_ind_concentration()
            self.industry_stability = self.get_manager_stability()
            self.stock_holdingtime = self.get_stock_holdingtime()
        else:
            self.industry_preference = np.nan
            self.industry_concentration = np.nan
            self.industry_stability = np.nan
            self.stock_holdingtime = np.nan

        if self.asset_type == '债券' or (self.asset_type == '股票' and self.bond_ratio > 0.2):
            self.bond_preference, self.bond_concentration = self.get_bond_concentration()
            self.bond_stability = self.get_manager_bond_stability()
            self.bond_holdingtime = self.get_bond_holdingtime()
        else:
            self.bond_preference = np.nan
            self.bond_concentration = np.nan
            self.bond_stability = np.nan
            self.bond_holdingtime = np.nan

    def fetch_asset_type(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query = """
        select manager_code, asset_type, report_date, ratio_nv
        from manager_assetallocation
        where report_date >= '{begin_date}'
        and report_date <= '{end_date}'
        and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        """.format(begin_date=begin_date, end_date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('manager_code')
        return data

    def get_manager_asset_type(self):
        if self.manager_code in df_dict['df_asset_type'].index:
            manager_assets = df_dict['df_asset_type'].loc[self.manager_code]
            if not isinstance(manager_assets, pd.DataFrame):
                manager_assets = manager_assets.to_frame()
                manager_assets = pd.DataFrame(manager_assets.values.T, columns=manager_assets.index)
            date = min(sorted(pd.to_datetime(manager_assets['report_date'].unique().tolist()))[-20:])
            manager_assets = manager_assets[manager_assets['report_date'] >= date]
            if not manager_assets.empty:
                manager_assets['ratio_nv'] = manager_assets['ratio_nv'].astype('float')
                data_mean = manager_assets.groupby('asset_type')['ratio_nv'].mean(). \
                    reset_index().sort_values('ratio_nv', ascending=False)
                if not data_mean.empty:
                    asset_type = data_mean['asset_type'].iloc[0]
                else:
                    asset_type = np.nan
            else:
                asset_type = np.nan
        else:
            asset_type = np.nan
        return asset_type

    # 查询基金经理的股票和债券的占比
    def get_manager_stock_bond_ratio(self):

        stock_ratio = 0
        bond_ratio = 0
        try:
            t_now = datetime.today()
            start = (pd.to_datetime(t_now) - pd.offsets.QuarterEnd(20)).strftime("%Y-%m-%d")
            end = (pd.to_datetime(t_now) - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
            ratio = get_manager_preferred_assettype(self.manager_code, start, end)

            bond_ratio = ratio[ratio['asset_type'] == '债券']
            if not bond_ratio.empty:
                bond_ratio = bond_ratio['ratio_nv'].iloc[0]
            else:
                bond_ratio = 0
            stock_ratio = ratio[ratio['asset_type'] == '股票']
            if not stock_ratio.empty:
                stock_ratio = stock_ratio['ratio_nv'].iloc[0]
            else:
                stock_ratio = 0
            return stock_ratio, bond_ratio

        except:
            return stock_ratio, bond_ratio

    def get_manager_asset_type_new(self):
        fund_st = '其他'
        try:
            if self.stock_ratio >= 0.6:
                fund_st = '股票'
            elif self.bond_ratio >= 0.6:
                fund_st = '债券'
            else:
                fund_st = '其他'
            return fund_st
        except :
            return fund_st

    def fetch_asset_style(self):
        query = """
                    select fd.maincode, fd.style
                from fund_stock_style_label fd join (select maincode, max(report_date) report_date
                from fund_stock_style_label
where port_type =1 group by maincode) ca on fd.maincode = ca.maincode
                and  fd.report_date = ca.report_date
                and fd.port_type =1
                    """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.replace({'均衡-均衡': '均衡'})
        data['style'] = data['style'].apply(lambda x: x.replace('-均衡', '') if '-均衡' in x else x)
        data['style'] = data['style'].apply(lambda x: x.replace('均衡-', '') if '均衡-' in x else x)

        query = """
        select mf.manager_code, fi.MainCode maincode
            from manager_funds mf join fund_information fi on mf.fund_code = fi.SecuCode
            where accession_date < '{date}'
            and (dimission_date >= '{date}' or dimission_date is null)
        """.format(date=self.end_date)
        funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds = funds.merge(data, on='maincode', how='left')
        funds = funds.dropna(subset=['style'])
        funds = funds.set_index('manager_code')
        return funds

    def get_manager_asset_style(self):
        if self.manager_code in df_dict['df_asset_style'].index:
            asset_styles = df_dict['df_asset_style'].loc[self.manager_code, 'style']
            if not isinstance(asset_styles, pd.Series):
                manager_asset_style = asset_styles
            else:
                manager_asset_style = asset_styles.mode()[0]
        else:
            manager_asset_style = np.nan
        return manager_asset_style

    def fetch_manager_industryallocation(self):
        start_date = self.end_date + relativedelta(months=-60)
        query = """
        select manager_code, report_date, industry, ratio_nv
        from manager_industryallocation
        where port_type = 1
        and report_date >= '{start}'
        and report_date <= '{end}'
        and standard = 38
        and date_format(report_date,'%c-%e') in ('6-30', '12-31')
        """.format(start=start_date, end=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-10:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('manager_code')
        return data

    def get_manager_preference(self, df):
        tmp = df.sort_values(ascending=False)
        herfindahl_index = ((tmp / tmp.sum()) ** 2).sum()
        if herfindahl_index >= 0.25:
            concentration = '高度集中'
        elif herfindahl_index >= 0.15:
            concentration = '较为集中'
        else:
            concentration = '分散'
        # concentration = '集中' if ((tmp / tmp.sum()) ** 2).sum() >= 0.25 else '分散'  # 计算行业集中度
        # set cutting point
        if concentration == '分散':
            cutting = 3
        else:
            # set cutting point
            if len(tmp) >= 3:
                cutting = 1 if tmp[0] > tmp[1] * 2 else 2 if tmp[1] > tmp[2] * 2 else 3
            elif len(tmp) == 2:
                cutting = 1 if tmp[0] > tmp[1] * 2 else 2
            elif len(tmp) == 1:
                cutting = 1
        preference = [i for i in tmp[:cutting].index]  # 获取行业分布比例较大的行业
        if len(preference) > 0:
            preference = '、'.join(preference)
        return preference, concentration

    def get_manager_ind_concentration(self):
        if self.manager_code in df_dict['df_ind_allocation'].index:
            manager_inds = df_dict['df_ind_allocation'].loc[self.manager_code]
            if not isinstance(manager_inds, pd.DataFrame):
                manager_inds = manager_inds.to_frame()
                manager_inds = pd.DataFrame(manager_inds.values.T, columns=manager_inds.index)
            #date = min(sorted(pd.to_datetime(manager_inds['report_date'].unique().tolist()))[-6:])
            # date = max(manager_inds['report_date'])
            # manager_inds = manager_inds[manager_inds['report_date'] == date]
            if not manager_inds.empty:
                manager_inds['ratio_nv'] = manager_inds['ratio_nv'].astype('float')
                data_mean = manager_inds.groupby('industry')['ratio_nv'].mean()
                # data_mean = manager_inds.set_index('industry')['ratio_nv']
                preference, concentration = self.get_manager_preference(data_mean)
            else:
                preference, concentration = np.nan, np.nan
        else:
            preference, concentration = np.nan, np.nan
        return preference, concentration

    def fetch_ind_stability(self):
        manager_inds = df_dict['df_ind_allocation'].copy()
        manager_inds = manager_inds.pivot_table(index='report_date', values='ratio_nv', columns=['manager_code', 'industry'])
        manager_inds = manager_inds.tail(6)
        manager_inds = manager_inds.fillna(0)
        manager_inds = manager_inds.reset_index()
        manager_inds = pd.melt(manager_inds, id_vars='report_date', value_name='ratio_nv',
                               var_name=['manager_code', 'industry'])
        manager_inds = manager_inds.sort_values(by=['manager_code', 'report_date'])
        res = manager_inds.groupby(['manager_code', 'industry']) \
            .apply(lambda x: x['ratio_nv'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
            .rename('delta').reset_index()
        res = res.dropna()
        res = res.groupby('manager_code')['delta'].sum().reset_index()
        res = res.sort_values('delta', ascending=False).reset_index(drop=True)
        res['delta_percentile'] = res.index
        res['delta_percentile'] /= res.shape[0]
        res = res.set_index('manager_code')
        return res

    def get_manager_stability(self):
        if self.manager_code in df_dict['df_ind_stability'].index:
            delta = df_dict['df_ind_stability'].loc[self.manager_code, 'delta_percentile']
            if delta > 0.5:
                stability = '稳定'
            else:
                stability = '多变'
        else:
            stability = np.nan
        return stability

    def fetch_keystock(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query = """
                select manager_code, stock_code, report_date, ratio_nv
                from manager_keystock
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('manager_code')
        return data

    def get_stock_holdingtime(self):
        if self.manager_code in df_dict['df_keystock'].index:
            manager_keystocks = df_dict['df_keystock'].loc[self.manager_code]
            if not isinstance(manager_keystocks, pd.DataFrame):
                manager_keystocks = manager_keystocks.to_frame()
                manager_keystocks = pd.DataFrame(manager_keystocks.values.T, columns=manager_keystocks.index)
            date = min(sorted(pd.to_datetime(manager_keystocks['report_date'].unique().tolist()))[-20:])
            manager_keystocks = manager_keystocks[manager_keystocks['report_date'] >= date]
            if not manager_keystocks.empty:
                manager_keystocks['ratio_nv'] = manager_keystocks['ratio_nv'].astype('float')
                tmp = manager_keystocks.pivot_table(columns='report_date', values='ratio_nv', index='stock_code')
                if tmp.shape[1] <= 4:
                    holdingtime = np.nan
                else:
                    tmp = tmp[~tmp.iloc[:, -1].isnull()]  # keep only current key stocks
                    tmp = tmp.sort_values(tmp.columns[-1], ascending=False).iloc[:20, :]  # keep only the top 10
                    tmp = tmp.isnull().astype(int)
                    if (tmp == 0).sum(axis=1).mean() > 4:
                        holdingtime = '长'
                    else:
                        holdingtime = '短'
            else:
                holdingtime = np.nan
        else:
            holdingtime = np.nan
        return holdingtime

    def fetch_bondtype(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query = """
        select manager_code, bond_type, report_date, ratio_nv
        from manager_bondtype
        where report_date >= '{begin_date}'
        and report_date <= '{end_date}'
        and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        """.format(begin_date=begin_date, end_date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('manager_code')
        return data

    def get_bond_concentration(self):
        if self.manager_code in df_dict['df_bond_type'].index:
            manager_bondtypes = df_dict['df_bond_type'].loc[self.manager_code]
            if not isinstance(manager_bondtypes, pd.DataFrame):
                manager_bondtypes = manager_bondtypes.to_frame()
                manager_bondtypes = pd.DataFrame(manager_bondtypes.values.T, columns=manager_bondtypes.index)
            # date = max(manager_bondtypes['report_date'])
            # date = min(sorted(pd.to_datetime(manager_bondtypes['report_date'].unique().tolist()))[-12:])
            # manager_bondtypes = manager_bondtypes[manager_bondtypes['report_date'] == date]
            if not manager_bondtypes.empty:
                manager_bondtypes['ratio_nv'] = manager_bondtypes['ratio_nv'].astype('float')
                # data_mean = manager_bondtypes.set_index('bond_type')['ratio_nv']
                data_mean = manager_bondtypes.groupby('bond_type')['ratio_nv'].mean()
                preference, concentration = self.get_manager_preference(data_mean)
            else:
                preference, concentration = np.nan, np.nan
        else:
            preference, concentration = np.nan, np.nan
        return preference, concentration

    def fetch_bond_stability(self):
        #manager_inds = df_dict['df_bondtype'].copy()
        manager_inds = df_dict['df_bond_type'].pivot_table(index='report_date', values='ratio_nv', columns=['manager_code', 'bond_type'])
        manager_inds = manager_inds.tail(12)
        manager_inds = manager_inds.fillna(0)
        manager_inds = manager_inds.reset_index()
        manager_inds = pd.melt(manager_inds, id_vars='report_date', value_name='ratio_nv',
                               var_name=['manager_code', 'bond_type'])
        manager_inds = manager_inds.sort_values(by=['manager_code', 'report_date'])
        res = manager_inds.groupby(['manager_code', 'bond_type']) \
            .apply(lambda x: x['ratio_nv'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
            .rename('delta').reset_index()
        res = res.dropna()
        res = res.groupby('manager_code')['delta'].sum().reset_index()
        res = res.sort_values('delta', ascending=False).reset_index(drop=True)
        res['delta_percentile'] = res.index
        res['delta_percentile'] /= res.shape[0]
        res = res.set_index('manager_code')
        return res

    def get_manager_bond_stability(self):
        if self.manager_code in df_dict['df_bond_stability'].index:
            delta = df_dict['df_bond_stability'].loc[self.manager_code, 'delta_percentile']
            if delta > 0.5:
                stability = '稳定'
            else:
                stability = '多变'
        else:
            stability = np.nan
        return stability

    def fetch_keybond(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query = """
                select manager_code, bond_code, report_date, ratio_nv
                from manager_keybond
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('manager_code')
        return data

    def get_bond_holdingtime(self):
        if self.manager_code in df_dict['df_keybond'].index:
            manager_keybonds = df_dict['df_keybond'].loc[self.manager_code]
            if not isinstance(manager_keybonds, pd.DataFrame):
                manager_keybonds = manager_keybonds.to_frame()
                manager_keybonds = pd.DataFrame(manager_keybonds.values.T, columns=manager_keybonds.index)
            date = min(sorted(pd.to_datetime(manager_keybonds['report_date'].unique().tolist()))[-20:])
            manager_keybonds = manager_keybonds[manager_keybonds['report_date'] >= date]
            if not manager_keybonds.empty:
                manager_keybonds['ratio_nv'] = manager_keybonds['ratio_nv'].astype('float')
                tmp = manager_keybonds.pivot_table(columns='report_date', values='ratio_nv', index='bond_code')
                if tmp.shape[1] <= 4:
                    holdingtime = np.nan
                else:
                    tmp = tmp[~tmp.iloc[:, -1].isnull()]  # keep only current key bonds
                    tmp = tmp.sort_values(tmp.columns[-1], ascending=False).iloc[:20, :]  # keep only the top 10
                    tmp = tmp.isnull().astype(int)
                    if (tmp == 0).sum(axis=1).mean() > 4:
                        holdingtime = '长'
                    else:
                        holdingtime = '短'
            else:
                holdingtime = np.nan
        else:
            holdingtime = np.nan
        return holdingtime

    def calc(self):
        logger.info(self.manager_code)
        result = Result(manager_code=self.manager_code,
                        report_date=self.end_date,
                        asset_type=self.asset_type,
                        asset_style=self.asset_style,
                        industry_concentration=self.industry_concentration,
                        industry_preference=self.industry_preference,
                        industry_stability=self.industry_stability,
                        stock_holdingtime=self.stock_holdingtime,
                        bond_concentration=self.bond_concentration,
                        bond_preference=self.bond_preference,
                        bond_stability=self.bond_stability,
                        bond_holdingtime=self.bond_holdingtime)
        #logger.info(self.result)
        return result

class ManagerSummarizeJob:
    def __init__(self, end_date: str):
        self.end_date = pd.to_datetime(end_date)
        self.manager_list = None

    def getManagerList(self):
        query = """
        select manager_code
        from manager_funds
        where accession_date < '{date}'
        and (dimission_date >= '{date}' or dimission_date is null)
        """.format(date=self.end_date)
        managers = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        manager_list = managers['manager_code'].unique().tolist()
        return manager_list

    def getSummarizeBymanager(self, manager):
        return ManagerSummarize(manager, end_date=self.end_date)

    def start(self):
        self.manager_list = self.getManagerList()
        logger.info('number of managers: %s' % (len(self.manager_list)))
        self.summary_list = list(map(self.getSummarizeBymanager, self.manager_list))
        summarizes = list()
        for summary in self.summary_list:
            summary.prepare()
        for summary in self.summary_list:
            manager_summary = summary.calc()
            summarizes.append(manager_summary)
        summarizes = pd.DataFrame(summarizes)
        summarizes = summarizes.dropna(subset=['asset_type'])
        global df_dict
        df_dict = {
            'df_asset_type': pd.DataFrame(),
            'df_asset_style': pd.DataFrame(),
            'df_ind_allocation': pd.DataFrame(),
            'df_ind_stability': pd.DataFrame(),
            'df_keystock': pd.DataFrame(),
            'df_bond_type': pd.DataFrame(),
            'df_bond_stability': pd.DataFrame(),
            'df_keybond': pd.DataFrame()
        }
        return summarizes


def calculate_manager_summarizes(request_id, type, init=False):
    if init:
        for i in range(500):
            date = (pd.to_datetime('2018-12-31') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
            logger.info(date)
            if date > pd.to_datetime('today').strftime("%Y-%m-%d"):  # Note: comparing strings
                break
            fs = ManagerSummarizeJob(end_date=date)
            summarizes = fs.start()
            DbHandleUtil.save('manager_summary', summarizes, 'zhijunfund')
    else:
        date = (pd.to_datetime('today') - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
        fs = ManagerSummarizeJob(end_date=date)
        summarizes = fs.start()
        DbHandleUtil.save('manager_summary', summarizes, 'zhijunfund')


def calculate_his_manager_summarizes(request_id, type):
    for i in range(76):
        date = (pd.to_datetime('1999-12-31') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
        logger.info(date)
        if date > pd.to_datetime('today').strftime("%Y-%m-%d"):  # Note: comparing strings
            break
        fs = ManagerSummarizeJob(end_date=date)
        summarizes = fs.start()
        logger.info(summarizes)
        DbHandleUtil.save('manager_summary', summarizes, 'zhijunfund')

if __name__ == '__main__':
    #d = ManagerSummarizeJob(end_date='2023-12-20')
    # s = d.getSummarizeBymanager(manager=101004844)
    # s.prepare()
    # s.calc()
    #calculate_his_manager_summarizes('request_id', 'type')
    calculate_manager_summarizes("request_id", "type", init=False)

