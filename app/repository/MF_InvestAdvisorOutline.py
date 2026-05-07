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

# 基金管理人
def advisor():
    try:
        query = """
                select distinct M.InvestAdvisorCode, M.InvestAdvisorName,M.InvestAdvisorAbbrName
                from MF_InvestAdvisorOutline M
                join zhijunfund.fund_information t on M.InvestAdvisorCode = t.company_code 
                and (t.IssueState not in (2, 6) or t.IssueState is null)
                union 
                select distinct a.CompanyCode InvestAdvisorCode,a.ChiName InvestAdvisorName,a.AbbrChiName InvestAdvisorAbbrName 
                from LC_InstiArchive a 
                join LC_InstiQualCoRe b on a.CompanyCode = b.CompanyCode and
                b.QualCode = 4006 and b.QualState in (1,2)  
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass


def get_fund_company_info():
    try:
        query = """
                select distinct M.InvestAdvisorCode, M.InvestAdvisorName company, 
                M.InvestAdvisorAbbrName company_abbr
                from MF_InvestAdvisorOutline M
                where RegCapital is not null
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_info_data
    finally:
        pass

# 基金公司成立时间
def advisor_establishment_date():
    try:
        query = """
                select distinct M.InvestAdvisorCode, M.InvestAdvisorName,M.EstablishmentDate
                from MF_InvestAdvisorOutline M
                where RegCapital is not null
        """
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        # fund_info_data = fund_info_data.dropna()

        return fund_info_data
    finally:

        pass

