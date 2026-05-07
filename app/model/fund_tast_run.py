import pandas as pd
import datetime as dt
from app.utils import *
from app.common.log import logger
from app.model.fund_indicators_calculator import calculate_fund_indicators_hist_time, calculate_fund_hist_indicator_mean_hist_time




def run():
    logger.info("========= start ==============")

    logger.info("exec calculate_fund_indicators_hist_time start")
    a = calculate_fund_indicators_hist_time("test", "calculate_fund_indicators_hist_time")
    logger.info(a)
    logger.info("exec calculate_fund_indicators_hist_time finish")

    logger.info("exec calculate_fund_hist_indicator_mean_hist_time start")
    b = calculate_fund_hist_indicator_mean_hist_time("test", "calculate_fund_hist_indicator_mean_hist_time")
    logger.info(b)
    logger.info("exec calculate_fund_hist_indicator_mean_hist_time finish")

    logger.info("========= end ==============")




