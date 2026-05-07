
import datetime
import pandas as pd
import numpy as np
import threading
from app.model.basic_func import *
from app.utils import *
from app.common.log import logger
from app.repository.stock_valuation import *

# pd.options.display.max_columns = None


#更新数据

def get_pepb_information():
    yesterday = (datetime.date.today() + datetime.timedelta(days=-1)).strftime('%Y-%m-%d')

    #主板
    zb_sql1 = """
                select  distinct SM.SecuCode as secucode
                from SecuMain SM join LC_DIndicesForValuation  LCEI
                       on SM.InnerCode = LCEI.InnerCode
                       and SM.ListedSector in  (1,6)
        """
    zstock = pd.read_sql(zb_sql1, DbUtil.get_conn('jydb'))['secucode'].tolist()
    zstock_data = [(x, yesterday) for x in zstock]
    threadControl(zstock_data, 40, zstock_testa)
    logger.info('zstock插入完成')

    # 科创搜索
    sql1 = """
        select   distinct SM.SecuCode as secucode
               from SecuMain SM join LC_STIBDIndiForValue  LCEI
               on SM.InnerCode = LCEI.InnerCode
               and SM.ListedSector = 7
    """
    kcstock = pd.read_sql(sql1, DbUtil.get_conn('jydb'))['secucode'].tolist()
    kcstock_data = [(x, yesterday) for x in kcstock]
    print(len(kcstock_data))
    threadControl(kcstock_data, 40, kcstock_testa)
    logger.info('kcstock插入完成')

    # #港股
    hk_sql1 = """
                select  distinct SM.SecuCode as secucode
            from HK_SecuMain SM join QT_HKDailyQuoteIndex  LCEI
                   on SM.InnerCode = LCEI.InnerCode
                   and SM.SecuCategory in  (3,51, 53)
    """
    hkstock = pd.read_sql(hk_sql1, DbUtil.get_conn('jydb'))['secucode'].tolist()
    hkstock_data = [(x,yesterday) for x in hkstock]
    threadControl(hkstock_data, 40, hkstock_testa)
    logger.info('hkstock插入完成')

    return {'if_success': 'success'}



def zstock_testa(stock_data):
    stock_code = stock_data[0]
    yesterday = stock_data[1]
    # while True:
    # try:
    max_times = get_stock_valuation_max_updatatime(stock_code)
    query1 = """
                          select  LCEI.InnerCode as innercode,SM.SecuCode as secucode,LCEI.TotalMV as totalmv,LCEI.TradingDay as tradingday,LCEI.PE as pe,LCEI.PB as pb,LCEI.PS as ps,LCEI.PSTTM as psttm,LCEI.DividendRatioLYR as dividendratio,LCEI.DividendRatio as dividendratioLyr,
                          LCEI.NegotiableMV as negotiablemv_direct
                       from SecuMain SM join LC_DIndicesForValuation  LCEI
                       on SM.InnerCode = LCEI.InnerCode
                       and SM.ListedSector in (1,6)
                        and  LCEI.TradingDay >'{}'   and LCEI.TradingDay <= '{}'
                        and  SM.SecuCode='{}'
                            """.format(max_times, yesterday, stock_code)

    query2 = """
                        select  sm.SecuCode as secucode, lns.NonResiSharesJY nonresisharesjy, lns.EndDate as tradingday
                        from LC_ShareStru lns
                            inner join
                            SecuMain sm
                            on lns.CompanyCode = sm.CompanyCode
                            and sm.SecuCode ='{}'
                            and sm.SecuCategory = 1
                            and lns.EndDate >= (select date('{}') - interval 8 month)
                        """.format(stock_code, max_times)

    query3 = """
                        select  sm.SecuCode as secucode, qp.ClosePrice, qp.TradingDay as tradingday
                        from QT_Performance qp
                            inner join
                            SecuMain sm
                            on qp.InnerCode = sm.InnerCode
                            and sm.SecuCode = '{}'
                            and sm.SecuCategory = 1
                        where qp.TradingDay <= '{}'
                        and qp.TradingDay > '{}'
                        """.format(stock_code, yesterday, max_times)

    stock_data = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    floats_data = pd.read_sql(query2, DbUtil.get_conn('jydb'))
    prices_data = pd.read_sql(query3, DbUtil.get_conn('jydb'))
        #     break
        # except:
        #     continue
    if not stock_data.empty and not prices_data.empty:
        floapc_data = floats_data.merge(prices_data, on=['secucode', 'tradingday'], how='outer')
        floapc_datas = floapc_data.sort_values('tradingday', ascending=True)
        floapc_datas = floapc_datas.fillna(method='ffill')
        floapc_datas['negotiablemv'] = floapc_datas['nonresisharesjy'] * floapc_datas['ClosePrice']
        stock_lt = floapc_datas[['secucode','tradingday','nonresisharesjy','negotiablemv']]
        datak = stock_data.merge(stock_lt, on=['secucode', 'tradingday'], how='left')
        datak = datak.sort_values('tradingday', ascending=True)
        datak['nonresisharesjy'] =datak['nonresisharesjy'].fillna(method='ffill')
        datak['negotiablemv'] =datak['negotiablemv'].fillna(method='ffill')
        t = 0
        # while t < 10:
        #     try:
        datak['negotiablemv_direct'] = datak['negotiablemv_direct'].apply(lambda x: format(x, '0.4f'))
        datak['totalmv'] = datak['totalmv'].apply(lambda x: format(x, '0.4f'))
        datak['totalmv'] = datak['totalmv'].replace({'nan': np.nan})
        DbHandleUtil.save('stock_valuation', datak, 'zhijunfund', ext_sql=None,
                          del_data=False)
        logger.info('zstock: {},{}'.format(stock_code, len(datak.index)))
            #     return datak
            #     break
            # except Exception as e:
            #     t = t+1
            #     continue
    else:
        logger.info(stock_code)


def kcstock_testa(stock_data):
    stock_code = stock_data[0]
    yesterday = stock_data[1]
    t = 0
    # while t < 10:
    #     try:
    max_times = get_stock_valuation_max_updatatime(stock_code)
    query1 = """
                  select  LCEI.InnerCode as innercode,SM.SecuCode as secucode,LCEI.TotalMV as totalmv,LCEI.TradingDay as tradingday,LCEI.PETTM as pe,LCEI.PB as pb,LCEI.PS as ps,LCEI.PSTTM as psttm,LCEI.DividendRatio as dividendratio,LCEI.DividendRatioTTM as dividendratioLyr,
        LCST.NegotiableMV as negotiablemv ,LCEI.NegotiableMV as negotiablemv_direct
                   from SecuMain SM join LC_STIBDIndiForValue  LCEI
                   on SM.InnerCode = LCEI.InnerCode
                   and SM.ListedSector = 7
                    join LC_STIBPerformance  LCST
                    on SM.InnerCode = LCST.InnerCode
                   and LCST.TradingDay = LCEI.TradingDay
                    and  LCEI.TradingDay >'{}'   and LCEI.TradingDay <= '{}'
                            and SM.SecuCode='{}'
                            """.format(max_times, yesterday, stock_code)
    kcstock_data = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    kcstock_data['negotiablemv_direct'] = kcstock_data['negotiablemv_direct'].apply(lambda x: format(x, '0.4f'))
    kcstock_data['totalmv'] = kcstock_data['totalmv'].apply(lambda x: format(x, '0.4f'))
    kcstock_data['totalmv'] = kcstock_data['totalmv'].replace({'nan': np.nan})
    DbHandleUtil.save('stock_valuation', kcstock_data, 'zhijunfund', ext_sql=None,
                      del_data=False)
    logger.info('kcstock: {},{}'.format(stock_code, len(kcstock_data.index)))
        #     break
        # except:
        #     t = t+1
        #     continue

def hkstock_testa(stock_data):
    stock_code = stock_data[0]
    yesterday = stock_data[1]
    t = 0
    # while t < 10:
    #     try:
    max_times = get_stock_valuation_max_updatatime(stock_code)
    query1 = """
                  select  LCEI.InnerCode as innercode,SM.SecuCode as secucode,LCEI.HKStkMV as totalmv,LCEI.TradingDay as tradingday,LCEI.PETTM as pe,LCEI.PB as pb,LCEI.PS as ps,null as psttm,LCEI.DividendRatioFY as dividendratio,LCEI.DividendRatioRW as dividendratioLyr,
        LCEI.NegotiableMV as negotiablemv_direct
                       from HK_SecuMain SM join QT_HKDailyQuoteIndex  LCEI
                       on SM.InnerCode = LCEI.InnerCode
                       and SecuCategory in  (3,51,53)
                              and  LCEI.TradingDay >'{}'   and LCEI.TradingDay <= '{}'
                            and SM.SecuCode='{}'
                            """.format(max_times, yesterday, stock_code)
    hkstock_data = pd.read_sql(query1, DbUtil.get_conn('jydb'))
    hkstock_data['negotiablemv_direct'] = hkstock_data['negotiablemv_direct'].apply(lambda x: format(x, '0.4f'))
    hkstock_data['totalmv'] = hkstock_data['totalmv'].apply(lambda x: format(x, '0.4f'))
    hkstock_data['totalmv'] = hkstock_data['totalmv'].replace({'nan': np.nan})
    DbHandleUtil.save('stock_valuation', hkstock_data, 'zhijunfund', ext_sql=None,
                      del_data=False)
    logger.info('hkstock: {},{}'.format(stock_code, len(hkstock_data.index)))
        #     break
        # except:
        #     t = t+1
        #     continue

def threadControl(data,threadnum,lms):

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
            thread = threading.Thread(target=lms, args=(sql,))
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
    # pd.options.display.max_columns = None
    df = get_pepb_information()
    # stock_data = ['688981', yesterday]
    # df = kcstock_testa(stock_data)


