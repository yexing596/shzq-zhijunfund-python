import pandas as pd
from app.utils import *

def get_index_factor_exposure_and_residual(index_code, start, end, factor_list):

    try:
        query = """
        SELECT TradingDay, country, beta, momentum, size, earnings_yield, residual_vol, 
        growth, book_to_price, leverage, liquidity, non_linear_size, ind_0, ind_1, ind_2, 
        ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9, ind_10, ind_11, ind_12, ind_13, 
        ind_14, ind_15, ind_16, ind_17, ind_18, ind_19, ind_20, ind_21, ind_22, ind_23, 
        ind_24, ind_25, ind_26, ind_27, residual 
        FROM FM_index_factor_exposure
        WHERE SecuCode = '%s'
        AND TradingDay >= '%s'
        AND TradingDay <= '%s'       
        """ % (index_code, start, end)
        index_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        index_factor_exposure[factor_list] = index_factor_exposure[factor_list].astype('float')
        index_factor_exposure = index_factor_exposure.sort_values(by='TradingDay')
        return index_factor_exposure
    finally:
        pass