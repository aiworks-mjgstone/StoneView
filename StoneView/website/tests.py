from datetime import timedelta
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, override_settings
from django.utils import timezone

from .handlers import Handlers
from .services import Services


class FakeMappers:
    """Stands in for MongoDB: the incidents and culprits are kept in memory."""

    def __init__(self):
        self.incidents = []
        self.culprits = {}

    def find_homepage_background(self):
        return None

    def insert_incident(self, document):
        self.incidents.append(document)

    def index_incidents(self):
        pass

    def find_incidents(self, ip, since):
        return [i for i in self.incidents if i["ip"] == ip and i["attempted_at"] > since]

    def find_culprit(self, ip):
        return self.culprits.get(ip)

    def block_culprit(self, ip, document):
        if self.culprits.get(ip, {}).get("blocked"):
            return False
        self.culprits[ip] = {**self.culprits.get(ip, {}), **document, "blocked": True}
        return True

    def refuse_culprit(self, ip, refused_at):
        return bool(self.culprits.get(ip, {}).get("blocked"))

    def allow_culprit(self, ip, allowed_at):
        if not self.culprits.get(ip, {}).get("blocked"):
            return False
        self.culprits[ip].update(blocked=False, allowed_at=allowed_at)
        return True


@override_settings(CULPRIT_ATTEMPTS=3, CULPRIT_WINDOW_MINUTES=60)
class CulpritTests(SimpleTestCase):

    def setUp(self):
        self.mappers = FakeMappers()
        patcher = patch("website.services.Mappers", return_value=self.mappers)
        patcher.start()
        self.addCleanup(patcher.stop)

    def attempt(self, ip="203.0.113.7", path="/wp-login.php"):
        # As nginx passes a request on: no address on the connection, the visitor's in X-Real-IP
        return self.client.get(path, REMOTE_ADDR="", HTTP_X_REAL_IP=ip)

    def test_below_the_limit_is_not_blocked(self):
        for _ in range(2):
            self.assertEqual(self.attempt().status_code, 404)
        self.assertEqual(self.mappers.culprits, {})
        self.assertEqual(self.attempt(path="/").status_code, 200)

    def test_reaching_the_limit_blocks_every_address(self):
        for _ in range(3):
            self.assertEqual(self.attempt().status_code, 404)
        culprit = self.mappers.culprits["203.0.113.7"]
        self.assertTrue(culprit["blocked"])
        self.assertIn("3 requests", culprit["offense"])
        self.assertIsNotNone(culprit["blocked_at"])
        self.assertEqual(len(culprit["attempts"]), 3)
        for path in ("/", "/signin/", "/wp-login.php"):
            response = self.attempt(path=path)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.content, b"")
        # Refused requests are not recorded as further incidents
        self.assertEqual(len(self.mappers.incidents), 3)

    def test_other_visitors_are_not_affected(self):
        for _ in range(3):
            self.attempt()
        self.assertEqual(self.attempt(ip="198.51.100.20", path="/").status_code, 200)

    def test_old_attempts_are_not_counted(self):
        for _ in range(3):
            self.attempt()
        self.mappers.culprits.clear()
        for incident in self.mappers.incidents:
            incident["attempted_at"] -= timedelta(minutes=61)
        self.attempt()
        self.assertEqual(self.mappers.culprits, {})

    def test_allowed_again_starts_from_a_clean_count(self):
        for _ in range(3):
            self.attempt()
        self.assertTrue(Services().allow_culprit("203.0.113.7"))
        self.assertEqual(self.attempt(path="/").status_code, 200)
        # One more attempt is not enough to be blocked again...
        self.assertEqual(self.attempt().status_code, 404)
        self.assertFalse(self.mappers.culprits["203.0.113.7"]["blocked"])
        # ...but repeating the offence is
        self.attempt()
        self.attempt()
        self.assertEqual(self.attempt(path="/").status_code, 403)

    def test_this_machine_is_never_blocked(self):
        for _ in range(5):
            self.client.get("/wp-login.php", REMOTE_ADDR="127.0.0.1")
        self.assertEqual(self.mappers.culprits, {})

    def test_site_stays_open_when_the_check_fails(self):
        with patch.object(FakeMappers, "refuse_culprit", side_effect=RuntimeError("MongoDB is down")):
            with self.assertLogs("website.middleware", level="ERROR"):
                self.assertEqual(self.attempt(path="/signin/").status_code, 200)


class ClientIpTests(SimpleTestCase):

    def ip(self, **meta):
        return Handlers.client_ip(RequestFactory().get("/", **meta))

    def test_behind_nginx_the_header_is_used(self):
        self.assertEqual(self.ip(REMOTE_ADDR="", HTTP_X_REAL_IP="203.0.113.7"), "203.0.113.7")

    def test_on_a_direct_connection_the_header_is_ignored(self):
        self.assertEqual(self.ip(REMOTE_ADDR="198.51.100.20", HTTP_X_REAL_IP="203.0.113.7"), "198.51.100.20")

    def test_an_unreadable_address_is_none(self):
        self.assertIsNone(self.ip(REMOTE_ADDR="", HTTP_X_REAL_IP="not an address"))
