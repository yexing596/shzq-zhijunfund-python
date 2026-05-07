import pandas as pd
from app.utils import *


def bond_portifolio_ratio(fund):
    try:
        query = """
        SELECT DISTINCT M.InnerCode, M.ReportDate, M.RatioInNV ,M.RatioInBondPortfolio
        FROM MF_BondPortifolioStru M 
        where InnerCode = %s 
        """ % fund
        bond_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        bond_data['temp'] = bond_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
        bond_data = bond_data[bond_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        # bond_data = bond_data[bond_data['ReportDate'] >= e_day]
        bond_data.sort_values(['InnerCode', 'ReportDate'], inplace=True)
        return bond_data
    finally:
        pass


def get_bond_kinds(fund, begin, end):
    try:
        query = """select InnerCode fund_code, ReportDate, BondType, MarketValue, RatioInNV 
        from MF_BondPortifolioStru where InnerCode = %s and ReportDate >= '%s' 
        and ReportDate <= '%s'
        """ % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_bond_kinds_by_codes(funds, begin, end):
    try:
        query = """select InnerCode fund_code, ReportDate, BondType, MarketValue, RatioInNV 
        from MF_BondPortifolioStru where InnerCode in %s and ReportDate >= '%s' 
        and ReportDate <= '%s'
        """ % (str(tuple(funds)).replace(',)', ')'), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


# def bond_all_kinds_ratio(bond, e_day):
#     # code_list = tuple(fund_bond['InnerCode'].unique())
#     query = """
#        SELECT DISTINCT M.InnerCode, M.ReportDate, M.RatioInNV ,M.RatioInBondPortfolio, M.BondType
#        FROM MF_BondPortifolioStru M
#        where M.InnerCode = %s and M.ReportDate>='%s'
#        """ % (bond, e_day)
#     bond_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     if len(bond_data) > 0:
#         bond_data['temp'] = bond_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#         bond_data = bond_data[bond_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#         bond_1 = bond_data[~bond_data.BondType.isin(['可转换债券'])]
#         bond_1['BondType'] = '纯债'
#         bond_2 = bond_data[bond_data.BondType.isin(['可转换债券'])]
#         bond_modify = pd.concat([bond_1, bond_2])
#
#         # 叠加债券与总资产占比
#         query = """
#                SELECT DISTINCT M.InnerCode, M.ReportDate, M.AssetType ,M.RatioInTotalAsset
#                FROM MF_AssetAllocation M
#                where M.InnerCode = %s and M.ReportDate>='%s' and M.AssetType='债券'
#                """ % (bond, e_day)
#         bond_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
#         bond_asset['temp'] = bond_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#         bond_asset = bond_asset[bond_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#
#         data = bond_modify.merge(bond_asset, on=['InnerCode', 'ReportDate', 'temp'])
#         data['BondInTotal'] = data['RatioInBondPortfolio'] * data['RatioInTotalAsset']
#         ss = data.groupby(['InnerCode', 'BondType', 'ReportDate'])['BondInTotal'].sum().reset_index()
#         periods = ss.ReportDate.drop_duplicates().tolist()
#         if len(periods) > 2:
#             ss = ss.groupby(['InnerCode', 'BondType'])['BondInTotal'].mean().reset_index()
#             ss.BondType = ss.BondType.map({'可转换债券': 'convertible', '纯债': 'pure'})
#             out = pd.pivot_table(ss, index='InnerCode', columns='BondType', values='BondInTotal').reset_index()
#             return out
#         else:
#             return []
#     else:
#         return []


# def bond_all_kinds_ratio(bond):
#     # 获得季报日期
#     query = """SELECT DISTINCT M.InnerCode, M.EndDate
#        FROM MF_MainFinancialIndexQ M
#        where M.InnerCode = %s
#     """ % bond
#     report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     report_date.sort_values(by='EndDate', inplace=True)
#     report_date_lst = report_date.EndDate.tolist()
#     if len(report_date_lst) <= 1:
#         report_date_lst = []
#     else:
#         report_date_lst = report_date_lst[1:]
#         if len(report_date_lst) >= 12:
#             report_date_lst = report_date_lst[-12:]
#     if len(report_date_lst) > 0:
#         day_list = tuple(report_date_lst)
#         query = """
#        SELECT DISTINCT M.InnerCode, M.ReportDate, M.RatioInNV ,M.RatioInBondPortfolio, M.BondType
#        FROM MF_BondPortifolioStru M
#        where M.InnerCode = %s and M.ReportDate in %s
#        """ % (bond, str(day_list).replace(',)', ')'))
#         bond_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#         if len(bond_data) > 0:
#             bond_data['temp'] = bond_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#             bond_data = bond_data[bond_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#             bond_1 = bond_data[~bond_data.BondType.isin(['可转换债券'])]
#             bond_1['BondType'] = '纯债'
#             bond_2 = bond_data[bond_data.BondType.isin(['可转换债券'])]
#             bond_modify = pd.concat([bond_1, bond_2])
#
#             # 叠加债券与总资产占比
#             query = """
#                    SELECT DISTINCT M.InnerCode, M.ReportDate, M.AssetType ,M.RatioInTotalAsset
#                    FROM MF_AssetAllocation M
#                    where M.InnerCode = %s and M.ReportDate in %s and M.AssetType='债券'
#                    """ % (bond, str(day_list).replace(',)', ')'))
#             bond_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
#             bond_asset['temp'] = bond_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#             bond_asset = bond_asset[bond_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#
#             data = bond_modify.merge(bond_asset, on=['InnerCode', 'ReportDate', 'temp'])
#             data['BondInTotal'] = data['RatioInBondPortfolio'] * data['RatioInTotalAsset']
#             ss = data.groupby(['InnerCode', 'BondType', 'ReportDate'])['BondInTotal'].sum().reset_index()
#             ss = ss.groupby(['InnerCode', 'BondType'])['BondInTotal'].mean().reset_index()
#             ss.BondType = ss.BondType.map({'可转换债券': 'convertible', '纯债': 'pure'})
#             out = pd.pivot_table(ss, index='InnerCode', columns='BondType', values='BondInTotal').reset_index()
#
#             # 资产支持证券比例合计
#             query = """
#                         SELECT DISTINCT M.InnerCode, M.ReportDate, M.AssetType ,M.RatioInTotalAsset
#                         FROM MF_AssetAllocation M
#                         where M.InnerCode = %s and M.ReportDate in %s and M.AssetTypeCode in (10040,1009017,1000202)
#                     """ % (bond, str(day_list).replace(',)', ')'))
#             zc_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
#             zc_asset['temp'] = zc_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#             zc_asset = zc_asset[zc_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#             zc_asset_mean = zc_asset.groupby('ReportDate')['RatioInTotalAsset'].sum().mean()
#             out['pure'] = out['pure'] + zc_asset_mean
#             return out
#         else:
#             return []
#     else:
#         return []

def bond_all_kinds_ratio(bond):
    # 获得季报日期
    query = """SELECT DISTINCT M.InnerCode, M.EndDate
       FROM MF_MainFinancialIndexQ M
       where M.InnerCode = %s
    """ % bond
    report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    report_date.sort_values(by='EndDate', inplace=True)
    report_date_lst = report_date.EndDate.tolist()
    if len(report_date_lst) <= 1:
        report_date_lst = []
    else:
        report_date_lst = report_date_lst[1:]
        if len(report_date_lst) >= 12:
            report_date_lst = report_date_lst[-12:]
    if len(report_date_lst) > 0:
        day_list = tuple(report_date_lst)
        query = """
       SELECT DISTINCT M.InnerCode, M.ReportDate, M.RatioInNV ,M.RatioInBondPortfolio, M.BondType
       FROM MF_BondPortifolioStru M
       where M.InnerCode = %s and M.ReportDate in %s
       """ % (bond, str(day_list).replace(',)', ')'))
        bond_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if len(bond_data) > 0:
            bond_data['temp'] = bond_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            bond_data = bond_data[bond_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
            bond_1 = bond_data[~bond_data.BondType.isin(['可转换债券'])]
            bond_1['BondType'] = '纯债'
            bond_2 = bond_data[bond_data.BondType.isin(['可转换债券'])]
            bond_modify = pd.concat([bond_1, bond_2])

            # 叠加债券与总资产占比
            query = """
                   SELECT DISTINCT M.InnerCode, M.ReportDate, M.AssetType ,M.RatioInTotalAsset
                   FROM MF_AssetAllocation M
                   where M.InnerCode = %s and M.ReportDate in %s and M.AssetType='资产净值'
                   """ % (bond, str(day_list).replace(',)', ')'))
            bond_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
            bond_asset['temp'] = bond_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            bond_asset = bond_asset[bond_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]

            data = bond_modify.merge(bond_asset, on=['InnerCode', 'ReportDate', 'temp'])
            if data.empty:
                return []
            data['BondInTotal'] = data['RatioInNV'] * data['RatioInTotalAsset']
            ss = data.groupby(['InnerCode', 'BondType', 'ReportDate'])['BondInTotal'].sum().reset_index()
            ss = ss.groupby(['InnerCode', 'BondType'])['BondInTotal'].mean().reset_index()
            ss.BondType = ss.BondType.map({'可转换债券': 'convertible', '纯债': 'pure'})
            out = pd.pivot_table(ss, index='InnerCode', columns='BondType', values='BondInTotal').reset_index()

            # 资产支持证券比例合计
            query = """
                        SELECT DISTINCT M.InnerCode, M.ReportDate, M.AssetType ,M.RatioInTotalAsset
                        FROM MF_AssetAllocation M
                        where M.InnerCode = %s and M.ReportDate in %s and M.AssetTypeCode in (10040,1009017,1000202)
                    """ % (bond, str(day_list).replace(',)', ')'))
            zc_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
            zc_asset['temp'] = zc_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            zc_asset = zc_asset[zc_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
            zc_asset_mean = zc_asset.groupby('ReportDate')['RatioInTotalAsset'].sum().mean()
            if not out.empty and 'pure' in out.columns:
                out['pure'] = out['pure'] + zc_asset_mean

            return out
        else:
            return []
    else:
        return []

def industry_analysis_use(port_data, rating_type):
    try:
        if len(port_data) == 1:
            fund_list = "(" + str(port_data['fund_code'].loc[0]) + ")"
            date_list = "('" + str(port_data['ReportDate'].loc[0]) + "')"
        else:
            fund_list = str(tuple(port_data['fund_code']))
            date_list = str(tuple(port_data['ReportDate'].apply(lambda x: str(x))))
        query = """select InnerCode fund_code, ReportDate, BondType, 
        RatioInNV temp_ratio
        from MF_BondPortifolioStru where InnerCode in %s and ReportDate in %s
        """ % (fund_list, date_list)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def industry_analysis_use2(fund_code, begin, end, rating_type):
    try:

        query = """select InnerCode, ReportDate, BondType, 
        RatioInNV from MF_BondPortifolioStru 
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
        """ % (str(fund_code), begin, end)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        data['temp'] = data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        data = data[data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del data['temp']
        return data
    finally:
        pass


def get_bondstype_by_fund(innercodes):
    try:
        query = """
        select InfoPublDate info_date, ReportDate report_date, BondType bond_type, MarketValue market_value,
        RatioInNV ratio_nv, RatioInBondPortfolio ratio_bond
        from MF_BondPortifolioStru
        where InnerCode in %s
        and BondType != '政策性金融债券'
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondstype_by_fof(innercodes):
    try:
        query = """
        select DISTINCT c.SecuCode secucode,d.InfoPublDate info_date,tt.ReportDate report_date,tt.BondType bond_type,
        tt.MarketValue market_value,tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.ReportDate,t.BondType,sum(t.MarketValue) MarketValue from
        ((select InnerCode,ReportDate,BondType,MarketValue from jydb.MF_BondPortifolioStru where InnerCode in %s
        and BondType != '政策性金融债券' order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate,b.BondType,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondPortifolioStru b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate
        where a.InnerCode in %s and BondType != '政策性金融债券' order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.InnerCode,t.ReportDate,t.BondType
        order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode
        left join jydb.MF_BondPortifolioStru d
        on d.InnerCode = tt.InnerCode and d.ReportDate = tt.ReportDate 
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondstype_by_date(innercodes, dates):
    try:
        query = """
        select InfoPublDate info_date, ReportDate report_date, BondType bond_type, MarketValue market_value,
        RatioInNV ratio_nv, RatioInBondPortfolio ratio_bond
        from MF_BondPortifolioStru
        where InnerCode in %s and ReportDate in %s
         and BondType != '政策性金融债券'
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_bondstype_by_fof_and_dates(innercodes, dates):
    try:
        query = """
        select DISTINCT c.SecuCode secucode,d.InfoPublDate info_date,tt.ReportDate report_date,tt.BondType bond_type,
        tt.MarketValue market_value,tt.MarketValue/b.CombNVII ratio_nv from
        (select t.InnerCode,t.ReportDate,t.BondType,sum(t.MarketValue) MarketValue from
        ((select InnerCode,ReportDate,BondType,MarketValue from jydb.MF_BondPortifolioStru where InnerCode in %s
        and BondType != '政策性金融债券' and ReportDate in %s order by ReportDate,MarketValue desc)
        union all
        (select a.InnerCode,b.ReportDate,b.BondType,(a.MarketValue * b.RatioInNV) MarketValue from jydb.MF_FundPortifolioDetail a
        join jydb.MF_BondPortifolioStru b
        on a.FundInnerCode = b.InnerCode and a.ReportDate = b.ReportDate and b.ReportDate in %s
        where a.InnerCode in %s and b.BondType != '政策性金融债券' order by b.ReportDate,(a.MarketValue * b.RatioInNV) desc)) t
        group by t.InnerCode,t.ReportDate,t.BondType
        order by t.InnerCode,t.ReportDate,sum(t.MarketValue) desc)tt
        left join jydb.MF_ScaleAnalysis b
        on b.InnerCode = tt.InnerCode and b.EndDate = tt.ReportDate
        left join jydb.SecuMain c
        on c.InnerCode = tt.InnerCode
        left join jydb.MF_BondPortifolioStru d
        on d.InnerCode = tt.InnerCode and d.ReportDate = tt.ReportDate 
        """ % (str(tuple(innercodes)).replace(',)', ')'), str(tuple(dates)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'), str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_updated_dates(innercodes, date):
    try:
        query = """
        select distinct ReportDate report_date
        from MF_BondPortifolioStru
        where InnerCode in %s
        and XGRQ > '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass