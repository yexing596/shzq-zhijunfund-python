# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""

import datetime
import numpy as np
import pandas as pd
from app.common.log import logger
from app.repository.fund_hist_type import get_all_funds_hist_type
from app.model.fund_return_risk import *
from app.repository.manager_funds import get_fund_manager_type_date
from app.repository.mf_return import get_fund_managers_secucodes_date
from app.utils import *
from dateutil.relativedelta import relativedelta
from app.repository.fund_information import get_fund_all_expire_date




def return_innercode():
    query = """
        select distinct InnerCode from MF_FundNetValueRe
        """
    datas = pd.read_sql(query, DbUtil.get_conn('jydb'))['InnerCode'].tolist()
    return datas


def sync_manager_fund_max_rank1(end_time):
    fund_informations = get_fund_all_expire_date()
    his_type_data = get_all_funds_hist_type()

    six_time = end_time - relativedelta(months=6)
    five_time = end_time - relativedelta(days=5)
    twelve_time = end_time - relativedelta(months=12)

    datas = get_fund_manager_type_date(six_time)

    query_ma = """
        select ma.manager_code,ma.begin_date,ma.end_date,mk.employment_company
    from manager_experience ma join (SELECT manager_code,max(employment_company) employment_company
              FROM manager_experience
              group by manager_code
    ) mk on ma.manager_code = mk.manager_code and ma.employment_company = mk.employment_company
              """
    manager_data = pd.read_sql(query_ma, DbUtil.get_conn('zhijunfund')).fillna(end_time)

    datas = datas.merge(manager_data, on='manager_code', how='left')
    datas = datas.dropna(axis=0, how='any', thresh=None, subset=None, inplace=False).reset_index()

    datas = datas.sort_values('employment_company', ascending=False).groupby('secucode', as_index=False).first()

    datas = datas[['secucode', 'main_secucode', 'start_date', 'manager_accession_date',
                   'end_date', 'fund_type']]

    logger.info(datas[datas['secucode'] == '000104'])
    logger.info(datas)

    data_list = []
    mfm_return = get_fund_managers_secucodes_date()

    mfm_return_max_data = mfm_return.groupby('secucode').apply(
        lambda x: x[x.end_date == x.end_date.max()]).reset_index(level=0, drop=True)[['secucode', 'end_date']]
    mfm_return_max_data = mfm_return_max_data.rename(columns={'end_date': 'max_end_date'})

    for i in np.arange(len(datas)):
        secucode = datas['secucode'].iloc[i]
        main_secucode = datas['main_secucode'].iloc[i]
        manager_accession_date = datas['manager_accession_date'].iloc[i]
        end_date = end_time
        fund_type = datas['fund_type'].iloc[i]
        logger.info(secucode)
        logger.info([secucode, main_secucode, manager_accession_date, fund_type])
        if pd.to_datetime(manager_accession_date) > six_time:
            data_list.append([secucode, np.nan, np.nan, np.nan])
        elif secucode != main_secucode or pd.to_datetime(manager_accession_date) > twelve_time:
            mfm_returns = mfm_return[(mfm_return['secucode'] == secucode)&(mfm_return['end_date'] <= end_date)&
                                     (mfm_return['end_date'] >= manager_accession_date)]
            earnings = np.exp(mfm_returns['log_return'].sum()) - 1
            data_list.append([secucode, earnings, np.nan, np.nan])
        else:
            dont_secucode_1 = his_type_data[(his_type_data['start_date'] > manager_accession_date)
                                            & (his_type_data['start_date'] < '2022-7-31')
                                            ]
            dont_secucode = list(set(dont_secucode_1['secucode'].tolist()))

            miancode_data = his_type_data[(his_type_data['start_date'] <= manager_accession_date)
                                          & (his_type_data['third_class_type'] == fund_type)
                                          ]
            if miancode_data.empty:
                mfm_returns = mfm_return[(mfm_return['secucode'] == secucode) & (mfm_return['end_date'] <= end_date) &
                                         (mfm_return['end_date'] >= manager_accession_date)]
                earnings = np.exp(mfm_returns['log_return'].sum()) - 1
                data_list.append([secucode, earnings, np.nan, np.nan])
            else:
                miancode_data = miancode_data.merge(fund_informations, on='secucode', how='left')
                miancode_data = miancode_data[(miancode_data['secucode'] == miancode_data['main_secucode'])]
                miancode_data = miancode_data[~(miancode_data['secucode'].isin(dont_secucode))]
                miancode_data = miancode_data[
                    (miancode_data['expire_date'] >= end_date) | (miancode_data['expire_date'].isnull())]

                his_type_dat = his_type_data[his_type_data['secucode'].isin(miancode_data['secucode'].tolist())]
                his_type_dat = his_type_dat.groupby('secucode').apply(
                    lambda x: x[x.start_date == x.start_date.max()]).reset_index(level=0, drop=True)
                his_type_dat = his_type_dat.merge(mfm_return_max_data, on='secucode', how='left')
                his_type_dat = his_type_dat[his_type_dat['third_class_type'] == fund_type]
                miancode_data_codes = his_type_dat[(his_type_dat['max_end_date'] >= five_time)]['secucode'].tolist()
                logger.info(miancode_data_codes)
                if len(miancode_data_codes) <= 10:

                    mfm_returns = mfm_return[(mfm_return['secucode'] == secucode) & (mfm_return['end_date'] <= end_date) &
                                             (mfm_return['end_date'] >= manager_accession_date)]
                    earnings = np.exp(mfm_returns['log_return'].sum()) - 1
                    data_list.append([secucode, earnings, np.nan, np.nan])
                else:
                    if main_secucode in miancode_data_codes:

                        mfm_returns = mfm_return[(mfm_return['secucode'].isin(miancode_data_codes)) & (mfm_return['end_date'] <= end_date) &
                                                 (mfm_return['end_date'] >= manager_accession_date)]
                        if mfm_returns.empty:
                            logger.info(mfm_return)
                            logger.info(i)
                            logger.info([miancode_data_codes, end_date, manager_accession_date])

                        logger.info(mfm_returns)
                        mfm_returns = mfm_returns.groupby('secucode').apply(lambda x: np.exp(x['log_return'].sum())-1).reset_index()
                        logger.info(mfm_returns)
                        mfm_returns = mfm_returns.rename(columns={0: 'earnings'})
                        logger.info(mfm_returns)
                        mfm_returns['ranke'] = mfm_returns.earnings.rank(method='dense', ascending=False).astype(int)
                        mfm_returns['ranke_all'] = len(miancode_data_codes)
                        mfm_returns = mfm_returns[mfm_returns['secucode'] == main_secucode]
                        data_list.append(mfm_returns.values.tolist()[0])
                    else:
                        mfm_returns = mfm_return[
                            (mfm_return['secucode'] == secucode) & (mfm_return['end_date'] <= end_date) &
                            (mfm_return['end_date'] >= manager_accession_date)]
                        earnings = np.exp(mfm_returns['log_return'].sum()) - 1
                        data_list.append([secucode, earnings, np.nan, np.nan])
    logger.info(data_list)
    df = pd.DataFrame(data_list, columns=['secucode','manager_max_return', 'rank', 'rank_all'])
    df['end_date'] = '2022-7-31'
    logger.info(df)
    DbHandleUtil.save('manager_fund_max_rank', df, 'zhijunfund', ext_sql=None,
                      del_data=False)

def sync_manager_fund_max_rank():
    end_time = get_date_of_last_month()
    six_time = end_time - relativedelta(months=6)
    twelve_time = end_time - relativedelta(months=12)
    five_time = end_time - relativedelta(days=5)
    logger.info([five_time, twelve_time, six_time])
    return_innercodes =return_innercode()
    query ="""
    SELECT X.*,B.SecuCode,B.SecuAbbr,A.MainCode,A.Type,A.EstablishmentDate,A.ExpireDate,C.AccessionDate,A.InvestAdvisorCode,D.InvestAdvisorAbbrName,A.TrusteeCode,E.AbbrChiName
FROM (SELECT A.InnerCode,
	   C1.FundTypeCode AS FundType1,
	   C2.FundTypeCode AS FundType2,
	   C3.FundTypeCode AS FundType3,
	   C1.FundTypeName AS FundTypeName1,
	   C2.FundTypeName AS FundTypeName2,
	   C3.FundTypeName AS FundTypeName3
FROM jywinnet.MFE_FundTypeChangeII A
JOIN jywinnet.MFE_FundTypeII C3 ON C3.FundTypeCode=A.FundType AND C3.StartDate<='{end_time}' AND (C3.EndDate>'{end_time}' OR C3.EndDate IS NULL)
JOIN jywinnet.MFE_FundTypeII C2 ON C2.FundTypeCode=C3.FNodeCode AND C2.StartDate<='{end_time}' AND (C2.EndDate>'{end_time}'OR C2.EndDate IS NULL)
JOIN jywinnet.MFE_FundTypeII C1 ON C1.FundTypeCode=C2.FNodeCode AND C1.StartDate<='{end_time}' AND (C1.EndDate>'{end_time}' OR C1.EndDate IS NULL)
WHERE A.StartDate<='{end_time}' AND (A.EndDate>'{end_time}' OR A.EndDate IS NULL) AND C1.FundTypeCode<>'18'
	  AND NOT EXISTS(SELECT * FROM jydb.MF_ListStatus WHERE InnerCode=A.InnerCode AND ChangeType IN(4,20,70) AND ChangeDate<='{end_time}')) X
JOIN MF_FundArchives A ON X.InnerCode=A.InnerCode
JOIN SecuMain B ON A.InnerCode=B.InnerCode
JOIN (SELECT InnerCode,MIN(AccessionDate) AS AccessionDate
		FROM MF_FundManagerNew A
		WHERE (DimissionDate>'{end_time}' OR DimissionDate IS NULL) AND PostName=1
		GROUP BY InnerCode
	) C ON A.InnerCode=C.InnerCode
JOIN MF_InvestAdvisorOutline D ON A.InvestAdvisorCode=D.InvestAdvisorCode
JOIN LC_InstiArchive E ON A.TrusteeCode=E.CompanyCode
and A.EstablishmentDate <='{six_time}'
    """.format(end_time =end_time,six_time =six_time)
    datas = pd.read_sql(query, DbUtil.get_conn('jydb'))
    datas = datas[['SecuCode', 'FundTypeName3', 'EstablishmentDate', 'AccessionDate']]
    datas = datas.rename(columns={'FundTypeName3': 'third_class_type', 'EstablishmentDate': 'start_date',
                                  'AccessionDate': 'manager_accession_date', 'SecuCode': 'secucode'})
    fund_informations = get_fund_all_expire_date()
    datas = datas.merge(fund_informations, on='secucode', how='left')

    datas['rank_type'] = datas.apply(lambda x: 1 if x['secucode'] == x['main_secucode'] else 0, axis=1)
    datas = datas[(datas['innercode'].isin(return_innercodes))]
    logger.info(datas)
    data_list = []
    mfm_return = get_fund_managers_secucodes_date(end_time)

    mfm_return_max_data = mfm_return.groupby('secucode').apply(
        lambda x: x[x.end_date == x.end_date.max()]).reset_index(level=0, drop=True)[['secucode', 'end_date']]
    mfm_return_max_data = mfm_return_max_data.rename(columns={'end_date': 'max_end_date'})
    datas = datas.merge(mfm_return_max_data, on='secucode', how='left')
    logger.info(datas)
    for i in np.arange(len(datas)):
        secucode = datas['secucode'].iloc[i]
        start_date = datas['start_date'].iloc[i]
        max_end_date = datas['max_end_date'].iloc[i]
        rank_type = datas['rank_type'].iloc[i]
        manager_accession_date = datas['manager_accession_date'].iloc[i]
        end_date = end_time
        fund_type = datas['third_class_type'].iloc[i]

        logger.info([i, len(datas), secucode, start_date, manager_accession_date, fund_type, rank_type, max_end_date])

        if pd.to_datetime(manager_accession_date) > six_time or pd.to_datetime(max_end_date) < five_time:
            logger.info('shijian{}'.format(secucode))
            data_list.append([secucode, np.nan, np.nan, np.nan])
        elif rank_type == 0 or pd.to_datetime(manager_accession_date) > twelve_time:
            mfm_returns = mfm_return[(mfm_return['secucode'] == secucode)&(mfm_return['end_date'] <= end_date)&
                                     (mfm_return['end_date'] >= manager_accession_date)]
            earnings = np.exp(mfm_returns['log_return'].sum()) - 1
            data_list.append([secucode, earnings, np.nan, np.nan])
        elif rank_type == 1 and pd.to_datetime(max_end_date) >= five_time and \
                pd.to_datetime(manager_accession_date) <= twelve_time:
            df = datas[(datas['third_class_type'] == fund_type) & (datas['start_date'] <= manager_accession_date) &
                       (datas['max_end_date'] >= five_time) & (datas['rank_type'] == 1)]
            miancode_data_codes = df['secucode'].tolist()

            if len(miancode_data_codes) <= 10 or secucode not in miancode_data_codes:
                logger.info('不排名{}'.format(secucode))
                mfm_returns = mfm_return[(mfm_return['secucode'] == secucode) & (mfm_return['end_date'] <= end_date) &
                                         (mfm_return['end_date'] >= manager_accession_date)]
                earnings = np.exp(mfm_returns['log_return'].sum()) - 1
                data_list.append([secucode, earnings, np.nan, np.nan])
            else:
                mfm_returns = mfm_return[
                    (mfm_return['secucode'].isin(miancode_data_codes)) & (mfm_return['end_date'] <= end_date) &
                    (mfm_return['end_date'] >= manager_accession_date)]
                mfm_returns = mfm_returns.groupby('secucode').apply(
                    lambda x: np.exp(x['log_return'].sum()) - 1).reset_index()
                mfm_returns = mfm_returns.rename(columns={0: 'earnings'})
                mfm_returns['ranke'] = mfm_returns.earnings.rank(method='min', ascending=False).astype(int)
                mfm_returns['ranke_all'] = len(miancode_data_codes)
                mfm_returns = mfm_returns[mfm_returns['secucode'] == secucode]
                if mfm_returns.empty:
                    logger.info(secucode)
                else:
                    data_list.append(mfm_returns.values.tolist()[0])
        else:
            logger.info('eles{}'.format(secucode))
            mfm_returns = mfm_return[
                (mfm_return['secucode'] == secucode) & (mfm_return['end_date'] <= end_date) &
                (mfm_return['end_date'] >= manager_accession_date)]
            earnings = np.exp(mfm_returns['log_return'].sum()) - 1
            data_list.append([secucode, earnings, np.nan, np.nan])


    dfs = pd.DataFrame(data_list, columns=['secucode', 'manager_max_return', 'rank', 'rank_all'])
    dfs['end_date'] = end_time
    DbHandleUtil.save('manager_fund_max_rank', dfs, 'zhijunfund', ext_sql=None,
                      del_data=False)


def get_date_of_last_month():
    """
    获取上月开始结束日期
    :param form 返回值显示格式
    :return: str，date tuple
    """
    today = datetime.date.today()
    end_of_last_month = today - datetime.timedelta(today.day)
    return pd.to_datetime(end_of_last_month.strftime("%Y-%m-%d"))

if __name__ == '__main__':
    pd.options.display.max_columns = None
    # end_time = get_date_of_last_month()
    # print(end_time)
    # six_time = end_time - relativedelta(months=6)
    # twelve_time = end_time - relativedelta(months=12)
    # five_time = end_time - relativedelta(days=5)
    # logger.info([five_time, twelve_time, six_time])
    sync_manager_fund_max_rank()
    # k =['240002', '2003-07-15 00:00:00', '2021-01-04 00:00:00', '灵活配置混合基金', 1, '2022-07-29 00:00:00']
    # if pd.to_datetime(k[2]) > six_time or pd.to_datetime(k[-1]) < five_time:
    #     print(123)