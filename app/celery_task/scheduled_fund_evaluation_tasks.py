#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/11 2:18 下午  
# @author: ctp
import traceback
from datetime import datetime

from celery.signals import task_postrun

from app.base import *
from app.extensions import celery, db
from app.model import fund_evaluation
# from app.model.fund_manager_scenario_stats import ManagerScenarioAnalysis
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
from app.utils.SendMailUtil import SendMailUtil


@celery.task(bind=True)
def get_interval_return_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_interval_return_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_interval_return_rank  " % task_id)
        result = fund_evaluation.get_interval_return_rank()
        logger.info("[taskId:%s]exec get_interval_return_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_interval_return_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_interval_return_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_interval_return_rank",
                                     log_info="exec get_interval_return_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_sharpe_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_sharpe_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_sharpe_rank  " % task_id)
        result = fund_evaluation.get_sharpe_rank()
        logger.info("[taskId:%s]exec get_sharpe_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_sharpe_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_sharpe_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_sharpe_rank",
                                     log_info="exec get_sharpe_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_maxretrace_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_maxretrace_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_maxretrace_rank  " % task_id)
        result = fund_evaluation.get_maxretrace_rank()
        logger.info("[taskId:%s]exec get_maxretrace_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_maxretrace_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_maxretrace_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_maxretrace_rank",
                                     log_info="exec get_maxretrace_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_volatility_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_volatility_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_volatility_rank  " % task_id)
        result = fund_evaluation.get_volatility_rank()
        logger.info("[taskId:%s]exec get_volatility_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_volatility_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_volatility_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_volatility_rank",
                                     log_info="exec get_volatility_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def monthly_distribution_stability_all_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec monthly_distribution_stability_all  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec monthly_distribution_stability_all  " % task_id)
        result = fund_evaluation.monthly_distribution_stability_all()
        logger.info("[taskId:%s]exec monthly_distribution_stability_all finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "monthly_distribution_stability_all", error_msg)
        logger.exception('[taskId:%s]start exec monthly_distribution_stability_all,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="monthly_distribution_stability_all",
                                     log_info="exec monthly_distribution_stability_all",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_volatility_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_volatility_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_volatility_rank  " % task_id)
        result = fund_evaluation.get_volatility_rank()
        logger.info("[taskId:%s]exec get_volatility_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_volatility_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_volatility_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_volatility_rank",
                                     log_info="exec get_volatility_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_return_probability_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_return_probability_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_return_probability_rank  " % task_id)
        result = fund_evaluation.get_return_probability_rank()
        logger.info("[taskId:%s]exec get_return_probability_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_return_probability_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_return_probability_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_return_probability_rank",
                                     log_info="exec get_return_probability_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def get_manager_information_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec get_manager_information  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec get_manager_information  " % task_id)
        result = fund_evaluation.get_manager_information()
        logger.info("[taskId:%s]exec get_manager_information finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_manager_information", error_msg)
        logger.exception('[taskId:%s]start exec get_manager_information,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="get_manager_information",
                                     log_info="exec get_manager_information",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_asset_stability_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_asset_stability_rank  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_asset_stability_rank  " % task_id)
        result = fund_evaluation.fund_asset_stability_rank()
        logger.info("[taskId:%s]exec fund_asset_stability_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_asset_stability_rank", error_msg)
        logger.exception('[taskId:%s]start exec fund_asset_stability_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_asset_stability_rank",
                                     log_info="exec fund_asset_stability_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_allocation_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec cal_allocation_return  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec cal_allocation_return  " % task_id)
        result = fund_evaluation.cal_allocation_return()
        logger.info("[taskId:%s]exec cal_allocation_return finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_allocation_return", error_msg)
        logger.exception('[taskId:%s]start exec cal_allocation_return,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_allocation_return",
                                     log_info="exec cal_allocation_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_allocation_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec cal_allocation_return  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec cal_allocation_return  " % task_id)
        result = fund_evaluation.cal_allocation_return()
        logger.info("[taskId:%s]exec cal_allocation_return finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_allocation_return", error_msg)
        logger.exception('[taskId:%s]start exec cal_allocation_return,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_allocation_return",
                                     log_info="exec cal_allocation_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_industry_timing_growth_rate_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec cal_industry_timing_growth_rate  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec cal_industry_timing_growth_rate  " % task_id)
        result = fund_evaluation.cal_industry_timing_growth_rate()
        logger.info("[taskId:%s]exec cal_industry_timing_growth_rate finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_industry_timing_growth_rate", error_msg)
        logger.exception('[taskId:%s]start exec cal_industry_timing_growth_rate,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_industry_timing_growth_rate",
                                     log_info="exec cal_industry_timing_growth_rate",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@task_postrun.connect
def close_session(*args, **kwargs):
    # Flask SQLAlchemy will automatically create new sessions for you from
    # a scoped session factory, given that we are maintaining the same app
    # context, this ensures tasks have a fresh session (e.g. session errors
    # won't propagate across tasks)
    db.session.remove()