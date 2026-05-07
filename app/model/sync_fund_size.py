import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import relativedelta
from app.model.basic_func import *
from app.repository.MF_NetValue import get_fund_size_by_codes, get_fund_size_by_date, get_fund_unitnv, \
    get_fund_size_by_codes_new, get_fund_size_by_date_new, get_all_hist_funds_update, get_max_updatetime_all, \
    get_all_hist_funds_update_new, get_fund_size_by_codes_simple, get_fund_size_by_date_simple
from app.repository.fund_size import get_last_fundsize
from app.repository.MF_FundArchives import get_foundedsize

from app.utils import *
from app.common.log import logger
from app.repository.QT_Trading_DayNew import get_last_tradingday

def get_founded_size(innercode, start_date):
    founded_size = get_foundedsize([innercode])  # innercode,start_date,founded_size
    start_nv = get_fund_unitnv(innercode, start_date)  # innercode,report_date(EndDate), UnitNV unitnv
    founded_size = pd.merge(founded_size, start_nv, on='innercode', how='left')
    founded_size['size'] = founded_size['founded_size'] * founded_size['unitnv']
    founded_size = founded_size[['innercode', 'report_date', 'size']]
    return founded_size

def sync_all_funds_sizes_old(date=pd.to_datetime('today').strftime('%Y-%m-%d'),isAll=False):
    if isAll:
        funds = get_all_hist_funds()
    else:
        #tradingDay_1 = get_last_tradingday(date)
        tradingDay_1 = get_max_updatetime_all("fund_size")
        funds = get_all_hist_funds_update(tradingDay_1)
    hist_converts = get_all_hist_convert()
    out = pd.DataFrame()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        maincode = funds['maincode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        start_date = pd.to_datetime(funds['start_date'].iloc[i])
        hist_innercodes = get_hist_innercodes(hist_converts, innercode)
        # 获取基金最早的innercode
        if len(hist_innercodes) > 1:
            first_innercode = hist_converts[hist_converts['innercode']==innercode].\
                sort_values('start_date')['last_innercode'].iloc[0]
        else:
            first_innercode = innercode
        max_updatetime = get_max_updatetime(secucode, table_name='fund_size_bak')
        #max_updatetime = pd.DataFrame()
        # last_fundsize = get_last_fundsize(secucode)
        if max_updatetime.empty or isAll:
            # founded_size中有innercode,report_date,size(funded_size*unitnv)
            if pd.isnull(start_date):
                founded_size = pd.DataFrame()
            else:
                founded_size = get_founded_size(first_innercode, start_date)
            #df = get_fund_size_by_codes(hist_innercodes)  # innercode,report_date(EndDate),size
            df = get_fund_size_by_codes_new(hist_innercodes)
            if len(df) == 0:
                continue
            df = df[['innercode', 'report_date', 'size']]
            if not founded_size.empty:
                df = df.append(founded_size)
                df = df.drop_duplicates(subset=['report_date'], keep='first')

            df['secucode'] = secucode
            df['maincode'] = maincode
            df = df.dropna()
            df = df.sort_values(by='report_date').reset_index(level=0, drop=True)
            df = df[['secucode', 'report_date', 'size', 'maincode']]
            if not df.empty:
                out = pd.concat([out, df])
                #DbHandleUtil.save('fund_size_bak', df, 'zhijunfund', has_jsid=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            # last_date = last_fundsize['report_date'].iloc[0]
            #df = get_fund_size_by_date(hist_innercodes, max_updatetime)
            df = get_fund_size_by_date_new(hist_innercodes, max_updatetime)
            if len(df) == 0:
                continue
            df['secucode'] = secucode
            df['maincode'] = maincode
            df = df.dropna()
            df = df.sort_values(by='report_date').reset_index(level=0, drop=True)
            df = df[['secucode', 'report_date', 'size', 'maincode']]
            if not df.empty:
                out = pd.concat([out, df])
                #DbHandleUtil.save('fund_size_bak', df, 'zhijunfund', has_jsid=False)
        if i % 100 == 0:
            logger.info("-----------save time: " + str(i) + "----------")
            DbHandleUtil.save('fund_size_bak', out, 'zhijunfund', has_jsid=False)
            out = pd.DataFrame()
    DbHandleUtil.save('fund_size_bak', out, 'zhijunfund', has_jsid=False)
    logger.info("结束单个基金规模数据，开始获取全量数据")
    #读取全量数据，根据maincode和report_date
    all_fund_size = get_all_fund_size('fund_size_bak')
    all_fund_size["total_size"] = all_fund_size.groupby(['maincode', 'report_date'])['size'].transform('sum')
    if not all_fund_size.empty:
        logger.info("开始保存数据")
        DbHandleUtil.save('fund_size_bak', all_fund_size, 'zhijunfund', has_jsid=False)
        logger.info("结束保存数据")

def sync_all_funds_sizes(date=pd.to_datetime('today').strftime('%Y-%m-%d'),isAll=False):
    if isAll:
        funds = get_all_hist_funds()
    else:
        tradingDay_1 = get_max_updatetime_all("fund_size")
        if tradingDay_1 is None:
            funds = get_all_hist_funds()
        else:
            funds = get_all_hist_funds_update_new(tradingDay_1)
    hist_converts = get_all_hist_convert()
    out = pd.DataFrame()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        maincode = funds['maincode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        hist_innercodes = get_hist_innercodes(hist_converts, innercode)

        max_updatetime = get_max_updatetime(secucode, table_name='fund_size')

        if max_updatetime.empty or isAll:

            #df = get_fund_size_by_codes(hist_innercodes)  # innercode,report_date(EndDate),size
            df = get_fund_size_by_codes_simple(hist_innercodes)
            if len(df) == 0:
                continue
            df = df[['innercode', 'report_date', 'size', 'total_size']]

            df['secucode'] = secucode
            df['maincode'] = maincode
            df = df.dropna()
            df = df.sort_values(by='report_date').reset_index(level=0, drop=True)
            df = df[['secucode', 'report_date', 'size', 'maincode', 'total_size']]
            if not df.empty:
                out = pd.concat([out, df])
                #DbHandleUtil.save('fund_size_bak', df, 'zhijunfund', has_jsid=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            # last_date = last_fundsize['report_date'].iloc[0]
            #df = get_fund_size_by_date(hist_innercodes, max_updatetime)
            df = get_fund_size_by_date_simple(hist_innercodes, max_updatetime)
            if len(df) == 0:
                continue
            df['secucode'] = secucode
            df['maincode'] = maincode
            df = df.dropna()
            df = df.sort_values(by='report_date').reset_index(level=0, drop=True)
            df = df[['secucode', 'report_date', 'size', 'maincode', 'total_size']]
            if not df.empty:
                out = pd.concat([out, df])
                #DbHandleUtil.save('fund_size_bak', df, 'zhijunfund', has_jsid=False)
        if i % 100 == 0:
            logger.info("-----------save time: " + str(i) + "----------")
            DbHandleUtil.save('fund_size', out, 'zhijunfund', has_jsid=False)
            out = pd.DataFrame()
    DbHandleUtil.save('fund_size', out, 'zhijunfund', has_jsid=False)


def get_fund_size_all():
    try:
        query = '''
            SELECT report_date, secucode secu_code,ChiNameAbbr chi_name_abbr ,mainCode main_code,is_main_code,first_class_type,label,size,total_size FROM
            (
                SELECT a.*,b.label ,ROW_NUMBER() OVER (PARTITION BY a.secucode,a.report_date  ORDER BY b.start_date DESC) num1 FROM
                (
                    SELECT * FROM 
                    (
                        SELECT tt1.* ,tt2.first_class_type ,ROW_NUMBER() OVER (PARTITION BY tt1.secucode,tt1.report_date  ORDER BY tt2.start_date DESC) num FROM
                        (
                            SELECT t1.secucode,t1.report_date,t1.size,t1.maincode,t1.total_size,t2.ChiNameAbbr,t2.is_main_code FROM
                            (
                            SELECT *,ROW_NUMBER() OVER (PARTITION BY secucode  ORDER BY report_date DESC) row_num FROM fund_size WHERE SUBSTRING(report_date,6,5) IN ("03-31","06-30","09-30","12-31")
                            )t1
                            INNER JOIN 
                            (
                            SELECT *,IF(SecuCode=main_secucode,1,0) AS is_main_code FROM fund_information WHERE expire_date IS NULL 
                            )t2
                            ON t1.secucode =t2.SecuCode
                            WHERE t1.row_num<=8
                        )tt1
                        INNER JOIN
                        (
                            SELECT secucode, start_date, first_class_type, second_class_type, third_class_type -- ,ROW_NUMBER() OVER (PARTITION BY secucode  ORDER BY start_date DESC) row_num
                            FROM fund_hist_type
                        )tt2
                        ON tt1.secucode =tt2.secucode
                        WHERE tt1.report_date >= tt2.start_date
                    )ttt
                    WHERE num =1
                )a
                INNER JOIN
                (
                    SELECT 
                    c.SecuCode AS secucode, b.StartDate AS start_date, b.EndDate AS end_date,a.FundTagName AS label
                    FROM 
                    (
                    SELECT FundTagName,FundTagCode FROM jywinnet.MFE_FundTag WHERE FNodeCode IN (1018)
                    ) a
                    INNER JOIN 
                    (
                    SELECT innercode,StartDate,EndDate,FundTag FROM jywinnet.SHZQ_FundTagChange
                    )b 
                    ON a.FundTagCode = b.FundTag
                    INNER JOIN zhijunfund.fund_information c
                    ON b.innercode = c.innercode
                )b
                ON a.secucode = b.secucode
                WHERE a.report_date >= b.start_date AND a.report_date < b.end_date
            )aa
            WHERE num1 =1
        '''
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_info_new():
    try:
        query = '''
            SELECT a1.* 
            ,a4.first_class_type
            ,a5.label
            ,a2.report_date AS report_date_orgin
            ,a2.size AS size_orgin
            ,a2.total_size AS total_size_orgin
            ,a3.report_date AS report_date_last
            ,a3.size AS size_last
            ,a3.total_size AS total_size_last
            FROM
            (
                    SELECT t1.InnerCode inner_code
                    ,t2.SecuCode secu_code
                    ,t2.MainCode main_code
                    ,IF(t2.SecuCode=t2.main_secucode,1,0) AS is_main_code
                    -- ,t7.ChiName chi_name
                    ,t7.SecuAbbr chi_name_abbr
                    -- , t1.StartDate start_date
                    ,t5.EstablishmentDate start_date
                    ,t1.ExpireDate expire_date
                    ,t6.manager_orgin
                    ,t1.Manager manager_last
                    ,t3.TrusteeCode trustee_code
                    ,t3.TrusteeName trustee_name
                    ,t4.InvestAdvisorCode invest_advisor_code
                    ,t4.InvestAdvisorName invest_advisor_name
                    ,t4.InvestAdvisorAbbrName invest_advisor_abbr_name
                    FROM jydb.MF_FundArchives t1
                    INNER JOIN zhijunfund.fund_information t2
                    ON t1.InnerCode = t2.InnerCode
                    LEFT JOIN jydb.MF_TrusteeOutline t3
                    ON t1.TrusteeCode = t3.TrusteeCode
                LEFT JOIN jydb.MF_InvestAdvisorOutline t4 
                ON t1.InvestAdvisorCode = t4.InvestAdvisorCode
                LEFT JOIN jydb.MF_IssueAndListing t5 
                ON t1.InnerCode = t5.InnerCode
                LEFT JOIN
                (
                    SELECT InnerCode,AccessionDate,CAST(GROUP_CONCAT(NAME SEPARATOR ' ') AS CHAR(100)) AS manager_orgin FROM 
                    (
                    SELECT * FROM jydb.MF_FundManagerNew t1 WHERE PostName =1 AND  NOT EXISTS (SELECT * FROM jydb.MF_FundManagerNew t2 WHERE PostName =1 AND  t1.InnerCode = t2.InnerCode AND t1.AccessionDate > t2.AccessionDate )
                    )t1
                    GROUP BY InnerCode,AccessionDate
                )t6
                ON t1.InnerCode = t6.InnerCode
                LEFT JOIN jydb.SecuMain t7
                ON t1.InnerCode=t7.InnerCode
                WHERE t5.EstablishmentDate >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 YEAR)
            )a1
            LEFT JOIN
            (      
            SELECT * FROM zhijunfund.fund_size 
            )a2
            ON a1.secu_code = a2.secucode AND a1.start_date = a2.report_date
            LEFT JOIN 
            (
            SELECT * FROM zhijunfund.fund_size t1 WHERE NOT EXISTS (SELECT * FROM zhijunfund.fund_size t2 WHERE t1.secucode = t2.secucode AND t1.report_date < t2.report_date)
            )a3
            ON a1.secu_code = a3.secucode
            LEFT JOIN
            (
                SELECT * FROM
                (
                    SELECT secucode, start_date, first_class_type, second_class_type, third_class_type ,ROW_NUMBER() OVER (PARTITION BY secucode  ORDER BY start_date DESC) row_num
                    FROM zhijunfund.fund_hist_type
                )t1
                WHERE row_num =1 
            )a4
            ON a1.secu_code = a4.secucode
            LEFT JOIN
            (
                SELECT 	a.innercode AS innercode, a.StartDate AS start_date, a.EndDate AS end_date,b.FundTagName AS label
                FROM 
                (
                SELECT innercode,StartDate,EndDate,FundTag ,ROW_NUMBER() OVER (PARTITION BY innercode ORDER BY StartDate DESC) row_num FROM jywinnet.SHZQ_FundTagChange 
                WHERE SUBSTRING(FundTag,1,4) = "1018"
                )a 
                INNER JOIN 
                (
                SELECT FundTagName,FundTagCode FROM jywinnet.MFE_FundTag WHERE FNodeCode IN (1018)
                )b
                ON  a.FundTag = b.FundTagCode
                -- INNER JOIN zhijunfund.fund_information c
                -- ON b.innercode = c.innercode
                WHERE a.row_num =1
            )a5
            ON a1.inner_code = a5.innercode
        '''
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def sync_fund_size_change():
    fund_size = get_fund_size_all()
    fund_size.sort_values(['secu_code', 'report_date'], inplace=True)
    fund_size['size_pre'] = fund_size.groupby('secu_code')['size'].apply(lambda x: x.shift(1))
    fund_size['size_diff'] = fund_size.groupby('secu_code')['size'].apply(lambda x: x - x.shift(1))
    fund_size['total_size_pre'] = fund_size.groupby('secu_code')['total_size'].apply(lambda x: x.shift(1))
    fund_size['total_size_diff'] = fund_size.groupby('secu_code')['total_size'].apply(lambda x: x - x.shift(1))
    fund_size=fund_size.dropna()
    #fund_size = fund_size.reset_index()
    DbHandleUtil.save('fund_size_change', fund_size, 'zhijunfund',
                      ext_sql="""delete from fund_size_change""")

    return fund_size

def sync_fund_info_new():
    fund_info_new=get_fund_info_new()
    DbHandleUtil.save('fund_info_new', fund_info_new, 'zhijunfund',
                      ext_sql="""delete from fund_info_new""")

    return fund_info_new


if __name__ == '__main__':
    sync_all_funds_sizes()
    #sync_fund_size_change()
    #sync_fund_info_new()
    print("over")