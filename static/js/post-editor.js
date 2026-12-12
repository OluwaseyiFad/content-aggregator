document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.post-editor').forEach(function (editor) {
        const field = editor.querySelector('textarea');
        const input = editor.querySelector('input[type="file"]');
        const button = editor.querySelector('.upload-image');
        const status = editor.querySelector('.upload-status');

        editor.querySelectorAll('[data-tag]').forEach(function (control) {
            control.addEventListener('click', function () {
                const tag = control.dataset.tag;
                const start = field.selectionStart;
                const end = field.selectionEnd;
                const selected = field.value.slice(start, end);
                field.setRangeText(`<${tag}>${selected}</${tag}>`, start, end, 'end');
                field.setSelectionRange(start + tag.length + 2, start + tag.length + 2 + selected.length);
                field.focus();
            });
        });

        button.addEventListener('click', async function () {
            if (!input.files.length) {
                status.textContent = 'Choose an image first.';
                input.focus();
                return;
            }

            const data = new FormData();
            data.append('image', input.files[0]);
            const csrf = editor.closest('form').querySelector('[name="csrfmiddlewaretoken"]').value;
            button.disabled = true;
            status.textContent = 'Uploading…';

            try {
                const response = await fetch(editor.dataset.uploadUrl, {
                    method: 'POST',
                    headers: {'X-CSRFToken': csrf},
                    body: data
                });
                if (response.redirected || !(response.headers.get('content-type') || '').includes('application/json')) {
                    throw new Error('Sign in again and retry the upload.');
                }
                const result = await response.json();
                if (!response.ok) {
                    throw new Error(result.error || 'The image could not be uploaded.');
                }

                const image = document.createElement('img');
                image.setAttribute('src', result.url);
                image.setAttribute('alt', '');
                field.setRangeText(image.outerHTML, field.selectionStart, field.selectionEnd, 'end');
                input.value = '';
                status.textContent = 'Image inserted. Add a description in the alt attribute.';
                field.focus();
            } catch (error) {
                status.textContent = error.message;
            } finally {
                button.disabled = false;
            }
        });
    });
});
