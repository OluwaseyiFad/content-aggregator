from django.db import migrations, models

from personal_blog.content import clean_post_html


def clean_post_bodies(apps, schema_editor):
    post_model = apps.get_model('personal_blog', 'BlogPost')
    posts = post_model.objects.using(schema_editor.connection.alias)
    for post in posts.only('pk', 'body').iterator():
        body = clean_post_html(post.body)
        if body != post.body:
            posts.filter(pk=post.pk).update(body=body)


class Migration(migrations.Migration):
    dependencies = [('personal_blog', '0002_alter_blogpost_body_alter_blogpost_excerpt_and_more')]

    operations = [
        migrations.RunPython(clean_post_bodies, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='progressboard',
            name='is_public',
            field=models.BooleanField(default=False),
        ),
    ]
