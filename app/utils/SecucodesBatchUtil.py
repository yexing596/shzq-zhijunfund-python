#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2021/7/12 上午9:53  
# @author: ctp
from datetime import datetime

from app.base import GetUUID, ResultSuccess
from app.repository import fund_information
from app.resources.TSysExecTaskResource import TSysExecTaskResource


class SecucodesBatchUtil:

    @classmethod
    def batch_secucodes(cls, fund_type):
        if fund_type == 'all':
            secucodes = fund_information.get_funds_with_type()['secucode'].values.tolist()
        elif fund_type == 'non_monetary_fund':
            secucodes = fund_information.get_non_monetary_funds()['secucode'].values.tolist()
        else:
            secucodes = fund_information.get_monetary_funds()['secucode'].values.tolist()
        batchCount = 1000
        batchLastIndex = batchCount
        shareList = []
        index = 0
        for i in range(len(secucodes)):
            if batchLastIndex >= len(secucodes):
                batchLastIndex = len(secucodes)
                shareList.append(secucodes[index:batchLastIndex])
                break
            else:
                shareList.append(secucodes[index:batchLastIndex])
                # 设置下一批下标
                index = batchLastIndex
                batchLastIndex = index + batchCount
        return shareList

    @classmethod
    def exec_batch_task(cls, payload_data, task_id, task_name, task_func, start_time, fund_type=None):
        result_data = {"taskId": task_id}
        params = payload_data.get('params')
        secucodes = None
        if params:
            batch = params.get('batch')
            secucodes = params.get('secucodes')
        else:
            batch = None
        if batch:
            shareList = cls.batch_secucodes(fund_type)
            if shareList:
                for subSecucodes in shareList:
                    # 插入子批次任务
                    sub_task_id = GetUUID.getUuid()
                    sub_start_time = datetime.now()
                    TSysExecTaskResource().insert(task_id=sub_task_id, task_name=task_name,
                                                  task_type=2, params=None, start_time=sub_start_time,
                                                  end_time=None, status='0', rows=None, create_user=None,
                                                  update_user=None, uuid=None,
                                                  parent_task_id=task_id, level='1')
                    celery_uuid = task_func.apply_async(
                        kwargs={'task_id': sub_task_id, 'secucodes': subSecucodes})
                    # 更新子批次任务
                    TSysExecTaskResource().update_uuid_by_task_id(task_id=sub_task_id, uuid=celery_uuid, level='1')
            end_time = datetime.now()
            TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                     progress=1, status="2",
                                                     insert_rows=None, level='0')
            return ResultSuccess(data=result_data)
        else:
            celery_uuid = task_func.apply_async(
                kwargs={'task_id': task_id, 'secucodes': secucodes})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid, level='0')
            return ResultSuccess(data=result_data)
