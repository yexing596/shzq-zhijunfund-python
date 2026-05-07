from app.model.basic_func import *
from app.repository.MF_Awards import *
from app.repository.fund_change_new import get_all_hist_convert_last
from app.repository.manager_funds import *
from app.common.log import logger
from app.utils import *
import pandas as pd


def sync_manager_awards(request_id, type):
    #hist_converts = get_all_hist_convert()
    #dict_dfa, dfa = get_fund_change_codes(hist_converts)

    hist_converts = get_all_hist_convert_last()
    dict_dfa, dfa = get_fund_change_codes(hist_converts)
    dict_secucode = dfa[['old_innercode', 'new_innercode']].set_index(['old_innercode'])['new_innercode'].to_dict()
    df_fund_information = get_all_hist_funds()[['innercode', 'secucode']].set_index(['innercode'])['secucode'].to_dict()
    data_mf_awards = get_mf_awards_datas()
    data_mf_awards['fund_code'] = data_mf_awards['fund_code'].apply(
        lambda x: dict_secucode[x] if x in list(dict_secucode.keys()
                                                ) else x)
    dast3 = data_mf_awards[(data_mf_awards['fund_code'].isnull()) & (data_mf_awards['manager_name'].notnull())].copy()
    dast3['manager_code'] = dast3['manager_code'].astype('int64')
    dast1 = data_mf_awards[data_mf_awards['fund_code'].notnull()].copy()
    dast1['fund_code'] = dast1['fund_code'].astype('int64')
    dast1['fund_code'] = dast1['fund_code'].apply(
        lambda x: df_fund_information[x] if x in list(df_fund_information.keys()) else None)
    dast2 = dast1[dast1["fund_code"].notnull()].values.tolist()
    dts = list()
    for i in dast2:
        dk = i[:-2]
        dast = get_manager_code_name(i[0], i[4])
        logger.info(str(dast))
        if len(dast) > 1:
            for x in dast:
                k = dk + [x[1], x[0]]
                dts.append(k)
        elif len(dast) == 1:
            i[-2] = dast[0][1]
            i[-1] = dast[0][0]
            dts.append(i)

    df = pd.DataFrame(dts, columns=dast1.columns.tolist())
    df = df.append(dast3, ignore_index=True)
    DbHandleUtil.save('manager_awards', df, 'zhijunfund', ext_sql="""truncate manager_awards""")
    return {'if_success': 'success'}

if __name__ == '__main__':
    print('V')
    df = sync_manager_awards('request_id', 'type')
