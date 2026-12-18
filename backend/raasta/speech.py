"""Papa's voice in (Transcribe), Saathi's voice out (Polly -> S3), and presigned audio URLs. Owner: Chaithanya.

Audio in is always 16-bit mono PCM WAV: Transcribe streaming cannot read the WebM that browsers record,
and Twilio both records and plays WAV.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import wave

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

MAX_SECONDS = 15
MAX_WAV_BYTES = 48000 * 2 * MAX_SECONDS + 4096
URL_TTL_S = 900
_STT_TIMEOUT_S = 12
_CHUNK_BYTES = 8192
_AWS = Config(connect_timeout=3, read_timeout=6, retries={"total_max_attempts": 2})


class InvalidAudio(ValueError):
    """The recording is not a short 16-bit mono PCM WAV."""


def _region() -> str:
    return os.environ.get("AWS_REGION", "ap-south-1")


def _bucket() -> str:
    return os.environ["AUDIO_BUCKET"]


def _s3():
    # The regional endpoint matters: global-endpoint URLs redirect, which breaks browser uploads.
    region = _region()
    config = _AWS.merge(Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
    return boto3.client("s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com", config=config)


def url(key: str) -> str:
    return _s3().generate_presigned_url("get_object", Params={"Bucket": _bucket(), "Key": key}, ExpiresIn=URL_TTL_S)


def greeting_key(elder_id: str) -> str:
    return f"greetings/{elder_id}/daughter.wav"


def has_greeting(elder_id: str) -> bool:
    return _exists(greeting_key(elder_id))


def _exists(key: str) -> bool:
    try:
        _s3().head_object(Bucket=_bucket(), Key=key)
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return False
        raise
    return True


def greeting_upload_url(elder_id: str) -> str:
    """The browser must PUT with Content-Type: audio/wav, which is part of the signature."""
    params = {"Bucket": _bucket(), "Key": greeting_key(elder_id), "ContentType": "audio/wav"}
    return _s3().generate_presigned_url("put_object", Params=params, ExpiresIn=URL_TTL_S)


def read_question(elder_id: str, key: str) -> bytes:
    """Read a recorded question, only from this elder's own folder."""
    if not key.startswith(f"questions/{elder_id}/"):
        raise InvalidAudio("audio_s3_key is outside this elder's recordings")
    try:
        body = _s3().get_object(Bucket=_bucket(), Key=key)["Body"]
    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchKey":
            raise InvalidAudio("recording not found") from e
        raise
    return body.read(MAX_WAV_BYTES + 1)


def say(text: str) -> str:
    """Speak Hindi/Hinglish with Polly and return the S3 key. The same words are synthesized only once."""
    voice = os.environ.get("POLLY_VOICE", "Kajal")
    key = f"saathi/{hashlib.sha256(f'{voice}|{text}'.encode()).hexdigest()}.mp3"
    if _exists(key):
        return key
    polly = boto3.client("polly", region_name=_region(), config=_AWS)
    audio = polly.synthesize_speech(
        Text=text, VoiceId=voice, Engine="neural", LanguageCode="hi-IN", OutputFormat="mp3"
    )["AudioStream"].read()
    _s3().put_object(Bucket=_bucket(), Key=key, Body=audio, ContentType="audio/mpeg")
    return key


def _pcm(wav: bytes) -> tuple[bytes, int]:
    if len(wav) > MAX_WAV_BYTES:
        raise InvalidAudio("recording is too long")
    try:
        with wave.open(io.BytesIO(wav)) as w:
            rate, frames = w.getframerate(), w.readframes(w.getnframes())
            supported = w.getnchannels() == 1 and w.getsampwidth() == 2 and 8000 <= rate <= 48000
    except (wave.Error, EOFError) as e:
        raise InvalidAudio("recording is not a PCM WAV") from e
    if not supported:
        raise InvalidAudio("recording must be 16-bit mono WAV, 8-48 kHz")
    if not frames:
        raise InvalidAudio("recording is empty")
    if len(frames) > rate * 2 * MAX_SECONDS:
        raise InvalidAudio("recording is too long")
    return frames, rate


async def _stream(pcm: bytes, rate: int) -> str:
    from amazon_transcribe.client import TranscribeStreamingClient
    from amazon_transcribe.handlers import TranscriptResultStreamHandler

    stream = await TranscribeStreamingClient(region=_region()).start_stream_transcription(
        language_code=os.environ.get("TRANSCRIBE_LANG", "hi-IN"), media_sample_rate_hz=rate, media_encoding="pcm"
    )
    final: list[str] = []

    class Handler(TranscriptResultStreamHandler):
        async def handle_transcript_event(self, transcript_event):
            final.extend(
                r.alternatives[0].transcript
                for r in transcript_event.transcript.results
                if not r.is_partial and r.alternatives
            )

    async def send():
        for i in range(0, len(pcm), _CHUNK_BYTES):
            await stream.input_stream.send_audio_event(audio_chunk=pcm[i : i + _CHUNK_BYTES])
        await stream.input_stream.end_stream()

    await asyncio.gather(send(), Handler(stream.output_stream).handle_events())
    return " ".join(final).strip()


def transcribe(wav: bytes) -> str:
    """Hindi speech to text. Returns "" when nothing was said. Call from a worker thread, not an event loop."""
    pcm, rate = _pcm(wav)
    return asyncio.run(asyncio.wait_for(_stream(pcm, rate), _STT_TIMEOUT_S))
