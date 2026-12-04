"""Tests for the community reports rules, API and the app's files. Run: python manage.py test"""
import json
from datetime import timedelta

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from . import rules, views
from .models import CommunityReport

GUNTUR = {'lat': 16.3, 'lon': 80.46}


class RulesTests(SimpleTestCase):
    def test_accepts_a_valid_report_and_rounds_its_location(self):
        fields, problem = rules.validate_report({'type': 'rain', 'note': '  heavy   drops ', 'lat': 16.30123, 'lon': 80.45999})
        self.assertIsNone(problem)
        self.assertEqual(fields['note'], 'heavy drops')
        self.assertEqual(fields['lat'], 16.3)
        self.assertEqual(fields['lon'], 80.46)
        self.assertEqual(fields['kind'], 'rain')

    def test_rejects_unknown_types_and_bad_locations(self):
        self.assertIsNotNone(rules.validate_report({'type': 'aliens', **GUNTUR})[1])
        self.assertIsNotNone(rules.validate_report({'type': 'rain', 'lat': 'x', 'lon': 1})[1])
        self.assertIsNotNone(rules.validate_report({'type': 'rain', 'lat': 95, 'lon': 1})[1])
        self.assertIsNotNone(rules.validate_report({'type': 'rain', 'lat': True, 'lon': 1})[1])
        self.assertIsNotNone(rules.validate_report(None)[1])
        self.assertIsNotNone(rules.validate_report(['rain'])[1])

    def test_limits_text_length(self):
        fields, _ = rules.validate_report({'type': 'fog', 'note': 'x' * 500, 'name': 'y' * 100, 'place': 'z' * 100, **GUNTUR})
        self.assertEqual(len(fields['note']), 140)
        self.assertEqual(len(fields['name']), 24)
        self.assertEqual(len(fields['place']), 60)

    def test_distance_between_two_cities(self):
        # Guntur to Vijayawada is about 30 km in a straight line.
        self.assertTrue(20 < rules.distance_km(16.3, 80.46, 16.5, 80.6) < 35)

    def test_radius_defaults_and_cap(self):
        self.assertEqual(rules.parse_radius(None), 100)
        self.assertEqual(rules.parse_radius(''), 100)
        self.assertEqual(rules.parse_radius('50'), 50)
        self.assertEqual(rules.parse_radius('99999'), 3000)

    def test_limits_how_fast_one_address_can_post(self):
        limiter = rules.RateLimiter(limit=2, window_seconds=1)
        self.assertTrue(limiter.allow('x', 0))
        self.assertTrue(limiter.allow('x', 0.001))
        self.assertFalse(limiter.allow('x', 0.002))
        self.assertTrue(limiter.allow('y', 0.002))
        self.assertTrue(limiter.allow('x', 2))


class ReportsApiTests(TestCase):
    def setUp(self):
        views.post_limiter.reset()

    def post(self, path, body):
        data = body if isinstance(body, str) else json.dumps(body)
        return self.client.post(path, data, content_type='application/json')

    def test_stores_a_report_returns_it_nearby_and_confirms_it(self):
        created = self.post('/api/reports', {'type': 'rain', 'note': 'Started just now', 'name': 'Test', 'place': 'Guntur', **GUNTUR})
        self.assertEqual(created.status_code, 201)
        report = created.json()['report']
        self.assertEqual(report['type'], 'rain')
        self.assertEqual(report['confirms'], 0)

        near = self.client.get('/api/reports', {'lat': 16.3, 'lon': 80.46}).json()['reports']
        self.assertEqual(near[0]['id'], report['id'])
        self.assertEqual(near[0]['km'], 0)

        far = self.client.get('/api/reports', {'lat': 28.6, 'lon': 77.2}).json()['reports']
        self.assertEqual(far, [])

        self.assertEqual(CommunityReport.objects.get().note, 'Started just now')

        confirmed = self.post(f"/api/reports/{report['id']}/confirm", {})
        self.assertEqual(confirmed.json()['report']['confirms'], 1)
        self.assertEqual(CommunityReport.objects.get().confirms, 1)

    def test_lists_newest_first(self):
        old = CommunityReport.objects.create(kind='fog', **GUNTUR)
        CommunityReport.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=1))
        new = CommunityReport.objects.create(kind='rain', **GUNTUR)
        ids = [r['id'] for r in self.client.get('/api/reports', GUNTUR).json()['reports']]
        self.assertEqual(ids, [str(new.pk), str(old.pk)])

    def test_hides_and_removes_expired_reports(self):
        old = CommunityReport.objects.create(kind='fog', **GUNTUR)
        CommunityReport.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=7))
        self.assertEqual(self.client.get('/api/reports', GUNTUR).json()['reports'], [])
        self.assertEqual(self.post(f'/api/reports/{old.pk}/confirm', {}).status_code, 404)

        self.post('/api/reports', {'type': 'rain', **GUNTUR})
        self.assertFalse(CommunityReport.objects.filter(pk=old.pk).exists())

    def test_rejects_bad_requests(self):
        self.assertEqual(self.post('/api/reports', '{not json').status_code, 400)
        self.assertEqual(self.post('/api/reports', {'type': 'aliens', **GUNTUR}).status_code, 400)
        self.assertEqual(self.client.get('/api/reports').status_code, 400)
        self.assertEqual(self.post('/api/reports', {'type': 'rain', 'note': 'x' * 3000, **GUNTUR}).status_code, 413)
        self.assertEqual(self.post('/api/reports/00000000-0000-0000-0000-000000000000/confirm', {}).status_code, 404)
        self.assertEqual(self.post('/api/reports/nope/confirm', {}).status_code, 404)
        self.assertEqual(self.client.get('/api/unknown').status_code, 404)
        self.assertEqual(self.client.delete('/api/reports').status_code, 405)

    def test_limits_rapid_posting(self):
        statuses = [self.post('/api/reports', {'type': 'fog', **GUNTUR}).status_code for _ in range(8)]
        self.assertEqual(statuses[:6], [201] * 6)
        self.assertIn(429, statuses)

    def test_uses_the_forwarded_address_behind_a_proxy(self):
        with self.settings(MAUSAM_TRUST_PROXY=True):
            for _ in range(6):
                self.client.post('/api/reports', json.dumps({'type': 'fog', **GUNTUR}), content_type='application/json', HTTP_X_FORWARDED_FOR='1.1.1.1')
            other = self.client.post('/api/reports', json.dumps({'type': 'fog', **GUNTUR}), content_type='application/json', HTTP_X_FORWARDED_FOR='2.2.2.2')
            self.assertEqual(other.status_code, 201)


class AppFilesTests(TestCase):
    def test_serves_the_app_and_its_scripts(self):
        page = self.client.get('/')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'js/main.js', b''.join(page.streaming_content))

        script = self.client.get('/js/main.js')
        self.assertEqual(script.status_code, 200)
        self.assertIn('javascript', script['Content-Type'])

        self.assertEqual(self.client.get('/sw.js').status_code, 200)
        manifest = self.client.get('/manifest.webmanifest')
        self.assertEqual(manifest.status_code, 200)
        self.assertEqual(manifest['Content-Type'], 'application/manifest+json')

    def test_does_not_serve_files_outside_the_app(self):
        self.assertNotEqual(self.client.get('/..%2f..%2fmanage.py').status_code, 200)
        self.assertNotEqual(self.client.get('/manage.py').status_code, 200)
