# -*- coding: utf-8 -*-
"""
@File    : rdap_util.py
@Date    : 2027-01-01

部分注册局（.info、.run、.ltd、.app 等）已经停用 whois 服务，只提供 RDAP 查询

https://data.iana.org/rdap/dns.json
"""
from __future__ import print_function, unicode_literals, absolute_import, division

import time

import requests

# 各后缀对应的 RDAP 服务器，由 IANA 维护
RDAP_SERVERS_URL = 'https://data.iana.org/rdap/dns.json'

# 服务器列表缓存时间，单位：秒
RDAP_SERVERS_TTL = 24 * 60 * 60

RDAP_SERVERS = None
RDAP_SERVERS_TIME = 0


def load_rdap_servers():
    """
    加载 RDAP 服务器列表
    :return: dict {
        root: server
        ...
    }
    """
    res = requests.get(RDAP_SERVERS_URL, timeout=10)
    res.raise_for_status()

    return {
        root.lower(): urls[0]
        for roots, urls in res.json()['services']
        for root in roots
    }


def get_rdap_server(domain):
    """
    获取域名的 RDAP 服务器
    :param domain: str
    :return: [str, None]
    """
    global RDAP_SERVERS, RDAP_SERVERS_TIME

    if RDAP_SERVERS is None or time.time() - RDAP_SERVERS_TIME > RDAP_SERVERS_TTL:
        RDAP_SERVERS = load_rdap_servers()
        RDAP_SERVERS_TIME = time.time()

    return RDAP_SERVERS.get(domain.split('.')[-1].lower())


def parse_registrar(data):
    """
    解析注册商的名称和网址
    :param data: dict
    :return: tuple
    """
    for entity in data.get('entities') or []:
        if 'registrar' not in (entity.get('roles') or []):
            continue

        # vcardArray: ["vcard", [["fn", {}, "text", "注册商名称"], ...]]
        vcard = {item[0]: item[3] for item in (entity.get('vcardArray') or ['vcard', []])[1]}

        name = vcard.get('fn') or ''
        url = vcard.get('url') or ''

        for link in entity.get('links') or []:
            # 有的注册局返回的是注册商的 RDAP 接口地址，不是官网
            if link.get('rel') == 'about' and link.get('type') != 'application/rdap+json':
                url = link.get('href') or url

        return name, url

    return '', ''


def get_domain_rdap(domain):
    """
    通过 RDAP 查询域名信息
    :param domain: str
    :return: [dict, None]
    """
    server = get_rdap_server(domain)
    if not server:
        return None

    res = requests.get(
        server.rstrip('/') + '/domain/' + domain,
        headers={'Accept': 'application/rdap+json'},
        timeout=10)

    # 域名不存在
    if res.status_code == 404:
        return None

    res.raise_for_status()
    data = res.json()

    events = {
        event.get('eventAction'): event.get('eventDate')
        for event in data.get('events') or []
    }
    registrar, registrar_url = parse_registrar(data)

    return {
        'start_time': events.get('registration'),
        'expire_time': events.get('expiration'),
        'registrar': registrar,
        'registrar_url': registrar_url,
    }
