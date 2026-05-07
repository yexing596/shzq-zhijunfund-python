from __future__ import division
import pandas as pd
import time
import re
import pandas.tseries.offsets as offsets
from dateutil.relativedelta import relativedelta
from multiprocessing import cpu_count
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from app.repository.manager_funds import get_funds_under_management_by_date, get_manager_total_funds_by_date
from app.repository.fund_information import get_fund_secucodes
from app.repository import fund_manager_type_topsis
from app.repository import fund_manager_radar_chart
from app.repository.fund_size import get_last_funds_size_by_date
from app.repository.fund_style_squared_up_bond import get_fund_latest_bond_style_by_date
from app.repository.manager_funds import get_fund_managers_by_all_date
from app.model import industry_distribution_change, max_stocks_changes, \
    bond_distribution_changes, max_bonds_changes
from app.model import fund_bond_style
from app.model.manager_platform_port import combine_overlapping_datetime, get_manager_information_by_date
from app.model.fund_manager_return_remark import get_manager_performance
from app.model.fund_manager_prefer_remark import get_manager_max_port_date, get_manager_preferred_assettype, get_manager_preference_threading
from app.repository.manager_summary import get_manager_summary
from app.utils import *


def get_manager_size_by_date(manager_code, end_date):
    try:
        query = """
        select manager_code, size
        from manager_size
        where manager_code = %s 
        and report_date <= '%s'
        order by report_date desc 
        limit 1
        """ % (manager_code, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def read_active_periods_by_date(manager_code):
    try:
        query = """
        select fund_code, accession_date, dimission_date
        from manager_funds
        where manager_code = %s 
        and post_name = 1
        """ % (manager_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_under_management_style_stock(secucodes, end_date):
    try:

        query = """
                select distinct InnerCode, EndDate, Style, Ratio
                from fund_style_squared_up
                where SecuCode in %s
                and EndDate = (select max(EndDate) from fund_style_squared_up
                where SecuCode in %s and EndDate <= '%s')
                """ % (str(tuple(secucodes)).replace(',)', ')'), str(tuple(secucodes)).replace(',)', ')'), end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            # data = data.groupby('InnerCode').apply(lambda x: x[x['EndDate'] == x['EndDate'].max()]).reset_index(drop=True)
            data = data.groupby('InnerCode').apply(lambda x: x[x['Ratio'] == x['Ratio'].max()]).reset_index(drop=True)
            style = data['Style'].mode()[0]
        else:
            style = '--'
        return style
    finally:
        pass


def get_manager_bond_style(secucodes, end_date):

    funds_size = get_last_funds_size_by_date(secucodes, end_date)
    funds_style = get_fund_latest_bond_style_by_date(secucodes, end_date)
    if funds_size.empty or funds_style.empty:
        return pd.DataFrame()
    funds_style = funds_style[funds_style['Ratio']!=0]
    funds_style = funds_style.sort_values(by=['secucode', 'Ratio'], ascending=[True, False])
    funds_style = funds_style.groupby('secucode').first()
    funds_style = funds_style.merge(funds_size, on='secucode', how='left')
    manager_styles = funds_style.groupby('Style')['size'].sum().reset_index(). \
        sort_values(by='size', ascending=False)
    return manager_styles


def format_size(size):
    """
    根据数值大小格式化显示
    """
    if size >= 100000000:  # 大于等于1亿
        return f"{size / 100000000:.2f}亿元"
    elif size >= 10000:    # 1万到1亿之间
        return f"{size / 10000:.2f}万元"
    else:                  # 小于1万
        return f"{size:.2f}元"


def fund_remark_3(request_id, type, fund_innercode, end_date, template_type=None):
    try:
        end_date = pd.to_datetime(end_date)
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        managers = get_fund_managers_by_all_date(fund_secucode, end_date)
        manager = managers[(managers['dimission_date'] >= end_date) | (managers['dimission_date'].isnull())]
        if manager.empty:
            manager = managers[managers['dimission_date'] == managers['dimission_date'].max()]
        manager = manager[['manager_code', 'manager_name']]
        if len(manager) > 0:
            s_1 = '基金经理一共%s名。' % len(manager)
            s_2 = ''
            for m in manager.manager_code.tolist():
                m_s_2 = ""
                tmp = get_manager_information_by_date(request_id, type, m, end_date)
                if len(tmp) == 0:
                    continue
                manager_name = tmp['chineseName']
                fn_under_management = tmp['fundsUnderManagement']
                manager_size = tmp['size']
                manager_size_unit = format_size(manager_size)
                year_count = tmp['managementTime']
                m_s_2 += "%s, 管理公募基金<b>%s</b>年，目前在管基金%s只，在管规模<b>%s</b>。" % (
                    manager_name, year_count, fn_under_management, manager_size_unit)
                if len(m_s_2) == 0:
                    pass
                else:
                    m_s_2 = m_s_2

                m_s_3 = ""
                if template_type == '2':
                    m_s_4 = ""
                else:
                    m_s_4 = get_manager_performance(m, end_date, fund_innercode=fund_innercode)
                    m_s_4 = ', '.join(str(i) for i in m_s_4)

                m_s_5 = get_manager_preference_threading(m, end_date)
                m_s_5 = ', '.join(str(i) for i in m_s_5)

                if len(manager) == 1:
                    m_s = '<p>' + m_s_2 + m_s_3 + m_s_4 + '</p>' + '<p>' + m_s_5 + '</p>'
                else:
                    m_s = '<p>' + m_s_2 + m_s_3 + m_s_4 + m_s_5 + '</p>'
                s_2 += m_s
        else:
            s_1 = '暂无基金经理数据。'
            s_2 = ''

        return ['<p>' + s_1 + '</p>' + '<p>' + s_2 + '</p>']
    except:
        return ["该基金经理数据暂时无法获得。"]





if __name__ == '__main__':
    request_id = 111
    type = 222
    fund_innercode = 50011
    end_date = '2026-04-07'
    ss = fund_remark_3(request_id, type, fund_innercode, end_date)
    print(ss)