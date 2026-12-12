from django import forms

from .content import clean_image, clean_post_html
from .models import BlogComment, BlogPost, GalleryImage, ProgressBoard, ProgressCard, ProgressColumn


class PostBodyWidget(forms.Textarea):
    template_name = 'personal_blog/widgets/post_body.html'

    class Media:
        js = ('assets/js/post-editor.js',)


class PostImageField(forms.ImageField):
    def to_python(self, data):
        if data in self.empty_values:
            return None
        upload = forms.FileField.to_python(self, data)
        return clean_image(upload)


class PostContentForm(forms.ModelForm):
    """Use the same editor and image handling in the blog and Django admin."""
    class Meta:
        model = BlogPost
        fields = '__all__'
        widgets = {'body': PostBodyWidget, 'excerpt': forms.Textarea(attrs={'rows': 3})}
        field_classes = {'featured_image': PostImageField}

    def clean_title(self) -> str:
        title = self.cleaned_data['title']
        if len(title) < 5:
            raise forms.ValidationError('Title must be at least 5 characters long.')
        return title

    def clean_body(self) -> str:
        body = clean_post_html(self.cleaned_data['body'])
        if not body.strip():
            raise forms.ValidationError('Write some content before saving.')
        return body


class BlogPostForm(PostContentForm):
    class Meta(PostContentForm.Meta):
        fields = ['title', 'excerpt', 'body', 'featured_image']


class PostImageUploadForm(forms.Form):
    image = PostImageField()


class ProgressBoardForm(forms.ModelForm):
    """Form for creating/editing progress boards"""

    class Meta:
        model = ProgressBoard
        fields = ['title', 'description', 'is_public']
        labels = {'is_public': 'Show this board on the site'}
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}


class ProgressColumnForm(forms.ModelForm):
    """Form for creating/editing progress columns"""

    class Meta:
        model = ProgressColumn
        fields = ['title', 'color']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'color': forms.TextInput(attrs={'type': 'color', 'class': 'form-control'}),
        }


class ProgressCardForm(forms.ModelForm):
    """Form for creating/editing progress cards"""

    class Meta:
        model = ProgressCard
        fields = ['title', 'description', 'due_date', 'completed']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }


class GalleryImageForm(forms.ModelForm):
    """Form for uploading gallery images"""

    class Meta:
        model = GalleryImage
        fields = ['image', 'caption', 'alt_text']
        field_classes = {'image': PostImageField}
        widgets = {
            'caption': forms.TextInput(attrs={'class': 'form-control'}),
            'alt_text': forms.TextInput(attrs={'class': 'form-control'}),
        }


class BlogCommentForm(forms.ModelForm):
    """Form for blog comments"""

    class Meta:
        model = BlogComment
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Share your thoughts...',
                'rows': 4
            })
        }

    def clean_body(self) -> str:
        return clean_post_html(self.cleaned_data['body'])
