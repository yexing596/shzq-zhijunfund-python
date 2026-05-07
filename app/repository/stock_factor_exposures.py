import pandas as pd
from app.utils import *


def get_factor_exposure_without_fill_by_period(start_date, end_date, factor_list):

    try:
        query = """
        SELECT secucode stock_code, end_date, beta, momentum, size, earnings_yield, 
        residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size,
        ind_0, ind_1, ind_2, ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9, 
        ind_10, ind_11, ind_12, ind_13, ind_14, ind_15, ind_16, ind_17, ind_18, 
        ind_19, ind_20, ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27,
        ind_28, ind_29, ind_30        
        FROM stock_factor_exposures
        WHERE end_date >= '%s'
        AND end_date <= '%s'
        """ % (start_date, end_date)
        factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        factor_exposures = factor_exposures.sort_values(by='stock_code')
        factor_exposures[factor_list] = factor_exposures[factor_list].astype('float')
        return factor_exposures
    finally:
        pass


def get_max_stock_factor_exposures(start_date, end_date):
    try:
        query = """
        select max(beta) beta, max(momentum) momentum, max(size) size, max(earnings_yield) earnings_yield,
        max(residual_vol) residual_vol, max(growth) growth, max(book_to_price) book_to_price,
        max(leverage) leverage, max(liquidity) liquidity, max(non_linear_size) non_linear_size,
        max(ind_0) ind_0, max(ind_1) ind_1, max(ind_2) ind_2, max(ind_3) ind_3, max(ind_4) ind_4,
        max(ind_5) ind_5, max(ind_6) ind_6, max(ind_7) ind_7, max(ind_8) ind_8, max(ind_9) ind_9,
        max(ind_10) ind_10, max(ind_11) ind_11, max(ind_12) ind_12, max(ind_13) ind_13, max(ind_14) ind_14,
        max(ind_15) ind_15, max(ind_16) ind_16, max(ind_17) ind_17, max(ind_18) ind_18, max(ind_19) ind_19,
        max(ind_20) ind_20, max(ind_21) ind_21, max(ind_22) ind_22, max(ind_23) ind_23, max(ind_24) ind_24,
        max(ind_25) ind_25, max(ind_26) ind_26, max(ind_27) ind_27, max(ind_28) ind_28, max(ind_29) ind_29,
        max(ind_30) ind_30
        from stock_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        max_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return max_factor_exposure
    finally:
        pass


def get_min_stock_factor_exposures(start_date, end_date):
    try:
        query = """
        select min(beta) beta, min(momentum) momentum, min(size) size, min(earnings_yield) earnings_yield,
        min(residual_vol) residual_vol, min(growth) growth, min(book_to_price) book_to_price,
        min(leverage) leverage, min(liquidity) liquidity, min(non_linear_size) non_linear_size,
        min(ind_0) ind_0, min(ind_1) ind_1, min(ind_2) ind_2, min(ind_3) ind_3, min(ind_4) ind_4,
        min(ind_5) ind_5, min(ind_6) ind_6, min(ind_7) ind_7, min(ind_8) ind_8, min(ind_9) ind_9,
        min(ind_10) ind_10, min(ind_11) ind_11, min(ind_12) ind_12, min(ind_13) ind_13, min(ind_14) ind_14,
        min(ind_15) ind_15, min(ind_16) ind_16, min(ind_17) ind_17, min(ind_18) ind_18, min(ind_19) ind_19,
        min(ind_20) ind_20, min(ind_21) ind_21, min(ind_22) ind_22, min(ind_23) ind_23, min(ind_24) ind_24,
        min(ind_25) ind_25, min(ind_26) ind_26, min(ind_27) ind_27, min(ind_28) ind_28, min(ind_29) ind_29,
        min(ind_30) ind_30
        from stock_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        min_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return min_factor_exposure
    finally:
        pass


def get_mean_stock_factor_exposures_by_date(date):
    try:
        query = """
        select avg(beta) beta, avg(momentum) momentum, avg(size) size, avg(earnings_yield) earnings_yield,
        avg(residual_vol) residual_vol, avg(growth) growth, avg(book_to_price) book_to_price,
        avg(leverage) leverage, avg(liquidity) liquidity, avg(non_linear_size) non_linear_size,
        avg(ind_0) ind_0, avg(ind_1) ind_1, avg(ind_2) ind_2, avg(ind_3) ind_3, avg(ind_4) ind_4,
        avg(ind_5) ind_5, avg(ind_6) ind_6, avg(ind_7) ind_7, avg(ind_8) ind_8, avg(ind_9) ind_9,
        avg(ind_10) ind_10, avg(ind_11) ind_11, avg(ind_12) ind_12, avg(ind_13) ind_13, avg(ind_14) ind_14,
        avg(ind_15) ind_15, avg(ind_16) ind_16, avg(ind_17) ind_17, avg(ind_18) ind_18, avg(ind_19) ind_19,
        avg(ind_20) ind_20, avg(ind_21) ind_21, avg(ind_22) ind_22, avg(ind_23) ind_23, avg(ind_24) ind_24,
        avg(ind_25) ind_25, avg(ind_26) ind_26, avg(ind_27) ind_27, avg(ind_28) ind_28, avg(ind_29) ind_29,
        avg(ind_30) ind_30
        from stock_factor_exposures
        where end_date = '%s'
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_stock_factor_exposures_by_date(end_date):
    try:
        query = """
        SELECT secucode stock_code, beta, momentum, size, earnings_yield, 
        residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size,
        ind_0, ind_1, ind_2, ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9, 
        ind_10, ind_11, ind_12, ind_13, ind_14, ind_15, ind_16, ind_17, ind_18, 
        ind_19, ind_20, ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27,
        ind_28, ind_29, ind_30        
        FROM stock_factor_exposures
        where end_date = (select end_date from stock_factor_exposures
        where end_date <= '{date}' order by end_date desc limit 1)
        """.format(date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_stock_factor_exposures(end_date):
    try:
        query = """
        SELECT secucode, beta, momentum, size, earnings_yield, 
        residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size
        FROM stock_factor_exposures
        where end_date = '{date}'
        """.format(date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass