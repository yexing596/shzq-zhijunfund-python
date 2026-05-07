import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fb_fund_labels():
    try:
        query = """
        select ftc.SecuCode, ft.FundTagName label 
        from (
        select fb.SecuCode, fb.FundTag
        from MFE_FundTagChange_FB fb join 
        (
        select FundTagCode2, max(EndDate) EndDate, max(SerialNumber) SerialNumber
        from MFE_FundTagChange_FB
        where FundTagCode2 in (1014, 1310)
        group by FundTagCode2) tg
        on fb.FundTagCode2 = tg.FundTagCode2
        and fb.EndDate = tg.EndDate
        and fb.SerialNumber = tg.SerialNumber
        and fb.FundTag not in (101420, 101417, 131019, 131015)) ftc
        join MFE_FundTag ft 
        on ftc.FundTag = ft.FundTagCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_fb_theme_fund_labels():
    try:
        query1 = """
        select max(EndDate) EndDate
        from MFE_FundTagChange_FB
        where FundTagCode2 = 1310
        """
        data1 = pd.read_sql(query1, DbUtil.get_conn('jywinnet'))
        date = data1['EndDate'].iloc[0]

        query2 = """
        select max(SerialNumber) SerialNumber
        from MFE_FundTagChange_FB
        where FundTagCode2 = 1310
        and EndDate = '%s' 
        """ % (date)
        data2 = pd.read_sql(query2, DbUtil.get_conn('jywinnet'))
        serial_number = data2['SerialNumber'].iloc[0]

        query3 = """
        select ftc.SecuCode, ft.FundTagName label, ft.FundTagCode label_code
        from (
        select fb.SecuCode, fb.FundTag
        from MFE_FundTagChange_FB fb
        where EndDate = '%s'
        and SerialNumber = %s 
        and FundTagCode2 = 1310
        and FundTag not in (131019, 131015)) ftc 
        join MFE_FundTag ft 
        on ftc.FundTag = ft.FundTagCode
        """ % (date, serial_number)
        data3 = pd.read_sql(query3, DbUtil.get_conn('jywinnet'))
        return data3
    finally:
        pass


def get_fb_operate_fund_labels():
    try:
        query1 = """
                select max(EndDate) EndDate
                from MFE_FundTagChange_FB
                where FundTagCode2 = 1014
                """
        data1 = pd.read_sql(query1, DbUtil.get_conn('jywinnet'))
        date = data1['EndDate'].iloc[0]

        query2 = """
                select max(SerialNumber) SerialNumber
                from MFE_FundTagChange_FB
                where FundTagCode2 = 1014
                and EndDate = '%s' 
                """ % (date)
        data2 = pd.read_sql(query2, DbUtil.get_conn('jywinnet'))
        serial_number = data2['SerialNumber'].iloc[0]

        query3 = """
                select ftc.SecuCode, ft.FundTagName label, ft.FundTagCode label_code
                from (
                select fb.SecuCode, fb.FundTag
                from MFE_FundTagChange_FB fb
                where EndDate = '%s'
                and SerialNumber = %s 
                and FundTagCode2 = 1014
                and FundTag not in (101420, 101417)) ftc 
                join MFE_FundTag ft 
                on ftc.FundTag = ft.FundTagCode
                """ % (date, serial_number)
        data3 = pd.read_sql(query3, DbUtil.get_conn('jywinnet'))
        return data3
    finally:
        pass


# def get_hist_fb_fund_labels():
#     try:
#         query = """
#         select ftc.SecuCode, ftc.EndDate, ftc.SerialNumber, ft.FundTagName label
#         from (
#         select fb.SecuCode, fb.FundTag, fb.EndDate, fb.SerialNumber
#         from MFE_FundTagChange_FB fb
#         where fb.FundTagCode2 in (1014, 1310)
#         and fb.FundTag not in (101420, 101417, 131019, 131015)) ftc
#         join MFE_FundTag ft
#         on ftc.FundTag = ft.FundTagCode
#         """
#         data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
#         data['SecuCode'] = data['SecuCode'].str[0:6]
#         return data
#     finally:
#         pass

