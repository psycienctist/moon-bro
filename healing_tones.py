"""A small, dependency-free Web Audio API tone generator for Lunatick."""

import streamlit.components.v1 as components


TONE_GENERATOR_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    :root {
      color-scheme: dark;
      --panel-raised: #151b2a;
      --line: rgba(188, 140, 255, 0.32);
      --line-soft: rgba(255, 255, 255, 0.10);
      --text: #edf2ff;
      --muted: #99a4bb;
      --violet: #bc8cff;
      --violet-light: #ddc8ff;
      --mint: #92e4bb;
      --rose: #ff8aa8;
    }

    * { box-sizing: border-box; }

    body {
      background: transparent;
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      margin: 0;
    }

    .tone-space {
      background:
        radial-gradient(circle at 92% 6%, rgba(88, 166, 255, 0.18), transparent 25rem),
        radial-gradient(circle at 8% 94%, rgba(188, 140, 255, 0.16), transparent 20rem),
        linear-gradient(145deg, #10182a 0%, #090d16 58%, #17102a 100%);
      border: 1px solid var(--line);
      border-radius: 1.2rem;
      box-shadow: 0 0 32px rgba(110, 64, 201, 0.18), inset 0 0 28px rgba(0, 0, 0, 0.20);
      overflow: hidden;
      padding: clamp(1rem, 4vw, 1.45rem);
    }

    .eyebrow {
      color: var(--violet);
      font-size: 0.67rem;
      font-weight: 800;
      letter-spacing: 0.18em;
      margin-bottom: 0.35rem;
      text-transform: uppercase;
    }

    h1 {
      font-family: Orbitron, Inter, sans-serif;
      font-size: clamp(1.22rem, 4vw, 1.55rem);
      letter-spacing: 0.07em;
      margin: 0;
      text-transform: uppercase;
    }

    .intro {
      color: var(--muted);
      font-size: 0.88rem;
      line-height: 1.5;
      margin: 0.55rem 0 1.15rem;
    }

    .section-label {
      color: var(--muted);
      display: block;
      font-size: 0.66rem;
      font-weight: 800;
      letter-spacing: 0.10em;
      margin-bottom: 0.48rem;
      text-transform: uppercase;
    }

    .presets {
      display: grid;
      gap: 0.5rem;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      margin-bottom: 1rem;
    }

    button, input, select { font: inherit; }

    .preset,
    .action,
    .mode-toggle button {
      border: 1px solid var(--line-soft);
      border-radius: 0.75rem;
      color: var(--text);
      cursor: pointer;
      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
    }

    .preset {
      background: rgba(255, 255, 255, 0.045);
      min-height: 3.45rem;
      padding: 0.55rem 0.65rem;
      text-align: left;
    }

    .preset:hover,
    .preset:focus-visible {
      border-color: var(--violet);
      outline: none;
      transform: translateY(-1px);
    }

    .preset[aria-pressed="true"] {
      background: rgba(188, 140, 255, 0.17);
      border-color: var(--violet);
    }

    .preset-name {
      display: block;
      font-size: 0.78rem;
      font-weight: 750;
    }

    .preset-frequency {
      color: var(--muted);
      display: block;
      font-size: 0.66rem;
      margin-top: 0.14rem;
    }

    .controls {
      display: grid;
      gap: 0.85rem;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      margin: 0.7rem 0 1rem;
    }

    .control { min-width: 0; }

    select,
    input[type="number"] {
      background: var(--panel-raised);
      border: 1px solid var(--line-soft);
      border-radius: 0.62rem;
      color: var(--text);
      min-height: 2.45rem;
      padding: 0.35rem 0.55rem;
      width: 100%;
    }

    input[type="range"] {
      accent-color: var(--violet);
      cursor: pointer;
      width: 100%;
    }

    .volume-line {
      align-items: center;
      display: flex;
      gap: 0.45rem;
    }

    output {
      color: var(--violet-light);
      font-size: 0.75rem;
      font-variant-numeric: tabular-nums;
      min-width: 2.6rem;
      text-align: right;
    }

    .mode-toggle {
      display: flex;
      background: var(--panel-raised);
      border: 1px solid var(--line-soft);
      border-radius: 0.75rem;
      overflow: hidden;
      margin-bottom: 1rem;
    }

    .mode-toggle button {
      flex: 1;
      border: none;
      border-radius: 0;
      background: transparent;
      color: var(--muted);
      padding: 0.35rem 0;
      font-weight: 700;
      font-size: 0.75rem;
    }

    .mode-toggle button.active {
      background: var(--violet);
      color: #fff;
      box-shadow: 0 0 12px rgba(188, 140, 255, 0.4);
    }

    .actions {
      display: grid;
      gap: 0.65rem;
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .action {
      font-size: 0.86rem;
      font-weight: 800;
      min-height: 2.7rem;
      padding: 0.55rem 0.7rem;
    }

    .start {
      background: linear-gradient(135deg, #7841c7, #aa70f0);
      border-color: var(--violet);
    }

    .start:hover,
    .start:focus-visible {
      background: linear-gradient(135deg, #8e5cde, #c18bff);
      outline: none;
    }

    .stop {
      background: rgba(255, 138, 168, 0.08);
      border-color: rgba(255, 138, 168, 0.38);
    }

    .stop:hover:not(:disabled),
    .stop:focus-visible:not(:disabled) {
      background: rgba(255, 138, 168, 0.16);
      outline: none;
    }

    button:disabled {
      cursor: not-allowed;
      opacity: 0.48;
    }

    .status {
      color: var(--muted);
      font-size: 0.78rem;
      line-height: 1.45;
      margin: 0.85rem 0 0;
      min-height: 1.15rem;
    }

    .status[data-state="playing"] { color: var(--mint); }
    .status[data-state="error"] { color: var(--rose); }

    .note {
      color: #72809b;
      font-size: 0.67rem;
      line-height: 1.42;
      margin: 0.45rem 0 0;
    }

    .hint {
      color: var(--violet-light);
      font-size: 0.7rem;
      line-height: 1.42;
      margin: 0.6rem 0 0;
    }

    [hidden] { display: none !important; }

    @media (max-width: 360px) {
      .controls { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <main class="tone-space" aria-labelledby="tones-title">
    <div class="eyebrow">Lunatick sound space</div>
    <h1 id="tones-title">Healing tones</h1>
    <p class="intro">Choose a tone, set a gentle listening level, and take a moment for yourself.</p>

    <span class="section-label">Tone presets</span>
    <div class="presets" aria-label="Tone presets">
      <button class="preset" type="button" data-frequency="174" aria-pressed="false">
        <span class="preset-name">Earth</span><span class="preset-frequency">174 Hz</span>
      </button>
      <button class="preset" type="button" data-frequency="285" aria-pressed="false">
        <span class="preset-name">Tide</span><span class="preset-frequency">285 Hz</span>
      </button>
      <button class="preset" type="button" data-frequency="432" aria-pressed="true">
        <span class="preset-name">Moon</span><span class="preset-frequency">432 Hz</span>
      </button>
      <button class="preset" type="button" data-frequency="528" aria-pressed="false">
        <span class="preset-name">Starlight</span><span class="preset-frequency">528 Hz</span>
      </button>
      <button class="preset" type="button" data-frequency="639" aria-pressed="false">
        <span class="preset-name">Heart</span><span class="preset-frequency">639 Hz</span>
      </button>
      <button class="preset" type="button" data-frequency="741" aria-pressed="false">
        <span class="preset-name">Clear</span><span class="preset-frequency">741 Hz</span>
      </button>
    </div>

    <div class="mode-toggle" role="group" aria-label="Audio mode">
      <button id="mode-standard" class="active" type="button" aria-pressed="true">Continuous tone</button>
      <button id="mode-binaural" type="button" aria-pressed="false">Binaural beats</button>
    </div>

    <div class="controls">
      <div class="control">
        <label class="section-label" for="frequency">Base frequency</label>
        <input id="frequency" type="number" min="100" max="1000" step="1" value="432" inputmode="numeric">
      </div>
      <div class="control" id="beat-control" hidden>
        <label class="section-label" for="beat">Beat frequency (Hz)</label>
        <input id="beat" type="number" min="0" max="20" step="0.01" value="7.83" inputmode="decimal">
      </div>
      <div class="control">
        <label class="section-label" for="waveform">Waveform</label>
        <select id="waveform">
          <option value="sine">Sine — pure</option>
          <option value="triangle">Triangle — warm</option>
          <option value="square">Square — hollow</option>
          <option value="sawtooth">Sawtooth — bright</option>
        </select>
      </div>
      <div class="control">
        <label class="section-label" for="volume">Listening volume</label>
        <div class="volume-line">
          <input id="volume" type="range" min="0" max="18" value="6" step="1" aria-describedby="volume-value">
          <output id="volume-value" for="volume">6%</output>
        </div>
      </div>
    </div>

    <p id="binaural-hint" class="hint" hidden>Binaural beats need headphones. Through speakers, the two tones mix into a pulsing wobble.</p>

    <div class="actions">
      <button id="start" class="action start" type="button">Start tone</button>
      <button id="stop" class="action stop" type="button" disabled>Stop tone</button>
    </div>

    <p id="status" class="status" role="status" aria-live="polite" data-state="idle">Ready — Moon is selected at 432 Hz.</p>
    <p class="note">For personal relaxation only. This feature is not medical treatment or a substitute for professional care.</p>
  </main>

  <script>
    (() => {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      const presetButtons = [...document.querySelectorAll(".preset")];
      const frequencyInput = document.getElementById("frequency");
      const beatInput = document.getElementById("beat");
      const waveform = document.getElementById("waveform");
      const volume = document.getElementById("volume");
      const volumeValue = document.getElementById("volume-value");
      const startButton = document.getElementById("start");
      const stopButton = document.getElementById("stop");
      const status = document.getElementById("status");
      const modeStandard = document.getElementById("mode-standard");
      const modeBinaural = document.getElementById("mode-binaural");
      const beatControl = document.getElementById("beat-control");
      const binauralHint = document.getElementById("binaural-hint");

      const DEFAULT_FREQUENCY = 432;
      const DEFAULT_BEAT = 7.83;

      let audioContext = null;
      // Every live voice lives here. Nothing is tracked by a shared variable,
      // so no stray oscillator can outlive a Stop or be orphaned by a fast restart.
      const voices = new Set();
      let selectedFrequency = DEFAULT_FREQUENCY;
      let beatFrequency = DEFAULT_BEAT;
      let isBinaural = false;

      function setStatus(message, state = "idle") {
        status.textContent = message;
        status.dataset.state = state;
      }

      function selectedPresetName() {
        const selected = presetButtons.find(b => b.getAttribute("aria-pressed") === "true");
        return selected ? selected.querySelector(".preset-name").textContent : "Custom";
      }

      function currentGain() {
        return Number(volume.value) / 100;
      }

      function isPlaying() {
        return voices.size > 0;
      }

      function setPlayingUI(playing) {
        startButton.disabled = playing;
        stopButton.disabled = !playing;
      }

      // Pitch a voice should hold, based on its role.
      function targetFrequency(voice) {
        return voice.role === "right" ? selectedFrequency + beatFrequency : selectedFrequency;
      }

      function describe() {
        if (isBinaural) {
          return `Binaural: ${selectedPresetName()} (${selectedFrequency} Hz + ${beatFrequency} Hz beat)`;
        }
        return `Playing ${selectedPresetName()} at ${selectedFrequency} Hz.`;
      }

      // Fade out and release every live voice. Synchronous: references are
      // dropped immediately, so a rapid Start after Stop cannot race it.
      function stopAll() {
        if (!audioContext) {
          voices.clear();
          return;
        }
        const now = audioContext.currentTime;
        for (const voice of voices) {
          const g = voice.gain.gain;
          g.cancelScheduledValues(now);
          g.setValueAtTime(g.value, now);
          g.linearRampToValueAtTime(0, now + 0.08);
          try { voice.osc.stop(now + 0.09); } catch (_) {}
        }
        voices.clear();
        setPlayingUI(false);
      }

      function makeVoice(role, pan) {
        const osc = audioContext.createOscillator();
        const gain = audioContext.createGain();
        const voice = { role, osc, gain, panner: null };

        osc.type = waveform.value;
        osc.frequency.setValueAtTime(targetFrequency(voice), audioContext.currentTime);

        gain.gain.setValueAtTime(0, audioContext.currentTime);
        gain.gain.linearRampToValueAtTime(currentGain(), audioContext.currentTime + 0.12);

        osc.connect(gain);
        if (pan !== null) {
          voice.panner = audioContext.createStereoPanner();
          voice.panner.pan.value = pan;
          gain.connect(voice.panner);
          voice.panner.connect(audioContext.destination);
        } else {
          gain.connect(audioContext.destination);
        }

        osc.onended = () => voices.delete(voice);
        voices.add(voice);
        osc.start();
        return voice;
      }

      async function startTone() {
        if (!AudioContextClass) {
          setStatus("This browser does not support the Web Audio API.", "error");
          return;
        }
        try {
          if (!audioContext || audioContext.state === "closed") {
            audioContext = new AudioContextClass();
          }
          if (audioContext.state === "suspended") {
            await audioContext.resume();
          }

          // Clear anything already sounding before building the new pair.
          stopAll();

          if (isBinaural) {
            makeVoice("left", -1);
            makeVoice("right", 1);
          } else {
            makeVoice("mono", null);
          }

          setPlayingUI(true);
          setStatus(describe(), "playing");
        } catch (error) {
          console.error("Unable to start tone", error);
          stopAll();
          setStatus("The tone could not start. Check browser audio permissions and try again.", "error");
        }
      }

      // Apply a pitch change to every live voice, not just one.
      function retune() {
        if (!audioContext) return;
        const now = audioContext.currentTime;
        for (const voice of voices) {
          voice.osc.frequency.cancelScheduledValues(now);
          voice.osc.frequency.setTargetAtTime(targetFrequency(voice), now, 0.03);
        }
      }

      function setMode(binaural) {
        isBinaural = binaural;
        modeStandard.classList.toggle("active", !binaural);
        modeBinaural.classList.toggle("active", binaural);
        modeStandard.setAttribute("aria-pressed", String(!binaural));
        modeBinaural.setAttribute("aria-pressed", String(binaural));
        beatControl.hidden = !binaural;
        binauralHint.hidden = !binaural;
        if (isPlaying()) stopAll();
        setStatus(binaural
          ? `Binaural mode. Beat set to ${beatFrequency} Hz. Use headphones.`
          : "Continuous tone mode. Select a frequency.");
      }

      presetButtons.forEach(button => {
        button.addEventListener("click", () => {
          selectedFrequency = Number(button.dataset.frequency);
          frequencyInput.value = selectedFrequency;
          presetButtons.forEach(item => item.setAttribute("aria-pressed", String(item === button)));
          retune();
          setStatus(isPlaying() ? describe() : `Ready — ${selectedPresetName()} is selected at ${selectedFrequency} Hz.`,
                    isPlaying() ? "playing" : "idle");
        });
      });

      modeStandard.addEventListener("click", () => setMode(false));
      modeBinaural.addEventListener("click", () => setMode(true));

      frequencyInput.addEventListener("change", () => {
        const raw = Number(frequencyInput.value);
        selectedFrequency = Math.min(1000, Math.max(100, Number.isFinite(raw) ? raw : DEFAULT_FREQUENCY));
        frequencyInput.value = selectedFrequency;
        presetButtons.forEach(item => item.setAttribute("aria-pressed", "false"));
        retune();
        setStatus(isPlaying() ? describe() : `Ready — ${selectedFrequency} Hz selected.`,
                  isPlaying() ? "playing" : "idle");
      });

      beatInput.addEventListener("change", () => {
        const raw = Number(beatInput.value);
        beatFrequency = Math.min(20, Math.max(0, Number.isFinite(raw) ? raw : DEFAULT_BEAT));
        beatInput.value = beatFrequency;
        retune();
        setStatus(isPlaying() ? describe() : `Binaural mode ready. Beat set to ${beatFrequency} Hz.`,
                  isPlaying() ? "playing" : "idle");
      });

      waveform.addEventListener("change", () => {
        for (const voice of voices) voice.osc.type = waveform.value;
      });

      volume.addEventListener("input", () => {
        volumeValue.textContent = `${volume.value}%`;
        if (!audioContext) return;
        const now = audioContext.currentTime;
        for (const voice of voices) {
          voice.gain.gain.cancelScheduledValues(now);
          voice.gain.gain.setTargetAtTime(currentGain(), now, 0.025);
        }
      });

      startButton.addEventListener("click", startTone);
      stopButton.addEventListener("click", () => {
        stopAll();
        setStatus("Tone stopped. Ready when you are.");
      });

      window.addEventListener("pagehide", () => {
        stopAll();
        if (audioContext && audioContext.state !== "closed") {
          audioContext.close();
        }
      });

      // Initial state.
      setMode(false);
      setPlayingUI(false);
    })();
  </script>
</body>
</html>
"""


def render_healing_tones() -> None:
    """Render the embedded, client-side tone generator."""
    components.html(TONE_GENERATOR_HTML, height=720, scrolling=False)