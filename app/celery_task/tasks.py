#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/11 2:18 下午  
# @author: ctp


import os
from flask import current_app

from app.celery_task import celery
from app.common.log import logger


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
from app.model import calculate_fund_historical_factor_exposures, calculate_fund_historical_key_factor_exposures, \
    all_stocks_style_history, fund_company_info


@celery.task(bind=True)
def apptask(self):
    logger.info(current_app.config)
    logger.info("==============%s " % current_app.config["SQLALCHEMY_DATABASE_URI"])
    logger.info("++++++++++++++%s " % os.getenv("DATABASE_URL"))
    try:
        logger.info("exec calculate_fund_historical_key_factor_exposures")
        calculate_fund_historical_key_factor_exposures('','')
        logger.info("exec calculate_fund_historical_key_factor_exposures success")

        logger.info("exec calculate_fund_historical_factor_exposures")
        calculate_fund_historical_factor_exposures('','')
        logger.info("exec calculate_fund_historical_factor_exposures success")


    except Exception as e:
        logger.exception("exec calculate_fund_historical_key_factor_exposures error")
    return 'success'


@celery.task(bind=True)
def calculate_fund_historical_factor_exposures_task(self):
    try:
        logger.info("exec calculate_fund_historical_factor_exposures")
        calculate_fund_historical_factor_exposures('','')
        logger.info("exec calculate_fund_historical_factor_exposures success")
    except Exception as e:
        logger.exception("exec calculate_fund_historical_factor_exposures error")
    return 'success'


@celery.task(bind=True)
def all_stocks_style_history_task(self):
    try:
        logger.info("exec all_stocks_style_history")
        all_stocks_style_history.save_data()
        logger.info("exec all_stocks_style_history success")
    except Exception as e:
        logger.exception("exec all_stocks_style_history error")
    return 'success'


@celery.task(bind=True)
def update_fund_company_info_task(self):
    try:
        logger.info("exec update_fund_company_info")
        fund_company_info.update_fund_company_info("111", "update_fund_company_info")
        logger.info("exec update_fund_company_info success")
    except Exception as e:
        logger.exception("exec update_fund_company_info_task error")
    return 'success'
