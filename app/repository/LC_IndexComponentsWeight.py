
import pandas as pd
from app.utils import *


def get_index_port(benchmark):
    try:
        query = """
        SELECT s.InnerCode, s.EndDate, s.Weight/100  Weight from LC_IndexComponentsWeight s 
        inner join SecuMain on s.IndexCode = SecuMain.InnerCode
        where SecuMain.SecuCode = '%s'
        """ % benchmark
        index_port = pd.read_sql(query, DbUtil.get_conn('jydb'))

        return index_port
    finally:
        pass


def get_index_components_weight_max_end_time(IndexCode):
    try:
        query = """
        SELECT max(UpdateTime)  UpdateTime
            FROM LC_IndexComponentsWeight where IndexCode = {} 
        """.format(IndexCode)
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        max_updatetime = str(data['UpdateTime'].tolist()[0])
        return max_updatetime
    finally:
        pass


def get_data_index_components_weight(IndexCode,InnerCode,max_end_time):

    try:
        query = """
            SELECT IndexCode index_innercode, InnerCode stock_innercode, EndDate end_date,
             Weight/100 weight,InfoSource info_source
            FROM LC_IndexComponentsWeight
            WHERE 
             IndexCode = {}  and InnerCode ={} and UpdateTime > '{}'
            """.format(IndexCode,InnerCode,max_end_time)
        index_componentsweight = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return index_componentsweight
    finally:
        pass


def get_index_components_weight_all_indexcode():
    try:
        query = """
           SELECT  InnerCode innercode,SecuCode secucode
            FROM SecuMain
            WHERE InnerCode  in (SELECT distinct IndexCode
            FROM LC_IndexComponentsWeight)
            AND SecuCategory = 4
            and SecuMarket  in (83, 90, 72)
            """
        index_componentsweight = pd.read_sql(query, DbUtil.get_conn('jydb')).values.tolist()
        return index_componentsweight
    finally:
        pass


def get_index_components_weight_all_InnerCode(IndexCode):
    try:
        query = """
           SELECT distinct InnerCode InnerCode
            FROM LC_IndexComponentsWeight
            WHERE
             IndexCode ={}
            """.format(IndexCode)
        index_componentsweight = pd.read_sql(query, DbUtil.get_conn('jydb'))
        index_componentsweight['IndexCode'] =IndexCode
        data = index_componentsweight[['IndexCode','InnerCode']].values.tolist()
        return data
    finally:
        pass