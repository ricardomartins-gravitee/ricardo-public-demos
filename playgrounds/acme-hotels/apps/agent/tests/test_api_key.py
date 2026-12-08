"""The booking desk's key is added only on the hotels MCP proxy."""

import unittest

from api_key import with_api_key


class ApiKey(unittest.TestCase):
    def test_the_proxy_url_gains_the_key(self):
        url = with_api_key("http://apim-gateway:8082/acme-hotels/mcp", "acme-hotels-desk-mcp")
        self.assertEqual(url, "http://apim-gateway:8082/acme-hotels/mcp?api-key=acme-hotels-desk-mcp")

    def test_a_studio_url_is_left_alone(self):
        url = "http://apim-gateway:8082/acme-hotels-plus/desk"
        self.assertEqual(with_api_key(url, "acme-hotels-desk-mcp"), url)

    def test_a_key_already_on_the_url_is_not_repeated(self):
        url = "http://apim-gateway:8082/acme-hotels/mcp?api-key=kept"
        self.assertEqual(with_api_key(url, "other"), url)

    def test_no_key_leaves_the_url(self):
        url = "http://apim-gateway:8082/acme-hotels/mcp"
        self.assertEqual(with_api_key(url, ""), url)
