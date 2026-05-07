#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/5/21 4:36 下午  
# @author: ctp
from datetime import datetime

from app.common.log import logger
from app.models.TSysTaskLog import TSysTaskLog
from app.utils import DbUtil


class TSysTaskLogResource:

    def insert(self,  task_id=None, params=None, client_ip=None, function_name=None,
               start_time=None, log_info=None, log_detail_info=None, info_type=None, exception_type=None,
               create_user=None, update_user=None):
        session = DbUtil.get_scoped_session()
        tSysTaskLog = session.query(TSysTaskLog).filter_by(log_id=task_id).first()

        now_time = datetime.now()
        if tSysTaskLog:
            tSysTaskLog.log_info = log_info
            tSysTaskLog.log_detail_info = log_detail_info
            tSysTaskLog.info_type = info_type
            tSysTaskLog.exception_type = exception_type
            tSysTaskLog.create_user = create_user
            tSysTaskLog.create_time = now_time
            tSysTaskLog.update_user = update_user
            tSysTaskLog.update_time = now_time
        else:
            tSysTaskLog = TSysTaskLog()

            tSysTaskLog.log_id = task_id
            tSysTaskLog.task_id = task_id
            tSysTaskLog.project = 'zhijunfund-python'
            tSysTaskLog.params = params
            tSysTaskLog.client_ip = client_ip
            tSysTaskLog.function_name = function_name
            tSysTaskLog.start_time = start_time
            tSysTaskLog.log_info = log_info
            tSysTaskLog.log_detail_info = log_detail_info
            tSysTaskLog.info_type = info_type
            tSysTaskLog.exception_type = exception_type
            tSysTaskLog.create_user = create_user
            tSysTaskLog.create_time = now_time
            tSysTaskLog.update_user = update_user
            tSysTaskLog.update_time = now_time

        try:
            session.add(tSysTaskLog)
            # 事务
            session.commit()
        except Exception as e:
            logger.exception('[taskId:%s] insert t_sys_task_log,error' % task_id)
            session.rollback()
        finally:
            if session:
                session.close()