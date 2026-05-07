import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.qdii_keystock import *
from app.repository.MF_QDIIPortfolioDetail import get_key_qdii_stocks_by_date, get_key_qdii_stocks_by_fund, \
    get_last_qdii_keystock_date
from app.utils import *
from app.common.log import logger


def sync_qdii_keystock(request_id, type, init=False):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='qdii_keystock')
        # last_keystock = get_last_qdii_keystock(secucode)
        if init or max_updatetime.empty:
            df = get_key_qdii_stocks_by_fund(main_innercodes)
            if not df.empty:
                df = get_top10_keyassets(df)
                # df1为stock_innercode非空并且在港交所、上交所、深交所的股票
                df1 = df[(~df['stock_innercode'].isnull()) & (df['secumarket'].isin([72, 83, 90]))]
                # df2为stock_innercode是空或不在港交所、上交所、深交所的股票
                df2 = df[df['stock_innercode'].isnull() | ~df['secumarket'].isin([72, 83, 90])]
                df1 = df1.drop(['stock_code', 'stock_abbr'], axis=1)
                if not df1.empty:
                    df1 = combine_keystock_info(df1, standard=38)
                df = df1.append(df2)
                df = df.drop(['secumarket'], axis=1)
                df = df.reset_index(level=0, drop=True)
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=0)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=0)
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_keystock', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_qdii_keystock_date(main_innercodes, max_updatetime)
            df = get_key_qdii_stocks_by_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keyassets(df)
                df1 = df[(~df['stock_innercode'].isnull()) & (df['secumarket'].isin([72, 83, 90]))]
                df2 = df[df['stock_innercode'].isnull() | ~df['secumarket'].isin([72, 83, 90])]
                df1 = df1.drop(['stock_code', 'stock_abbr'], axis=1)
                if not df1.empty:
                    df1 = combine_keystock_info(df1, standard=38)
                df = df1.append(df2)
                df = df.drop(['secumarket'], axis=1)
                df = df.reset_index(level=0, drop=True)
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=0)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=0)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keystock', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keystock 
                                                 where secucode = '%s' 
                                                 and report_date > '%s'
                                                 """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keystock', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keystock 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}


if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_qdii_keystock(request_id, type)
