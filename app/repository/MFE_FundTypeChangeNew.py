import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_all_fund_types():
    try:
        query = """
        select sft.*, ft.FundTypeName first_class_type
        from
        (
        select tft.*, ft.FNodeCode first_class_code, ft.FundTypeName second_class_type
        from (
        select ftc.InnerCode innercode, ftc.FundType third_class_code, ftc.IfExecuted if_executed, 
        ftc.StartDate start_date, ft.FNodeCode second_class_code, ft.FundTypeName third_class_type
        from MFE_FundTypeChangeII ftc
        join MFE_FundTypeII ft
        on ftc.FundType = ft.FundTypeCode
        ) tft
        join MFE_FundTypeII ft
        on tft.second_class_code = ft.FundTypeCode) sft
        join MFE_FundTypeII ft
        on sft.first_class_code = ft.FundTypeCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_fund_type_by_date(innercodes, date):
    try:
        query = """
        select ftc.InnerCode, ft.FundTypeName fund_type, ftc.StartDate
        from MFE_FundTypeChangeII ftc
        join MFE_FundTypeII ft
        on ftc.FundType = ft.FundTypeCode
        where ftc.InnerCode in %s
        and ftc.StartDate < '%s'
        """ % (str(tuple(innercodes)).replace(',)', ')'), date)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        data = data.sort_values(by=['InnerCode', 'StartDate'])
        data = data.drop_duplicates(subset=['InnerCode'], keep='last')
        data = data[['InnerCode', 'fund_type']]
        return data
    finally:
        pass


# def get_funds_with_type_by_date(date):
#     try:
#         query = """
#         select ftc.InnerCode, ft.FundTypeName fund_type, ftc.StartDate
#         from MFE_FundTypeChangeII ftc
#         join MFE_FundTypeII ft
#         on ftc.FundType = ft.FundTypeCode
#         where ftc.StartDate < '%s'
#         """ % (date)
#         data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
#         data = data.sort_values(by=['InnerCode', 'StartDate'])
#         data = data.drop_duplicates(subset=['InnerCode'], keep='last')
#         data = data[['InnerCode', 'fund_type']]
#         return data
#     finally:
#         pass


def get_funds_with_type_by_date(date):
    try:
        query = """
        select ft.SecuCode secucode, fi.InnerCode, fi.MainCode maincode, ft.start_date, 
        ft.first_class_code, ft.second_class_type, ft.third_class_type fund_type
        from fund_hist_type ft
        join fund_information fi 
        on ft.secucode = fi.SecuCode
        where fi.StartDate <= '%s'
        and ft.start_date  <= '%s'
        order by secucode, start_date
        """ % (date, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.sort_values(by=['InnerCode', 'start_date'])
        data = data.drop_duplicates(subset=['InnerCode'], keep='last')
        data = data[data['first_class_code']!=18]
        data = data[['InnerCode', 'fund_type']]
        return data
    finally:
        pass