import pandas as pd
from app.utils import *


def get_sharpe_1():
    query = """SELECT * FROM mf_sharpe_1 where EndDate = (select max(EndDate) from mf_sharpe_1)"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_return_ind(innercodes):
    """
    获取基金区间收益、波动率、夏普率指标

    Parameters
    ----------
    innercodes : TYPE
        DESCRIPTION.

    Returns
    -------
    return_ind : TYPE
        DESCRIPTION.

    """
    query = """
    SELECT ir.InnerCode, ir.interval_return_12, ir.rank_12/ir.rank_all_num_12 as ir_12_rank,
    ir.interval_return_36, ir.rank_36/ir.rank_all_num_36 as ir_36_rank,
    s.sharpe_12, s.rank_12/s.rank_all_num_12 as s_12_rank,
    s.sharpe_36, s.rank_36/s.rank_all_num_36 as s_36_rank
    FROM mf_interval_return_1 ir
    LEFT JOIN mf_sharpe_1 s
    ON ir.InnerCode = s.InnerCode AND ir.EndDate = s.EndDate
    WHERE ir.EndDate = (select max(EndDate) EndDate
    from mf_interval_return_1 ir
    where ir.InnerCode in %s)
    AND ir.InnerCode in %s
    """ % (str(tuple(innercodes)).replace(',)', ')'),
        str(tuple(innercodes)).replace(',)', ')'))
    return_ind = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return return_ind


