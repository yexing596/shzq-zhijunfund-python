from app.common.log import logger
from app.model.calculate_fund_mean_return_by_label import calculate_fund_mean_return_by_label
from app.model.fund_indicators_calculator import calculate_fund_indicator_mean, calculate_fund_return_risk_rank, \
    calculate_fund_indicators_new
from app.model.fund_indicators_calculator_priv import calculate_fund_indicators_priv, \
    calculate_fund_index_indicators_priv
from app.model.fund_ret_calculator_priv import calculate_funds_period_return_priv_update, \
    calculate_funds_period_return_priv_month_update, calculate_funds_period_return_priv_quarter_update, \
    calculate_funds_period_return_priv_year_update, calculate_funds_period_return_priv_update_batch, \
    calculate_funds_period_return_priv_month_update_batch, calculate_funds_period_return_priv_quarter_update_batch, \
    calculate_funds_period_return_priv_year_update_batch, calculate_funds_period_return_priv_dx, \
    calculate_funds_period_return_priv_pj, calculate_funds_nav_priv_pj,calculate_funds_nav_priv_dx
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from datetime import datetime
from app.utils.SendMailUtil import SendMailUtil
import traceback
import uuid
import sys

def calculate_funds_period_return_priv_task(start_date=None,end_date=None):
    task_id = uuid.uuid1()
    type = "calculate_funds_period_return_priv"
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().insert(task_id=task_id, task_name=type, task_type=2,
                                      params=None, start_time=datetime.now(),
                                      end_time=None, status=0, rows=None, create_user=None, update_user=None,
                                      uuid=None, parent_task_id=None, level=None)

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_pj" % task_id)
        result = calculate_funds_nav_priv_pj(task_id, "calculate_funds_period_return_priv_pj")
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_pj finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_pj" % task_id)
        result = calculate_funds_period_return_priv_pj(task_id, "calculate_funds_period_return_priv_pj")
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_pj finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_update" % task_id)
        #result = calculate_funds_period_return_priv_update_batch(task_id, "calculate_funds_period_return_priv_update",start_date,end_date)
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_update finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_month_update" % task_id)
        #result = calculate_funds_period_return_priv_month_update_batch(task_id, "calculate_funds_period_return_priv_month_update",start_date,end_date)
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_month_update finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_quarter_update" % task_id)
        #result = calculate_funds_period_return_priv_quarter_update_batch(task_id, "calculate_funds_period_return_priv_quarter_update",start_date,end_date)
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_quarter_update finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_year_update" % task_id)
        #result = calculate_funds_period_return_priv_year_update_batch(task_id, "calculate_funds_period_return_priv_year_update",start_date,end_date)
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_year_update finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_pj" % task_id)
        result = calculate_funds_nav_priv_dx(task_id, "calculate_funds_period_return_priv_pj")
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_pj finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return_priv_dx" % task_id)
        result = calculate_funds_period_return_priv_dx(task_id, "calculate_funds_period_return_priv_dx")
        logger.info("[taskId:%s]exec calculate_funds_period_return_priv_dx finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.exception('[taskId:%s]start exec calculate_funds_period_return_priv, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
        SendMailUtil.send_mail(task_id, "calculate_funds_period_return_priv", error_msg)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_funds_period_return_priv.task",
                                     log_info="exec calculate_funds_period_return_priv",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

def calculate_fund_indicators_priv_task(edate=None):
    task_id = uuid.uuid1()
    type = "calculate_fund_indicators_priv"
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().insert(task_id=task_id, task_name=type, task_type=2,
                                      params=None, start_time=datetime.now(),
                                      end_time=None, status=0, rows=None, create_user=None, update_user=None,
                                      uuid=None, parent_task_id=None, level=None)

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)


        logger.info("[taskId:%s]start exec calculate_fund_indicators_priv" % task_id)
        result = calculate_fund_indicators_priv(task_id, "calculate_fund_indicators_priv",edate)
        logger.info("[taskId:%s]exec calculate_fund_indicators_priv finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.exception('[taskId:%s]start exec calculate_fund_indicators_priv, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators_priv", error_msg)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators_priv.task",
                                     log_info="exec calculate_fund_indicators_priv",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


def calculate_fund_index_indicators_priv_task(edate=None):
    task_id = uuid.uuid1()
    type = "calculate_fund_index_indicators_priv"
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().insert(task_id=task_id, task_name=type, task_type=2,
                                      params=None, start_time=datetime.now(),
                                      end_time=None, status=0, rows=None, create_user=None, update_user=None,
                                      uuid=None, parent_task_id=None, level=None)

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_fund_index_indicators_priv" % task_id)
        result = calculate_fund_index_indicators_priv(task_id, "calculate_fund_index_indicators_priv",edate)
        logger.info("[taskId:%s]exec calculate_fund_index_indicators_priv finish, result:%s" % (task_id, result))


        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.exception('[taskId:%s]start exec calculate_fund_indicators_priv, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators_priv", error_msg)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators_priv.task",
                                     log_info="exec calculate_fund_indicators_priv",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

if __name__ == '__main__':

    arguments = sys.argv
    status = '0'
    start_date = None
    end_date = None
    edate = None
    index_date = None
    if len(arguments) > 1:
        status = arguments[1]
    if len(arguments) > 2:
        start_date = arguments[2]
    if len(arguments) > 3:
        end_date = arguments[3]
    if len(arguments) > 4:
        edate = arguments[4]
    if len(arguments) > 5:
        index_date = arguments[5]

    if status in ['0', '1']:
        logger.info("开始任务-calculate_funds_period_return_priv_task")
        calculate_funds_period_return_priv_task(start_date, end_date)
        logger.info("完成任务-calculate_funds_period_return_priv_task")

    if status in ['0', '2']:
        logger.info("开始任务-calculate_fund_indicators_priv_task")
        calculate_fund_indicators_priv_task(edate)
        logger.info("完成任务-calculate_fund_indicators_priv_task")

    if status in ['0', '3']:
        logger.info("开始任务-calculate_fund_index_indicators_priv_task")
        calculate_fund_index_indicators_priv_task(index_date)
        logger.info("完成任务-calculate_fund_index_indicators_priv_task")

