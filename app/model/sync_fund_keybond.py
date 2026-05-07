import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_keybond import *
from app.repository.MF_BondPortifolioDetail import *
from app.utils import *
from app.common.log import logger
from app.repository.fund_type import get_all_funds_type


def sync_fund_keybond(request_id, type):
    funds = get_all_hist_funds()
    # funds = funds[funds['secucode']=='013279']
    hist_converts = get_all_hist_convert()
    table_name = 'fund_keybond'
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
        max_updatetime = get_max_updatetime(secucode, table_name)
        if max_updatetime.empty:
            if fund_first_type != 'FOF':
                # report_date,bond_code,volume,market_value,bond_abbr,ratio_nv,if_in_convertible_term,info_date
                df = get_key_bonds_by_fund(main_innercodes)
            else:
                df = get_key_bonds_by_fof(main_innercodes)
            if not df.empty:
                df = get_top10_keybonds(df)
                if df.empty:
                    continue
                # 持仓变化
                df = fill_shares_changes(df, share_name='volume', share_change='volume_change',
                                         asset_name='bond_code', port_type=0)
                df['secucode'] = secucode
                # df = df.drop('volume_change', axis=1)
                DbHandleUtil.save('fund_keybond', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_date(main_innercodes, max_updatetime)
            if fund_first_type != 'FOF':
                df = get_key_bonds_by_date(main_innercodes, max_updatetime)
            else:
                df = get_key_bonds_by_fof_and_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keybonds(df)
                if df.empty:
                    continue
                df = fill_shares_changes(df, share_name='volume', share_change='volume_change',
                                         asset_name='bond_code', port_type=0)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    # df = df.drop('volume_change', axis=1)
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_keybond', df, 'zhijunfund',
                                  ext_sql="""delete from fund_keybond 
                                             where secucode = '%s'
                                             and report_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_keybond', df, 'zhijunfund',
                                      ext_sql="""delete from fund_keybond 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)
    return {'if_success': 'sucess'}



if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    # result = sync_fund_keystock(request_id, type)



