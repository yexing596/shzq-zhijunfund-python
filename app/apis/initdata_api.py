#!/usr/bin/env python
# -*- coding: utf-8 -*-
import numpy as np
from app.base import *
from app.celery_task import initdata_task
from app.repository import fund_information
from app.repository import fund_manager_information
from app.utils import util

ns = api.namespace('initdata', description='初始化数据接口')

initDataRequestParams = api.model('initDataRequestParams', {
    'type': fields.String(description='任务type', example='get_fund_historical_performance'),
    'request_id': fields.String(description='请求ID', example='test')
})

initDataResponseResult = api.model('initDataResponseResult', {
    'status': fields.String(description='status', example='success'),
})


@ns.route('/initdata', doc={"description": "initdata接口"})
class InitData(BaseResource):
    """
      initdata
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(initDataRequestParams)
    @ns.marshal_with(initDataResponseResult)
    def post(self):
        data = api.payload
        request_id = data.get('request_id')
        if not request_id:
            request_id = util.gen_uuid()
        # secucodes = fund_information.get_secucode_not_hit_secucode()['secucode'].tolist()
        # for secucode in secucodes:
        #     celery_uuid = initdata_task.calculate_hist_fund_indicators_secucode_task.apply_async(
        #         kwargs={'task_id': request_id, 'secucode': secucode})
        #     logger.info("[taskId:{}]start create_secucode_task secucode:{} celery_uuid:{}".format(request_id, secucode, celery_uuid) )
        managers = fund_manager_information.get_manager_not_hist_code()
        manager_codes = managers['manager_code'].tolist()
        manager_names = managers['manager_name'].tolist()
        totals = len(manager_codes)
        for i in np.arange(totals):
            manager_code = manager_codes[i]
            manager_name = manager_names[i]
            celery_uuid = initdata_task.calculate_hist_manager_indicators_by_code_task.apply_async(
                kwargs={'task_id': request_id, 'manager_code': manager_code, 'manager_name': manager_name})
            logger.info("[taskId:{}]start create_secucode_task secucode:{} celery_uuid:{}".format(request_id, manager_code,
                                                                                                  celery_uuid))

        return {"status": "UP"}
