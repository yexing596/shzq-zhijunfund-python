import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.model.sync_fund_keyfund import get_holding_fund_info
from app.repository.fund_keyfund import *
from app.repository.fund_type import get_funds_types
from app.repository.MF_FundPortifolioDetail import get_funddetail_by_fund, get_funddetail_by_date, \
    get_last_funddetail_date
from app.utils import *
from app.common.log import logger


def sync_fund_funddetail(request_id, type, init=False):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='fund_funddetail')
        # last_reportdate = get_last_reportdate(secucode, table_name='fund_funddetail')
        if max_updatetime.empty or init:
            # df中有report_date,fund_innercode,shares,market_value,ratio_nv,info_date,if_manager_fund
            df = get_funddetail_by_fund(main_innercodes)
            if not df.empty:
                # 为现存secucode添加first_class_type,second_class_type
                df = get_holding_fund_info(df, funds, hist_converts)
                if df.empty:
                    continue
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='fund_code', port_type=1)
                df['secucode'] = secucode
                df = df.drop('shares_change', axis=1)
                DbHandleUtil.save('fund_funddetail', df, 'zhijunfund',
                          ext_sql="""delete from fund_funddetail 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_funddetail_date(main_innercodes, max_updatetime)
            df = get_funddetail_by_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_holding_fund_info(df, funds, hist_converts)
                if df.empty:
                    continue
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='fund_code', port_type=1)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    df = df.drop('shares_change', axis=1)
                    DbHandleUtil.save('fund_funddetail', df, 'zhijunfund',
                                      ext_sql="""delete from fund_funddetail 
                                                 where secucode = '%s' 
                                                 and report_date > '%s'
                                                 """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    df = df.drop('shares_change', axis=1)
                    DbHandleUtil.save('fund_funddetail', df, 'zhijunfund',
                                      ext_sql="""delete from fund_funddetail 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}

def sync_hist_sync_fund_funddetail():
    sync_fund_funddetail('request_id', 'type', init=True)

if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    # result = sync_fund_keystock(request_id, type)




