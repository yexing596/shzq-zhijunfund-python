import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.qdii_keybond import *
from app.repository.MF_QDIIPortfolioDetail import get_key_qdii_bonds_by_date, get_key_qdii_bonds_by_fund, \
    get_last_qdii_keybond_date
from app.utils import *
from app.common.log import logger


def get_top10_keybonds(df):
    df = df.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    df = df.groupby('report_date').apply(lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
    return df


def sync_qdii_keybond(request_id, type,is_all=False):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='qdii_keybond')
        # last_keybond = get_last_qdii_keybond(secucode)
        if max_updatetime.empty or is_all:
            df = get_key_qdii_bonds_by_fund(main_innercodes)
            if not df.empty:
                df = get_top10_keybonds(df)
                df = fill_shares_changes(df, share_name='volume', share_change='volume_change',
                                         asset_name='bond_code', port_type=0)
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_keybond', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_qdii_keybond_date(main_innercodes, max_updatetime)
            df = get_key_qdii_bonds_by_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keybonds(df)
                df = fill_shares_changes(df, share_name='volume', share_change='volume_change',
                                         asset_name='bond_code', port_type=0)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keybond', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keybond
                                                 where secucode = '%s' 
                                                 and report_date > '%s'
                                                 """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_keybond', df, 'zhijunfund',
                                      ext_sql="""delete from qdii_keybond
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}


if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_qdii_keybond(request_id, type,True)
    print("over")

