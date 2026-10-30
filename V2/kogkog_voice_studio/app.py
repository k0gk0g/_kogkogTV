import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from openai import OpenAI

BASE = Path(__file__).resolve().parent
OUT = BASE / 'outputs'
OUT.mkdir(exist_ok=True)
MAX_REQUEST_BYTES = 250_000
MAX_TEXT = 50_000
PROMPT = ("Speak in natural Filipino Tagalog with a youthful, feminine voice and an excited, curious, playful young-teen anime-fan personality. "
          "Narrate as though eagerly sharing a fascinating anime discovery with friends. Be lively, bright, expressive, warm, slightly cheeky and cinematic. "
          "Use varied pacing, playful suspense, punchy questions, believable surprise, and natural pauses. "
          "Pronounce Tagalog words naturally and Japanese character names carefully. Do not sound formal, sleepy, robotic, babyish, or shout constantly. "
          "Handle emotional and serious moments with genuine sensitivity. Deliver the final joke with a light, witty smile.")


def load_env():
    env_file = BASE / '.env'
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        if k.strip() in ('OPENAI_API_KEY', 'OPENAI_TTS_MODEL'):
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def chunks(text, limit=3000):
    # Split on sentence boundaries, falling back to words for unusually long sentences.
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    result, buf = [], ''
    for sentence in sentences:
        if len(sentence) > limit:
            words = sentence.split()
            for word in words:
                if len(buf) + len(word) + 1 > limit and buf:
                    result.append(buf)
                    buf = ''
                if len(word) > limit:
                    raise ValueError('One word exceeds the speech input limit.')
                buf = (buf + ' ' + word).strip()
            continue
        if len(buf) + len(sentence) + 1 > limit and buf:
            result.append(buf)
            buf = ''
        buf = (buf + ' ' + sentence).strip()
    if buf:
        result.append(buf)
    return result


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, data):
        body = json.dumps(data).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/':
            body = (BASE / 'index.html').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
        elif path.startswith('/audio/'):
            filename = path.removeprefix('/audio/')
            if not re.fullmatch(r'kogkog_[a-f0-9]{12}\.mp3', filename):
                self.send_error(404)
                return
            file = OUT / filename
            if not file.exists():
                self.send_error(404)
                return
            body = file.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'audio/mpeg')
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        elif path == '/health':
            self.send_json(200, {'key_configured': bool(os.getenv('OPENAI_API_KEY')), 'ffmpeg': bool(shutil.which('ffmpeg'))})
            return
        else:
            self.send_error(404)
            return
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != '/generate':
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_REQUEST_BYTES:
                return self.send_json(413, {'error': 'Request is too large.'})
            data = json.loads(self.rfile.read(length))
            text = str(data.get('text', '')).strip()
            voice = str(data.get('voice', 'coral'))
            speed = float(data.get('speed', 1.0))
            instructions = str(data.get('instructions', PROMPT)).strip()
            pitch = float(data.get('pitch', 0))
            if not text or len(text) > MAX_TEXT:
                return self.send_json(400, {'error': 'Enter a script of up to 50,000 characters.'})
            if voice not in {'coral', 'nova', 'shimmer', 'sage', 'alloy', 'ash', 'ballad', 'echo', 'fable', 'onyx', 'verse'}:
                return self.send_json(400, {'error': 'Invalid voice.'})
            if not 0.75 <= speed <= 1.25 or len(instructions) > 3000 or not -4 <= pitch <= 12:
                return self.send_json(400, {'error': 'Invalid speed or instructions length.'})
            if not os.getenv('OPENAI_API_KEY'):
                return self.send_json(400, {'error': 'No API key configured. Add OPENAI_API_KEY to the .env file and restart.'})
            parts = chunks(text)
            if len(parts) > 1 and not shutil.which('ffmpeg'):
                return self.send_json(400, {'error': 'Long scripts need FFmpeg to combine audio. Install FFmpeg and restart, or shorten the script.'})
            if pitch != 0 and not shutil.which('ffmpeg'):
                return self.send_json(400, {'error': 'Pitch adjustment requires FFmpeg. Install FFmpeg, restart the studio, or set pitch to 0.'})
            client = OpenAI(timeout=120.0, max_retries=2)
            name = f'kogkog_{uuid.uuid4().hex[:12]}.mp3'
            dest = OUT / name
            with tempfile.TemporaryDirectory() as temp:
                paths = []
                for i, part in enumerate(parts):
                    p = Path(temp) / f'part_{i:03d}.mp3'
                    with client.audio.speech.with_streaming_response.create(
                        model=os.getenv('OPENAI_TTS_MODEL', 'gpt-4o-mini-tts'),
                        voice=voice,
                        input=part,
                        instructions=instructions,
                        speed=speed,
                        response_format='mp3',
                    ) as response:
                        response.stream_to_file(p)
                    paths.append(p)
                if len(paths) == 1:
                    shutil.copyfile(paths[0], dest)
                else:
                    # Re-encode concatenated MP3 segments to produce one valid continuous file.
                    manifest = Path(temp) / 'files.txt'
                    manifest.write_text(''.join(f"file '{p.as_posix()}'\n" for p in paths), encoding='utf-8')
                    run = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(manifest), '-c:a', 'libmp3lame', '-q:a', '3', str(dest)], capture_output=True, text=True)
                    if run.returncode != 0:
                        raise RuntimeError('FFmpeg could not combine audio: ' + run.stderr[-400:])
            original_name = None
            if pitch != 0:
                original_name = name.replace('.mp3', '_original.mp3')
                shutil.copyfile(dest, OUT / original_name)
                # Shift pitch while compensating tempo so spoken duration stays approximately constant.
                # atempo compensates the speed-up from changing sample rate.
                factor = 2 ** (pitch / 12)
                with tempfile.TemporaryDirectory() as pitch_tmp:
                    processed = Path(pitch_tmp) / 'pitched.mp3'
                    filters = f'aresample=44100,asetrate={44100*factor:.6f},aresample=44100,atempo={1/factor:.9f}'
                    run = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(dest), '-af', filters, '-c:a', 'libmp3lame', '-q:a', '3', str(processed)], capture_output=True, text=True)
                    if run.returncode != 0:
                        raise RuntimeError('Pitch processing failed: ' + run.stderr[-400:])
                    shutil.copyfile(processed, dest)
            self.send_json(200, {'url': '/audio/' + name, 'filename': name, 'segments': len(parts), 'pitch': pitch, 'original_url': '/audio/' + original_name if original_name else None})
        except Exception as exc:
            # Do not echo potentially sensitive API error contents to the browser.
            print(f'Generation failed: {type(exc).__name__}: {exc}')
            self.send_json(500, {'error': 'Audio generation failed. Check the terminal for details, API credits, model access, and internet connectivity.'})

    def log_message(self, fmt, *args):
        if self.path != '/health':
            super().log_message(fmt, *args)


if __name__ == '__main__':
    load_env()
    print('KogKog Voice Studio: http://127.0.0.1:8765')
    print('API key:', 'configured' if os.getenv('OPENAI_API_KEY') else 'MISSING (set in .env)')
    ThreadingHTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
