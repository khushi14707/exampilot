import unittest
import os
import tempfile
import shutil
import re
from backend import create_app
from config.default import BaseConfig

class TestAuthConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    SECRET_KEY = 'test-secret-key-for-authz-suite'

class TestAuthorization(unittest.TestCase):
    """Test suite verifying access control, route protection, and cross-user data isolation."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        TestAuthConfig.DATABASE_PATH = os.path.join(self.temp_dir, 'test_authz.db')
        TestAuthConfig.UPLOAD_FOLDER = os.path.join(self.temp_dir, 'uploads')

        self.app = create_app(TestAuthConfig)
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

    def tearDown(self):
        self.app_context.pop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _extract_csrf_token(self, html_content: str) -> str:
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', html_content)
        return match.group(1) if match else ""

    def _register_and_login(self, client, email, password, full_name):
        res = client.get('/auth/register')
        token = self._extract_csrf_token(res.data.decode('utf-8'))
        client.post('/auth/register', data={
            "csrf_token": token,
            "email": email,
            "password": password,
            "full_name": full_name
        }, follow_redirects=True)

    def test_unauthenticated_routes_redirect_to_login(self):
        """Verify unauthenticated access to protected routes redirects to /auth/login."""
        protected_routes = [
            '/dashboard', '/subjects', '/materials', '/pyq',
            '/tutor', '/notes', '/videos', '/quiz',
            '/weak-topics', '/planner', '/analytics', '/settings',
            '/auth/profile', '/api/dashboard/metrics'
        ]

        for route in protected_routes:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 302, f"Route {route} did not redirect unauthenticated client.")
            self.assertIn('/auth/login', res.headers['Location'])

    def test_authenticated_user_can_access_sections(self):
        """Verify that an authenticated student can access all 12 platform views."""
        self._register_and_login(self.client, "student@test.com", "Password123!", "Active Student")

        for route in ['/dashboard', '/subjects', '/materials', '/pyq', '/tutor', '/notes', '/videos', '/quiz', '/weak-topics', '/planner', '/analytics', '/auth/profile']:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Authenticated access failed for {route}.")

    def test_multi_tenant_data_isolation(self):
        """Verify student A cannot see or access student B's academic subjects or metrics."""
        # 1. Create User A and add a subject
        user_a = self.app.auth_service.register({
            "email": "user_a@test.com",
            "password": "Password123!",
            "full_name": "Student A"
        })[1]

        with self.app.db_adapter._connection() as conn:
            conn.execute("INSERT INTO subjects (user_id, name, code) VALUES (?, ?, ?)", (user_a.id, "Advanced OS", "CS401"))
            conn.commit()

        # 2. Login as User B
        client_b = self.app.test_client()
        self._register_and_login(client_b, "user_b@test.com", "Password123!", "Student B")

        # 3. Check User B's dashboard metrics
        res = client_b.get('/api/dashboard/metrics')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()

        # User B must have 0 subjects despite User A having 1 subject
        self.assertEqual(data['total_subjects'], 0)
        self.assertEqual(len(data['recent_subjects']), 0)

if __name__ == '__main__':
    unittest.main()
