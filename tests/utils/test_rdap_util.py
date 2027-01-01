# -*- coding: utf-8 -*-
"""
@File    : test_rdap_util.py
@Date    : 2027-01-01
"""
from __future__ import print_function, unicode_literals, absolute_import, division

import socket
import unittest
from datetime import datetime
from unittest import mock

from domain_admin.utils import whois_util
from domain_admin.utils.whois_util import rdap_util

RDAP_SERVERS = {
    'services': [
        [['info', 'run'], ['https://rdap.example.com/rdap/']],
        [['re'], ['https://rdap.example.org/']],
    ]
}

RDAP_DOMAIN = {
    'ldhName': 'example.run',
    'events': [
        {'eventAction': 'expiration', 'eventDate': '2027-03-05T18:41:19.643Z'},
        {'eventAction': 'registration', 'eventDate': '2015-03-05T18:41:19.643Z'},
        {'eventAction': 'last changed', 'eventDate': '2026-08-12T02:16:47.759Z'},
    ],
    'entities': [
        {'roles': ['abuse'], 'vcardArray': ['vcard', [['fn', {}, 'text', 'Abuse']]]},
        {
            'roles': ['registrar'],
            'vcardArray': ['vcard', [
                ['version', {}, 'text', '4.0'],
                ['fn', {}, 'text', 'Example Registrar'],
                ['url', {}, 'uri', 'https://registrar.example.com'],
            ]],
            'links': [
                {'rel': 'about', 'href': 'https://rdap.example.net/', 'type': 'application/rdap+json'},
            ],
        },
    ],
}

WHOIS_COM = """
   Domain Name: EXAMPLE.COM
   Registrar: Example Registrar
   Creation Date: 1995-08-14T04:00:00Z
   Registry Expiry Date: 2027-08-13T04:00:00Z
"""

WHOIS_RE = """
domain:                        example.re
registrar:                     Example Registrar
Expiry Date:                   2029-12-31T23:00:00Z
created:                       1994-12-31T23:00:00Z
"""


def mock_response(data, status_code=200):
    response = mock.Mock(status_code=status_code)
    response.json.return_value = data
    return response


class RdapUtilTest(unittest.TestCase):

    def setUp(self):
        rdap_util.RDAP_SERVERS = None

        self.domain_response = mock_response(RDAP_DOMAIN)

        patcher = mock.patch.object(rdap_util.requests, 'get', side_effect=self.mock_get)
        self.requests_get = patcher.start()
        self.addCleanup(patcher.stop)

        patcher = mock.patch('domain_admin.utils.whois_util.whois_util.get_whois_raw')
        self.get_whois_raw = patcher.start()
        self.addCleanup(patcher.stop)

    def mock_get(self, url, **kwargs):
        if url == rdap_util.RDAP_SERVERS_URL:
            return mock_response(RDAP_SERVERS)
        return self.domain_response

    def test_whois_not_supported(self):
        self.get_whois_raw.return_value = 'TLD is not supported.\n'

        res = whois_util.get_domain_info('www.example.run')

        self.assertEqual('https://rdap.example.com/rdap/domain/example.run', self.requests_get.call_args[0][0])
        self.assertEqual(datetime(2027, 3, 5, 18, 41, 19), res['expire_time'])
        self.assertEqual(datetime(2015, 3, 5, 18, 41, 19), res['start_time'])
        self.assertEqual('Example Registrar', res['registrar'])
        self.assertEqual('https://registrar.example.com', res['registrar_url'])

    def test_whois_server_not_found(self):
        self.get_whois_raw.side_effect = socket.gaierror(-2, 'Name or service not known')

        res = whois_util.get_domain_info('example.info')

        self.assertEqual(datetime(2027, 3, 5, 18, 41, 19), res['expire_time'])

    def test_whois_without_expire_time(self):
        self.get_whois_raw.return_value = WHOIS_RE

        res = whois_util.get_domain_info('example.re')

        self.assertEqual('https://rdap.example.org/domain/example.re', self.requests_get.call_args[0][0])
        self.assertEqual(datetime(2027, 3, 5, 18, 41, 19), res['expire_time'])

    def test_whois_has_expire_time(self):
        self.get_whois_raw.return_value = WHOIS_COM

        res = whois_util.get_domain_info('example.com')

        self.assertEqual(datetime(2027, 8, 13, 4, 0), res['expire_time'])
        self.requests_get.assert_not_called()

    def test_domain_not_found(self):
        self.get_whois_raw.return_value = 'TLD is not supported.\n'
        self.domain_response = mock_response({'errorCode': 404}, status_code=404)

        self.assertIsNone(whois_util.get_domain_info('example.run'))

    def test_no_rdap_server(self):
        self.get_whois_raw.side_effect = socket.timeout('timed out')

        with self.assertRaises(socket.timeout):
            whois_util.get_domain_info('example.lv')


if __name__ == '__main__':
    unittest.main()
