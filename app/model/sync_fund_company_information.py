# -*- coding: utf-8 -*-
"""
Created on Wed Apr 29 10:15:33 2020
基金公司信息
@author: Administrator
"""

import pandas as pd
from app.utils import *
from pypinyin import pinyin, Style, load_phrases_dict

# 自定义多音字词典（自动纠正常见中文金融/基金名称多音字）
custom_phrases = {
    "长盛": [["chang"], ["sheng"]],
    "长信": [["chang"], ["xin"]],
}
# 加载自定义词典
load_phrases_dict(custom_phrases)


def extract_pinyin_abbr(df):
    # name = df['company']
    name = df['company_abbr']
    parts = pinyin(name, style=Style.FIRST_LETTER)
    return parts[0][0].upper()


def get_fund_holding_company():
    query = """
    select distinct company_code
    from fund_information
    where IssueState not in (2, 6) or IssueState is null
    """
    company_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return company_data


def sync_fund_company_information(request_id, type):
    query = """
    select distinct InvestAdvisorCode company_code,InvestAdvisorName company,
    InvestAdvisorAbbrName company_abbr,LegalRepr legal_repr,OfficeAddr office_addr,
    EstablishmentDate start_date,GeneralManager general_manager,MaturityEndDate end_date,
    OrganizationForm organization_form,RegCapital reg_capital,RegAddr reg_addr,
    ZipCode zip_code,Email email,ContactAddr contact_addr,Tel tel,Fax fax,WebSite website,LinkMan link_man,
    Background background,Region region,ServiceLine service_line,
    TACode ta_code,CSRCCode csrc_code
    from MF_InvestAdvisorOutline 
    """
    df1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    query = """
    select distinct a.CompanyCode company_code,a.ChiName company,a.AbbrChiName company_abbr,a.LegalPersonRepr legal_repr,
    a.OfficeAddr office_addr,a.EstablishmentDate start_date,a.GeneralManager general_manager,a.CloseDate end_date,
    a.CompanyNature organization_form,a.RegCapital reg_capital,a.RegAddr reg_addr,a.ContactZip zip_code,a.Email email,
    a.ContactAddr contact_addr,a.Tel tel,a.Fax fax,a.Website website,a.Contactman link_man,a.BriefIntroText background,
    a.ContactCity region,null service_line,null ta_code,null csrc_code from LC_InstiArchive a 
    join LC_InstiQualCoRe b on a.CompanyCode = b.CompanyCode and
    b.QualCode = 4006 and b.QualState in (1,2)
    """
    df2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
    company_data = get_fund_holding_company()
    df1 = df1.merge(company_data, on='company_code', how='inner')
    fund_info_data = pd.concat([df1, df2], ignore_index=True).drop_duplicates(subset=['company_code'])
    fund_info_data['first_letter'] = fund_info_data.apply(extract_pinyin_abbr, axis=1)

    DbHandleUtil.save('fund_company_information', fund_info_data, 'zhijunfund',
                      ext_sql='delete from fund_company_information',
                      del_data=False)


if __name__ == '__main__':
    request_id = '111'
    type = '222'
    df = sync_fund_company_information(request_id, type)
