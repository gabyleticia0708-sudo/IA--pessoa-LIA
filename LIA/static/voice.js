// Detect short onsets separated by quiet frames. All samples stay in the browser.
function clapDetector() {
  let onset = null, first = null, blockedUntil = 0, peakBefore = 0;
  return (peak, rms, time) => {
    let pair = false;
    if (onset === null && time >= blockedUntil && peak > 0.23 &&
        peak > peakBefore * 1.7 && peak > rms * 2.1) onset = time;
    if (onset !== null && (peak < 0.12 || time - onset > 135)) {
      if (peak < 0.12 && time - onset <= 135) {
        const spacing = first === null ? Infinity : onset - first;
        if (spacing >= 160 && spacing <= 700) {
          pair = true;
          first = null;
        } else if (spacing > 700) first = onset;
      }
      onset = null;
      blockedUntil = time + (pair ? 800 : 65);
    }
    peakBefore = peak;
    return pair;
  };
}

function voiceCommand(text, armed) {
  const wake = /^\s*lia\b[\s,.:!?–—-]*/i;
  const awake = armed || wake.test(text);
  return {awake, text: awake ? text.replace(wake, '').trim() : ''};
}

let micGeneration = 0, voiceContext = null, meterTimer = null;
let transcribing = null, speechGeneration = 0, playbackURL = null;
function silenceSpeaker() {
  speechGeneration++;
  if (audio) {audio.pause(); audio = null;}
  if (playbackURL) {URL.revokeObjectURL(playbackURL); playbackURL = null;}
}

async function speak(text) {
  if (quiet || privateMode || !text) return;
  silenceSpeaker();
  const id = speechGeneration;
  try {
    const response = await fetch('/api/speak', {
      method: 'POST', headers: {'X-LIA-Client':'1','Content-Type':'application/json'},
      body: JSON.stringify({text:text.slice(0,3000),speed:rate})
    });
    if (id !== speechGeneration) return;
    if (!response.ok) throw Error('Voz indisponível. Confira a instalação com bash instalar_voz.sh.');
    const blob = await response.blob();
    if (id !== speechGeneration) return;
    playbackURL = URL.createObjectURL(blob);
    audio = new Audio(playbackURL);
    audio.volume = volume;
    audio.onended = () => {if (id === speechGeneration) silenceSpeaker();};
    await audio.play();
  } catch (err) {
    if (id === speechGeneration) {silenceSpeaker(); notice(err.message);}
  }
}

async function mic() {
  if (continuous) {stopMic(); return;}
  if (privateMode) {notice('Selecione o modo pessoal para usar o microfone.'); return;}
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder || !window.AudioContext) {
    notice('Abra a LIA no Chrome em localhost ou HTTPS para usar o microfone.'); return;
  }
  const id = ++micGeneration;
  continuous = true;
  try {
    const incoming = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true}});
    if (id !== micGeneration) {incoming.getTracks().forEach(track => track.stop()); return;}
    stream = incoming;
    voiceContext = new AudioContext();
    await voiceContext.resume();
    if (id !== micGeneration) return;
    const analyser = voiceContext.createAnalyser();
    analyser.fftSize = 1024;
    voiceContext.createMediaStreamSource(stream).connect(analyser);
    voiceOn = true;
    $('mic').setAttribute('aria-pressed','true');
    notice('Microfone ativo · diga LIA ou bata duas palmas.');
    recordVoice(id, analyser);
  } catch (error) {
    if (id !== micGeneration) return;
    stopMic();
    notice(error.name === 'NotAllowedError' ? 'Permita o microfone no Chrome para falar com a LIA.' : error.message);
  }
}

function recordVoice(id, analyser) {
  if (id !== micGeneration) return;
  const data = new Float32Array(analyser.fftSize);
  const detect = clapDetector();
  const recorder = new MediaRecorder(stream);
  record = recorder;
  const chunks = [];
  let started = performance.now(), speechStart = null, lastSound = started;
  let hasSpeech = false, discard = false;
  recorder.ondataavailable = e => {if (e.data.size) chunks.push(e.data);};
  recorder.onstop = async () => {
    if (id !== micGeneration) return;
    clearInterval(meterTimer);
    try {
      if (hasSpeech && !discard && !busy && !audio && chunks.length) {
        const file = new FormData();
        file.append('file', new Blob(chunks,{type:recorder.mimeType}), 'voice.webm');
        transcribing = new AbortController();
        const result = await api('transcribe',{method:'POST',body:file,signal:transcribing.signal});
        if (id !== micGeneration) return;
        const cmd = voiceCommand(result.text, armed);
        armed = cmd.awake;
        if (cmd.text) await send(cmd.text);
        else if (armed) notice('LIA ouvindo · diga seu pedido.');
      }
      if (id === micGeneration) recordVoice(id, analyser);
    } catch (err) {
      if (id === micGeneration) {stopMic(); notice(err.message);}
    }
  };
  recorder.start();
  if (!busy && !audio) state('OUVINDO');
  meterTimer = setInterval(() => {
    if (id !== micGeneration || recorder.state !== 'recording') return;
    const t = performance.now();
    analyser.getFloatTimeDomainData(data);
    let peak = 0, energy = 0;
    for (const sample of data) {peak = Math.max(peak,Math.abs(sample)); energy += sample*sample;}
    const rms = Math.sqrt(energy/data.length);
    if (audio || busy) {discard = true;}
    if (!discard && detect(peak,rms,t)) {
      armed = true; discard = true;
      notice('Duas palmas detectadas · diga seu pedido.');
      recorder.stop(); return;
    }
    if (rms > 0.013) {
      if (speechStart === null) speechStart = t;
      lastSound = t;
      if (t - speechStart >= 110) hasSpeech = true;
    } else if (!hasSpeech) speechStart = null;
    if ((hasSpeech && t-lastSound >= 850) || t-started >= 18000 ||
        (!hasSpeech && rms <= 0.013 && t-started >= 5000) || (discard && !audio && !busy)) recorder.stop();
  }, 16);
}

function stopMic() {
  micGeneration++;
  continuous = false; armed = false; voiceOn = false;
  clearInterval(meterTimer);
  transcribing?.abort(); transcribing = null;
  if (record?.state === 'recording') record.stop();
  stream?.getTracks().forEach(track => track.stop()); stream = null;
  if (voiceContext) {voiceContext.close().catch(()=>{}); voiceContext = null;}
  $('mic').setAttribute('aria-pressed','false');
  state('PRONTA'); notice('Microfone desligado');
}
