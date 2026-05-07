import pandas as pd
import numpy as np
import warnings
from collections import namedtuple
from dateutil.relativedelta import relativedelta

from app.model.fund_remark_2 import get_fund_bond_style_by_date
from app.repository.fund_assetallocation import get_stock_and_bond_ratio_by_date
from app.repository.fund_hist_type import get_fund_type_by_date
from app.utils import *
from app.common.log import logger
from datetime import datetime
warnings.filterwarnings('ignore')


Result = namedtuple('Result', """maincode, report_date, asset_type, asset_style, industry_concentration,  \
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

class FundSummarize:
    def __init__(self, maincode: str, main_secucode: str, end_date: str):
        self.maincode = maincode
        self.main_secucode = main_secucode
        self.end_date = pd.to_datetime(end_date)
        self.stock_ratio, self.bond_ratio = self.get_fund_stock_bond_ratio()
    def prepare(self):
        if df_dict['df_asset_type'].empty:
           df_dict['df_asset_type'] = self.fetch_asset_type()
        if df_dict['df_asset_style'].empty:
            df_dict['df_asset_style'] = self.fetch_asset_style()
        if df_dict['df_ind_allocation'].empty:
            df_dict['df_ind_allocation'] = self.fetch_fund_industryallocation()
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

        self.asset_type = self.get_fund_asset_type()
        # self.asset_style = self.get_fund_asset_style()
        # self.industry_preference, self.industry_concentration = self.get_fund_ind_concentration()
        # self.industry_stability = self.get_fund_stability()
        # self.stock_holdingtime = self.get_stock_holdingtime()
        # self.bond_preference, self.bond_concentration = self.get_bond_concentration()
        # self.bond_stability = self.get_fund_bond_stability()
        # self.bond_holdingtime = self.get_bond_holdingtime()

        # self.asset_type = self.get_fund_asset_type_new()

        if self.asset_type == '债券':
            tmp2 = get_fund_bond_style_by_date(self.maincode, datetime.today())
            style = np.nan
            if not tmp2.empty:
                style = tmp2['style'].iloc[0]
                if '均衡-均衡' == style:
                    style = '均衡型'
                elif '-均衡' in style:
                    style = style.replace('-均衡', '型')
                elif '均衡-' in style:
                    style = style.replace('均衡-', '') + '型'
            self.asset_style = style
        else:
            self.asset_style = self.get_fund_asset_style()

        if self.asset_type == '股票' or (self.asset_type == '债券' and self.stock_ratio > 0.2):
            self.industry_preference, self.industry_concentration = self.get_fund_ind_concentration()
            self.industry_stability = self.get_fund_stability()
            self.stock_holdingtime = self.get_stock_holdingtime()
        else:
            self.industry_preference = np.nan
            self.industry_concentration = np.nan
            self.industry_stability = np.nan
            self.stock_holdingtime = np.nan

        if self.asset_type == '债券' or (self.asset_type == '股票' and self.bond_ratio > 0.2):
            self.bond_preference, self.bond_concentration = self.get_bond_concentration()
            self.bond_stability = self.get_fund_bond_stability()
            self.bond_holdingtime = self.get_bond_holdingtime()
        else:
            self.bond_preference = np.nan
            self.bond_concentration = np.nan
            self.bond_stability = np.nan
            self.bond_holdingtime = np.nan

    def fetch_asset_type(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query1 = """
        select secucode, asset_type, report_date, ratio_nv
        from fund_assetallocation
        where report_date >= '{begin_date}'
        and report_date <= '{end_date}'
        and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        """.format(begin_date=begin_date, end_date=self.end_date)
        fund_allocation = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        query2 = """
        select secucode, asset_type, report_date, ratio_nv
        from qdii_assetallocation
        where report_date >= '{begin_date}'
        and report_date <= '{end_date}'
        and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        """.format(begin_date=begin_date, end_date=self.end_date)
        qdii_allocation = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
        data = fund_allocation.append(qdii_allocation)
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('secucode')
        return data

    def get_fund_asset_type(self):
        if self.main_secucode in df_dict['df_asset_type'].index:
            fund_assets = df_dict['df_asset_type'].loc[self.main_secucode]
            if not isinstance(fund_assets, pd.DataFrame):
                fund_assets = fund_assets.to_frame()
                fund_assets = pd.DataFrame(fund_assets.values.T, columns=fund_assets.index)
            date = min(sorted(pd.to_datetime(fund_assets['report_date'].unique().tolist()))[-20:])
            fund_assets = fund_assets[fund_assets['report_date'] >= date]
            if not fund_assets.empty:
                fund_assets['ratio_nv'] = fund_assets['ratio_nv'].astype('float')
                data_mean = fund_assets.groupby('asset_type')['ratio_nv'].mean(). \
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

    #查询基金股票和债券的占比
    def get_fund_stock_bond_ratio(self):
        t_now = datetime.today()
        t_start = (pd.to_datetime(t_now) - pd.offsets.QuarterEnd(20)).strftime("%Y-%m-%d")
        ratio = get_stock_and_bond_ratio_by_date(self.maincode, t_start)

        try:
            stock_ratio1 = ratio[ratio["asset_type_code"] == 10020]["avg_ratio"].iloc[0]
        except:
            stock_ratio1 = 0
        try:
            stock_ratio2 = ratio[ratio["asset_type_code"] == 10]["avg_ratio"].iloc[0]
        except:
            stock_ratio2 = 0
        stock_ratio = stock_ratio1 + stock_ratio2

        try:
            bond_ratio1 = ratio[ratio["asset_type_code"] == 10010]["avg_ratio"].iloc[0]
        except:
            bond_ratio1 = 0
        try:
            bond_ratio2 = ratio[ratio["asset_type_code"] == 30]["avg_ratio"].iloc[0]
        except:
            bond_ratio2 = 0
        bond_ratio = bond_ratio1 + bond_ratio2

        return stock_ratio, bond_ratio


    def get_fund_asset_type_new(self):
        # 基金投资侧重和风格
        fund_st = '其他'
        t_now = datetime.today()
        try:
            fund_type = get_fund_type_by_date(self.maincode, t_now)
            first_type = fund_type['first_class_type'].iloc[0]

            if first_type in ['股票基金', '债券基金']:
                if first_type == '股票基金':
                    fund_st = '股票'
                elif first_type == '债券基金':
                    fund_st = '债券'
            else:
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
        data = data.set_index('maincode')
        return data

    def get_fund_asset_style(self):
        if self.maincode in df_dict['df_asset_style'].index:
            fund_asset_style = df_dict['df_asset_style'].loc[self.maincode, 'style']
        else:
            fund_asset_style = np.nan
        return fund_asset_style

    def fetch_fund_industryallocation(self):
        start_date = self.end_date + relativedelta(months=-60)
        query = """
        select secucode, report_date, industry, ratio_nv
        from fund_industryallocation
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
        data = data.set_index('secucode')
        return data

    def get_fund_preference(self, df):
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

    def get_fund_ind_concentration(self):
        if self.main_secucode in df_dict['df_ind_allocation'].index:
            fund_inds = df_dict['df_ind_allocation'].loc[self.main_secucode]
            if not isinstance(fund_inds, pd.DataFrame):
                fund_inds = fund_inds.to_frame()
                fund_inds = pd.DataFrame(fund_inds.values.T, columns=fund_inds.index)
            # date = max(fund_inds['report_date'])
            # fund_inds = fund_inds[fund_inds['report_date'] == date]
            if not fund_inds.empty:
                fund_inds['ratio_nv'] = fund_inds['ratio_nv'].astype('float')
                data_mean = fund_inds.groupby('industry')['ratio_nv'].mean()
                # data_mean = data_mean.set_index('industry')['ratio_nv']
                preference, concentration = self.get_fund_preference(data_mean)
            else:
                preference, concentration = np.nan, np.nan
        else:
            preference, concentration = np.nan, np.nan
        return preference, concentration

    def fetch_ind_stability(self):
        fund_inds = df_dict['df_ind_allocation'].copy()
        fund_inds = fund_inds.pivot_table(index='report_date', values='ratio_nv', columns=['secucode', 'industry'])
        fund_inds = fund_inds.tail(6)
        fund_inds = fund_inds.fillna(0)
        fund_inds = fund_inds.reset_index()
        fund_inds = pd.melt(fund_inds, id_vars='report_date', value_name='ratio_nv',
                            var_name=['secucode', 'industry'])
        fund_inds = fund_inds.sort_values(by=['secucode', 'report_date'])
        res = fund_inds.groupby(['secucode', 'industry']) \
            .apply(lambda x: x['ratio_nv'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
            .rename('delta').reset_index()
        res = res.dropna()
        res = res.groupby('secucode')['delta'].sum().reset_index()
        res = res.sort_values('delta', ascending=False).reset_index(drop=True)
        res['delta_percentile'] = res.index
        res['delta_percentile'] /= res.shape[0]
        res = res.set_index('secucode')
        return res

    def get_fund_stability(self):
        if self.main_secucode in df_dict['df_ind_stability'].index:
            delta = df_dict['df_ind_stability'].loc[self.main_secucode, 'delta_percentile']
            if delta > 0.5:
                stability = '稳定'
            else:
                stability = '多变'
        else:
            stability = np.nan
        return stability

    def fetch_keystock(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query1 = """
                select secucode, stock_code, report_date, ratio_nv
                from fund_keystock
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        fund_keystock = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        query2 = """
                select secucode, stock_code, report_date, ratio_nv
                from qdii_keystock
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        qdii_keystock = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
        data = fund_keystock.append(qdii_keystock)
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('secucode')
        return data

    def get_stock_holdingtime(self):
        if self.main_secucode in df_dict['df_keystock'].index:
            fund_keystocks = df_dict['df_keystock'].loc[self.main_secucode]
            if not isinstance(fund_keystocks, pd.DataFrame):
                fund_keystocks = fund_keystocks.to_frame()
                fund_keystocks = pd.DataFrame(fund_keystocks.values.T, columns=fund_keystocks.index)
            date = min(sorted(pd.to_datetime(fund_keystocks['report_date'].unique().tolist()))[-20:])
            fund_keystocks = fund_keystocks[fund_keystocks['report_date'] >= date]
            if not fund_keystocks.empty:
                fund_keystocks['ratio_nv'] = fund_keystocks['ratio_nv'].astype('float')
                tmp = fund_keystocks.pivot_table(columns='report_date', values='ratio_nv', index='stock_code')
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
        select secucode, bond_type, report_date, ratio_nv
        from fund_bondtype
        where report_date >= '{begin_date}'
        and report_date <= '{end_date}'
        and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
        """.format(begin_date=begin_date, end_date=self.end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('secucode')
        return data

    def get_bond_concentration(self):
        if self.main_secucode in df_dict['df_bond_type'].index:
            fund_bondtypes = df_dict['df_bond_type'].loc[self.main_secucode]
            if not isinstance(fund_bondtypes, pd.DataFrame):
                fund_bondtypes = fund_bondtypes.to_frame()
                fund_bondtypes = pd.DataFrame(fund_bondtypes.values.T, columns=fund_bondtypes.index)
            #date = min(sorted(pd.to_datetime(fund_bondtypes['report_date'].unique().tolist()))[-12:])
            # date = max(fund_bondtypes['report_date'])
            # fund_bondtypes = fund_bondtypes[fund_bondtypes['report_date'] == date]
            if not fund_bondtypes.empty:
                fund_bondtypes['ratio_nv'] = fund_bondtypes['ratio_nv'].astype('float')
                data_mean = fund_bondtypes.groupby('bond_type')['ratio_nv'].mean()
                # data_mean = data_mean.set_index('bond_type')['ratio_nv']
                preference, concentration = self.get_fund_preference(data_mean)
            else:
                preference, concentration = np.nan, np.nan
        else:
            preference, concentration = np.nan, np.nan
        return preference, concentration

    def fetch_bond_stability(self):
        #fund_inds = df_dict['df_bondtype'].copy()
        fund_inds = df_dict['df_bond_type'].pivot_table(index='report_date', values='ratio_nv', columns=['secucode', 'bond_type'])
        fund_inds = fund_inds.tail(12)
        fund_inds = fund_inds.fillna(0)
        fund_inds = fund_inds.reset_index()
        fund_inds = pd.melt(fund_inds, id_vars='report_date', value_name='ratio_nv',
                            var_name=['secucode', 'bond_type'])
        fund_inds = fund_inds.sort_values(by=['secucode', 'report_date'])
        res = fund_inds.groupby(['secucode', 'bond_type']) \
            .apply(lambda x: x['ratio_nv'].diff().abs().sum() / (x.shape[0] - 1) if (x.shape[0] - 1) != 0 else np.nan) \
            .rename('delta').reset_index()
        res = res.dropna()
        res = res.groupby('secucode')['delta'].sum().reset_index()
        res = res.sort_values('delta', ascending=False).reset_index(drop=True)
        res['delta_percentile'] = res.index
        res['delta_percentile'] /= res.shape[0]
        res = res.set_index('secucode')
        return res

    def get_fund_bond_stability(self):
        if self.main_secucode in df_dict['df_bond_stability'].index:
            delta = df_dict['df_bond_stability'].loc[self.main_secucode, 'delta_percentile']
            if delta > 0.5:
                stability = '稳定'
            else:
                stability = '多变'
        else:
            stability = np.nan
        return stability

    def fetch_keybond(self):
        begin_date = self.end_date + relativedelta(months=-60)
        query1 = """
                select secucode, bond_code, report_date, ratio_nv
                from fund_keybond
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        fund_keybond = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
        query2 = """
                select secucode, bond_code, report_date, ratio_nv
                from qdii_keybond
                where report_date >= '{begin_date}'
                and report_date <= '{end_date}'
                and date_format(report_date,'%c-%e') in ('3-31','6-30','9-30','12-31')
                """.format(begin_date=begin_date, end_date=self.end_date)
        qdii_keybond = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
        data = fund_keybond.append(qdii_keybond)
        data['ratio_nv'] = data['ratio_nv'].astype('float')
        last20_quarters = sorted(pd.to_datetime(data['report_date'].unique().tolist()))[-20:]
        data = data[data['report_date'].isin(last20_quarters)]
        data = data.set_index('secucode')
        return data

    def get_bond_holdingtime(self):
        if self.main_secucode in df_dict['df_keybond'].index:
            fund_keybonds = df_dict['df_keybond'].loc[self.main_secucode]
            if not isinstance(fund_keybonds, pd.DataFrame):
                fund_keybonds = fund_keybonds.to_frame()
                fund_keybonds = pd.DataFrame(fund_keybonds.values.T, columns=fund_keybonds.index)
            date = min(sorted(pd.to_datetime(fund_keybonds['report_date'].unique().tolist()))[-20:])
            fund_keybonds = fund_keybonds[fund_keybonds['report_date'] >= date]
            if not fund_keybonds.empty:
                fund_keybonds['ratio_nv'] = fund_keybonds['ratio_nv'].astype('float')
                tmp = fund_keybonds.pivot_table(columns='report_date', values='ratio_nv', index='bond_code')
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
        #logger.info(self.maincode)
        result = Result(maincode=self.maincode,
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

class FundSummarizeJob:
    def __init__(self, end_date: str):
        self.end_date = end_date
        logger.info(self.end_date)
        self.fund_list = None

    def getFundList(self):
        query = """
        select distinct MainCode maincode,SecuCode main_secucode
        from fund_information
        where SecuCode = main_secucode
        and StartDate < '{date}'
        and (expire_date > '{date}' or expire_date is null)
        """.format(date=self.end_date)
        funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        #funds = funds.iloc[0:50]
        fund_list = funds['maincode'].tolist()
        fund_main_secucode_list = funds['main_secucode'].tolist()
        return fund_list, fund_main_secucode_list

    def getSummarizeByFund(self, fund, fund_main_secucode):
        return FundSummarize(fund, fund_main_secucode, end_date=self.end_date)

    def start(self):
        self.fund_list = self.getFundList()
        logger.info('number of funds: %s' % (len(self.fund_list)))
        self.summary_list = list(map(self.getSummarizeByFund, self.fund_list[0], self.fund_list[1]))
        summarizes = list()
        for summary in self.summary_list:
            summary.prepare()
        for summary in self.summary_list:
            fund_summary = summary.calc()
            summarizes.append(fund_summary)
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


def calculate_fund_summarizes(request_id, type, init=False):
    if init:
        for i in range(500):
            date = (pd.to_datetime('2018-12-31') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
            if date > pd.to_datetime('today').strftime("%Y-%m-%d"):  # Note: comparing strings
                break
            logger.info(date)
            fs = FundSummarizeJob(end_date=date)
            summarizes = fs.start()
            DbHandleUtil.save('fund_summary', summarizes, 'zhijunfund')

    else:
        date = (pd.to_datetime('today') - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d")
        #date = (pd.to_datetime('2020-03-31') + pd.offsets.QuarterEnd(0)).strftime("%Y-%m-%d")
        fs = FundSummarizeJob(end_date=date)
        summarizes = fs.start()
        # logger.info(summarizes[summarizes['maincode'] == '519996'])
        # logger.info(summarizes[summarizes['maincode'] == '519996']['asset_style'])
        DbHandleUtil.save('fund_summary', summarizes, 'zhijunfund')



def calculate_his_fund_summarizes(request_id, type):
    for i in range(34):
        date = (pd.to_datetime('2010-06-30') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
        if date > pd.to_datetime('today').strftime("%Y-%m-%d"):  # Note: comparing strings
            break
        logger.info(date)
        fs = FundSummarizeJob(end_date=date)
        summarizes = fs.start()
        DbHandleUtil.save('fund_summary', summarizes, 'zhijunfund')


def getFundList(end_date):
    query = """
        select distinct MainCode maincode,SecuCode main_secucode
        from fund_information
        where SecuCode = main_secucode
        and StartDate < '{date}'
        and (expire_date > '{date}' or expire_date is null)
        """.format(date=end_date)
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # funds = funds.iloc[0:50]
    fund_list = funds['maincode'].tolist()
    fund_main_secucode_list = funds['main_secucode'].tolist()
    return fund_list, fund_main_secucode_list
if __name__ == '__main__':
    d = calculate_fund_summarizes('request_id', 'typse', init=False)
    # print(getFundList('2022-06-30'))
    # calculate_his_fund_summarizes('request_id', 'typse')
    # s.prepare()
    # for i in range(34):
    #     date = (pd.to_datetime('2010-06-30') + pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d")
    #     logger.info(date)



