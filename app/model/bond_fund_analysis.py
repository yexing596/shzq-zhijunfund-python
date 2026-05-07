import datetime
from app.repository.MF_FundArchives import fund_pool
import pandas as pd

from app.repository.fund_information import get_main_code
from app.utils import DbUtil
from dateutil.relativedelta import relativedelta

if __name__ == '__main__':
    # 加载基本信息
    fund_info = fund_pool()
    e_day = str(datetime.datetime.today() - relativedelta(months=36))[:10]  # 用于进行持仓分析的时间筛选
    # 加载分类信息
    fund = fund_info.query("Type != 1 & Type != 6")
    fund = fund.query("Type != 7 & ListedState == 1")
    bond = fund.query("FundTypeCode==1105")
    # bond_lst = bond.InnerCode.tolist()
    code_list = tuple(bond['InnerCode'].unique())
    query = """
    SELECT DISTINCT M.InnerCode, M.ReportDate, M.RatioInNV ,M.RatioInBondPortfolio, M.BondType
    FROM MF_BondPortifolioStru M 
    where M.InnerCode in %s and M.ReportDate>='%s'
    """ % (str(code_list), e_day)
    bond_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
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
        where M.InnerCode in %s and M.ReportDate>='%s' and M.AssetType='债券'
        """ % (str(code_list), e_day)
    bond_asset = pd.read_sql(query, DbUtil.get_conn('jydb'))
    bond_asset['temp'] = bond_asset['ReportDate'].apply(lambda x: x.strftime('%Y-%m-%d')[-5:])
    bond_asset = bond_asset[bond_asset['temp'].isin(['03-31', '06-30', '09-30', '12-31'])]

    data = bond_modify.merge(bond_asset, on=['InnerCode', 'ReportDate', 'temp'])
    data['BondInTotal'] = data['RatioInBondPortfolio'] * data['RatioInTotalAsset']
    ss = data.groupby(['InnerCode', 'BondType', 'ReportDate'])['BondInTotal'].sum().reset_index()
    ss = ss.groupby(['InnerCode', 'BondType'])['BondInTotal'].mean().reset_index()
    out_csv = pd.pivot_table(ss, index='InnerCode', columns='BondType', values='BondInTotal')
    out_csv.to_csv('stat_ratio.csv', encoding='gbk')
    ss.BondType = ss.BondType.map({'可转换债券': 'convertible', '纯债': 'pure'})
    out = pd.pivot_table(ss, index='InnerCode', columns='BondType', values='BondInTotal')
    out.hist(bins=100)
    a1 = out.query("pure>0.9")
    a2 = out.query("convertible>0.7")
    len(a2)

    out.info()
    # ---------------------------------------------------------------
    out = out.reset_index()
    main_code = get_main_code()
    sss = out.merge(main_code, on='InnerCode', how='left')
    del sss['InnerCode']
    # bond全部数据
    bond_code = bond[['InnerCode', 'ListedState']]
    bond_code = bond_code.merge(main_code[['InnerCode', 'MainCode']], how='left')

    bond_all_data = bond_code.merge(sss, on=['MainCode'], how='left')
    temp = bond_all_data.dropna(subset=['convertible', 'pure'], how='all')
    temp.query("convertible>0.7")
    ret = list()
    for idx, group_ in temp.iterrows():
        tmp = group_.copy()
        if tmp['convertible'] > 0.7:
            ret.append(1)
        elif tmp['pure'] > 0.9:
            ret.append(2)
        else:
            ret.append(3)

    temp['label'] = ret
    monkey = temp.query("label==3")
    monkey.pure.describe()