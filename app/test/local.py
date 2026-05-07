#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/2/15 8:11 下午
# @Author : ctp

from sqlalchemy import create_engine
from app.common.log import logger
from redis import StrictRedis


class LocalDb:

    @classmethod
    def get_engine(cls, bind=None):
        if bind == 'jydb':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jydb?charset=utf8')
        elif bind == 'jywinnet':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jywinnet?charset=utf8')
        elif bind == 'tmp':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/tmp?charset=utf8')
        elif bind == 'jjpj':
            engine = create_engine('mssql+pymssql://JYDB:JYDB@10.2.1.11/JYWINNET?charset=utf8')
        elif bind == 'zyyx':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zyyx?charset=utf8')
        elif bind == 'priv_fund':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/priv_fund?charset=utf8')
        elif bind == 'ppw':
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/ppw?charset=utf8')
        else:
            engine = create_engine('mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8')
        return engine


class LocalRedis:

    @classmethod
    def get_redis_client(cls):
        redis_client = StrictRedis(host='47.103.145.36', password='4z4H9hjtAaC3flHn6', port=14147,
                                   db=4, decode_responses=False)
        return redis_client
