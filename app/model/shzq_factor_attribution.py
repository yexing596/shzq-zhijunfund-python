import pandas as pd
import numpy as np
import datetime as dt
from functools import reduce
from dateutil.relativedelta import relativedelta
from app.utils import *
from app.common.log import logger


def get_shzq_factor_exposures_by_dates(start, end):
    try:
        query = """
        select InnerCode innercode, TradingDay end_date, ReturnRatio stock_return, Beta beta, Volatility residual_vol, Momentum momentum,
        Leverage leverage, Liquidity liquidity, MarketValue size, SReturn earnings_yield, GrowthRate growth, 
        PriceRatio book_to_price, MiddleMarketValue non_linear_size, SW_YH ind_0, SW_FDC ind_1, SW_YYSW ind_2, 
        SW_GYSY ind_3, SW_ZH ind_4, SW_JXSB ind_5, SW_JZZS ind_6, SW_JZCL ind_7, SW_JYDQ ind_8, SW_QC ind_9, 
        SW_SPYL ind_10, SW_DZ ind_11, SW_JSJ ind_12, SW_JTYS ind_13, SW_QGZZ ind_14, SW_TX ind_15, SW_SHFW ind_16, 
        SW_CM ind_17, SW_NLMY ind_18, SW_SMLS ind_19, SW_JCHG ind_20, SW_YSJS ind_21, SW_FYJR ind_22, SW_DLSB ind_23, 
        SW_GFJG ind_24, SW_MT ind_25, SW_FZFS ind_26, SW_GT ind_27, SW_SYSH ind_28, SW_HB ind_29, SW_MRHL ind_30
        from SHZQ_StockFactorValueS 
        where TradingDay >= '%s'
        and TradingDay <= '%s'
        """ % (start, end)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_shzq_factor_returns_by_dates(start, end):
    try:
        query = """
        select TradingDay, FactorID, FactorGrowthRate
        from SHZQ_StockFactorGrowthRate
        where TradingDay >= '%s'
        and TradingDay <= '%s'
        """ % (start, end)
        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_stock_secucodes(innercodes):
    try:
        query = """
        select InnerCode innercode, SecuCode secucode
        from SecuMain
        where InnerCode in %s 
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def sync_shzq_stock_factor_exposures(init=False):
    if init:
        start_date = pd.to_datetime('2014-01-01')
        end_date = pd.to_datetime(dt.date.today())
        start_dates = pd.date_range(pd.to_datetime(start_date),
                                  pd.to_datetime(end_date) + pd.offsets.QuarterEnd(1), freq='QS')
        end_dates = pd.date_range(pd.to_datetime(start_date),
                      pd.to_datetime(end_date) + pd.offsets.QuarterEnd(1), freq='Q')
        for i in np.arange(len(start_dates)):
            start = start_dates[i]
            end = end_dates[i]
            logger.info('%s to %s' % (start, end))
            factor_exposures = get_shzq_factor_exposures_by_dates(start, end)
            factor_exposures = factor_exposures.replace({-9999: np.nan})
            stock_innercodes = factor_exposures['innercode'].unique().tolist()
            stock_secucodes = get_stock_secucodes(stock_innercodes)
            factor_exposures = factor_exposures.merge(stock_secucodes, on='innercode', how='left')
            DbHandleUtil.save('stock_factor_exposures', factor_exposures, 'zhijunfund')
    else:

        end = pd.to_datetime(dt.date.today())
        start = pd.to_datetime(end) - pd.offsets.QuarterEnd(1)
        logger.info('%s to %s' % (start, end))
        factor_exposures = get_shzq_factor_exposures_by_dates(start, end)
        factor_exposures = factor_exposures.replace({-9999: np.nan})
        stock_innercodes = factor_exposures['innercode'].unique().tolist()
        if len(stock_innercodes) > 0:
            stock_secucodes = get_stock_secucodes(stock_innercodes)
            factor_exposures = factor_exposures.merge(stock_secucodes, on='innercode', how='left')
            DbHandleUtil.save('stock_factor_exposures', factor_exposures, 'zhijunfund')

# def get_factor_exposures(start, end, codes, factor_list):
#     try:
#         query = """
#         SELECT InnerCode, TradingDay, country, Beta beta, Momentum momentum, size, earnings_yield,
#         Volatility residual_vol, growth, book_to_price, leverage, liquidity, non_linear_size,
#         ind_0, ind_1, ind_2, ind_3, ind_4, ind_5, ind_6, ind_7, ind_8, ind_9,
#         ind_10, ind_11, ind_12, ind_13, ind_14, ind_15, ind_16, ind_17, ind_18,
#         ind_19, ind_20, ind_21, ind_22, ind_23, ind_24, ind_25, ind_26, ind_27
#         FROM FM_FactorExposure
#         WHERE TradingDay >= '%s'
#         AND TradingDay <= '%s'
#         AND SecuCode in %s
#         """ % (start, end, str(tuple(codes)).replace(',)', ')'))
#         factor_exposures = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

if __name__ == '__main__':
    request_id = '1111'
    type = '2222'
    # df = sync_shzq_stock_factor_exposures(init=True)
