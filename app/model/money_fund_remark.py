# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
货币基金评述
@author: Administrator
"""
from __future__ import division
import math
import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta

from app.repository.fund_type import get_fund_type
from app.repository.mf_mfweeklyyieldavg import get_mfweeklyyieldavg, get_mfweeklyyieldavg_by_date


def money_fund_remark(request_id, type, fund_innercode, end_date):
    try:
        # fund_innercode = 9943
        remark = ""
        remark1 = ""
        # 储备数据
        code = fund_innercode
        # 基金列表
        funds = get_fund_type()
        fund_info = funds.query("InnerCode == %s" % code)
        # listed_state = fund_info['ListedState'].values[0]
        # 央行1年定期利息
        bank_one_year = 1.5 / 100
        # 央行活期利息
        bank_huoqi = 0.35 / 100
        # 近期7天年化收益率统计
        rev = get_mfweeklyyieldavg(code)
        rev = rev.sort_values(by='EndDate').tail(1)
        if len(rev) > 0:
            # 计算需要的一些数据
            rev_1 = rev['weeklyyieldavg_1'].values[0]
            rev_1_rank_ratio = (rev['rank_1'] / rev['rank_all_num_1']).values[0]
            rev_12 = rev['weeklyyieldavg_12'].values[0]
            rev_12_rank_ratio = (rev['rank_12'] / rev['rank_all_num_12']).values[0]

            if ~np.isnan(rev_12):
                remark = remark + "该基金是货币市场基金，近1年七日年化收益率平均为<span class='red'>%s%%</span>。" % round(rev_12 * 100, 2)
                if rev_12 > bank_one_year:
                    remark = remark + "该收益率<span class='red'>超过</span>央行1年定期利率。"
                else:
                    if rev_12 > bank_huoqi:
                        remark = remark + "该收益率虽没有跑赢央行1年定期利率，但<span class='red'>相比活期利息还是有优势的</span>。"
                    else:
                        remark = remark + "<span class='green'>该收益率低于活期利息</span>。"
                if rev_1 > rev_12:
                    remark = remark + "近期收益率有<span class='red'>走高</span>的迹象。"
                if rev_1 < rev_12:
                    remark = remark + "近期收益率有<span class='green'>走弱</span>的迹象。"
                if rev_12_rank_ratio < 0.3:
                    remark1 = remark1 + "与同类型货基相比，收益率优势明显，可以<span class='red'>重点关注</span>。"
                elif (rev_12_rank_ratio <= 0.7) & (rev_12_rank_ratio >= 0.3):
                    remark1 = remark1 + "与同类型货基相比，收益率优势不明显。"
                else:
                    remark1 = remark1 + "与同类型货基相比，收益率排名靠后。"
            elif ~np.isnan(rev_1):
                remark = remark + "该基金是货币市场基金，近1月七日年化收益率平均为<span class='red'>%s%%</span>。" % round(rev_1 * 100, 2)
                if rev_1 > bank_one_year:
                    remark = remark + "该收益率<span class='red'>超过</span>央行1年定期利率。"
                else:
                    if rev_1 > bank_huoqi:
                        remark = remark + "该收益率虽没有跑赢央行1年定期利率，但<span class='red'>高于活期利息</span>。"
                    else:
                        remark = remark + "<span class='green'>该收益率低于活期利息</span>。"
                if rev_1_rank_ratio < 0.3:
                    remark1 = remark1 + "与同类型货基相比，收益率优势明显，可以<span class='red'>重点关注</span>。"
                elif (rev_1_rank_ratio <= 0.7) & (rev_1_rank_ratio >= 0.3):
                    remark1 = remark1 + "与同类型货基相比，收益率优势不明显。"
                else:
                    remark1 = remark1 + "与同类型货基相比，收益率排名靠后。"
            else:
                remark = remark + "该基金是货币市场基金，暂无近7日年化收益率数据。"
        else:
            remark = remark + "该基金是货币市场基金，暂无近7日年化收益率数据。"
        return [remark, remark1]
    except:
        return ["该基金数据不足，暂无总结。"]


if __name__ == '__main__':
    ss = money_fund_remark(2410)
    # print("V")
