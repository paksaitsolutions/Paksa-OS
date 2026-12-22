#!/usr/bin/python3
"""Paksa AI desktop assistant — OpenAI Responses API client for Paksa OS."""
import base64
import json
import mimetypes
import queue
import wave
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import keyring
from PyQt6.QtCore import QSettings, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QFileDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout, QWidget, QComboBox
)
import websocket

APP_NAME = 'Paksa AI'
KEYRING_SERVICE = 'paksa-os-ai'
KEYRING_USERNAME = 'openai-api-key'
DEFAULT_MODEL = 'gpt-4.1-mini'
API_URL = 'https://api.openai.com/v1/responses'
INSTRUCTIONS = (
    'You are Paksa AI, the helpful desktop assistant included with Paksa OS. '
    'Be accurate, clear, and concise. Do not claim to have performed operating-system '
    'actions unless an explicitly authorized tool has actually performed them.'
)


def secure_keyring():
    backend = keyring.get_keyring()
    if getattr(backend, 'priority', 0) <= 0:
        raise RuntimeError(
            'No secure desktop keyring is available. Unlock KDE Wallet or configure '
            'a Secret Service-compatible keyring, then restart Paksa AI.'
        )
    return backend


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Paksa AI settings')
        self.setMinimumWidth(440)
        self.model = QLineEdit(QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL))
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText('Paste your personal OpenAI API key')
        try:
            secure_keyring()
            self.api_key.setText(keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) or '')
        except Exception:
            self.api_key.setPlaceholderText('Unlock your desktop keyring before saving a key')
        form = QFormLayout()
        form.addRow('OpenAI model', self.model)
        form.addRow('Personal API key', self.api_key)
        note = QLabel(
            'Your API key is stored in the desktop keyring, not in a plain-text settings file. '
            'API usage is billed separately by OpenAI. Do not use a shared key.'
        )
        note.setWordWrap(True)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)

    def save_settings(self):
        model = self.model.text().strip()
        api_key = self.api_key.text().strip()
        if not model:
            raise ValueError('Enter an OpenAI model name.')
        if not api_key:
            raise ValueError('Enter your personal OpenAI API key.')
        secure_keyring()
        keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, api_key)
        settings = QSettings('PaksaIT', 'PaksaAI')
        settings.setValue('model', model)


class ResponseWorker(QThread):
    chunk_received = pyqtSignal(str)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, model, messages):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.messages = messages

    def run(self):
        payload = {
            'model': self.model,
            'instructions': INSTRUCTIONS,
            'input': self.messages,
            'store': False,
            'stream': True,
            'max_output_tokens': 2048,
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Authorization': 'Bearer ' + self.api_key,
                'Content-Type': 'application/json',
                'Accept': 'text/event-stream',
            },
            method='POST',
        )
        chunks = []
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                for raw_line in response:
                    line = raw_line.decode('utf-8', errors='replace').strip()
                    if not line or line.startswith(':') or not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        break
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    event_type = event.get('type', '')
                    if event_type == 'response.output_text.delta':
                        delta = event.get('delta', '')
                        if delta:
                            chunks.append(delta)
                            self.chunk_received.emit(delta)
                    elif event_type in ('response.failed', 'error'):
                        error = event.get('response', {}).get('error') or event.get('error') or {}
                        raise RuntimeError(error.get('message', 'The OpenAI response failed.'))
            answer = ''.join(chunks)
            if not answer:
                raise RuntimeError('The API returned no text. Check the selected model and API access.')
            self.succeeded.emit(answer)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode('utf-8', errors='replace')
            try:
                message = json.loads(detail).get('error', {}).get('message', detail)
            except json.JSONDecodeError:
                message = detail
            self.failed.emit('OpenAI API error (HTTP ' + str(exc.code) + '): ' + str(message))
        except urllib.error.URLError as exc:
            self.failed.emit('Network error: ' + str(exc.reason))
        except Exception as exc:
            self.failed.emit(str(exc))


class TranscriptionWorker(QThread):
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, audio_path):
        super().__init__()
        self.api_key = api_key
        self.audio_path = audio_path

    def run(self):
        boundary = '----PaksaAI' + os.urandom(16).hex()
        try:
            with open(self.audio_path, 'rb') as audio_file:
                audio_data = audio_file.read()
            if not audio_data or len(audio_data) > 24 * 1024 * 1024:
                raise RuntimeError('Recording is empty or exceeds the 24 MB upload limit.')
            parts = []
            for name, value in (('model', 'gpt-transcribe'), ('response_format', 'json')):
                parts.append(
                    ('--' + boundary + '\r\n'
                     + 'Content-Disposition: form-data; name="' + name + '"\r\n\r\n'
                     + value + '\r\n').encode('utf-8')
                )
            parts.append(
                ('--' + boundary + '\r\n'
                 + 'Content-Disposition: form-data; name="file"; filename="paksa-ai-recording.wav"\r\n'
                 + 'Content-Type: audio/wav\r\n\r\n').encode('utf-8')
                + audio_data + b'\r\n'
            )
            parts.append(('--' + boundary + '--\r\n').encode('utf-8'))
            request = urllib.request.Request(
                'https://api.openai.com/v1/audio/transcriptions',
                data=b''.join(parts),
                headers={
                    'Authorization': 'Bearer ' + self.api_key,
                    'Content-Type': 'multipart/form-data; boundary=' + boundary,
                },
                method='POST',
            )
            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.loads(response.read().decode('utf-8'))
            transcript = result.get('text', '').strip()
            if not transcript:
                raise RuntimeError('No speech was detected in the recording.')
            self.succeeded.emit(transcript)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode('utf-8', errors='replace')
            try:
                message = json.loads(detail).get('error', {}).get('message', detail)
            except json.JSONDecodeError:
                message = detail
            self.failed.emit('OpenAI transcription error (HTTP ' + str(exc.code) + '): ' + str(message))
        except urllib.error.URLError as exc:
            self.failed.emit('Network error: ' + str(exc.reason))
        except Exception as exc:
            self.failed.emit(str(exc))



class VoiceConversationWorker(QThread):
    succeeded = pyqtSignal(str, str, str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, audio_path, voice, history):
        super().__init__()
        self.api_key = api_key
        self.audio_path = audio_path
        self.voice = voice
        self.history = history[-20:]

    def run(self):
        connection = None
        audio_data = bytearray()
        transcript = ''
        answer_transcript = ''
        try:
            with wave.open(self.audio_path, 'rb') as source:
                if source.getnchannels() != 1 or source.getframerate() != 24000 or source.getsampwidth() != 2:
                    raise RuntimeError('Voice recording must be mono 24 kHz signed 16-bit PCM.')
                pcm = source.readframes(source.getnframes())
            if len(pcm) < 9600:
                raise RuntimeError('The recording is too short. Please speak for at least a moment.')
            connection = websocket.create_connection(
                'wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini',
                header={'Authorization': 'Bearer ' + self.api_key},
                timeout=30,
            )
            connection.settimeout(180)

            def receive_event():
                raw = connection.recv()
                if not raw:
                    raise RuntimeError('The Realtime connection closed unexpectedly.')
                event = json.loads(raw)
                if event.get('type') == 'error':
                    detail = event.get('error', {})
                    raise RuntimeError(detail.get('message', 'The Realtime API returned an error.'))
                return event

            if receive_event().get('type') != 'session.created':
                raise RuntimeError('The Realtime session did not initialize correctly.')
            connection.send(json.dumps({
                'type': 'session.update',
                'session': {
                    'type': 'realtime',
                    'instructions': INSTRUCTIONS + ' Respond naturally and concisely in the language used by the user.',
                    'output_modalities': ['audio'],
                    'audio': {
                        'input': {
                            'format': {'type': 'audio/pcm', 'rate': 24000},
                            'transcription': {'model': 'gpt-4o-mini-transcribe'},
                            'turn_detection': None,
                        },
                        'output': {
                            'format': {'type': 'audio/pcm', 'rate': 24000},
                            'voice': self.voice,
                        },
                    },
                },
            }))
            while receive_event().get('type') != 'session.updated':
                pass
            # Rehydrate recent chat context into this turn's Realtime conversation.
            # This preserves continuity even though each push-to-talk turn reconnects.
            for role, prior_text in self.history:
                if role not in ('user', 'assistant') or not prior_text:
                    continue
                connection.send(json.dumps({
                    'type': 'conversation.item.create',
                    'item': {
                        'type': 'message',
                        'role': role,
                        'content': [{'type': 'input_text' if role == 'user' else 'output_text', 'text': prior_text}],
                    },
                }))
            for offset in range(0, len(pcm), 19200):
                chunk = pcm[offset:offset + 19200]
                if len(chunk) % 2:
                    chunk = chunk[:-1]
                if chunk:
                    connection.send(json.dumps({
                        'type': 'input_audio_buffer.append',
                        'audio': base64.b64encode(chunk).decode('ascii'),
                    }))
            connection.send(json.dumps({'type': 'input_audio_buffer.commit'}))
            connection.send(json.dumps({
                'type': 'response.create',
                'response': {'output_modalities': ['audio']},
            }))
            response_complete = False
            transcript_complete = False
            while not (response_complete and transcript_complete):
                event = receive_event()
                event_type = event.get('type', '')
                if event_type == 'conversation.item.input_audio_transcription.completed':
                    transcript = event.get('transcript', '').strip()
                    transcript_complete = True
                elif event_type == 'response.output_audio_transcript.done':
                    answer_transcript = event.get('transcript', '').strip()
                elif event_type == 'response.output_text.done':
                    answer_transcript = event.get('text', '').strip() or answer_transcript
                elif event_type == 'response.output_audio.delta':
                    audio_data.extend(base64.b64decode(event.get('delta', '')))
                    if len(audio_data) > 32 * 1024 * 1024:
                        raise RuntimeError('Generated audio exceeded the 32 MB safety limit.')
                elif event_type == 'response.done':
                    response = event.get('response', {})
                    if response.get('status') != 'completed':
                        detail = response.get('status_details') or {}
                        raise RuntimeError(detail.get('error', {}).get('message', 'Voice response did not complete.'))
                    response_complete = True
            if not transcript:
                raise RuntimeError('The voice service did not return a transcript. Please try again.')
            if not audio_data:
                raise RuntimeError('The Realtime API returned no spoken response.')
            temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-voice-', suffix='.wav', delete=False)
            audio_path = temporary.name
            temporary.close()
            with wave.open(audio_path, 'wb') as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(24000)
                output.writeframes(audio_data)
            self.succeeded.emit(transcript, answer_transcript, audio_path)
        except websocket.WebSocketException as exc:
            self.failed.emit('Realtime connection error: ' + str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass



class PersistentVoiceSessionWorker(QThread):
    ready = pyqtSignal()
    turn_completed = pyqtSignal(str, str, str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, voice, history):
        super().__init__()
        self.api_key = api_key
        self.voice = voice
        self.history = history
        self.commands = queue.Queue()
        self.connection = None

    def send_turn(self, pcm):
        self.commands.put(('turn', pcm))

    def stop_session(self):
        self.commands.put(('end', None))

    def run(self):
        try:
            self.connection = websocket.create_connection(
                'wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini',
                header={'Authorization': 'Bearer ' + self.api_key},
                timeout=30,
            )
            self.connection.settimeout(0.25)

            def receive_event(timeout_seconds=30):
                deadline = time.monotonic() + timeout_seconds
                while time.monotonic() < deadline:
                    try:
                        raw = self.connection.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if not raw:
                        raise RuntimeError('The Realtime connection closed unexpectedly.')
                    event = json.loads(raw)
                    if event.get('type') == 'error':
                        detail = event.get('error', {})
                        raise RuntimeError(detail.get('message', 'The Realtime API returned an error.'))
                    return event
                raise RuntimeError('Timed out waiting for the Realtime session.')

            if receive_event().get('type') != 'session.created':
                raise RuntimeError('The Realtime session did not initialize correctly.')
            self.connection.send(json.dumps({
                'type': 'session.update',
                'session': {
                    'type': 'realtime',
                    'instructions': INSTRUCTIONS + ' Respond naturally and concisely in the language used by the user.',
                    'output_modalities': ['audio'],
                    'audio': {
                        'input': {
                            'format': {'type': 'audio/pcm', 'rate': 24000},
                            'transcription': {'model': 'gpt-4o-mini-transcribe'},
                            'turn_detection': None,
                        },
                        'output': {
                            'format': {'type': 'audio/pcm', 'rate': 24000},
                            'voice': self.voice,
                        },
                    },
                },
            }))
            while receive_event().get('type') != 'session.updated':
                pass
            for role, prior_text in self.history:
                if role not in ('user', 'assistant') or not prior_text:
                    continue
                self.connection.send(json.dumps({
                    'type': 'conversation.item.create',
                    'item': {
                        'type': 'message',
                        'role': role,
                        'content': [{'type': 'input_text' if role == 'user' else 'output_text', 'text': prior_text}],
                    },
                }))
            self.ready.emit()

            while True:
                try:
                    command, payload = self.commands.get(timeout=0.2)
                except queue.Empty:
                    continue
                if command == 'end':
                    break
                if command != 'turn':
                    continue
                pcm = payload
                if not pcm or len(pcm) < 9600:
                    self.failed.emit('The recording is too short. Please speak for at least a moment.')
                    continue
                audio_data = bytearray()
                transcript = ''
                answer_transcript = ''
                transcript_complete = False
                response_complete = False
                for offset in range(0, len(pcm), 19200):
                    chunk = pcm[offset:offset + 19200]
                    if len(chunk) % 2:
                        chunk = chunk[:-1]
                    if chunk:
                        self.connection.send(json.dumps({
                            'type': 'input_audio_buffer.append',
                            'audio': base64.b64encode(chunk).decode('ascii'),
                        }))
                self.connection.send(json.dumps({'type': 'input_audio_buffer.commit'}))
                self.connection.send(json.dumps({
                    'type': 'response.create',
                    'response': {'output_modalities': ['audio']},
                }))
                deadline = time.monotonic() + 180
                while not (response_complete and transcript_complete):
                    try:
                        command, unused = self.commands.get_nowait()
                        if command == 'end':
                            return
                    except queue.Empty:
                        pass
                    if time.monotonic() > deadline:
                        raise RuntimeError('Timed out waiting for the voice response.')
                    try:
                        event = self.connection.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if not event:
                        raise RuntimeError('The Realtime connection closed unexpectedly.')
                    event = json.loads(event)
                    event_type = event.get('type', '')
                    if event_type == 'error':
                        detail = event.get('error', {})
                        raise RuntimeError(detail.get('message', 'The Realtime API returned an error.'))
                    if event_type == 'conversation.item.input_audio_transcription.completed':
                        transcript = event.get('transcript', '').strip()
                        transcript_complete = True
                    elif event_type == 'response.output_audio_transcript.done':
                        answer_transcript = event.get('transcript', '').strip()
                    elif event_type == 'response.output_audio.delta':
                        audio_data.extend(base64.b64decode(event.get('delta', '')))
                        if len(audio_data) > 32 * 1024 * 1024:
                            raise RuntimeError('Generated audio exceeded the 32 MB safety limit.')
                    elif event_type == 'response.done':
                        response = event.get('response', {})
                        if response.get('status') != 'completed':
                            detail = response.get('status_details') or {}
                            raise RuntimeError(detail.get('error', {}).get('message', 'Voice response did not complete.'))
                        response_complete = True
                if not transcript or not audio_data:
                    raise RuntimeError('Realtime returned an incomplete voice turn. Please try again.')
                temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-voice-', suffix='.wav', delete=False)
                audio_path = temporary.name
                temporary.close()
                with wave.open(audio_path, 'wb') as output:
                    output.setnchannels(1)
                    output.setsampwidth(2)
                    output.setframerate(24000)
                    output.writeframes(audio_data)
                self.turn_completed.emit(transcript, answer_transcript, audio_path)
        except websocket.WebSocketException as exc:
            self.failed.emit('Realtime connection error: ' + str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if self.connection is not None:
                try:
                    self.connection.close()
                except Exception:
                    pass


class SpeechWorker(QThread):
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, text, voice):
        super().__init__()
        self.api_key = api_key
        self.text = text
        self.voice = voice

    def run(self):
        connection = None
        audio_data = bytearray()
        try:
            connection = websocket.create_connection(
                'wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini',
                header={'Authorization': 'Bearer ' + self.api_key},
                timeout=30,
            )
            connection.settimeout(180)

            def receive_event():
                raw = connection.recv()
                if not raw:
                    raise RuntimeError('The Realtime connection closed unexpectedly.')
                event = json.loads(raw)
                if event.get('type') == 'error':
                    detail = event.get('error', {})
                    raise RuntimeError(detail.get('message', 'The Realtime API returned an error.'))
                return event

            first = receive_event()
            if first.get('type') != 'session.created':
                raise RuntimeError('The Realtime session did not initialize correctly.')
            connection.send(json.dumps({
                'type': 'session.update',
                'session': {
                    'type': 'realtime',
                    'output_modalities': ['audio'],
                    'instructions': 'Speak the supplied text exactly as written. Preserve its language, pronunciation, and meaning. Do not add commentary. The audio is an AI-generated voice.',
                    'audio': {
                        'output': {
                            'format': {'type': 'audio/pcm', 'rate': 24000},
                            'voice': self.voice,
                        }
                    },
                },
            }))
            while True:
                event = receive_event()
                if event.get('type') == 'session.updated':
                    break

            connection.send(json.dumps({
                'type': 'conversation.item.create',
                'item': {
                    'type': 'message',
                    'role': 'user',
                    'content': [{'type': 'input_text', 'text': self.text}],
                },
            }))
            connection.send(json.dumps({
                'type': 'response.create',
                'response': {'output_modalities': ['audio']},
            }))
            while True:
                event = receive_event()
                if event.get('type') == 'response.output_audio.delta':
                    audio_data.extend(base64.b64decode(event.get('delta', '')))
                    if len(audio_data) > 32 * 1024 * 1024:
                        raise RuntimeError('Generated audio exceeded the 32 MB safety limit.')
                elif event.get('type') == 'response.done':
                    response = event.get('response', {})
                    if response.get('status') != 'completed':
                        detail = response.get('status_details') or {}
                        raise RuntimeError(detail.get('error', {}).get('message', 'Speech generation did not complete.'))
                    break
            if not audio_data:
                raise RuntimeError('The Realtime API returned no audio.')
            temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-speech-', suffix='.wav', delete=False)
            audio_path = temporary.name
            temporary.close()
            with wave.open(audio_path, 'wb') as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(24000)
                output.writeframes(audio_data)
            self.succeeded.emit(audio_path)
        except websocket.WebSocketException as exc:
            self.failed.emit('Realtime connection error: ' + str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass



class PromptEdit(QPlainTextEdit):
    sendRequested = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.sendRequested.emit()
            return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Paksa AI')
        self.resize(900, 680)
        self.messages = []
        self.worker = None
        self.transcription_worker = None
        self.recorder = None
        self.recording_path = None
        self.speech_worker = None
        self.voice_conversation_worker = None
        self.voice_conversation_mode = False
        self.voice_session_worker = None
        self.voice_session_active = False
        self.speech_path = None
        self.playback_process = None
        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(250)
        self.playback_timer.timeout.connect(self.check_playback)
        self.transcript = QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlaceholderText('Your conversation will appear here. Chats are not saved by Paksa AI.')
        self.prompt = PromptEdit()
        self.prompt.setPlaceholderText('Message Paksa AI… (Ctrl+Enter to send)')
        self.prompt.setMaximumHeight(110)
        self.send_button = QPushButton('Send')
        self.send_button.clicked.connect(self.send_message)
        self.settings_button = QPushButton('Settings')
        self.settings_button.clicked.connect(self.open_settings)
        self.new_chat_button = QPushButton('New chat')
        self.new_chat_button.clicked.connect(self.new_chat)
        self.export_button = QPushButton('Export chat')
        self.export_button.clicked.connect(self.export_chat)
        self.image_button = QPushButton('Attach image')
        self.image_button.clicked.connect(self.attach_image)
        self.pdf_button = QPushButton('Attach PDF')
        self.pdf_button.clicked.connect(self.attach_pdf)
        self.voice_button = QPushButton('Record voice')
        self.voice_button.setToolTip('Record speech, transcribe it, then review the text before sending.')
        self.voice_button.clicked.connect(self.toggle_voice_input)
        self.conversation_voice_button = QPushButton('Voice conversation')
        self.conversation_voice_button.setToolTip('Record a voice turn, send it to the Realtime API, and receive a spoken answer. Recording is started and stopped manually.')
        self.conversation_voice_button.clicked.connect(self.toggle_voice_conversation)
        self.end_voice_session_button = QPushButton('End voice session')
        self.end_voice_session_button.setEnabled(False)
        self.end_voice_session_button.clicked.connect(self.end_voice_session)
        self.read_aloud_button = QPushButton('Read aloud')
        self.read_aloud_button.setToolTip('Generate and play an AI-generated spoken version of the latest Paksa AI response.')
        self.read_aloud_button.clicked.connect(self.read_aloud)
        self.stop_audio_button = QPushButton('Stop audio')
        self.stop_audio_button.setEnabled(False)
        self.stop_audio_button.clicked.connect(self.stop_audio)
        self.voice_selector = QComboBox()
        self.voice_selector.addItems(['marin', 'cedar', 'alloy', 'ash', 'ballad', 'coral', 'echo', 'sage', 'shimmer', 'verse'])
        self.voice_selector.setCurrentText(QSettings('PaksaIT', 'PaksaAI').value('tts_voice', 'marin'))
        self.voice_selector.currentTextChanged.connect(lambda value: QSettings('PaksaIT', 'PaksaAI').setValue('tts_voice', value))
        self.pending_attachments = []
        self.status = QLabel('Ready')
        top = QHBoxLayout()
        top.addWidget(QLabel('<b>Paksa AI</b>'))
        top.addStretch(1)
        top.addWidget(self.new_chat_button)
        top.addWidget(self.export_button)
        top.addWidget(self.settings_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.image_button)
        bottom.addWidget(self.pdf_button)
        bottom.addWidget(self.voice_button)
        bottom.addWidget(self.conversation_voice_button)
        bottom.addWidget(self.end_voice_session_button)
        bottom.addWidget(self.read_aloud_button)
        bottom.addWidget(self.voice_selector)
        bottom.addWidget(self.stop_audio_button)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.send_button)
        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(self.transcript, 1)
        layout.addWidget(self.prompt)
        layout.addLayout(bottom)
        root = QWidget()
        root.setLayout(layout)
        self.setCentralWidget(root)
        self.prompt.sendRequested.connect(self.send_message)
        self.append('Paksa AI', 'Welcome. Add your personal OpenAI API key in Settings to begin.')

    def append(self, speaker, text):
        self.transcript.appendPlainText(speaker + '\n' + text + '\n')

    def open_settings(self):
        dialog = SettingsDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                dialog.save_settings()
                self.status.setText('Settings saved securely')
            except Exception as exc:
                QMessageBox.critical(self, 'Could not save settings', str(exc))

    def new_chat(self):
        self.messages.clear()
        self.transcript.clear()
        self.append('Paksa AI', 'New conversation started. This conversation is kept in memory only.')

    def export_chat(self):
        if not self.messages:
            QMessageBox.information(self, 'Nothing to export', 'Send a message before exporting a conversation.')
            return
        path, selected_filter = QFileDialog.getSaveFileName(
            self,
            'Export Paksa AI conversation',
            'paksa-ai-conversation.json',
            'JSON conversation (*.json);;Markdown conversation (*.md)',
        )
        if not path:
            return
        try:
            if path.lower().endswith('.md') or 'Markdown' in selected_filter:
                if not path.lower().endswith('.md'):
                    path += '.md'
                content = '# Paksa AI conversation\n\n'
                for item in self.messages:
                    role = 'You' if item.get('role') == 'user' else 'Paksa AI'
                    body = item.get('content', '')
                    if isinstance(body, list):
                        body = '\n'.join('[Image attachment]' if part.get('type') == 'input_image' else part.get('text', '') for part in body)
                    content += '## ' + role + '\n\n' + body + '\n\n'
                with open(path, 'w', encoding='utf-8') as output:
                    output.write(content)
            else:
                if not path.lower().endswith('.json'):
                    path += '.json'
                payload = {
                    'format': 'paksa-ai-conversation',
                    'version': 1,
                    'model': QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL),
                    'messages': self.messages,
                }
                with open(path, 'w', encoding='utf-8') as output:
                    json.dump(payload, output, ensure_ascii=False, indent=2)
                    output.write('\n')
            QMessageBox.information(self, 'Conversation exported', 'Saved conversation to:\n' + path)
        except OSError as exc:
            QMessageBox.critical(self, 'Export failed', str(exc))

    def attach_image(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Attach an image', '', 'Images (*.png *.jpg *.jpeg *.webp *.gif)')
        if not path:
            return
        try:
            if os.path.getsize(path) > 12 * 1024 * 1024:
                raise ValueError('Please choose an image smaller than 12 MB.')
            mime_type, _ = mimetypes.guess_type(path)
            if mime_type not in ('image/png', 'image/jpeg', 'image/webp', 'image/gif'):
                raise ValueError('Choose a PNG, JPEG, WEBP, or GIF image.')
            with open(path, 'rb') as source:
                encoded = base64.b64encode(source.read()).decode('ascii')
            self.pending_attachments.append({'type': 'input_image', 'image_url': 'data:' + mime_type + ';base64,' + encoded, 'detail': 'auto'})
            self.status.setText('Image attached: ' + os.path.basename(path))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Could not attach image', str(exc))

    def attach_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Attach a PDF document', '', 'PDF documents (*.pdf)')
        if not path:
            return
        try:
            if os.path.getsize(path) > 15 * 1024 * 1024:
                raise ValueError('Please choose a PDF smaller than 15 MB.')
            from pypdf import PdfReader
            reader = PdfReader(path)
            if reader.is_encrypted:
                raise ValueError('Encrypted PDFs are not supported. Save an unlocked copy first.')
            if len(reader.pages) > 100:
                raise ValueError('This version supports PDFs up to 100 pages.')
            text_parts = []
            total_chars = 0
            for page_number, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ''
                if page_text:
                    piece = '\n[Page ' + str(page_number) + ']\n' + page_text
                    total_chars += len(piece)
                    if total_chars > 120000:
                        raise ValueError('Extracted PDF text exceeds 120,000 characters. Split the document.')
                    text_parts.append(piece)
            if not text_parts:
                raise ValueError('No selectable text was found. Scanned PDFs need OCR, not included yet.')
            self.pending_attachments.append({'type': 'input_text', 'text': 'The user attached PDF ' + os.path.basename(path) + '. Analyze it as context for the next question.\n' + ''.join(text_parts)})
            self.status.setText('PDF attached: ' + os.path.basename(path))
        except Exception as exc:
            QMessageBox.warning(self, 'Could not attach PDF', str(exc))



    def read_aloud(self):
        if self.speech_worker and self.speech_worker.isRunning():
            return
        if not self.messages or self.messages[-1].get('role') != 'assistant':
            QMessageBox.information(self, 'No response to read', 'Ask Paksa AI a question first.')
            return
        answer = self.messages[-1].get('content', '').strip()
        if not answer:
            return
        try:
            secure_keyring()
            api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception as exc:
            QMessageBox.warning(self, 'Secure keyring unavailable', str(exc))
            return
        if not api_key:
            QMessageBox.information(self, 'API key required', 'Add your personal OpenAI API key in Settings before using voice output.')
            self.open_settings()
            return
        self.stop_audio()
        self.read_aloud_button.setEnabled(False)
        self.status.setText('Generating AI voice…')
        voice = self.voice_selector.currentText()
        self.speech_worker = SpeechWorker(api_key, answer, voice)
        self.speech_worker.succeeded.connect(self.on_speech_ready)
        self.speech_worker.failed.connect(self.on_speech_failure)
        self.speech_worker.finished.connect(lambda: self.read_aloud_button.setEnabled(True))
        self.speech_worker.start()

    def on_speech_ready(self, audio_path):
        self.speech_path = audio_path
        player = shutil.which('aplay')
        if not player:
            self.cleanup_speech_file()
            self.status.setText('Audio player unavailable')
            QMessageBox.warning(self, 'Audio player unavailable', 'Install alsa-utils to play generated speech.')
            return
        try:
            self.playback_process = subprocess.Popen(
                [player, '-q', self.speech_path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.stop_audio_button.setEnabled(True)
            self.status.setText('Playing AI-generated voice…')
            self.playback_timer.start()
        except Exception as exc:
            self.cleanup_speech_file()
            self.status.setText('Could not play audio')
            QMessageBox.warning(self, 'Playback failed', str(exc))

    def on_speech_failure(self, error):
        self.status.setText('Voice generation failed')
        QMessageBox.warning(self, 'Could not generate speech', error)

    def check_playback(self):
        if self.playback_process is not None and self.playback_process.poll() is not None:
            self.playback_process = None
            self.playback_timer.stop()
            self.stop_audio_button.setEnabled(False)
            self.cleanup_speech_file()
            self.status.setText('Ready')

    def stop_audio(self):
        self.playback_timer.stop()
        if self.playback_process is not None:
            if self.playback_process.poll() is None:
                self.playback_process.terminate()
                try:
                    self.playback_process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.playback_process.kill()
                    self.playback_process.wait()
            self.playback_process = None
        self.stop_audio_button.setEnabled(False)
        self.cleanup_speech_file()

    def cleanup_speech_file(self):
        if self.speech_path and os.path.exists(self.speech_path):
            try:
                os.unlink(self.speech_path)
            except OSError:
                pass
        self.speech_path = None


    def build_voice_context(self):
        context = []
        for message in self.messages:
            role = message.get('role')
            if role not in ('user', 'assistant'):
                continue
            content = message.get('content', '')
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                text = '\n'.join(
                    part.get('text', '') for part in content
                    if part.get('type') == 'input_text' and part.get('text')
                )
            else:
                text = ''
            text = text.strip()
            if text:
                context.append((role, text[:6000]))
        total = 0
        bounded = []
        for role, text in reversed(context):
            if total + len(text) > 24000:
                continue
            bounded.append((role, text))
            total += len(text)
        return list(reversed(bounded))


    def toggle_voice_conversation(self):
        if self.voice_session_worker is None:
            try:
                secure_keyring()
                api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
            except Exception as exc:
                QMessageBox.warning(self, 'Secure keyring unavailable', str(exc))
                return
            if not api_key:
                QMessageBox.information(self, 'API key required', 'Add your personal OpenAI API key in Settings before using voice conversation.')
                self.open_settings()
                return
            self.conversation_voice_button.setEnabled(False)
            self.conversation_voice_button.setText('Connecting…')
            self.status.setText('Opening persistent Realtime session…')
            self.voice_session_worker = PersistentVoiceSessionWorker(
                api_key, self.voice_selector.currentText(), self.build_voice_context()
            )
            self.voice_session_worker.ready.connect(self.on_voice_session_ready)
            self.voice_session_worker.turn_completed.connect(self.on_voice_session_turn_completed)
            self.voice_session_worker.failed.connect(self.on_voice_session_failure)
            self.voice_session_worker.finished.connect(self.on_voice_session_ended)
            self.voice_session_worker.start()
            return
        if not self.voice_session_active:
            return
        if self.recorder is None:
            self.start_voice_session_recording()
        else:
            self.finish_voice_session_recording()

    def on_voice_session_ready(self):
        self.voice_session_active = True
        self.end_voice_session_button.setEnabled(True)
        self.voice_selector.setEnabled(False)
        self.conversation_voice_button.setEnabled(True)
        self.start_voice_session_recording()

    def start_voice_session_recording(self):
        recorder = shutil.which('arecord')
        if not recorder:
            QMessageBox.warning(self, 'Recorder unavailable', 'Install alsa-utils to record microphone audio.')
            return
        try:
            temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-session-', suffix='.wav', delete=False)
            self.recording_path = temporary.name
            temporary.close()
            self.recorder = subprocess.Popen(
                [recorder, '-q', '-f', 'S16_LE', '-r', '24000', '-c', '1', '-t', 'wav', self.recording_path],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            self.conversation_voice_button.setText('Stop & send voice')
            self.status.setText('Persistent voice session active — recording…')
        except Exception as exc:
            self.cleanup_recording()
            QMessageBox.warning(self, 'Could not start recording', str(exc))

    def finish_voice_session_recording(self):
        recorder = self.recorder
        self.recorder = None
        try:
            recorder.send_signal(signal.SIGINT)
            recorder.wait(timeout=5)
        except Exception:
            recorder.kill()
            recorder.wait()
        try:
            with wave.open(self.recording_path, 'rb') as source:
                if source.getnchannels() != 1 or source.getframerate() != 24000 or source.getsampwidth() != 2:
                    raise RuntimeError('Recording format is not mono 24 kHz PCM.')
                pcm = source.readframes(source.getnframes())
            if len(pcm) < 9600:
                raise RuntimeError('The recording is too short. Please speak for at least a moment.')
            self.voice_session_worker.send_turn(pcm)
            self.conversation_voice_button.setEnabled(False)
            self.conversation_voice_button.setText('Waiting for answer…')
            self.status.setText('Sending voice turn through persistent session…')
        except Exception as exc:
            QMessageBox.warning(self, 'Could not send voice turn', str(exc))
            self.conversation_voice_button.setText('Record next voice turn')
        finally:
            self.cleanup_recording()

    def on_voice_session_turn_completed(self, transcript, answer_transcript, audio_path):
        self.messages.append({'role': 'user', 'content': [{'type': 'input_text', 'text': transcript}]})
        self.append('You (voice)', transcript)
        answer = answer_transcript or '[Spoken response generated by Paksa AI]'
        self.messages.append({'role': 'assistant', 'content': answer})
        self.append('Paksa AI (voice)', answer)
        self.speech_path = audio_path
        player = shutil.which('aplay')
        if not player:
            self.cleanup_speech_file()
            self.status.setText('Audio player unavailable')
            QMessageBox.warning(self, 'Audio player unavailable', 'Install alsa-utils to play generated speech.')
        else:
            try:
                self.playback_process = subprocess.Popen(
                    [player, '-q', self.speech_path], stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                self.stop_audio_button.setEnabled(True)
                self.status.setText('Playing response — persistent session remains open')
                self.playback_timer.start()
            except Exception as exc:
                self.cleanup_speech_file()
                QMessageBox.warning(self, 'Playback failed', str(exc))
        self.conversation_voice_button.setEnabled(True)
        self.conversation_voice_button.setText('Record next voice turn')

    def on_voice_session_failure(self, error):
        self.cleanup_recording()
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Voice session failed')
        self.status.setText('Voice session failed')
        QMessageBox.warning(self, 'Voice conversation failed', error)

    def end_voice_session(self):
        self.cleanup_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.status.setText('Closing voice session…')
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Closing…')
        self.end_voice_session_button.setEnabled(False)

    def on_voice_session_ended(self):
        self.voice_session_active = False
        self.voice_session_worker = None
        self.conversation_voice_button.setEnabled(True)
        self.conversation_voice_button.setText('Voice conversation')
        self.end_voice_session_button.setEnabled(False)
        self.voice_selector.setEnabled(True)
        self.status.setText('Voice session closed')

    def on_voice_conversation_success(self, transcript, answer_transcript, audio_path):
        self.messages.append({'role': 'user', 'content': [{'type': 'input_text', 'text': transcript}]})
        self.append('You (voice)', transcript)
        self.messages.append({'role': 'assistant', 'content': answer_transcript or '[Spoken response generated by Paksa AI]'})
        self.append('Paksa AI (voice)', answer_transcript or 'Spoken response generated. The audio is playing below.')
        self.speech_path = audio_path
        player = shutil.which('aplay')
        if not player:
            self.cleanup_speech_file()
            self.status.setText('Audio player unavailable')
            QMessageBox.warning(self, 'Audio player unavailable', 'Install alsa-utils to play generated speech.')
            return
        try:
            self.playback_process = subprocess.Popen(
                [player, '-q', self.speech_path], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            self.stop_audio_button.setEnabled(True)
            self.status.setText('Playing AI voice response…')
            self.playback_timer.start()
        except Exception as exc:
            self.cleanup_speech_file()
            self.status.setText('Could not play audio')
            QMessageBox.warning(self, 'Playback failed', str(exc))

    def on_voice_conversation_failure(self, error):
        self.cleanup_recording()
        self.conversation_voice_button.setEnabled(True)
        self.conversation_voice_button.setText('Voice conversation')
        self.status.setText('Voice conversation failed')
        QMessageBox.warning(self, 'Voice conversation failed', error)

    def on_voice_conversation_finished(self):
        self.cleanup_recording()
        self.conversation_voice_button.setEnabled(True)
        self.conversation_voice_button.setText('Voice conversation')

    def toggle_voice_input(self):
        if self.transcription_worker and self.transcription_worker.isRunning():
            return
        if self.recorder is None:
            try:
                secure_keyring()
                api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
            except Exception as exc:
                QMessageBox.warning(self, 'Secure keyring unavailable', str(exc))
                return
            if not api_key:
                QMessageBox.information(self, 'API key required', 'Add your personal OpenAI API key in Settings before using voice input.')
                self.open_settings()
                return
            recorder = shutil.which('arecord')
            if not recorder:
                QMessageBox.warning(self, 'Recorder unavailable', 'The ALSA arecord utility is missing. Install the alsa-utils package.')
                return
            try:
                temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-', suffix='.wav', delete=False)
                self.recording_path = temporary.name
                temporary.close()
                self.recorder = subprocess.Popen(
                    [recorder, '-q', '-f', 'S16_LE', '-r', '16000', '-c', '1', '-t', 'wav', self.recording_path],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.voice_api_key = api_key
                self.voice_button.setText('Stop & transcribe')
                self.status.setText('Recording… click Stop & transcribe when finished')
            except Exception as exc:
                self.cleanup_recording()
                QMessageBox.warning(self, 'Could not start recording', str(exc))
            return

        recorder = self.recorder
        self.recorder = None
        try:
            recorder.send_signal(signal.SIGINT)
            recorder.wait(timeout=5)
        except Exception:
            recorder.kill()
            recorder.wait()
        self.voice_button.setEnabled(False)
        self.voice_button.setText('Transcribing…')
        self.status.setText('Transcribing audio…')
        if not self.recording_path or not os.path.exists(self.recording_path):
            self.on_transcription_failure('The recording file was not created.')
            return
        if os.path.getsize(self.recording_path) < 48:
            self.on_transcription_failure('The recording is too short or contains no audio.')
            return
        self.transcription_worker = TranscriptionWorker(self.voice_api_key, self.recording_path)
        self.transcription_worker.succeeded.connect(self.on_transcription_success)
        self.transcription_worker.failed.connect(self.on_transcription_failure)
        self.transcription_worker.finished.connect(self.on_transcription_finished)
        self.transcription_worker.start()

    def on_transcription_success(self, transcript):
        current = self.prompt.toPlainText().strip()
        self.prompt.setPlainText((current + '\n' if current else '') + transcript)
        self.prompt.setFocus()
        self.status.setText('Voice transcribed — review the text before sending')

    def on_transcription_failure(self, error):
        QMessageBox.warning(self, 'Voice transcription failed', error)
        self.status.setText('Voice transcription failed')
        self.cleanup_recording()
        self.voice_button.setEnabled(True)
        self.voice_button.setText('Record voice')

    def on_transcription_finished(self):
        self.cleanup_recording()
        self.voice_button.setEnabled(True)
        self.voice_button.setText('Record voice')

    def cleanup_recording(self):
        if self.recorder is not None:
            self.recorder.kill()
            self.recorder.wait()
            self.recorder = None
        if self.recording_path and os.path.exists(self.recording_path):
            try:
                os.unlink(self.recording_path)
            except OSError:
                pass
        self.recording_path = None

    def closeEvent(self, event):
        self.cleanup_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.voice_session_worker.wait(2500)
        self.stop_audio()
        super().closeEvent(event)

    def send_message(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        try:
            secure_keyring()
            api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception as exc:
            QMessageBox.warning(self, 'Secure keyring unavailable', str(exc))
            return
        if not api_key:
            QMessageBox.information(self, 'API key required', 'Open Settings and add your personal OpenAI API key.')
            self.open_settings()
            return
        model = QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL)
        user_content = [{'type': 'input_text', 'text': prompt}]
        user_content.extend(self.pending_attachments)
        self.messages.append({'role': 'user', 'content': user_content})
        self.append('You', prompt + (' [with ' + str(len(self.pending_attachments)) + ' attachment(s)]' if self.pending_attachments else ''))
        self.pending_attachments.clear()
        self.prompt.clear()
        self.send_button.setEnabled(False)
        self.status.setText('Thinking…')
        self.worker = ResponseWorker(api_key, model, list(self.messages))
        self.transcript.appendPlainText('Paksa AI')
        self.worker.chunk_received.connect(self.on_chunk)
        self.worker.succeeded.connect(self.on_success)
        self.worker.failed.connect(self.on_failure)
        self.worker.finished.connect(lambda: self.send_button.setEnabled(True))
        self.worker.start()

    def on_chunk(self, chunk):
        cursor = self.transcript.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(chunk)
        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    def on_success(self, answer):
        self.messages.append({'role': 'assistant', 'content': answer})
        cursor = self.transcript.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText('\n\n')
        self.transcript.setTextCursor(cursor)
        self.status.setText('Ready')

    def on_failure(self, error):
        if self.messages and self.messages[-1].get('role') == 'user':
            self.messages.pop()
        cursor = self.transcript.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText('\nRequest failed: ' + error + '\n\n')
        self.transcript.setTextCursor(cursor)
        self.status.setText('Request failed')


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())