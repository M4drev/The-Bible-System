(() => {
  const variants = {
    pause: {
      description: 'O corte termina e a cartela entra no quadro seguinte. Só o traço azul no topo se move.',
      graphicEnd: .47,
    },
    margin: {
      description: 'O último quadro se dissolve por trás da cartela e o traço no topo se completa.',
      exit: .32, graphicEnd: .52,
    },
    meeting: {
      description: 'O quadro do vídeo desliza levemente para a esquerda enquanto os traços do topo se encontram.',
      exit: .3, graphicEnd: .66, three: true,
    },
    steps: {
      description: 'Uma linha fina atravessa o último quadro. No topo, os degraus se desenham e param.',
      exit: .38, graphicEnd: .72, three: true,
    },
    foundation: {
      description: 'O último quadro recua levemente enquanto a casa sobre a rocha se desenha no topo.',
      exit: .36, graphicEnd: .7, three: true,
    },
  };

  const poster = document.querySelector('#poster');
  const preview = document.querySelector('.preview');
  const buttons = [...document.querySelectorAll('.versions button')];
  const description = document.querySelector('#variant-description');
  const renderNotice = document.querySelector('#render-notice');
  const previewName = document.querySelector('#preview-name');
  const previewPhase = document.querySelector('#preview-phase');
  const play = document.querySelector('#play');
  const seek = document.querySelector('#seek');
  const time = document.querySelector('#time');
  const cssDiagram = document.querySelector('.css-diagram');
  const threeDiagram = document.querySelector('.three-diagram');
  const video = document.querySelector('#cut-video');
  const fileInput = document.querySelector('#cut-file');
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const narrow = matchMedia('(max-width: 700px)');
  const duration = Number(seek.max);
  const handoff = 1.2;

  let name = 'pause';
  let position = 0;
  let frame = null;
  let startedAt;
  let renderDiagram;
  let fileUrl;

  function ease(t, from, to) {
    const fraction = Math.max(0, Math.min(1, (t - from) / (to - from)));
    return fraction * fraction * (3 - 2 * fraction);
  }

  function present(t) {
    const variant = variants[name];
    const phase = t < handoff ? 'cut' : 'outro';
    const animationTime = reduceMotion.matches ? duration : Math.max(0, t - handoff);
    const graphic = ease(animationTime, 0, variant.graphicEnd);
    const exit = variant.exit ? ease(animationTime, 0, variant.exit) : 1;
    if (poster.dataset.phase !== phase) {
      poster.dataset.phase = phase;
      previewPhase.textContent = phase === 'cut' ? 'Fim do corte · 9:16' : 'Cartela · 9:16';
    }
    if (phase === 'outro' && !video.paused) video.pause();
    poster.style.setProperty('--graphic', String(graphic));
    poster.style.setProperty('--stroke', String(ease(animationTime, 0, .38)));
    poster.style.setProperty('--exit', String(exit));
    if (variant.three && phase === 'outro') renderDiagram?.(name, graphic);
    seek.value = String(t);
    time.value = `0:${String(Math.floor(t)).padStart(2, '0')} / 0:${String(duration).padStart(2, '0')}`;
  }

  function syncCut() {
    if (!Number.isFinite(video.duration)) return;
    const offset = Math.min(position, handoff - .04);
    video.currentTime = Math.min(video.duration * .999, Math.max(0, video.duration - handoff) + offset);
    if (frame !== null && position < handoff) void video.play().catch(() => {});
  }

  function stop() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    video.pause();
    play.textContent = 'Reproduzir';
  }

  function advance(timestamp) {
    startedAt ??= timestamp - position * 1000;
    position = Math.min(duration, (timestamp - startedAt) / 1000);
    present(position);
    if (position === duration) stop();
    else frame = requestAnimationFrame(advance);
  }

  function begin() {
    position = position >= duration ? 0 : position;
    startedAt = undefined;
    present(position);
    play.textContent = 'Pausar';
    frame = requestAnimationFrame(advance);
    syncCut();
  }

  function select(button) {
    stop();
    name = button.dataset.scene;
    const variant = variants[name];
    for (const option of buttons) option.setAttribute('aria-pressed', String(option === button));
    poster.dataset.scene = name;
    previewName.textContent = button.querySelector('span').textContent;
    description.textContent = variant.description;
    if (variant.three && !renderDiagram && typeof globalThis.ThreeDrawing === 'object') {
      renderDiagram = globalThis.createOutroDiagram(threeDiagram);
    }
    const showDiagram = Boolean(variant.three && renderDiagram);
    threeDiagram.hidden = !showDiagram;
    cssDiagram.hidden = showDiagram;
    renderNotice.hidden = !variant.three || showDiagram;
    renderNotice.textContent = renderNotice.hidden ? '' : 'A versão em Three.js está indisponível neste navegador.';
    position = 0;
    if (narrow.matches) preview.scrollIntoView({ block: 'start' });
    begin();
  }

  for (const button of buttons) button.addEventListener('click', () => select(button));
  play.addEventListener('click', () => frame === null ? begin() : stop());
  seek.addEventListener('input', () => {
    stop();
    position = Number(seek.value);
    present(position);
    syncCut();
  });
  video.addEventListener('loadedmetadata', syncCut);
  video.addEventListener('loadeddata', () => { if (!video.seeking) video.hidden = false; });
  video.addEventListener('seeked', () => { video.hidden = false; });
  video.addEventListener('error', () => { video.hidden = true; });
  fileInput.addEventListener('change', () => {
    const file = fileInput.files[0];
    if (!file) return;
    stop();
    if (fileUrl) URL.revokeObjectURL(fileUrl);
    fileUrl = URL.createObjectURL(file);
    video.hidden = true;
    video.src = fileUrl;
    position = 0;
    present(position);
  });
  reduceMotion.addEventListener('change', () => present(position));
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  if (video.readyState >= HTMLMediaElement.HAVE_METADATA) syncCut();
  present(position);
})();
