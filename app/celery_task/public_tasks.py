#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/12/22 上午10:46  
# @author: ctp
import importlib
import inspect
import os
import traceback
from datetime import datetime

from celery.signals import task_postrun

from app.base import *
from celery.signals import task_postrun
from flask import current_app

from app.extensions import celery, db
from app.common.log import logger

# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource
from app.utils.SendMailUtil import SendMailUtil


@celery.task(bind=True)
def model_task(self, **request_data):
    task_id = None
    type = None
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        task_id = request_data['request_id']
        type = request_data['type']
        pkg = request_data['pkg']
        module = importlib.import_module("." + request_data['module'], pkg)
        request_task = getattr(module, request_data['func'])
        # 获取方法的参数
        sig = inspect.signature(request_task)
        params = sig.parameters
        params_keys = params.keys()
        if 'type' not in params_keys:
            del request_data['type']
        if 'pkg' not in params_keys:
            del request_data['pkg']
        if 'module' not in params_keys:
            del request_data['module']
        if 'func' not in params_keys:
            del request_data['func']
        if 'request_id' not in params_keys:
            del request_data['request_id']
        if request_data.get('params') == {}:
            del request_data['params']

        logger.info("[taskId:%s]start exec %s" % (task_id, type))

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        if request_data.get('params'):
            args = request_data.pop('params')
            result = request_task(args, **request_data)
        else:
            result = request_task(**request_data)

        logger.info("[taskId:%s]exec %s finish, result:%s" % (task_id, type, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, type, error_msg)
        logger.exception('[taskId:%s]start exec %s, error' % (task_id, type))
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name=type,
                                     log_info=type,
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@task_postrun.connect
def close_session(*args, **kwargs):
    # Flask SQLAlchemy will automatically create new sessions for you from
    # a scoped session factory, given that we are maintaining the same app
    # context, this ensures tasks have a fresh session (e.g. session errors
    # won't propagate across tasks)
    db.session.remove()
