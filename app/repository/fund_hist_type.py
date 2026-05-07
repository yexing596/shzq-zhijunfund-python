import pandas as pd
from app.utils import *


def get_fund_type_by_date(secucode, end_date):
    try:
        query = """
        select ft.secucode, ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft join (
        select secucode, max(start_date) start_date
        from fund_hist_type
        where secucode = '%s'
        and start_date < '%s') m 
        on ft.secucode = m.secucode
        and ft.start_date = m.start_date
        """ % (secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_type_by_date(secucodes, end_date):
    try:
        query = """
        select ft.secucode, ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft join (
        select secucode, max(start_date) start_date
        from fund_hist_type
        where secucode in %s
        and start_date < '%s'
        group by secucode) m 
        on ft.secucode = m.secucode
        and ft.start_date = m.start_date
        """ % (str(tuple(secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_all_fund_types_by_date(end_date):
    # 获取截止某个日期，当时基金类型不为"已终止"的基金及对应的类型
    try:
        query = """
        select ft.secucode, ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft
        where start_date <= '%s'
        order by secucode, start_date
        """ % (end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.drop_duplicates(subset=['secucode'], keep='last')
        data = data[data['first_class_type'] != '已终止']
        data = data.reset_index(level=0, drop=True)
        return data
    finally:
        pass


def get_all_funds_hist_type():
    try:
        query = """
        select secucode, start_date, first_class_type, second_class_type, third_class_type
        from fund_hist_type
        order by secucode, start_date
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_all_funds_hist_type_historical_industry_contribution_ranking():
    try:
        query = """
        select innercode, secucode, start_date, first_class_type, second_class_type, third_class_type, third_class_code
        from fund_hist_type
        order by secucode, start_date
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_all_funds_hist_secucode(secucode):
    try:
        query = """
        select secucode, start_date, first_class_type, second_class_type, third_class_type
        from fund_hist_type where secucode ="{}" order by start_date
        """.format(secucode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_hist_types(secucodes):
    try:
        query = """
        select secucode fund_code, start_date, third_class_type 
        from fund_hist_type
        where secucode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_maincode_hist_types(secucodes):
    try:
        query = """
        select maincode, start_date, third_class_type fund_type
        from fund_hist_type
        where maincode in %s and first_class_code !=18 
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_maincode_hist_types_code(secucodes):
    try:
        query = """
        select maincode, start_date, third_class_type fund_type, third_class_code
        from fund_hist_type
        where maincode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_maincode_hist_types_code(secucodes):
    try:
        query = """
        select maincode, start_date, third_class_type fund_type, third_class_code
        from fund_hist_type
        where maincode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_innercode_hist_types(innercodes):
    try:
        query = """
        select innercode, start_date, third_class_type fund_type
        from fund_hist_type
        where innercode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_non_end_fund_type_by_date(secucode, end_date):
    try:
        query = """
        select ft.secucode, ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft join (
        select secucode, max(start_date) start_date
        from fund_hist_type
        where secucode = '%s'
        and start_date < '%s'
        and first_class_code != 18) m 
        on ft.secucode = m.secucode
        and ft.start_date = m.start_date
        """ % (secucode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_non_end_fund_type_by_date_priv(fund_innercode, end_date):
    try:
        query = """
        select ft.innercode, ft.type_code_level1, ft.type_code_level2, ft.type_code_level3 
        from pf_strategy_type_change ft join (
        select innercode, max(start_date) start_date
        from pf_strategy_type_change
        where innercode = %s
        and start_date < '%s'
        and if_effected = 1) m 
        on ft.innercode = m.innercode
        and ft.start_date = m.start_date
        """ % (fund_innercode, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_funds_by_date_and_type_code(type_code, end_date, level):
    # 获取截止某个日期，当时基金类型不为"已终止"的基金及对应的类型
    try:
        if level == 1:
            type_class = 'first_class_code'
        elif level == 2:
            type_class = 'second_class_code'
        else:
            type_class = 'third_class_code'
        query = """
        select ft.secucode, fi.innercode, ft.first_class_code, ft.second_class_code, ft.third_class_code,
        ft.first_class_type, ft.second_class_type, ft.third_class_type 
        from fund_hist_type ft
        join fund_information fi
        on ft.secucode = fi.secucode
        where start_date <= '{date}'
        order by secucode, start_date
        """.format(date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.drop_duplicates(subset=['secucode'], keep='last')
        data = data[data['first_class_type'] != '已终止']
        data = data[data[type_class] == type_code]
        data = data.reset_index(level=0, drop=True)
        return data
    finally:
        pass


def get_fund_types_by_data(secucode, end_date):
    # 获取截止某个日期，当时基金类型不为"已终止"的基金及对应的类型
    try:
        query = """
        select secucode,start_date,first_class_type, third_class_type
        from fund_hist_type
        where  start_date < '{}'  and secucode = '{}' 
        order by start_date desc 
        """.format(end_date, secucode)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
