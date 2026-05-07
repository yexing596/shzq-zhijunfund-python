import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta
from app.repository.MFE_FundTagChange import *
from app.repository.MFE_FundTagChange_FB import *
from app.repository.MFE_FundTag import get_fund_label_category
from app.repository.fund_information import get_fund_secucodes, get_fund_innercodes
from app.model.basic_func import *
from app.utils import *
from app.common.log import logger
from app.repository.SHZQ_FundTagChangeNew import *
from app.repository.SHZQ_FundTagChange import get_shzq_fundtag_cpsx, get_shzq_hist_fundtag_cpsx



def sync_fund_labels(request_id, type):
    fund_labels = get_all_fund_labels()
    innercodes = fund_labels['InnerCode'].unique().tolist()
    fund_info = get_fund_secucodes(innercodes)
    fund_labels = pd.merge(fund_labels, fund_info, on='InnerCode', how='left')
    fund_labels.loc[fund_labels['first_label_code'] == 13110, 'label'] = fund_labels['label'] + '换手率'
    fund_labels.loc[fund_labels['first_label_code'] == 13112, 'label'] = fund_labels['label'] + '仓位波动'
    fund_labels = fund_labels[~((fund_labels['first_label_code'] == 13420) & (fund_labels['label_code'] == 1342010))]
    fund_labels = fund_labels[~((fund_labels['first_label_code'] == 13440) & (fund_labels['label_code'] == 1344010))]
    # 20250807 fund_labels 表增加字段 FundTagCode
    fund_labels = fund_labels[['InnerCode', 'SecuCode', 'label', 'label_code']]
    fund_fb_theme_labels = get_fb_theme_fund_labels()
    fund_fb_operate_labels = get_fb_operate_fund_labels()
    fund_fb_labels = fund_fb_theme_labels.append(fund_fb_operate_labels)
    fund_fb_labels = fund_fb_labels.reset_index(level=0, drop=True)
    secucodes = fund_fb_labels['SecuCode'].unique().tolist()
    fund_info2 = get_fund_innercodes(secucodes)
    fund_fb_labels = pd.merge(fund_fb_labels, fund_info2, on='SecuCode', how='left')
    fund_fb_labels = fund_fb_labels[['InnerCode', 'SecuCode', 'label', 'label_code']]
    fund_labels = fund_labels.append(fund_fb_labels)

    # 20250807 注释下面两行：因为SHZQ_FundTagChangeNew的数据合并到SHZQ_FundTagChange
    # fund_shzq_labels = get_shzq_fund_labels()
    # fund_labels = fund_labels.append(fund_shzq_labels)

    ##产品属性标签  20250807 增加标签 1213、1019、1020、1021、1022、1023
    # 20251104 增加标签-发布表 SHZQ_PubFundTagChange
    shzq_fundtag_cpsx = get_shzq_fundtag_cpsx()
    fund_labels = fund_labels.append(shzq_fundtag_cpsx)

    fund_labels['EndDate'] = datetime.today().strftime('%Y-%m-%d')
    fund_labels = fund_labels.dropna()
    fund_labels = fund_labels.rename(columns={'label_code': 'FundTagCode'})
    DbHandleUtil.save('fund_labels', fund_labels, 'zhijunfund', ext_sql="""delete from fund_labels""")
    return {'if_success': 'sucess'}


def sync_fund_label_category(request_id, type):
    df = get_fund_label_category()
    df.loc[df['first_label_type'] == '基金换手率', 'label'] = df['label'] + '换手率'
    df.loc[df['first_label_type'] == '持股仓位波动（3年）', 'label'] = df['label'] + '仓位波动'
    df['first_label_type'] = df['first_label_type'].replace({'普通FOF': 'FOF细分', '养老目标日期FOF': 'FOF细分',
                                                             '养老目标风险FOF': 'FOF细分'})
    df['first_row'] = 1
    df['priority'] = 1
    priorities = {'产品属性': 1, '运作特征': 1, '（全）规模属性（绝对50%）': 1, '（全）价值属性（规模依赖绝对50%）': 1,
                  '份额类别': 1, '主题': 2, '券种属性': 2, '商品QDII': 2, '基金换手率': 2,
                  '投资区域': 3, '币种类别': 3, '持股仓位波动（3年）': 3, '概念': 2, 'FOF细分': 2}
    df['priority'] = df.first_label_type.map(priorities)

    DbHandleUtil.save('fund_label_category', df, 'zhijunfund', ext_sql="""delete from fund_label_category""")
    return {'if_success': 'sucess'}


def sync_fund_hist_labels(request_id, type):
    hist_labels = get_all_hist_fund_labels()
    hist_converts = get_all_hist_convert()
    last_innercode_list = hist_converts['last_innercode'].tolist()
    del_innercodes = list(set(last_innercode_list))
    hist_converts = hist_converts.rename(columns={'innercode': 'current_innercode', 'last_innercode': 'InnerCode'})
    hist_labels = hist_labels.merge(hist_converts[['current_innercode', 'InnerCode']], on='InnerCode', how='left')
    hist_labels.loc[~hist_labels['current_innercode'].isnull(), 'InnerCode'] = hist_labels['current_innercode']
    # hist_labels = hist_labels.drop('current_innercode', axis=1)
    innercodes = hist_labels['InnerCode'].unique().tolist()
    fund_info = get_fund_secucodes(innercodes)
    fund_labels = pd.merge(hist_labels, fund_info[['SecuCode', 'InnerCode']], on='InnerCode', how='left')
    fund_labels = fund_labels[~(fund_labels['InnerCode'].isin(del_innercodes))]
    fund_labels.loc[fund_labels['first_label_code'] == 13110, 'label'] = fund_labels['label'] + '换手率'
    fund_labels.loc[fund_labels['first_label_code'] == 13112, 'label'] = fund_labels['label'] + '仓位波动'
    fund_labels = fund_labels[~((fund_labels['first_label_code'] == 13420) & (fund_labels['label_code'] == 1342010))]
    fund_labels = fund_labels[~((fund_labels['first_label_code'] == 13440) & (fund_labels['label_code'] == 1344010))]
    fund_labels = fund_labels[['SecuCode', 'start_date', 'end_date', 'label']]
    fund_labels = fund_labels.rename(columns={'SecuCode': 'secucode'})
    fund_shzq_labels = get_shzq_hist_fund_labels()
    fund_labels = fund_labels.append(fund_shzq_labels)
    ##产品属性标签历史
    shzq_hist_fundtag_cpsx = get_shzq_hist_fundtag_cpsx()
    fund_labels = fund_labels.append(shzq_hist_fundtag_cpsx)

    fund_labels = fund_labels.dropna(subset=['secucode'])
    DbHandleUtil.save('fund_hist_labels', fund_labels, 'zhijunfund', ext_sql="""delete from fund_hist_labels""")
    return {'if_success': 'sucess'}


if __name__ == '__main__':
    # df = sync_fund_labels(request_id = '111', type = '222')
    sync_fund_hist_labels('request_id', 'type')
    print("V")

