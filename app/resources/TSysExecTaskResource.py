#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/5/21 4:36 下午  
# @author: ctp
from datetime import datetime

from app.models.TSysExecTask import TSysExecTask
from app.utils import DbUtil


class TSysExecTaskResource:

    def insertTSysExecTask(self, tSysExecTask):
        session = DbUtil.get_scoped_session()
        try:
            session.add(tSysExecTask)
            # 事务
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()

    def insert(self,  task_id=None, task_name=None, task_type=None, params=None, start_time=None,
               end_time=None, status=None, rows=None, create_user=None, update_user=None,
               uuid=None, parent_task_id=None, level=None):
        session = DbUtil.get_scoped_session()
        now_time = datetime.now()

        tSysExecTask = TSysExecTask()
        tSysExecTask.task_id = task_id
        tSysExecTask.task_name = task_name
        tSysExecTask.project = 'zhijunfund-python'
        tSysExecTask.task_type = task_type
        tSysExecTask.params = params
        tSysExecTask.start_time = start_time
        tSysExecTask.end_time = end_time
        tSysExecTask.progress = 0
        tSysExecTask.status = status
        tSysExecTask.rows = rows
        tSysExecTask.create_user = create_user
        tSysExecTask.create_time = now_time
        tSysExecTask.update_user = update_user
        tSysExecTask.update_time = now_time
        tSysExecTask.uuid = uuid
        tSysExecTask.parent_task_id = parent_task_id
        tSysExecTask.level = level
        try:
            session.add(tSysExecTask)
            # 事务
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()

    def update_by_task_id(self, task_id=None, start_time=None, end_time=None, progress=None,
                          status=None, insert_rows=None, level=None):
        session = DbUtil.get_scoped_session()
        try:
            # 1.先把你要更改的数据查找出来
            tSysExecTask = session.query(TSysExecTask).filter_by(task_id=task_id).first()
            if tSysExecTask:
                # 2.把这条数据，你需要修改的地方进行修改
                if start_time:
                    tSysExecTask.start_time = start_time
                if end_time:
                    tSysExecTask.end_time = end_time
                if progress:
                    tSysExecTask.progress = progress
                if status:
                    tSysExecTask.status = status
                if insert_rows:
                    tSysExecTask.rows = insert_rows
                if level:
                    tSysExecTask.level = level
                tSysExecTask.update_time = datetime.now()
                # 3.做事物的提交
                session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()

    def update_progress_by_task_id(self, task_id=None, progress=None):
        session = DbUtil.get_scoped_session()
        try:
            # 1.先把你要更改的数据查找出来
            oldRbiRunnedTask = session.query(TSysExecTask).filter_by(task_id=task_id).first()
            if oldRbiRunnedTask:
                # 2.把这条数据，你需要修改的地方进行修改
                if progress:
                    oldRbiRunnedTask.progress = progress

                # 3.做事物的提交
                session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()

    def update_uuid_by_task_id(self, task_id=None, uuid=None, level='0'):
        session = DbUtil.get_scoped_session()
        try:
            # 1.先把你要更改的数据查找出来
            sysExecTask = session.query(TSysExecTask).filter_by(task_id=task_id).first()
            if sysExecTask:
                # 2.把这条数据，你需要修改的地方进行修改
                if uuid:
                    sysExecTask.uuid = uuid
                sysExecTask.status = "0"
                sysExecTask.level = level
                sysExecTask.update_time = datetime.now()
                # 3.做事物的提交
                session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()