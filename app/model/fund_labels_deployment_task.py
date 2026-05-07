from app.common.log import logger
from app.model.fund_labels_deployment import sync_fund_hist_labels, sync_fund_label_category, sync_fund_labels
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from datetime import datetime
from app.utils.SendMailUtil import SendMailUtil
import traceback
import uuid

def fund_labels_deployment_task():
    task_id = uuid.uuid1()
    type = "fund_labels_deployment"
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().insert(task_id=task_id, task_name=type, task_type=2,
                                      params=None, start_time=datetime.now(),
                                      end_time=None, status=0, rows=None, create_user=None, update_user=None,
                                      uuid=None, parent_task_id=None, level=None)

        logger.info("[taskId:%s]start exec fund_labels_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_label_category" % task_id)
        result = sync_fund_label_category(task_id, "sync_fund_label_category")
        logger.info("[taskId:%s]exec sync_fund_label_category finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_labels" % task_id)
        result = sync_fund_labels(task_id, "sync_fund_labels")
        logger.info("[taskId:%s]exec sync_fund_labels finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_hist_labels" % task_id)
        result = sync_fund_hist_labels(task_id, "sync_fund_hist_labels")
        logger.info("[taskId:%s]exec sync_fund_hist_labels finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.exception('[taskId:%s]start exec fund_labels_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
        SendMailUtil.send_mail(task_id, "fund_labels_deployment", error_msg)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_labels_deployment.task",
                                     log_info="exec fund_labels_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)





if __name__ == '__main__':

    print("开始任务-fund_labels_deployment")
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    fund_labels_deployment_task()

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成-fund_labels_deployment!!!!")
