import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger


def get_stock_styles_by_date(stock_codes, date):
    try:
        query = """
        select a.InnerCode stock_innercode, CONCAT(SUBSTRING(b.TagName, 1, 2), '-', SUBSTRING(b.TagName, 3, 2)) Style
        from SHZQ_StockTagChange a
        join SHZQ_StockTag b on a.StockTagCode = b.TagCode
        where a.StartDate = '%s'
        and a.InnerCode in %s
        and a.StockTagCode not in (10001, 10002, 10003, 10101, 10102, 10103)
        """ % (date, str(tuple(stock_codes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        data = data.dropna()
        return data
    finally:
        pass