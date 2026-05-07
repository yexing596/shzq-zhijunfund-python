#! /usr/bin/env python
# -*- coding: utf-8 -*-

import multiprocessing
import os

config_name = os.environ.get('CONFIG_NAME') or 'default'
if config_name == 'production' or config_name == 'pre':
    bind = '0.0.0.0:8200'
else:
    bind = '0.0.0.0:8200'

# 设置超时时间120s，默认为30s
timeout = 60

# 设置守护进程【关闭连接时，程序仍在运行】使用supervisor管理进程时设置为false
# daemon = True

# 进程数
workers = multiprocessing.cpu_count()
# 指定每个进程开启的线程数
threads = 2
# 搭配gevent使用
worker_class = "gevent"
# worker_class = 'gevent'
# work_class = "sync"
# capture_output = True

# 设置最大并发量
worker_connections = 2000

x_forwarded_for_header = 'X-FORWARDED-FOR'

# 进程名
proc_name = 'zhijunfund-python'

# 日志级别，这个日志级别指的是错误日志的级别，而访问日志的级别无法设置
loglevel = 'warn'
log_file_path = 'logs/gun_log'
if not os.path.exists(log_file_path):
    os.makedirs(log_file_path)

pidfile = os.path.join(log_file_path, 'zhijunfund-python-gunicorn.pid')
# 设置错误信息日志路径
errorlog = os.path.join(log_file_path, 'error.log')
# 设置访问日志路径
accesslog = os.path.join(log_file_path, 'access.log')

# raw_env = "CONFIG_ENV=uat"
