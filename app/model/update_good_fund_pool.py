import pandas as pd
import numpy as np
import scipy.stats as sts
from app.repository.fund_type import get_funds_types
from app.repository.fund_information import get_main_code_lfp
from app.repository.fund_rating_portfolio_analysis import get_portfolio_analysis_by_codes, get_portfolio_analysis
from app.repository.MF_FundStyleComp import get_fundstyle
from app.utils import *
from app.common.log import logger

good_funds = pd.read_excel('2021年5月优选基金.xlsx', dtype={'SecuCode': str}, encoding='gbk')

good_funds_dup = good_funds[good_funds.duplicated(subset=['SecuCode'])]

good_funds = good_funds.drop_duplicates(subset=['SecuCode'], keep='first')

code_list = good_funds['SecuCode'].unique().tolist()

fund_type = get_funds_types(code_list)

good_funds = pd.merge(good_funds, fund_type, on='SecuCode', how='left')

# 加上fund_type列
good_funds['fund_type'] = good_funds['first_class_type'] + '-' + good_funds['second_class_type']
good_funds.loc[good_funds['first_class_type'] == '股票型', 'fund_type'] = '股票型'
good_funds = good_funds.drop(['first_class_type', 'second_class_type'], axis=1)
good_funds = good_funds.sort_values(by=['fund_type'])

# 加上MainCode, ChiName列
query = """select SecuCode, MainCode, ChiName
        from fund_information 
        where SecuCode in %s
        """ % (str(tuple(code_list)).replace(',)', ')'))
maincodes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

good_funds = pd.merge(good_funds, maincodes, on='SecuCode', how='left')

# 加上星级列
query = """
select SecuCode, stars
from fund_rating_topsis
where SecuCode in %s
and IfQuarterEnd = 1
and period = 3
and month_date = (
select max(month_date) from fund_rating_topsis 
where IfQuarterEnd = 1
and month_date > '2020-06-30')
""" % (str(tuple(code_list)).replace(',)', ')'))

stars = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

good_funds = pd.merge(good_funds, stars, on='SecuCode', how='left')

# 加上

def get_label(fund, w):
    """
    :param fund:
    :param w: w = 0 表示section , w=1 表示style, w=2 表示theme
    :return:
    """
    tmp = get_fundstyle(fund)
    tmp = tmp[tmp.FundStyleTypeCode.isin([1010, 1013, 1014, 1110, 1111, 1310])]
    tmp.loc[tmp['FundStyleTypeCode'] == 1111, 'FundStyleName'] = '久期：' + tmp.loc[
        tmp['FundStyleTypeCode'] == 1111, 'FundStyleName']
    if w == 0:
        return tmp[tmp.FundStyleTypeCode.isin([1110])].FundStyleName.tolist()
    elif w == 1:
        return tmp[tmp.FundStyleTypeCode.isin([1014, 1013, 1310, 1111])].FundStyleName.tolist()
    elif w == 2:
        return tmp[tmp.FundStyleTypeCode.isin([1010])].FundStyleName.tolist()


section = list()
style = list()
theme = list()
for idx, group_ in good_funds.groupby('InnerCode'):
    print(idx)
    tmp1 = get_label(idx, 0)
    if len(tmp1) > 0:
        section.append(tmp1)
    else:
        pa = get_portfolio_analysis(idx)
        pa = pa.query("period==0")
        if len(pa) > 0:
            ind_lst = list()
            ind_1 = pa['industry_1'].values[0]
            ind_2 = pa['industry_2'].values[0]
            ind_3 = pa['industry_3'].values[0]
            if ind_1 is None:
                pass
            else:
                ind_lst.append(ind_1)
            if ind_2 is None:
                pass
            else:
                ind_lst.append(ind_2)
            if ind_3 is None:
                pass
            else:
                ind_lst.append(ind_3)
            section.append(ind_lst)
        else:
            section.append([])

    tmp2 = get_label(idx, 1)
    style.append(tmp2)
    tmp3 = get_label(idx, 2)
    theme.append(tmp3)

good_funds = good_funds.sort_values(by='InnerCode')
good_funds['section'] = section
good_funds['style'] = style
good_funds['theme'] = theme
good_funds['Version'] = 'v0'
good_funds['Pub_day'] = pd.to_datetime('2021-05-07')
good_funds = good_funds.sort_values(by=['fund_type'])
good_funds.to_excel('good_funds_202105.xlsx')
good_funds = good_funds.rename(columns={'stars': 'Stars'})
good_funds = good_funds[['Version', 'Pub_day', 'InnerCode', 'SecuCode', 'MainCode', 'ChiName', 'Stars',
                         'fund_type', 'fund_type_2', 'section', 'style', 'theme']]
good_funds['Stars'] = good_funds['Stars'].astype('int', errors='ignore')
good_funds['InnerCode'] = good_funds['InnerCode'].astype('int', errors='ignore')
good_funds['section'] = good_funds['section'].astype('str')
good_funds['style'] = good_funds['style'].astype('str')
good_funds['theme'] = good_funds['theme'].astype('str')
good_funds = good_funds.astype('object')
# for i in code_list:
#     logger.info(i)
#     good_fund = good_funds[good_funds['SecuCode'].isin(['161908', '310518'])]
#     logger.info(good_fund.T)
#     DbHandleUtil.save('good_fund_pools', good_fund)


DbHandleUtil.save('good_fund_pools', good_funds, 'zhijunfund')

new = pd.read_excel('/Users/yunongwu/Desktop/new.xlsx', dtype={'secucode': str, 'maincode': str})
new = new.iloc[:, 1:]

DbHandleUtil.save('good_funds_for_allocation', new, 'zhijunfund')

