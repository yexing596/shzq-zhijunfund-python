#!/usr/bin/env python
# -*- coding: utf-8 -*-
import traceback
from datetime import datetime

from app.base import *
from celery.signals import task_postrun
from app.extensions import celery, db
from app.model.filegen import file_gen, file_gen_priv
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from app.utils.SendMailUtil import SendMailUtil


@celery.task(bind=True)
def file_gen_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec file_gen_task  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec file_gen_task" % task_id)
        result = file_gen.save_parquet(task_id)
        logger.info("[taskId:%s]exec file_gen_task finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec file_gen_priv_task" % task_id)
        result = file_gen_priv.save_parquet_priv(task_id)
        logger.info("[taskId:%s]exec file_gen_priv_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "file_gen_task", error_msg)
        logger.exception('[taskId:%s]start exec file_gen_task,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="file_gen_task",
                                     log_info="exec file_gen",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@task_postrun.connect
def close_session(*args, **kwargs):
    # Flask SQLAlchemy will automatically create new sessions for you from
    # a scoped session factory, given that we are maintaining the same app
    # context, this ensures tasks have a fresh session (e.g. session errors
    # won't propagate across tasks)
    db.session.remove()