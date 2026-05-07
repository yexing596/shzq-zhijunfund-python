import numpy as np
import pandas as pd
from app.model.basic_func import *
from app.repository.mf_mfweeklyyield import *
# from app.repository.fund_change import get_all_hist_convert
from app.repository.fund_information import get_monetary_funds, get_monetary_funds_by_codes
from app.repository.MF_MFNetValue import *

from app.utils import *
from app.common.log import logger


def sync_mf_mfweeklyyield(request_id, type, secucodes=None):
    if secucodes:
        monetary_funds = get_monetary_funds_by_codes(secucodes)
    else:
        monetary_funds = get_monetary_funds()
    if monetary_funds.empty:
        return {'if_success': 'no update'}
    logger.info('number of monetary funds to update: %s' % len(monetary_funds))
    for i in np.arange(len(monetary_funds)):
        secucode = monetary_funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = monetary_funds['innercode'].iloc[i]
        max_updatetime = get_max_updatetime(secucode, table_name='mf_mfweeklyyield')
        if max_updatetime.empty:
            df = get_monetary_fund_weeklyyield(innercode)
            if df.empty:
                continue
            df['secucode'] = secucode
            df = df[['secucode', 'end_date', 'daily_profit', 'latest_weeklyyield', 'involved_days']]
            DbHandleUtil.save('mf_mfweeklyyield', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_weeklyyield_date(innercode, max_updatetime)
            df = get_weeklyyield_by_date(innercode, max_updatetime)
            if df.empty:
                continue
            if not last_date.empty:
                last_date = last_date['end_date'].iloc[0]
                df['secucode'] = secucode
                df = df[['secucode', 'end_date', 'daily_profit', 'latest_weeklyyield', 'involved_days']]
                DbHandleUtil.save('mf_mfweeklyyield', df, 'zhijunfund',
                                  ext_sql="""delete from mf_mfweeklyyield 
                                             where secucode = '%s' 
                                             and end_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
            else:
                df['secucode'] = secucode
                df = df[['secucode', 'end_date', 'daily_profit', 'latest_weeklyyield', 'involved_days']]
                DbHandleUtil.save('mf_mfweeklyyield', df, 'zhijunfund',
                                  ext_sql="""delete from mf_mfweeklyyield 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=True)

    return {'if_success': 'success'}


if __name__ == '__main__':
    # result = sync_mf_mfweeklyyield(request_id='111', type='1111')
    print('V')