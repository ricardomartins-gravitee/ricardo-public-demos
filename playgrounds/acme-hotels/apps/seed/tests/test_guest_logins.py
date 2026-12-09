"""The guest buttons are uploaded to the website application and nowhere else."""

import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import guest_logins

ROOT = guest_logins.ROOT
DOMAIN = ROOT + "/domains/hotels-domain"
APP = DOMAIN + "/applications/website"


class GuestLogins(unittest.TestCase):
    def setUp(self):
        self.page = guest_logins.login_page("HelloWorld@123")
        self.calls = []
        self.forms = {}
        self.apps = {
            "website": {"id": "website", "settings": {"oauth": {"clientId": "acme-hotels"}}},
            "desk": {"id": "desk", "settings": {"oauth": {"clientId": "acme-hotels-booking-desk"}}},
        }

    def call(self, method, path, body=None):
        self.calls.append((path.split("?", 1)[0], method, body))
        if path == ROOT + "/domains":
            return [{"id": "hotels-domain", "name": "acme-hotels"}, {"id": "other", "name": "other"}]
        if path == DOMAIN + "/applications?size=100":
            return {"data": [{"id": "desk"}, {"id": "website"}]}
        if path == DOMAIN + "/applications/desk":
            return self.apps["desk"]
        if path == DOMAIN + "/applications/website":
            return self.apps["website"]
        if path.startswith(APP + "/forms"):
            template = parse_qs(urlsplit("http://am" + path).query).get("template", ["LOGIN"])[0]
            if method == "GET":
                return self.forms.get(template, {"enabled": False, "template": "login"})
            if method == "POST":
                self.forms[body["template"]] = {"id": "form-1", **body}
                return self.forms[body["template"]]
            if method == "PUT":
                self.assertNotIn("template", body)
                self.forms["LOGIN"] = {"id": "form-1", **body}
                return self.forms["LOGIN"]
        raise AssertionError(path)

    def test_the_page_keeps_the_gravitee_form_and_fills_the_password(self):
        self.assertIn('th:action="${action}"', self.page)
        self.assertIn("${_csrf.token}", self.page)
        self.assertIn('th:attr="nonce=${script_inline_nonce}"', self.page)
        self.assertIn("john.doe@gravitee.io", self.page)
        self.assertIn("front.desk@gravitee.io", self.page)
        self.assertIn(json.dumps("HelloWorld@123"), self.page)
        self.assertNotIn("__DEMO_PASSWORD", self.page)
        self.assertIn("Sign in as", self.page)
        self.assertIn("The guest. Books, changes and cancels.", self.page)
        self.assertIn("The desk. Sees who is in tonight.", self.page)
        self.assertNotIn("mira.santos", self.page)
        self.assertNotIn("owen.blake", self.page)
        self.assertNotIn("nina.cho", self.page)

    def test_only_the_website_application_is_written(self):
        self.assertEqual(guest_logins.install(self.call, self.page), "updated")
        writes = [(path, method) for path, method, _ in self.calls if method in ("POST", "PUT", "PATCH")]
        self.assertEqual(writes, [(APP + "/forms", "POST")])
        self.assertEqual(self.forms["LOGIN"]["content"], self.page)
        self.assertTrue(self.forms["LOGIN"]["enabled"])

    def test_a_second_run_leaves_the_page_alone(self):
        self.forms["LOGIN"] = {"id": "form-1", "enabled": True, "content": self.page}
        self.assertEqual(guest_logins.install(self.call, self.page), "unchanged")
        self.assertFalse(any(method in ("POST", "PUT", "PATCH") for _, method, _ in self.calls))

    def test_an_existing_page_is_updated_without_the_template_field(self):
        self.forms["LOGIN"] = {"id": "form-1", "enabled": True, "content": "old"}
        self.assertEqual(guest_logins.install(self.call, self.page), "updated")
        puts = [body for _, method, body in self.calls if method == "PUT"]
        self.assertEqual(len(puts), 1)
        self.assertNotIn("template", puts[0])
        self.assertEqual(puts[0]["content"], self.page)

    def test_the_template_file_is_the_one_next_to_the_script(self):
        path = Path(guest_logins.__file__).with_name("login.html")
        self.assertTrue(path.is_file())
        self.assertIn("__DEMO_PASSWORD_JSON__", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
