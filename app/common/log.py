#! /usr/bin/env python
# -*- coding: utf-8 -*-

import logging
import os
import platform
from logging.handlers import RotatingFileHandler

from cloghandler import ConcurrentRotatingFileHandler

log_file_path = 'logs'
if not os.path.exists(log_file_path):
    os.makedirs(log_file_path)

# 用于输出到控制台
console_log = logging.StreamHandler()
console_log.setLevel(logging.INFO)

##增加容器标识符，以避免多节点往同一个文件写日志冲突
node_identifier = os.environ.get('HOSTNAME', 'default')
code_log_file = os.path.join(log_file_path, f'zjp_{node_identifier}.log')

if platform.system() == 'Windows':
    _code_log_handler = RotatingFileHandler(code_log_file, maxBytes=100*1024*1024, backupCount=5)
else:
    _code_log_handler = ConcurrentRotatingFileHandler(code_log_file, "a", 100 * 1024 * 1024, 5)

_code_log_formatter = logging.Formatter('[%(asctime)s][%(levelname)s][%(thread)d][%(filename)s:%(lineno)d]- %('
                                        'message)s ')

console_log.setFormatter(_code_log_formatter)
_code_log_handler.setFormatter(_code_log_formatter)
# 使用gunicorn的日志配置，如存放目录、格式等
# logger = logging.getLogger('gunicorn.error')

# 此处设置logger名称
logger = logging.getLogger('zjp')
logger.setLevel(logging.INFO)
logger.addHandler(_code_log_handler)
logger.addHandler(console_log)