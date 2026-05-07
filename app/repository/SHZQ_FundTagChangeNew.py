import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_shzq_fund_labels():
    try:
        query = """
        (select a.InnerCode, b.SecuCode, c.FundTagName as label from SHZQ_FundTagChangeNew a
        left join jydb.SecuMain b
        on a.InnerCode = b.InnerCode
        left join MFE_FundTag c
        on a.FundTag = c.FundTagCode
        where b.SecuCode is not null and a.EndDate is null)
        union all
        (select a.InnerCode, b.SecuCode, c.FundTagName as label from SHZQ_FundTagChangeNew a
        left join jydb.HK_SecuMain b
        on a.InnerCode = b.InnerCode
        left join MFE_FundTag c
        on a.FundTag = c.FundTagCode
        where b.SecuCode is not null and a.EndDate is null);
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass



def get_shzq_hist_fund_labels():
    try:
        query = """
        (select left(b.SecuCode,6) as secucode, a.StartDate as start_date, a.EndDate as end_date, c.FundTagName as label from SHZQ_FundTagChangeNew a
        left join jydb.SecuMain b
        on a.InnerCode = b.InnerCode
        left join MFE_FundTag c
        on a.FundTag = c.FundTagCode
        where b.SecuCode is not null)
        union all
        (select left(b.SecuCode,6) as secucode, a.StartDate as start_date, a.EndDate as end_date, c.FundTagName as label from SHZQ_FundTagChangeNew a
        left join jydb.HK_SecuMain b
        on a.InnerCode = b.InnerCode
        left join MFE_FundTag c
        on a.FundTag = c.FundTagCode
        where b.SecuCode is not null);
        """
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass