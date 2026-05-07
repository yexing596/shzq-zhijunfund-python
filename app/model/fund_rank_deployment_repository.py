from __future__ import division
import pandas as pd
import datetime
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.common.log import logger


# 筛选基金池
def fund_pool_rank(sday):
    try:
        query = """select distinct s.InnerCode, s.ChiName, M.ApplyingCodeFront, M.Type, M.FundNature, M.InvestmentType
                , M.InvestStyle, M.FundTypeCode, M.StartDate, M.InvestAdvisorCode, s.SecuCode
                from MF_FundArchives M inner join SecuMain s
                on M.InnerCode=s.InnerCode and s.ListedState=1 and M.StartDate<'%s'
            """ % sday

        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass


# 基金管理人
def advisor():
    try:
        query = """
                select distinct M.InvestAdvisorCode, M.InvestAdvisorName,M.InvestAdvisorAbbrName
                from MF_InvestAdvisorOutline M
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass


def obtian_secu_tuple(fund_style):
    """
    将基金内部编码取出转换成元组

    Parameters
    ----------
    fund_style : dataframe
        DESCRIPTION.基金池

    Returns
    -------
    secu_tuple : tuple
        DESCRIPTION.基金内部编码元组

    """
    secu_list = fund_style['InnerCode'].tolist()
    secu_tuple = tuple(secu_list)
    return secu_tuple


def accumulated_unit_nv(fund_df, start, end):
    """

    提取目标基金池累计净值数据
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    secu_tuple = obtian_secu_tuple(fund_df)
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV2.NV,MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV INNER join MF_NetValue MFNV2 
                    on MFNV.InnerCode = MFNV2.InnerCode AND 
                    MFNV.TradingDay = MFNV2.EndDate where MFNV.InnerCode IN %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (str(secu_tuple), start, end)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv['Y_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y'))

        return daily_nv
    finally:
        pass


def index_price(code, sdate, edate):
    """
    提取特定指数的行情
    """
    try:
        query = """
            select distinct s.SecuCode, s.SecuAbbr, q.ClosePrice, q.Tradingday, q.PrevClosePrice 
            from JYDB.QT_IndexQuote q inner join JYDB.SecuMain s
            on q.InnerCode=s.InnerCode and s.SecuCode='%s' and q.Tradingday<='%s' and q.Tradingday>'%s'
            """ % (code,
                   edate, sdate)
        index_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return index_data
    finally:

        pass


# 筛选基金池
def fund_pool():
    try:
        query = """select distinct s.InnerCode, s.ListedState, s.ChiName, s.SecuAbbr ChiNameAbbr, s.SecuCode, M.Type, M.FundNature, M.InvestmentType
                , M.InvestStyle, M.FundTypeCode, M.StartDate, M.InvestAdvisorCode, M.MainCode, M.PerformanceBenchMark, M.IfFOF
                , M.Manager
                from MF_FundArchives M inner join SecuMain s
                on M.InnerCode=s.InnerCode
            """

        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()
        return fund_info_data
    finally:

        pass


def mix_dis(fund_mix, max_limit, min_limit):
    """
    混合型基金分类
    """

    code_list = tuple(fund_mix['InnerCode'].unique())
    query = """
    SELECT InnerCode, ReportDate, RatioInNV 
    FROM MF_AssetAllocation
        WHERE InnerCode in %s
        AND AssetTypeCode = 10020
    """ % str(code_list)  # 10010zhai
    asset_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    asset_data['temp'] = asset_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    asset_data = asset_data[asset_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]

    def my_use(data):
        if len(data) < 4:
            return
        else:
            data['RatioInNV_m'] = data['RatioInNV'].mean()
            return data

    asset_data.sort_values(['InnerCode', 'ReportDate'], inplace=True)
    asset_data.reset_index(drop=True, inplace=True)
    asset_data = asset_data.groupby('InnerCode').apply(my_use)
    asset_data = asset_data[['InnerCode', 'RatioInNV_m']]
    asset_data = asset_data.drop_duplicates()
    asset_data.reset_index(drop=True, inplace=True)
    asset_data['type2'] = asset_data.RatioInNV_m.apply(lambda s: 1 if s > max_limit else 3 if s < min_limit else 2)
    asset_data = asset_data[['InnerCode', 'type2']]
    return asset_data


def bond_dis(fund_bond):
    """
    债券型基金分类
    """

    code_list = tuple(fund_bond['InnerCode'].unique())
    query = """
        select M.InnerCode, M.ReportDate, M.BondCode, M.RatioInNV, B.BondNature
        from MF_BondPortifolioDetail M INNER join Bond_Code B
        where M.BondCode = B.InnerCode and M.InnerCode in %s
    """ % str(code_list)
    asset_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    asset_data['temp'] = asset_data['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    asset_data = asset_data[asset_data['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]
    asset_data_zz = asset_data[asset_data['BondNature'] == 10]
    asset_data_zz = asset_data_zz.groupby(['InnerCode', 'ReportDate'])['RatioInNV'].sum().reset_index()
    asset_data_zz = asset_data_zz.groupby('InnerCode')['RatioInNV'].mean().reset_index()
    asset_data_zz = asset_data_zz.query("RatioInNV>0.8")
    asset_data_zz['type2'] = 4
    asset_data_zz = asset_data_zz[['InnerCode', 'type2']]

    asset_data_cz = asset_data[~asset_data['BondNature'].isin([10, 28, 29])]
    asset_data_cz = asset_data_cz.groupby(['InnerCode', 'ReportDate'])['RatioInNV'].sum().reset_index()
    asset_data_cz = asset_data_cz.groupby('InnerCode')['RatioInNV'].mean().reset_index()
    asset_data_cz = asset_data_cz.query("RatioInNV>0.90")
    asset_data_cz['type2'] = 5
    asset_data_cz = asset_data_cz[['InnerCode', 'type2']]
    asset_data_sx = pd.concat([asset_data_zz, asset_data_cz])
    result = fund_bond.merge(asset_data_sx, on='InnerCode', how='left')
    result['type2'] = result['type2'].fillna(6)
    return result[['InnerCode', 'type2']]


def delete_all_data():
    zj_conn = DbUtil.get_conn('zhijunfund')
    zj_conn.autocommit(True)
    zj_cursor = zj_conn.cursor()
    try:
        zj_cursor.execute("""
        delete from fund_information
        """)
        zj_conn.commit()
    except Exception as e:
        logger.exception("delete_fund_information_table is error")
        zj_conn.rollback()
    finally:
        zj_cursor.close()


def get_nv(fund):
    day = datetime.datetime.today() - relativedelta(months=6)
    code_list = tuple(fund['InnerCode'].unique())
    query = """
        select M.InnerCode, M.ReportDate, M.AssetType, M.MarketValue
        from  MF_AssetAllocation M 
        where  M.InnerCode in %s and M.ReportDate > '%s' and M.AssetType='资产净值'
    """ % (str(code_list), str(day)[:10])
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    ret = list()
    for idx, group in data.groupby('InnerCode'):
        # print(idx)
        tmp = group.sort_values(by='ReportDate').copy()
        ret.append(tmp.tail(1))
    ss = pd.concat(ret)
    ss = ss[['InnerCode', 'MarketValue']]
    return ss


def delete_data(table, ku):
    zj_conn = DbUtil.get_conn(ku)
    zj_conn.autocommit(True)
    zj_cursor = zj_conn.cursor()
    try:
        zj_cursor.execute("""
        delete from %s
        """ % table)
        zj_conn.commit()
    except Exception as e:
        logger.exception("delete" + " " + table + " is error")
        zj_conn.rollback()
    finally:
        zj_cursor.close()


def accumulated_unit_nv_type(fund, start, end):
    """

    提取目标基金池累计净值数据
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    # secu_tuple = obtian_secu_tuple(fund_df)
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (fund, start, end)
        conn = DbUtil.get_conn('jydb')
        daily_nv = pd.read_sql(query, conn)
        conn.close()
        return daily_nv
    finally:
        pass


def accumulated_unit_nv_rev(code, start, end):
    """

    提取目标基金池累计净值数据
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored, MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (code, start, end)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv = daily_nv.rename(columns={'TradingDay': 'EndDate'})
        return daily_nv
    finally:
        pass


def accumulated_unit_nv_indicator(fund, start, end):
    """

    提取目标基金池累计净值数据
    Parameters
    ----------
    fund_df : df
        DESCRIPTION.基金池数据
    start : str
        DESCRIPTION.查询开始时间
    end : TYPE
        DESCRIPTION.查询结束时间

    Returns
    -------
    daily_nv : df
        DESCRIPTION.基金净值数据

    """
    # secu_tuple = obtian_secu_tuple(fund_df)
    try:
        query = """SELECT DISTINCT MFNV.InnerCode,MFNV.UnitNVRestored,
                    MFNV.TradingDay
                    FROM MF_FundNetValueRe MFNV                    
                    where MFNV.InnerCode = %s 
                    AND MFNV.TradingDay >= '%s' AND MFNV.TradingDay < '%s' 
                """ % (fund, start, end)
        daily_nv = pd.read_sql(query, DbUtil.get_conn('jydb'))
        daily_nv['M_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y-%m'))
        daily_nv['Y_O_Date'] = daily_nv['TradingDay'].apply(lambda x: x.strftime('%Y'))

        return daily_nv
    finally:
        pass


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
