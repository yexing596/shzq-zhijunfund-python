import pandas as pd
from app.utils import *
from app.common.log import logger
def get_last_fund_factor_date():
    try:
        query = """
        select max(end_date) end_date
        from fund_factor_exposures
        """
        last_factor_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        last_factor_date = last_factor_date['end_date'].iloc[0]
        return last_factor_date
    finally:
        pass


def get_historical_fund_factor_exposures(fund_maincode, start_date, end_date):

    try:
        query = """
        select *
        from fund_factor_exposures
        where maincode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        """ % (fund_maincode, start_date, end_date)
        hist_factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        hist_factor_exposures = hist_factor_exposures.sort_values(by='end_date')
        return hist_factor_exposures
    finally:
        pass


def get_latest_fund_factor_exposures(fund_maincode, date):
    try:
        query = """
        select *
        from fund_factor_exposures
        where maincode = '%s'
        and end_date >= '%s'
        order by end_date desc
        limit 1
        """ % (fund_maincode, date)
        latest_factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return latest_factor_exposures
    finally:
        pass


def get_last_fund_factor_exposures(fund_maincode, start_date, end_date):
    try:
        query = """
        select *
        from fund_factor_exposures
        where maincode = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date desc
        limit 1
        """ % (fund_maincode, start_date, end_date)
        last_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return last_factor_exposure
    finally:
        pass


def get_max_fund_factor_exposures(start_date, end_date):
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
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        max_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return max_factor_exposure
    finally:
        pass


def get_max_fund_factor_exposure(start_date, end_date):
    try:
        query = """
        select third_class_type, max(beta) beta, max(momentum) momentum, max(size) size, max(earnings_yield) earnings_yield,
        max(residual_vol) residual_vol, max(growth) growth, max(book_to_price) book_to_price,
        max(leverage) leverage, max(liquidity) liquidity, max(non_linear_size) non_linear_size,
        max(ind_0) ind_0, max(ind_1) ind_1, max(ind_2) ind_2, max(ind_3) ind_3, max(ind_4) ind_4,
        max(ind_5) ind_5, max(ind_6) ind_6, max(ind_7) ind_7, max(ind_8) ind_8, max(ind_9) ind_9,
        max(ind_10) ind_10, max(ind_11) ind_11, max(ind_12) ind_12, max(ind_13) ind_13, max(ind_14) ind_14,
        max(ind_15) ind_15, max(ind_16) ind_16, max(ind_17) ind_17, max(ind_18) ind_18, max(ind_19) ind_19,
        max(ind_20) ind_20, max(ind_21) ind_21, max(ind_22) ind_22, max(ind_23) ind_23, max(ind_24) ind_24,
        max(ind_25) ind_25, max(ind_26) ind_26, max(ind_27) ind_27, max(ind_28) ind_28, max(ind_29) ind_29,
        max(ind_30) ind_30
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        group by third_class_type
        """ % (start_date, end_date)
        max_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return max_factor_exposure
    finally:
        pass

def get_min_fund_factor_exposures(start_date, end_date):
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
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        min_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return min_factor_exposure
    finally:
        pass


def get_min_fund_factor_exposure(start_date, end_date):
    try:
        query = """
        select third_class_type, min(beta) beta, min(momentum) momentum, min(size) size, min(earnings_yield) earnings_yield,
        min(residual_vol) residual_vol, min(growth) growth, min(book_to_price) book_to_price,
        min(leverage) leverage, min(liquidity) liquidity, min(non_linear_size) non_linear_size,
        min(ind_0) ind_0, min(ind_1) ind_1, min(ind_2) ind_2, min(ind_3) ind_3, min(ind_4) ind_4,
        min(ind_5) ind_5, min(ind_6) ind_6, min(ind_7) ind_7, min(ind_8) ind_8, min(ind_9) ind_9,
        min(ind_10) ind_10, min(ind_11) ind_11, min(ind_12) ind_12, min(ind_13) ind_13, min(ind_14) ind_14,
        min(ind_15) ind_15, min(ind_16) ind_16, min(ind_17) ind_17, min(ind_18) ind_18, min(ind_19) ind_19,
        min(ind_20) ind_20, min(ind_21) ind_21, min(ind_22) ind_22, min(ind_23) ind_23, min(ind_24) ind_24,
        min(ind_25) ind_25, min(ind_26) ind_26, min(ind_27) ind_27, min(ind_28) ind_28, min(ind_29) ind_29,
        min(ind_30) ind_30
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        group by third_class_type
        """ % (start_date, end_date)
        min_factor_exposure = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return min_factor_exposure
    finally:
        pass


def get_fund_factor_exposures_by_type(fund_type, date):
    try:
        query = """
        select maincode, beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from fund_factor_exposures
        where end_date = '%s'
        and third_class_type = '%s'
        """ % (date, fund_type)
        fund_factor_exposures_by_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_factor_exposures_by_type
    finally:
        pass


def get_fund_factor_exposures_by_type_and_date(fund_type, date):
    try:
        query = """
        select maincode, beta, momentum, size, earnings_yield, residual_vol, growth, 
        book_to_price, leverage, liquidity, non_linear_size
        from fund_factor_exposures
        where end_date <= '%s'
        and third_class_type = '%s'
        order by end_date desc
        limit 1
        """ % (date, fund_type)
        fund_factor_exposures_by_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_factor_exposures_by_type
    finally:
        pass


def get_fund_factor_exposures_by_period(fund_maincode, start_date, end_date):

    try:
        query = """
        select end_date, beta, momentum, size, earnings_yield,
               residual_vol, growth, book_to_price, leverage, liquidity,
               non_linear_size, ind_0, ind_1, ind_2, ind_3, ind_4, ind_5,
               ind_6, ind_7, ind_8, ind_9, ind_10, ind_11, ind_12, ind_13,
               ind_14, ind_15, ind_16, ind_17, ind_18, ind_19, ind_20,
               ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27, 
               ind_28, ind_29, ind_30
        from fund_factor_exposures
        where maincode = '%s'
        and end_date > '%s'
        and end_date <= '%s'
        """ % (fund_maincode, start_date, end_date)
        factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        factor_exposures = factor_exposures.sort_values(by='end_date')
        return factor_exposures
    finally:
        pass


def get_fund_factor_exposures_by_dates(start_date, end_date):

    try:
        query = """
        select maincode, end_date, beta, momentum, size, earnings_yield,
               residual_vol, growth, book_to_price, leverage, liquidity,
               non_linear_size, ind_0, ind_1, ind_2, ind_3, ind_4, ind_5,
               ind_6, ind_7, ind_8, ind_9, ind_10, ind_11, ind_12, ind_13,
               ind_14, ind_15, ind_16, ind_17, ind_18, ind_19, ind_20,
               ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27, 
               ind_28, ind_29, ind_30
        from fund_factor_exposures
        where end_date >= '%s'
        and end_date <= '%s'
        """ % (start_date, end_date)
        factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        factor_exposures = factor_exposures.sort_values(by=['end_date', 'maincode'])
        return factor_exposures
    finally:
        pass


def get_mean_fund_factor_exposures_by_date(date):
    try:
        query = """
        select third_class_type value_type, avg(beta) beta, avg(momentum) momentum, avg(size) size, avg(earnings_yield) earnings_yield,
        avg(residual_vol) residual_vol, avg(growth) growth, avg(book_to_price) book_to_price,
        avg(leverage) leverage, avg(liquidity) liquidity, avg(non_linear_size) non_linear_size,
        avg(ind_0) ind_0, avg(ind_1) ind_1, avg(ind_2) ind_2, avg(ind_3) ind_3, avg(ind_4) ind_4,
        avg(ind_5) ind_5, avg(ind_6) ind_6, avg(ind_7) ind_7, avg(ind_8) ind_8, avg(ind_9) ind_9,
        avg(ind_10) ind_10, avg(ind_11) ind_11, avg(ind_12) ind_12, avg(ind_13) ind_13, avg(ind_14) ind_14,
        avg(ind_15) ind_15, avg(ind_16) ind_16, avg(ind_17) ind_17, avg(ind_18) ind_18, avg(ind_19) ind_19,
        avg(ind_20) ind_20, avg(ind_21) ind_21, avg(ind_22) ind_22, avg(ind_23) ind_23, avg(ind_24) ind_24,
        avg(ind_25) ind_25, avg(ind_26) ind_26, avg(ind_27) ind_27, avg(ind_28) ind_28, avg(ind_29) ind_29,
        avg(ind_30) ind_30
        from fund_factor_exposures
        where end_date = '%s'
        group by third_class_type
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_mean_fund_factor_exposure_by_date(date):
    try:
        query = """
        select third_class_type, avg(beta) beta, avg(momentum) momentum, avg(size) size, avg(earnings_yield) earnings_yield,
        avg(residual_vol) residual_vol, avg(growth) growth, avg(book_to_price) book_to_price,
        avg(leverage) leverage, avg(liquidity) liquidity, avg(non_linear_size) non_linear_size,
        avg(ind_0) ind_0, avg(ind_1) ind_1, avg(ind_2) ind_2, avg(ind_3) ind_3, avg(ind_4) ind_4,
        avg(ind_5) ind_5, avg(ind_6) ind_6, avg(ind_7) ind_7, avg(ind_8) ind_8, avg(ind_9) ind_9,
        avg(ind_10) ind_10, avg(ind_11) ind_11, avg(ind_12) ind_12, avg(ind_13) ind_13, avg(ind_14) ind_14,
        avg(ind_15) ind_15, avg(ind_16) ind_16, avg(ind_17) ind_17, avg(ind_18) ind_18, avg(ind_19) ind_19,
        avg(ind_20) ind_20, avg(ind_21) ind_21, avg(ind_22) ind_22, avg(ind_23) ind_23, avg(ind_24) ind_24,
        avg(ind_25) ind_25, avg(ind_26) ind_26, avg(ind_27) ind_27, avg(ind_28) ind_28, avg(ind_29) ind_29,
        avg(ind_30) ind_30
        from fund_factor_exposures
        where end_date = '%s'
        group by third_class_type
        """ % (date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass