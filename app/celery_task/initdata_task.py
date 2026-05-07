from celery.signals import task_postrun
from app.base import *
from app.extensions import celery, db


# 限制任务执行多长时间time_limit
from app.model import fund_indicators_calculator, manager_indicators_calculator


@celery.task(bind=True, max_retries=3, time_limit=1*86400)
def calculate_hist_fund_indicators_secucode_task(self, task_id, secucode):
    try:
        logger.info("[taskId:%s]start exec calculate_hist_fund_indicators_secucode_task" % task_id)
        fund_indicators_calculator.calculate_hist_fund_indicators_secucode(secucode)
        logger.info("[taskId:%s]start exec calculate_hist_fund_indicators_secucode_task success" % task_id)
    except Exception as e:
        logger.exception('[taskId:%s]start exec calculate_hist_fund_indicators_secucode_task, error' % task_id)


@celery.task(bind=True, max_retries=3, time_limit=1*86400)
def calculate_hist_manager_indicators_by_code_task(self, task_id, manager_code, manager_name):
    try:
        logger.info("[taskId:%s]start exec calculate_hist_manager_indicators_by_code_task" % task_id)
        manager_indicators_calculator.calculate_hist_manager_indicators_by_code(manager_code, manager_name)
        logger.info("[taskId:%s]start exec calculate_hist_manager_indicators_by_code_task success" % task_id)
    except Exception as e:
        logger.exception('[taskId:%s]start exec calculate_hist_manager_indicators_by_code_task, error' % task_id)


@task_postrun.connect
def close_session(*args, **kwargs):
    # Flask SQLAlchemy will automatically create new sessions for you from
    # a scoped session factory, given that we are maintaining the same app
    # context, this ensures tasks have a fresh session (e.g. session errors
    # won't propagate across tasks)
    db.session.remove()