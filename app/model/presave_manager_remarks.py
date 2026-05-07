# -*- coding: utf-8 -*-
"""
Created on Mon Nov  9 16:02:01 2020

@author: shau
"""
from app.repository import fund_manager_type_topsis as fmtt
from app.model import fund_manager_profile_remark as pro
from app.model import fund_manager_prefer_remark as pre
from app.model import fund_manager_return_remark as ret
from app.model import fund_manager_company_remark as com
import pandas as pd
from app.utils import *


def get_manager_remarks(manager_info):
    """
    Note: manager_info is single-row DataFrame containing 'PersonalCode' and 'Name'
    """
    manager_code = manager_info['PersonalCode']
    manager_name = manager_info['Name']
    profile = pro.fund_manager_profile(1, 1, manager_code)
    style = pre.manager_preference(manager_code)
    performance = ret.manager_performance(manager_code)
    company = com.manager_company(manager_code)

    data = {'manager_code': manager_code, 'manager_name': manager_name,
            'report_date': (pd.to_datetime('today') - pd.offsets.QuarterEnd(1)).strftime("%Y-%m-%d"),
         'profile': profile, 'performance': performance,
         'style': style, 'company': company}
    df = pd.DataFrame(data=data)

    return df


# save all listed managers' remarks
def save_manager_remarks():
    manager_list = fmtt.get_all_listed_managers()
    for index, row in manager_list.iterrows():
        res = get_manager_remarks(row)
        DbHandleUtil.save('manager_remarks', res)

    pass


if __name__ == '__main__':
    # miccheck = fund_manager_return(1, 1, 101001185, 1)
    # miccheckr = fund_manager_risk(1, 1, 101001185, 1)
    mic = save_manager_remarks()
    pass
