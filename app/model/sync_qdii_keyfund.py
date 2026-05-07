import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.MF_QDIIPortfolioDetail import get_key_qdii_funds_by_date, get_key_qdii_funds_by_fund, \
    get_last_qdii_keyfund_date
from app.utils import *
from app.common.log import logger


def sync_qdii_keyfund(request_id, type, init=False):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='qdii_keyfund')
        # last_reportdate = get_last_reportdate(secucode, table_name='qdii_keyfund')
        if max_updatetime.empty or init:
            df = get_key_qdii_funds_by_fund(main_innercodes)
            if not df.empty:
                df = get_top10_keyassets(df)
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_keyfund', df, 'zhijunfund',
                          ext_sql="""delete from qdii_keyfund 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_qdii_keyfund_date(main_innercodes, max_updatetime)
            df = get_key_qdii_funds_by_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keyassets(df)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keyfund', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keyfund 
                                                 where secucode = '%s' 
                                                 and report_date > '%s'
                                                 """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keyfund', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keyfund 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}

def sync_hist_qdii_keyfund():
    sync_qdii_keyfund('request_id', 'type', init=True)

if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_qdii_keyfund(request_id, type)