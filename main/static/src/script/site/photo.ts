// Photo upload. Picking a file opens a square crop window (drag to move;
// pinch, wheel or the slider to zoom). Saving sends only the chosen square,
// with a progress bar over the photo (#37). Without canvas support the
// original goes up and the server centre-crops it.

// The server stores 336px; send twice that so it has room to resize well.
const CROP_OUTPUT = 672;

interface Point {
  left: number;
  top: number;
}

function uploadPhoto(form: HTMLFormElement, box: Element, file: File): void {
  let bar = box.querySelector<HTMLElement>('.photo-progress');
  if (!bar) {
    bar = document.createElement('div');
    bar.className = 'photo-progress';
    bar.innerHTML = '<span></span><b></b>';
    box.appendChild(bar);
  }
  const fill = bar.querySelector('span') as HTMLElement;
  const label = bar.querySelector('b') as HTMLElement;
  const show = (percent: number): void => {
    fill.style.width = `${percent}%`;
    label.textContent = `${percent}%`;
  };
  box.classList.add('is-uploading');
  show(0);

  const data = new FormData(form);
  data.set('photo', file, file.name || 'photo.jpg');
  const xhr = new XMLHttpRequest();
  xhr.open('POST', form.action);
  xhr.setRequestHeader('X-Photo-Upload', '1');
  xhr.responseType = 'json';
  xhr.upload.addEventListener('progress', (event) => {
    // The last stretch is the server resizing the photo.
    if (event.lengthComputable) {
      show(Math.round((event.loaded / event.total) * 95));
    }
  });
  xhr.addEventListener('load', () => {
    show(100);
    const next = xhr.response?.next;
    window.location.href = next || window.location.href;
  });
  xhr.addEventListener('error', () => {
    // Offline or the connection dropped: nothing changed, try again.
    box.classList.remove('is-uploading');
  });
  xhr.send(data);
}

// Shows the crop window for file; calls done(blob) with the square, or
// done(null) if cancelled.
function cropPhoto(
  template: HTMLTemplateElement,
  file: File,
  done: (result: Blob | null) => void,
): void {
  const overlay = template.content.firstElementChild?.cloneNode(
    true,
  ) as HTMLElement;
  const stage = overlay.querySelector('[data-crop-stage]') as HTMLElement;
  const img = stage.querySelector('img') as HTMLImageElement;
  const zoom = overlay.querySelector('[data-crop-zoom]') as HTMLInputElement;
  const url = URL.createObjectURL(file);
  const pointers = new Map<number, Point>();
  let size = 0; // stage side, CSS px
  let base = 1; // scale where the short side fills the stage
  let scale = 1;
  let left = 0;
  let top = 0;
  let pinch: number | null = null;

  const close = (result: Blob | null): void => {
    URL.revokeObjectURL(url);
    overlay.remove();
    document.documentElement.classList.remove('photo-crop-open');
    document.removeEventListener('keydown', onKey);
    done(result);
  };
  const onKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape') {
      close(null);
    }
  };

  const clamp = () => {
    const width = img.naturalWidth * scale;
    const height = img.naturalHeight * scale;
    left = Math.min(0, Math.max(size - width, left));
    top = Math.min(0, Math.max(size - height, top));
  };
  const draw = () => {
    clamp();
    img.style.width = `${img.naturalWidth * scale}px`;
    img.style.height = `${img.naturalHeight * scale}px`;
    img.style.transform = `translate(${left}px, ${top}px)`;
  };
  // Zoom to z (1..4), keeping the stage point (cx, cy) still.
  const zoomTo = (level: number, cx = size / 2, cy = size / 2): void => {
    level = Math.min(4, Math.max(1, level));
    const next = base * level;
    left = cx - ((cx - left) * next) / scale;
    top = cy - ((cy - top) * next) / scale;
    scale = next;
    zoom.value = String(level);
    draw();
  };
  const point = (event: PointerEvent | WheelEvent): Point => {
    const rect = stage.getBoundingClientRect();
    return {left: event.clientX - rect.left, top: event.clientY - rect.top};
  };

  img.addEventListener('load', () => {
    size = stage.clientWidth;
    base = size / Math.min(img.naturalWidth, img.naturalHeight);
    scale = base;
    left = (size - img.naturalWidth * scale) / 2;
    // Portraits: faces are usually in the upper part.
    top = (size - img.naturalHeight * scale) * 0.4;
    draw();
  });
  img.addEventListener('error', () => {
    // The browser can't show it (e.g. HEIC): let the server decide.
    close(file);
  });

  stage.addEventListener('pointerdown', (event) => {
    stage.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, point(event));
    pinch = null;
  });
  stage.addEventListener('pointermove', (event) => {
    if (!pointers.has(event.pointerId)) {
      return;
    }
    const prev = pointers.get(event.pointerId) as Point;
    const now = point(event);
    pointers.set(event.pointerId, now);
    if (pointers.size === 1) {
      left += now.left - prev.left;
      top += now.top - prev.top;
      draw();
    } else if (pointers.size === 2) {
      const [first, second] = [...pointers.values()];
      const distance = Math.hypot(
        first.left - second.left,
        first.top - second.top,
      );
      if (pinch) {
        zoomTo(
          (scale / base) * (distance / pinch),
          (first.left + second.left) / 2,
          (first.top + second.top) / 2,
        );
      }
      pinch = distance;
    }
  });
  const release = (event: PointerEvent): void => {
    pointers.delete(event.pointerId);
    pinch = null;
  };
  stage.addEventListener('pointerup', release);
  stage.addEventListener('pointercancel', release);
  stage.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      const spot = point(event);
      zoomTo(
        (scale / base) * Math.exp(-event.deltaY / 400),
        spot.left,
        spot.top,
      );
    },
    {passive: false},
  );
  zoom.addEventListener('input', () => zoomTo(parseFloat(zoom.value)));

  overlay.addEventListener('click', (event) => {
    if (event.target === overlay) {
      close(null);
    }
  });
  overlay
    .querySelector('[data-crop-cancel]')
    ?.addEventListener('click', () => close(null));
  overlay
    .querySelector('[data-crop-save]')
    ?.addEventListener('click', (event) => {
      (event.currentTarget as HTMLButtonElement).disabled = true;
      const side = size / scale; // in image pixels
      const out = Math.max(1, Math.round(Math.min(side, CROP_OUTPUT)));
      const canvas = document.createElement('canvas');
      canvas.width = out;
      canvas.height = out;
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        close(file);
        return;
      }
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, out, out);
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(
        img,
        -left / scale,
        -top / scale,
        side,
        side,
        0,
        0,
        out,
        out,
      );
      canvas.toBlob((blob) => close(blob || file), 'image/jpeg', 0.92);
    });

  document.body.appendChild(overlay);
  document.documentElement.classList.add('photo-crop-open');
  document.addEventListener('keydown', onKey);
  img.src = url;
  overlay.querySelector<HTMLElement>('.photo-crop-dialog')?.focus();
}

export const initImageUpload = (): void => {
  document
    .querySelectorAll<HTMLFormElement>('[data-photo-upload]')
    .forEach((form) => {
      // The gallery picker, and on phones the camera button next to it.
      const inputs =
        form.querySelectorAll<HTMLInputElement>('input[type=file]');
      const box = document.querySelector(form.dataset.photoUpload || '');
      const template = form.querySelector<HTMLTemplateElement>(
        'template[data-photo-crop]',
      );
      if (
        !inputs.length ||
        !box ||
        !window.FormData ||
        !window.XMLHttpRequest
      ) {
        return;
      }
      const canCrop =
        template &&
        'content' in template &&
        window.URL &&
        HTMLCanvasElement.prototype.toBlob;

      const onPick = (input: HTMLInputElement): void => {
        const file = input.files?.[0];
        input.value = '';
        if (!file) {
          return;
        }
        if (!canCrop || !template) {
          uploadPhoto(form, box, file);
          return;
        }
        cropPhoto(template, file, (blob) => {
          if (blob) {
            uploadPhoto(
              form,
              box,
              blob === file
                ? file
                : new File([blob], 'photo.jpg', {type: 'image/jpeg'}),
            );
          }
        });
      };
      inputs.forEach((input) => {
        input.addEventListener('change', () => onPick(input));
      });
    });
};

// "Add your photo" card on the homepage: "Later" hides it without a reload.
export const initPhotoNudge = (): void => {
  document
    .querySelectorAll<HTMLFormElement>('[data-photo-later]')
    .forEach((form) => {
      form.addEventListener('submit', (event) => {
        if (!window.fetch || !window.FormData) {
          return;
        }
        event.preventDefault();
        const card = form.closest('[data-photo-nudge]');
        if (card) {
          card.classList.add('is-leaving');
          window.setTimeout(() => card.remove(), 250);
        }
        window
          .fetch(form.action, {
            body: new FormData(form),
            credentials: 'same-origin',
            headers: {'X-Photo-Upload': '1'},
            method: 'POST',
          })
          .catch(() => {});
      });
    });
};
