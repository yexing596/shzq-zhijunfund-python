import pandas as pd
import numpy as np
import datetime
from app.model.basic_func import *
from app.repository.fund_change import *
from app.repository.MF_SharesChange import *
from app.utils import *
from app.common.log import logger
import math


def quantity_split(source_data):
    # 获取总共多少条数据
    count = len(source_data)
    # 需要进行遍历的次数，向上取整
    row = math.ceil(count/20000)
    # 遍历生成数据文件
    logger.info(source_data.columns.tolist())
    logger.info('数据库：{},个数：{}'.format('fund_shareschange', count))
    for i in range(row):
        logger.info((20000 * i, 20000 * (i+1)))
        df = source_data[20000 * i: 20000 * (i+1)]
        DbHandleUtil.save('fund_shareschange', df, 'zhijunfund', ext_sql=None,
                          del_data=False)


def sync_fund_shareschange():
    funds = get_all_hist_funds()[['innercode', 'secucode']]
    hist_converts = get_all_hist_convert()
    dc = hist_converts.set_index("last_innercode")["innercode"].to_dict()
    max_update_time = get_max_update_time()
    logger.info(max_update_time)
    yesterday = pd.to_datetime(datetime.date.today())
    if max_update_time < yesterday:
        data = get_fund_shareschange(max_update_time, yesterday)
        if not data.empty:
            data['innercode'] = data['innercode'].replace(dc)
            dfc = data.merge(funds, on='innercode', how='left')
            dfc = dfc.drop('innercode', axis=1)
            quantity_split(dfc)

if __name__ == '__main__':

    # result = sync_fund_shareschange()
    pass




