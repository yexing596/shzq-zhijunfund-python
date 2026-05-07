from app.common.log import logger
from app.model.calculate_fund_mean_return_by_label import calculate_fund_mean_return_by_label_test
from app.model.fund_indicators_calculator import calculate_fund_indicators_new_test, calculate_fund_indicator_mean_test, \
    calculate_fund_return_risk_rank_test
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from datetime import datetime
from app.utils.SendMailUtil import SendMailUtil
import traceback
import uuid

def calculate_fund_indicators_new_test_task():
    task_id = uuid.uuid1()
    type = "calculate_fund_indicators_new_test"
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

        logger.info("[taskId:%s]start exec calculate_fund_mean_return_by_label" % task_id)
        result = calculate_fund_mean_return_by_label_test(task_id,"calculate_fund_mean_return_by_label")
        logger.info("[taskId:%s]exec calculate_fund_mean_return_by_label finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicators_new" % task_id)
        result = calculate_fund_indicators_new_test(task_id, "calculate_fund_indicators_new")
        logger.info("[taskId:%s]exec calculate_fund_indicators_new finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
        result = calculate_fund_indicator_mean_test(task_id, "calculate_fund_indicator_mean")
        logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
        result = calculate_fund_return_risk_rank_test(task_id, "calculate_fund_return_risk_rank")
        logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.exception('[taskId:%s]start exec calculate_fund_indicators_new_test, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators_new_test", error_msg)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators_new_test.task",
                                     log_info="exec calculate_fund_indicators_new_test",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



if __name__ == '__main__':

    print("开始任务-calculate_fund_indicators_new_test")
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    calculate_fund_indicators_new_test_task()

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成-calculate_fund_indicators_new_test!!!!")
