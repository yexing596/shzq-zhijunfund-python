import pandas as pd
from app.model.basic_func import *
from app.repository.fund_information import get_all_hist_funds
from app.repository.MF_Awards import get_update, whole_new_df
from app.repository.fund_awards import get_fund_awards
from app.utils import *
from app.repository.fund_change_new import get_all_hist_convert, get_all_hist_convert_last
import numpy as np
from app.common.log import logger

#whole update
# def sync_fund_awards(request_id, type):
#     hist_converts = get_all_hist_convert()
#     dict_secucode = get_fund_change_codes(hist_converts)  # 新旧inner_code 和新旧secucode配对，输出为dict
#     df = whole_new_df()
#     df['fund_code'] = df['secucode_mixed'].map(dict_secucode)  # df更新表里map dict_secucode
#     df[['secucode_mixed', 'fund_code']] = df[['secucode_mixed', 'fund_code']].fillna(method='ffill', axis=1)
#     df.drop('secucode_mixed', axis=1, inplace=True)
#     DbHandleUtil.save('fund_awards', df, 'funddata', ext_sql='delete from fund_awards')
#
#     return {'if_success': 'sucess'}
#



def sync_fund_awards(request_id, type):

    # info_date,appraisal_org_code,appraisal_org,year,company_code,winner_type,award_code,award_name,secucode_mixed
    update = get_update()
    if not update.empty:
        #hist_converts = get_all_hist_convert()
        hist_converts = get_all_hist_convert_last()
        # dict_secucode是字典{newsecucode:oldsecucode},dfa:new_innercode,old_innercode,new_secucode,old_secucode
        dict_secucode, dfa = get_fund_change_codes(hist_converts)
        #更新表表单
        update['fund_code'] = update['secucode_mixed'].map(dict_secucode)  # update更新表里map dict_secucode
        update[['secucode_mixed', 'fund_code']] = update[['secucode_mixed', 'fund_code']].fillna(method='ffill', axis=1)
        update.drop('secucode_mixed', axis=1, inplace=True)
        update_dict = update.to_dict(orient='index')
        #全新表表单
        df = whole_new_df()
        df['fund_code'] = df['secucode_mixed'].map(dict_secucode)  # df更新表里map dict_secucode
        df[['secucode_mixed', 'fund_code']] = df[['secucode_mixed', 'fund_code']].fillna(method='ffill', axis=1)
        df.drop('secucode_mixed', axis=1, inplace=True)
        # 将update更新到df中
        for i in update_dict:
            fund_code = update_dict[i]['fund_code']
            df_fund_awards = df.loc[df['fund_code'] == fund_code]
            if not df_fund_awards.empty:
                DbHandleUtil.save('fund_awards', df, 'zhijunfund',
                ext_sql="""delete from fund_awards where fund_code = '{code}'""".format(code=fund_code))

        return {'if_success': 'success'}
    else:
        fund_awards = get_fund_awards()
        if fund_awards.empty:
            hist_converts = get_all_hist_convert()
            dict_secucode, dfa = get_fund_change_codes(hist_converts)
            df = whole_new_df()
            df['fund_code'] = df['secucode_mixed'].map(dict_secucode)  # df更新表里map dict_secucode
            df[['secucode_mixed', 'fund_code']] = df[['secucode_mixed', 'fund_code']].fillna(method='ffill', axis=1)
            df.drop('secucode_mixed', axis=1, inplace=True)
            DbHandleUtil.save('fund_awards', df, 'zhijunfund')
            return {'if_success': 'success'}
        else:
            return {'if_success': 'no update'}

if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    df = sync_fund_awards(request_id, type)
    # result = sync_fund_keystock(request_id, type)




