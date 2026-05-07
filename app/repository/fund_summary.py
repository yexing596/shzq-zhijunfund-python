import pandas as pd
import numpy as np

from app.utils import *

def get_fund_summary(maincode, end_date):
    try:
        query = """
        select maincode, report_date, asset_type, asset_style, industry_concentration,
        industry_preference, industry_stability, stock_holdingtime, bond_concentration, bond_preference,
        bond_stability, bond_holdingtime
        from fund_summary
        where maincode = '{maincode}'
        and report_date = (select max(report_date) from fund_summary
        where maincode = '{maincode}' and report_date <= '{date}')
        """.format(maincode=maincode, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_summary_industry_preference(secucodes, end_date):
    try:
        query = """
        select fi.InnerCode,fi.SecuCode,fm.industry_concentration label from fund_information fi
        join (select f.maincode, f.industry_concentration from fund_summary f
        join (select maincode, max(report_date) report_date from fund_summary where report_date <= '{end_date}'
        group by maincode ) ai on f.maincode = ai.maincode
        and f.report_date = ai.report_date) fm
        on fm.maincode = fi.MainCode and fi.SecuCode in {secucodes}
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), end_date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass