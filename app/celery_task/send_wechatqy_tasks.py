from flask import current_app

from app.extensions import celery
import smtplib
from app.base import *
import requests


@celery.task(bind=True, max_retries=3)
def send_wechatqy_task(self, task_id, task_name, info):
    # 工号
    workno = current_app.config.get('WECHATQY_WORKNO')
    url = current_app.config.get('WECHATQY_URL')

    try:
        data = {
            'workno': workno,
            'content': 'ERROR-zhijunfund定时任务' + task_name + '出错，task_id=' + task_id,
            'agentId': None,
            'symbol': 'shzq-zhijunfund-python'
        }
        resp = requests.get(url, params=data)
        if resp.status_code == 200:
            content = json.loads(resp.text)
            if content.get('responseCode') == 20000:
                logger.info("发送企业微信消息成功")
            else:
                logger.error("发送企业微信消息失败{}".format(resp.text))
        else:
            logger.error("发送企业微信消息失败")
    except smtplib.SMTPException as e:
        logger.exception("发送企业微信消息失败")


@celery.task(bind=True, max_retries=3)
def send_wechat_reminder_task(self, task_id, task_name, info):
    # 工号
    workno = current_app.config.get('FUNDRISK_WORKNO')
    url = current_app.config.get('WECHATQY_URL')

    try:
        data = {
            'workno': workno,
            'content': info,
            'agentId': None,
            'symbol': 'shzq-zhijunfund-python'
        }
        resp = requests.get(url, params=data)
        if resp.status_code == 200:
            content = json.loads(resp.text)
            if content.get('responseCode') == 20000:
                logger.info("发送企业微信消息成功")
            else:
                logger.error("发送企业微信消息失败{}".format(resp.text))
        else:
            logger.error("发送企业微信消息失败")
    except smtplib.SMTPException as e:
        logger.exception("发送企业微信消息失败")