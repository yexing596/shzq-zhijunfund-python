import pandas as pd
import numpy as np
from app.repository.fund_manager_information import *
from app.model.fund_manager_review_v15 import *

def calculate_manager_key_holding(request_id, type):

    managers = get_fund_managers()
    manager_codes = managers['PersonalCode'].tolist()
    for i in np.arange(len(manager_codes)):
        manager_code = manager_codes[i]
        start = pd.to_datetime('2000-03-01')
        end = pd.to_datetime('2020-12-31')
        date_list = pd.date_range(start, end + pd.offsets.QuarterBegin(1), freq='Q')
        for date in date_list:
            manager_keystocks = get_manager_top10_stock(request_id, type, manager_code, date)



    return manager_keystocks


# def get_manager_keystock(manager_code):



if __name__ == '__main__':
    request_id = '11111111111'
    type = '111111111111'
    manager_code = 101014299
    date = '2005-03-31'
    calculate_manager_key_holding()