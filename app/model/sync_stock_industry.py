

import datetime
import numpy as np
import pandas as pd
import math
from app.utils import *
from app.common.log import logger
from app.model.basic_func import *

def quantity_split(source_data):
    # 获取总共多少条数据
    count = len(source_data)
    # 需要进行遍历的次数，向上取整
    row = math.ceil(count/20000)
    # 遍历生成数据文件
    logger.info('个数：{}'.format(count))
    for i in range(row):
        df = source_data[20000 * i: 20000 * (i+1)]
        DbHandleUtil.save('stock_industry', df, 'zhijunfund', ext_sql=None,
                          del_data=False)

def list_value(list):
    if len(list) == 0:
        value = np.nan
    else:
        value = list[0]
    return value
# 根据class 获取对饮的name
def hkstock_polymerization_process2(df):
    df['first_industry'] = list_value(df.loc[df['class'] == 1, 'industry'].tolist())
    df['second_industry'] = list_value(df.loc[df['class'] == 2, 'industry'].tolist())
    df['third_industry'] = list_value(df.loc[df['class'] == 3, 'industry'].tolist())
    df['fourth_industry'] = list_value(df.loc[df['class'] == 4, 'industry'].tolist())

    return df

def sync_stock_industry():

    # 创业板
    sql2 = """
            select  LCEI.Standard standard, SM.InnerCode innercode, SM.SecuCode secucode,
                       SM.SecuAbbr name_abbr, SM.SecuMarket secumarket, SM.ListedSector listed_sector,
                       SM.ListedState listed_state, LCEI.FirstIndustryName first_industry,
                       LCEI.SecondIndustryName second_industry, LCEI.ThirdIndustryName third_industry,
               LCEI.InfoPublDate info_date,LCEI.IfExecuted if_executed,
                       LCEI.FourthIndustryName fourth_industry
                       from SecuMain SM join LC_STIBExgIndustry  LCEI
                       on SM.CompanyCode = LCEI.CompanyCode
                       and SM.ListedSector = 7
                        and LCEI.Standard in (22,24,28,37,38)
            """
    hkstock2 = pd.read_sql(sql2, DbUtil.get_conn('jydb'))
    logger.info('科创：{}'.format(len(hkstock2.index)))
    if len(hkstock2.index) != 0:
        DbHandleUtil.save('stock_industry', hkstock2, 'zhijunfund', ext_sql='delete from stock_industry ',
                          del_data=False)



    #主板和创业板
    sql = """
        select  LCEI.Standard standard, SM.InnerCode innercode, SM.SecuCode secucode,
                   SM.SecuAbbr name_abbr, SM.SecuMarket secumarket, SM.ListedSector listed_sector,
                   SM.ListedState listed_state, LCEI.FirstIndustryName first_industry,
                   LCEI.SecondIndustryName second_industry, LCEI.ThirdIndustryName third_industry,
           LCEI.InfoPublDate info_date ,LCEI.IfPerformed if_executed,
                   LCEI.FourthIndustryName fourth_industry
                   from SecuMain SM join LC_ExgIndustry  LCEI
                   on SM.CompanyCode = LCEI.CompanyCode
                   and SM.ListedSector in (1,6,8)
                    and LCEI.Standard in (24,22,28,37,38)        
        """
    stock_data = pd.read_sql(sql, DbUtil.get_conn('jydb'))
    logger.info('主板和创业：{}'.format(len(stock_data.index)))
    quantity_split(stock_data)


    # 港股1
    sql3 = """
        select  HKEI.CompanyCode companycode,HKEI.Standard standard, HKSM.InnerCode innercode,
                HKSM.SecuCode secucode, HKSM.SecuAbbr name_abbr, HKSM.SecuMarket secumarket,
                HKSM.ListedSector listed_sector, HKSM.ListedState listed_state, HKEI2.Classification class,
                HKEI2.IndustryName industry, HKEI.ExcuteDate info_date,HKEI.IfExecuted if_executed
                from HK_SecuMain HKSM join HK_ExgIndustry HKEI
                on HKSM.CompanyCode = HKEI.CompanyCode
                and HKSM.SecuCategory in (3,53,51)
                and HKSM.ListedSector in (1,6)
                and HKEI.Standard in (22, 24, 28)
                join HK_IndustryCategory HKEI2
                on HKEI.IndustryNum = HKEI2.IndustryNum          
        """
    hkstock_ggs = pd.read_sql(sql3, DbUtil.get_conn('jydb'))
    logger.info('港股 (22, 24, 28)：{}'.format(len(hkstock_ggs.index)))
    hkstock_gg = hkstock_ggs.groupby(['companycode', 'standard']).apply(hkstock_polymerization_process2)
    hkstock_industry = hkstock_gg.set_index(['companycode', 'standard']).reset_index(drop=False)
    # 删除目标列
    hkstock_industry = hkstock_industry.drop(['industry', 'class', 'companycode'], axis=1)
    # 去重，重置索引
    hkstock_industry.drop_duplicates(inplace=True)
    hkstock_industry.reset_index(drop=True)
    quantity_split(hkstock_industry)


    # 港股2
    sql4 = """
        select  HKEI.Standard standard, HKSM.InnerCode innercode,
                HKSM.SecuCode secucode, HKSM.SecuAbbr name_abbr, HKSM.SecuMarket secumarket,
                HKSM.ListedSector listed_sector, HKSM.ListedState listed_state, HKEI2.FirstIndustryName first_industry,
                HKEI2.SecondIndustryName second_industry, HKEI2.ThirdIndustryName third_industry, HKEI.ExcuteDate info_date,
                HKEI2.FourthIndustryName fourth_industry,HKEI.IfExecuted if_executed
                from HK_SecuMain HKSM join HK_ExgIndustry HKEI
                on HKSM.CompanyCode = HKEI.CompanyCode
                and HKSM.SecuCategory in (3,53,51)
                and HKSM.ListedSector in (1,6)
                and HKEI.Standard in (37,38)
                join CT_IndustryType HKEI2
                on HKEI.IndustryNum = HKEI2.IndustryNum              
                 and HKEI2.IfEffected = 1
        """
    hkstock_ggsc = pd.read_sql(sql4, DbUtil.get_conn('jydb'))
    logger.info('港股 (37,38)：{}'.format(len(hkstock_ggsc.index)))
    quantity_split(hkstock_ggsc)



if __name__ == '__main__':
    sync_stock_industry()
    # k = get_max_stockindustry_updatetime()
    # print(k)










