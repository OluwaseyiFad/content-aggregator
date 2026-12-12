from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.views import redirect_to_login
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Max, Q
from django.views.generic import View, DetailView, ListView
from django.views.generic.edit import FormMixin, DeleteView
from django.urls import reverse_lazy
from django.utils import timezone
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.views.decorators.csrf import csrf_protect

from content_aggregator.owner import OwnerRequiredMixin, can_manage_site
from .models import BlogPost, ProgressBoard, ProgressColumn, ProgressCard
from .forms import BlogPostForm, ProgressBoardForm, ProgressCardForm, BlogCommentForm, PostImageUploadForm


class BlogIndexView(ListView):
    """List all published blog posts"""
    model = BlogPost
    template_name = 'personal_blog/index.html'
    context_object_name = 'posts'
    paginate_by = 10

    @cached_property
    def published_posts(self):
        return BlogPost.objects.filter(is_published=True).select_related('author').order_by(
            '-published_at', '-created_at', '-pk',
        )

    @cached_property
    def featured_posts(self) -> list[BlogPost]:
        return list(self.published_posts.filter(is_featured=True)[:3])

    def get_queryset(self):
        return self.published_posts.exclude(pk__in=[post.pk for post in self.featured_posts])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['featured_posts'] = self.featured_posts if context['page_obj'].number == 1 else []
        return context


@method_decorator(csrf_protect, name='dispatch')
class PostDetailView(DetailView, FormMixin):
    """Single blog post view with comments"""
    model = BlogPost
    template_name = 'personal_blog/post_detail.html'
    context_object_name = 'post'
    form_class = BlogCommentForm
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        posts = BlogPost.objects.select_related('author')
        user = self.request.user
        if can_manage_site(user):
            if user.is_superuser:
                return posts
            return posts.filter(Q(is_published=True) | Q(author=user))
        return posts.filter(is_published=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comments'] = self.object.comments.filter(is_approved=True)
        context['form'] = self.get_form()
        context['galleries'] = self.object.galleries.prefetch_related('images')
        context['code_snippets'] = self.object.code_snippets.all()
        context['can_edit_post'] = can_manage_site(self.request.user) and (
            self.object.author_id == self.request.user.pk or self.request.user.is_superuser
        )
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(self.request.get_full_path())
        self.object = self.get_object()
        form = self.get_form()
        if form.is_valid():
            return self.form_valid(form)
        return self.form_invalid(form)

    def form_valid(self, form):
        comment = form.save(commit=False)
        comment.post = self.object
        comment.author = self.request.user
        comment.save()
        return redirect(self.object.get_absolute_url())


@method_decorator(csrf_protect, name='dispatch')
class CreatePostView(OwnerRequiredMixin, View):
    """Create a new blog post"""

    def get(self, request):
        form = BlogPostForm()
        return render(request, 'personal_blog/post_form.html', {
            'form': form,
            'title': 'Write New Post'
        })

    def post(self, request):
        form = BlogPostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('personal_blog:my_posts')
        return render(request, 'personal_blog/post_form.html', {
            'form': form,
            'title': 'Write New Post'
        })


@method_decorator(csrf_protect, name='dispatch')
class UpdatePostView(OwnerRequiredMixin, View):
    """Edit an existing post"""

    def get(self, request, slug):
        post = get_object_or_404(BlogPost, slug=slug)
        if post.author != request.user and not request.user.is_superuser:
            return redirect('personal_blog:post_detail', slug=slug)
        form = BlogPostForm(instance=post)
        return render(request, 'personal_blog/post_form.html', {
            'form': form,
            'post': post,
            'title': 'Edit Post'
        })

    def post(self, request, slug):
        post = get_object_or_404(BlogPost, slug=slug)
        if post.author != request.user and not request.user.is_superuser:
            return redirect('personal_blog:post_detail', slug=slug)
        form = BlogPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('personal_blog:post_detail', slug=post.slug)
        return render(request, 'personal_blog/post_form.html', {
            'form': form,
            'post': post,
            'title': 'Edit Post'
        })


class DeletePostView(OwnerRequiredMixin, DeleteView):
    """Delete a post"""
    model = BlogPost
    success_url = reverse_lazy('personal_blog:my_posts')
    template_name = 'personal_blog/post_confirm_delete.html'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        if self.request.user.is_superuser:
            return BlogPost.objects.all()
        return BlogPost.objects.filter(author=self.request.user)


class PublishPostView(OwnerRequiredMixin, View):
    """Publish a draft post"""

    def post(self, request, slug):
        post = get_object_or_404(BlogPost, slug=slug)
        if post.author != request.user and not request.user.is_superuser:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        if not post.is_published:
            post.is_published = True
            post.published_at = timezone.now()
            post.save(update_fields=['is_published', 'published_at', 'updated_at'])
        return redirect('personal_blog:post_detail', slug=post.slug)


class MyPostsView(OwnerRequiredMixin, ListView):
    """List user's own posts"""
    model = BlogPost
    template_name = 'personal_blog/my_posts.html'
    context_object_name = 'posts'
    paginate_by = 10

    def get_queryset(self):
        return BlogPost.objects.filter(author=self.request.user).order_by('-created_at')


# Progress Board Views
class ProgressBoardListView(ListView):
    """List all public progress boards"""
    model = ProgressBoard
    template_name = 'personal_blog/progress_boards.html'
    context_object_name = 'boards'
    paginate_by = 10

    def get_queryset(self):
        return ProgressBoard.objects.filter(is_public=True).order_by('-updated_at')


class ProgressBoardDetailView(DetailView):
    """View a single progress board (Kanban view)"""
    model = ProgressBoard
    template_name = 'personal_blog/progress_board_detail.html'
    context_object_name = 'board'

    def get_queryset(self):
        user = self.request.user
        if can_manage_site(user):
            if user.is_superuser:
                return ProgressBoard.objects.all()
            return ProgressBoard.objects.filter(Q(is_public=True) | Q(author=user))
        return ProgressBoard.objects.filter(is_public=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['columns'] = self.object.columns.prefetch_related('cards').all()
        context['can_edit'] = (
            can_manage_site(self.request.user) and
            (self.object.author_id == self.request.user.pk or self.request.user.is_superuser)
        )
        return context


@method_decorator(csrf_protect, name='dispatch')
class CreateBoardView(OwnerRequiredMixin, View):
    """Create a new progress board"""

    def get(self, request):
        form = ProgressBoardForm()
        return render(request, 'personal_blog/board_form.html', {
            'form': form,
            'title': 'Create Progress Board'
        })

    def post(self, request):
        form = ProgressBoardForm(request.POST)
        if form.is_valid():
            board = form.save(commit=False)
            board.author = request.user
            with transaction.atomic():
                board.save()
                ProgressColumn.objects.bulk_create([
                    ProgressColumn(board=board, title='To Do', order=0, color='#e74c3c'),
                    ProgressColumn(board=board, title='In Progress', order=1, color='#f39c12'),
                    ProgressColumn(board=board, title='Done', order=2, color='#27ae60'),
                ])
            return redirect('personal_blog:board_detail', pk=board.pk)
        return render(request, 'personal_blog/board_form.html', {
            'form': form,
            'title': 'Create Progress Board'
        })


class MyBoardsView(OwnerRequiredMixin, ListView):
    """List user's own boards"""
    model = ProgressBoard
    template_name = 'personal_blog/my_boards.html'
    context_object_name = 'boards'
    paginate_by = 10

    def get_queryset(self):
        return ProgressBoard.objects.filter(author=self.request.user).order_by('-updated_at')


def card_saved(request, board: ProgressBoard, data: dict, status: int = 200):
    if 'text/html' in request.headers.get('Accept', ''):
        return redirect(board.get_absolute_url())
    return JsonResponse(data, status=status)


# AJAX endpoints for Kanban board
@method_decorator(csrf_protect, name='dispatch')
class AddCardView(OwnerRequiredMixin, View):
    """Add a card to a column (AJAX)"""

    def post(self, request, column_id):
        column = get_object_or_404(ProgressColumn, pk=column_id)
        if column.board.author != request.user and not request.user.is_superuser:
            return JsonResponse({'error': 'Unauthorized'}, status=403)

        form = ProgressCardForm(request.POST)
        if not form.is_valid():
            return JsonResponse({'error': next(iter(form.errors.values()))[0]}, status=400)

        maximum = column.cards.aggregate(Max('order'))['order__max']
        card = form.save(commit=False)
        card.column = column
        card.order = 0 if maximum is None else maximum + 1
        card.save()
        return card_saved(request, column.board, {
            'id': card.pk,
            'title': card.title,
            'completed': card.completed
        })


@method_decorator(csrf_protect, name='dispatch')
class MoveCardView(OwnerRequiredMixin, View):
    """Move a card to a different column (AJAX)"""

    def post(self, request, card_id):
        card = get_object_or_404(ProgressCard, pk=card_id)
        if card.column.board.author != request.user and not request.user.is_superuser:
            return JsonResponse({'error': 'Unauthorized'}, status=403)

        new_column_id = request.POST.get('column_id')
        new_order = request.POST.get('order')
        try:
            if new_column_id:
                card.column = get_object_or_404(ProgressColumn, pk=int(new_column_id), board=card.column.board)
            if new_order is None:
                maximum = card.column.cards.aggregate(Max('order'))['order__max']
                card.order = 0 if maximum is None else maximum + 1
            else:
                card.order = int(new_order)
            if not 0 <= card.order <= 2_147_483_647:
                raise ValueError
        except ValueError:
            return JsonResponse({'error': 'Choose a valid column and position.'}, status=400)
        card.save(update_fields=['column', 'order'])

        return card_saved(request, card.column.board, {'status': 'success'})


@method_decorator(csrf_protect, name='dispatch')
class ToggleCardView(OwnerRequiredMixin, View):
    """Toggle card completion status (AJAX)"""

    def post(self, request, card_id):
        card = get_object_or_404(ProgressCard, pk=card_id)
        if card.column.board.author != request.user and not request.user.is_superuser:
            return JsonResponse({'error': 'Unauthorized'}, status=403)

        card.completed = not card.completed
        card.save()
        return card_saved(request, card.column.board, {'completed': card.completed})


@method_decorator(csrf_protect, name='dispatch')
class UploadPostImageView(OwnerRequiredMixin, View):
    def post(self, request):
        form = PostImageUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return JsonResponse({'error': form.errors['image'][0]}, status=400)

        image = form.cleaned_data['image']
        path = default_storage.save(f'personal_blog/inline/{image.name}', image)
        return JsonResponse({'url': default_storage.url(path)}, status=201)
