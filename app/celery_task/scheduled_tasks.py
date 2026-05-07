#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/11 2:18 下午  
# @author: ctp
import traceback
from datetime import datetime

from celery.signals import task_postrun

from app.base import *
from app.extensions import celery, db
from app.model.ptfpy import ptfpy_usecases
from app.model import fund_type_deployment, fund_classify_deployment, fund_advisor_deployment, \
    fund_rating_return_deployment, my_cal_portfolio_quartly, fund_indicators_calculator, \
    fund_ret_calculator, manager_information_daily, sync_fund_sectorallocation, \
    fund_change_deployment, scenarios_return, sync_manager_funds, \
    risk_indicators_kind_stats_deployment, fund_assetallocation_mean_deployment, \
    sync_fund_awards, sync_manager_awards, index_indicators_calculator, product_summary, sync_good_fund_pool, \
    update_fund_factor_exposures, risk_return_evaluation, fund_return_risk, \
    client_holding_analysis, update_fund_key_factor_exposures, \
    fund_quick_select_labels, warning_v16_new, good_pools_rev_history, fund_bond_style, cal_portfolio_indicators, \
    fund_manager_radar_chart, factor_attribution, return_attribution, \
    sync_index_daily_quote, sync_fund_industryallocation, manager_index_calculator, sync_fund_bondtype, \
    sync_company_info, sync_stock_daily_quote, sync_qdii_assetallocation, cal_indicators_daily, manager_classifier, \
    sync_fund_keystock, sync_fund_stockdetail, sync_fund_assetallocation, \
    fund_labels_deployment, sync_qdii_keystock, sync_qdii_stockdetail, sync_fund_size, \
    fund_radar_chart, cal_indicators_year, fund_style_deployment, zj_fund_labels_deployment, sync_fund_preference, \
    parse_fund_asset_type, manager_indicators_calculator, sync_fund_keybond, sync_fund_bondrating, \
    sync_manager_assetallocation, sync_manager_keystock, sync_manager_bondtype, \
    sync_manager_bondrating, sync_manager_industryallocation, sync_manager_sectorallocation, sync_manager_keybond, \
    sync_manager_stockdetail, sync_qdii_keybond, fund_abnormal, fund_scenario_stats, \
    sync_mf_mfweeklyyield, sync_mf_purchaseandredeem, sync_stock_industry, client_analysis_new, sync_manager_size, \
    sync_manager_termtime, sync_mf_investindustry, sync_fund_keyfund, \
    sync_fund_funddetail, sync_stock_valuation, sync_index_valuation, fund_turnover, fund_stock_valuation, \
    fund_keystock_stats, sync_mf_fundtradeinfo, calculate_fund_mean_return_by_label, sync_qdii_keyfund, \
    sync_fund_company_information, sync_manager_experience, shzq_factor_attribution, sync_fund_shareschange, \
    sync_fund_style_square_lable, sync_index_componentsweight, sync_fund_scenarios_return, \
    calculate_fund_earning_probability, fund_scenario_stats, fund_summarizer, manager_summarizer, \
    shzq_index_calculator, fund_five_star_index, sync_fund_five_star_year, fund_manager_scenario_stats, \
    sync_manager_fund_max_rank, sync_fund_hist_ret_calculator, fund_tast_run, fund_manager_interval_rank_new, \
    calculate_index_earning_probability, wx_index_indicators_calculator

from app.model.fund_manager_scenario_stats import ManagerScenarioAnalysis, SHZQManagerScenarioAnalysis
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskLogResource import TSysTaskLogResource

from app.model import compute_ci_nv, compute_ci_adjust_weight, compute_ci_performance, compute_ci_component_indicator, \
    compute_ci_daily_weight
from app.model import shzq_com_rank_assetreturn, shzq_com_rank_reversesale, shzq_com_rank_issuequality, \
    shzq_com_rank_operquality, shzq_com_rank_operratio
from app.model import (shzq_profit_rank, shzq_profit_rank_his, shzq_wanvprofitrate_rank, shzq_wanvprofitrate_rank_his,
                       shzq_investor_return_rank, shzq_sharpe_rank_his, shzq_rank_return_weekly, delete_python_logs)

from app.model import cls_bd_themefund, shzq_sharpe_rank, cls_bd_fivestar, cls_bd_wanvprofitrate, \
    cls_bd_totalprofit, cls_bd_performance, cls_bd_fundperformance, cls_bd_etfredemption, cls_bd_fivestarcompany, \
    cls_bd_companyprofit, fm_label_cnt_size, fm_label_accession, fundfourelements, cls_interval_return, \
    manager_ability_radar, cls_bd_fundperformance_etf, cls_bd_etfavgamount, cls_bd_etfdiscountratio, etf_issue_latest,\
    shzq_etf_type_change_daily, shzq_etf_type_change_his, cls_bd_etfredemption_daily, etf_indicator, shzq_company_event, \
    etf_indicator_result, etf_score_result, shzq_fundmanager_compositeindex, cls_bd_etfstrategy, cls_bd_etfkeystock

from app.model import product_summary_priv, pf_strategy_type_change, priv_funds_sample, shzq_fundrisklevel_latest, \
    t_fund_code_dx, shzq_fundbasicrisklevel, index_interval_return, pf_vol_type_change, shzq_comrank_fundprofit, \
    pf_index_calculator, pf_index_insert, shzq_tracedindex_fund, shzq_index_dividendgr, shzq_index_correlcoeffi, \
    shzq_fundtag_qdii, ManagerStyleAnalyzer, index_indicators_ranking, pf_distribution, pf_distribution_abnormal, \
    shzq_fund_warning, shzq_manager_warning, shzq_fund_scenario_index_return, shzq_fundtag_operation_status, \
    pf_fundrating, wechat_reminder

from app.model import calc_portfolio_return_q, calc_portfolio_return_y, calc_portfolio_performance, bd_investor_return
from app.model import fund_interval_return_monthly
from app.model import shzq_investadvisor_performance, shzq_investadvisor_performance_st
from app.model import shzq_investadvisor_top3, etf_size_share, shzq_etf_segment, update_all_holding_indicators, \
    shzq_adjust_excess_return, shzq_adjust_effect, shzq_adjust_excess_return_daily, \
    shzq_pf_return_rank, shzq_pf_return_mean

# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
from app.utils.RedisUtil import RedisUtil
from app.utils.SendMailUtil import SendMailUtil


@celery.task(bind=True)
def shzq_fundtag_operation_status_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundtag_operation_status" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fundtag_operation_status()
        logger.info("[taskId:%s] exec shzq_fundtag_operation_status finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundtag_operation_status", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundtag_operation_status,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundTagOperationStatus.task",
                                     log_info="exec shzq_fundtag_operation_status",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_fundrating_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec pf_fundrating" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        pf_fundrating()
        logger.info("[taskId:%s] exec pf_fundrating finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_fundrating", error_msg)
        logger.exception('[taskId:%s]start exec pf_fundrating,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfFundRating.task",
                                     log_info="exec pf_fundrating",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fund_scenario_index_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fund_scenario_index_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fund_scenario_index_return()
        logger.info("[taskId:%s] exec shzq_fund_scenario_index_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fund_scenario_index_return", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fund_scenario_index_return,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundScenarioIndexReturn.task",
                                     log_info="exec shzq_fund_scenario_index_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def delete_python_logs_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec delete_python_logs" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        delete_python_logs()
        logger.info("[taskId:%s] exec delete_python_logs finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "delete_python_logs", error_msg)
        logger.exception('[taskId:%s]start exec delete_python_logs, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleDeletePythonLogs.task",
                                     log_info="exec delete_python_logs",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_rank_return_weekly_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_rank_return_weekly" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_rank_return_weekly()
        logger.info("[taskId:%s] exec shzq_rank_return_weekly finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_rank_return_weekly", error_msg)
        logger.exception('[taskId:%s]start exec shzq_rank_return_weekly,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQRankReturnWeekly.task",
                                     log_info="exec shzq_rank_return_weekly",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def shzq_fund_warning_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fund_warning" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fund_warning()
        logger.info("[taskId:%s] exec shzq_fund_warning finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fund_warning", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fund_warning,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundWarning.task",
                                     log_info="exec shzq_fund_warning",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_manager_warning_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_manager_warning" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_manager_warning()
        logger.info("[taskId:%s] exec shzq_manager_warning finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_manager_warning", error_msg)
        logger.exception('[taskId:%s]start exec shzq_manager_warning,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQManagerWarning.task",
                                     log_info="exec shzq_manager_warning",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_distribution_abnormal_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec pf_distribution_abnormal  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        pf_distribution_abnormal()
        logger.info("[taskId:%s] exec pf_distribution_abnormal finished" % task_id)

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_distribution_abnormal", error_msg)
        logger.exception('[taskId:%s]start exec pf_distribution_abnormal,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfDistributionAbnormal.task",
                                     log_info="exec pf_distribution_abnormal",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_distribution_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec pf_distribution  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        pf_distribution()
        logger.info("[taskId:%s] exec pf_distribution finished" % task_id)

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_distribution", error_msg)
        logger.exception('[taskId:%s]start exec pf_distribution,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfDistribution.task",
                                     log_info="exec pf_distribution",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def index_indicators_ranking_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec index_indicators_ranking  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        index_indicators_ranking()
        logger.info("[taskId:%s] exec index_indicators_ranking finished" % task_id)

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "index_indicators_ranking", error_msg)
        logger.exception('[taskId:%s]start exec index_indicators_ranking,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleIndexIndicatorsRanking.task",
                                     log_info="exec index_indicators_ranking",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_stockstyle_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec sync_manager_stockstyle  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = ManagerStyleAnalyzer().sync_manager_stockstyle(request_id=1, type='full', max_workers=8)
        logger.info("[taskId:%s]exec sync_manager_stockstyle finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_stockstyle", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_stockstyle,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQManagerStockstyle.task",
                                     log_info="exec sync_manager_stockstyle",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fundtag_qdii_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundtag_qdii" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fundtag_qdii()
        logger.info("[taskId:%s] exec shzq_fundtag_qdii finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundtag_qdii", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundtag_qdii,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundTagQDII.task",
                                     log_info="exec shzq_fundtag_qdii",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def get_kind_returns_priv_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec get_kind_returns_priv" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = product_summary_priv.get_kind_returns_priv(task_id, "get_kind_returns_priv")
        logger.info("[taskId:%s]exec pf_class_index finished ,result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_kind_returns_priv", error_msg)
        logger.exception('[taskId:%s]start exec get_kind_returns_priv,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePFKindReturns.task",
                                     log_info="exec get_kind_returns_priv",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_index_correlcoeffi_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_index_correlcoeffi" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_index_correlcoeffi()
        logger.info("[taskId:%s] exec shzq_index_correlcoeffi finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_index_correlcoeffi", error_msg)
        logger.exception('[taskId:%s]start exec shzq_index_correlcoeffi,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQIndexCorrelcoeffi.task",
                                     log_info="exec shzq_index_correlcoeffi",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_index_dividendgr_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_index_dividendgr" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_index_dividendgr()
        logger.info("[taskId:%s] exec shzq_index_dividendgr finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_index_dividendgr", error_msg)
        logger.exception('[taskId:%s]start exec shzq_index_dividendgr,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQIndexDividendgr.task",
                                     log_info="exec shzq_index_dividendgr",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_tracedindex_fund_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_tracedindex_fund" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_tracedindex_fund()
        logger.info("[taskId:%s] exec shzq_tracedindex_fund finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_tracedindex_fund", error_msg)
        logger.exception('[taskId:%s]start exec shzq_tracedindex_fund,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQTracedIndexFund.task",
                                     log_info="exec shzq_tracedindex_fund",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_index_calculator_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec pf_index_base_date_task " % task_id)
        result = pf_index_insert.get_pf_index_base_date()
        logger.info("[taskId:%s]exec pf_index_base_date_task finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec pf_index_sample_task " % task_id)
        result = pf_index_calculator.define_pf_index_sample(init=True)
        logger.info("[taskId:%s]exec pf_index_sample_task finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec pf_index_weekly_quote_task " % task_id)
        result = pf_index_calculator.calculate_pf_index_weekly_quote()
        logger.info("[taskId:%s]exec pf_index_weekly_quote_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_index_calculator_task", error_msg)
        logger.exception('[taskId:%s]start exec pf_index_calculator_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="pf_index_calculator_task",
                                     log_info="exec pf_index_calculator_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_comrank_fundprofit_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_comrank_fundprofit" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_comrank_fundprofit()
        logger.info("[taskId:%s] exec shzq_comrank_fundprofit finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_comrank_fundprofit", error_msg)
        logger.exception('[taskId:%s]start exec shzq_comrank_fundprofit,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQComRankFundProfit.task",
                                     log_info="exec shzq_comrank_fundprofit",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_vol_type_change_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec pf_vol_type_change" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        pf_vol_type_change()
        logger.info("[taskId:%s] exec pf_vol_type_change finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_vol_type_change", error_msg)
        logger.exception('[taskId:%s]start exec pf_vol_type_change,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfVolTypeChange.task",
                                     log_info="exec pf_vol_type_change",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def index_interval_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec index_interval_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        index_interval_return()
        logger.info("[taskId:%s] exec index_interval_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "index_interval_return", error_msg)
        logger.exception('[taskId:%s]start exec index_interval_return,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleIndexIntervalReturn.task",
                                     log_info="exec index_interval_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fundbasicrisklevel_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundbasicrisklevel" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fundbasicrisklevel()
        logger.info("[taskId:%s] exec shzq_fundbasicrisklevel finished" % task_id)

        logger.info("[taskId:%s] start exec fund_risk_reminder" % task_id)
        reminder_msg = wechat_reminder()
        logger.info(reminder_msg)
        if reminder_msg is not None:
            SendMailUtil.send_reminder(task_id, "fund_risk_reminder", reminder_msg)
        logger.info("[taskId:%s] exec fund_risk_reminder finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundbasicrisklevel", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundbasicrisklevel,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundBasicRisklevel.task",
                                     log_info="exec shzq_fundbasicrisklevel",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def t_fund_code_dx_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec t_fund_code_dx" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        t_fund_code_dx()
        logger.info("[taskId:%s] exec t_fund_code_dx finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "t_fund_code_dx", error_msg)
        logger.exception('[taskId:%s]start exec t_fund_code_dx,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleTFundCodeDX.task",
                                     log_info="exec t_fund_code_dx",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fundrisklevel_latest_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundrisklevel_latest" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fundrisklevel_latest()
        logger.info("[taskId:%s] exec shzq_fundrisklevel_latest finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundrisklevel_latest", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundrisklevel_latest,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFundRiskLevelLatest.task",
                                     log_info="exec shzq_fundrisklevel_latest",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def priv_funds_sample_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec priv_funds_sample" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        priv_funds_sample()
        logger.info("[taskId:%s] exec priv_funds_sample finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "priv_funds_sample", error_msg)
        logger.exception('[taskId:%s]start exec priv_funds_sample,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfSample.task",
                                     log_info="exec priv_funds_sample",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_com_rank_annual_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_com_rank_annual" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_com_rank_assetreturn()
        logger.info("[taskId:%s] exec shzq_com_rank_assetreturn finished" % task_id)
        shzq_com_rank_operquality()
        logger.info("[taskId:%s] exec shzq_com_rank_operquality finished" % task_id)
        shzq_com_rank_operratio()
        logger.info("[taskId:%s] exec shzq_com_rank_operratio finished" % task_id)

        logger.info("[taskId:%s] exec shzq_com_rank_annual finished" % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_com_rank_annual", error_msg)
        logger.exception('[taskId:%s]start exec shzq_com_rank_annual, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqComRankAnnual.task",
                                     log_info="exec shzq_com_rank_annual",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_com_rank_quarterly_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_com_rank_quarterly" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        shzq_com_rank_reversesale()
        logger.info("[taskId:%s] exec shzq_com_rank_reversesale finished" % task_id)
        shzq_com_rank_issuequality()
        logger.info("[taskId:%s] exec shzq_com_rank_issuequality finished" % task_id)

        logger.info("[taskId:%s] exec shzq_com_rank_quarterly finished" % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_com_rank_quarterly", error_msg)
        logger.exception('[taskId:%s]start exec shzq_com_rank_quarterly, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqComRankQuarterly.task",
                                     log_info="exec shzq_com_rank_quarterly",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_compute_custom_index_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec compute_custom_index" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        compute_ci_nv()
        logger.info("[taskId:%s] exec compute_ci_nv finished" % task_id)
        compute_ci_adjust_weight()
        logger.info("[taskId:%s] exec compute_ci_adjust_weight finished" % task_id)
        compute_ci_performance()
        logger.info("[taskId:%s] exec compute_ci_performance finished" % task_id)
        compute_ci_component_indicator()
        logger.info("[taskId:%s] exec compute_ci_component_indicator finished" % task_id)
        compute_ci_daily_weight()
        logger.info("[taskId:%s] exec compute_ci_daily_weight finished" % task_id)

        logger.info("[taskId:%s] exec compute_custom_index finished" % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "compute_custom_index", error_msg)
        logger.exception('[taskId:%s]start exec compute_custom_index,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleComputeCustomIndex.task",
                                     log_info="exec compute_custom_index",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_return_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_return_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        # shzq_return_rank()
        logger.info("[taskId:%s] exec shzq_return_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_return_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_return_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQReturnRank.task",
                                     log_info="exec shzq_return_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_return_rank_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_return_rank_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        # shzq_return_rank_his()
        logger.info("[taskId:%s] exec shzq_return_rank_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_return_rank_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_return_rank_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQReturnRankHis.task",
                                     log_info="exec shzq_return_rank_his",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_profit_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_profit_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_profit_rank()
        logger.info("[taskId:%s] exec shzq_profit_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_profit_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_profit_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQProfitRank.task",
                                     log_info="exec shzq_profit_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_profit_rank_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_profit_rank_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_profit_rank_his()
        logger.info("[taskId:%s] exec shzq_profit_rank_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_profit_rank_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_profit_rank_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQProfitRankHis.task",
                                     log_info="exec shzq_profit_rank_his",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_wanvprofitrate_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_wanvprofitrate_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_wanvprofitrate_rank()
        logger.info("[taskId:%s] exec shzq_wanvprofitrate_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_wanvprofitrate_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_wanvprofitrate_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQWANVProfitRateRank.task",
                                     log_info="exec shzq_wanvprofitrate_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_wanvprofitrate_rank_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_wanvprofitrate_rank_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_wanvprofitrate_rank_his()
        logger.info("[taskId:%s] exec shzq_wanvprofitrate_rank_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_wanvprofitrate_rank_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_wanvprofitrate_rank_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQWANVProfitRateRankHis.task",
                                     log_info="exec shzq_wanvprofitrate_rank_his",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_investor_return_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_investor_return_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_investor_return_rank()
        logger.info("[taskId:%s] exec shzq_investor_return_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_investor_return_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_investor_return_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQInvestorReturnRank.task",
                                     log_info="exec shzq_investor_return_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_info_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_info_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        # shzq_info_rank()
        logger.info("[taskId:%s] exec shzq_info_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_info_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_info_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQInfoRank.task",
                                     log_info="exec shzq_info_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_info_rank_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_info_rank_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        # shzq_info_rank_his()
        logger.info("[taskId:%s] exec shzq_info_rank_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_info_rank_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_info_rank_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQInfoRankHis.task",
                                     log_info="exec shzq_info_rank_his",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_pf_return_rank_mean_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_pf_return_rank_mean" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_pf_return_rank()
        shzq_pf_return_mean()
        logger.info("[taskId:%s] exec shzq_pf_return_rank_mean finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_pf_return_rank_mean", error_msg)
        logger.exception('[taskId:%s] exec shzq_pf_return_rank_mean, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQPFReturnRankMean.task",
                                     log_info="exec shzq_pf_return_rank_mean",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def pf_strategy_type_change_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec pf_strategy_type_change" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        pf_strategy_type_change()
        logger.info("[taskId:%s] exec pf_strategy_type_change finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "pf_strategy_type_change", error_msg)
        logger.exception('[taskId:%s]start exec pf_strategy_type_change,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SchedulePfStrategyTypeChange.task",
                                     log_info="exec pf_strategy_type_change",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_etfkeystock_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfkeystock" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfkeystock()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfkeystock finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfkeystock", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfkeystock,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdETFKeyStock.task",
                                     log_info="exec shzq_cls_bd_etfkeystock",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_etfstrategy_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfstrategy" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfstrategy()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfstrategy finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfstrategy", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfstrategy,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdETFStrategy.task",
                                     log_info="exec shzq_cls_bd_etfstrategy",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_segment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_segment" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_etf_segment()
        logger.info("[taskId:%s] exec shzq_etf_segment finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_segment", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_segment, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQETFSegment.task",
                                     log_info="exec shzq_etf_segment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_size_share_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_size_share" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        etf_size_share()
        logger.info("[taskId:%s] exec shzq_etf_size_share finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_size_share", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_size_share, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQETFSizeShare.task",
                                     log_info="exec shzq_etf_size_share",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fundmanager_compositeindex_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundmanager_compositeindex" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_fundmanager_compositeindex()
        logger.info("[taskId:%s] exec shzq_fundmanager_compositeindex finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundmanager_compositeindex", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundmanager_compositeindex,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqFundManagerCompositeIndex.task",
                                     log_info="exec shzq_fundmanager_compositeindex",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def shzq_etf_score_result_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_score_result" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        etf_score_result()
        logger.info("[taskId:%s] exec shzq_etf_score_result finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_score_result", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_score_result,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqEtfScoreResult.task",
                                     log_info="exec shzq_etf_score_result",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_indicator_result_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_indicator_result" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        etf_indicator_result()
        logger.info("[taskId:%s] exec shzq_etf_indicator_result finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_indicator_result", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_indicator_result,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqEtfIndicatorResult.task",
                                     log_info="exec shzq_etf_indicator_result",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_investadvisor_top3_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_investadvisor_top3" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_investadvisor_top3()
        logger.info("[taskId:%s] exec shzq_investadvisor_top3 finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_investadvisor_top3", error_msg)
        logger.exception('[taskId:%s]start exec shzq_investadvisor_top3, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQInvestadvisorTop3.task",
                                     log_info="exec shzq_investadvisor_top3",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_investadvisor_performance_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_investadvisor_performance" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_investadvisor_performance()
        shzq_investadvisor_performance_st()
        logger.info("[taskId:%s] exec shzq_investadvisor_performance finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_investadvisor_performance", error_msg)
        logger.exception('[taskId:%s]start exec shzq_investadvisor_performance, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQInvestadvisorPerformance.task",
                                     log_info="exec shzq_investadvisor_performance",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_bd_investor_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_bd_investor_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        bd_investor_return()
        logger.info("[taskId:%s] exec shzq_bd_investor_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_bd_investor_return", error_msg)
        logger.exception('[taskId:%s]start exec shzq_bd_investor_return, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQBDInvestorReturn.task",
                                     log_info="exec shzq_bd_investor_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_portfolio_performance_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_portfolio_performance" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        calc_portfolio_performance()
        logger.info("[taskId:%s] exec shzq_portfolio_performance finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_portfolio_performance", error_msg)
        logger.exception('[taskId:%s]start exec shzq_portfolio_performance, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQPortfolioPerformance.task",
                                     log_info="exec shzq_portfolio_performance",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_portfolio_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_portfolio_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        calc_portfolio_return_q()
        calc_portfolio_return_y()
        logger.info("[taskId:%s] exec shzq_portfolio_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_portfolio_return", error_msg)
        logger.exception('[taskId:%s]start exec shzq_portfolio_return, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQPortfolioReturn.task",
                                     log_info="exec shzq_portfolio_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fund_interval_return_monthly_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec fund_interval_return_monthly" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        fund_interval_return_monthly()
        logger.info("[taskId:%s] exec fund_interval_return_monthly finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_interval_return_monthly", error_msg)
        logger.exception('[taskId:%s]start exec fund_interval_return_monthly, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundIntervalReturnMonthly.task",
                                     log_info="exec fund_interval_return_monthly",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_bd_investor_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_bd_investor_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        bd_investor_return()
        logger.info("[taskId:%s] exec shzq_bd_investor_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_bd_investor_return", error_msg)
        logger.exception('[taskId:%s]start exec shzq_bd_investor_return, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQBDInvestorReturn.task",
                                     log_info="exec shzq_bd_investor_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_portfolio_performance_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_portfolio_performance" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        calc_portfolio_performance()
        logger.info("[taskId:%s] exec shzq_portfolio_performance finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_portfolio_performance", error_msg)
        logger.exception('[taskId:%s]start exec shzq_portfolio_performance, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQPortfolioPerformance.task",
                                     log_info="exec shzq_portfolio_performance",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_portfolio_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_portfolio_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        calc_portfolio_return_q()
        calc_portfolio_return_y()
        logger.info("[taskId:%s] exec shzq_portfolio_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_portfolio_return", error_msg)
        logger.exception('[taskId:%s]start exec shzq_portfolio_return, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQPortfolioReturn.task",
                                     log_info="exec shzq_portfolio_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_type_change_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_type_change_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_etf_type_change_his()
        logger.info("[taskId:%s] exec shzq_etf_type_change_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_type_change_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_type_change_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQETFTypeChangeHis.task",
                                     log_info="exec shzq_etf_type_change_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_type_change_daily_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_type_change_daily" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_etf_type_change_daily()
        logger.info("[taskId:%s] exec shzq_etf_type_change_daily finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_type_change_daily", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_type_change_daily,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQETFTypeChangeDaily.task",
                                     log_info="exec shzq_etf_type_change_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_issue_latest_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec etf_issue_latest" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        etf_issue_latest()
        logger.info("[taskId:%s] exec etf_issue_latest finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "etf_issue_latest", error_msg)
        logger.exception('[taskId:%s]start exec etf_issue_latest,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQETFIssueLatest.task",
                                     log_info="exec etf_issue_latest",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def shzq_company_event_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_company_event" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_company_event()
        logger.info("[taskId:%s] exec shzq_company_event finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_company_event", error_msg)
        logger.exception('[taskId:%s]start exec shzq_company_event,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqCompanyEvent.task",
                                     log_info="exec shzq_company_event",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_etf_indicator_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_etf_indicator" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        etf_indicator()
        logger.info("[taskId:%s] exec shzq_etf_indicator finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_etf_indicator", error_msg)
        logger.exception('[taskId:%s]start exec shzq_etf_indicator,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqEtfIndicator.task",
                                     log_info="exec shzq_etf_indicator",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def shzq_cls_bd_etfredemption_daily_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfredemption_daily" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfredemption_daily()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfredemption_daily finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfredemption_daily", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfredemption_daily,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdETFRedemptionDaily.task",
                                     log_info="exec shzq_cls_bd_etfredemption_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def shzq_cls_bd_etfdiscountratio_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfdiscountratio" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfdiscountratio()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfdiscountratio finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfdiscountratio", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfdiscountratio,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdETFDiscountRatio.task",
                                     log_info="exec shzq_cls_bd_etfdiscountratio",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_etfavgamount_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfavgamount" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfavgamount()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfavgamount finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfavgamount", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfavgamount,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdETFAvgAmount.task",
                                     log_info="exec shzq_cls_bd_etfavgamount",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_fundperformance_etf_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_fundperformance_etf" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_fundperformance_etf()
        logger.info("[taskId:%s] exec shzq_cls_bd_fundperformance_etf finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_fundperformance_etf", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_fundperformance_etf,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqClsBdFundPerformanceETF.task",
                                     log_info="exec shzq_cls_bd_fundperformance_etf",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_manager_ability_radar_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_manager_ability_radar" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        manager_ability_radar()
        logger.info("[taskId:%s] exec shzq_manager_ability_radar finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_manager_ability_radar", error_msg)
        logger.exception('[taskId:%s]start exec shzq_manager_ability_radar,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleShzqManagerAbilityRadar.task",
                                     log_info="exec shzq_manager_ability_radar",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fundfourelements_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fundfourelements" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        fundfourelements()
        logger.info("[taskId:%s] exec shzq_fundfourelements finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fundfourelements", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fundfourelements,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundFourElements.task",
                                     log_info="exec shzq_fundfourelements",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fmattribute_accession_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fmattribute_accession" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        fm_label_accession()
        logger.info("[taskId:%s] exec shzq_fmattribute_accession finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fmattribute_accession", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fmattribute_accession,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFMAttributeAccession.task",
                                     log_info="exec shzq_fmattribute_accession",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_fmattribute_cntsize_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_fmattribute_cntsize" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        fm_label_cnt_size()
        logger.info("[taskId:%s] exec shzq_fmattribute_cntsize finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_fmattribute_cntsize", error_msg)
        logger.exception('[taskId:%s]start exec shzq_fmattribute_cntsize,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQFMAttributeCntSize.task",
                                     log_info="exec shzq_fmattribute_cntsize",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_interval_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec cls_interval_return" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_interval_return()
        logger.info("[taskId:%s] exec cls_interval_return finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cls_interval_return", error_msg)
        logger.exception('[taskId:%s]start exec cls_interval_return,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleCLSIntervalReturn.task",
                                     log_info="exec cls_interval_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_companyprofit_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_companyprofit" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_companyprofit()
        logger.info("[taskId:%s] exec shzq_cls_bd_companyprofit finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_companyprofit", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_companyprofit,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDCompanyProfit.task",
                                     log_info="exec shzq_cls_bd_companyprofit",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_fivestarcompany_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_fivestarcompany" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_fivestarcompany()
        logger.info("[taskId:%s] exec shzq_cls_bd_fivestarcompany finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_fivestarcompany", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_fivestarcompany,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDFiveStarCompany.task",
                                     log_info="exec shzq_cls_bd_fivestarcompany",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_etfredemption_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_etfredemption" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_etfredemption()
        logger.info("[taskId:%s] exec shzq_cls_bd_etfredemption finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_etfredemption", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_etfredemption,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDETFRedemption.task",
                                     log_info="exec shzq_cls_bd_etfredemption",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_fundperformance_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_fundperformance" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_fundperformance()
        logger.info("[taskId:%s] exec shzq_cls_bd_fundperformance finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_fundperformance", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_fundperformance,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDFundPerformance.task",
                                     log_info="exec shzq_cls_bd_fundperformance",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_performance_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_performance" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_performance()
        logger.info("[taskId:%s] exec shzq_cls_bd_performance finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_performance", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_performance,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDPerformance.task",
                                     log_info="exec shzq_cls_bd_performance",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_totalprofit_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_totalprofit" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_totalprofit()
        logger.info("[taskId:%s] exec shzq_cls_bd_totalprofit finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_totalprofit", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_totalprofit,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDTotalProfit.task",
                                     log_info="exec shzq_cls_bd_totalprofit",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_wanvprofitrate_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_wanvprofitrate" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_wanvprofitrate()
        logger.info("[taskId:%s] exec shzq_cls_bd_wanvprofitrate finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_wanvprofitrate", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_wanvprofitrate,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDWANVProfitRate.task",
                                     log_info="exec shzq_cls_bd_wanvprofitrate",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_cls_bd_fivestar_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_fivestar" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_fivestar()
        logger.info("[taskId:%s] exec shzq_cls_bd_fivestar finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_fivestar", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_fivestar,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDFivestar.task",
                                     log_info="exec shzq_cls_bd_fivestar",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_sharpe_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_sharpe_rank" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_sharpe_rank()
        logger.info("[taskId:%s] exec shzq_sharpe_rank finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_sharpe_rank", error_msg)
        logger.exception('[taskId:%s]start exec shzq_sharpe_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQSharpeRank.task",
                                     log_info="exec shzq_sharpe_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_sharpe_rank_his_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_sharpe_rank_his" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_sharpe_rank_his()
        logger.info("[taskId:%s] exec shzq_sharpe_rank_his finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_sharpe_rank_his", error_msg)
        logger.exception('[taskId:%s]start exec shzq_sharpe_rank_his,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQSharpeRankHis.task",
                                     log_info="exec shzq_sharpe_rank_his",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def cls_bd_themefund_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_cls_bd_themefund" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        cls_bd_themefund()
        logger.info("[taskId:%s] exec cls_bd_themefund finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_cls_bd_themefund", error_msg)
        logger.exception('[taskId:%s]start exec shzq_cls_bd_themefund,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleClsBDThemeFund.task",
                                     log_info="exec shzq_cls_bd_themefund",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_type_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_type_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_type_category" % task_id)
        result = fund_type_deployment.sync_fund_type_category(task_id, "sync_fund_type_category")
        logger.info("[taskId:%s]exec sync_fund_type_category finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_type" % task_id)
        result = fund_type_deployment.sync_fund_type(task_id, "sync_fund_type")
        logger.info("[taskId:%s]exec sync_fund_type finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_type_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_type_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundTypeDeployment.task",
                                     log_info="exec fund_type_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)




# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_classify_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_classify_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = fund_classify_deployment.save_fund_fund_classify()
        logger.info("[taskId:%s]exec fund_classify_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_classify_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_classify_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundClassifyDeployment.task",
                                     log_info="exec fund_classify_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_advisor_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_advisor_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = fund_advisor_deployment.save_fund_advisor_deployment()
        logger.info("[taskId:%s]exec fund_advisor_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_advisor_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_advisor_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundAdvisorFeployment.task",
                                     log_info="exec fund_advisor_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_rating_return_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_rating_return_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = fund_rating_return_deployment.save_data()
        logger.info("[taskId:%s]exec fund_rating_return_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_rating_return_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_rating_return_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundRatingReturnDeployment.task",
                                     log_info="exec fund_rating_return_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def my_cal_portfolio_quartly_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec my_cal_portfolio_quartly  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = my_cal_portfolio_quartly.main()
        logger.info("[taskId:%s]exec my_cal_portfolio_quartly finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "my_cal_portfolio_quartly", error_msg)
        logger.exception('[taskId:%s]start exec my_cal_portfolio_quartly,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleMyCalPortfolioQuartly.task",
                                     log_info="exec my_cal_portfolio_quartly",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True, max_retries=3)
def calculate_fund_return_risk_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:

        logger.info("[taskId:%s]start exec get_interval_return_risk_rank  " % task_id)
        result = risk_return_evaluation.get_interval_return_risk_rank(task_id, "get_interval_return_risk_rank")
        logger.info("[taskId:%s]exec get_interval_return_risk_rank finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "get_interval_return_risk_rank", error_msg)
        logger.exception('[taskId:%s]start exec get_interval_return_risk_rank,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleCalculateFundsOriginalNv.task",
                                     log_info="exec get_interval_return_risk_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def manager_information_daily_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec manager_information_daily  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = manager_information_daily.get_manager_information()
        logger.info("[taskId:%s]exec manager_information_daily finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "manager_information_daily", error_msg)
        logger.exception('[taskId:%s]start exec manager_information_daily,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleManagerInformationDaily.task",
                                     log_info="exec manager_information_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_labels_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_labels_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_label_category" % task_id)
        result = fund_labels_deployment.sync_fund_label_category(task_id, "sync_fund_label_category")
        logger.info("[taskId:%s]exec sync_fund_label_category finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_labels" % task_id)
        result = fund_labels_deployment.sync_fund_labels(task_id, "sync_fund_labels")
        logger.info("[taskId:%s]exec sync_fund_labels finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_hist_labels" % task_id)
        result = fund_labels_deployment.sync_fund_hist_labels(task_id, "sync_fund_hist_labels")
        logger.info("[taskId:%s]exec sync_fund_hist_labels finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_labels_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_labels_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_labels_deployment.task",
                                     log_info="exec fund_labels_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_change_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_change_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = fund_change_deployment.save()
        logger.info("[taskId:%s]exec fund_change_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_change_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_change_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundChangeDeployment.task",
                                     log_info="exec fund_change_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def update_scenarios_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec update_scenarios  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = scenarios_return.update_scenarios(task_id, "update_scenarios")
        logger.info("[taskId:%s]exec update_scenarios finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_scenarios", error_msg)
        logger.exception('[taskId:%s]start exec update_scenarios,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleFundChangeDeployment.task",
                                     log_info="exec update_scenarios",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_adjust_effect_daily_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_adjust_effect_daily" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_adjust_excess_return_daily()
        shzq_adjust_effect()
        logger.info("[taskId:%s] exec shzq_adjust_effect_daily finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_adjust_effect_daily", error_msg)
        logger.exception('[taskId:%s]start exec shzq_adjust_effect_daily, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQAdjustEffectDaily.task",
                                     log_info="exec shzq_adjust_effect_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_adjust_effect_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s] start exec shzq_adjust_effect" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        shzq_adjust_excess_return()
        shzq_adjust_effect()
        logger.info("[taskId:%s] exec shzq_adjust_effect finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_adjust_effect", error_msg)
        logger.exception('[taskId:%s]start exec shzq_adjust_effect, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleSHZQAdjustEffect.task",
                                     log_info="exec shzq_adjust_effect",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def update_all_clients_holding_revenue_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        # logger.info("[taskId:%s]start exec update_all_clients_holding_revenue  " % task_id)
        logger.info("[taskId:%s]start exec update_all_holding_indicators" % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        # result = client_holding_analysis.update_all_clients_holding_revenue(task_id, 'update_all_clients_holding_revenue')
        # logger.info("[taskId:%s]exec update_all_clients_holding_revenue finished ,result:%s" % (task_id, result))

        update_all_holding_indicators()
        calc_portfolio_performance()
        # shzq_adjust_excess_return()
        shzq_adjust_excess_return_daily()
        shzq_adjust_effect()
        logger.info("[taskId:%s] exec update_all_holding_indicators/shzq_adjust_effect finished" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        # SendMailUtil.send_mail(task_id, "update_all_clients_holding_revenue", error_msg)
        # logger.exception('[taskId:%s]start exec update_all_clients_holding_revenue,error' % task_id)
        SendMailUtil.send_mail(task_id, "update_all_holding_indicators", error_msg)
        logger.exception('[taskId:%s]start exec update_all_holding_indicators,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="ScheduleUpdateAllClientsHoldingRevenue.task",
                                     # log_info="exec update_all_clients_holding_revenue",
                                     log_info="exec update_all_holding_indicators",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
# @celery.task(bind=True)
# def get_tracking_data_server_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         logger.info("[taskId:%s]start exec get_tracking_data_server  " % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#         result = real_time_valuation.get_tracking_data_server(task_id, 'get_tracking_data_server')
#         logger.info("[taskId:%s]exec get_tracking_data_server finished ,result:%s" % (task_id, result))
#         end_time = datetime.now()
#
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.exception('[taskId:%s]start exec get_tracking_data_server,error' % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="ScheduleFundChangeDeployment.task",
#                                      log_info="exec get_tracking_data_server",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
# @celery.task(bind=True)
# def get_stats_data_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         logger.info("[taskId:%s]start exec get_stats_data  " % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#         result = real_time_valuation.get_stats_data(task_id, 'get_stats_data')
#         logger.info("[taskId:%s]exec get_stats_data finished ,result:%s" % (task_id, result))
#         end_time = datetime.now()
#
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.exception('[taskId:%s]start exec get_stats_data,error' % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="ScheduleFundChangeDeployment.task",
#                                      log_info="exec get_stats_data",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)



# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
# @celery.task(bind=True)
# def get_tracking_data_server_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         logger.info("[taskId:%s]start exec get_tracking_data_server  " % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#         result = real_time_valuation.get_tracking_data_server(task_id, 'get_tracking_data_server')
#         logger.info("[taskId:%s]exec get_tracking_data_server finished ,result:%s" % (task_id, result))
#         end_time = datetime.now()
#
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.exception('[taskId:%s]start exec get_tracking_data_server,error' % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="ScheduleFundChangeDeployment.task",
#                                      log_info="exec get_tracking_data_server",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
# @celery.task(bind=True)
# def top_ten_stocks_style_deployment_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         logger.info("[taskId:%s]start exec top_ten_stocks_style_deployment  " % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#         result = top_ten_stocks_style_deployment.save_data()
#         logger.info("[taskId:%s]exec top_ten_stocks_style_deployment finished ,result:%s" % (task_id, result))
#
#         logger.info("[taskId:%s]start exec all_stocks_style_deployment  " % task_id)
#         result = all_stocks_style_deployment.save_data()
#         logger.info("[taskId:%s]exec all_stocks_style_deployment finished ,result:%s" % (task_id, result))
#
#         end_time = datetime.now()
#
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.exception('[taskId:%s]start exec top_ten_stocks_style_deployment,error' % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="top_ten_stocks_style_deployment_task",
#                                      log_info="exec top_ten_stocks_style_deployment",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def risk_indicators_kind_stats_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec risk_indicators_kind_stats_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = risk_indicators_kind_stats_deployment.save_data()
        logger.info("[taskId:%s]exec risk_indicators_kind_stats_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "risk_indicators_kind_stats_deployment", error_msg)
        logger.exception('[taskId:%s]start exec risk_indicators_kind_stats_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="risk_indicators_kind_stats_deployment_task",
                                     log_info="exec risk_indicators_kind_stats_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_assetallocation_mean_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_assetallocation_mean_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        # result = fund_assetallocation_mean_history.exec_save_data()
        # logger.info("[taskId:%s]exec fund_assetallocation_mean_history finished ,result:%s" % (task_id, result))

        result = fund_assetallocation_mean_deployment.save_data()
        logger.info("[taskId:%s]exec fund_assetallocation_mean_deployment finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_assetallocation_mean_deployment", error_msg)
        logger.exception('[taskId:%s]start exec fund_assetallocation_mean_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_assetallocation_mean_deployment_task",
                                     log_info="exec fund_assetallocation_mean_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_index_indicators_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec cal_index_indicators_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = index_indicators_calculator.calculate_index_indicators(task_id, "calculate_index_indicators")
        logger.info("[taskId:%s]exec calculate_index_indicators finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        result = index_indicators_calculator.calculate_index_indicators_track(task_id, "calculate_index_indicators_track")
        logger.info("[taskId:%s]exec calculate_index_indicators_track finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        logger.info("[taskId:%s]start exec calculate_indexes_period_return" % task_id)
        result = index_indicators_calculator.calculate_indexes_period_return(task_id, "calculate_indexes_period_return")
        logger.info("[taskId:%s]exec calculate_indexes_period_return finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_benchmark_period_return" % task_id)
        result = index_indicators_calculator.calculate_benchmark_period_return(task_id, "calculate_benchmark_period_return")
        logger.info("[taskId:%s]exec calculate_benchmark_period_return finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_index_indicators_week" % task_id)
        result = index_indicators_calculator.calculate_index_indicators_week(task_id, "calculate_index_indicators_week")
        logger.info("[taskId:%s]exec calculate_index_indicators_week finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec wx_index_daily_quote_commend" % task_id)
        result = wx_index_indicators_calculator.wx_index_daily_quote_commend(task_id, "wx_index_daily_quote_commend")
        logger.info("[taskId:%s]exec wx_index_daily_quote_commend finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec wx_index_category_performance" % task_id)
        result = wx_index_indicators_calculator.wx_index_category_performance(task_id, "wx_index_category_performance")
        logger.info("[taskId:%s]exec wx_index_category_performance finish, result:%s" % (task_id, result))


        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_index_indicators_deployment", error_msg)
        logger.exception('[taskId:%s]start exec cal_index_indicators_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_index_indicators_deployment_task",
                                     log_info="exec cal_index_indicators_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def product_summary_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec product_summary  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = product_summary.get_kind_returns(task_id, "get_kind_returns")
        logger.info("[taskId:%s]exec product_summary finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_rolling_returns_server  " % task_id)
        result = fund_return_risk.calculate_rolling_returns_server(task_id, "calculate_rolling_returns_server")
        logger.info("[taskId:%s]exec calculate_rolling_returns_server finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "product_summary", error_msg)
        logger.exception('[taskId:%s]start exec product_summary,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="product_summary_task",
                                     log_info="exec product_summary",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def update_fund_factor_exposures_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec update_fund_factor_exposures  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = update_fund_factor_exposures(task_id, "update_fund_factor_exposures")
        logger.info("[taskId:%s]exec update_fund_factor_exposures finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_fund_factor_exposures", error_msg)
        logger.exception('[taskId:%s]start exec update_fund_factor_exposures,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="update_fund_factor_exposures",
                                     log_info="exec update_fund_factor_exposures",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
# @celery.task(bind=True)
# def sync_company_info_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         logger.info("[taskId:%s]start exec sync_company_info  " % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#         result = sync_company_info.sync_company_info(task_id, "update_fund_company_info")
#         logger.info("[taskId:%s]exec sync_company_info finished ,result:%s" % (task_id, result))
#         end_time = datetime.now()
#
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         logger.exception('[taskId:%s]start exec sync_company_info,error' % task_id)
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="sync_company_info",
#                                      log_info="exec sync_company_info",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def update_fund_key_factor_exposures_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec update_fund_key_factor_exposures  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = update_fund_key_factor_exposures(task_id, "update_fund_key_factor_exposures")
        logger.info("[taskId:%s]exec update_fund_key_factor_exposures finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_fund_key_factor_exposures", error_msg)
        logger.exception('[taskId:%s]start exec update_fund_key_factor_exposures,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="update_fund_key_factor_exposures",
                                     log_info="exec update_fund_key_factor_exposures",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_quick_select_labels_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_quick_select_labels  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = fund_quick_select_labels.save_data()
        logger.info("[taskId:%s]exec fund_quick_select_labels finished ,result:%s" % (task_id, result))
        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_quick_select_labels", error_msg)
        logger.exception('[taskId:%s]start exec fund_quick_select_labels,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_quick_select_labels",
                                     log_info="exec fund_quick_select_labels",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def warning_v16_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec warning_v16  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec warning_v16.update_stock_warnings  " % task_id)
        result = warning_v16_new.update_stock_warnings(task_id, "update_stock_warnings")
        logger.info("[taskId:%s]exec warning_v16.update_stock_warnings finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec warning_v16.save_warning_data  " % task_id)
        result = warning_v16_new.save_warning_data(task_id, "save_warning_data")
        logger.info("[taskId:%s]exec warning_v16.save_warning_data finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "warning_v16", error_msg)
        logger.exception('[taskId:%s]start exec warning_v16,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="warning_v16",
                                     log_info="exec warning_v16",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def good_pools_rev_history_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec good_pools_rev_history  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = sync_good_fund_pool.sync_good_fund_pool(task_id, "sync_good_fund_pool")
        logger.info("[taskId:%s]exec sync_good_fund_pool finished ,result:%s" % (task_id, result))

        result = good_pools_rev_history.save_data()
        logger.info("[taskId:%s]exec good_pools_rev_history finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "good_pools_rev_history", error_msg)
        logger.exception('[taskId:%s]start exec good_pools_rev_history,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="good_pools_rev_history",
                                     log_info="exec good_pools_rev_history",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fund_bond_style_BondStyle_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_bond_style_BondStyle  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = fund_bond_style.BondStyle().weekly_run()
        logger.info("[taskId:%s]exec fund_bond_style_BondStyle finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_bond_style_BondStyle", error_msg)
        logger.exception('[taskId:%s]start exec fund_bond_style_BondStyle,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_bond_style_BondStyle",
                                     log_info="exec fund_bond_style_BondStyle",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def user_portfolio_indicators_calculator_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec user_portfolio_indicators_calculator_task  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = cal_portfolio_indicators.user_portfolio_indicators_calculator(task_id, "user_portfolio_indicators_calculator")
        logger.info("[taskId:%s]exec user_portfolio_indicators_calculator_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "user_portfolio_indicators_calculator_task", error_msg)
        logger.exception('[taskId:%s]start exec user_portfolio_indicators_calculator_task,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="user_portfolio_indicators_calculator_task",
                                     log_info="exec user_portfolio_indicators_calculator_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def managerScenarioAnalysisTask(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec managerScenarioAnalysis  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = ManagerScenarioAnalysis().daily_run()
        logger.info("[taskId:%s]exec managerScenarioAnalysis finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "managerScenarioAnalysis", error_msg)
        logger.exception('[taskId:%s]start exec managerScenarioAnalysis,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="managerScenarioAnalysis",
                                     log_info="exec managerScenarioAnalysis",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def SHZQmanagerScenarioAnalysisTask(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec SHZQmanagerScenarioAnalysis  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        result = fund_manager_scenario_stats.manager_scenarios_stats(init=False)
        logger.info("[taskId:%s]exec SHZQmanagerScenarioAnalysis finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "SHZQmanagerScenarioAnalysis", error_msg)
        logger.exception('[taskId:%s]start exec SHZQmanagerScenarioAnalysis,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="SHZQmanagerScenarioAnalysis",
                                     log_info="exec SHZQmanagerScenarioAnalysis",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fundManagerRadarChartTask(self, task_id):
    '''

    zhijunfund-python.fund_manager_radar_chart.save_manager_industry_change()
    zhijunfund-python.fund_manager_radar_chart.monthly_run()

    monthly_run要放在save_manager_industry_change()和fundrating-python.cal_indicators_year.monthly_run()后面。
    数据库里对应的两个表是fund_manager_industry_change和fund_manager_radar_chart，都是新建的

    '''
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec fund_manager_radar_chart  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]exec fund_manager_radar_chart.save_manager_industry_change start")
        result = fund_manager_radar_chart.save_manager_industry_change()
        logger.info("[taskId:%s]exec fund_manager_radar_chart.save_manager_industry_change finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec fund_manager_radar_chart.monthly_run  " % task_id)
        result = fund_manager_radar_chart.monthly_run()
        logger.info("[taskId:%s]exec fund_manager_radar_chart.monthly_run finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_manager_radar_chart", error_msg)
        logger.exception('[taskId:%s]start exec fund_manager_radar_chart,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_manager_radar_chart",
                                     log_info="exec fund_manager_radar_chart",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_size_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_size" % task_id)
        result = sync_fund_size.sync_all_funds_sizes()
        result2 = sync_fund_size.sync_fund_size_change()
        result3 = sync_fund_size.sync_fund_info_new()
        logger.info("[taskId:%s]exec sync_fund_size finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_size", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_size, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_size.task",
                                     log_info="exec sync_fund_size",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_keystock_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_keystock" % task_id)
        result = sync_fund_keystock.sync_fund_keystock(task_id, "sync_fund_keystock", init=False)
        logger.info("[taskId:%s]exec sync_fund_keystock finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_keystock", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_keystock, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_keystock.task",
                                     log_info="exec sync_fund_keystock",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_stockdetail_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_stockdetail" % task_id)
        result = sync_fund_stockdetail.sync_fund_stockdetail(task_id, "sync_fund_stockdetail", init=False)
        logger.info("[taskId:%s]exec sync_fund_stockdetail finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_stockdetail", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_stockdetail, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_stockdetail.task",
                                     log_info="exec sync_fund_stockdetail",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_qdii_keystock_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_qdii_keystock" % task_id)
        result = sync_qdii_keystock.sync_qdii_keystock(task_id, "sync_qdii_keystock", init=False)
        logger.info("[taskId:%s]exec sync_qdii_keystock finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_qdii_keystock", error_msg)
        logger.exception('[taskId:%s]start exec sync_qdii_keystock, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_qdii_keystock.task",
                                     log_info="exec sync_qdii_keystock",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_qdii_stockdetail_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_qdii_stockdetail" % task_id)
        result = sync_qdii_stockdetail.sync_qdii_stockdetail(task_id, "sync_qdii_stockdetail", init=False)
        logger.info("[taskId:%s]exec sync_qdii_stockdetail finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_qdii_stockdetail", error_msg)
        logger.exception('[taskId:%s]start exec sync_qdii_stockdetail, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_qdii_stockdetail.task",
                                     log_info="exec sync_qdii_stockdetail",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_assetallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_assetallocation" % task_id)
        result = sync_fund_assetallocation.sync_fund_assetallocation(task_id, "sync_fund_assetallocation")
        logger.info("[taskId:%s]exec sync_fund_assetallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_assetallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_assetallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_assetallocation.task",
                                     log_info="exec sync_fund_assetallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def fundRadarChartTask(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_radar_chart.save_fund_industry_change  " % task_id)
        result = fund_radar_chart.save_fund_industry_change()
        logger.info("[taskId:%s]exec fund_radar_chart.save_fund_industry_change finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec fund_radar_chart.save_fund_radar_chart  " % task_id)
        result = fund_radar_chart.save_fund_radar_chart()
        logger.info("[taskId:%s]exec fund_radar_chart.save_fund_radar_chart finished ,result:%s" % (task_id, result))


        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_radar_chart", error_msg)
        logger.exception('[taskId:%s]start exec fund_radar_chart,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_radar_chart",
                                     log_info="exec fund_radar_chart",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def save_fund_factor_attribution_multithreading_Task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec save_fund_factor_attribution_multithreading  " % task_id)
        result = factor_attribution.save_fund_factor_attribution_multithreading()
        logger.info("[taskId:%s]exec save_fund_factor_attribution_multithreading finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "save_fund_factor_attribution_multithreading", error_msg)
        logger.exception('[taskId:%s]start exec save_fund_factor_attribution_multithreading,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="save_fund_factor_attribution_multithreading",
                                     log_info="exec save_fund_factor_attribution_multithreading",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def save_fund_multi_brinson_multithreading_Task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec save_fund_multi_brinson_multithreading " % task_id)
        result = return_attribution.save_fund_multi_brinson_multithreading()
        logger.info("[taskId:%s]exec save_fund_multi_brinson_multithreading finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "save_fund_multi_brinson_multithreading", error_msg)
        logger.exception('[taskId:%s]start exec save_fund_multi_brinson_multithreading,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="save_fund_multi_brinson_multithreading",
                                     log_info="exec save_fund_multi_brinson_multithreading",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def save_fund_industry_contribution_multithreading_Task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec save_fund_industry_contribution_multithreading " % task_id)
        result = return_attribution.save_fund_industry_contribution_multithreading()
        logger.info("[taskId:%s]exec save_fund_industry_contribution_multithreading finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "save_fund_industry_contribution_multithreading", error_msg)
        logger.exception('[taskId:%s]start exec save_fund_industry_contribution_multithreading,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="save_fund_industry_contribution_multithreading",
                                     log_info="exec save_fund_industry_contribution_multithreading",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def save_fund_indicators_multithreading_Task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec save_fund_indicators_multithreading " % task_id)
        result = fund_return_risk.save_fund_indicators_multithreading()
        logger.info("[taskId:%s]exec save_fund_indicators_multithreading finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "save_fund_indicators_multithreading", error_msg)
        logger.exception('[taskId:%s]start exec save_fund_indicators_multithreading,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="save_fund_indicators_multithreading",
                                     log_info="exec save_fund_indicators_multithreading",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def manager_classifier_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s] celery start exec manager_classifier  " % task_id)
        result = manager_classifier.quarterly_run()
        logger.info("[taskId:%s]celery exec manager_classifier finished ,result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "manager_classifier", error_msg)
        logger.exception('[taskId:%s]start exec manager_classifier,error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="manager_classifier.task",
                                     log_info="exec manager_classifier",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def manager_index_daily_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec manager_index_calculator.daily_run" % task_id)
        result = manager_index_calculator.daily_run()
        logger.info("[taskId:%s]exec manager_index_calculator.daily_run finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec manager_index_calculator.daily_run_topsis" % task_id)
        result = manager_index_calculator.daily_run_topsis()
        logger.info("[taskId:%s]exec manager_index_calculator.daily_run_topsis finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec manager_index_calculator.daily_run_first_class" % task_id)
        result = manager_index_calculator.daily_run_first_class()
        logger.info("[taskId:%s]exec manager_index_calculator.daily_run_first_class finish, result:%s" % (task_id, result))
        #
        # logger.info("[taskId:%s]start exec cal_manager_indicators" % task_id)
        # result = cal_indicators_daily.cal_indicators_1()
        # logger.info("[taskId:%s]exec cal_manager_indicators finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec cal_manager_indicators" % task_id)
        result = manager_indicators_calculator.cal_zj_manager_indicators()
        logger.info("[taskId:%s]exec cal_manager_indicators finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec cal_tracking_error" % task_id)
        result = cal_indicators_daily.cal_tracking_error()
        logger.info("[taskId:%s]exec cal_tracking_error finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "manager_index_daily", error_msg)
        logger.exception('[taskId:%s]start exec manager_index_daily, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="manager_index_daily.task",
                                     log_info="exec manager_index_daily",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True, max_retries=3)
def sync_company_info_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_company_info" % task_id)
        result = sync_company_info.sync_company_info(task_id, "sync_company_info")
        logger.info("[taskId:%s]exec sync_company_info finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_company_info", error_msg)
        logger.exception('[taskId:%s]start exec sync_company_info, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_company_info.task",
                                     log_info="exec sync_company_info",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_stock_daily_quote_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_stock_daily_quote" % task_id)
        result = sync_stock_daily_quote.sync_stock_daily_quote(task_id, "sync_stock_daily_quote", secucodes)
        logger.info("[taskId:%s]exec sync_stock_daily_quote finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
        if secucodes:
            # 通知java更新ES基金净值，zhijunfund暂时没有从这取数据
            pass
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_stock_daily_quote", error_msg)
        logger.exception('[taskId:%s]start exec sync_stock_daily_quote, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_stock_daily_quote.task",
                                     log_info="exec sync_stock_daily_quote",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_kc_stock_daily_quote_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_kc_stock_daily_quote" % task_id)
        result = sync_stock_daily_quote.sync_kc_stock_daily_quote(task_id, "sync_kc_stock_daily_quote", secucodes)
        logger.info("[taskId:%s]exec sync_kc_stock_daily_quote finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
        if secucodes:
            # 通知java更新ES基金净值，zhijunfund暂时没有从这取数据
            pass
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_kc_stock_daily_quote", error_msg)
        logger.exception('[taskId:%s]start exec sync_kc_stock_daily_quote, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_kc_stock_daily_quote.task",
                                     log_info="exec sync_kc_stock_daily_quote",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_indicators_year_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s] celery start exec cal_indicators_year  " % task_id)
        result = cal_indicators_year.monthly_run()
        logger.info("[taskId:%s]celery exec cal_indicators_year finished ,result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_indicators_year", error_msg)
        logger.exception('[taskId:%s]start exec cal_indicators_year,error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_indicators_year.task",
                                     log_info="exec cal_indicators_year",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def cal_indicators_subclass_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s] celery start exec cal_indicators_subclass  " % task_id)
        result = cal_indicators_daily.cal_indicators_subclass()
        logger.info("[taskId:%s]celery exec cal_indicators_subclass finished ,result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_indicators_subclass", error_msg)
        logger.exception('[taskId:%s]start exec cal_indicators_subclass,error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_indicators_subclass.task",
                                     log_info="exec cal_indicators_subclass",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def define_fund_stock_style_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec define_fund_stock_style" % task_id)
        result = fund_style_deployment.define_fund_stock_style(task_id, "define_fund_stock_style", init=False)
        logger.info("[taskId:%s]exec define_fund_stock_style finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec get_return_forecast_filter" % task_id)
        #result = sync_fund_industryallocation.get_return_forecast_filter(task_id, "get_return_forecast_filter")
        #logger.info("[taskId:%s]exec get_return_forecast_filter finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "define_fund_stock_style", error_msg)
        logger.exception('[taskId:%s]start exec define_fund_stock_style, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="define_fund_stock_style.task",
                                     log_info="exec define_fund_stock_style",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def calculate_fund_accuunit_return_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec calculate_fund_accuunit_return" % task_id)
        result = fund_ret_calculator.calculate_fund_accuunit_return(task_id, "calculate_fund_accuunit_return",
                                                                    secucodes)
        logger.info("[taskId:%s]exec calculate_fund_accuunit_return finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
        if secucodes:
            # 通知java更新ES基金净值
            RedisUtil.lpush("funddata:fund_return:secucodes", secucodes, 3600)
            pass

    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_accuunit_return", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_accuunit_return, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_accuunit_return.task",
                                     log_info="exec calculate_fund_accuunit_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def calculate_fund_complex_return_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = None
        logger.info("[taskId:%s]start exec calculate_fund_complex_return" % task_id)
        result = fund_ret_calculator.calculate_fund_complex_return(task_id, "calculate_fund_complex_return", secucodes)
        logger.info("[taskId:%s]exec calculate_fund_complex_return finish, result:%s" % (task_id, result))

        # logger.info("[taskId:%s]start exec calculate_fund_interval_return" % task_id)
        # result = fund_ret_calculator.calculate_fund_interval_return(task_id, "calculate_fund_interval_return",
        #                                                             secucodes)
        # logger.info("[taskId:%s]exec calculate_fund_interval_return finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_funds_period_return" % task_id)
        #result = fund_ret_calculator.calculate_funds_period_return(task_id, "calculate_funds_period_return", secucodes)
        #logger.info("[taskId:%s]exec calculate_funds_period_return finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
        if secucodes:
            # 通知java更新ES基金净值
            RedisUtil.lpush("funddata:fund_return:secucodes", secucodes, 3600)

    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_complex_return", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_complex_return, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_complex_return.task",
                                     log_info="exec calculate_fund_complex_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def calculate_funds_period_return_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        result = None
        #logger.info("[taskId:%s]start exec calculate_fund_complex_return" % task_id)
        #result = fund_ret_calculator.calculate_fund_complex_return(task_id, "calculate_fund_complex_return", secucodes)
        #logger.info("[taskId:%s]exec calculate_fund_complex_return finish, result:%s" % (task_id, result))

        # logger.info("[taskId:%s]start exec calculate_fund_interval_return" % task_id)
        # result = fund_ret_calculator.calculate_fund_interval_return(task_id, "calculate_fund_interval_return",
        #                                                             secucodes)
        # logger.info("[taskId:%s]exec calculate_fund_interval_return finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_funds_period_return" % task_id)
        result = fund_ret_calculator.calculate_funds_period_return(task_id, "calculate_funds_period_return", secucodes)
        logger.info("[taskId:%s]exec calculate_funds_period_return finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
        if secucodes:
            # 通知java更新ES基金净值
            RedisUtil.lpush("funddata:fund_return:secucodes", secucodes, 3600)

    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_funds_period_return", error_msg)
        logger.exception('[taskId:%s]start exec calculate_funds_period_return, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_funds_period_return.task",
                                     log_info="exec calculate_funds_period_return",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def calculate_fund_complex_return_orig_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec calculate_fund_complex_return_orig" % task_id)
        result = fund_ret_calculator.calculate_fund_complex_return_orig(task_id, "calculate_fund_complex_return_orig")
        logger.info("[taskId:%s]exec calculate_fund_complex_return_orig finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_complex_return_orig", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_complex_return_orig, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_complex_return_orig.task",
                                     log_info="exec calculate_fund_complex_return_orig",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def calculate_period_return_ranking_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec calculate_period_return_ranking" % task_id)
        result = fund_ret_calculator.calculate_period_return_ranking(task_id, "calculate_period_return_ranking", init=False)
        logger.info("[taskId:%s]exec calculate_period_return_ranking finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_period_return_mean" % task_id)
        result = fund_ret_calculator.calculate_period_return_mean(task_id, "calculate_period_return_mean")
        logger.info("[taskId:%s]exec calculate_period_return_mean finish, result:%s" % (task_id, result))
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_period_return_ranking", error_msg)
        logger.exception('[taskId:%s]start exec calculate_period_return_ranking, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_period_return_ranking.task",
                                     log_info="exec calculate_period_return_ranking",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def calculate_period_return_ranking_weekend_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec calculate_period_return_ranking_weekend" % task_id)
        result = fund_ret_calculator.calculate_period_return_mean_and_ranking_weekend(task_id, "calculate_period_return_ranking_weekend", init=False)
        logger.info("[taskId:%s]exec calculate_period_return_ranking_weekend finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_period_return_ranking_weekend", error_msg)
        logger.exception('[taskId:%s]start exec calculate_period_return_ranking_weekend, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_period_return_ranking_weekend.task",
                                     log_info="exec calculate_period_return_ranking_weekend",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def sync_index_daily_quote_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_index_daily_quote" % task_id)
        result = sync_index_daily_quote.sync_index_daily_quote(task_id, "sync_index_daily_quote")
        logger.info("[taskId:%s]exec sync_index_daily_quote finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_index_daily_quote", error_msg)
        logger.exception('[taskId:%s]start exec sync_index_daily_quote, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_index_daily_quote.task",
                                     log_info="exec sync_index_daily_quote",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def sync_index_daily_all_quote_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_index_daily_all_quote" % task_id)
        result = sync_index_daily_quote.sync_index_daily_all_quote(task_id, "sync_index_daily_all_quote")
        logger.info("[taskId:%s]exec sync_index_daily_all_quote finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_index_daily_all_quote", error_msg)
        logger.exception('[taskId:%s]start exec sync_index_daily_all_quote, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_index_daily_all_quote.task",
                                     log_info="exec sync_index_daily_all_quote",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def sync_fund_industryallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_industryallocation" % task_id)
        result = sync_fund_industryallocation.sync_fund_industryallocation(task_id, "sync_fund_industryallocation")
        logger.info("[taskId:%s]exec sync_fund_industryallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_industryallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_industryallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_industryallocation.task",
                                     log_info="exec sync_fund_industryallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_funds_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_funds" % task_id)
        result = sync_manager_funds.sync_manager_funds(task_id, "sync_manager_funds")
        logger.info("[taskId:%s]exec sync_manager_funds finish, result:%s" % (task_id, result))

        result = sync_manager_funds.sync_manager_funds_priv(task_id, "sync_manager_funds_priv")
        logger.info("[taskId:%s]exec manager_priv_funds finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_funds", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_funds, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_funds.task",
                                     log_info="exec sync_manager_funds",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# @celery.task(bind=True, max_retries=3)
# def calculate_fund_indicators_task(self, task_id):
#     start_time = datetime.now()
#     end_time = None
#     error_msg = None
#     try:
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=0, status="1",
#                                                  insert_rows=None)
#
#         logger.info("[taskId:%s]start exec calculate_fund_indicators" % task_id)
#         result = fund_indicators_calculator.calculate_fund_indicators(task_id, "calculate_fund_indicators")
#         logger.info("[taskId:%s]exec calculate_fund_indicators finish, result:%s" % (task_id, result))
#
#         logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
#         result = fund_indicators_calculator.calculate_fund_indicator_mean(task_id, "calculate_fund_indicator_mean")
#         logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))
#
#         logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
#         result = fund_indicators_calculator.calculate_fund_return_risk_rank(task_id, "calculate_fund_return_risk_rank")
#         logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))
#
#         end_time = datetime.now()
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="2",
#                                                  insert_rows=None)
#     except Exception as e:
#         error_msg = traceback.format_exc()
#         SendMailUtil.send_mail(task_id, "calculate_fund_indicators", error_msg)
#         logger.exception('[taskId:%s]start exec calculate_fund_indicators, error' % task_id)
#         end_time = datetime.now()
#         TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
#                                                  progress=1, status="-1",
#                                                  insert_rows=None)
#     finally:
#         # 插入到日志表表中
#         TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
#                                      function_name="calculate_fund_indicators.task",
#                                      log_info="exec calculate_fund_indicators",
#                                      log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_bondtype_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_bondtype" % task_id)
        result = sync_fund_bondtype.sync_fund_bondtype(task_id, "sync_fund_bondtype")
        logger.info("[taskId:%s]exec sync_fund_bondtype finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_bondtype", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_bondtype, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_bondtype.task",
                                     log_info="exec sync_fund_bondtype",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_qdii_assetallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_qdii_assetallocation" % task_id)
        result = sync_qdii_assetallocation.sync_qdii_assetallocation(task_id, "sync_qdii_assetallocation")
        logger.info("[taskId:%s]exec sync_qdii_assetallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_qdii_assetallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_qdii_assetallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_qdii_assetallocation.task",
                                     log_info="exec sync_qdii_assetallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


# 通过celery.task装饰耗时任务函数,bind为True会传入self给被装饰的函数,用于记录和更新任务状态
@celery.task(bind=True)
def zj_fund_labels_deployment_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        logger.info("[taskId:%s]start exec zj_fund_labels_deployment  " % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_preference" % task_id)
        result = sync_fund_preference.sync_fund_preference(task_id, "sync_fund_preference")
        logger.info("[taskId:%s]exec sync_fund_preference finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec sync_fund_labels_zj" % task_id)
        result = zj_fund_labels_deployment.sync_fund_labels_zj(task_id, "sync_fund_labels_zj")
        logger.info("[taskId:%s]exec sync_fund_labels_zj finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "zj_fund_labels_deployment", error_msg)
        logger.exception('[taskId:%s]start exec zj_fund_labels_deployment,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="zj_fund_labels_deployment.task",
                                     log_info="exec zj_fund_labels_deployment",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def calculate_fund_indicators_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_fund_mean_return_by_label" % task_id)
        result = calculate_fund_mean_return_by_label.calculate_fund_mean_return_by_label(task_id,
                                                                                         "calculate_fund_mean_return_by_label")
        logger.info("[taskId:%s]exec calculate_fund_mean_return_by_label finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicators" % task_id)
        result = fund_indicators_calculator.calculate_fund_indicators(task_id, "calculate_fund_indicators")
        logger.info("[taskId:%s]exec calculate_fund_indicators finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
        result = fund_indicators_calculator.calculate_fund_indicator_mean(task_id, "calculate_fund_indicator_mean")
        logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
        result = fund_indicators_calculator.calculate_fund_return_risk_rank(task_id, "calculate_fund_return_risk_rank")
        logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_indicators, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators.task",
                                     log_info="exec calculate_fund_indicators",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def calculate_fund_indicators_new_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_fund_mean_return_by_label" % task_id)
        result = calculate_fund_mean_return_by_label.calculate_fund_mean_return_by_label(task_id,
                                                                                         "calculate_fund_mean_return_by_label")
        logger.info("[taskId:%s]exec calculate_fund_mean_return_by_label finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicators_new" % task_id)
        result = fund_indicators_calculator.calculate_fund_indicators_new(task_id, "calculate_fund_indicators_new")
        logger.info("[taskId:%s]exec calculate_fund_indicators_new finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
        result = fund_indicators_calculator.calculate_fund_indicator_mean(task_id, "calculate_fund_indicator_mean")
        logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
        result = fund_indicators_calculator.calculate_fund_return_risk_rank(task_id, "calculate_fund_return_risk_rank")
        logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators_new", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_indicators_new, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators_new.task",
                                     log_info="exec calculate_fund_indicators_new",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def calculate_fund_indicators_weekend_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        #logger.info("[taskId:%s]start exec calculate_fund_mean_return_by_label" % task_id)
        #result = calculate_fund_mean_return_by_label.calculate_fund_mean_return_by_label(task_id,
        #                                                                                 "calculate_fund_mean_return_by_label")
        #logger.info("[taskId:%s]exec calculate_fund_mean_return_by_label finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_indicators_weekend" % task_id)
        result = fund_indicators_calculator.calculate_fund_indicators_weekend(task_id, "calculate_fund_indicators_weekend")
        logger.info("[taskId:%s]exec calculate_fund_indicators_weekend finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
        #result = fund_indicators_calculator.calculate_fund_indicator_mean(task_id, "calculate_fund_indicator_mean")
        #logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
        #result = fund_indicators_calculator.calculate_fund_return_risk_rank(task_id, "calculate_fund_return_risk_rank")
        #logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_indicators_weekend", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_indicators_weekend, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_indicators_weekend.task",
                                     log_info="exec calculate_fund_indicators_weekend",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def calculate_fund_manager_interval_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        #logger.info("[taskId:%s]start exec calculate_fund_mean_return_by_label" % task_id)
        #result = calculate_fund_mean_return_by_label.calculate_fund_mean_return_by_label(task_id,
        #                                                                                 "calculate_fund_mean_return_by_label")
        #logger.info("[taskId:%s]exec calculate_fund_mean_return_by_label finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_fund_manager_interval_rank" % task_id)
        result = fund_manager_interval_rank_new.getFundManagerRank(task_id, "fund_manager_interval_rank")
        logger.info("[taskId:%s]exec calculate_fund_manager_interval_rank finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_fund_indicator_mean" % task_id)
        #result = fund_indicators_calculator.calculate_fund_indicator_mean(task_id, "calculate_fund_indicator_mean")
        #logger.info("[taskId:%s]exec calculate_fund_indicator_mean finish, result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_fund_return_risk_rank" % task_id)
        #result = fund_indicators_calculator.calculate_fund_return_risk_rank(task_id, "calculate_fund_return_risk_rank")
        #logger.info("[taskId:%s]exec calculate_fund_return_risk_rank finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_manager_interval_rank", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_manager_interval_rank, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_manager_interval_rank.task",
                                     log_info="exec calculate_fund_manager_interval_rank",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True, max_retries=3)
def save_fund_asset_type_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec save_fund_asset_type_task" % task_id)
        result = parse_fund_asset_type.save_fund_asset_type(task_id, "save_fund_asset_type_task")
        logger.info("[taskId:%s]exec save_fund_asset_type_task finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec fund_industryallocation_filter" % task_id)
        result = sync_fund_industryallocation.fund_industryallocation_filter(task_id, "fund_industryallocation_filter")
        logger.info("[taskId:%s]exec fund_industryallocation_filter finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec fund_type_filter" % task_id)
        result = sync_fund_industryallocation.fund_type_filter(task_id, "fund_type_filter")
        logger.info("[taskId:%s]exec fund_type_filter finish, result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec fund_assetallocation_filter" % task_id)
        result = sync_fund_industryallocation.fund_assetallocation_filter(task_id, "fund_assetallocation_filter")
        logger.info("[taskId:%s]exec fund_assetallocation_filter finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "save_fund_asset_type", error_msg)
        logger.exception('[taskId:%s]start exec save_fund_asset_type_task, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="save_fund_asset_type_task.task",
                                     log_info="exec save_fund_asset_type_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def cal_shzq_manager_indicators_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec cal_shzq_manager_indicators" % task_id)
        result = manager_indicators_calculator.cal_manager_indicators(task_id, "cal_manager_indicators")
        logger.info("[taskId:%s]exec cal_shzq_manager_indicators finish, result:%s" % (task_id, result))

        # logger.info("[taskId:%s]start exec calculate_manager_indicator_mean" % task_id)
        # result = manager_indicators_calculator.calculate_manager_indicator_mean(task_id, "calculate_manager_indicator_mean")
        # logger.info("[taskId:%s]start exec calculate_manager_indicator_mean" % task_id)

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "cal_shzq_manager_indicators", error_msg)
        logger.exception('[taskId:%s]start exec cal_shzq_manager_indicators, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="cal_shzq_manager_indicators.task",
                                     log_info="exec cal_shzq_manager_indicators",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_sectorallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_sectorallocation" % task_id)
        result = sync_fund_sectorallocation.sync_fund_sectorallocation(task_id, "sync_fund_sectorallocation")
        logger.info("[taskId:%s]exec sync_fund_sectorallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_sectorallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_sectorallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_sectorallocation.task",
                                     log_info="exec sync_fund_sectorallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_keybond_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_keybond" % task_id)
        result = sync_fund_keybond.sync_fund_keybond(task_id, "sync_fund_keybond")
        logger.info("[taskId:%s]exec sync_fund_keybond finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_keybond", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_keybond, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_keybond.task",
                                     log_info="exec sync_fund_keybond",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_assetallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_assetallocation" % task_id)
        result = sync_manager_assetallocation.sync_manager_assetallocation(task_id, "sync_manager_assetallocation")
        logger.info("[taskId:%s]exec sync_manager_assetallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_assetallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_assetallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_assetallocation.task",
                                     log_info="exec sync_manager_assetallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_keystock_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_keystock" % task_id)
        result = sync_manager_keystock.sync_manager_keystock(task_id, "sync_manager_keystock")
        logger.info("[taskId:%s]exec sync_manager_keystock finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_keystock", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_keystock, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_keystock.task",
                                     log_info="exec sync_manager_keystock",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_bondtype_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_bondtype" % task_id)
        result = sync_manager_bondtype.sync_manager_bondtype(task_id, "sync_manager_bondtype")
        logger.info("[taskId:%s]exec sync_manager_bondtype finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_bondtype", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_bondtype, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_bondtype.task",
                                     log_info="exec sync_manager_bondtype",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_bondrating_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_bondrating" % task_id)
        result = sync_manager_bondrating.sync_manager_bondrating(task_id, "sync_manager_bondrating")
        logger.info("[taskId:%s]exec sync_manager_bondrating finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_bondrating", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_bondrating, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_bondrating.task",
                                     log_info="exec sync_manager_bondrating",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_industryallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_industryallocation" % task_id)
        result = sync_manager_industryallocation.sync_manager_industryallocation(
            task_id, "sync_manager_industryallocation")
        logger.info("[taskId:%s]exec sync_manager_industryallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_industryallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_industryallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_industryallocation.task",
                                     log_info="exec sync_manager_industryallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_sectorallocation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_sectorallocation" % task_id)
        result = sync_manager_sectorallocation.sync_manager_sectorallocation(
            task_id, "sync_manager_sectorallocation")
        logger.info("[taskId:%s]exec sync_manager_sectorallocation finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_sectorallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_sectorallocation, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_sectorallocation.task",
                                     log_info="exec sync_manager_sectorallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_keybond_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_keybond" % task_id)
        result = sync_manager_keybond.sync_manager_keybond(
            task_id, "sync_manager_keybond")
        logger.info("[taskId:%s]exec sync_manager_keybond finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_keybond", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_keybond, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_keybond.task",
                                     log_info="exec sync_manager_keybond",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_manager_stockdetail_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_stockdetail" % task_id)
        result = sync_manager_stockdetail.sync_manager_stockdetail(
            task_id, "sync_manager_stockdetail")
        logger.info("[taskId:%s]exec sync_manager_stockdetail finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_stockdetail", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_stockdetail, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_stockdetail.task",
                                     log_info="exec sync_manager_stockdetail",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_fund_bondrating_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_fund_bondrating" % task_id)
        result = sync_fund_bondrating.sync_fund_bondrating(task_id, "sync_fund_bondrating")
        logger.info("[taskId:%s]exec sync_fund_bondrating finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_bondrating", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_bondrating, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_bondrating.task",
                                     log_info="exec sync_fund_bondrating",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_qdii_keybond_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec sync_qdii_keybond" % task_id)
        result = sync_qdii_keybond.sync_qdii_keybond(task_id, "sync_qdii_keybond")
        logger.info("[taskId:%s]exec sync_qdii_keybond finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_qdii_keybond", error_msg)
        logger.exception('[taskId:%s]start exec sync_qdii_keybond, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_qdii_keybond.task",
                                     log_info="exec sync_qdii_keybond",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def update_abnormal_fund_returns_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)
        logger.info("[taskId:%s]start exec update_abnormal_fund_returns" % task_id)
        result = fund_abnormal.update_abnormal_fund_returns(task_id, "update_abnormal_fund_returns")
        logger.info("[taskId:%s]exec update_abnormal_fund_returns finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_abnormal_fund_returns", error_msg)
        logger.exception('[taskId:%s]start exec update_abnormal_fund_returns, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="update_abnormal_fund_returns.task",
                                     log_info="exec update_abnormal_fund_returns",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_scenario_stats_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_scenario_stats_task " % task_id)
        result = fund_scenario_stats.FundScenarioAnalysisSHZQ().daily_run()
        logger.info("[taskId:%s]exec fund_scenario_stats_task finished ,result:%s" % (task_id, result))

        # logger.info("[taskId:%s]start exec fund_scenario_stats_shqz_task " % task_id)
        # result = fund_scenario_stats.calculate_fund_scenarios_stats(init=False)
        # logger.info("[taskId:%s]exec fund_scenario_stats_shqz_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_scenario_stats_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_scenario_stats_task,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_scenario_stats_task",
                                     log_info="exec fund_scenario_stats_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def update_all_clients_indicators_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec update_all_clients_holding_by_quarter_task " % task_id)
        result = client_analysis_new.update_all_clients_holding_by_quarter(task_id, "update_all_clients_holding_by_quarter")
        logger.info(
            "[taskId:%s]exec update_all_clients_holding_by_quarter_task finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec update_all_clients_indicators_task " % task_id)
        result = client_analysis_new.update_all_clients_indicators(task_id, 'update_all_clients_indicators')
        logger.info("[taskId:%s]exec update_all_clients_indicators_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_all_clients_indicators_task", error_msg)
        logger.exception('[taskId:%s]start exec update_all_clients_indicators_task,error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="update_all_clients_indicators_task",
                                     log_info="exec update_all_clients_indicators_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_fund_awards_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_awards_task " % task_id)
        result = sync_fund_awards.sync_fund_awards(task_id, 'sync_fund_awards')
        logger.info("[taskId:%s]exec sync_fund_awards_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_awards_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_awards_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_awards_task",
                                     log_info="exec sync_fund_awards_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_awards_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_awards_task " % task_id)
        result = sync_manager_awards.sync_manager_awards(task_id, 'sync_manager_awards')
        logger.info("[taskId:%s]exec sync_manager_awards_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_awards_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_awards_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_awards_task",
                                     log_info="exec sync_manager_awards_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_mf_purchaseandredeem_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_mf_purchaseandredeem_task " % task_id)
        result = sync_mf_purchaseandredeem.get_mf_purchaseandredeem()
        logger.info("[taskId:%s]exec sync_mf_purchaseandredeem_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_mf_purchaseandredeem_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_mf_purchaseandredeem_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_mf_purchaseandredeem_task",
                                     log_info="exec sync_mf_purchaseandredeem_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True, max_retries=3)
def sync_mf_mfweeklyyield_task(self, task_id, secucodes):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_mf_mfweeklyyield" % task_id)
        result = sync_mf_mfweeklyyield.sync_mf_mfweeklyyield(
            task_id, "sync_mf_mfweeklyyield", secucodes)
        logger.info("[taskId:%s]exec sync_mf_mfweeklyyield finish, result:%s" % (task_id, result))

        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)

        if secucodes:
            pass
            # 通知java更新ES基金净值
            # RedisUtil.lpush("funddata:fund_return:secucodes", secucodes, 3600)

    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_mf_mfweeklyyield", error_msg)
        logger.exception('[taskId:%s]start exec sync_mf_mfweeklyyield, error' % task_id)
        end_time = datetime.now()
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_mf_mfweeklyyield.task",
                                     log_info="exec sync_mf_mfweeklyyield",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_stock_industry_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_stock_industry_task " % task_id)
        result = sync_stock_industry.sync_stock_industry()
        logger.info("[taskId:%s]exec sync_stock_industry_task finished ,result:%s" % (task_id, result))

        #logger.info("[taskId:%s]start exec calculate_index_indicators_single_month " % task_id)
        #result = calculate_index_earning_probability.calculate_index_indicators_single_month("ss","ss")
        #logger.info("[taskId:%s]exec calculate_index_indicators_single_month finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_stock_industry_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_stock_industry_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_stock_industry_task",
                                     log_info="exec sync_stock_industry_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def calculate_index_earning_probability_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)


        logger.info("[taskId:%s]start exec calculate_index_earning_probability_task " % task_id)
        result = calculate_index_earning_probability.calculate_index_earning_probability_task("ss","ss")
        logger.info("[taskId:%s]exec calculate_index_earning_probability_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_index_earning_probability_task", error_msg)
        logger.exception('[taskId:%s]start exec calculate_index_earning_probability_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_index_earning_probability_task",
                                     log_info="exec calculate_index_earning_probability_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def calculate_index_invest_cost_effect(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_index_invest_cost_effect " % task_id)
        result = calculate_index_earning_probability.calculate_index_invest_cost_effect("ss","ss")
        logger.info("[taskId:%s]exec calculate_index_invest_cost_effect finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec calculate_index_indicators_ranking_task " % task_id)
        result = calculate_index_earning_probability.calculate_index_indicators_ranking_task("ss", "ss")
        logger.info("[taskId:%s]exec calculate_index_indicators_ranking_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_index_invest_cost_effect", error_msg)
        logger.exception('[taskId:%s]start exec calculate_index_invest_cost_effect, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_index_invest_cost_effect",
                                     log_info="exec calculate_index_invest_cost_effect",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_index_industryallocation(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_index_industryallocation " % task_id)
        result = sync_fund_industryallocation.sync_index_industryallocation("ss","ss")
        logger.info("[taskId:%s]exec sync_index_industryallocation finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_index_industryallocation", error_msg)
        logger.exception('[taskId:%s]start exec sync_index_industryallocation, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_index_industryallocation",
                                     log_info="exec sync_index_industryallocation",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def calculate_index_stock_style_by_date(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_index_stock_style_by_date " % task_id)
        result = calculate_index_earning_probability.calculate_index_stock_style_by_date("ss","ss")
        logger.info("[taskId:%s]exec calculate_index_stock_style_by_date finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_index_stock_style_by_date", error_msg)
        logger.exception('[taskId:%s]start exec calculate_index_stock_style_by_date, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_index_stock_style_by_date",
                                     log_info="exec calculate_index_stock_style_by_date",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_size_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_size_task " % task_id)
        result = sync_manager_size.sync_manager_size(task_id, 'sync_manager_size')
        logger.info("[taskId:%s]exec sync_manager_size_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_size_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_size_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_size_task",
                                     log_info="exec sync_manager_size_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_termtime_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_termtime_task " % task_id)
        result = sync_manager_termtime.sync_manager_termtime(task_id, 'sync_manager_termtime')
        logger.info("[taskId:%s]exec sync_manager_termtime_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_termtime_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_termtime_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_termtime_task",
                                     log_info="exec sync_manager_termtime_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_mf_investindustry_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_mf_investindustry_task " % task_id)
        result = sync_mf_investindustry.get_mf_investindustry(task_id, 'sync_mf_investindustry')
        logger.info("[taskId:%s]exec sync_mf_investindustry_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_mf_investindustry_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_mf_investindustry_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_mf_investindustry_task",
                                     log_info="exec sync_mf_investindustry_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_fund_keyfund_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_keyfund_task " % task_id)
        result = sync_fund_keyfund.sync_fund_keyfund(task_id, 'sync_fund_keyfund')
        logger.info("[taskId:%s]exec sync_fund_keyfund_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_keyfund_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_keyfund_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_keyfund_task",
                                     log_info="exec sync_fund_keyfund_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_fund_funddetail_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_funddetail_task " % task_id)
        result = sync_fund_funddetail.sync_fund_funddetail(task_id, 'sync_fund_funddetail')
        logger.info("[taskId:%s]exec sync_fund_funddetail_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_funddetail_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_funddetail_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_funddetail_task",
                                     log_info="exec sync_fund_funddetail_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_stock_valuation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_stock_valuation_task " % task_id)
        result = sync_stock_valuation.get_pepb_information()
        logger.info("[taskId:%s]exec sync_stock_valuation_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_stock_valuation_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_stock_valuation_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_stock_valuation_task",
                                     log_info="exec sync_stock_valuation_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_index_valuation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_index_valuation_task " % task_id)
        result = sync_index_valuation.get_index_information()
        logger.info("[taskId:%s]exec sync_index_valuation_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_index_valuation_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_index_valuation_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_index_valuation_task",
                                     log_info="exec sync_index_valuation_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_turnover_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_turnover_task " % task_id)
        result = fund_turnover.fund_turnover_weekly(init=False)
        logger.info("[taskId:%s]exec fund_turnover_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_turnover_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_turnover_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_turnover_task",
                                     log_info="exec fund_turnover_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_stock_valuation_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_stock_valuation_task " % task_id)
        result = fund_stock_valuation.fund_valuation_weekly(init=False)
        logger.info("[taskId:%s]exec fund_stock_valuation_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_stock_valuation_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_stock_valuation_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_stock_valuation_task",
                                     log_info="exec fund_stock_valuation_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_keystock_stats_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_keystock_stats_task " % task_id)
        result = fund_keystock_stats.keystock_stats_weekly(init=False)
        logger.info("[taskId:%s]exec fund_keystock_stats_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_keystock_stats_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_keystock_stats_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_keystock_stats_task",
                                     log_info="exec fund_keystock_stats_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_mf_fundtradeinfo_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_mf_fundtradeinfo_task " % task_id)
        result = sync_mf_fundtradeinfo.sync_mf_fundtradeinfo()
        logger.info("[taskId:%s]exec sync_mf_fundtradeinfo_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_mf_fundtradeinfo_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_mf_fundtradeinfo_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_mf_fundtradeinfo_task",
                                     log_info="exec sync_mf_fundtradeinfo_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_qdii_keyfund_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_qdii_keyfund_task " % task_id)
        result = sync_qdii_keyfund.sync_qdii_keyfund(task_id, 'sync_qdii_keyfund')
        logger.info("[taskId:%s]exec sync_qdii_keyfund_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_qdii_keyfund_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_qdii_keyfund_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_qdii_keyfund_task",
                                     log_info="exec sync_qdii_keyfund_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_fund_company_information_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_company_information_task " % task_id)
        result = sync_fund_company_information.sync_fund_company_information(task_id, 'sync_fund_company_information')
        logger.info("[taskId:%s]exec sync_fund_company_information_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_company_information_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_company_information_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_company_information_task",
                                     log_info="exec sync_fund_company_information_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_experience_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_experience_task " % task_id)
        result = sync_manager_experience.sync_manager_experience(task_id, 'sync_manager_experience')
        logger.info("[taskId:%s]exec sync_manager_experience_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_experience_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_experience_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_experience_task",
                                     log_info="exec sync_manager_experience_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_shzq_stock_factor_exposures_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_shzq_stock_factor_exposures_task " % task_id)
        result = shzq_factor_attribution.sync_shzq_stock_factor_exposures(init=False)
        logger.info("[taskId:%s]exec sync_shzq_stock_factor_exposures_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_shzq_stock_factor_exposures_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_shzq_stock_factor_exposures_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_shzq_stock_factor_exposures_task",
                                     log_info="exec sync_shzq_stock_factor_exposures_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)



@celery.task(bind=True)
def sync_fund_shareschange_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_shareschange_task " % task_id)
        result = sync_fund_shareschange.sync_fund_shareschange()
        logger.info("[taskId:%s]exec sync_fund_shareschange_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_shareschange_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_shareschange_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_shareschange_task",
                                     log_info="exec sync_fund_shareschange_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_fund_style_square_lable_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_style_square_lable_task " % task_id)
        result = sync_fund_style_square_lable.sync_fund_style_square_lable()
        logger.info("[taskId:%s]exec sync_fund_style_square_lable_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_style_square_lable_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_style_square_lable_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_style_square_lable_task",
                                     log_info="exec sync_fund_style_square_lable_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_index_componentsweight_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_index_componentsweight_task " % task_id)
        result = sync_index_componentsweight.sync_index_componentsweight()
        logger.info("[taskId:%s]exec sync_index_componentsweight_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_index_componentsweight_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_index_componentsweight_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_index_componentsweight_task",
                                     log_info="exec sync_index_componentsweight_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def sync_fund_scenarios_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_scenarios_return_task " % task_id)
        result = sync_fund_scenarios_return.sync_fund_scenarios_return()
        logger.info("[taskId:%s]exec sync_fund_scenarios_return_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_scenarios_return_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_scenarios_return_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_scenarios_return_task",
                                     log_info="exec sync_fund_scenarios_return_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def calculate_fund_earning_probability_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_fund_earning_probability_task " % task_id)
        result = calculate_fund_earning_probability.calculate_fund_earning_probability(
            task_id, 'calculate_fund_earning_probability')
        logger.info("[taskId:%s]exec calculate_fund_earning_probability_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_earning_probability_task", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_earning_probability_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_earning_probability_task",
                                     log_info="exec calculate_fund_earning_probability_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def fund_summarize_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_summarize_task " % task_id)
        result = fund_summarizer.calculate_fund_summarizes(task_id, 'calculate_fund_summarizes',
                                                           init=False)
        logger.info("[taskId:%s]exec fund_summarize_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_summarize_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_summarize_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_summarize_task",
                                     log_info="exec fund_summarize_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def manager_summarize_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec manager_summarize_task " % task_id)
        result = manager_summarizer.calculate_manager_summarizes(task_id, 'calculate_manager_summarizes',
                                                                 init=False)
        logger.info("[taskId:%s]exec manager_summarize_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "manager_summarize_task", error_msg)
        logger.exception('[taskId:%s]start exec manager_summarize_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="manager_summarize_task",
                                     log_info="exec manager_summarize_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def shzq_index_calculator_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec shzq_index_calculator_task " % task_id)
        result = shzq_index_calculator.calculate_shzq_index_daily_quote()
        logger.info("[taskId:%s]exec shzq_index_calculator_task finished ,result:%s" % (task_id, result))

        logger.info("[taskId:%s]start exec shzq_index_calculator_task " % task_id)
        result = shzq_index_calculator.define_shzq_index_sample(init=False)
        logger.info("[taskId:%s]exec shzq_index_calculator_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "shzq_index_calculator_task", error_msg)
        logger.exception('[taskId:%s]start exec shzq_index_calculator_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="shzq_index_calculator_task",
                                     log_info="exec shzq_index_calculator_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def fund_five_star_index_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec fund_five_star_index_task " % task_id)
        result = fund_five_star_index.sync_fund_star_index()
        logger.info("[taskId:%s]exec fund_five_star_index_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "fund_five_star_index_task", error_msg)
        logger.exception('[taskId:%s]start exec fund_five_star_index_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="fund_five_star_index_task",
                                     log_info="exec fund_five_star_index_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def sync_fund_five_star_year_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_five_star_year_task " % task_id)
        result = sync_fund_five_star_year.sync_fund_five_star_year()
        logger.info("[taskId:%s]exec sync_fund_five_star_year_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_five_star_year_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_five_star_year_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_five_star_year_task",
                                     log_info="exec sync_fund_five_star_year_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def sync_manager_fund_max_rank_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_manager_fund_max_rank_task " % task_id)
        result = sync_manager_fund_max_rank.sync_manager_fund_max_rank()
        logger.info("[taskId:%s]exec sync_manager_fund_max_rank_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_manager_fund_max_rank_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_manager_fund_max_rank_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_manager_fund_max_rank_task",
                                     log_info="exec sync_manager_fund_max_rank_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@celery.task(bind=True)
def sync_fund_hist_ret_calculator_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec sync_fund_his_interval_return_task " % task_id)
        result = sync_fund_hist_ret_calculator.fund_hist_ret_calculator()
        logger.info("[taskId:%s]exec sync_fund_his_interval_return_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "sync_fund_his_interval_return_task", error_msg)
        logger.exception('[taskId:%s]start exec sync_fund_his_interval_return_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="sync_fund_his_interval_return_task",
                                     log_info="exec sync_fund_his_interval_return_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)


@celery.task(bind=True)
def calculate_fund_brinson_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec calculate_fund_brinson_task " % task_id)
        result = ptfpy_usecases.calculate_fund_brinson()
        logger.info("[taskId:%s]exec calculate_fund_brinson_task finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "calculate_fund_brinson_task", error_msg)
        logger.exception('[taskId:%s]start exec calculate_fund_brinson_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="calculate_fund_brinson_task",
                                     log_info="exec calculate_fund_brinson_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)@celery.task(bind=True)


@celery.task(bind=True)
def update_specific_funds_return_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec update_specific_funds_return " % task_id)
        result = fund_ret_calculator.update_specific_funds_return('request_id', 'type', secucodes=None)
        logger.info("[taskId:%s]exec update_specific_funds_return finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "update_specific_funds_return_task", error_msg)
        logger.exception('[taskId:%s]start exec update_specific_funds_return_task, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="update_specific_funds_return_task",
                                     log_info="exec update_specific_funds_return_task",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)@celery.task(bind=True)


@celery.task(bind=True)
def funds_test_task(self, task_id):
    start_time = datetime.now()
    end_time = None
    error_msg = None
    try:
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="1",
                                                 insert_rows=None)

        logger.info("[taskId:%s]start exec funds_test " % task_id)
        result = fund_tast_run.run()
        logger.info("[taskId:%s]exec funds_test finished ,result:%s" % (task_id, result))

        end_time = datetime.now()

        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=1, status="2",
                                                 insert_rows=None)
    except Exception as e:
        error_msg = traceback.format_exc()
        SendMailUtil.send_mail(task_id, "funds_test", error_msg)
        logger.exception('[taskId:%s]start exec funds_test, error' % task_id)
        TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=end_time,
                                                 progress=0, status="-1",
                                                 insert_rows=None)
    finally:
        # 插入到日志表表中
        TSysTaskLogResource().insert(task_id=task_id, params=None, client_ip=None,
                                     function_name="funds_test",
                                     log_info="exec funds_test",
                                     log_detail_info=error_msg, info_type=None, start_time=start_time)

@task_postrun.connect
def close_session(*args, **kwargs):
    # Flask SQLAlchemy will automatically create new sessions for you from
    # a scoped session factory, given that we are maintaining the same app
    # context, this ensures tasks have a fresh session (e.g. session errors
    # won't propagate across tasks)
    db.session.remove()