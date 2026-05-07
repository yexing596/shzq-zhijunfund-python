import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_sectorallocation import get_max_stocksector_updatetime
from app.repository.fund_type import get_all_funds_type
from app.repository.MF_KeyStockPortfolio import get_key_stocks_by_fund, get_key_stocks_by_dates, \
    get_keystock_updated_dates
from app.repository.MF_StockPortfolioDetail import get_stockdetail_by_dates, get_stockdetail_by_fund, \
    get_stockdetail_updated_dates
from app.repository.LC_ExgIndustry import get_industry_port_use_zhijunfund
from app.model.sync_fund_industryallocation import get_stockdetail_by_fof_and_dates, get_stockdetail_by_fof, \
    get_key_stocks_by_fof_and_dates, get_key_stocks_by_fof

from app.utils import *
from app.common.log import logger


def calculate_sector_allocation(df, secucode, port_type, if_delete):
    # 前十重仓股部门分类，并计算各个部门的ratio_nv,market_value
    stock_innercodes = df['stock_innercode'].unique().tolist()
    stock_sectors = get_industry_port_use_zhijunfund(standard='bk', innercodes=stock_innercodes)  # 获取各个股票部门分类
    df_sector = pd.merge(df, stock_sectors,
                  left_on='stock_innercode', right_on='innercode', how='left')
    df_sector['sector'] = df_sector['sector'].fillna('其他')
    sector_allocation = df_sector.groupby(['report_date', 'sector'])[['ratio_nv', 'market_value']].sum().reset_index()
    sector_allocation['secucode'] = secucode
    sector_allocation['port_type'] = port_type
    if if_delete:
        dates = pd.to_datetime(sector_allocation['report_date'].unique().tolist())
        DbHandleUtil.save('fund_sectorallocation', sector_allocation, 'zhijunfund',
                          ext_sql="""delete from fund_sectorallocation
                          where secucode = '%s' and port_type = %s and report_date in %s
                          """ % (secucode, port_type, str(tuple(dates)).replace(',)', ')')), del_data=True)
    else:
        DbHandleUtil.save('fund_sectorallocation', sector_allocation, 'zhijunfund')


def sync_fund_sectorallocation(request_id, type):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()
    fund_types = get_all_funds_type()
    port_types = [0, 1]
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode'] == secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        if fund_first_type != 'QDII基金':
            for port_type in port_types:
                max_updatetime = get_max_stocksector_updatetime(secucode, port_type)
                if port_type == 0:
                    if max_updatetime.empty:
                        if fund_first_type != 'FOF':
                            # df中有report_date,info_date,info_source,stock_innercode,shares,ratio_nv,market_value
                            df = get_key_stocks_by_fund(main_innercodes)
                            if not df.empty:
                                df = get_top10_keyassets(df)
                                calculate_sector_allocation(df, secucode, port_type, if_delete=False)
                        else:
                            df = get_key_stocks_by_fof(main_innercodes)
                            if not df.empty:
                                df = get_top10_keyassets(df)
                                calculate_sector_allocation(df, secucode, port_type, if_delete=False)
                    else:
                        max_updatetime = max_updatetime['update_time'].iloc[0]
                        updated_dates = get_keystock_updated_dates(main_innercodes, max_updatetime)
                        if not updated_dates.empty:
                            dates = updated_dates['report_date'].tolist()
                            if fund_first_type != 'FOF':
                                df = get_key_stocks_by_dates(main_innercodes, dates)
                                if not df.empty:
                                    df = get_top10_keyassets(df)
                                    calculate_sector_allocation(df, secucode, port_type, if_delete=True)
                            else:
                                df = get_key_stocks_by_fof_and_dates(main_innercodes, dates)
                                if not df.empty:
                                    df = get_top10_keyassets(df)
                                    calculate_sector_allocation(df, secucode, port_type, if_delete=True)
                else:
                    if max_updatetime.empty:
                        if fund_first_type != 'FOF':
                            df = get_stockdetail_by_fund(main_innercodes)
                            if not df.empty:
                                calculate_sector_allocation(df, secucode, port_type, if_delete=False)
                        else:
                            df = get_stockdetail_by_fof(main_innercodes)
                            if not df.empty:
                                calculate_sector_allocation(df, secucode, port_type, if_delete=False)
                    else:
                        max_updatetime = max_updatetime['update_time'].iloc[0]
                        updated_dates = get_stockdetail_updated_dates(main_innercodes, max_updatetime)
                        if not updated_dates.empty:
                            dates = updated_dates['report_date'].tolist()
                            if fund_first_type != 'FOF':
                                df = get_stockdetail_by_dates(main_innercodes, dates)
                                if not df.empty:
                                    calculate_sector_allocation(df, secucode, port_type, if_delete=True)
                            else:
                                df = get_stockdetail_by_fof_and_dates(main_innercodes, dates)
                                if not df.empty:
                                    calculate_sector_allocation(df, secucode, port_type, if_delete=True)


if __name__ == '__main__':
    ss = sync_fund_sectorallocation('request_id', 'type')