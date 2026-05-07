#! /usr/bin/env python
# -*- coding: utf-8 -*-

# Config里面算是通用配置,子类分别定义专属配置
import multiprocessing
import os

from sqlalchemy.pool import QueuePool

basedir = os.path.abspath(os.path.dirname(__file__))


class Config(object):
    SQLALCHEMY_COMMIT_ON_TEARDOWN = True
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_POOL_SIZE = 100
    SQLALCHEMY_POOL_TIMEOUT = 10000
    SQLALCHEMY_POOL_RECYCLE = 280
    SQLALCHEMY_ENGINE_OPTIONS = {
        'poolclass': QueuePool,
        "pool_pre_ping": True
    }
    # celery
    CELERY_TASK_ALWAYS_EAGER = False
    # 设置时区
    CELERY_TIMEZONE = 'Asia/Shanghai'
    # 启动时区设置
    CELERY_ENABLE_UTC = True
    # 并发的worker数量，也是命令行-c指定的数目
    # CELERYD_CONCURRENCY = multiprocessing.cpu_count()
    CELERYD_CONCURRENCY = 4
    # 每个worker执行了多少次任务后就会死掉
    CELERYD_MAX_TASKS_PER_CHILD = 100
    # celery任务执行结果的超时时间
    CELERY_TASK_RESULT_EXPIRES = 1200
    # celery worker 每次取任务的数量，默认是4
    CELERYD_PREFETCH_MULTIPLIER = 1
    # 单个任务的运行时间限制，否则会被杀死
    CELERYD_TASK_TIME_LIMIT = 48 * 60 * 60
    # CELERY_DEFAULT_QUEUE = 'shzq-zhijunfund-python'
    CELERY_DEFAULT_QUEUE = 'shzq-zhijunfund-python-2'
    FILE_SAVE_PATH = '/usr/orca/funddata/'
    # ...各种其他配置变量在此省略

    @staticmethod
    def init_app(app):
        pass


class LocalConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8'
    SQLALCHEMY_BINDS = {
        'jjpj': 'mssql+pymssql://JYDB:JYDB@10.2.1.11/JYWINNET?charset=utf8',
        'jydb': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jydb?charset=utf8',
        'zhijunfund': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8',
        'jywinnet': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/JYWINNET?charset=utf8',
        'priv_fund': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/priv_fund?charset=utf8',
    }
    '''
    该环境下特有配置
    '''
    ES_URL = 'elastic:shzqjunkjkajqw186@10.4.2.88:9200'
    REDIS_URL = 'redis://:posyw@10.4.2.88:6380/1'
    # celery
    BROKER_URL = 'redis://:posyw@10.4.2.88:6380/1'
    #BROKER_TRANSPORT_OPTIONS = {'master_name': "mymaster"}
    CELERY_RESULT_BACKEND = BROKER_URL
    #CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = BROKER_TRANSPORT_OPTIONS
    SEND_MAIL = False
    MAIL_PORT = 587
    MAIL_HOST = 'xxx'
    MAIL_USER = 'xxx'
    MAIL_PASS = 'xxx'
    MAIL_SENDER = 'xxx'
    MAIL_RECEIVERS = ['xxx']
    SEND_WECHATQY = False
    WECHATQY_WORKNO = '587'
    WECHATQY_URL = 'http://10.4.3.21:8080/wechatQy/sendTextMessage'

class DevelopmentConfig(Config):
    '''
    该环境下特有配置
    '''
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8'
    SQLALCHEMY_BINDS = {
        'jjpj': 'mssql+pymssql://JYDB:JYDB@10.2.1.11/JYWINNET?charset=utf8',
        'jydb': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jydb?charset=utf8',
        'zhijunfund': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8',
        'jywinnet': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/JYWINNET?charset=utf8',
        'priv_fund': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/priv_fund?charset=utf8',
    }
    '''
    该环境下特有配置
    '''
    ES_URL = 'elastic:shzqjunkjkajqw186@10.4.2.88:9200'
    REDIS_URL = 'redis://:posyw@10.4.2.88:6380/1'
    # celery
    BROKER_URL = 'redis://:posyw@10.4.2.88:6380/1'
    #BROKER_TRANSPORT_OPTIONS = {'master_name': "mymaster"}
    CELERY_RESULT_BACKEND = BROKER_URL
    #CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = BROKER_TRANSPORT_OPTIONS
    SEND_MAIL = False
    MAIL_PORT = 587
    MAIL_HOST = 'xxx'
    MAIL_USER = 'xxx'
    MAIL_PASS = 'xxx'
    MAIL_SENDER = 'xxx'
    MAIL_RECEIVERS = ['xxx']
    SEND_WECHATQY = False
    WECHATQY_WORKNO = '587'
    WECHATQY_URL = 'http://10.4.3.21:8080/wechatQy/sendTextMessage'

class TestingConfig(Config):
    '''
    该环境下特有配置
    '''
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8'
    SQLALCHEMY_BINDS = {
        'jjpj': 'mssql+pymssql://JYDB:JYDB@10.2.1.11/JYWINNET?charset=utf8',
        'jydb': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jydb?charset=utf8',
        'zhijunfund': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8',
        'jywinnet': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/JYWINNET?charset=utf8',
        'priv_fund': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/priv_fund?charset=utf8',
    }
    '''
    该环境下特有配置
    '''
    ES_URL = 'elastic:shzqjunkjkajqw186@10.4.2.88:9200'
    REDIS_URL = 'redis://:posyw@10.4.2.88:6380/1'
    # celery
    BROKER_URL = 'redis://:posyw@10.4.2.88:6380/1'
    #BROKER_TRANSPORT_OPTIONS = {'master_name': "mymaster"}
    CELERY_RESULT_BACKEND = BROKER_URL
    #CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = BROKER_TRANSPORT_OPTIONS
    SEND_MAIL = False
    MAIL_PORT = 587
    MAIL_HOST = 'xxx'
    MAIL_USER = 'xxx'
    MAIL_PASS = 'xxx'
    MAIL_SENDER = 'xxx'
    MAIL_RECEIVERS = ['xxx']
    SEND_WECHATQY = False
    WECHATQY_WORKNO = '587'
    WECHATQY_URL = 'http://10.4.3.21:8080/wechatQy/sendTextMessage'

class PreConfig(Config):
    '''
    预发环境下特有配置
    '''
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8'
    SQLALCHEMY_BINDS = {
        'jjpj': 'mssql+pymssql://JYDB:JYDB@10.2.1.11/JYWINNET?charset=utf8',
        'jydb': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/jydb?charset=utf8',
        'zhijunfund': 'mysql+mysqldb://zhijun:shzq-123@10.2.1.169/zhijunfund?charset=utf8',
        'jywinnet': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/JYWINNET?charset=utf8',
        'priv_fund': 'mssql+pymssql://zhijun:shzq-123@10.2.1.11/priv_fund?charset=utf8',
    }
    '''
    该环境下特有配置
    '''
    ES_URL = 'elastic:shzqjunkjkajqw186@10.4.2.88:9200'
    REDIS_URL = 'redis://:posyw@10.4.2.88:6380/1'
    # celery
    BROKER_URL = 'redis://:posyw@10.4.2.88:6380/1'
    #BROKER_TRANSPORT_OPTIONS = {'master_name': "mymaster"}
    CELERY_RESULT_BACKEND = BROKER_URL
    #CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = BROKER_TRANSPORT_OPTIONS
    SEND_MAIL = False
    MAIL_PORT = 587
    MAIL_HOST = 'xxx'
    MAIL_USER = 'xxx'
    MAIL_PASS = 'xxx'
    MAIL_SENDER = 'xxx'
    MAIL_RECEIVERS = ['xxx']
    SEND_WECHATQY = False
    WECHATQY_WORKNO = '587'
    WECHATQY_URL = 'http://10.4.3.21:8080/wechatQy/sendTextMessage'

class ProductionConfig(Config):
    '''
    该环境下特有配置
    '''
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqldb://jjtygl:shzq-123@10.102.1.198:13306/zhijunfund_tmp?charset=utf8'
    SQLALCHEMY_BINDS = {
        'jjpj': 'mssql+pymssql://JYDB:JYDB-JY123@10.102.3.20:1333/JYWINNET?charset=utf8',
        'jydb': 'mysql+mysqldb://jjtygl:shzq-123@10.102.1.198:13306/jydb?charset=utf8',
        'zhijunfund': 'mysql+mysqldb://jjtygl:shzq-123@10.102.1.198:13306/zhijunfund_tmp?charset=utf8',
        'jywinnet': 'mysql+mysqldb://jjtygl:shzq-123@10.102.1.198:13306/jywinnet_tmp?charset=utf8',
        'priv_fund': 'mysql+mysqldb://jjtygl:shzq-123@10.102.1.198:13306/priv_fund?charset=utf8',

    }
    '''
    该环境下特有配置
    '''
    ES_URL = 'elastic:shzqjunkjkajqw186@10.113.2.75:9200'
    REDIS_URL = 'redis://:posyw@10.4.2.88:6380/1'
    # celery
    BROKER_URL = 'redis://:posyw@10.4.2.88:6380/1'
    #BROKER_TRANSPORT_OPTIONS = {'master_name': "mymaster"}
    CELERY_RESULT_BACKEND = BROKER_URL
    #CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = BROKER_TRANSPORT_OPTIONS
    SEND_MAIL = True
    MAIL_PORT = 25
    MAIL_HOST = '10.113.1.25'
    MAIL_USER = 'jjtytx@shzq.com'
    MAIL_PASS = 'shzq#1125'
    MAIL_SENDER = 'jjtytx@shzq.com'
    MAIL_RECEIVERS = ['ywu@zhijuninvest.com']
    SEND_WECHATQY = True
    WECHATQY_WORKNO = '03122,03009,03203,03892,03515'
    FUNDRISK_WORKNO = '03122,03531,03515'
    WECHATQY_URL = 'http://10.113.3.30:8080/wechatQy/sendTextMessage'

config = {
    'local': LocalConfig,
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'pre': PreConfig,

    'default': ProductionConfig
}