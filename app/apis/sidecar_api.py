#!/usr/bin/env python
# -*- coding: utf-8 -*-
import time

from app import extensions
from app.base import *
from app.celery_task import tasks
from app.utils import DbUtil
from werkzeug.datastructures import FileStorage
from app.utils.RedisUtil import RedisUtil
from app.utils.SendMailUtil import SendMailUtil

ns = api.namespace('sidecar', description='sidecar接口')

healthResponseResult = api.model('healthResponseResult', {
    'status': fields.String(description='status', example='UP'),
})

upload_parser = api.parser()
upload_parser.add_argument('file', location='files',
                           type=FileStorage, required=True)


@ns.route('/health', doc={"description": "health接口"})
class Health(BaseResource):
    """
      health
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.marshal_with(healthResponseResult)
    def post(self):
        return {"status": "UP"}

    @ns.marshal_with(healthResponseResult)
    def get(self):
        SendMailUtil.send_mail('test', "test", 'test')
        return {"status": "UP"}