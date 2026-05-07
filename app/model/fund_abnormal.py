# -*- coding: utf-8


import datetime
# import smtplib
# from app.utils import SendMailUtil
from app.repository.mf_volatility import *
from app.model.fund_ret_calculator import update_specific_funds_return
# from app.repository.MF_BenchmarkGrowthRate import *
# from email.mime.text import MIMEText
# from email.header import Header
from app.utils import *
from app.common.log import logger


#获取异常值的
def update_abnormal_fund_returns(request_id, type):
    update_secucodes = []
    # now_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # one_house_time = (datetime.datetime.now() + datetime.timedelta(hours=-1)).strftime("%Y-%m-%d %H:%M:%S")
    return_sql = """
    select secucode from mf_return where jsid > ((select max(jsid) from mf_return)-30000 ) 
    and ( complex_log_return >= 0.1 or complex_log_return <= -0.1)
    union 
    select secucode from mf_mfreturn where jsid > ((select max(jsid) from mf_mfreturn)-30000 ) 
    and ( complex_log_return >= 0.1 or complex_log_return <= -0.1)
    """
    fund_data = pd.read_sql(return_sql, DbUtil.get_conn('zhijunfund'))
    # kgs = fund_data1[(fund_data1['complex_log_return'] >= 0.1) | (fund_data1['complex_log_return'] <= -0.1)].values.tolist()
    # logger.info(kgs)
    # for x in kgs:
    #     update_secucodes.append(x[0])
    # update_secucodes = list(set(update_secucodes))
    # if len(update_secucodes) > 0:
    if fund_data.empty:
        logger.info('无数据更新')
        # datss = '{}只基金的单位净值出现异常：{}'.format(len(update_secucodes), str(update_secucodes))
        # SendMailUtil.SendMailUtil.send_msg('基金单位净值出现异常', datss)
        # get_email(updata_secucode)
        # logger.info('updata_secucode: {}'.format(update_secucodes))
        # update_specific_funds_return('request_id', 'tyep', update_secucodes)
    else:
        update_secucode = fund_data['secucode'].tolist()
        logger.info('updata_secucode: {}'.format(update_secucode))
        update_specific_funds_return('request_id', 'tyep', update_secucode)

