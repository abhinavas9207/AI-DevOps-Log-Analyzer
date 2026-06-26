from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User

class AuthSystemTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.register_url = reverse('register')
        self.login_url = reverse('login')
        self.dashboard_url = reverse('dashboard')

    def test_register_page_loads(self):
        """Test that the registration page loads successfully."""
        response = self.client.get(self.register_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'register.html')

    def test_login_page_loads(self):
        """Test that the login page loads successfully."""
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'login.html')

    def test_view_protection_redirects_anonymous(self):
        """Test that secure pages redirect anonymous users to the login page."""
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(self.login_url, response.url)

    def test_register_standard_user(self):
        """Test that registering as a standard user works and auto-logs in."""
        data = {
            'username': 'standarduser',
            'email': 'std@example.com',
            'role': 'user',
            'password': 'stdpassword123',
            'confirm_password': 'stdpassword123'
        }
        response = self.client.post(self.register_url, data)
        self.assertRedirects(response, self.dashboard_url)
        
        # Verify user creation & roles
        user = User.objects.get(username='standarduser')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        
        # Verify authenticated session
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_register_admin_user(self):
        """Test that registering as an admin user works, creates a superuser, and auto-logs in."""
        data = {
            'username': 'adminuser',
            'email': 'admin@example.com',
            'role': 'admin',
            'password': 'adminpassword123',
            'confirm_password': 'adminpassword123'
        }
        response = self.client.post(self.register_url, data)
        self.assertRedirects(response, self.dashboard_url)
        
        # Verify user creation & roles
        user = User.objects.get(username='adminuser')
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        
        # Verify authenticated session
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_register_password_mismatch(self):
        """Test registration validation when passwords do not match."""
        data = {
            'username': 'mismatchuser',
            'email': 'mismatch@example.com',
            'role': 'user',
            'password': 'password123',
            'confirm_password': 'different_password'
        }
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'register.html')
        self.assertContains(response, 'Passwords do not match.')
        
        # Verify user was not created
        self.assertFalse(User.objects.filter(username='mismatchuser').exists())

    def test_register_duplicate_username(self):
        """Test registration validation when username is already taken."""
        # Create an existing user
        User.objects.create_user(username='existinguser', email='exist@example.com', password='password123')
        
        data = {
            'username': 'existinguser',
            'email': 'exist2@example.com',
            'role': 'user',
            'password': 'password123',
            'confirm_password': 'password123'
        }
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'register.html')
        self.assertContains(response, 'Username is already taken.')

    def test_login_successful(self):
        """Test that logging in with correct credentials redirects to the dashboard."""
        user = User.objects.create_user(username='testlogin', email='testlogin@example.com', password='correct_password')
        data = {
            'username': 'testlogin',
            'password': 'correct_password'
        }
        response = self.client.post(self.login_url, data)
        self.assertRedirects(response, self.dashboard_url)

    def test_login_unsuccessful(self):
        """Test that logging in with incorrect credentials fails."""
        user = User.objects.create_user(username='testlogin', email='testlogin@example.com', password='correct_password')
        data = {
            'username': 'testlogin',
            'password': 'wrong_password'
        }
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'login.html')
        self.assertContains(response, 'Invalid username or password')

class MLEngineTests(TestCase):
    def test_parse_log_line_standard(self):
        """Test parsing of standard format log lines."""
        from analyzer_app.ml_engine import parse_log_line
        line = "2026-04-26 21:00:01 - INFO - Application started"
        parsed = parse_log_line(line)
        self.assertEqual(parsed['timestamp'], "2026-04-26 21:00:01")
        self.assertEqual(parsed['level'], "INFO")
        self.assertEqual(parsed['message'], "Application started")

    def test_parse_log_line_case_insensitive(self):
        """Test parsing of lowercase and mixed-case log levels."""
        from analyzer_app.ml_engine import parse_log_line
        line1 = "2026-04-26 21:00:01 - error - Database connection failed"
        parsed1 = parse_log_line(line1)
        self.assertEqual(parsed1['level'], "ERROR")
        
        line2 = "2026-04-26 21:00:01 [warning] High latency"
        parsed2 = parse_log_line(line2)
        self.assertEqual(parsed2['level'], "WARNING")

    def test_parse_log_line_no_level(self):
        """Test parsing of lines without a level."""
        from analyzer_app.ml_engine import parse_log_line
        line = "2026-04-26 21:00:01 Just some message text"
        parsed = parse_log_line(line)
        self.assertEqual(parsed['timestamp'], "2026-04-26 21:00:01")
        self.assertIsNone(parsed['level'])
        self.assertEqual(parsed['message'], "Just some message text")

    def test_analyze_logs_rule_based_precision(self):
        """Test that obvious errors and critical logs are flagged as anomalies."""
        from analyzer_app.ml_engine import analyze_logs
        import tempfile
        import os
        log_content = (
            "2026-04-26 21:00:01 - INFO - Started\n"
            "2026-04-26 21:00:02 - INFO - Loading\n"
            "2026-04-26 21:00:03 - ERROR - Connection refused\n"
            "2026-04-26 21:00:04 - INFO - Retrying\n"
            "2026-04-26 21:00:05 - CRITICAL - System crash\n"
        )
        
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.log', delete=False) as temp_log:
            temp_log.write(log_content)
            temp_log_path = temp_log.name
            
        try:
            results = analyze_logs(temp_log_path)
            self.assertEqual(len(results), 5)
            
            # Verify INFO logs are not anomalies
            self.assertFalse(results[0]['is_anomaly'])
            self.assertFalse(results[1]['is_anomaly'])
            self.assertFalse(results[3]['is_anomaly'])
            
            # Verify ERROR and CRITICAL logs are anomalies
            self.assertTrue(results[2]['is_anomaly'])
            self.assertTrue(results[4]['is_anomaly'])
            
            self.assertIsNotNone(results[2]['solution_tip'])
            self.assertIsNotNone(results[4]['solution_tip'])
        finally:
            os.remove(temp_log_path)

