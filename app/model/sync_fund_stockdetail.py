import pandas as pd
import numpy as np
from app.repository.fund_stockdetail import *
from app.model.basic_func import *
from app.repository.MF_StockPortfolioDetail import get_stockdetail_by_date, get_stockdetail_by_fund, get_last_date, \
    get_stockdetail_by_fof, get_stockdetail_by_fof_and_date
from app.utils import *
from app.common.log import logger
from app.repository.fund_type import get_all_funds_type


def sync_fund_stockdetail(request_id, type, init=False):
    funds = get_all_hist_funds()
    # funds = funds[funds['secucode']=='013279']
    hist_converts = get_all_hist_convert()
    fund_types = get_all_funds_type()  # secucode,maincode,first_class_type,listed_state

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode'] == secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        max_updatetime = get_max_updatetime(secucode, table_name='fund_stockdetail')
        # last_stockdetail = get_last_stockdetail(secucode)
        if init or max_updatetime.empty:
            if fund_first_type != 'FOF':
                # report_date,info_date,stock_innercode,shares,ratio_nv,market_value
                df = get_stockdetail_by_fund(main_innercodes)
            else:
                df = get_stockdetail_by_fof(main_innercodes)
            if not df.empty:
                df = combine_keystock_info(df, standard=38)  # 添加了stock_secucode,stock_abbr,industry
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=1)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=1)
                df['secucode'] = secucode
                DbHandleUtil.save('fund_stockdetail', df, 'zhijunfund')
        else:
            # last_date = last_stockdetail['report_date'].iloc[0]
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_date(main_innercodes, max_updatetime)  # 更新的report_date前一个report_date
            if fund_first_type != 'FOF':
                df = get_stockdetail_by_date(main_innercodes, max_updatetime)
            else:
                df = get_stockdetail_by_fof_and_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = combine_keystock_info(df, standard=38)
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=1)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=1)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_stockdetail', df, 'zhijunfund',
                                      ext_sql="""delete from fund_stockdetail 
                                             where secucode = '%s' 
                                             and report_date > '%s'
                                             """ % (secucode, last_date), del_data=True)

                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_stockdetail', df, 'zhijunfund',
                                      ext_sql="""delete from fund_stockdetail 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)
    return {'if_success': 'sucess'}


if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_fund_stockdetail(request_id, type)