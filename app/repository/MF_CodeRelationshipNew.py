import pandas as pd
from app.utils import *


def find_fund_first_innercode():
    query = "select InnerCode, RelatedInnerCode from MF_CodeRelationshipNew where CodeDefine = 29"
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    query = "select innercode InnerCode, listed_state ListedState from fund_type;"
    inf_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#    inf_data = inf_data.query("ListedState in (1, 9)")

    df = inf_data.merge(data, on='InnerCode')

    ret = list()
    for i in df.RelatedInnerCode:
        tmp = i
        while tmp in data.InnerCode.tolist():
            tmp = data.loc[data['InnerCode'] == tmp, 'RelatedInnerCode'].values[0]
        ret.append(tmp)
    df['FirstInnerCode'] = ret
    return df


def find_fund_last_all_innercode():
    query = "select InnerCode, RelatedInnerCode, StartDate from MF_CodeRelationshipNew where CodeDefine = 29"
    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    query = "select InnerCode, ListedState from fund_information"
    inf_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # inf_data = inf_data.query("ListedState==1")

    df = inf_data.merge(data, on='InnerCode')
    df_orig = df.copy()
    df_orig = df_orig.rename(columns={'StartDate': 'LastStartDate'})
    ret_innercode = list()
    ret_sd = list()
    for i in df.RelatedInnerCode:
        res_inn = list()
        res_sd = list()
        tmp = i
        res_inn.append(tmp)
        res_sd.append(df.loc[df['RelatedInnerCode'] == tmp, 'StartDate'].values[0])
        while tmp in data.InnerCode.tolist():
            sd_tmp = data.loc[data['InnerCode'] == tmp, 'StartDate'].values[0]
            tmp = data.loc[data['InnerCode'] == tmp, 'RelatedInnerCode'].values[0]
            res_inn.append(tmp)
            res_sd.append(sd_tmp)
        ret_innercode.append(res_inn)
        ret_sd.append(res_sd)
    df['all_last_innercode'] = ret_innercode
    df['all_last_startdate'] = ret_sd
    out = list()
    for idx, group in df.iterrows():
        if len(group['all_last_innercode']) > 1:
            for nb in range(len(group['all_last_innercode'])):
                out_s = list()
                out_s.append(group['InnerCode'])
                out_s.append(group['all_last_innercode'][nb])
                out_s.append(group['all_last_startdate'][nb])
                out.append(out_s)
        else:
            out_s = list()
            out_s.append(group['InnerCode'])
            out_s.append(group['all_last_innercode'][0])
            out_s.append(group['all_last_startdate'][0])
            out.append(out_s)
    result = pd.DataFrame(out, columns=['InnerCode', 'LastInnerCode', 'StartDate'])
    result = result.merge(df_orig[['InnerCode', 'LastStartDate']], how='left')
    return result
