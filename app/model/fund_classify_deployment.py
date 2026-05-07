# -*- coding: utf-8 -*-
"""
Created on Tue Apr 28 10:04:40 2020
基金基本信息-部署任务-基金投顾业务
@author: Administrator
"""

from __future__ import division
import pandas as pd
import datetime
import numpy as np
from dateutil.relativedelta import relativedelta
import math
from scipy import stats

from app.repository.MF_AssetAllocation import get_bond_stock, get_holder_ratio, get_nv, get_one_fund_nv
from app.repository.MF_CodeRelationshipNew import find_fund_first_innercode
from app.repository.MF_FundArchives import fund_pool, fund_pool_lfp, Get_FoundedSize
from app.repository.MF_InvestAdvisorOutline import advisor
from app.repository.LC_InstiArchive import get_trustee_name
from app.repository.MF_IssueAndListing import get_IssueState
from app.repository.fund_change_new import *
from app.repository.fund_type import get_first_type_lfp

from app.utils import *
from app.common.log import logger
from app.resources import TSysSeqResource
from pypinyin import pinyin, Style
import re


ENDS_WITH_WORD_OR_DIGIGTAL = re.compile(r'.*[\da-zA-Z]$')
STARTS_WITH_WORD_OR_DIGIGTAL = re.compile(r'^[\da-zA-Z].*')


def convert_full_weight_chars(string):
    if not string:
        return string

    result = ''

    for char in string:
        code = ord(char)
        # letter a - z
        # letter A - Z
        # number 0 - 9
        if (65345 <= code <= 65370) or \
                (65313 <= code <= 65338) or \
                (65296 <= code <= 65305):
            code -= 65248
            char = chr(code)
        # space
        elif code == 12288:
            char = u' '
        result += char

    return result


def normalize_security_name(name):
    name = convert_full_weight_chars(name)

    parts = name.split(' ')
    result = ''

    for part in parts:
        if not part:
            continue

        if ENDS_WITH_WORD_OR_DIGIGTAL.match(result) and STARTS_WITH_WORD_OR_DIGIGTAL.match(part):
            result = ' '.join([result, part])
        else:
            result += part

    return result


def extract_pinyin_abbr(name):
    parts = pinyin(name, style=Style.FIRST_LETTER)
    result = ''.join([part[0] for part in parts])
    return result.upper()


def duration_(df):
    day = datetime.datetime.today()
    tmp = df.assign(duration=lambda df: df.StartDate.apply(lambda s: (day - s).days))
    tmp = tmp[['InnerCode', 'duration']]
    return tmp


def fillin_stockbond_ratio_before_convert(converted_codes, fund_info):
    innercodes = converted_codes['InnerCode'].tolist()
    for innercode in innercodes:
        last_innercode = converted_codes[converted_codes['InnerCode']==innercode]
        if not last_innercode.empty:
            last_innercode = last_innercode['LastInnerCode'].iloc[0]

            if not fund_info[(fund_info['InnerCode'] == last_innercode)].empty:

                fund_info.loc[(fund_info['InnerCode'] == innercode), 'stock_ratio'] = \
                                fund_info.loc[(fund_info['InnerCode'] == last_innercode), 'stock_ratio'].values
                fund_info.loc[(fund_info['InnerCode'] == innercode), 'bond_ratio'] = \
                    fund_info.loc[(fund_info['InnerCode'] == last_innercode), 'bond_ratio'].values

    return fund_info


def fillin_holder_ratio_before_convert(converted_codes, fund_info):
    innercodes = converted_codes['InnerCode'].tolist()
    for innercode in innercodes:
        last_innercode = converted_codes[converted_codes['InnerCode']==innercode]
        if not last_innercode.empty:
            last_innercode = last_innercode['LastInnerCode'].iloc[0]

            if not fund_info[(fund_info['InnerCode'] == last_innercode)].empty:

                fund_info.loc[(fund_info['InnerCode'] == innercode), 'InstitutionHoldRatio'] = \
                    fund_info.loc[(fund_info['InnerCode'] == last_innercode), 'InstitutionHoldRatio'].values
                fund_info.loc[(fund_info['InnerCode'] == innercode), 'IndividualHoldRatio'] = \
                    fund_info.loc[(fund_info['InnerCode'] == last_innercode), 'IndividualHoldRatio'].values

    return fund_info


def fill_main_secucode(df):
    temp = df[['SecuCode', 'MainCode', 'StartDate']]
    temp1 = temp[temp['SecuCode']==temp['MainCode']]
    temp1 = temp1.rename(columns={'SecuCode': 'main_secucode'})
    temp = temp.merge(temp1[['MainCode', 'main_secucode']], on='MainCode', how='left')
    main_null = temp[temp['main_secucode'].isnull()]
    temp = temp[~temp['main_secucode'].isnull()]
    if not main_null.empty:
        temp_null = main_null.groupby('MainCode')['StartDate'].min().reset_index()
        temp_null = main_null.merge(temp_null, on=['MainCode', 'StartDate'], how='right')
        temp_null.loc[temp_null['main_secucode'].isnull(), 'main_secucode'] = temp_null['SecuCode']
        main_null = main_null[['SecuCode', 'MainCode', 'StartDate']].merge(temp_null[['MainCode', 'main_secucode']], on='MainCode', how='left')
        temp = temp.append(main_null)
        temp = temp.reset_index(level=0, drop=True)
    return temp[['SecuCode', 'MainCode', 'main_secucode']]


def get_fund_hist_types_by_innercodes(innercodes):
    try:
        query = """
        select innercode, start_date, third_class_type 
        from fund_hist_type
        where innercode in %s
        and first_class_code != 18
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_change_info():
    query = """
        select fc.LastInnerCode innercode, fc.StartDate change_date
        from fund_change fc 
        join fund_information fi
        where fc.LastInnerCode = fi.InnerCode
        """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def save_fund_fund_classify():
    # 定义常量
    # 基金类型
    # fund_type = get_first_type_lfp()
    # 加载基本信息
    IssueState = get_IssueState()
    IssueState = IssueState.dropna()
    IssueState.IssueState = IssueState.IssueState.astype('int')

    fund_info = fund_pool()
    # 标准化基金经理的格式
    M_lst = fund_info.Manager.tolist()
    ret = list()
    for i in M_lst:
        if i != None:
            ret.append(i[:-1])
        else:
            ret.append(i)
    fund_info['Manager'] = ret
    fund_info['orig_startdate'] = fund_info['StartDate']
    # 更新上市时间
    change_info = get_fund_change_info()
    change_info = change_info.sort_values(by='change_date')
    change_innercodes = change_info['innercode'].tolist()
    change_funds_type = get_fund_hist_types_by_innercodes(change_innercodes)
    change_funds_type = change_funds_type.sort_values(by='start_date')
    change_info = pd.merge_asof(change_info, change_funds_type, by='innercode',
                          left_on='change_date', right_on='start_date', direction='backward')
    monetary_change_funds = change_info[change_info['third_class_type'].isin(['短期理财债券基金', '货币市场基金'])]
    monetary_innercodes = monetary_change_funds['innercode'].tolist()
    fffi = find_fund_first_innercode()
    fffi_st = fund_pool_lfp(fffi['FirstInnerCode'])
    fffi_st = fffi_st.rename(columns={'InnerCode': 'FirstInnerCode'})
    fffi = fffi.merge(fffi_st)
    fffi = fffi[~fffi['RelatedInnerCode'].isin(monetary_innercodes)]
    ret = list()
    for i in fund_info.InnerCode.tolist():
        tmp = fund_info.loc[fund_info['InnerCode'] == i, 'StartDate'].values[0]
        if i in fffi.InnerCode.tolist():
            tmp = fffi.loc[fffi['InnerCode'] == i, 'StartDate'].values[0]
        ret.append(tmp)
    fund_info['StartDate'] = ret

    # 贴2级分类标签
    fund_info_class = fund_info.copy()
    fund_info_class['type2'] = 0
    # 贴存续时间
    duration_df = duration_(fund_info)
    fund_info_class = fund_info_class.merge(duration_df, on='InnerCode', how='left')
    # 名字拼音
    secu_pinyin = []
    for i in fund_info_class['ChiNameAbbr'].values:
        i_norm = normalize_security_name(i)
        secu_pinyin.append(extract_pinyin_abbr(i_norm))
    fund_info_class['Pinyin'] = secu_pinyin
    # 基金公司
    advisor_info = advisor()
    fund_info_class = fund_info_class.merge(advisor_info, on='InvestAdvisorCode', how='left')
    trustee_info = get_trustee_name()
    fund_info_class = fund_info_class.merge(trustee_info, on='InnerCode', how='left')
    # alpha,beta
    fund_info_class['ReturnType'] = 2
    # 叠加规模
    tt = get_nv(fund_info)
    fund_info_class = fund_info_class.merge(tt, on='InnerCode', how='left')
    hist_converts = get_all_hist_convert()
    last_innercodes = hist_converts['last_innercode'].tolist()
    # 生成入库数据
    in_put = fund_info_class[['InnerCode', 'SecuCode', 'ChiName', 'ChiNameAbbr', 'MainCode', 'StartDate',
                              'PerformanceBenchMark', 'Pinyin', 'Type', 'FundNature', 'FundTypeCode',
                              'type2', 'ReturnType', 'InvestAdvisorCode', 'InvestAdvisorName', 'Manager',
                              'ListedState', 'duration', 'NV', 'ExpireDate', 'InvestField', 'orig_startdate']]

    in_put.columns = ['InnerCode', 'SecuCode', 'ChiName', 'ChiNameAbbr', 'MainCode', 'StartDate',
                      'PerformanceBenchMark', 'Pinyin', 'OperateType', 'FundNature', 'FundTypeCode',
                      'FundTypeCode_ZJ', 'ReturnType', 'company_code', 'company', 'manager',
                      'ListedState', 'Duration', 'size', 'expire_date', 'invest_field', 'orig_startdate']
    in_put['if_trans'] = 0
    in_put.loc[in_put['InnerCode'].isin(last_innercodes), 'if_trans'] = 1

    temp = fill_main_secucode(in_put)
    in_put = in_put.merge(temp, on=['SecuCode', 'MainCode'], how='left')
    bond, stock = get_bond_stock(in_put['InnerCode'])
    holder_data = get_holder_ratio(in_put['InnerCode'])

    # 粘maincode
    main_code = fund_info[['InnerCode', 'MainCode']]
    bond = bond.merge(main_code)
    stock = stock.merge(main_code)

    in_put = pd.merge(in_put, bond[['MainCode', 'bond_ratio']], on='MainCode', how='left')
    in_put = pd.merge(in_put, stock[['MainCode', 'stock_ratio']], on='MainCode', how='left')
    in_put = pd.merge(in_put, holder_data, on='InnerCode', how='left')
    in_put = pd.merge(in_put, IssueState, on='InnerCode', how='left')
    in_put = in_put.drop_duplicates(subset=['InnerCode'], keep='first')
    stockbond_null = in_put[
                            (in_put['stock_ratio'].isnull() & in_put['bond_ratio'].isnull()) &
                            (in_put['ListedState'].isin([1, 9]))]['InnerCode'].tolist()
    converted_codes = convert_codes(stockbond_null)
    in_put.loc[in_put['stock_ratio'] > 100, 'stock_ratio'] = np.nan
    in_put.loc[in_put['bond_ratio'] > 100, 'bond_ratio'] = np.nan

    in_put = fillin_stockbond_ratio_before_convert(converted_codes, in_put)

    holder_null = in_put[
        (in_put['InstitutionHoldRatio'].isnull() & in_put['IndividualHoldRatio'].isnull()) &
        (in_put['ListedState'].isin([1, 9]))]['InnerCode'].tolist()
    converted_codes = convert_codes(holder_null)

    in_put = fillin_holder_ratio_before_convert(converted_codes, in_put)
    in_put.loc[in_put['InstitutionHoldRatio'] > 100, 'InstitutionHoldRatio'] = np.nan
    in_put.loc[in_put['IndividualHoldRatio'] > 100, 'IndividualHoldRatio'] = np.nan


    # 标记新基金
    new_funds = in_put[(in_put['IssueState'].isin([1, 3, 4])) | (in_put['Duration'] < (365 * 0.5))]
    new_funds['is_new'] = 1
    in_put = pd.merge(in_put, new_funds[['InnerCode', 'is_new']], on='InnerCode', how='left')
    in_put.is_new = in_put.is_new.fillna(0)
    in_put['is_new'] = in_put['is_new'].astype('int')
    # 规模为空的基金数值填充

    null_size_fund = in_put[(in_put['size'].isna()) & (in_put['ListedState'].isin([1, 9]))]
    #null_size_fund = null_size_fund.merge(fund_type[['InnerCode', 'first_class_type']], on='InnerCode', how='left')
    # null_size_fund = null_size_fund[null_size_fund['first_class_type'] != '分级基金']
    null_size_fund_0 = null_size_fund[null_size_fund['is_new'] == 0]
    ret_fund_0 = list()
    for ind in null_size_fund_0.InnerCode:
    #    print(ind)
        last_innercode = get_last_innercode(ind)
        if not last_innercode.empty:
            last_innercode = last_innercode['LastInnerCode'].iloc[0]
            last_nv = get_one_fund_nv(last_innercode)
            ret_fund_0.append(last_nv)
        else:
            ret_fund_0.append(np.nan)
    null_size_fund_0['Size'] = ret_fund_0
    fundsize_0 = null_size_fund_0[['InnerCode', 'Size']]

    null_size_fund_1 = null_size_fund[null_size_fund['is_new'] == 1]
    fundsize = Get_FoundedSize(null_size_fund_1.InnerCode)
    fundsize_1 = fundsize[['InnerCode', 'FoundedSize']].rename(columns={'FoundedSize': 'Size'})

    fundsize = pd.concat([fundsize_0, fundsize_1])
    fundsize = fundsize.dropna()
    in_put = in_put.merge(fundsize, on='InnerCode', how='left')
    in_put.loc[in_put['Size'] > 0, 'size'] = in_put.loc[in_put['Size'] > 0, 'Size']
    del in_put['Size']

    in_put = in_put.astype('object')
    in_put = in_put[~(in_put['MainCode'].isnull())]
    #总规模
    in_put["total_size"] = in_put.groupby(['MainCode'])['size'].transform('sum')
    #同maincode下基金数量
    in_put["fund_num"] = in_put.groupby(['MainCode'])['MainCode'].transform('count')
    if not in_put.empty:
        DbHandleUtil.save('fund_information', in_put, 'zhijunfund', ext_sql="""delete from fund_information""")
    return "Success"


if __name__ == '__main__':
    save_fund_fund_classify()
    print("V")
