#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/3/6 6:19 下午  
# @author: ctp

from flask import Flask
from flask_cors import CORS

from conf.config import config
from app.extensions import *
from app.views import blueprint_config
from app import apis
import os

os.environ['NLS_LANG'] = 'SIMPLIFIED CHINESE_CHINA.UTF8'


def create_app(config_name='default'):
    """
    封装创建方法
    :param config_name: 环境名
    :return: app应用
    """
    # 创建app应用
    app = Flask(__name__)

    # 设置跨域
    CORS(app, supports_credentials=True)

    # 加载配置
    app.config.from_object(config[config_name])

    # 加载扩展
    extension_config(app)

    # 注册蓝本
    blueprint_config(app)

    make_celery(app)

    return app


# 创建celery的工厂函数
def make_celery(app=None):
    config_name = os.environ.get('CONFIG_NAME') or 'default'
    app = app or create_app(config_name)
    celery.conf.broker_url = app.config["BROKER_URL"]
    #celery.conf.broker_transport_options = app.config["BROKER_TRANSPORT_OPTIONS"]
    celery.conf.result_backend = app.config["CELERY_RESULT_BACKEND"]
    #celery.conf.result_backend_transport_options = app.config["CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS"]
    celery.conf.update(app.config)

    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            """Will be execute when create the instance object of ContextTask"""
            with app.app_context():
                return self.run(*args, **kwargs)

    # 将app_context 包含在celery.Task中，这样让其他的Flask扩展也能正常使用
    celery.Task = ContextTask
    return celery
