import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_all_fund_labels():
    try:
        query = """
            select sft.InnerCode, sft.FundTagCode label_code, sft.FundTagName label, 
            ft.FundTagName first_label_type, ft.FundTagCode first_label_code
            from (
                select ftc.InnerCode, ft.FundTagCode, ft.FundTagName, ft.FNodeCode, ft.Level 
                from MFE_FundTag ft join (
                    select InnerCode, FundTag from MFE_FundTagChange where EndDate is null
                    ) ftc
                on ft.FundTagCode = ftc.FundTag
                and ft.FNodeCode in (1018, 1010, 1012, 1110, 1210, 1211, 1212, 13110, 13112, 13420, 13440)
            ) sft
            join MFE_FundTag ft on sft.FNodeCode = ft.FundTagCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_all_hist_fund_labels():
    try:
        query = """
        select sft.InnerCode, sft.StartDate start_date, sft.EndDate end_date, sft.FundTagCode label_code, sft.FundTagName label, 
        ft.FundTagName first_label_type, ft.FundTagCode first_label_code
        from (
        select ftc.InnerCode, ftc.StartDate, ftc.EndDate, ft.FundTagCode, ft.FundTagName, ft.FNodeCode, ft.Level from MFE_FundTag ft join (
        select InnerCode, FundTag, StartDate, EndDate from MFE_FundTagChange
        ) ftc
        on ft.FundTagCode = ftc.FundTag
        and ft.FNodeCode in (1018, 1010, 1012, 1110, 1210, 1211, 1212, 13110, 13112, 13420, 13440)) sft
        join MFE_FundTag ft on sft.FNodeCode = ft.FundTagCode
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass