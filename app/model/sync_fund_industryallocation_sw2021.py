import pandas as pd
import numpy as np
import threading
from app.model.basic_func import *
from app.repository.fund_type import get_all_funds_type
from app.repository.MF_KeyStockPortfolio import get_key_stocks_by_fund
from app.repository.MF_StockPortfolioDetail import get_stockdetail_by_fund
from app.repository.LC_ExgIndustry import get_industry_port_use_zhijunfund
from app.utils import *
from app.common.log import logger


def calculate_industry_allocation(df, secucode, port_type):
    # 获取行业分类，并计算每个行业的ratio_nv和market_value
    stock_innercodes = df['stock_innercode'].unique().tolist()
    standards = [22, 24, 28, 37, 38]
    for standard in standards:
        # 获取每个standard的行业数据
        while True:
            try:
                stock_industries = get_industry_port_use_zhijunfund(standard=standard, innercodes=stock_innercodes)
                break
            except Exception as e:
                logger.info(str(e))
                continue
        df_industry = pd.merge(df, stock_industries,
                      left_on='stock_innercode', right_on='innercode', how='left')
        df_industry['industry'] = df_industry['industry'].fillna('其他')
        industry_allocation = df_industry.groupby(['report_date', 'industry'])\
                            [['ratio_nv', 'market_value']].sum().reset_index()
        industry_allocation['secucode'] = secucode
        industry_allocation['standard'] = standard
        industry_allocation['port_type'] = port_type
        while True:
            try:
                DbHandleUtil.save('fund_industryallocation', industry_allocation, 'zhijunfund',
                                  ext_sql="""delete from fund_industryallocation where secucode = '%s'
                                  and port_type = %s and standard = %s""" % (secucode, port_type, standard))
                break
            except Exception as e:
                logger.info(str(e))
                continue


    logger.info(str(secucode)+ ' '+'succeed')


def get_kcshares_industry_data(data):
    secucode = data[0]
    logger.info(secucode)
    innercode = data[1]
    hist_converts =data[2]
    fund_types = data[3]
    while True:
        try:
            main_innercodes = get_main_innercodes(hist_converts, innercode)
            break
        except Exception as e:
            logger.info(str(e))
            continue
    fund_type = fund_types[fund_types['secucode'] == secucode]
    fund_first_type = fund_type['first_class_type'].iloc[0]
    # if fund_first_type != 'QDII':
    for port_type in range(2):
        if port_type == 0:
            while True:
                try:
                    df = get_key_stocks_by_fund(main_innercodes)
                    if not df.empty:
                        df = get_top10_keyassets(df)
                        calculate_industry_allocation(df, secucode, port_type)
                    else:
                        logger.info(str(secucode) + ' ' + 'succeed_empty')
                    break
                except Exception as e:
                    logger.info(str(e))
                    continue
        else:
            while True:
                try:
                    df = get_stockdetail_by_fund(main_innercodes)
                    if not df.empty:
                        calculate_industry_allocation(df, secucode, port_type)
                    else:
                        logger.info(str(secucode) + ' ' + 'succeed_empty')
                    break
                except Exception as e:
                    logger.info(str(e))
                    continue


def threadControl(data, threadnum):
    datas = data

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
            thread = threading.Thread(target=get_kcshares_industry_data, args=(sql,))
            threads.append(thread)
            thread.start()
        for th in threads:
            th.join()
        batch += 1
        left = batchs - batch
        logger.info(
            ' ---------------------------------------------------->  total batchs %s  left %s  <------------------------------------------------------- ' % (
                batchs, left) + '\n')

def sync_fund_industryallocation_sw2021():
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()
    fund_types = get_all_funds_type()
    secucodes = funds[['secucode', 'innercode']].values.tolist()
    datas = [x+[hist_converts, fund_types] for x in secucodes]
    threadControl(datas, 50)


if __name__ =='__main__':
    #funds = sync_fund_industryallocation_sw2021()
    print('funds')
