import sys
import time
import json
import numpy as np
import datetime
import pandas as pd
import threading
from app.utils import *
from app.common.log import logger
from app.repository.index_components_weight import *
from app.repository.LC_IndexComponentsWeight import *
from app.repository import SecuMain
from app.repository import HK_SecuMain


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
            thread = threading.Thread(target=get_index_componentsweight, args=(sql,))
            threads.append(thread)
            thread.start()
        for th in threads:
            th.join()
        batch += 1
        left = batchs - batch
        print(
            ' ---------------------------------------------------->  total batchs %s  left %s  <------------------------------------------------------- ' % (
            batchs, left) + '\n')

def get_index_componentsweight(datac):
    indexcode = datac[0]
    innercode = datac[1]
    index_code = datac[2]
    max_end_time = datac[3]

    if 0 < innercode <= 1000000:
        secucode = SecuMain.get_secucodes([innercode])['SecuCode'].tolist()[0]
    elif 1000000 < innercode <= 2000000:
        secucode = HK_SecuMain.get_secucodes([innercode])['secucode'].tolist()[0]
    elif 7000000 < innercode <= 10000000:
        secucode = ''

    if secucode != '':
        df = get_data_index_components_weight(indexcode, innercode, max_end_time)
        if len(df)>0:
            df['stock_code'] = secucode
            df['index_code'] = index_code
            df = df[['index_code', 'stock_code', 'end_date', 'weight', 'info_source']]
            DbHandleUtil.save('index_components_weight', df, 'zhijunfund', ext_sql=None,
                              del_data=False)
        logger.info('index_code: {},{} 完成'.format(index_code, secucode))



def sync_index_componentsweight():
    all_indexcodes = get_index_components_weight_all_indexcode()
    zz_index = [[8882, '000929'], [8891, '000934'], [8895, '000936'], [8898, '000937'], [8883, '000930'],
                [8886, '000931'], [8887, '000932'], [8894, '000935'], [8890, '000933'], [8879, '000928']]
    all_indexcodes= zz_index+all_indexcodes
    for x in all_indexcodes:
        index_code = x[1]
        max_end_time = get_max_updata_time(index_code)
        max_updata_time = get_index_components_weight_max_end_time(x[0])
        if max_end_time < max_updata_time:
            data = [x + [index_code, max_end_time] for x in get_index_components_weight_all_InnerCode(x[0])]
            threadControl(data, 20)
        else:
            logger.info('index_innercode:{} 没有数据更新'.format(x))






if __name__ == '__main__':
    sync_index_componentsweight()


