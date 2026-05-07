from flask import current_app

from app.extensions import celery, db
import smtplib
from email.mime.text import MIMEText
from app.base import *


@celery.task(bind=True, max_retries=3)
def send_mail_task(self, task_id, task_name, info):
    # 设置服务器所需信息
    mail_host = current_app.config.get('MAIL_HOST')
    # 用户名
    mail_user = current_app.config.get('MAIL_USER')
    # 密码(部分邮箱为授权码)
    mail_pass = current_app.config.get('MAIL_PASS')
    # 邮件发送方邮箱地址
    mail_sender = current_app.config.get('MAIL_SENDER')
    # 邮件接受方邮箱地址，注意需要[]包裹，这意味着你可以写多个邮件地址群发
    mail_receivers = current_app.config.get('MAIL_RECEIVERS')
    # 端口
    mail_port = current_app.config.get('MAIL_PORT')

    # 设置email信息
    # 邮件内容设置
    message = MIMEText(info, 'plain', 'utf-8')
    # 邮件主题
    message['Subject'] = 'ERROR-zhijunfund定时任务' + task_id + '出错'
    # 发送方信息
    message['From'] = mail_sender
    # 接受方信息
    message['To'] = mail_receivers[0]

    # 登录并发送邮件
    try:
        smtpObj = smtplib.SMTP()
        # 连接到服务器
        smtpObj.connect(mail_host, mail_port)
        # 登录到服务器
        smtpObj.login(mail_user, mail_pass)
        # 发送
        smtpObj.sendmail(
            mail_sender, mail_receivers, message.as_string())
        # 退出
        smtpObj.quit()
        logger.info("发送邮件成功")
    except smtplib.SMTPException as e:
        logger.exception("发送邮件失败")