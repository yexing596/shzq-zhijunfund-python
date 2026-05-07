import pandas as pd
from app.utils import *
import numpy as np
from app.common.log import logger



def get_stock_industry_standard(standard):
    query = """
              SELECT innercode stock_innercode,  info_date info_date_all,first_industry industry
          FROM stock_industry  where  standard ={}
          group by innercode,industry,info_date 
                  """.format(standard)
    datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return datas




def get_stock_industry_standard_min(stock_code):
    query = """
              SELECT first_industry industry
          FROM stock_industry t where  secucode ='{}' and standard =38
          order by info_date
                  """.format(stock_code)
    datas = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['industry'].tolist()[0]
    return datas

