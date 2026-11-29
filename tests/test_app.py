import unittest
import os
import tempfile
import shutil
from backend import create_app
from config.default import BaseConfig

class TestAppConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    SECRET_KEY = 'test-secret-key-for-app-suite'

class TestApp(unittest.TestCase):
    """Test suite verifying app factory, security headers, and basic HTTP lifecycle."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        TestAppConfig.DATABASE_PATH = os.path.join(self.temp_dir, 'test_app.db')
        TestAppConfig.UPLOAD_FOLDER = os.path.join(self.temp_dir, 'uploads')

        self.app = create_app(TestAppConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_app_creation(self):
        """Verify that application factory initializes successfully."""
        self.assertIsNotNone(self.app)
        self.assertTrue(self.app.config['TESTING'])
        self.assertIsNotNone(self.app.db_adapter)
        self.assertIsNotNone(self.app.storage_adapter)
        self.assertIsNotNone(self.app.auth_service)

    def test_security_headers_present(self):
        """Verify that mandatory HTTP security headers are injected in all responses."""
        res = self.client.get('/auth/login')
        self.assertEqual(res.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(res.headers.get('X-Frame-Options'), 'SAMEORIGIN')
        self.assertEqual(res.headers.get('X-XSS-Protection'), '1; mode=block')
        self.assertEqual(res.headers.get('Referrer-Policy'), 'strict-origin-when-cross-origin')

    def test_custom_404_page(self):
        """Verify custom 404 error page renders properly."""
        res = self.client.get('/nonexistent-page-url-xyz')
        self.assertEqual(res.status_code, 404)
        self.assertIn(b"404 Not Found", res.data)

if __name__ == '__main__':
    unittest.main()
