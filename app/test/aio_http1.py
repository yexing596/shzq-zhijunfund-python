#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/8/31 5:13 下午  

import aiohttp, asyncio, time

import aiohttp
import asyncio
from datetime import datetime


async def fetch(client, url):
    async with client.get(url) as resp:
        # assert resp.status == 200
        return await resp.text()


async def run(loop, r):
    url = "http://web.ifzq.gtimg.cn/appstock/app/minute/query?code={}"
    tasks = []
    async with aiohttp.ClientSession() as client:
        for i in range(r):
            task = asyncio.ensure_future(fetch(client, url.format('sh600103')))
            tasks.append(task)
            responses = await asyncio.gather(*tasks)
            # you now have all response bodies in this variable
            return responses


def print_responses(result):
    print(result)


loop = asyncio.get_event_loop()
future = asyncio.ensure_future(run(loop, 4))
loop.run_until_complete(future)
print(future.result())


async def fetch_async(url):
    # 协程嵌套，只需要处理最外层协程即可fetch_async
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            # 因为这里使用到了await关键字，实现异步，所有他上面的函数体需要声明为异步async
            # resp.status
            return await resp.text()
tasks = []
for i in range(4):
    tasks.append(fetch_async('http://www.baidu.com/'))


event_loop = asyncio.get_event_loop()
results = event_loop.run_until_complete(asyncio.gather(*tasks))
print(results[0])
event_loop.close()