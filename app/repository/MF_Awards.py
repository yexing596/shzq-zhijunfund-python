import pandas as pd
from app.utils import *


def get_award_by_fund(innercode):
    try:
        query = """select InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
        AppraisalOrg appraisal_org, Year year, FundCompanyCode company_code, 
        WinnerType winner_type, Award award_code, AwardName award_name
        from MF_Awards 
        where WinnerType in (1, 2) and FundCode in %s """ % (str(tuple(innercode)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_award_by_date(innercodes, reportdate):
    try:
        query = """select InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
                AppraisalOrg appraisal_org, Year year, FundCompanyCode company_code, 
                WinnerType winner_type, Award award_code, AwardName award_name
                from MF_Awards 
                where WinnerType in (1, 2) and FundCode in %s and UpdateTime in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'), reportdate)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_max_awards_updatetime(fund_code, table_name):
    query = """
    select max(update_time) update_time
    from %s
    where fund_code = '%s'
    """ % (table_name, fund_code
           )
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = max_updatetime[max_updatetime['update_time'].notnull()]
    return max_updatetime


def get_update():
    try:
        query = """select InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
                AppraisalOrg appraisal_org, Year year, FundCompanyCode company_code, 
                WinnerType winner_type, Award award_code, AwardName award_name, fi.SecuCode secucode_mixed
                from MF_Awards mfa join zhijunfund.fund_information fi
                on mfa.FundCode=fi.InnerCode
                where WinnerType in (2, 3) and mfa.UpdateTime > (
                select max(fa.update_time)
                from zhijunfund.fund_awards fa)
                and WinnerType in (2, 3)"""
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass



def whole_new_df():
    try:
        query = """select InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
                AppraisalOrg appraisal_org, Year year, FundCompanyCode company_code, 
                WinnerType winner_type, Award award_code, AwardName award_name, fi.SecuCode secucode_mixed
                from MF_Awards mfa join zhijunfund.fund_information fi
                on mfa.FundCode=fi.InnerCode
                where WinnerType in (1, 2) """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass



def get_fund_awards_data():
    try:
        query = """select appraisal_org_code, appraisal_org,year, fund_code, company_code, winner_type, award_code, award_name
                from fund_awards"""
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mf_awards_datas():
    try:
        query = """select FundCode fund_code,InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
                AppraisalOrg appraisal_org, Year year, FundCompanyCode company_code, 
                WinnerType winner_type, Award award_code, AwardName award_name, FundManager manager_name,
                PersonalCode manager_code
                from MF_Awards  
                where WinnerType in (2, 3) """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_company_awards_datas():
    try:
        query = """
        select FundCompanyCode company_code,FundCompany company,InfoPublDate info_date, AppraisalOrgCode appraisal_org_code,
                AppraisalOrg appraisal_org, Year year, 
                 Award award_code, AwardName award_name
                from MF_Awards
                where WinnerType =1
                """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass