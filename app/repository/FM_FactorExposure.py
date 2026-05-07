import pandas as pd
from app.utils import *

def get_factor_exposures(start, end, codes, factor_list):

    try:
        query = """
        SELECT SecuCode, TradingDay, country, beta, momentum, size, earnings_yield, 
        residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size,
        ind_0, ind_1, ind_2, ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9, 
        ind_10, ind_11, ind_12, ind_13, ind_14, ind_15, ind_16, ind_17, ind_18, 
        ind_19, ind_20, ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27        
        FROM FM_FactorExposure
        WHERE TradingDay >= '%s'
        AND TradingDay <= '%s'
        AND SecuCode in %s
        """ % (start, end, str(tuple(codes)).replace(',)', ')'))
        factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        factor_exposures = factor_exposures.sort_values(by='SecuCode')
        factor_exposures[factor_list] = factor_exposures[factor_list].astype('float')
        return factor_exposures
    finally:
        pass


def get_factor_exposure_range(start_date, end_date):

    query = """
    select max(beta) beta, max(momentum) momentum, max(size) size, max(earnings_yield) earnings_yield,
    max(residual_vol) residual_vol, max(growth) growth, max(book_to_price) book_to_price,
    max(leverage) leverage, max(liquidity) liquidity, max(non_linear_size) non_linear_size
    from FM_FactorExposure
    WHERE TradingDay >= '%s'
    AND TradingDay <= '%s'
    """ % (start_date, end_date)

    factor_exposure_range = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return factor_exposure_range


def get_factor_exposures_by_date(date, factor_list):
    try:
        query = """
            SELECT SecuCode, TradingDay, country, beta, momentum, size, earnings_yield, 
            residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size,
            ind_0, ind_1, ind_2, ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9, 
            ind_10, ind_11, ind_12, ind_13, ind_14, ind_15, ind_16, ind_17, ind_18, 
            ind_19, ind_20, ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27        
            FROM FM_FactorExposure
            WHERE TradingDay = '%s'
        """ % (date)
        factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        factor_exposures = factor_exposures.sort_values(by='SecuCode')
        factor_exposures[factor_list] = factor_exposures[factor_list].astype('float')
        return factor_exposures
    finally:
        pass
