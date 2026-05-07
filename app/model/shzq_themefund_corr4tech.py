#!/usr/bin/env python
# coding: utf-8

import numpy as np
import pandas as pd
import pingouin as pg


#函数：计算基金与主题单季度（半年度）的相关性指标(供科技)
def cal_corr4single_q(mf_dret_sq,pq_dret_sq,hs_dret_sq,q_hf,pt_tsd):
    
    if mf_dret_sq.shape[0] == 0: #判断基金单季度的收益率数据是否为空表
        corr_s_q = np.nan
        pcorr_s_q = np.nan
    elif pd.isna(np.nanmax(mf_dret_sq['d_ret'])):
        corr_s_q = np.nan
        pcorr_s_q = np.nan
    elif np.nanmax(mf_dret_sq['d_ret']) == np.nanmin(mf_dret_sq['d_ret']): #判断基金收益率数据是否有效
        corr_s_q = np.nan
        pcorr_s_q = np.nan
    else:
        #提取主题指数单季度收益率数据
        mf_pq_dret = pd.merge(mf_dret_sq,pq_dret_sq,on='tra_date',how='inner') #将基金与主题指数的收益率数据合并
        mf_pq_dret.dropna(axis=0,how='any',inplace=True) #剔除有空值的行
        mf_pq_dret.reset_index(drop=True,inplace=True)

        mf_pg_hs_dret = pd.merge(mf_pq_dret,hs_dret_sq,on='tra_date',how='inner') #将上表与沪深300指数的收益率数据合并
        mf_pg_hs_dret.dropna(axis=0,how='any',inplace=True) #剔除有空值的行
        mf_pg_hs_dret.reset_index(drop=True,inplace=True)
        
        if q_hf: #设置最小样本点数
            min_pt_no = (252/4*pt_tsd)
        else:
            min_pt_no = (252/2*pt_tsd)
        
        if mf_pg_hs_dret.shape[0] > min_pt_no: #若该季度数据点不足7成，设为空值
            corr_s_q = mf_pg_hs_dret.loc[:,'d_ret_x'].corr(mf_pg_hs_dret.loc[:,'d_ret_y']) #计算相关系数
            pcorr_s_q = pg.partial_corr(data=mf_pg_hs_dret,x='d_ret_x',y='d_ret_y',covar='i_ret')['r'][0] #计算偏相关系数
        else:
            corr_s_q = np.nan
            pcorr_s_q = np.nan
    
    return [corr_s_q,pcorr_s_q]


#函数：判断单基金与单主题的相关度(供科技)
def judge_corr4single_mf(corr_s,pcorr_s,cal_rg):
    
    if cal_rg not in [0,1,2]:
        print('请输入正确的计算周期参数，如0/1/2！')
        
        return
    if cal_rg == 0: #计算周期为三年
        #判断全部季度数据是否有效
        if (np.sum(~np.isnan(corr_s))==12) and (np.sum(~np.isnan(pcorr_s))==12) and (len(corr_s)==12) and (len(pcorr_s)==12):
            #计算平均相关系数、极差与平均偏相关
            avg_corr = np.nanmean(corr_s)
            min_corr = np.nanmin(corr_s)
            maxrg_corr = np.nanmax(corr_s) - np.nanmin(corr_s)
            avg_pcorr = np.nanmean(pcorr_s)
            
            if avg_corr >= 0.75: #根据指标判断相关度
                rs_corr = '高度相关'
            elif (avg_corr >= 0.6) and (maxrg_corr <= 0.35) and (avg_pcorr >= 0.5):
                rs_corr = '次高度相关'
            else:
                rs_corr = '低相关'
        else:
            rs_corr = '数据不足'
            avg_corr = np.nan
            min_corr = np.nan
            maxrg_corr = np.nan
            avg_pcorr = np.nan
        
        return [rs_corr,avg_corr,min_corr,maxrg_corr,avg_pcorr]
    elif cal_rg == 1: #计算周期为一年
        if (np.sum(~np.isnan(corr_s))==4) and (np.sum(~np.isnan(pcorr_s))==4) and (len(corr_s)==4) and (len(pcorr_s)==4):
            #计算平均相关系数、最小相关与平均偏相关
            avg_corr = np.nanmean(corr_s)
            min_corr = np.nanmin(corr_s)
            maxrg_corr = np.nanmax(corr_s) - np.nanmin(corr_s)
            avg_pcorr = np.nanmean(pcorr_s)
            
            if avg_corr >= 0.75: #根据指标判断相关度
                rs_corr = '高度相关'
            elif (avg_corr >= 0.6) and (min_corr >= 0.5) and (avg_pcorr >= 0.5):
                rs_corr = '次高度相关'
            else:
                rs_corr = '低相关'
        else:
            rs_corr = '数据不足'
            avg_corr = np.nan
            min_corr = np.nan
            maxrg_corr = np.nan
            avg_pcorr = np.nan
        
        return [rs_corr,avg_corr,min_corr,maxrg_corr,avg_pcorr]
    else: #计算周期为半年
        if np.sum(~np.isnan([corr_s[0],pcorr_s[0]])) == 2: #判断两个相关系数是否均有效
            if (corr_s[0] >= 0.6) and (pcorr_s[0] >= 0.5): #根据指标判断相关度
                rs_corr = '高度相关'
            else:
                rs_corr = '低相关'
        else:
            rs_corr = '数据不足'
            
        return [rs_corr]

