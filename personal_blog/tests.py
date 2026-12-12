from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django_otp.plugins.otp_static.lib import add_static_token
from PIL import Image

from .forms import BlogPostForm, PostContentForm
from .models import BlogPost, ProgressBoard


@override_settings(ADMIN_REQUIRE_OTP=False)
class OwnerViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(
            username='owner', password='local-testing-password', is_staff=True,
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_create_board_loads_and_saves_private_board_with_default_columns(self):
        url = reverse('personal_blog:create_board')
        self.assertContains(self.client.get(url), 'Create Board')
        response = self.client.post(url, {'title': 'Milestones'})
        board = ProgressBoard.objects.get()
        self.assertRedirects(response, board.get_absolute_url())
        self.assertFalse(board.is_public)
        self.assertEqual(list(board.columns.values_list('title', flat=True)), ['To Do', 'In Progress', 'Done'])
        self.assertContains(self.client.get(reverse('personal_blog:my_boards')), 'Milestones')
        self.assertEqual(Client().get(board.get_absolute_url()).status_code, 404)

    def test_card_forms_add_move_and_complete(self):
        self.client.post(reverse('personal_blog:create_board'), {'title': 'Milestones'})
        board = ProgressBoard.objects.get()
        todo, in_progress, _ = board.columns.all()
        response = self.client.post(
            reverse('personal_blog:add_card', args=[todo.pk]),
            {'title': 'Write launch post'},
            headers={'Accept': 'text/html'},
        )
        self.assertRedirects(response, board.get_absolute_url())
        card = todo.cards.get()

        response = self.client.post(reverse('personal_blog:move_card', args=[card.pk]), {'column_id': in_progress.pk})
        self.assertEqual(response.status_code, 200)
        self.client.post(reverse('personal_blog:toggle_card', args=[card.pk]))
        card.refresh_from_db()
        self.assertEqual(card.column, in_progress)
        self.assertTrue(card.completed)

    def test_staff_editor_works_from_blog_and_django_admin(self):
        self.owner.is_superuser = True
        self.owner.save(update_fields=['is_superuser'])
        for url in (reverse('personal_blog:create_post'), reverse('admin:personal_blog_blogpost_add')):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'data-upload-url="/blog/images/upload/"')
                self.assertContains(response, 'post-editor.js')

    def test_editor_paths_use_the_same_sanitizer(self):
        body = '<h2>Update</h2><form>Draft note</form><pre><code>print(1)</code></pre>'
        form_data = {'title': 'Week one', 'body': body, 'author': self.owner.pk}
        for form_class in (BlogPostForm, PostContentForm):
            with self.subTest(form=form_class):
                form = form_class(data=form_data)
                self.assertTrue(form.is_valid(), form.errors)
                self.assertHTMLEqual(
                    form.cleaned_data['body'],
                    '<h2>Update</h2>Draft note<pre><code>print(1)</code></pre>',
                )

    def test_published_post_keeps_formatting_and_escapes_excerpt_as_text(self):
        post = BlogPost.objects.create(
            title='Week one', author=self.owner, is_published=True,
            excerpt='&lt;strong&gt;Draft note&lt;/strong&gt;',
            body='<h2>Update</h2><form>Draft note</form>',
        )
        detail = self.client.get(post.get_absolute_url())
        self.assertContains(detail, '<h2>Update</h2>')
        self.assertNotIn('<form>Draft note', post.body)
        self.assertContains(self.client.get(reverse('personal_blog:index')), '&lt;strong&gt;Draft note')

    def test_image_upload_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(reverse('personal_blog:upload_image')).status_code, 403)

    def test_image_upload_rejects_nonimages(self):
        upload = SimpleUploadedFile('notes.txt', b'Sample notes')
        response = self.client.post(reverse('personal_blog:upload_image'), {'image': upload})
        self.assertEqual(response.status_code, 400)

    def test_image_upload_saves_a_reencoded_image(self):
        buffer = BytesIO()
        Image.new('RGB', (32, 32), 'white').save(buffer, 'PNG')
        upload = SimpleUploadedFile('sample.png', buffer.getvalue(), 'image/png')
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            response = self.client.post(reverse('personal_blog:upload_image'), {'image': upload})
            self.assertEqual(response.status_code, 201)
            self.assertTrue(response.json()['url'].endswith('.webp'))
            self.assertEqual(len(list(Path(media).rglob('*.webp'))), 1)
            media_response = self.client.get(response.json()['url'])
            self.assertEqual(media_response['Content-Type'], 'image/webp')
            with Image.open(BytesIO(b''.join(media_response.streaming_content))) as served:
                self.assertEqual(served.format, 'WEBP')

    @override_settings(ADMIN_REQUIRE_OTP=True)
    def test_owner_login_requires_verification_and_accepts_a_recovery_code(self):
        login = reverse('admin:login')
        dashboard = reverse('blog:admin-dashboard')
        self.assertEqual(self.client.get(dashboard).status_code, 302)
        self.client.logout()
        self.assertContains(self.client.get(login), 'Recovery code')
        credentials = {'username': self.owner.username, 'password': 'local-testing-password', 'next': dashboard}
        self.assertEqual(self.client.post(login, credentials).status_code, 200)
        token = add_static_token(self.owner.username)
        self.assertRedirects(self.client.post(login, {**credentials, 'otp_device': 'recovery', 'otp_token': token.token}), dashboard)

    @override_settings(MEDIA_ORIGIN='https://media.example.net',
                       MEDIA_URL='https://media.example.net/media/',
                       ALLOWED_HOSTS=['testserver', 'media.example.net'])
    def test_media_host_only_serves_media(self):
        self.assertEqual(self.client.get('/', HTTP_HOST='media.example.net').status_code, 404)
        response = self.client.get('/media/photos/example.png')
        self.assertRedirects(
            response, 'https://media.example.net/media/photos/example.png', fetch_redirect_response=False,
        )

    @override_settings(AXES_FAILURE_LIMIT=2)
    def test_admin_login_throttles_failed_password_attempts(self):
        login = reverse('admin:login')
        payload = {'username': self.owner.username, 'password': 'incorrect-password'}
        self.client.logout()
        self.client.post(login, payload)
        response = self.client.post(login, payload)
        self.assertEqual(response.status_code, 429)


class BlogIndexTests(TestCase):
    def test_featured_post_appears_once_alongside_recent_posts(self):
        author = get_user_model().objects.create_user(username='author')
        featured = BlogPost.objects.create(
            author=author, title='Featured post', is_published=True, is_featured=True,
        )
        recent = BlogPost.objects.create(author=author, title='Recent post', is_published=True)

        response = self.client.get(reverse('personal_blog:index'))

        for post in (featured, recent):
            self.assertContains(response, f'href="{post.get_absolute_url()}"', count=1)

    def test_summary_keeps_spaces_between_html_blocks(self):
        post = BlogPost(body='<p>A paragraph.</p><h2>A heading</h2><p>One <em>more</em> line.<br>Thanks.</p>')
        self.assertEqual(post.summary, 'A paragraph. A heading One more line. Thanks.')
