import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_type import get_funds_types
from app.repository.MF_FundPortifolioDetail import get_key_funds_by_fund, get_key_funds_by_date, \
    get_last_funddetail_date, get_last_keyfund_date
from app.repository.fund_hist_type import get_fund_hist_types
from app.utils import *
from app.common.log import logger


def get_holding_fund_info(df, funds, hist_converts):

    current_innercodes = pd.merge(df[['fund_innercode']], hist_converts[['innercode', 'last_innercode']],
             left_on='fund_innercode', right_on='last_innercode', how='left')
    #current_innercodes.loc[current_innercodes['innercode'].isnull(), 'innercode'] = current_innercodes['fund_innercode']
    current_innercodes['innercode'] = current_innercodes[['fund_innercode', 'innercode']].fillna(method='ffill', axis=1)
    innercodes = np.asarray(current_innercodes['innercode'])
    fund_info = funds[funds['innercode'].isin(innercodes)]
    fund_info = pd.merge(current_innercodes, fund_info, on='innercode', how='left')
    fund_info = fund_info[['secucode', 'fund_innercode']]
    fund_info = fund_info.drop_duplicates(subset=['secucode'], keep='first')
    fund_info = fund_info.dropna(subset=['secucode'])  # MF_FundPortifolioDetail的FundInnerCode有可能存在港股基金
    if not fund_info.empty:
        fund_codes = fund_info['secucode'].tolist()
        fund_types = get_fund_hist_types(fund_codes)
        fund_types = fund_types.sort_values(by='start_date')
        # fund_types = get_funds_types(fund_codes)

        fund_info = fund_info.rename(columns={'secucode': 'fund_code'})
        df = pd.merge(df, fund_info, on='fund_innercode', how='left')
        df = pd.merge_asof(df, fund_types, by='fund_code',
                                  left_on='report_date', right_on='start_date',
                                  direction='backward')
        df = df.drop(['fund_innercode', 'start_date'], axis=1)
    else:
        df = pd.DataFrame()
    return df


# def test(df, funds, hist_converts):
#     current_innercodes = df.set_index(['fund_innercode'])
#     hist_converts = hist_converts.set_index(['last_innercode'])
#     funds = funds.set_index(['innercode'])
#     current_innercodes = pd.merge(df, hist_converts,
#              left_on='fund_innercode', right_on='last_innercode', how='left')
#     current_innercodes['innercode'] = current_innercodes[['fund_innercode', 'innercode']].fillna(method='ffill', axis=1).astype('object')
#     #current_innercodes[current_innercodes['innercode'].isna()]
#     innercodes = np.asarray(current_innercodes['innercode'])
#     fund_info = funds[funds.index.isin(innercodes)]
#     fund_info = pd.merge(current_innercodes, fund_info, on='innercode', how='left', right_index=True)
#     fund_info = fund_info[['secucode', 'fund_innercode']]
#     fund_info = fund_info.drop_duplicates(subset=['secucode'], keep='first')
#     fund_info = fund_info.dropna(subset=['secucode'])  # MF_FundPortifolioDetail的FundInnerCode有可能存在港股基金
#     if not fund_info.empty:
#         fund_codes = fund_info['secucode'].tolist()
#         fund_types = get_funds_types(fund_codes)
#         fund_info = pd.merge(fund_info, fund_types[['secucode', 'first_class_type', 'second_class_type']].set_index(['secucode']),
#                              on='secucode', how='left', right_index=True)
#         fund_info = fund_info.rename(columns={'secucode': 'fund_code'}).set_index(['fund_innercode'])
#         df = pd.merge(df, fund_info, on='fund_innercode', how='left', right_index=True)
#         df = df.drop('fund_innercode', axis=1)
#     else:
#         df = pd.DataFrame()
#
#     return df


def sync_fund_keyfund(request_id, type, init=False):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='fund_keyfund')
        if max_updatetime.empty or init:
            # df中有report_date,fund_innercode,shares,market_value,ratio_nv,info_date,if_manager_fund
            df = get_key_funds_by_fund(main_innercodes)
            if not df.empty:
                df = get_top10_keyassets(df)
                # 添加fund_code(current_secucode),first_class_type,second_class_type,删除fund_innercode
                # df = test(df, funds, hist_converts)
                df = get_holding_fund_info(df, funds, hist_converts)
                if df.empty:
                    continue
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='fund_code', port_type=0)
                df['secucode'] = secucode
                # df = df.drop('shares_change', axis=1)
                DbHandleUtil.save('fund_keyfund', df, 'zhijunfund',
                          ext_sql="""delete from fund_keyfund 
                                             where secucode = '%s'
                                             """ % (secucode), del_data=False)
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            last_date = get_last_keyfund_date(main_innercodes, max_updatetime)
            df = get_key_funds_by_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keyassets(df)
                df = get_holding_fund_info(df, funds, hist_converts)
                # df = test(df, funds, hist_converts)
                if df.empty:
                    continue
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='fund_code', port_type=0)
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    # df = df.drop('shares_change', axis=1)
                    DbHandleUtil.save('fund_keyfund', df, 'zhijunfund', ext_sql="""delete from fund_keyfund 
                                             where secucode = '%s' 
                                             and report_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    # df = df.drop('shares_change', axis=1)
                    DbHandleUtil.save('fund_keyfund', df, 'zhijunfund', ext_sql="""delete from fund_keyfund 
                                                                                     where secucode = '%s'
                                                                                     """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}

def sync_hist_sync_fund_keyfund():
    sync_fund_keyfund('request_id', 'type', init=True)


if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    # result = sync_fund_keystock(request_id, type)