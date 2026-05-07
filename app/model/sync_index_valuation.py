
import datetime
import pandas as pd
import numpy as np
import threading
from app.model.basic_func import *
from app.utils import *
from app.common.log import logger



#获取上次更新的时间
def get_max_stockindustry_updatetime():
    query = """
            select max(tradingday) as tradingday
            from index_valuation
            """
    max_updatetime = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    max_updatetime = str(max_updatetime['tradingday'].tolist()[0])
    if max_updatetime == 'None':
        max_updatetime = '1999-12-30'
    return max_updatetime

#更新数据

def get_index_information():
    max_times = get_max_stockindustry_updatetime()
    yesterday = (datetime.date.today() + datetime.timedelta(days=-1)).strftime('%Y-%m-%d')

    sql1 = """
        select  distinct LCEI.IndexCode as index_code,SM.SecuCode as secucode
               from SecuMain SM join LC_IndexDerivative  LCEI
               on SM.InnerCode = LCEI.IndexCode
               and SM.SecuCategory = 4
               and  LCEI.TradingDay >'{}'   and LCEI.TradingDay <= '{}'
    """.format(max_times, yesterday)
    index_datas = pd.read_sql(sql1, DbUtil.get_conn('jydb'))[['index_code', 'secucode']].values.tolist()

    if len(index_datas) != 0:
        indexs_data = [(x, max_times, yesterday) for x in index_datas]
        if '801950' not in index_datas:
            indexs_data = indexs_data + [([801950, '801950'], max_times, yesterday)]
        if '801960' not in index_datas:
            indexs_data = indexs_data + [([801960, '801960'], max_times, yesterday)]
        if '801970' not in index_datas:
            indexs_data = indexs_data + [([801970, '801970'], max_times, yesterday)]
        if '801980' not in index_datas:
            indexs_data = indexs_data + [([801980, '801980'], max_times, yesterday)]
        threadControl(indexs_data, 10)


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
            thread = threading.Thread(target=testa, args=(sql,))
            threads.append(thread)
            thread.start()
        for th in threads:
            th.join()
        batch += 1
        left = batchs - batch
        print(
            ' ---------------------------------------------------->  total batchs %s  left %s  <------------------------------------------------------- ' % (
            batchs, left) + '\n')

def testa(stock_data):
    index_code = stock_data[0][0]
    secucode = stock_data[0][1]
    max_times = stock_data[1]
    yesterday = stock_data[2]

    sql1 = """
                        select  SM.SecuCode as index_code,LCEI.TotalMV as totalmv,LCEI.TradingDay as tradingday,LCEI.PE_TTM as pe,LCEI.PB_LF as pb,LCEI.PB_MRQ as pb_mrq,LCEI.PS_LYR as ps,LCEI.PS_TTM as ps_ttm,LCEI.DividendRatio as dividendratio,LCEI.PEG as peg,
                        LCEI.PCF_LYR as pcf_lyr,LCEI.PCF_TTM as pcf_ttm,LCEI.PE_LYR as pe_lyr, LCEI.NegotiableMV as negotiablemv
                               from SecuMain SM join LC_IndexDerivative  LCEI
                               on SM.InnerCode = LCEI.IndexCode
                               and SM.SecuCategory = 4
                               and  LCEI.TradingDay >'{}' and LCEI.TradingDay <= '{}'
                               and LCEI.IndexCode ='{}'
                    """.format(max_times, yesterday, index_code)
    index_data = pd.read_sql(sql1, DbUtil.get_conn('jydb'))
    logger.info('index_code: {},{}'.format(secucode, len(index_data.index)))
    DbHandleUtil.save('index_valuation', index_data, 'zhijunfund', ext_sql=None,
                      del_data=False)




if __name__ == '__main__':
    get_index_information()
    # testa(([5376, '801980'], '2021-12-15', '2021-12-16'))




