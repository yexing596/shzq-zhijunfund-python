#! usr/bin/env python3
# -*- coding:utf-8 -*-

import os
from datetime import datetime, timedelta
import traceback
from app.common.log import logger

# 20260316 python日志文件定时清理


def delete_expired_logs(log_dir="/usr/orca/app/logs", prefix="zjp_", expire_days=60):
    """
    删除指定目录下前缀为zjp、创建时间和最后写入时间均超过指定天数的文件
    :param log_dir: 日志目录路径
    :param prefix: 文件前缀
    :param expire_days: 过期天数（2个月约60天）
    """
    logger.info(f'start delete_expired_logs: {log_dir}/{prefix}')

    # 校验目录是否存在
    if not os.path.exists(log_dir):
        logger.error(f"错误：目录 {log_dir} 不存在")
        return
    if not os.path.isdir(log_dir):
        logger.error(f"错误：{log_dir} 不是有效目录")
        return

    # 计算过期时间阈值（当前时间往前推expire_days天）
    expire_time = datetime.now() - timedelta(days=expire_days)
    expire_timestamp = expire_time.timestamp()
    delete_cnt = 0

    # 遍历目录下的文件
    for filename in os.listdir(log_dir):
        # 筛选zjp前缀的文件
        if filename.startswith(prefix):
            file_path = os.path.join(log_dir, filename)
            # 排除目录，只处理文件
            if os.path.isfile(file_path):
                try:
                    # 获取文件的创建时间（ctime）和最后写入时间（mtime）
                    # os.stat返回的是秒级时间戳
                    file_stat = os.stat(file_path)
                    create_time = file_stat.st_ctime  # 创建时间戳
                    modify_time = file_stat.st_mtime  # 最后写入时间戳

                    # 转换为可读时间（便于日志输出）
                    create_time_str = datetime.fromtimestamp(create_time).strftime("%Y-%m-%d %H:%M:%S")
                    modify_time_str = datetime.fromtimestamp(modify_time).strftime("%Y-%m-%d %H:%M:%S")

                    # 判断两个时间是否都超过过期阈值
                    if create_time < expire_timestamp and modify_time < expire_timestamp:
                        # 删除文件
                        os.remove(file_path)
                        delete_cnt += 1
                        logger.info(f"已删除过期文件：{file_path} | 创建：{create_time_str} | 最后写入：{modify_time_str}")
                    else:
                        logger.info(f"文件未过期，跳过：{file_path} | 创建：{create_time_str} | 最后写入：{modify_time_str}")
                except PermissionError:
                    logger.info(f"权限不足，无法处理文件：{file_path}")
                except Exception as e:
                    logger.info(f"处理文件 {file_path} 时出错：{str(e)}")
                    logger.info(traceback.format_exc())

    logger.info(f'delete_expired_logs: {log_dir}/{prefix} finish. delete_cnt: {delete_cnt}')
    return delete_cnt


def delete_python_logs():
    cnt1 = delete_expired_logs(log_dir="/usr/orca/app/logs", prefix="zjp_", expire_days=60)
    cnt2 = delete_expired_logs(log_dir="/usr/orca/app/logs", prefix="supervisor_zhijunfund_", expire_days=60)
    cnt3 = delete_expired_logs(log_dir="/usr/orca/app/logs", prefix="supervisor_celery_", expire_days=60)
    delete_total = cnt1 + cnt2 + cnt3
    logger.info(f'delete_python_logs finish. delete_total: {delete_total}')
