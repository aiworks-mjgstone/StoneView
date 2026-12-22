from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from .handlers import Handlers


class FakeMappers:
    """Stands in for MongoDB: the incidents are kept in memory."""

    def __init__(self):
        self.incidents = []

    def find_homepage_background(self):
        return None

    def insert_incident(self, document):
        self.incidents.append(document)


class IncidentTests(SimpleTestCase):

    def setUp(self):
        self.mappers = FakeMappers()
        patcher = patch("website.services.Mappers", return_value=self.mappers)
        patcher.start()
        self.addCleanup(patcher.stop)

    def attempt(self, ip="203.0.113.7", path="/wp-login.php"):
        # As nginx passes a request on: no address on the connection, the visitor's in X-Real-IP
        return self.client.get(path, REMOTE_ADDR="", HTTP_X_REAL_IP=ip)

    def test_a_probe_is_recorded(self):
        response = self.attempt(path="/wp-login.php?x=1")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "This incident is reported.", status_code=404)
        (incident,) = self.mappers.incidents
        self.assertEqual(incident["ip"], "203.0.113.7")
        self.assertEqual(incident["method"], "GET")
        self.assertEqual(incident["api_attempted"], "/wp-login.php?x=1")
        self.assertIsNotNone(incident["attempted_at"])

    def test_hacker_script_addresses_are_recorded(self):
        probes = (
            "/.env", "/.git/config", "/wp-admin/", "/wp-content/plugins/x/readme.txt", "/xmlrpc.php",
            "/phpmyadmin/", "/admin/", "/administrator/index.php", "/api/v1/users", "/graphql",
            "/swagger.json", "/actuator/health", "/cgi-bin/luci", "/vendor/phpunit/phpunit/src/Util/PHP/eval-stdin.php",
            "/backup.zip", "/db.sql", "/config.yml", "/server-status", "/manage-gallery/", "/login",
            "/index.aspx", "/shell.jsp", "/a/..%2f..%2fetc/passwd", "/x?file=../../etc/passwd",
            "/search?q=<script>alert(1)</script>", "/item?id=1+union+select+1,2", "/x?a=${jndi:ldap://h/a}",
            "/kitchens/x.php",
        )
        for path in probes:
            with self.subTest(path=path):
                before = len(self.mappers.incidents)
                response = self.attempt(path=path)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(len(self.mappers.incidents), before + 1)
                self.assertContains(response, "This incident is reported.", status_code=404)

    def test_unusual_methods_on_an_unlisted_address_are_recorded(self):
        for method in ("put", "delete", "patch"):
            with self.subTest(method=method):
                before = len(self.mappers.incidents)
                response = getattr(self.client, method)("/old-page/", REMOTE_ADDR="", HTTP_X_REAL_IP="203.0.113.7")
                self.assertEqual(response.status_code, 404)
                self.assertEqual(len(self.mappers.incidents), before + 1)

    def test_an_ordinary_missing_page_is_not_recorded(self):
        misses = (
            "/our-team/", "/enquiry", "/kitchen/", "/services/restoration", "/brochure.pdf",
            "/images/old-photo.jpg", "/news/caring-for-marble?utm_source=newsletter", "/quote/", "/stone-selection-guide",
            "/designs/v-groove-edges", "/restaurant-fitouts/", "/apiary-stone/",
        )
        for path in misses:
            with self.subTest(path=path):
                response = self.attempt(path=path)
                self.assertEqual(response.status_code, 404)
                self.assertContains(response, "Page not", status_code=404)
                self.assertNotContains(response, "incident", status_code=404)
        self.assertEqual(self.mappers.incidents, [])

    def test_repeated_probes_are_recorded_but_never_refused(self):
        for _ in range(20):
            self.assertEqual(self.attempt().status_code, 404)
        self.assertEqual(len(self.mappers.incidents), 20)
        # The same address still gets the site's real pages
        for path in ("/", "/signin/", "/track-order/"):
            self.assertEqual(self.attempt(path=path).status_code, 200)

    def test_real_pages_and_routine_requests_are_not_recorded(self):
        self.assertEqual(self.attempt(path="/").status_code, 200)
        self.assertEqual(self.attempt(path="/robots.txt").status_code, 200)
        self.assertEqual(self.attempt(path="/browserconfig.xml").status_code, 404)
        # Typed without its slash: sent on to the real page
        self.assertEqual(self.attempt(path="/kitchens").status_code, 301)
        self.assertEqual(self.mappers.incidents, [])

    def test_the_previous_websites_pages_are_kept(self):
        for path in ("/products/", "/about-us/", "/faq-s/"):
            with self.subTest(path=path):
                response = self.attempt(path=path)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, f'<link rel="canonical" href="https://www.mjgstone.com.au{path}">')
        self.assertContains(self.attempt(path="/faq-s/"), '"@type": "FAQPage"')
        self.assertContains(self.attempt(path="/sitemap.xml"), "<loc>https://www.mjgstone.com.au/faq-s/</loc>")
        self.assertEqual(self.mappers.incidents, [])

    def test_the_previous_websites_other_addresses_lead_to_the_closest_page(self):
        moved = {
            "/contact/": "/#contact", "/contact": "/#contact", "/about-us/about-page/": "/about-us/",
            "/products/granite-benchtops/": "/products/", "/quartz-and-natural-stone-bench-tops/": "/products/",
            "/floors/": "/products/", "/stone/current-available-granite/": "/products/",
            "/faq-items/what-is-granite/": "/faq-s/", "/faq_category/quartz-bench-tops/": "/faq-s/",
            "/blog/caring-for-marble?utm_source=newsletter": "/faq-s/", "/a-brief-guide-to-stone-sealing/": "/faq-s/",
            "/gallery/kitchens/2019/": "/kitchens/", "/bathrooms/broom1-2/": "/bathrooms/",
            "/terms-and-conditions/": "/", "/shop/page/2/": "/",
        }
        for path, to in moved.items():
            with self.subTest(path=path):
                response = self.attempt(path=path)
                self.assertEqual(response.status_code, 301)
                self.assertEqual(response["Location"], to)
        self.assertEqual(self.mappers.incidents, [])

    def test_the_page_still_opens_when_the_record_cannot_be_saved(self):
        with patch.object(FakeMappers, "insert_incident", side_effect=RuntimeError("MongoDB is down")):
            with self.assertLogs("website.views", level="ERROR"):
                self.assertEqual(self.attempt().status_code, 404)


class ClientIpTests(SimpleTestCase):

    def ip(self, **meta):
        return Handlers.client_ip(RequestFactory().get("/", **meta))

    def test_behind_nginx_the_header_is_used(self):
        self.assertEqual(self.ip(REMOTE_ADDR="", HTTP_X_REAL_IP="203.0.113.7"), "203.0.113.7")

    def test_on_a_direct_connection_the_header_is_ignored(self):
        self.assertEqual(self.ip(REMOTE_ADDR="198.51.100.20", HTTP_X_REAL_IP="203.0.113.7"), "198.51.100.20")

    def test_an_unreadable_address_is_none(self):
        self.assertIsNone(self.ip(REMOTE_ADDR="", HTTP_X_REAL_IP="not an address"))
