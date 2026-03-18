# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数
@log: 2026/3/18 添加频率限制功能
"""

import threading
import time
from urllib.parse import urlparse

import requests


class RateLimiter:
    """频率限制器，控制每个域名的请求次数"""
    def __init__(self):
        self.lock = threading.Lock()
        self.request_counts = {}  # 存储每个域名的请求次数和重置时间
        self.default_limit = 30  # 默认每分钟30次请求
        self.limits = {}  # 存储每个域名的自定义限制

    def set_limit(self, domain, limit):
        """设置特定域名的请求限制"""
        with self.lock:
            self.limits[domain] = limit

    def get_limit(self, domain):
        """获取特定域名的请求限制"""
        return self.limits.get(domain, self.default_limit)

    def wait_if_needed(self, domain):
        """如果需要，等待直到可以发送请求"""
        current_time = time.time()
        
        with self.lock:
            # 初始化或重置请求计数
            if domain not in self.request_counts or current_time - self.request_counts[domain]['reset_time'] >= 60:
                self.request_counts[domain] = {
                    'count': 0,
                    'reset_time': current_time
                }
            
            # 获取当前域名的限制
            limit = self.get_limit(domain)
            
            # 如果请求次数超过限制，等待到下一分钟
            if self.request_counts[domain]['count'] >= limit:
                wait_time = 60 - (current_time - self.request_counts[domain]['reset_time'])
                if wait_time > 0:
                    time.sleep(wait_time)
                # 重置请求计数
                self.request_counts[domain] = {
                    'count': 0,
                    'reset_time': time.time()
                }
            
            # 增加请求次数
            self.request_counts[domain]['count'] += 1


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None) -> None:
        super().__init__()
        self.sun_proxy = sun_proxy
        self.rate_limiter = RateLimiter()

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 1. 获取设置代理
        proxies = self.__get_proxies(proxies)
        
        # 2. 解析域名并检查频率限制
        domain = urlparse(url).netloc
        self.rate_limiter.wait_if_needed(domain)
        
        # 3. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res
    
    def set_rate_limit(self, domain, limit):
        """
        设置特定域名的请求频率限制（每分钟请求次数）
        :param domain: 域名
        :param limit: 请求限制次数
        """
        self.rate_limiter.set_limit(domain, limit)

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


sun_requests = SunRequests()
