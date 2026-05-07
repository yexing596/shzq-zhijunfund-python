
import pandas as pd
import numpy as np
from app.utils import *

def get_secucodes(innercodes):
    try:
        query = """
        select SecuCode, InnerCode
        from SecuMain
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass


def get_stock_name():
    try:
        query = """
        select SecuCode, InnerCode,CompanyCode,SecuAbbr ChiNameAbbr
        from SecuMain
        where SecuCategory = 1 and ListedState = 1
        """
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass


def get_stock_name_hk():
    try:
        query = """
        select SecuCode, InnerCode,CompanyCode,SecuAbbr ChiNameAbbr
        from HK_SecuMain
        where SecuCategory in (3, 51, 53) and ListedState = 1
        """
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass

def get_stock_namehk():
    try:
        query = """
        select SecuCode, InnerCode,CompanyCode,SecuAbbr ChiNameAbbr
        from HK_SecuMain
        where SecuCategory = 51 and ListedState = 1
        """
        secucodes = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return secucodes
    finally:
        pass

def get_stock_info_with_hk(innercodes):

    try:
        query = """
        select InnerCode stock_innercode, SecuCode stock_code, SecuAbbr stock_abbr
        from SecuMain
        where InnerCode in %s
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        a_stocks = pd.read_sql(query, DbUtil.get_conn('jydb'))
        a_stock_list = a_stocks['stock_innercode'].tolist()
        innercode_diff = np.setdiff1d(innercodes, a_stock_list)
        if len(innercode_diff) > 0:
            query = """
            select InnerCode stock_innercode, SecuCode stock_code, SecuAbbr stock_abbr
            from HK_SecuMain
            where InnerCode in %s
            """ % (str(tuple(innercode_diff)).replace(',)', ')'))
            h_stocks = pd.read_sql(query, DbUtil.get_conn('jydb'))
            a_stocks = a_stocks.append(h_stocks)

        return a_stocks
    finally:
        pass


def get_stock_innercode(secucodes):
    try:
        query = """
        select SecuCode stock_code, InnerCode stock_innercode
        from SecuMain
        where SecuCategory = 1
        and ListedSector in (1, 6, 7) 
        and ListedState != 9
        and SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_stock_info():
    try:
        query = """
        select SecuCode stock_code, InnerCode stock_innercode
        from SecuMain
        where SecuCategory = 1
        and ListedSector in (1, 6) 
        and ListedState != 9
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_kc_stock_info():
    try:
        query = """
        select SecuCode stock_code, InnerCode stock_innercode
        from SecuMain
        where SecuCategory = 1
        and ListedSector = 7
        and ListedState != 9
        """
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass