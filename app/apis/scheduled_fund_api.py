#!/usr/bin/env python
# -*- coding: utf-8 -*-

from app.celery_task import scheduled_fund_tasks
from app.base import *
from app.resources.TSysExecTaskResource import TSysExecTaskResource

ns = api.namespace('scheduled_fund', description='定时调度接口')

scheduledRequestParams = api.model('scheduledRequestParams', {
    'request_id': fields.String(description='请求ID', example='test'),
})

scheduledResultData = api.model('scheduledResultData', {
    'taskId': fields.String(description='任务ID'),
})
scheduledResponse = api.clone('scheduledResponse', baseResponse, {
    'data': fields.Nested(scheduledResultData),
})


@ns.route('/file_gen', doc={"description": "定时调度file_gen计算，每天8"})
class ScheduleFileGenDeployment(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算file_gen" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_fund_tasks.file_gen_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度file_gen计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass