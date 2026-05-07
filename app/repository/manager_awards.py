import pandas as pd
import numpy as np
from app.model.basic_func import *
import time
from app.common.log import logger
import time
from app.utils import *



def get_all_records():
    query = """ select InfoPublDate info_date, AppraisalOrg appraisal_org, AppraisalOrgCode appraisal_org_code, Year year, Award award_code, 
                WinnerType winner_type, FundCode fund_code, FundCompanyCode company_code, AwardName award_name, FundManager fundmanager, PersonalCode manager_code
                from MF_Awards
                where WinnerType in (2, 3)"""
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def get_manager_info(fund_code, year):
    query = """select manager_code, manager_name, fund_code
                from manager_funds
                where fund_code ='{fund_code}' and post_name = 1 and accession_date < '{accession_date}'
                and (dimission_date > '{dimission_date}' or dimission_date is null) """.format(fund_code=fund_code, accession_date=year, dimission_date=year)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_information():
    query = "select innercode, secucode from fund_information"
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def max_mf_awards():
    query = """ select InfoPublDate info_date, AppraisalOrg appraisal_org, AppraisalOrgCode appraisal_org_code, Year year, Award award_code,
                WinnerType winner_type, FundCode fund_code, FundCompanyCode company_code, AwardName award_name, FundManager fundmanager, PersonalCode manager_code
                from MF_Awards
                where UpdateTime > (
                select max(fa.update_time)
                from zhijunfund.manager_awards fa)
                and WinnerType in (2, 3)"""
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data


def manager_awards(fund_code, year, appraisal_org_code, winner_type, award_code):
    query = """ select count(fund_code)
                from manager_awards
                where fund_code like '{fund_code}' and year like '{year}' and
                appraisal_org_code = {appraisal_org_code} and winner_type={winner_type} and award_code = {award_code}
                """.format(fund_code=fund_code, year=year, appraisal_org_code=appraisal_org_code, winner_type=winner_type
                 , award_code=award_code)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def max_mf_awards_test():
    query = """ select InfoPublDate info_date, AppraisalOrg appraisal_org, AppraisalOrgCode appraisal_org_code, Year year, Award award_code,
                WinnerType winner_type, FundCode fund_code, FundCompanyCode company_code, AwardName award_name, FundManager fundmanager, PersonalCode manager_code
                from MF_Awards
                where UpdateTime > '2019-12-31'"""
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return data

def manager_awards_for_sina(manager_list, start_date):
    # 16666-中国证券报；14561-证券时报；10141045-中国基金报社；16667-上海证券报社
    query = f"""
            select distinct manager_name, manager_code, 
                            appraisal_org_code prizes
            from zhijunfund.manager_awards
            where manager_code in {str(tuple(manager_list)).replace(',)', ')')}
            and appraisal_org_code in (16666, 14561, 10141045, 16667)
            and year > '{start_date}'
            """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_manager_awards():
    try:
        query = """
        select * from manager_awards
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_jinniu_managers():
    try:
        query = """
        select manager_code, manager_name
        from manager_awards
        where appraisal_org_code = 16666
        and year = (select max(year) from manager_awards
        where appraisal_org_code = 16666)
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data

    finally:
        pass
