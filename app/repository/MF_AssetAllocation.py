import pandas as pd
import numpy as np
from app.utils import *
import datetime
from dateutil.relativedelta import relativedelta

def get_type_codes_for_allocation():
    return ['10020', '10010', '10040', '10025', '1000305', '1009017', '1000202']

def get_mutual_fund_allocation_data(code_list):

    type_code_list = get_type_codes_for_allocation()
    typecode_list_str = '(\'' + '\',\''.join(type_code_list) + '\')'
    code_list_str = '(\'' + '\',\''.join(code_list) + '\')'
    query = f"""
    SELECT A.InnerCode, SecuCode, ReportDate, AssetType, AssetTypeCode, RatioInTotalAsset
    FROM JYDB.MF_AssetAllocation A
    JOIN JYDB.SecuMain B
    ON A.InnerCode = B.InnerCode
    WHERE AssetTypeCode in {typecode_list_str}
    AND (A.InnerCode, ReportDate) in(
    SELECT InnerCode, MAX(ReportDate)
    FROM JYDB.MF_AssetAllocation
    WHERE InnerCode in {code_list_str}
    GROUP BY InnerCode)
    """

    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data["InnerCode"] = data["InnerCode"].astype(str)
    data["AssetTypeCode"] = data["AssetTypeCode"].astype(str)
    return data

def get_asset_data(start):
    """
    query = '''
            SELECT mf.InnerCode, s.SecuCode, mf.ReportDate, mf.AssetTypeCode, mf.RatioInNV
            FROM MF_AssetAllocation mf inner join SecuMain s on s.InnerCode = mf.InnerCode
            where s.ListedState = 1 and mf.ReportDate >= '%s' and mf.AssetTypeCode in (10020,10010)
            ''' % start
    asset_data = pd.read_sql(query, jy_conn)
    """
    chunk_size = 5000
    i = 1
    dfs = []
    while True:
        query = '''
                SELECT t.InnerCode,t1.SecuCode,t.ReportDate, t.AssetTypeCode,t.RatioInTotalAsset as RatioInNV
                FROM MF_AssetAllocation t
                join(
                SELECT mf.InnerCode,s.SecuCode,mf.ReportDate, mf.AssetTypeCode
                FROM MF_AssetAllocation mf inner join SecuMain s on s.InnerCode = mf.InnerCode
                where s.ListedState = 1 and mf.ReportDate >= '%s' and mf.AssetTypeCode in (10020,10010)
                limit %d,%d) t1 on (t.innercode=t1.InnerCode and t.ReportDate=t1.ReportDate 
                and t.AssetTypeCode=t1.AssetTypeCode)
                ''' % ('2015-01-01', (i - 1) * chunk_size, chunk_size)
        i += 1
        dfs.append(pd.read_sql(query, DbUtil.get_conn('jydb')))
        if len(dfs[-1]) < chunk_size:
            break
    asset_data = pd.concat(dfs)
    return asset_data


def mix_all_kinds_ratio(fund):
    # 获得季报日期
    query = """SELECT DISTINCT M.InnerCode, M.EndDate
           FROM MF_MainFinancialIndexQ M
           where M.InnerCode = %s
        """ % fund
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
            SELECT InnerCode, ReportDate, RatioInNV,AssetTypeCode 
            FROM MF_AssetAllocation
            WHERE InnerCode = %s and ReportDate in %s
            AND AssetTypeCode in (10020,10010)
            """ % (fund, str(day_list).replace(',)', ')'))  # 10010zhai
        asset_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        asset_data.AssetTypeCode = asset_data.AssetTypeCode.astype('str')
        AssetTypeCode_lst = asset_data.AssetTypeCode.drop_duplicates().tolist()
        if len(AssetTypeCode_lst) == 2:
            asset_data_table = pd.pivot_table(asset_data, index=['InnerCode', 'ReportDate'], values='RatioInNV',
                                              columns='AssetTypeCode').reset_index()
            asset_data_table.dropna(subset=['10010', '10020'], how='all', inplace=True)
            asset_data_table.fillna(0, inplace=True)
            asset_data_table['temp'] = asset_data_table['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
            asset_data_table = asset_data_table[asset_data_table['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
            asset_data_table = asset_data_table.groupby('InnerCode')['10020'].mean().reset_index()
            return asset_data_table
        elif len(AssetTypeCode_lst) == 1:
            if AssetTypeCode_lst[0] == '10020':
                asset_data_table = pd.pivot_table(asset_data, index=['InnerCode', 'ReportDate'], values='RatioInNV',
                                                  columns='AssetTypeCode').reset_index()
                # asset_data_table.dropna(subset=['10010'], how='all', inplace=True)
                asset_data_table.fillna(0, inplace=True)
                asset_data_table['temp'] = asset_data_table['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
                asset_data_table = asset_data_table[asset_data_table['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
                asset_data_table = asset_data_table.groupby('InnerCode')['10020'].mean().reset_index()
                return asset_data_table
            if AssetTypeCode_lst[0] == '10010':
                asset_data_table = pd.pivot_table(asset_data, index=['InnerCode', 'ReportDate'], values='RatioInNV',
                                                  columns='AssetTypeCode').reset_index()
                # asset_data_table.dropna(subset=['10020'], how='all', inplace=True)
                asset_data_table.fillna(0, inplace=True)
                asset_data_table['temp'] = asset_data_table['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
                asset_data_table = asset_data_table[asset_data_table['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
                asset_data_table['10020'] = 0
                asset_data_table = asset_data_table.groupby('InnerCode')['10020'].mean().reset_index()
                return asset_data_table
        else:
            return []
    else:
        return []


# def mix_dis(fund_mix, max_limit, min_limit, e_day):
#     """
#     混合型基金分类
#     """
#
#     code_list = tuple(fund_mix['InnerCode'].unique())
#     query = """
#     SELECT InnerCode, ReportDate, RatioInNV
#     FROM MF_AssetAllocation
#         WHERE InnerCode in %s
#         AND AssetTypeCode = 10020
#     """ % str(code_list)  # 10010zhai
#     asset_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     asset_data['temp'] = asset_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#     asset_data = asset_data[asset_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#
#     def my_use(data):
#         if len(data) < 3:
#             return
#         else:
#             data['RatioInNV_m'] = data['RatioInNV'].mean()
#             return data
#
#     asset_data = asset_data[asset_data['ReportDate'] >= e_day]
#
#     asset_data.sort_values(['InnerCode', 'ReportDate'], inplace=True)
#     asset_data.reset_index(drop=True, inplace=True)
#     asset_data = asset_data.groupby('InnerCode').apply(my_use)
#     asset_data = asset_data[['InnerCode', 'RatioInNV_m']]
#     asset_data = asset_data.drop_duplicates()
#     asset_data.reset_index(drop=True, inplace=True)
#     asset_data['type2'] = asset_data.RatioInNV_m.apply(lambda s: 1 if s > max_limit else 3 if s < min_limit else 2)
#     asset_data = asset_data[['InnerCode', 'type2']]
#     return asset_data


# def bond_dis(fund_bond, e_day):
#     """
#     债券型基金分类
#     """
#
#     code_list = tuple(fund_bond['InnerCode'].unique())
#     query = """
#         select M.InnerCode, M.ReportDate, M.BondCode, M.RatioInNV, B.BondNature
#         from MF_BondPortifolioDetail M INNER join Bond_Code B
#         where M.BondCode = B.InnerCode and M.InnerCode in %s
#     """ % str(code_list)
#     asset_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
#     asset_data['temp'] = asset_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
#     asset_data = asset_data[asset_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
#     asset_data = asset_data[asset_data['ReportDate'] >= e_day]
#
#     asset_data_zz = asset_data[asset_data['BondNature'] == 10]
#     asset_data_zz = asset_data_zz.groupby(['InnerCode', 'ReportDate'])['RatioInNV'].sum().reset_index()
#     asset_data_zz = asset_data_zz.groupby('InnerCode')['RatioInNV'].mean().reset_index()
#     asset_data_zz = asset_data_zz.query("RatioInNV>0.8")
#     if len(asset_data_zz) > 0:
#         asset_data_zz['type2'] = 4
#         asset_data_zz = asset_data_zz[['InnerCode', 'type2']]
#
#     asset_data_cz = asset_data[~asset_data['BondNature'].isin([10, 28, 29])]
#     asset_data_cz = asset_data_cz.groupby(['InnerCode', 'ReportDate'])['RatioInNV'].sum().reset_index()
#     asset_data_cz = asset_data_cz.groupby('InnerCode')['RatioInNV'].mean().reset_index()
#     asset_data_cz = asset_data_cz.query("RatioInNV>0.80")
#     if len(asset_data_cz) > 0:
#         asset_data_cz['type2'] = 5
#         asset_data_cz = asset_data_cz[['InnerCode', 'type2']]
#     asset_data_sx = pd.concat([asset_data_zz, asset_data_cz])
#     result = fund_bond.merge(asset_data_sx, on='InnerCode', how='left')
#     result['type2'] = result['type2'].fillna(6)
#     return result[['InnerCode', 'type2']]


def get_nv(fund):
    day = datetime.datetime.today() - relativedelta(months=6)
    code_list = tuple(fund['InnerCode'].unique())
    query = """
        select M.InnerCode, M.EndDate, M.NV
        from  MF_NetValue M 
        where  M.InnerCode in %s and M.EndDate > '%s'
    """ % (str(code_list), str(day)[:10])
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    ret = list()
    for idx, group in data.groupby('InnerCode'):
        # print(idx)
        tmp = group.sort_values(by='EndDate').copy()
        tmp.dropna(inplace=True)
        ret.append(tmp.tail(1))
    ss = pd.concat(ret)
    ss = ss[['InnerCode', 'NV']]
    return ss


def get_bond_stock(fund_list):
    try:
        query = """
        SELECT InnerCode, ReportDate, RatioInNV ,AssetTypeCode
        FROM MF_AssetAllocation where InnerCode IN %s 
        AND AssetTypeCode in (10010, 10020) order by ReportDate
        """ % str(tuple(fund_list))
        bond_and_stock = pd.read_sql(query, DbUtil.get_conn('jydb'))
        bond = bond_and_stock[bond_and_stock['AssetTypeCode'] == 10010]
        stock = bond_and_stock[bond_and_stock['AssetTypeCode'] == 10020]
        bond = bond.groupby('InnerCode').apply(lambda x: x.tail(1)).reset_index(drop=True)
        stock = stock.groupby('InnerCode').apply(lambda x: x.tail(1)).reset_index(drop=True)
        bond = bond[['InnerCode', 'RatioInNV']].rename(columns={'RatioInNV': 'bond_ratio'})
        stock = stock[['InnerCode', 'RatioInNV']].rename(columns={'RatioInNV': 'stock_ratio'})
        return bond, stock
    finally:
        pass


def get_holder_ratio(fund_list):
    try:
        query = """
        SELECT InnerCode, EndDate, InstitutionHoldRatio/100 InstitutionHoldRatio, 
        IndividualHoldRatio/100 IndividualHoldRatio
        FROM MF_HolderInfo where InnerCode IN %s order by EndDate
        """ % str(tuple(fund_list))
        holder_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        holder_data = holder_data.groupby('InnerCode').apply(lambda x: x.tail(1)).reset_index(drop=True)
        del holder_data['EndDate']
        return holder_data
    finally:
        pass


def get_size_data(fund, begin, end):
    try:
        query = """select ReportDate, MarketValue from MF_AssetAllocation 
        where InnerCode = %s and ReportDate >= '%s' and ReportDate <= '%s'
        and AssetTypeCode = 11001""" % (str(fund), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_funds_size_data(funds, begin, end):
    try:
        query = """select InnerCode, ReportDate, AssetTypeCode AssetType, MarketValue, RatioInTotalAsset
        from MF_AssetAllocation
        where InnerCode in (%s) and ReportDate >= '%s' and ReportDate <= '%s'
        and AssetTypeCode = 11001""" % (','.join(str(fund) for fund in funds), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass

def get_funds_nv(funds, begin, end):
    try:
        query = """select InnerCode, EndDate ReportDate,NV MarketValue
        from MF_NetValue
        where InnerCode in (%s) and EndDate >= '%s' and EndDate <= '%s'
        """ % (','.join(str(fund) for fund in funds), begin, end)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data.dropna()
    finally:
        pass


def get_every_asset_data(fund, begin, end):
    asset_codes = '(10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090, 10099)'
    try:
        query = """select InnerCode, ReportDate, AssetTypeCode, MarketValue, RatioInTotalAsset, RatioInNV
        from MF_AssetAllocation 
        where InnerCode in %s and ReportDate >= '%s' and ReportDate <= '%s'
        and AssetTypeCode in %s order by ReportDate
        """ % (str(tuple(fund)).replace(',)', ')'), begin, end, asset_codes)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        size_data = size_data.dropna(subset=['RatioInTotalAsset'])
        del size_data['temp']
        return size_data
    finally:
        pass


def get_asset_dateList(funds, dateList):
    query = """select InnerCode, ReportDate from MF_AssetAllocation
    where InnerCode in (%s) and ReportDate in ('%s')
    and AssetTypeCode = 10099 order by ReportDate
    """ % (','.join(str(fund) for fund in funds), "','".join(date.strftime('%Y-%m-%d') for date in dateList))
    dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    dates['temp'] = dates['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = dates[['InnerCode', 'ReportDate']]
    return dates


def get_assets_dates(funds, begin, end):
    query = """select InnerCode, ReportDate from MF_AssetAllocation
    where InnerCode in (%s) and ReportDate >= '%s' and ReportDate <= '%s'
    and AssetTypeCode = 10099 order by InnerCode, ReportDate
    """ % (','.join(str(fund) for fund in funds), begin, end)
    dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    dates['temp'] = dates['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = dates[dates['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates[['InnerCode', 'ReportDate']]
    return dates


def get_assets_total(funds, begin, end):
    asset_codes = '(10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090, 10099)'
    try:
        query = """select InnerCode, ReportDate, AssetTypeCode, MarketValue, RatioInTotalAsset
        from MF_AssetAllocation
        where InnerCode in (%s) and ReportDate >= '%s' and ReportDate <= '%s'
        and AssetTypeCode in %s order by InnerCode, ReportDate
        """ % (','.join(str(fund) for fund in funds), begin, end, asset_codes)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_by_ReportDate_and_InnerCode(InnerCode, ReportDate):
    query = """SELECT ReportDate,AssetType,AssetTypeCode,RatioInTotalAsset from MF_AssetAllocation  
    where InnerCode=%d and InfoSource='基金季度报告' and ReportDate='%s' """ % (InnerCode, ReportDate)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def get_ReportDate_by_InnerCode(InnerCode):
    query = """SELECT ReportDate from MF_AssetAllocation 
            where InnerCode=%d and InfoSource='基金季度报告' GROUP BY ReportDate order by ReportDate desc """ % (InnerCode)
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def get_max_date(fund_code, data_base):
    try:
        query = """select max(ReportDate) ReportDate from %s 
        where fund_code = %s
        """ % (str(fund_code), data_base)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if data['ReportDate'].isnull().all():
            return "no_data"
        else:
            return data['ReportDate'].iloc[0]
    finally:
        pass


def get_stockratio_lfp(f, pub_day):
    query = """
            SELECT InnerCode, ReportDate, RatioInNV ,AssetTypeCode
            FROM MF_AssetAllocation where InnerCode = %s 
            AND AssetTypeCode in (10010, 10020) and ReportDate='%s'
            """ % (f, pub_day)
    bond_and_stock = pd.read_sql(query, DbUtil.get_conn('jydb'))
    bond = bond_and_stock[bond_and_stock['AssetTypeCode'] == 10010]
    stock = bond_and_stock[bond_and_stock['AssetTypeCode'] == 10020]
    if (len(stock) > 0) | (len(bond) > 0):
        if len(stock) == 0:
            return 0
        else:
            return stock.RatioInNV.tolist()[0]
    else:
        return np.nan


def my_asset_equity_summury(code):
    try:
        query = """
                    SELECT InnerCode, ReportDate, RatioInNV ,RatioInTotalAsset, AssetTypeCode
                    FROM MF_AssetAllocation where InnerCode = %s 
                    AND AssetTypeCode = 10020
                    """ % code
        equity = pd.read_sql(query, DbUtil.get_conn('jydb'))
        equity['temp'] = equity['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        equity = equity[equity['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        equity.sort_values(by='ReportDate', inplace=True)
        del equity['temp']
        return equity
    finally:
        pass


def get_assets_total_lfp(funds, enddate):
    asset_codes = '(10020,10015,10010,10040,10025,40,1009017,1000202,10090)'
    try:
        query = """select InnerCode, ReportDate, AssetTypeCode, MarketValue, RatioInNV
        from MF_AssetAllocation
        where InnerCode in %s and ReportDate = '%s'
        and AssetTypeCode in %s order by InnerCode, ReportDate
        """ % (str(tuple(funds)).replace(',)', ')'), enddate, asset_codes)
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_stock_assets_lfp(fund):
    try:
        query = """select InnerCode, ReportDate, AssetTypeCode, MarketValue, RatioInTotalAsset,RatioInNV
        from MF_AssetAllocation
        where InnerCode = %s order by InnerCode, ReportDate
        """ % fund
        size_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        size_data['temp'] = size_data['ReportDate'].apply(lambda x: x.strftime('%m-%d'))
        size_data = size_data[size_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
        del size_data['temp']
        return size_data
    finally:
        pass


def get_one_fund_nv(fund):
    day = datetime.datetime.today() - relativedelta(months=6)
    query = """
        select M.InnerCode, M.EndDate, M.NV
        from  MF_NetValue M 
        where  M.InnerCode = %s and M.EndDate > '%s'
    """ % (fund, str(day)[:10])
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    data.dropna(inplace=True)
    if len(data) > 0:
        tmp = data.sort_values(by='EndDate').tail(1)
        return tmp['NV'].values[0]
    else:
        return np.nan


def get_latest_quarterly_report_date(fund_innercode):
    query = """
        select InnerCode, ReportDate as EndDate
        from MF_AssetAllocation
        where InnerCode = (
              select InnerCode from zhijunfund.fund_information
              where SecuCode = (
                select MainCode from zhijunfund.fund_information
                where InnerCode = %s))
        order by ReportDate
        desc limit 1
        """ % (fund_innercode)

    quarterly_report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quarterly_report_date['temp'] = quarterly_report_date['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = quarterly_report_date[quarterly_report_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates[['InnerCode', 'EndDate']]
    return dates


def get_quarterly_report_date_by_date(fund_innercode, date):

    query = """
    select InnerCode, ReportDate as EndDate
    from MF_AssetAllocation
    where InnerCode = (
          select InnerCode from zhijunfund.fund_information
          where SecuCode = (
            select MainCode from zhijunfund.fund_information
            where InnerCode = %s))
    and ReportDate < '%s'
    order by ReportDate desc 
    limit 1
    """ % (fund_innercode, date)

    quarterly_report_date = pd.read_sql(query, DbUtil.get_conn('jydb'))
    quarterly_report_date['temp'] = quarterly_report_date['EndDate'].apply(lambda x: x.strftime('%m-%d'))
    dates = quarterly_report_date[quarterly_report_date['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    dates = dates[['InnerCode', 'EndDate']]

    return dates


def get_assetallocation_by_date(innercodes, dates):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, AssetTypeCode asset_type_code,  
        MarketValue market_value, RatioInNV ratio_nv, RatioInTotalAsset ratio_asset
        from MF_AssetAllocation
        where InnerCode in %s
        and AssetTypeCode in (10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090)
        and ReportDate in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'),
               str(tuple(dates)).replace(',)', ')'))

        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_assetallocation_by_fund(innercodes):
    try:
        query = """
        select ReportDate report_date, InfoPublDate info_date, AssetTypeCode asset_type_code,  
        MarketValue market_value, RatioInNV ratio_nv, RatioInTotalAsset ratio_asset
        from MF_AssetAllocation
        where InnerCode in %s
        and AssetTypeCode in (10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090)
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_updated_dates(innercodes, date):
    try:
        query = """
        select distinct ReportDate report_date
        from MF_AssetAllocation
        where InnerCode in %s
        and XGRQ > '%s'
        and AssetTypeCode in (10020, 10015, 10010, 10040, 10025, 40, 1009017, 1000202, 10090)
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass