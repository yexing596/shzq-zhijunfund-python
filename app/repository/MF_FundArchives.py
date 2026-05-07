from __future__ import division
import pandas as pd
import numpy as np
import datetime
from dateutil.relativedelta import relativedelta
import math
import statsmodels.api as sm
from scipy import stats
from app.utils import *
from app.common.log import logger
from app.resources import TSysSeqResource
from datetime import datetime


# 筛选基金池
def fund_pool_rank(sday):
    try:
        query = """select distinct s.InnerCode, s.ChiName, M.ApplyingCodeFront, M.Type, M.FundNature, M.InvestmentType
                , M.InvestStyle, M.FundTypeCode, M.StartDate, M.InvestAdvisorCode, s.SecuCode
                from MF_FundArchives M inner join SecuMain s
                on M.InnerCode=s.InnerCode and s.ListedState in (1, 9) and M.StartDate<'%s'
            """ % sday

        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass


# 筛选基金池
def fund_pool():
    try:
        query = """select distinct s.InnerCode, s.ListedState, s.ChiName, s.SecuAbbr ChiNameAbbr, s.SecuCode, M.Type, M.FundNature, M.InvestmentType
                , M.InvestStyle, M.FundTypeCode, M.StartDate, M.InvestAdvisorCode, M.MainCode, M.PerformanceBenchMark, M.IfFOF
                , M.Manager, M.ExpireDate, M.InvestField, M.TrusteeCode trustee_code
                from MF_FundArchives M inner join SecuMain s
                on M.InnerCode=s.InnerCode -- where M.InnerCode in (2519,4209,6658,6657,984,985,12466,11505,1114,22848,542918)
            """

        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()
        return fund_info_data
    finally:

        pass


# 寻找固定基金池的基本信息
def fund_pool_lfp(funds):
    code_list = tuple(funds.unique())
    try:
        query = """select distinct M.InnerCode, M.StartDate
                from MF_FundArchives M
                where M.InnerCode in %s
            """ % str(code_list)

        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()
        return fund_info_data
    finally:

        pass


def get_fund_type(fund_codes):
    try:
        query = """                       
        SELECT SM.SecuCode, MFA.FundType, MFA.InvestStyle
        FROM MF_FundArchives MFA
        JOIN SecuMain SM
        ON SM.InnerCode = MFA.InnerCode
        WHERE SM.SecuCategory in (8, 13)
        AND SM.ListedState in (1, 9)
        AND SM.SecuCode in %s
        """ % (str(tuple(fund_codes)).replace(',)', ')'))

        fund_type = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_type = fund_type.sort_values(by='SecuCode')

        return fund_type
    finally:
        pass


# 寻找基金对应的基金公司
def fund_company_lfp():
    try:
        query = """select distinct M.InnerCode, M.InvestAdvisorCode
                from MF_FundArchives M
            """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_info_data
    finally:

        pass

# 获取基金发行规模
def Get_FoundedSize(innercodes):
    try:
        query = """
        select InnerCode,SecurityCode,MainCode,FoundedSize
        from MF_FundArchives
        where InnerCode in %s   
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_info_data
    finally:
        pass


def get_fund_expire_dates(innercodes):

    query = """
    select InnerCode, MainCode, StartDate, ExpireDate, FoundedSize, InvestAdvisorCode
    from MF_FundArchives
    where InnerCode in %s

    """ % (str(tuple(innercodes)).replace(',)', ')'))
    fund_expire_dates = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return fund_expire_dates


def get_funds():
    try:
        today = pd.to_datetime(datetime.now().strftime('%Y-%m-%d'))
        semester_end = today if today.is_quarter_end else today - pd.offsets.QuarterEnd()
        begin_semester = semester_end-pd.offsets.QuarterEnd(20)
        query = """
            select F.InnerCode, F.MainCode, F.InvestAdvisorCode, I.InvestAdvisorName, I.InvestAdvisorAbbrName
            from MF_FundArchives F
            join MF_InvestAdvisorOutline I
            on F.InvestAdvisorCode=I.InvestAdvisorCode
            where F.ExpireDate >= '%s' or F.ExpireDate is NULL
            and F.StartDate <= '%s' or F.StartDate is NULL
            """ % (begin_semester, semester_end)
        funds = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return funds
    finally:
        pass


def get_funds_size():
    try:
        today = pd.to_datetime(datetime.now().strftime('%Y-%m-%d'))
        semester_end = today if today.is_quarter_end else today - pd.offsets.QuarterEnd()
        begin_semester = semester_end - pd.offsets.QuarterEnd(21)
        query = """
            select F.InnerCode, F.MainCode, F.InvestAdvisorCode, I.InvestAdvisorName, F.StartDate, F.FoundedSize
            from MF_FundArchives F
            join MF_InvestAdvisorOutline I
            on F.InvestAdvisorCode = I.InvestAdvisorCode
            where F.StartDate <= '%s'
            and F.StartDate >= '2010-01-01' or F.StartDate is NULL
            order by F.InnerCode asc
            """ % semester_end
        funds = pd.read_sql(query, DbUtil.get_conn('jydb'))
        funds = funds.drop_duplicates(subset=['MainCode'])
        funds = funds[~(funds.StartDate <= begin_semester)]
        return funds
    finally:
        pass


# 获取基金发行规模
def get_foundedsize(innercodes):
    try:
        query = """
        select InnerCode innercode, StartDate start_date, FoundedSize founded_size
        from MF_FundArchives
        where InnerCode in %s   
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_info_data
    finally:
        pass
