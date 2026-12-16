/* Voiceover generator (TTS). Depends on globals from app.js: $, tr, esc, translations,
   currentLanguage, setLanguage, folder, defaultAudio, selectedAudio, formatId, updateAudioUI. */
(function () {
  'use strict';

  const T = {
    en: {
      'Voiceover generator': 'Voiceover generator',
      'AI text to speech · Kokoro-82M · runs locally': 'AI text to speech · Kokoro-82M · runs locally',
      'Narration text': 'Narration text', 'Paste or type the narration text here…': 'Paste or type the narration text here…',
      'Voice': 'Voice', 'Speed': 'Speed', 'File name': 'File name',
      'Name for 9:16': 'Name for 9:16', 'Name for 16:9': 'Name for 16:9',
      '.mp3 is added automatically. Keep 9-16 or 16-9 in the name so VSG assigns it to that format. It is saved in the working folder.': '.mp3 is added automatically. Keep 9-16 or 16-9 in the name so VSG assigns it to that format. It is saved in the working folder.',
      'Overwrite': 'Overwrite', 'Cancel': 'Cancel', 'CREATE VOICEOVER': 'CREATE VOICEOVER',
      'The audio is saved as MP3 in the working folder.': 'The audio is saved as MP3 in the working folder.'
    },
    es: {
      'Voiceover generator': 'Generador de locuciones',
      'AI text to speech · Kokoro-82M · runs locally': 'Texto a voz con IA · Kokoro-82M · funciona en local',
      'Narration text': 'Texto de la locución', 'Paste or type the narration text here…': 'Pega o escribe aquí el texto de la locución…',
      'Voice': 'Voz', 'Speed': 'Velocidad', 'File name': 'Nombre del archivo',
      'Name for 9:16': 'Nombre para 9:16', 'Name for 16:9': 'Nombre para 16:9',
      '.mp3 is added automatically. Keep 9-16 or 16-9 in the name so VSG assigns it to that format. It is saved in the working folder.': 'La extensión .mp3 se añade sola. Mantén 9-16 o 16-9 en el nombre para que VSG lo asigne a ese formato. Se guarda en la carpeta de trabajo.',
      'Overwrite': 'Sobrescribir', 'Cancel': 'Cancelar', 'CREATE VOICEOVER': 'CREAR LOCUCIÓN',
      'The audio is saved as MP3 in the working folder.': 'El audio se guarda como MP3 en la carpeta de trabajo.'
    },
    fr: {
      'Voiceover generator': 'Générateur de voix off',
      'AI text to speech · Kokoro-82M · runs locally': 'Synthèse vocale IA · Kokoro-82M · en local',
      'Narration text': 'Texte de la voix off', 'Paste or type the narration text here…': 'Collez ou saisissez ici le texte de la voix off…',
      'Voice': 'Voix', 'Speed': 'Vitesse', 'File name': 'Nom du fichier',
      'Name for 9:16': 'Nom pour 9:16', 'Name for 16:9': 'Nom pour 16:9',
      '.mp3 is added automatically. Keep 9-16 or 16-9 in the name so VSG assigns it to that format. It is saved in the working folder.': 'L’extension .mp3 est ajoutée automatiquement. Gardez 9-16 ou 16-9 dans le nom pour que VSG l’associe à ce format. Le fichier est enregistré dans le dossier de travail.',
      'Overwrite': 'Écraser', 'Cancel': 'Annuler', 'CREATE VOICEOVER': 'CRÉER LA VOIX OFF',
      'The audio is saved as MP3 in the working folder.': 'L’audio est enregistré en MP3 dans le dossier de travail.'
    }
  };
  for (const lang of Object.keys(T)) Object.assign(translations[lang], T[lang]);

  const el = {
    text: $('#tts-text'), count: $('#tts-count'), voice: $('#tts-voice'), speed: $('#tts-speed'),
    speedValue: $('#tts-speed-value'), filename: $('#tts-filename'), nameHint: $('#tts-name-hint'),
    notice: $('#tts-notice'), status: $('#tts-status'), statusText: $('#tts-status-text'),
    statusDetail: $('#tts-status-detail'), bar: $('#tts-bar'), error: $('#tts-error'),
    overwrite: $('#tts-overwrite'), overwriteText: $('#tts-overwrite-text'), button: $('#tts-generate'), hint: $('#tts-hint')
  };
  const NAME_HINT = '.mp3 is added automatically. Keep 9-16 or 16-9 in the name so VSG assigns it to that format. It is saved in the working folder.';

  let cfg = null;          // respuesta de /api/tts/status
  let busy = false;        // hay una tarea en curso o una petición en vuelo
  let pending = null;      // petición pendiente de confirmar sobrescritura
  let timer = null;
  let lastTask = null;

  const locale = () => ({ en: 'en-US', es: 'es-ES', fr: 'fr-FR' }[currentLanguage] || 'en-US');
  const engineReady = () => !!(cfg && cfg.engine.installed && cfg.engine.models_ready);

  const CODES = {
    text_empty: () => tr('Write or paste the narration text.', 'Escribe o pega el texto de la locución.', 'Saisissez ou collez le texte de la voix off.'),
    busy: () => tr('A voice task is already running. Wait for it to finish.', 'Ya hay una tarea de voz en curso. Espera a que termine.', 'Une tâche vocale est déjà en cours. Attendez la fin.'),
    engine_missing: () => tr('The voiceover engine is not installed. Run INSTALL_TTS.bat.', 'El motor de locuciones no está instalado. Ejecuta INSTALL_TTS.bat.', 'Le moteur de voix off n’est pas installé. Lancez INSTALL_TTS.bat.'),
    models_missing: () => tr('The voice model is not downloaded yet.', 'Aún no se ha descargado el modelo de voz.', 'Le modèle vocal n’est pas encore téléchargé.'),
    no_speech: () => tr('The text has nothing that can be spoken.', 'El texto no contiene nada que se pueda pronunciar.', 'Le texte ne contient rien de prononçable.')
  };
  const errorText = (d) => (d && CODES[d.code] ? CODES[d.code]() : (d && (d.error || d.message)) || tr('Unexpected error.', 'Error inesperado.', 'Erreur inattendue.'));

  function showError(msg) { el.error.textContent = msg; el.error.classList.remove('hidden'); }
  function hideError() { el.error.classList.add('hidden'); el.error.textContent = ''; }

  function updateCount() {
    el.count.textContent = Number(el.text.value.length).toLocaleString(locale()) + ' ' + tr('characters', 'caracteres', 'caractères');
  }
  function updateSpeed() { el.speedValue.textContent = Number(el.speed.value).toFixed(2) + 'x'; }
  function updateNameHint() {
    const n = el.filename.value.toLowerCase();
    const mapped = n.includes('9-16') || n.includes('16-9');
    el.nameHint.textContent = mapped ? tr(NAME_HINT, T.es[NAME_HINT], T.fr[NAME_HINT]) :
      tr('Without 9-16 or 16-9 in the name, VSG will not assign this file automatically; you can still pick it with “Choose file”.',
         'Sin 9-16 o 16-9 en el nombre, VSG no asignará este archivo automáticamente; aun así puedes elegirlo con “Choose file”.',
         'Sans 9-16 ni 16-9 dans le nom, VSG n’associera pas ce fichier automatiquement ; vous pouvez le choisir avec « Choose file ».');
  }

  function renderVoices() {
    if (!cfg) return;
    const keep = el.voice.value || cfg.default_voice;
    el.voice.textContent = '';
    for (const v of cfg.voices) {
      const o = document.createElement('option');
      o.value = v.id;
      o.textContent = v.name + ' · ' + (v.gender === 'female' ? tr('female voice', 'voz femenina', 'voix féminine') : tr('male voice', 'voz masculina', 'voix masculine'));
      el.voice.appendChild(o);
    }
    el.voice.value = keep;
  }

  function renderNotice() {
    el.notice.textContent = '';
    if (!cfg) { el.notice.classList.add('hidden'); return; }
    const e = cfg.engine;
    let msg = null, action = null;
    if (!e.python_ok) {
      msg = tr(`The voiceover generator needs Python ${e.python_range} (detected ${e.python_version}). VSG works normally without it.`,
               `El generador de locuciones necesita Python ${e.python_range} (detectado ${e.python_version}). VSG funciona con normalidad sin él.`,
               `Le générateur de voix off nécessite Python ${e.python_range} (détecté ${e.python_version}). VSG fonctionne normalement sans lui.`);
    } else if (!e.installed) {
      msg = tr('The voiceover engine is not installed. Close VSG and run INSTALL_TTS.bat (or answer Y when START.bat offers it). It downloads about 1-2 GB of packages.',
               'El motor de locuciones no está instalado. Cierra VSG y ejecuta INSTALL_TTS.bat (o responde Y cuando START.bat lo ofrezca). Descarga unos 1-2 GB de paquetes.',
               'Le moteur de voix off n’est pas installé. Fermez VSG et lancez INSTALL_TTS.bat (ou répondez Y quand START.bat le propose). Environ 1 à 2 Go de paquets.');
    } else if (!e.models_ready) {
      msg = tr(`The voice model (about ${e.model_size_mb} MB) is not downloaded yet. Once downloaded, voiceovers are generated without an Internet connection.`,
               `Aún no se ha descargado el modelo de voz (unos ${e.model_size_mb} MB). Una vez descargado, las locuciones se generan sin conexión a Internet.`,
               `Le modèle vocal (environ ${e.model_size_mb} Mo) n’est pas encore téléchargé. Une fois téléchargé, les voix off sont générées sans connexion Internet.`);
      action = tr('Download voice model', 'Descargar modelo de voz', 'Télécharger le modèle vocal');
    }
    if (!msg) { el.notice.classList.add('hidden'); return; }
    const span = document.createElement('span');
    span.textContent = msg;
    el.notice.appendChild(span);
    if (action) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'button secondary'; b.id = 'tts-download'; b.textContent = action; b.disabled = busy;
      b.addEventListener('click', downloadModels);
      el.notice.appendChild(b);
    }
    el.notice.classList.remove('hidden');
  }

  function updateButton() {
    el.button.disabled = busy || !engineReady();
    const d = $('#tts-download'); if (d) d.disabled = busy;
    el.hint.textContent = !engineReady() && cfg
      ? tr('Install the engine and download the model to enable this.', 'Instala el motor y descarga el modelo para activarlo.', 'Installez le moteur et téléchargez le modèle pour l’activer.')
      : tr('The audio is saved as MP3 in the working folder.', 'El audio se guarda como MP3 en la carpeta de trabajo.', 'L’audio est enregistré en MP3 dans le dossier de travail.');
  }

  function renderTask(t) {
    lastTask = t;
    if (!t || t.state === 'idle') { el.status.classList.add('hidden'); return; }
    const labels = {
      preparing: tr('Preparing engine…', 'Preparando motor…', 'Préparation du moteur…'),
      downloading: tr('Downloading voice model…', 'Descargando modelo de voz…', 'Téléchargement du modèle vocal…'),
      generating: tr('Generating voiceover…', 'Generando locución…', 'Génération de la voix off…'),
      converting: tr('Converting audio…', 'Convirtiendo audio…', 'Conversion de l’audio…'),
      done: t.kind === 'download' ? tr('Voice model downloaded', 'Modelo de voz descargado', 'Modèle vocal téléchargé') : tr('Finished', 'Finalizado', 'Terminé'),
      error: tr('Error', 'Error', 'Erreur')
    };
    el.status.classList.remove('hidden', 'is-done', 'is-error');
    if (t.state === 'done') el.status.classList.add('is-done');
    if (t.state === 'error') el.status.classList.add('is-error');
    el.statusText.textContent = labels[t.state] || '';
    let detail = '';
    if (t.state === 'generating' && t.steps) detail = tr('Fragment', 'Fragmento', 'Fragment') + ` ${t.step} / ${t.steps}`;
    if (t.state === 'downloading' && t.steps) detail = `${t.step} / ${t.steps} · ${t.detail || ''}`;
    if (t.state === 'done' && t.kind === 'generate') detail = `${t.file}${t.duration ? ' · ' + t.duration + ' s' : ''}`;
    el.statusDetail.textContent = detail;
    // Solo hay barra con porcentaje cuando el motor da datos reales (texto procesado).
    const determinate = t.state === 'generating' && typeof t.progress === 'number' || t.state === 'done';
    el.bar.classList.toggle('tts-bar-indeterminate', !determinate && t.state !== 'error');
    el.bar.style.width = determinate ? Math.round((t.progress || 0) * 100) + '%' : (t.state === 'error' ? '0%' : '');
  }

  async function poll() {
    try {
      const r = await fetch('/api/tts/task');
      const d = await r.json();
      renderTask(d.task);
      if (d.task && (d.task.state === 'done' || d.task.state === 'error') && !d.task.busy) finish(d.task);
    } catch (e) { /* el servidor puede tardar un instante; se reintenta */ }
  }
  function startPolling() { if (!timer) { timer = setInterval(poll, 600); } poll(); }
  function stopPolling() { clearInterval(timer); timer = null; }

  async function finish(t) {
    stopPolling();
    busy = false;
    if (t.state === 'error') {
      showError(errorText({ code: t.error_code, error: t.error }));
    } else if (t.kind === 'generate') {
      refreshAudio();
      if (typeof playSuccessSound === 'function') playSuccessSound();
    }
    if (t.kind === 'download' || (t.state === 'error' && /models|engine|python/.test(t.error_code || ''))) await loadStatus();
    updateButton(); renderNotice();
  }

  // Actualiza solo el estado de las locuciones, sin tocar el orden de imágenes ni las selecciones manuales.
  async function refreshAudio() {
    try {
      const r = await fetch('/api/scan?folder=' + encodeURIComponent(folder || ''));
      const d = await r.json();
      if (!r.ok || !d.ok) return;
      for (const fmt of ['9:16', '16:9']) {
        const a = d.audio[fmt];
        if (!a.valid) continue;
        const info = { token: null, file: a.file, duration: a.duration, default: true };
        defaultAudio[fmt] = info;
        if (!selectedAudio[fmt] || selectedAudio[fmt].default) {
          selectedAudio[fmt] = info;
          const box = $(`#use-audio-${formatId(fmt)}`); if (box) box.checked = true;
        }
      }
      const stat = document.querySelector('#stats .stat:nth-child(2) b');
      if (stat) stat.textContent = Object.values(d.audio).filter(x => x.valid).length + '/2';
      updateAudioUI();
    } catch (e) { console.warn(e); }
  }

  async function loadStatus() {
    try {
      const r = await fetch('/api/tts/status');
      cfg = await r.json();
      el.speed.min = cfg.limits.speed_min; el.speed.max = cfg.limits.speed_max;
      renderVoices(); updateSpeed();
      if (cfg.task && cfg.task.busy) { busy = true; renderTask(cfg.task); startPolling(); }
    } catch (e) { cfg = null; console.warn('TTS status unavailable', e); }
    renderNotice(); updateButton();
  }

  async function post(url, body) {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    let d = {}; try { d = await r.json(); } catch (e) { /* respuesta no JSON */ }
    return { status: r.status, ok: r.ok && d.ok, data: d };
  }

  async function submit(payload) {
    if (busy) return;
    busy = true; hideError(); el.overwrite.classList.add('hidden'); updateButton();
    if (typeof unlockCompletionAudio === 'function') unlockCompletionAudio();
    try {
      const res = await post('/api/tts/generate', payload);
      if (res.status === 409 && res.data.exists) {
        busy = false; pending = payload;
        el.overwriteText.textContent = tr(`${res.data.file} already exists in the working folder. Overwrite it?`,
          `${res.data.file} ya existe en la carpeta de trabajo. ¿Quieres sobrescribirlo?`,
          `${res.data.file} existe déjà dans le dossier de travail. Voulez-vous l’écraser ?`);
        el.overwrite.classList.remove('hidden');
      } else if (!res.ok) {
        busy = false; showError(errorText(res.data));
      } else {
        renderTask({ state: 'preparing', kind: 'generate' });
        startPolling();
      }
    } catch (e) {
      busy = false; showError(tr('Could not reach the VSG server.', 'No se pudo contactar con el servidor de VSG.', 'Impossible de joindre le serveur VSG.'));
    }
    updateButton();
  }

  function onGenerate() {
    if (busy) return;
    hideError();
    if (!el.text.value.trim()) { showError(CODES.text_empty()); el.text.focus(); return; }
    if (!el.filename.value.trim()) { showError(tr('Write a file name.', 'Escribe un nombre para el archivo.', 'Saisissez un nom de fichier.')); el.filename.focus(); return; }
    submit({ text: el.text.value, voice: el.voice.value, speed: Number(el.speed.value), filename: el.filename.value, overwrite: false });
  }

  async function downloadModels() {
    if (busy) return;
    busy = true; hideError(); updateButton();
    try {
      const res = await post('/api/tts/download-models');
      if (!res.ok) { busy = false; showError(errorText(res.data)); } else { renderTask({ state: 'downloading', kind: 'download' }); startPolling(); }
    } catch (e) { busy = false; showError(tr('Could not reach the VSG server.', 'No se pudo contactar con el servidor de VSG.', 'Impossible de joindre le serveur VSG.')); }
    updateButton();
  }

  el.text.addEventListener('input', updateCount);
  el.speed.addEventListener('input', updateSpeed);
  el.filename.addEventListener('input', updateNameHint);
  $('#tts-name-vertical').addEventListener('click', () => { el.filename.value = 'locucion-9-16'; updateNameHint(); });
  $('#tts-name-horizontal').addEventListener('click', () => { el.filename.value = 'locucion-16-9'; updateNameHint(); });
  el.button.addEventListener('click', onGenerate);
  $('#tts-overwrite-yes').addEventListener('click', () => { const p = pending; pending = null; if (p) submit({ ...p, overwrite: true }); });
  $('#tts-overwrite-no').addEventListener('click', () => { pending = null; el.overwrite.classList.add('hidden'); });
  document.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => {
    updateCount(); updateNameHint(); renderVoices(); renderNotice(); updateButton(); if (lastTask) renderTask(lastTask);
  }));

  updateCount(); updateSpeed(); updateNameHint();
  setLanguage(currentLanguage);
  loadStatus();
})();
