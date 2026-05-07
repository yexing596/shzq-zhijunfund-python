# -*- coding: utf-8 -*-
"""
Created on Fri Mar  5 16:02:01 2021
For fund fixed income style box
@author: shau
"""
from __future__ import division
import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import cpu_count
from app.repository.fund_type import get_first_type_lfp
from app.repository.fund_size import get_last_funds_size
from app.repository.fund_style_squared_up_bond import get_fund_latest_bond_style

class BondStyle:
    def __init__(self, **kwargs):
        """
        Get the list of previous 14 quarter ends
        (from end_date specified (YYYY-mm-dd) or today as default).
        Note: 14 quarters to allow for redundancy;
        only past 3 years's records are retained.
        """

        # the immediately previous quarter end
        if 'end_date' in kwargs:
            end_date = pd.to_datetime(kwargs['end_date']).normalize() - pd.offsets.QuarterEnd(1)
        else:
            end_date = pd.to_datetime('today').normalize() - pd.offsets.QuarterEnd(1)
        # beginning of the previous 14 quarters
        start_date = end_date - pd.offsets.QuarterEnd(13)
        self.end_date = end_date
        self.quarter_list = pd.date_range(start=start_date, end=end_date, freq='Q')

        pass

    def _read_fund_list(self, **kwargs):
        """
        Select funds currently managed by given managers in given types.

        Manager_list and type_list shall both be lists of int.
        If *_list is not passed, all valid records will be selected.

        This version of manager index is based on fund types from
        zhijunfund.fund_types instead of FundTypeCode in JYDB.MF_FundArchives.
        """
        # type_list: 1-股票型，2-混合型，3-债券型，4-货币市场基金，5-QDII，
        #            6-指数型，7-ETF联接，8-短期理财债券基金，9-FOF，10-分级基金，
        #            11-保本型

        if 'manager_list' in kwargs:
            sub1 = 'and fm.PersonalCode in ' + \
                   str(tuple(kwargs['manager_list'])).replace(',)', ')')
        else:
            sub1 = ''

        if 'type_list' in kwargs:
            sub2 = 'and ft.first_class_code in ' + \
                   str(tuple(kwargs['type_list'])).replace(',)', ')')
        else:
            sub2 = ''

        query = '''
                select distinct fm.InnerCode, fm.PersonalCode, fm.Name,
                fm.AccessionDate as BeginDate,fm.DimissionDate as EndDate,
                ft.first_class_code, ft.secucode
                from MF_FundManagerNew fm
                inner join MF_FundArchives MF on fm.InnerCode = MF.InnerCode
                inner join zhijunfund.fund_type_orig ft on MF.InnerCode=ft.InnerCode
                where fm.PostName = 1
                and fm.Incumbent = 1
                %s
                %s
                ''' % (sub1, sub2)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data

    def _read_bond_rating(self, fund_list):
        """
        Select all historical records on RatioInNV of different bond types
        of all funds in fund_list.
        Freq: semi-anually
        """
        #
        # Note! Despite what is said in JYDB data dict, TCRType is confined to
        # [1, 2, 47, 48, 49, 50].
        # Only TCRType=1 is considered, because in all other cases, bonds rarely
        # receive a rating below AAA or A-1.
        funds = get_first_type_lfp()
        first_class_type = funds[funds['InnerCode'].isin(fund_list)]['first_class_type'].iloc[0]
        # fund_list_no_fof = funds_no_fof[funds_no_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()
        # funds_fof = funds[funds['first_class_type'] == 'FOF']
        # fund_list_fof = funds_fof[funds_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()
        if first_class_type != 'FOF':
            query = '''
                    select distinct InnerCode, EndDate, TCRType, 
                                    BondCreditRating, MarketValue
                    from MF_BondCreditGrading
                    where InnerCode in %s
                    and TCRType = 1
                    order by EndDate asc
                    ''' % (str(tuple(fund_list)).replace(',)', ')'))
        else:
            query = '''
                    select distinct t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating,sum(t.MarketValue) MarketValue from
                    ((select InnerCode,EndDate,TCRType,BondCreditRating,MarketValue from jydb.MF_BondCreditGrading 
                    where InnerCode in %s order by EndDate,MarketValue desc)
                    union all
                    (select a.InnerCode,b.EndDate,b.TCRType,b.BondCreditRating,(a.MarketValue * (b.MarketValue/b.NV)) MarketValue 
                    from jydb.MF_FundPortifolioDetail a
                    join jydb.MF_BondCreditGrading b
                    on a.FundInnerCode = b.InnerCode and a.ReportDate = b.EndDate
                    where a.InnerCode in %s order by b.EndDate,(a.MarketValue * (b.MarketValue/b.NV)) desc)) t
                    group by t.InnerCode,t.EndDate,t.TCRType,t.BondCreditRating
                    order by t.InnerCode,t.EndDate,sum(t.MarketValue) desc
                    ''' % (str(tuple(fund_list)).replace(',)', ')'), str(tuple(fund_list)).replace(',)', ')'))

        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data

    def _read_bond_info(self, fund_list):
        """
        Select all historical records on bond (top5) InnerCodes
        of all funds in fund_list.
        Freq: quarterly
        """
        funds = get_first_type_lfp()
        first_class_type = funds[funds['InnerCode'].isin(fund_list)]['first_class_type'].iloc[0]
        # fund_list_no_fof = funds_no_fof[funds_no_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()
        # funds_fof = funds[funds['first_class_type'] == 'FOF']
        # fund_list_fof = funds_fof[funds_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()

        if first_class_type != 'FOF':
            query = '''
            select distinct InnerCode, ReportDate, BondCode, RatioInNV
            from MF_BondPortifolioDetail
            where InnerCode in %s
            order by ReportDate asc
            ''' % (str(tuple(fund_list)).replace(',)', ')'))
        else:
            query = '''
            select DISTINCT tt.InnerCode,tt.ReportDate,tt.BondCode,tt.MarketValue/b.CombNVII RatioInNV from
            (select t.InnerCode,t.ReportDate,t.BondCode,sum(t.MarketValue) MarketValue from
            ((select InnerCode,ReportDate,BondCode,MarketValue from jydb.MF_BondPortifolioDetail 
                    where InnerCode in %s order by ReportDate,MarketValue desc)
            union all
            (select a.InnerCode,b.ReportDate,b.BondCode,(a.MarketValue * b.RatioInNV) MarketValue 
            from jydb.MF_FundPortifolioDetail a
            join jydb.MF_BondPortifolioDetail b
            on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
            where a.InnerCode in %s order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
            group by t.InnerCode,t.ReportDate,t.BondCode
            order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
            left join jydb.MF_ScaleAnalysis b
            on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
            ''' % (str(tuple(fund_list)).replace(',)', ')'), str(tuple(fund_list)).replace(',)', ')'))

        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data

    def _read_bond_maturity(self, bond_list):
        """
        Select bond info of all bonds in bond_list.
        """
        # BondNature:
        # 1-企业债券，2-金融债券，3-金融次级债，4-国债现货，5-央行票据，
        # 6-短期融资券，7-MBS(房贷支持)，8-ABS(其他支持)，9-混合资本债券，
        # 10-可转换债券，11-国库现金管理，12-资产证券化，13-公司债券，
        # 14-中期票据，15-转债分离公司债，16-地方政府债券，17-中小企业集合票据，
        # 18-集合债券，19-超短期融资券，20-非公开定向债务融资工具，
        # 21-次级定期债务，22-中小企业区域集优票据，23-政府支持债券，
        # 24-中小企业私募债券，25-资产支持票据，26-小微企业扶持债券，
        # 27-二级资本债券，28-中小企业可交换私募债，29-可交换公司债券，
        # 30-同业存单，31-区域集优中期票据，32-项目收益票据，33-项目收益债券，
        # 34-证券公司短期公司债券，35-保险公司资本补充债券，36-非公开发行公司债，
        # 37-信用风险缓释凭证，38-信用联结票据，39-其他一级资本工具，
        # 40-标准化票据，99-其他

        query = '''
                select distinct InnerCode, EndDate, IssueDate, Maturity, 
                                BondNature, OptionType
                from Bond_BasicInfoN
                where InnerCode in %s
                order by InnerCode asc
                ''' % (str(tuple(bond_list)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data

    def _read_bond_ratio(self, fund_list):
        """
        Select all historical records on RatioInNV of different bond types
        of all funds in fund_list.
        Freq: quarterly
        """
        def safe_ratio(group):
            total = group.sum()
            if total == 0:
                return 0
            else:
                return group / total

        funds = get_first_type_lfp()
        first_class_type = funds[funds['InnerCode'].isin(fund_list)]['first_class_type'].iloc[0]
        # fund_list_no_fof = funds_no_fof[funds_no_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()
        # funds_fof = funds[funds['first_class_type'] == 'FOF']
        # fund_list_fof = funds_fof[funds_fof['InnerCode'].isin(fund_list)]['InnerCode'].tolist()
        if first_class_type != 'FOF':
            query = '''
                    select distinct InnerCode, ReportDate, 
                                    BondType, RatioInNV, RatioInBondPortfolio
                    from MF_BondPortifolioStru
                    where InnerCode in %s
                    and ReportDate = '%s' and BondType != '政策性金融债券'
                    ''' % (str(tuple(fund_list)).replace(',)', ')'), self.end_date)
            data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        else:
            query = """
                    select DISTINCT tt.InnerCode,tt.ReportDate,tt.BondType,tt.MarketValue,tt.MarketValue/b.CombNVII RatioInNV from
                    (select t.InnerCode,t.ReportDate,t.BondType,sum(t.MarketValue) MarketValue from
                    ((select InnerCode,ReportDate,BondType,MarketValue from jydb.MF_BondPortifolioStru where InnerCode in %s
                    and BondType != '政策性金融债券' and ReportDate = '%s' order by ReportDate,MarketValue desc)
                    union all
                    (select a.InnerCode,b.ReportDate,b.BondType,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
                    join jydb.MF_BondPortifolioStru b
                    on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate = '%s'
                    where a.InnerCode in %s and b.BondType != '政策性金融债券' order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
                    group by t.InnerCode,t.ReportDate,t.BondType
                    order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
                    left join jydb.MF_ScaleAnalysis b
                    on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
                    """ % (str(tuple(fund_list)).replace(',)', ')'), self.end_date,
                           self.end_date, str(tuple(fund_list)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('jydb'))
            data['RatioInBondPortfolio'] = data.groupby(['InnerCode', 'ReportDate'])['MarketValue'].transform(
                safe_ratio)
            data = data.drop(columns=['MarketValue'])

        data['BondNature'] = data['BondType'].map(
            {'国债': 4, '金融债券': 2, '可转换债券': 10,
             '企业债券': 1, '央行票据': 5, '其他债券': 99,
             '短期融资券': 6, '中期票据': 14, '同业存单': 30,
             '中小企业私募债': 24, '地方政府债券': 16, '公司债': 13})

        return data

    def _read_bond_rating_top5(self, bond_list):
        # Note: CRTypeCode=2 to get only long-term ratings.
        # Short-term ratings other than A-1 are extremely rare (less than 1% since 2019).
        query = '''
                select distinct bc.InnerCode, bcg.CRDate, 
                                bcg.CRCode, bcg.CRDesc
                from Bond_BDCreditGrading bcg
                inner join Bond_Code bc
                on bcg.MainCode=bc.MainCode
                where bc.InnerCode in %s
                and bcg.CRTypeCode=2
                order by InnerCode asc
                ''' % (str(tuple(bond_list)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return data

    def _read_fund_maincode(self):
        # This is for mirroring results within the same MainCode.
        query = """
                select distinct InnerCode, SecuCode, MainCode, ChiNameAbbr
                from fund_information
                where MainCode in
                      (
                          select distinct MainCode
                          from zhijunfund.fund_information
                          group by MainCode
                          having count(*) > 1
                      )
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data

    def get_fund_style(self, fund_list):
        """
        Params
        fund_list - list of fund InnerCodes

        Return
        weighted average

        Note: there could be multiple cases where no record is returned:
        e.g. a), the fund in question contains no bond at all,
        or b), the InnerCode refers to one of several share classes,
        or c), the fund is a newly launched one, whose info is not yet available.

        """
        fund_data = self._read_bond_info(fund_list)
        bond_list = fund_data.BondCode.unique().tolist()
        if len(bond_list) == 0:
            return
        bond_data = self._read_bond_maturity(bond_list)

        bond_maturity = fund_data.rename(columns={'InnerCode': 'FundCode'}) \
            .merge(bond_data, left_on='BondCode', right_on='InnerCode')
        bond_maturity = bond_maturity.drop(columns=['InnerCode'])
        if bond_maturity.empty:
            return
        # Remaining maturity is calculated w.r.t ReportDate.
        bond_maturity['RemainMaturity'] = (bond_maturity['EndDate']
                                           - bond_maturity['ReportDate']).dt.days / 365
        # for init_run(), in which case future dates should be removed
        bond_maturity = bond_maturity[bond_maturity['ReportDate'] <= self.quarter_list.max()]

        type_ratio = self._read_bond_ratio(fund_list)
        # type_ratio = type_ratio[type_ratio['ReportDate'].isin(self.quarter_list)]
        if type_ratio.empty:
            return
        # type_ratio = type_ratio[type_ratio['ReportDate'] \
        #                         >= (type_ratio['ReportDate'].max()
        #                             - pd.offsets.QuarterEnd(15))].copy()

        # get bond ratio in NV
        type_ratio['BondRatio'] = type_ratio['RatioInNV'] / type_ratio['RatioInBondPortfolio']
        type_ratio = type_ratio.dropna()
        if type_ratio.empty:
            return
        # select BondRatio with highest RatioInNV (for less round-off error)
        tmp = type_ratio.groupby(['InnerCode', 'ReportDate']) \
            .apply(lambda x: x.loc[x['RatioInNV'].idxmax()]['BondRatio']) \
            .rename('BRatio').reset_index(drop=False)
        type_ratio = type_ratio.merge(tmp, on=['InnerCode', 'ReportDate'], how='inner')
        type_ratio = type_ratio.drop(columns=['BondRatio'])
        # capped at 1 for problematic ratios in JYDB.
        type_ratio.loc[type_ratio.BRatio > 1, 'BRatio'] = 1

        # There is a problem with pandas 1.0 with transform('nunique') for datetimes;
        # as an ad hoc solution, a detour with 'merge' is used.
        type_ratio = type_ratio.merge(
            type_ratio.groupby('InnerCode')['ReportDate'].nunique().rename('count'),
            on='InnerCode', how='left')
        type_ratio['RatioInBondPortfolio'] /= type_ratio['count']

        type_ratio_avg = type_ratio.groupby(['InnerCode', 'BondNature']) \
            .apply(lambda x: x['RatioInBondPortfolio'].sum()) \
            .rename('weight').reset_index()

        bond_rating_top5 = self._read_bond_rating_top5(bond_list)
        # Note: the frequency of long-term rating updates is assumed
        # to be shorter than 2 years.
        bond_rating_top5 = bond_rating_top5[bond_rating_top5.CRDate >
                                            (self.quarter_list.min() - pd.offsets.QuarterEnd(8))]
        if bond_rating_top5.empty:
            return
        bond_rating_top5 = bond_rating_top5.drop_duplicates(subset=['InnerCode', 'CRDate'])
        # resampled to quarter ends with ffill
        bond_rating_top5 = bond_rating_top5.set_index('CRDate').groupby('InnerCode') \
            .resample('Q').ffill().drop(columns=['InnerCode']).reset_index()
        # ffill till today
        bond_rating_top5 = bond_rating_top5.set_index('CRDate').groupby('InnerCode') \
            .apply(lambda x: x.reindex(
            pd.date_range(x.index.min(), pd.to_datetime('today'), freq='Q', closed='left')) \
                   .ffill()).drop(columns=['InnerCode']) \
            .rename_axis(index=['InnerCode', 'CRDate']).reset_index()

        bond_maturity = bond_maturity.merge(bond_rating_top5, left_on=['BondCode', 'ReportDate'],
                                            right_on=['InnerCode', 'CRDate'], how='left') \
            .drop(columns=['InnerCode', 'CRDate', 'CRDesc'])

        # for reference: 999- AAA, 895- BBB, 740- D
        bond_maturity['CRCode'] = bond_maturity['CRCode'].fillna(0) \
            .apply(lambda x: 3 if x >= 999 else 2 if x >= 895 else 1 if x >= 740 else 0)

        # Embedded bonds are not given special treatment,
        # since effective duration cannot be calculated.
        # Note: the effective duration from ChinaBond is not useful either
        # due to their inappropriate pricing model.
        bond_maturity = bond_maturity[bond_maturity.ReportDate.isin(self.quarter_list)]

        bond_maturity = bond_maturity[bond_maturity['ReportDate'] \
                                      >= (bond_maturity['ReportDate'].max()
                                          - pd.offsets.QuarterEnd(11))].copy()

        b_ratio = type_ratio[['InnerCode', 'ReportDate', 'BRatio']].drop_duplicates()
        b_ratio = b_ratio.rename(columns={'InnerCode': 'FundCode'})
        bond_maturity = bond_maturity.merge(b_ratio, on=['FundCode', 'ReportDate'], how='inner')
        # RatioInBP: BP for Bond (sub-)Portfolio
        bond_maturity['RatioInBP'] = bond_maturity['RatioInNV'] / bond_maturity['BRatio']

        # separate funds according to methods used for style analysis
        fund_list_top5 = bond_maturity.groupby(['FundCode', 'ReportDate'])['RatioInBP'] \
            .sum().groupby('FundCode').mean()
        fund_list_top5 = fund_list_top5[fund_list_top5 > 0.5].index.tolist()

        fund_list_default = [x for x in fund_list if x not in fund_list_top5]

        if len(fund_list_top5) != 0:
            res_top5 = bond_maturity[bond_maturity.FundCode.isin(fund_list_top5)]
            res_top5 = res_top5[['FundCode', 'ReportDate',
                                 'BondNature', 'RemainMaturity',
                                 'RatioInBP', 'CRCode']]

            # Preprocess to scale up top-5 weights to add up to 1.
            res_top5['total'] = res_top5.groupby(['FundCode', 'ReportDate'])['RatioInBP'] \
                .transform('sum')
            res_top5['RatioInBP'] = res_top5['RatioInBP'] / res_top5['total']
            res_top5 = res_top5.drop(columns=['total'])
            res_top5 = res_top5.dropna()

            res_top5.loc[(res_top5['BondNature'] == 1) & (res_top5['CRCode'] == 0), 'CRCode'] = 2
            res_top5.loc[(res_top5['BondNature'] == 2) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 4) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 5) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 6) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 10) & (res_top5['CRCode'] == 0), 'CRCode'] = 2
            res_top5.loc[(res_top5['BondNature'] == 13) & (res_top5['CRCode'] == 0), 'CRCode'] = 2
            res_top5.loc[(res_top5['BondNature'] == 14) & (res_top5['CRCode'] == 0), 'CRCode'] = 2
            res_top5.loc[(res_top5['BondNature'] == 16) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 19) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 23) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 24) & (res_top5['CRCode'] == 0), 'CRCode'] = 1
            res_top5.loc[(res_top5['BondNature'] == 30) & (res_top5['CRCode'] == 0), 'CRCode'] = 3
            res_top5.loc[(res_top5['BondNature'] == 99) & (res_top5['CRCode'] == 0), 'CRCode'] = 2
            res_top5['CRCode'] = res_top5['CRCode'].fillna(2)
            # for some other BondNature not covered above
            res_top5.loc[res_top5['CRCode'] == 0, 'CRCode'] = 3

            # get average weight during (at most) past 12 quarters.
            tmp_w = res_top5.groupby('FundCode').apply(lambda x: x.groupby('BondNature') \
                                                       .apply(lambda y: y[['RatioInBP']].sum()) /
                                                                 x['ReportDate'].unique().shape[0]) \
                .reset_index()
            tmp_mat_rat = res_top5.groupby('FundCode').apply(lambda x: x.groupby('BondNature') \
                                                             .apply(
                lambda y: (y[['CRCode', 'RemainMaturity']]).sum() / y.shape[0])) \
                .reset_index()

            res_top5 = pd.merge(tmp_w, tmp_mat_rat, on=['FundCode', 'BondNature'], how='inner')

            res_top5['RemainMaturity'] = res_top5['RemainMaturity'] \
                .apply(lambda x: 3 if x >= 7 else 2 if x >= 3 else 1)

            res_top5 = res_top5.rename(columns={'RatioInBP': 'weight',
                                                'CRCode': 'credit',
                                                'RemainMaturity': 'duration'})

            res_top5['duration'] = res_top5['duration'].apply(round)
            res_top5['credit'] = res_top5['credit'].apply(round)

            res_top5 = res_top5.groupby(['credit', 'duration']) \
                .aggregate({'FundCode': 'first', 'weight': 'sum'}).reset_index()

            return res_top5

        elif len(fund_list_default) != 0:
            bond_rating = self._read_bond_rating(fund_list_default)  # for res_default

            res_default = type_ratio_avg[type_ratio_avg.InnerCode.isin(fund_list_default)]

            bond_rating = bond_rating[(bond_rating.EndDate.isin(self.quarter_list))
                                      & (bond_rating.InnerCode.isin(fund_list_default))]
            if not bond_rating.empty:
                bond_rating = bond_rating[bond_rating['EndDate'] \
                                          >= (bond_rating['EndDate'].max() - pd.offsets.QuarterEnd(11))].copy()

                # Raw data from JYDB is messy w.r.t the column of 'BondCreditRating';
                # filtering is necessary to ensure consistency, albeit at the cost of discarding
                # some potentially useful data.
                # Check if each InnerCode at each EndDate contains 'BondCreditRating' with '合计'
                # AND at least one element in ['AAA', 'AAA以下']; if not, discard.
                f = lambda x: set(['AAA', '合计']).issubset(x) or set(['AAA以下', '合计']).issubset(x)
                bond_rating = bond_rating.set_index(['InnerCode', 'EndDate']) \
                    .loc[bond_rating.groupby(['InnerCode', 'EndDate']).BondCreditRating \
                    .apply(list).map(f)] \
                    .reset_index(drop=False)

            if not bond_rating.empty:
                bond_rating = bond_rating.set_index(['InnerCode', 'EndDate'])
                bond_rating['total'] = bond_rating.groupby(['InnerCode', 'EndDate']) \
                    .apply(lambda x: (x[x['BondCreditRating'].isin(['合计', '未评级'])]
                                      ['MarketValue'].sum()))
                bond_rating = bond_rating.reset_index(drop=False)

                bond_rating = bond_rating[bond_rating['MarketValue'] != 0]

                bond_rating = bond_rating[bond_rating.BondCreditRating.isin(['AAA', 'AAA以下'])].copy()

            if not bond_rating.empty:
                bond_rating['weight'] = bond_rating['MarketValue'] / bond_rating['total']
                bond_rating = bond_rating.groupby(['InnerCode', 'EndDate']) \
                    .apply(lambda x: x.loc[x['MarketValue'].idxmax()]).reset_index(drop=True)

                bond_rating = bond_rating[bond_rating['weight'] >= 0.3]

                bond_rating = bond_rating.groupby(['InnerCode', 'BondCreditRating'])['weight'] \
                    .agg(['sum', 'count']).reset_index()

                # Note: condition (y['sum']==x['sum'].max()) is to ensure only one entry
                # is selected, if it happens to be the case that the counts of both 'AAA' and 'AAA以下'
                # are 3.
                bond_rating = bond_rating.groupby(['InnerCode']) \
                    .apply(lambda x: x.groupby('BondCreditRating') \
                           .apply(lambda y: y[(y['count'] >= 3) & (y['sum'] == x['sum'].max())])) \
                    .reset_index(drop=True)
            if not bond_rating.empty:
                res_default = res_default.merge(bond_rating, on='InnerCode', how='left')

                res_default = res_default[['InnerCode', 'BondNature', 'weight', 'BondCreditRating']] \
                    .rename(columns={'InnerCode': 'FundCode', 'BondCreditRating': 'credit'})

                res_default['credit'] = res_default['credit'].map({'AAA': 3, 'AAA以下': 2})
            else:
                res_default = res_default.rename(columns={'InnerCode': 'FundCode'})

            res_default.loc[res_default['BondNature'] == 2, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 4, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 5, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 6, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 10, 'credit'] = 2
            res_default.loc[res_default['BondNature'] == 16, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 24, 'credit'] = 1
            res_default.loc[res_default['BondNature'] == 30, 'credit'] = 3
            res_default.loc[res_default['BondNature'] == 99, 'credit'] = 2
            res_default['credit'] = res_default['credit'].fillna(3)

            res_default.loc[res_default['BondNature'] == 1, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 2, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 4, 'duration'] = 3
            res_default.loc[res_default['BondNature'] == 5, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 6, 'duration'] = 1
            res_default.loc[res_default['BondNature'] == 10, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 14, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 16, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 24, 'duration'] = 2
            res_default.loc[res_default['BondNature'] == 30, 'duration'] = 1
            res_default.loc[res_default['BondNature'] == 99, 'duration'] = 2
            res_default['duration'] = res_default['duration'].fillna(2)

            res_default = res_default.groupby(['credit', 'duration']) \
                .aggregate({'FundCode': 'first', 'weight': 'sum'}).reset_index()

            return res_default

        else:
            raise Exception('Method selection failed...')

        pass

    def get_manager_style(self, manager_code):
        """
        This is for getting all results of all funds
        under a specific manager.
        Currently used in fund_manager_preference_remark.
        Note: manager_code is of int type (PersonalCode)
        """

        fund_list = self._read_fund_list(manager_list=[manager_code])
        # get_fund_style() takes list of InnerCodes
        fund_list = list([x] for x in fund_list)

        with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
            temp = list(executor.map(self.get_fund_style, fund_list))

        result = pd.concat([df for df in temp])

        result = result.groupby('FundCode') \
            .apply(lambda x: x[x['weight'] == x['weight'].max()]).reset_index(drop=True)

        return result

    def get_manager_bond_style(self, manager_code):
        fund_list = self._read_fund_list(manager_list=[manager_code])
        # innercodes = fund_list['InnerCode'].tolist()
        if len(fund_list) == 0:
            return pd.DataFrame()
        secucodes = fund_list['secucode'].unique().tolist()
        funds_size = get_last_funds_size(secucodes)
        funds_style = get_fund_latest_bond_style(secucodes)
        if funds_size.empty or funds_style.empty:
            return pd.DataFrame()
        funds_style = funds_style[funds_style['Ratio']!=0]
        funds_style = funds_style.sort_values(by=['secucode', 'Ratio'], ascending=[True, False])
        funds_style = funds_style.groupby('secucode').first()
        funds_style = funds_style.merge(funds_size, on='secucode', how='left')
        manager_styles = funds_style.groupby('Style')['size'].sum().reset_index(). \
            sort_values(by='size', ascending=False)
        # funds_style = list()
        # for i in np.arange(len(secucodes)):
        #     # innercode = innercodes[i]
        #     secucode = secucodes[i]
        #     logger.info(secucode)
        #     fund_bond_style = get_fund_latest_bond_style(secucode)
        #     fund_bond_style = fund_bond_style[fund_bond_style['Ratio']!=0]
        #     if fund_bond_style.empty:
        #         continue
        #     fund_bond_style = fund_bond_style.sort_values(by='Ratio', ascending=False).iloc[[0]]
        #     fund_bond_style = fund_bond_style[['secucode', 'Style']]
        #
        #     funds_style.append(fund_bond_style)
        # if len(funds_style) > 0:
        #     funds_style = pd.concat(funds_style, ignore_index=True, sort=False)
        #     funds_style = funds_style.merge(funds_size, on='secucode', how='left')
        #     manager_styles = funds_style.groupby('Style')['size'].sum().reset_index().\
        #         sort_values(by='size', ascending=False)
        # else:
        #     manager_styles = pd.DataFrame()
        return manager_styles

    def weekly_run(self):
        """
        It is recommended to run on every weekend to keep things updated.
        To use it as an init_run, the class should be called with end_date specified.
        """
        base_label = get_first_type_lfp()
        # base_label = base_label[base_label['SecuCode']=='011696']
        base_label = base_label[base_label.first_class_type.isin(['股票基金', '混合基金', '债券基金', '封闭式基金',
                                                                  'FOF'])]
        base_label = base_label.drop_duplicates(subset=['InnerCode'])
        base_label = base_label.query("ListedState in (1, 9)")
        fund_list = base_label['InnerCode'].tolist()

        # get_fund_style() takes list of InnerCodes
        fund_list = list([x] for x in fund_list)

        with ThreadPoolExecutor(max_workers=min(cpu_count() + 4, 10)) as executor:
            temp = list(executor.map(self.get_fund_style, fund_list))

        if all(i is None for i in temp):
            return
        result = pd.concat([df for df in temp])

        # for compatibility with stock_style_box
        modul = pd.DataFrame(np.array([[3, 3, '长久期-高信用'], [2, 3, '长久期-中信用'],
                                       [1, 3, '长久期-低信用'], [3, 2, '中久期-高信用'],
                                       [2, 2, '中久期-中信用'], [1, 2, '中久期-低信用'],
                                       [3, 1, '短久期-高信用'], [2, 1, '短久期-中信用'],
                                       [1, 1, '短久期-低信用']]),
                             columns=['credit', 'duration', 'Style'])
        modul['credit'] = modul['credit'].astype('int')
        modul['duration'] = modul['duration'].astype('int')
        modul['Style'] = modul['Style'].astype('str')

        def _compatibility_layer(x, modul):
            x = x.merge(modul, on=['credit', 'duration'], how='right') \
                .reset_index(drop=True)
            x['FundCode'] = x['FundCode'].ffill()
            x['FundCode'] = x['FundCode'].bfill()

            return x

        result = result.groupby('FundCode').apply(lambda x: _compatibility_layer(x, modul))
        result = result.reset_index(drop=True)
        result['weight'] = result['weight'].fillna(0)
        result = result.rename(columns={'weight': 'Ratio'})
        result['EndDate'] = self.quarter_list.max().strftime('%Y-%m-%d')
        result = result.merge(base_label, left_on='FundCode', right_on='InnerCode', how='left')
        result = result.drop(columns=['credit', 'duration', 'FundCode',
                                      'first_class_type', 'second_class_type', 'fund_type', 'ListedState'])
        result = result.dropna()

        # The following is to set other InnerCodes (if any) under the same MainCode
        # with the same result.
        tmp = self._read_fund_maincode()
        for mc in tmp['MainCode'].unique():
            temp = tmp[tmp['MainCode'] == mc]
            if temp.loc[temp['SecuCode'] == mc, 'InnerCode'].empty:
                continue
            else:
                ic = temp.loc[temp['SecuCode'] == mc, 'InnerCode'].iloc[0]
            if ic in result['InnerCode'].unique().tolist():
                temp = temp[temp['InnerCode'] != ic]
                for index, row in temp.iterrows():
                    mirrored = result[result['InnerCode'] == ic].copy()
                    mirrored['InnerCode'] = row['InnerCode']
                    mirrored['SecuCode'] = row['SecuCode']
                    result = result.append(mirrored)

        result = result[['InnerCode', 'SecuCode', 'MainCode', 'EndDate', 'Style', 'Ratio']]
        DbHandleUtil.save('fund_style_squared_up_bond', result)

        pass


def init_run():
    for i in range(0, 18):
        #end_date = pd.to_datetime('today').normalize() - pd.offsets.QuarterEnd(i)
        end_date = pd.to_datetime('2025-06-30') - pd.offsets.QuarterEnd(i)
        logger.info(end_date)
        shau = BondStyle(end_date=end_date.strftime('%Y-%m-%d'))
        shau.weekly_run()
    pass







if __name__ == '__main__':
    # miccheck = BondStyle().weekly_run()
    # df = BondStyle().get_manager_bond_style(101002064)
    df = init_run()
    pass
