import pandas as pd
import numpy as np
from app.model.sync_fund_keystock import *
from app.repository.qdii_keystock import *
from app.repository.MF_QDIIPortfolioDetail import get_key_qdii_stocks_by_date, get_key_qdii_stocks_by_fund
from app.utils import *
from app.common.log import logger


def sync_qdii_keystock(request_id, type):
    funds = get_all_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['SecuCode'].iloc[i]
        logger.info(secucode)
        innercode = funds['InnerCode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        last_keystock = get_last_qdii_keystock(secucode)
        if last_keystock.empty:
            df = get_key_qdii_stocks_by_fund(main_innercodes)
            if not df.empty:
                df = get_top10_keystocks(df)
                df1 = df[(~df['StockInnerCode'].isnull()) & (df['secumarket'].isin([72, 83, 90]))]
                df2 = df[df['StockInnerCode'].isnull() | ~df['secumarket'].isin([72, 83, 90])]
                df2 = df2.drop(['StockInnerCode', 'secumarket'], axis=1)
                df1 = df1.drop(['stock_code', 'stock_abbr'], axis=1)
                if not df1.empty:
                    df1 = combine_keystock_info(df1)
                df = df1.append(df2)
                df = df.drop('secumarket', axis=1)
                df = df.reset_index(level=0, drop=True)
                df = fill_shares_changes(df)
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_keystock', df, 'zhijunfund')
        else:
            last_date = last_keystock['report_date'].iloc[0]
            df = get_key_qdii_stocks_by_date(main_innercodes, last_date)
            if not df.empty:
                df = get_top10_keystocks(df)
                df1 = df[(~df['StockInnerCode'].isnull()) & (df['secumarket'].isin([72, 83, 90]))]
                df2 = df[df['StockInnerCode'].isnull() | ~df['secumarket'].isin([72, 83, 90])]
                df2 = df2.drop(['StockInnerCode'], axis=1)
                df1 = df1.drop(['stock_code', 'stock_abbr'], axis=1)
                if not df1.empty:
                    df1 = combine_keystock_info(df1)
                df = df1.append(df2)
                df = df.drop('secumarket', axis=1)
                df = df.reset_index(level=0, drop=True)
                df = fill_shares_changes(df)
                df = df[df['report_date'] != last_date]
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_keystock', df, 'zhijunfund')

    return {'if_success': 'sucess'}


if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_qdii_keystock(request_id, type)
