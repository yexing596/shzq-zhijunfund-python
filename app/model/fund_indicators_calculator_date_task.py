from app.common.log import logger

from app.model.fund_indicators_calculator import calculate_fund_indicators_by_date,calculate_fund_indicator_mean_by_date
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from datetime import datetime
from app.utils.SendMailUtil import SendMailUtil
import traceback
import uuid
import sys

def calculate_fund_indicators_date(dateList):
    for dateStr in dateList:
        baseDate = datetime.strptime(dateStr, "%Y-%m-%d")
        logger.info("现在重跑：" + str(baseDate))

        task_id = uuid.uuid1()
        type = "calculate_fund_indicators_date"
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

            logger.info("[taskId:%s]start exec calculate_fund_indicators_date" % task_id)

            # 风险收益指标
            result = calculate_fund_indicators_by_date(baseDate)
            # 风险收益均值
            result = calculate_fund_indicator_mean_by_date(baseDate)

            logger.info("[taskId:%s]exec calculate_fund_indicators_date finish, result:%s" % (task_id, result))

            end_time = datetime.now()
            TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                         progress=1, status="2",
                                                         insert_rows=None)
        except Exception as e:
            error_msg = traceback.format_exc()
            logger.exception('[taskId:%s]start exec calculate_fund_indicators_date, error' % task_id)
            end_time = datetime.now()
            TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                     progress=1, status="-1",
                                                     insert_rows=None)
            SendMailUtil.send_mail(task_id, "calculate_fund_indicators_date", error_msg)
        finally:
            # 插入到日志表表中
            TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                         function_name="calculate_fund_indicators_date.task",
                                         log_info="exec calculate_fund_indicators_date",
                                         log_detail_info=error_msg, info_type=None, start_time=start_time)


if __name__ == '__main__':

    print("开始任务-calculate_fund_indicators_date")
    start = datetime.now()  # 程序开始时间,单位为秒
    print("start_time:", start)

    arguments = sys.argv
    dateList = arguments[1:]

    if len(dateList)>0:
        calculate_fund_indicators_date(dateList)

    end = datetime.now()
    print("end_time:", end)
    run_time = end - start  # 程序的运行时间
    print("run_time:", run_time)

    print("完成-calculate_fund_indicators_date!!!!")
