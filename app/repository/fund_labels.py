import pandas as pd
from app.utils import *


def get_labels():
    query = """SELECT * FROM fund_labels where DATE_SUB(CURDATE(), INTERVAL 1 DAY) <= EndDate"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # data = data[data['EndDate']=='2020-08-26']
    # data.to_excel("labels.xls",encoding='gbk')
    return data


def get_this_labels_fund(labels):
    labels_t = tuple(labels)
    query = """SELECT * FROM fund_labels where (select max(EndDate) from fund_labels) = EndDate and label in %s""" % str(
        labels_t).replace(',)', ')')
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data[data.label.isin(labels)]
    return data


def get_one_fund_labels(code):
    query = """SELECT * FROM fund_labels where (select max(EndDate) from fund_labels) = EndDate and InnerCode = %s""" % code
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_theme_label(innercodes):
    query = """
    select fl.InnerCode, fl.label as theme_label
    from fund_label_category flc
    join fund_labels fl
    on fl.label = flc.label
    where fl.InnerCode in %s
    and flc.first_label_type = '主题'
    and fl.EndDate = (select max(EndDate) EndDate
    from fund_labels
    where InnerCode in %s)

    """ % (str(tuple(innercodes)).replace(',)', ')'),
           str(tuple(innercodes)).replace(',)', ')'))
    fund_theme_labels = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return fund_theme_labels


def get_fund_industry_label(innercodes):

    query = """
    select fl.InnerCode, fl.label as industry_label
    from zhijunfund.fund_label_category flc
    join zhijunfund.fund_labels fl
    on fl.label = flc.label
    where fl.InnerCode in %s
    and flc.first_label_type = '行业'
    and fl.EndDate = (select max(EndDate) EndDate
    from zhijunfund.fund_labels
    where InnerCode in %s)

    """ % (str(tuple(innercodes)).replace(',)', ')'),
        str(tuple(innercodes)).replace(',)', ')'))
    fund_industry_labels = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_industry_labels


