import pandas as pd
from app.utils import *


def get_labels_category():
    query = """SELECT * FROM fund_label_category"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_labels_category_by_type(first_label_type):

    query = """
    SELECT label
    FROM fund_label_category
    WHERE first_label_type = '%s'
    """ % (first_label_type)
    label_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return label_type


def get_theme_labels():
    try:
        query = """
        select label 
        from fund_label_category
        where first_label_type = '主题'
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass