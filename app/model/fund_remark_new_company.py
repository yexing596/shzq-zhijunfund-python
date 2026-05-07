# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
新基金总结-基金公司偏好
@author: Administrator
"""
from app.repository.fund_company_industry_ratio import get_company_industry
from app.repository.fund_company_style_ratio import get_company_style
from app.repository.fund_company_theme_ratio import get_company_theme
from app.repository.fund_information import get_fund_company


def get_pub_day(pub_day):
    year = int(pub_day[:4])
    month = int(pub_day[5:7])
    if month in [11, 12, 1]:
        if month == 1:
            year = year - 1
            month = 9
            day = 30
        else:
            month = 9
            day = 30
    elif month in [2, 3, 4]:
        year = year - 1
        month = 12
        day = 31
    elif month in [5, 6, 7]:
        month = 3
        day = 31
    elif month in [8, 9, 10]:
        month = 6
        day = 30
    rt = str(year) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
    return rt


def get_last_pub_day(pub_day):
    year = int(pub_day[:4])
    month = int(pub_day[5:7])
    if month == 3:
        year = year - 1
        month = 12
        day = 31
    else:
        month = month - 3
        if month in [6, 9]:
            day = 30
        else:
            day = 31
    rt = str(year) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2)
    return rt


def fund_company_preferrence(request_id, type, fund_innercode, end_date):
    try:
        # fund_innercode = 152227
        code = fund_innercode
        remark_c = ""
        fund_company = get_fund_company(code)
        fund_company_code = fund_company['company_code'].values[0]
        fund_company_name = fund_company['company'].values[0]
        if len(fund_company):
            remark_c = remark_c + fund_company_name
        theme = get_company_theme(fund_company_code)
        if len(theme) > 0:
            theme = theme.dropna(subset=['ratio']).sort_values(by='ratio', ascending=False)
            theme_max = theme.head(1)['theme_label'].values[0]
            # theme_max_ratio = theme.head(1)['ratio'].values[0]
            theme_max_rev = theme.head(1)['interval_return_12'].values[0]
            theme_max_rank = theme.head(1)['ir_12_rank'].values[0]
            theme_fs_ratio = theme.loc[theme['theme_label'] == '主题分散', 'ratio'].values[0]
            if theme_max == '主题分散':
                remark_c = remark_c + "偏好主题较为分散。"
            else:
                remark_c = remark_c + "偏好%s，" % theme_max
                # remark_c = remark_c + "该主题在公司旗下主题基金的比例为{var}%， ".format(var=round(theme_max_ratio * 100 / (1 - theme_fs_ratio), 2))
                if (theme_max_rev is None) & (theme_fs_ratio is None):
                    pass
                else:
                    remark_c = remark_c + "近1年该主题基金平均收益率为{var}%，".format(var=round(theme_max_rev * 100, 2))
                    if theme_max_rank < 0.3:
                        remark_c = remark_c + "与同业相比，该公司旗下该主题基金管理能力更加优秀。"
                    elif theme_max_rank > 0.7:
                        remark_c = remark_c + "与同业相比，该公司旗下该主题基金管理能力更加较差。"
                    else:
                        remark_c = remark_c + "与同业相比，该公司旗下该主题基金管理能力处于中游水平。"
        industry = get_company_industry(fund_company_code)
        if len(industry) > 0:
            remark_c = remark_c + "该基金公司偏好的行业为：<b>"
            industry = industry.sort_values(by='ratio', ascending=False)
            industry_max_name = industry.head(3)['Industry'].tolist()
            count_num = 0
            for ind in industry_max_name:
                if count_num < (len(industry_max_name) - 1):
                    remark_c = remark_c + ind + '、'
                else:
                    remark_c = remark_c + ind + '</b>。'
                count_num += 1
        style = get_company_style(fund_company_code)
        if len(style) > 0:
            style = style.dropna(subset=['ratio']).sort_values(by='ratio', ascending=False)
            style_max = style.head(1)['style_label'].values[0]
            # style_max_ratio = style.head(1)['ratio'].values[0]
            style_max_rev = style.head(1)['interval_return_12'].values[0]
            style_max_rank = style.head(1)['ir_12_rank'].values[0]
            remark_c = remark_c + "个股选择方面，偏好%s风格的个股。" % style_max
            if style_max_rev is None:
                pass
            else:
                remark_c = remark_c + "旗下该风格的基金近1年平均收益率为{var}%，".format(var=round(style_max_rev * 100, 2))
                if style_max_rank < 0.3:
                    remark_c = remark_c + "与同业相比，该公司管理该风格的基金业绩较为优秀。"
                elif style_max_rank > 0.7:
                    remark_c = remark_c + "与同业相比，该公司管理该风格的基金业绩比较差。"
                else:
                    remark_c = remark_c + "与同业相比，该公司管理该风格的基金业绩适中。"
        remark_c = '<p>' + remark_c + '</p>'
        return [remark_c]
    except:
        return ['<p>' + '暂无数据' + '</p>']


if __name__ == '__main__':

    n = fund_company_preferrence(1, 1, 43850)
