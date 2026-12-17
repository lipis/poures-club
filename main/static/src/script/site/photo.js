// Photo upload: picking a file sends it right away, with a progress bar over
// the photo (#37). Without JavaScript the form still posts normally.
window.initImageUpload = () => {
  document.querySelectorAll('[data-photo-upload]').forEach((form) => {
    const input = form.querySelector('input[type=file]');
    const box = document.querySelector(form.dataset.photoUpload);
    if (!input || !box || !window.FormData || !window.XMLHttpRequest) return;

    input.addEventListener('change', () => {
      if (!input.files.length) return;
      let bar = box.querySelector('.photo-progress');
      if (!bar) {
        bar = document.createElement('div');
        bar.className = 'photo-progress';
        bar.innerHTML = '<span></span><b></b>';
        box.appendChild(bar);
      }
      const fill = bar.querySelector('span');
      const label = bar.querySelector('b');
      box.classList.add('is-uploading');
      fill.style.width = '0%';
      label.textContent = '0%';

      const xhr = new XMLHttpRequest();
      xhr.open('POST', form.action);
      xhr.setRequestHeader('X-Photo-Upload', '1');
      xhr.responseType = 'json';
      xhr.upload.addEventListener('progress', (event) => {
        if (!event.lengthComputable) return;
        // The last stretch is the server resizing the photo.
        const percent = Math.round((event.loaded / event.total) * 95);
        fill.style.width = `${percent}%`;
        label.textContent = `${percent}%`;
      });
      xhr.addEventListener('load', () => {
        fill.style.width = '100%';
        label.textContent = '100%';
        const next = xhr.response && xhr.response.next;
        window.location.href = next || window.location.href;
      });
      xhr.addEventListener('error', () => {
        box.classList.remove('is-uploading');
        form.submit();
      });
      xhr.send(new FormData(form));
    });
  });
};
