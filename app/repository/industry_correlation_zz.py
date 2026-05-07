import pandas as pd
import numpy as np
from app.utils import *

def get_industry_names_zh(industry_standard):
    if industry_standard == "zz":
        return ["其他-港股","其他-科创板","主要消费","能源","医药卫生","信息技术","可选消费","公用事业","工业","电信业务","金融地产","原材料",]
    else:
        raise ValueError("暂不支持中证以外分类")
        return

def get_industry_names_en(industry_standard):
    if industry_standard == "zz":
        return ["hongkong","kechuangban","xiaofei","nengyuan","yiyao","xinxi","kexuan","gongyong","gongye","dianxin","jinrong","cailiao",]
    else:
        raise ValueError("暂不支持中证以外分类")
        return

def read_industry_corr_zz_en():
    # 从数据库industry_correlation读取行业相关性矩阵，行列为英文拼音
    industry_names_en = get_industry_names_en('zz')
    query = f"""
                SELECT *
                FROM zhijunfund.industry_correlation_zz
            """
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.drop(columns = ['id', 'update_time', 'jsid'])
    df = df.set_index('industry')
    df = df.loc[industry_names_en, industry_names_en]
    return df

def read_industry_corr_zz_zh():
    # 从数据库industry_correlation读取行业相关性矩阵，行列为中文名
    industry_names_en = get_industry_names_en('zz')
    query = f"""
                SELECT *
                FROM zhijunfund.industry_correlation_zz
            """
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.drop(columns = ['id', 'update_time', 'jsid'])
    df = df.set_index('industry')
    df = df.loc[industry_names_en, industry_names_en]
    industry_names_zh = get_industry_names_zh('zz')
    df.index = industry_names_zh
    df.columns = industry_names_zh
    return df