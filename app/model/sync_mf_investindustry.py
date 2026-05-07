import time

import pandas as pd
import numpy as np
import datetime
import threading
from app.utils import *
from app.common.log import logger
from app.model.basic_func import *
from app.repository.fund_change import *
from app.repository.MF_InvestIndustry import *
from app.repository.fund_information import *




def get_mf_investindustry(request_id, type):

    #获取转型的innercode
    hist_converts = get_all_hist_convert()
    funds = get_all_hist_funds()
    datas = [x+[hist_converts] for x in funds[['innercode', 'secucode']].values.tolist()]
    threadControl(datas, 20)

def get_data(data):
    innercode = data[0]
    secucode = data[1]
    hist_converts =data[2]
    while True:
        try:
            main_innercodes = get_main_innercodes(hist_converts, innercode)
            max_time = get_mf_investindustry_updatetime(secucode)
            df = get_investindustry_updated_dates(main_innercodes, max_time)
            if df.empty:
                logger.info('完成{},{},为空'.format(innercode,secucode))
            else:
                df['secucode'] = secucode
                DbHandleUtil.save('mf_investindustry', df, 'zhijunfund', ext_sql=None,
                                  del_data=False)
                logger.info('完成{},{},个数{}'.format(innercode, secucode, len(df.index)))
            break
        except Exception as e:
            logger.info(e)
            time.sleep(5)
            continue


def threadControl(data,threadnum):

    datas =data
    # 初始化批数
    batch = 0
    array_sql = datas
    batchs = len(array_sql) / threadnum
    max_loop = len(array_sql)
    while max_loop >= 0:
        if max_loop <= threadnum:
            sqls = array_sql
            max_loop = -1
        else:
            sqls = array_sql[0:threadnum]
            array_sql = array_sql[threadnum:max_loop]
            max_loop -= threadnum

        # 初始化线程池
        threads = []
        for sql in sqls:
            thread = threading.Thread(target=get_data, args=(sql,))
            threads.append(thread)
            thread.start()
        for th in threads:
            th.join()
        batch += 1
        left = batchs - batch
        print(
            ' ---------------------------------------------------->  total batchs %s  left %s  <------------------------------------------------------- ' % (
            batchs, left) + '\n')




if __name__ == '__main__':
    # get_mf_investindustry()
    # main_innercodes =[1099]
    # max_time = '1998-1-1'
    # df = get_investindustry_updated_dates(main_innercodes, max_time)
    # print(df)
    # 1099 1005 1103 1098
    print('V')