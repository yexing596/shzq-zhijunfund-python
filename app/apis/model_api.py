#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/4/9 7:13 下午
# @author: ctp
import inspect
import traceback

from app import model
from app.base import *
from app.extensions import redis_client, celery
from app.utils import ToJsonDictUtil, util
import datetime
from app import extensions

ns = api.namespace('api', description='模型api接口')

modelRequestParams = api.model('modelRequestParams', {
    'type': fields.String(description='任务type', example='get_fund_historical_performance'),
    'request_id': fields.String(description='请求ID', example='test'),
    'exec_type': fields.String(description='执行任务类型', example='sync'),
    'index_id': fields.String(description='指数ID', example='test'),
    'index_code': fields.String(description='指数编码', example='test'),
    'asset_type': fields.String(description='任务type', example='test'),
    'selected_start': fields.String(description='任务type', example='test'),
    'selected_end': fields.String(description='任务type', example='test'),
    'optimization_method': fields.String(description='任务type', example='test'),
    'expected_return_method': fields.String(description='任务type', example='test'),
    'user_defined_return': fields.List(fields.String(description='')),
    'return_estimation_method': fields.String(description='任务type', example='test'),
    'risk_estimation_method': fields.String(description='任务type', example='test'),
    'robust_method': fields.String(description='任务type', example='test'),
    'provided_portfolio': fields.List(CusObj()),
    'comparison_method': fields.String(description='任务type', example='test'),
    'min_ret': fields.Float(description='任务type', example='test'),
    'max_vol': fields.Float(description='任务type', example='test'),
    'optimization_constraints': fields.List(CusObj()),
    'investor_views': fields.List(fields.String(description='')),
    'period': fields.String(description='任务type', example='test'),
    'fund_codes': fields.List(CusObj()),
    'w_list': fields.List(CusObj()),
    'date_list': fields.List(fields.String(description='')),
    'fund_innercode': fields.Integer(description='基金代码', example='988'),
    'begin_date': fields.String(description='开始时间', example='1990-01-01'),
    'start_date': fields.String(description='开始时间', example='1990-01-01'),
    'end_date': fields.String(description='结束时间', example='2020-05-20'),
    'personal_id': fields.Integer(description='基金经理内部编码', example=''),
    'personal_code': fields.Integer(description='基金经理代码', example=''),
    'manager_type': fields.String(description='基金经理类型', example=''),
    'period_name': fields.String(description='', example=''),
    'begin': fields.String(description='开始时间'),
    'end': fields.String(description='结束时间'),
    'inner_code_list': fields.List(fields.Integer(description='')),
    'frequency': fields.String(description='频率参数'),
    'freq': fields.String(description='频率参数'),
    'fund_code': fields.Integer(description=""),
    'inner_code': fields.Integer(description=""),
    'period2': fields.String(description='时间区间', example='36'),
    'category': fields.String(description='类别'),
    'industry_standard': fields.String(description='行业分类标准'),
    'stock_code': fields.String(description='股票代码'),
    'dis_type': fields.String(description='分布'),
    'rating_type': fields.String(description='债券评级类型'),
    'index_type': fields.String(description='指数类型'),
    'pagenum': fields.Integer(description=""),
    'num': fields.Integer(description=""),
    'fund_type': fields.String(description='', example='test'),
    'index_codes': fields.List(fields.String(description='', example="")),
    'user_id': fields.Integer(description='', example=1),
    'client_id': fields.Integer(description='', example=1),
    'fund_secucode': fields.String(description='', example='000001'),
    'dividend_reinvest': fields.Integer(description='', example=1),
    'min_time': fields.String(description=''),
    'tradingDay': fields.String(description='交易日'),
    'interval': fields.String(description='时间区间'),
    'port_type': fields.String(description='组合类型', example='top10'),
    'scenario_type': fields.Integer(description='', example='000001'),
    'upload_excel_data': fields.List(CusObj()),
    'manager_codes': fields.List(fields.Integer(description='')),
    'fund_pool': fields.List(CusObj()),
    'default_alloc': CusObj(),
    'selected_funds': fields.List(CusObj()),
    'new_fund': fields.Boolean(description='新基金收益是否用经理指数'),
    'port_id': fields.Integer(description='', example=1),
    'first_type': fields.String(description='基金一级分类类型', example='top10'),
    'second_type': fields.String(description='基金二级类型', example='top10'),
    'fund_class': fields.String(description='基金二级类型', example='top10'),
    'transact_id': fields.String(description='交易id', example='1416235624247185410'),
    'transactions': fields.List(CusObj()),
    'date': fields.String(description='日期'),
    'manager_types': fields.List(fields.Integer(description='')),
    'secuCode': fields.String(description='基金代码'),
    'x': fields.String(description='横坐标指标'),
    'y': fields.String(description='纵坐标指标'),
    'if_main': fields.Integer(description='', example=1),
    'fund_secucodes': fields.List(CusObj()),
    'value_type': fields.String(description='数值类型'),
    'indexs': fields.List(CusObj()),
    'benchmarkIndexs': fields.List(CusObj()),
    'endDate': fields.String(description='截止日期')
})
modelResponseResult = api.clone('scheduledResponse', baseResponse, {
    'data': CusObj(),
})


@ns.route('/modelApi', doc={"description": "模型api接口"})
class ModelApi(BaseResource):
    """
      模型公共接口
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(modelRequestParams)
    @ns.marshal_with(modelResponseResult)
    def post(self):
        logger.info("请求模型api")
        data = None
        try:
            start_time = datetime.datetime.now()
            data = api.payload
            request_method = getattr(model, data['type'])
            exec_type = data.get('exec_type')
            request_id = data.get('request_id')
            type = data['type']
            if not request_id:
                data['request_id'] = util.gen_uuid()
            # 方便测试
            if request_id == 'test':
                data['request_id'] = util.gen_uuid()

            if exec_type:
                del data['exec_type']
            else:
                exec_type = 'sync'
            # 获取方法的参数
            sig = inspect.signature(request_method)
            params = sig.parameters
            params_keys = params.keys()
            if 'type' not in params_keys:
                del data['type']
            if 'request_id' not in params_keys:
                del data['request_id']

            if exec_type == 'sync':
                result = self.sync_model_var(request_method, data)
                if isinstance(result, dict) and result.get('error_message'):
                    return ResultError(msg=result.get('error_message'))
                else:
                    return ResultSuccess(data=result)
            else:
                #extensions.executor.submit(self.async_model_var_task, request_id, request_method, data)
                celery_uuid = self.async_model_var_task.apply_async(kwargs={"request_id": request_id,
                                                                            "type": type,
                                                                            "request_params": data})
                return ResultSuccess(data={"request_id": request_id})
        except Exception as e:
            logger.exception('模型api接口出错%s' % data)
            return ResultError(msg='模型api接口出错')
        finally:
            pass

    def sync_model_var(self, request_method, request_params):
        '''
        同步调用
        '''
        error_data = None
        start_time = datetime.datetime.now()
        logger.info('执行同步计算request_params:%s' % request_params)
        message_data = None
        try:
            # model_result = request_method(**request_params)
            # 获取request_method方法的参数列表
            method_args = inspect.getfullargspec(request_method).args
            # 筛选出request_params中符合方法参数要求的键值对
            valid_params = {key: value for key, value in request_params.items() if key in method_args}
            # 调用request_method方法，只传递符合参数要求的参数
            model_result = request_method(**valid_params)
            result = ToJsonDictUtil().to_json_dict(model_result)
            return result
        except Exception as e:
            logger.error(f'[request_method:{request_method}] 异常报错: {traceback.format_exc()}')
        finally:
            # 插入到日志表表中
            log_detail_info = json.dumps(message_data['exceptAsset'], ensure_ascii=False) if message_data else None
            log_info = json.dumps(error_data, ensure_ascii=False) if error_data else None

    @celery.task(bind=True)
    def async_model_var_task(self, request_id, type, request_params):
        '''
        异步调用
        '''
        error_data = None
        start_time = datetime.datetime.now()
        logger.info('执行异步计算request_params:%s' % request_params)
        logger.info('[request_id:%s]执行异步计算开始' % request_id)
        except_all = None
        try:
            request_method = getattr(model, type)
            # model_result = request_method(**request_params)
            # 获取request_method方法的参数列表
            method_args = inspect.getfullargspec(request_method).args
            # 筛选出request_params中符合方法参数要求的键值对
            valid_params = {key: value for key, value in request_params.items() if key in method_args}
            # 调用request_method方法，只传递符合参数要求的参数
            model_result = request_method(**valid_params)
            result = ToJsonDictUtil().to_json_dict(model_result)
            if isinstance(result, dict) and result.get('error_message'):
                result['status'] = Result.ERROR
            else:
                result['status'] = Result.FINISHED
            result['source'] = 'source_python'
            key = 'python:request-result:{request_id}'.format(request_id=str(request_id))
            redis_client.set(key, json.dumps(result))
            redis_client.expire(key, 36000)
            logger.info('[request_id:%s]执行异步计算完成' % request_id)
        except Exception as e:
            logger.exception('[request_id:%s]执行异步计算,error' % request_id)
            error_msg = traceback.format_exc()
            error_data = {'errorMsg': "执行异步计算：" + error_msg}
            result = {'request_id': request_id, 'status': Result.ERROR}
            key = 'python.result-{request_id}'.format(request_id=str(request_id))
            redis_client.set(key, json.dumps(result))
            redis_client.expire(key, 36000)
        finally:
            end_time = datetime.datetime.now()
            # 插入到日志表表中
            log_detail_info = json.dumps(except_all, ensure_ascii=False) if except_all else None
            log_info = json.dumps(error_data, ensure_ascii=False) if error_data else None
