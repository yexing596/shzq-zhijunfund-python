#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2021/7/6 下午1:36  
# @author: ctp
from datetime import datetime

from app.models.TSysTaskJsid import TSysTaskJsid
from app.utils import DbUtil


class TSysTaskJsidResource:

    def insert(self, tSysTaskJsid):
        session = DbUtil.get_scoped_session()
        try:
            session.add(tSysTaskJsid)
            # 事务
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()

    def query_by_task_name(self, task_name):
        session = DbUtil.get_scoped_session()
        try:
            tSysTaskJsid = session.query(TSysTaskJsid).filter(TSysTaskJsid.task_name == task_name).first()
        finally:
            if session:
                session.close()
        return tSysTaskJsid

    def update_jsid_by_task_name(self, task_name, jsid):
        session = DbUtil.get_scoped_session()
        try:
            # 1.先把你要更改的数据查找出来
            tSysTaskJsid = session.query(TSysTaskJsid).filter_by(task_name=task_name).first()
            if tSysTaskJsid:
                # 2.把这条数据，你需要修改的地方进行修改
                tSysTaskJsid.jsid = jsid
                tSysTaskJsid.update_time = datetime.now()
                # 3.做事物的提交
                session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            if session:
                session.close()
