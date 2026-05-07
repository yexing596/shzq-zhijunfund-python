# -*- coding: utf-8 -*-
"""
Created on Wed Apr 29 10:15:33 2020
基金公司信息
@author: Administrator
"""

import pandas as pd
import numpy as np

from app.model.fund_classify_deployment import ENDS_WITH_WORD_OR_DIGIGTAL, STARTS_WITH_WORD_OR_DIGIGTAL
from app.repository.MF_InvestAdvisorOutline import advisor
from app.utils import *
from pypinyin import pinyin, Style
import re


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


def save_fund_advisor_deployment():
    # 加载基本信息
    ENDS_WITH_WORD_OR_DIGIGTAL = re.compile(r'.*[\da-zA-Z]$')
    STARTS_WITH_WORD_OR_DIGIGTAL = re.compile(r'^[\da-zA-Z].*')
    advisor_info = advisor()
    # 名字拼音
    name_pinyin = []
    for i in advisor_info['InvestAdvisorAbbrName'].values:
        i_norm = normalize_security_name(i)
        name_pinyin.append(extract_pinyin_abbr(i_norm)[0])
    advisor_info['Pinyin'] = name_pinyin
    advisor_info.columns = ['company_code', 'company', 'company_simple', 'first_letter']
    # 入库
    # delete_data('fund_rating_company', 'zhijunfund')
    DbHandleUtil.save('fund_rating_company', advisor_info, ext_sql="""delete from fund_rating_company""")
    return "Success"


if __name__ == '__main__':
    save_fund_advisor_deployment()
