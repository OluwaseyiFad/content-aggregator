from django.test import TestCase

from blog.models import *


class GeneralContentTestCase(TestCase):
    model = GeneralContent

    def setUp(self):
        self.model.objects.create(
            title="Test Title",
            description="Test Description",
            pub_date="2022-06-01T12:00:00Z",
            link="http://www.testlink.com",
            content_name="Test Content Name",
            guid="12345"
        )

    def test_content_str(self):
        content = self.model.objects.get(title="Test Title")
        self.assertEqual(str(content), "Test Content Name: Test Title")


class SdContentTestCase(GeneralContentTestCase):
    model = SoftwareDevelopmentContent


class PythonContentTestCase(GeneralContentTestCase):
    model = PythonContent


class CyberSecurityContentTestCase(GeneralContentTestCase):
    model = CyberSecurityContent


class UiUxContentTestCase(GeneralContentTestCase):
    model = UiUxContent


class MobilePcContentTestCase(GeneralContentTestCase):
    model = MobilePcContent


# ----------------------------------TEST CASES FOR FORUM APP MODELS-------------------------------------------------#
