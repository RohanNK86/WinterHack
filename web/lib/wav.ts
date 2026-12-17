"use client";

// Records the microphone as 16-bit mono PCM WAV at 16 kHz. Amazon Transcribe cannot read the
// WebM/Opus that MediaRecorder gives, so we capture raw samples and write the WAV ourselves
// (CONTRACT.md: 16-bit mono PCM WAV, 8–48 kHz, <= 15 s).

// The API rejects anything over 15 s, so stop a little early and trim exactly.
export const MAX_SECONDS = 14.5;
const TARGET_RATE = 16000;

export interface Recording {
  stop: () => Promise<Blob>;
  cancel: () => void;
}

export async function startRecording(onAutoStop?: (wav: Blob) => void, maxSeconds = MAX_SECONDS): Promise<Recording> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser cannot record audio.");
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  const ctx = new AudioContext();
  const source = ctx.createMediaStreamSource(stream);
  // ScriptProcessor is deprecated but universally available and needs no worklet file.
  const proc = ctx.createScriptProcessor(4096, 1, 1);
  const chunks: Float32Array[] = [];
  let total = 0;
  const maxSamples = maxSeconds * ctx.sampleRate;
  let done = false;
  let resolveStop: ((b: Blob) => void) | null = null;

  const finish = () => {
    if (done) return null;
    done = true;
    proc.disconnect();
    source.disconnect();
    stream.getTracks().forEach((t) => t.stop());
    const rate = ctx.sampleRate;
    void ctx.close();
    const keep = Math.min(total, Math.floor(maxSeconds * rate));
    const merged = new Float32Array(keep);
    let o = 0;
    for (const c of chunks) {
      if (o >= keep) break;
      const part = c.subarray(0, keep - o);
      merged.set(part, o);
      o += part.length;
    }
    return encodeWav(downsample(merged, rate, TARGET_RATE), TARGET_RATE);
  };

  proc.onaudioprocess = (e) => {
    if (done) return;
    const input = e.inputBuffer.getChannelData(0);
    chunks.push(new Float32Array(input));
    total += input.length;
    if (total >= maxSamples) {
      const wav = finish();
      if (wav) {
        if (resolveStop) resolveStop(wav);
        else onAutoStop?.(wav);
      }
    }
  };
  source.connect(proc);
  proc.connect(ctx.destination);

  return {
    stop: () =>
      new Promise<Blob>((resolve) => {
        const wav = finish();
        if (wav) resolve(wav);
        else resolveStop = resolve;
      }),
    cancel: () => {
      finish();
    },
  };
}

function downsample(input: Float32Array, from: number, to: number): Float32Array {
  if (to >= from) return input;
  const ratio = from / to;
  const out = new Float32Array(Math.floor(input.length / ratio));
  for (let i = 0; i < out.length; i++) {
    // Average the source samples that fall into this output sample (simple low-pass).
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = start; j < end; j++) sum += input[j];
    out[i] = sum / Math.max(1, end - start);
  }
  return out;
}

export function encodeWav(samples: Float32Array, rate: number): Blob {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buf);
  const str = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF");
  v.setUint32(4, 36 + samples.length * 2, true);
  str(8, "WAVE");
  str(12, "fmt ");
  v.setUint32(16, 16, true); // PCM chunk size
  v.setUint16(20, 1, true); // PCM
  v.setUint16(22, 1, true); // mono
  v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); // byte rate
  v.setUint16(32, 2, true); // block align
  v.setUint16(34, 16, true); // bits per sample
  str(36, "data");
  v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

export async function blobToBase64(b: Blob): Promise<string> {
  const bytes = new Uint8Array(await b.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
