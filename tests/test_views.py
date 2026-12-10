from django.core import mail
from django.test import TestCase, Client
from django.urls import reverse



class HomePageViewTestCase(TestCase):
    url = '/'
    template = 'index.html'

    def setUp(self):
        self.client = Client()

    def test_page_view(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, self.template)


class PythonPageViewTestCase(HomePageViewTestCase):
    url = '/python/'
    template = 'pythonpage.html'


class SdPageViewTestCase(HomePageViewTestCase):
    url = '/software-development/'
    template = 'softwaredevelopmentpage.html'


class CyberSecurityPageViewTestCase(HomePageViewTestCase):
    url = '/cyber-security/'
    template = 'cybersecuritypage.html'


class UiUxPageViewTestCase(HomePageViewTestCase):
    url = '/ui-ux/'
    template = 'ui_uxpage.html'


class MobilePcViewTestCase(HomePageViewTestCase):
    url = '/mobile-pc/'
    template = 'mobile-pcpage.html'


# --------------------------------------------TEST CASES FOR FORUM VIEWS-------------------------------------------#

class RemovedSectionsTestCase(TestCase):
    """Tech Blog, Short Stories, AI & Medical Imaging, About and public login were removed."""

    def test_removed_pages_return_404(self):
        for path in ["/tech-blog/", "/stories/", "/medical-imaging/", "/about/", "/user/login/", "/user/signup/"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_menu_has_no_login_or_removed_sections(self):
        html = self.client.get(reverse("blog:homepage")).content.decode()
        for text in ["Login", "Tech Blog", "Short Stories", "Medical Imaging", "About Us", "lumestri"]:
            with self.subTest(text=text):
                self.assertNotIn(text, html)
        self.assertIn("Personal Blog", html)
        self.assertIn("Artificial Intelligence", html)

    def test_owner_pages_send_anonymous_visitors_to_admin_login(self):
        response = self.client.get(reverse("personal_blog:create_post"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/admin/login/"))
