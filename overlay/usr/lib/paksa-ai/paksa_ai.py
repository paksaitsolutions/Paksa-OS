#!/usr/bin/python3
"""Paksa AI desktop assistant — OpenAI Responses API client for Paksa OS."""
import base64
import json
import mimetypes
import hashlib
import http.server
import secrets
import urllib.parse
import uuid
import platform
import re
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
from PyQt6.QtCore import QSettings, QThread, QTimer, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QFileDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
    QPushButton, QVBoxLayout, QWidget, QComboBox, QInputDialog
)
import websocket
import jwt

APP_NAME = 'Paksa AI'
KEYRING_SERVICE = 'paksa-os-ai'
KEYRING_USERNAME = 'openai-api-key'
CHATGPT_TOKEN_PREFIX = 'chatgpt-oauth:'
CHATGPT_TOKEN_ENDPOINT = 'https://auth.openai.com/api/accounts/oauth/token'
CHATGPT_JWKS_URL = 'https://auth.openai.com/.well-known/jwks.json'
DEFAULT_MODEL = 'gpt-4.1-mini'
API_URL = 'https://api.openai.com/v1/responses'
INSTRUCTIONS = (
    'You are Paksa AI, the helpful desktop assistant included with Paksa OS. '
    'Be accurate, clear, and concise. Do not claim to have performed operating-system '
    'actions unless an explicitly authorized tool has actually performed them.'
)


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


OAUTH_OPENER = urllib.request.build_opener(NoRedirectHandler)


def oauth_urlopen(request, timeout):
    return OAUTH_OPENER.open(request, timeout=timeout)


def secure_keyring():
    backend = keyring.get_keyring()
    if getattr(backend, 'priority', 0) <= 0:
        raise RuntimeError(
            'No secure desktop keyring is available. Unlock KDE Wallet or configure '
            'a Secret Service-compatible keyring, then restart Paksa AI.'
        )
    return backend


def _safe_home_path(path):
    """Resolve a user-selected path and reject anything outside the home directory."""
    home = os.path.realpath(os.path.expanduser('~'))
    resolved = os.path.realpath(os.path.abspath(path))
    try:
        if os.path.commonpath([home, resolved]) != home:
            raise ValueError('For safety, Paksa AI file tools are limited to your home folder.')
    except ValueError:
        raise ValueError('For safety, Paksa AI file tools are limited to your home folder.')
    return resolved


def _safe_regular_file(path):
    resolved = _safe_home_path(path)
    if os.path.islink(path) or not os.path.isfile(resolved):
        raise ValueError('Choose a regular file inside your home folder. Folders and symbolic links are not supported.')
    return resolved


def _file_history_path():
    state_home = os.environ.get('XDG_STATE_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'state')
    directory = os.path.join(state_home, 'paksa-ai')
    os.makedirs(directory, mode=0o700, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    return os.path.join(directory, 'file-actions.jsonl')


def _record_file_action(operation, source=None, destination=None, undoable=False, undo_of=None):
    entry = {'id': uuid.uuid4().hex, 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'operation': operation,
             'source': source, 'destination': destination, 'undoable': bool(undoable)}
    if undo_of:
        entry['undo_of'] = undo_of
    try:
        path = _file_history_path()
        with open(path, 'a', encoding='utf-8') as history:
            os.chmod(path, 0o600)
            history.write(json.dumps(entry, ensure_ascii=False) + '\n')
        return True
    except OSError:
        return False


def _read_file_history(limit=100):
    path = _file_history_path()
    if not os.path.isfile(path):
        return []
    entries = []
    with open(path, 'r', encoding='utf-8') as history:
        for line in history:
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    entries.append(item)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
    return entries[-limit:]


def _undo_last_file_action():
    entries = _read_file_history(limit=10000)
    undone = {item.get('undo_of') for item in entries if item.get('undo_of')}
    candidate = next((item for item in reversed(entries)
                      if item.get('undoable') and (item.get('id') or item.get('timestamp')) not in undone), None)
    if candidate is None:
        raise ValueError('There is no supported file operation available to undo.')
    destination = candidate.get('destination')
    source = candidate.get('source')
    if not isinstance(destination, str):
        raise ValueError('The saved undo record is incomplete.')
    destination = _safe_home_path(destination)
    operation = candidate.get('operation')
    if operation == 'create_folder':
        if not os.path.isdir(destination) or os.path.islink(destination):
            raise ValueError('The created folder no longer exists or is not a safe folder.')
        try:
            os.rmdir(destination)
        except OSError as exc:
            raise ValueError('The created folder is not empty or cannot be removed. Nothing was changed.') from exc
    elif operation in ('rename_file', 'move_file'):
        if not isinstance(source, str):
            raise ValueError('The saved undo record is incomplete.')
        source = _safe_home_path(source)
        if not os.path.isfile(destination) or os.path.islink(destination):
            raise ValueError('The file is no longer at the expected destination.')
        if os.path.lexists(source):
            raise FileExistsError('The original location is occupied. Nothing was overwritten.')
        os.rename(destination, source)
    else:
        raise ValueError('This operation cannot be undone from Paksa AI.')
    _record_file_action('undo_' + operation, destination, source, False, candidate.get('id') or candidate.get('timestamp'))
    return operation


class FileToolsDialog(QDialog):
    """User-driven file operations; every path is chosen in a native file dialog."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Paksa AI — Safe file tools')
        self.setMinimumWidth(460)
        note = QLabel(
            'File tools are limited to your home folder. Choose each file or folder '
            'in a dialog. Paksa AI never scans your folders or changes files silently.'
        )
        note.setWordWrap(True)
        create_button = QPushButton('Create a folder')
        rename_button = QPushButton('Rename a file')
        move_button = QPushButton('Move a file')
        delete_button = QPushButton('Move a file to Trash')
        open_trash_button = QPushButton('Open Trash')
        history_button = QPushButton('File action history / Undo')
        open_button = QPushButton('Open home folder')
        create_button.clicked.connect(self.create_folder)
        rename_button.clicked.connect(self.rename_file)
        move_button.clicked.connect(self.move_file)
        delete_button.clicked.connect(self.delete_file)
        open_trash_button.clicked.connect(self.open_trash)
        history_button.clicked.connect(self.show_history)
        open_button.clicked.connect(self.open_home)
        layout = QVBoxLayout(self)
        layout.addWidget(note)
        for button in (create_button, rename_button, move_button, delete_button, open_trash_button, history_button, open_button):
            layout.addWidget(button)
        close_button = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_button.rejected.connect(self.reject)
        layout.addWidget(close_button)

    def report_error(self, title, error):
        QMessageBox.warning(self, title, str(error))

    def create_folder(self):
        parent = QFileDialog.getExistingDirectory(
            self, 'Choose where to create the folder', os.path.expanduser('~')
        )
        if not parent:
            return
        try:
            parent = _safe_home_path(parent)
            name, accepted = QInputDialog.getText(self, 'Create folder', 'New folder name:')
            name = name.strip()
            if not accepted:
                return
            if not name or name in ('.', '..') or '/' in name or '\\' in name or '\x00' in name:
                raise ValueError('Enter a simple folder name without path separators.')
            target = os.path.join(parent, name)
            if os.path.lexists(target):
                raise FileExistsError('A file or folder with that name already exists.')
            os.mkdir(target, 0o755)
            _record_file_action('create_folder', None, target, True)
            QMessageBox.information(self, 'Folder created', 'Created folder:\n' + target)
        except (OSError, ValueError) as exc:
            self.report_error('Could not create folder', exc)

    def rename_file(self):
        source, _ = QFileDialog.getOpenFileName(
            self, 'Choose a file to rename', os.path.expanduser('~'), 'All files (*)'
        )
        if not source:
            return
        try:
            source = _safe_regular_file(source)
            name, accepted = QInputDialog.getText(
                self, 'Rename file', 'New file name:', text=os.path.basename(source)
            )
            name = name.strip()
            if not accepted:
                return
            if not name or name in ('.', '..') or '/' in name or '\\' in name or '\x00' in name:
                raise ValueError('Enter a file name without path separators.')
            target = os.path.join(os.path.dirname(source), name)
            if os.path.lexists(target):
                raise FileExistsError('A file with that name already exists. Nothing was overwritten.')
            if QMessageBox.question(
                self, 'Confirm rename', 'Rename this file?\n\n' + source + '\n→ ' + target,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            ) != QMessageBox.StandardButton.Yes:
                return
            os.rename(source, target)
            _record_file_action('rename_file', source, target, True)
            QMessageBox.information(self, 'File renamed', 'Renamed file to:\n' + target)
        except (OSError, ValueError) as exc:
            self.report_error('Could not rename file', exc)

    def move_file(self):
        source, _ = QFileDialog.getOpenFileName(
            self, 'Choose a file to move', os.path.expanduser('~'), 'All files (*)'
        )
        if not source:
            return
        destination = QFileDialog.getExistingDirectory(
            self, 'Choose the destination folder', os.path.expanduser('~')
        )
        if not destination:
            return
        try:
            source = _safe_regular_file(source)
            destination = _safe_home_path(destination)
            if not os.path.isdir(destination):
                raise ValueError('Choose an existing destination folder.')
            target = os.path.join(destination, os.path.basename(source))
            if os.path.lexists(target):
                raise FileExistsError('A file with that name already exists at the destination.')
            if QMessageBox.question(
                self, 'Confirm move', 'Move this file?\n\n' + source + '\n→ ' + target,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            ) != QMessageBox.StandardButton.Yes:
                return
            shutil.move(source, target)
            _record_file_action('move_file', source, target, True)
            QMessageBox.information(self, 'File moved', 'Moved file to:\n' + target)
        except (OSError, ValueError) as exc:
            self.report_error('Could not move file', exc)

    def delete_file(self):
        source, _ = QFileDialog.getOpenFileName(
            self, 'Choose a file to move to Trash', os.path.expanduser('~'), 'All files (*)'
        )
        if not source:
            return
        try:
            source = _safe_regular_file(source)
            gio = shutil.which('gio')
            if not gio:
                raise RuntimeError('The desktop Trash utility (gio) is unavailable. Install the GVfs desktop utilities; the file was not deleted.')
            if QMessageBox.question(
                self, 'Confirm move to Trash',
                'Move this file to the desktop Trash? You can restore it later from Trash.\n\n' + source,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            ) != QMessageBox.StandardButton.Yes:
                return
            subprocess.run([gio, 'trash', source], check=True, timeout=30,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, text=True)
            _record_file_action('trash_file', source, None, False)
            QMessageBox.information(self, 'Moved to Trash', 'Moved file to Trash:\n' + os.path.basename(source))
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as exc:
            self.report_error('Could not move file to Trash', exc)

    def open_trash(self):
        gio = shutil.which('gio')
        if not gio:
            self.report_error('Trash unavailable', 'The desktop Trash utility (gio) is not installed.')
            return
        try:
            subprocess.run([gio, 'open', 'trash:///'], check=True, timeout=15,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, text=True)
        except (OSError, subprocess.SubprocessError) as exc:
            self.report_error('Could not open Trash', exc)

    def show_history(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Paksa AI — File action history')
        dialog.setMinimumSize(700, 440)
        search = QLineEdit()
        search.setPlaceholderText('Search action, file name or path…')
        period = QComboBox()
        period.addItem('All dates', 0)
        period.addItem('Today', 1)
        period.addItem('Last 7 days', 7)
        period.addItem('Last 30 days', 30)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        undo_button = QPushButton('Undo multiple actions…')
        close_button = QPushButton('Close')
        filters = QHBoxLayout()
        filters.addWidget(search, 1)
        filters.addWidget(period)
        buttons = QHBoxLayout()
        buttons.addWidget(undo_button)
        buttons.addWidget(close_button)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel('Local history stores operation metadata only. Search and date filters affect display, not the log.'))
        layout.addLayout(filters)
        layout.addWidget(view)
        layout.addLayout(buttons)

        def refresh():
            entries = _read_file_history(limit=10000)
            query = search.text().strip().casefold()
            days = period.currentData()
            now = time.time()
            lines = []
            for item in reversed(entries):
                stamp = str(item.get('timestamp', ''))
                try:
                    parsed = time.strptime(stamp, '%Y-%m-%dT%H:%M:%S%z')
                    epoch = time.mktime(parsed)
                except (ValueError, OverflowError):
                    epoch = None
                if days:
                    if epoch is None:
                        continue
                    if days == 1:
                        if time.strftime('%Y-%m-%d', parsed) != time.strftime('%Y-%m-%d'):
                            continue
                    elif now - epoch > days * 86400:
                        continue
                operation = str(item.get('operation', 'unknown')).replace('_', ' ').title()
                source = str(item.get('source') or '')
                destination = str(item.get('destination') or '')
                target = destination or source
                searchable = ' '.join((operation, source, destination, stamp)).casefold()
                if query and query not in searchable:
                    continue
                lines.append(stamp + ' — ' + operation + (' — ' + target if target else ''))
            view.setPlainText('\n'.join(lines) if lines else 'No matching file actions.')

        search.textChanged.connect(refresh)
        period.currentIndexChanged.connect(refresh)
        undo_button.clicked.connect(lambda: self.undo_multiple_from_history(dialog))
        close_button.clicked.connect(dialog.accept)
        refresh()
        dialog.exec()

    def undo_multiple_from_history(self, dialog):
        count, accepted = QInputDialog.getInt(
            dialog, 'Undo multiple actions', 'Maximum number of supported actions to undo:',
            2, 1, 20, 1
        )
        if not accepted:
            return
        if QMessageBox.question(
            dialog, 'Confirm multi-step undo',
            'Undo up to ' + str(count) + ' most recent supported file operations? Each step is checked independently. The process stops at the first unsafe or unavailable action.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        completed = []
        failure = None
        for _ in range(count):
            try:
                completed.append(_undo_last_file_action())
            except (OSError, ValueError) as exc:
                failure = str(exc)
                break
        summary = 'Successfully undid ' + str(len(completed)) + ' action(s).'
        if completed:
            summary += '\n' + '\n'.join('• ' + item.replace('_', ' ') for item in completed)
        if failure:
            summary += '\nStopped safely: ' + failure
        QMessageBox.information(dialog, 'Undo results', summary)
        dialog.accept()

    def open_home(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.expanduser('~')))


class DesktopWorkflowDialog(QDialog):
    """Saved, user-approved workflows composed only of allowlisted desktop apps."""
    SETTINGS_KEY = 'desktop_workflows'

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Paksa AI — Desktop workflows')
        self.setMinimumWidth(520)
        self.settings = QSettings('PaksaIT', 'PaksaAI')
        self.workflows = self.settings.value(self.SETTINGS_KEY, {})
        if not isinstance(self.workflows, dict):
            self.workflows = {}
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        create_button = QPushButton('Create workflow')
        run_button = QPushButton('Run workflow')
        delete_button = QPushButton('Delete workflow')
        close_button = QPushButton('Close')
        create_button.clicked.connect(self.create_workflow)
        run_button.clicked.connect(self.run_workflow)
        delete_button.clicked.connect(self.delete_workflow)
        close_button.clicked.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Build repeatable desktop routines from installed, allowlisted apps. No shell commands or scripts are accepted.'))
        layout.addWidget(self.summary)
        for button in (create_button, run_button, delete_button, close_button):
            layout.addWidget(button)
        self.refresh_summary()

    def refresh_summary(self):
        if not self.workflows:
            self.summary.setText('No saved workflows yet.')
            return
        lines = []
        for name, apps in sorted(self.workflows.items()):
            if isinstance(apps, list):
                lines.append(name + ': ' + ' → '.join(str(app) for app in apps))
        self.summary.setText('\n'.join(lines) if lines else 'No valid saved workflows.')

    def save_workflows(self):
        self.settings.setValue(self.SETTINGS_KEY, self.workflows)
        self.settings.sync()

    def create_workflow(self):
        name, accepted = QInputDialog.getText(self, 'New workflow', 'Workflow name:')
        name = name.strip()
        if not accepted:
            return
        if not name or len(name) > 60 or any(ord(char) < 32 for char in name):
            QMessageBox.warning(self, 'Invalid name', 'Use a name of 1–60 printable characters.')
            return
        if name in self.workflows:
            QMessageBox.warning(self, 'Name already exists', 'Choose a different workflow name.')
            return
        apps = []
        choices = sorted(LOCAL_APPS)
        while True:
            app, chosen = QInputDialog.getItem(
                self, 'Add application', 'Choose an application. Cancel when the workflow is complete:',
                choices, 0, False
            )
            if not chosen:
                break
            if app not in LOCAL_APPS:
                QMessageBox.warning(self, 'Unsupported application', 'That application is not allowlisted.')
                return
            apps.append(app)
            if len(apps) >= 12:
                break
        if not apps:
            QMessageBox.information(self, 'No applications selected', 'The workflow was not saved.')
            return
        self.workflows[name] = apps
        self.save_workflows()
        self.refresh_summary()
        QMessageBox.information(self, 'Workflow saved', 'Saved workflow "' + name + '" with ' + str(len(apps)) + ' application(s).')

    def selected_workflow(self):
        names = sorted(name for name, apps in self.workflows.items() if isinstance(apps, list) and apps)
        if not names:
            QMessageBox.information(self, 'No workflows', 'Create a workflow first.')
            return None
        name, accepted = QInputDialog.getItem(self, 'Select workflow', 'Workflow:', names, 0, False)
        return (name, self.workflows[name]) if accepted else None

    def run_workflow(self):
        selected = self.selected_workflow()
        if not selected:
            return
        name, apps = selected
        if len(apps) > 12 or any(app not in LOCAL_APPS for app in apps):
            QMessageBox.warning(self, 'Workflow rejected', 'This workflow contains unsupported entries. Nothing was launched.')
            return
        resolved = []
        missing = []
        for app in apps:
            command = LOCAL_APPS[app]
            executable = shutil.which(command[0])
            if not executable:
                missing.append(app)
            else:
                resolved.append((app, [executable] + command[1:]))
        if missing:
            QMessageBox.warning(self, 'Applications unavailable', 'Install or enable these applications first: ' + ', '.join(missing) + '. Nothing was launched.')
            return
        preview = 'Run "' + name + '"?\n\n' + '\n'.join('• ' + app for app in apps)
        if QMessageBox.question(
            self, 'Approve desktop workflow', preview,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        launched = []
        try:
            for app, command in resolved:
                subprocess.Popen(
                    command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, start_new_session=True,
                )
                launched.append(app)
        except OSError as exc:
            QMessageBox.warning(
                self, 'Workflow partially completed',
                'Started: ' + ', '.join(launched) + '\nCould not start ' + app + ': ' + str(exc)
            )
            return
        QMessageBox.information(self, 'Workflow started', 'Started ' + str(len(launched)) + ' application(s).')

    def delete_workflow(self):
        selected = self.selected_workflow()
        if not selected:
            return
        name, _ = selected
        if QMessageBox.question(
            self, 'Delete workflow', 'Delete the saved workflow "' + name + '"?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        self.workflows.pop(name, None)
        self.save_workflows()
        self.refresh_summary()


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Paksa AI settings')
        self.setMinimumWidth(440)
        self.model = QLineEdit(QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL))
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText('Optional: your personal OpenAI API key')
        try:
            secure_keyring()
            self.api_key.setText(keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) or '')
        except Exception:
            self.api_key.setPlaceholderText('Unlock your desktop keyring before saving a key')
        form = QFormLayout()
        form.addRow('OpenAI model', self.model)
        form.addRow('Personal API key', self.api_key)
        note = QLabel(
            'A personal API key is optional. It is stored in the desktop keyring, not in plain text. '
            'API usage is billed separately. Free local OS tasks do not need a key.'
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
        if api_key:
            secure_keyring()
            keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, api_key)
        settings = QSettings('PaksaIT', 'PaksaAI')
        settings.setValue('model', model)


class ResponseWorker(QThread):
    chunk_received = pyqtSignal(str)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, api_key, model, messages, auth_type='api', profile=None):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.messages = messages
        self.auth_type = auth_type
        self.profile = profile or {}

    def run(self):
        token = self.api_key
        model = self.model
        messages = self.messages
        if self.auth_type == 'chatgpt':
            try:
                token = load_chatgpt_access_token(self.profile)
                model_request = urllib.request.Request(
                    'https://api.openai.com/v1/models',
                    headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'},
                    method='GET',
                )
                with oauth_urlopen(model_request, timeout=30) as response:
                    catalog = json.loads(response.read().decode('utf-8'))
                available = [
                    entry.get('slug') for entry in catalog.get('models', [])
                    if entry.get('visibility') == 'list' and entry.get('slug')
                ]
                if not available:
                    raise RuntimeError('No ChatGPT models are available for this account.')
                if model not in available:
                    model = available[0]
                messages = []
                for item in self.messages:
                    content = item.get('content', '')
                    if isinstance(content, list):
                        pieces = []
                        for part in content:
                            if part.get('type') == 'input_text':
                                pieces.append(part.get('text', ''))
                            elif part.get('type') == 'input_image':
                                pieces.append('[Image attached; image analysis is not available through this ChatGPT plan connection yet.]')
                        content = '\n'.join(piece for piece in pieces if piece)
                    messages.append({'role': item.get('role', 'user'), 'content': str(content)})
            except Exception as exc:
                self.failed.emit(str(exc))
                return
        payload = {
            'model': model,
            'instructions': INSTRUCTIONS,
            'input': messages,
            'store': False,
            'stream': True,
            'max_output_tokens': 2048,
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Authorization': 'Bearer ' + token,
                'Content-Type': 'application/json',
                'Accept': 'text/event-stream',
            },
            method='POST',
        )
        chunks = []
        completed = False
        try:
            response_context = oauth_urlopen(request, 180) if self.auth_type == 'chatgpt' else urllib.request.urlopen(request, timeout=180)
            with response_context as response:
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
                    elif event_type == 'response.completed':
                        completed = True
                    elif event_type == 'response.incomplete':
                        raise RuntimeError('The response stopped before completion. Please try again.')
                    elif event_type in ('response.failed', 'error'):
                        error = event.get('response', {}).get('error') or event.get('error') or {}
                        raise RuntimeError(error.get('message', 'The OpenAI response failed.'))
            answer = ''.join(chunks)
            if not completed:
                raise RuntimeError('The response stream ended before OpenAI confirmed completion.')
            if not answer:
                raise RuntimeError('The API returned no text. Check the selected model and account access.')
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



class MicrophoneStreamWorker(QThread):
    audio_chunk = pyqtSignal(bytes)
    failed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.process = None
        self.stopping = False

    def stop_stream(self):
        self.stopping = True
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()

    def run(self):
        recorder = shutil.which('arecord')
        if not recorder:
            self.failed.emit('The ALSA arecord utility is missing. Install alsa-utils.')
            return
        try:
            self.process = subprocess.Popen(
                [recorder, '-q', '-f', 'S16_LE', '-r', '24000', '-c', '1', '-t', 'raw'],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
            while not self.stopping:
                chunk = self.process.stdout.read(4800)
                if chunk:
                    self.audio_chunk.emit(chunk)
                    continue
                if self.process.poll() is not None:
                    break
            if not self.stopping and self.process.poll() not in (None, 0):
                self.failed.emit('The microphone recorder stopped unexpectedly.')
        except Exception as exc:
            if not self.stopping:
                self.failed.emit('Microphone streaming failed: ' + str(exc))
        finally:
            if self.process is not None:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait()
                if self.process.stdout:
                    self.process.stdout.close()
                self.process = None


class PersistentVoiceSessionWorker(QThread):
    ready = pyqtSignal()
    turn_completed = pyqtSignal(str, str, str, str, int, int)
    speech_started = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, api_key, voice, history):
        super().__init__()
        self.api_key = api_key
        self.voice = voice
        self.history = history
        self.commands = queue.Queue()
        self.connection = None

    def queue_audio(self, pcm):
        if pcm:
            self.commands.put(('audio', pcm))

    def truncate_output(self, item_id, content_index, audio_end_ms):
        if item_id:
            self.commands.put(('truncate', (item_id, content_index, audio_end_ms)))

    def stop_session(self):
        self.commands.put(('end', None))

    def run(self):
        try:
            self.connection = websocket.create_connection(
                'wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini',
                header={'Authorization': 'Bearer ' + self.api_key},
                timeout=30,
            )
            self.connection.settimeout(0.05)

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
                            'turn_detection': {
                                'type': 'server_vad',
                                'threshold': 0.5,
                                'prefix_padding_ms': 300,
                                'silence_duration_ms': 500,
                                'interrupt_response': True,
                                'create_response': True,
                            },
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

            audio_data = bytearray()
            transcript = ''
            answer_transcript = ''
            output_item_id = ''
            output_content_index = 0
            while True:
                # Drain queued microphone chunks and control commands before reading events.
                try:
                    command, payload = self.commands.get(timeout=0.02)
                    if command == 'end':
                        break
                    if command == 'audio':
                        chunk = payload
                        if len(chunk) % 2:
                            chunk = chunk[:-1]
                        if chunk:
                            self.connection.send(json.dumps({
                                'type': 'input_audio_buffer.append',
                                'audio': base64.b64encode(chunk).decode('ascii'),
                            }))
                    elif command == 'truncate':
                        item_id, content_index, audio_end_ms = payload
                        self.connection.send(json.dumps({
                            'type': 'conversation.item.truncate',
                            'item_id': item_id,
                            'content_index': content_index,
                            'audio_end_ms': max(0, int(audio_end_ms)),
                        }))
                except queue.Empty:
                    pass

                try:
                    raw = self.connection.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                if not raw:
                    raise RuntimeError('The Realtime connection closed unexpectedly.')
                event = json.loads(raw)
                event_type = event.get('type', '')
                if event_type == 'error':
                    detail = event.get('error', {})
                    raise RuntimeError(detail.get('message', 'The Realtime API returned an error.'))
                if event_type == 'input_audio_buffer.speech_started':
                    # server_vad with interrupt_response cancels an in-flight model response.
                    self.speech_started.emit()
                elif event_type == 'conversation.item.input_audio_transcription.completed':
                    transcript = event.get('transcript', '').strip()
                elif event_type == 'response.output_item.added':
                    item = event.get('item', {})
                    if item.get('type') == 'message':
                        output_item_id = item.get('id', output_item_id)
                elif event_type == 'response.output_audio.delta':
                    output_item_id = event.get('item_id', output_item_id)
                    output_content_index = event.get('content_index', output_content_index)
                    audio_data.extend(base64.b64decode(event.get('delta', '')))
                    if len(audio_data) > 32 * 1024 * 1024:
                        raise RuntimeError('Generated audio exceeded the 32 MB safety limit.')
                elif event_type == 'response.output_audio_transcript.done':
                    answer_transcript = event.get('transcript', '').strip()
                elif event_type == 'response.done':
                    response = event.get('response', {})
                    status = response.get('status')
                    if status == 'completed' and audio_data:
                        temporary = tempfile.NamedTemporaryFile(prefix='paksa-ai-voice-', suffix='.wav', delete=False)
                        audio_path = temporary.name
                        temporary.close()
                        with wave.open(audio_path, 'wb') as output:
                            output.setnchannels(1)
                            output.setsampwidth(2)
                            output.setframerate(24000)
                            output.writeframes(audio_data)
                        duration_ms = len(audio_data) // 48
                        self.turn_completed.emit(
                            transcript, answer_transcript, audio_path,
                            output_item_id, output_content_index, duration_ms,
                        )
                        transcript = ''
                    elif status not in ('cancelled', 'incomplete'):
                        detail = response.get('status_details') or {}
                        raise RuntimeError(detail.get('error', {}).get('message', 'Voice response did not complete.'))
                    audio_data = bytearray()
                    answer_transcript = ''
                    output_item_id = ''
                    output_content_index = 0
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



LOCAL_APPS = {
    'browser': ['firefox'], 'firefox': ['firefox'],
    'files': ['dolphin'], 'file manager': ['dolphin'],
    'terminal': ['konsole'], 'console': ['konsole'],
    'text editor': ['kate'], 'kate': ['kate'],
    'calculator': ['kcalc'], 'settings': ['systemsettings'],
    'system settings': ['systemsettings'], 'system monitor': ['plasma-systemmonitor'], 'software center': ['plasma-discover'],
    'software': ['plasma-discover'], 'screenshot': ['spectacle'],
    'photos': ['gwenview'], 'video player': ['vlc'],
    'music player': ['elisa'], 'office': ['libreoffice'],
    'writer': ['libreoffice', '--writer'], 'spreadsheet': ['libreoffice', '--calc'],
}


def _run_local_command(arguments, timeout=8):
    executable = shutil.which(arguments[0])
    if not executable:
        raise RuntimeError(arguments[0] + ' is not installed on this system.')
    result = subprocess.run(
        [executable] + arguments[1:],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=timeout, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or 'System command failed.').strip()[:400])
    return result.stdout.strip()


def _system_status():
    disk = shutil.disk_usage('/')
    memory_total = memory_available = 0
    try:
        with open('/proc/meminfo', 'r', encoding='utf-8') as source:
            for line in source:
                if line.startswith('MemTotal:'):
                    memory_total = int(line.split()[1])
                elif line.startswith('MemAvailable:'):
                    memory_available = int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    battery = 'Battery information unavailable'
    try:
        for entry in os.listdir('/sys/class/power_supply'):
            base = '/sys/class/power_supply/' + entry
            try:
                with open(base + '/type', 'r', encoding='utf-8') as source:
                    if source.read().strip() != 'Battery':
                        continue
                with open(base + '/capacity', 'r', encoding='utf-8') as source:
                    percent = source.read().strip()
                try:
                    with open(base + '/status', 'r', encoding='utf-8') as source:
                        state = source.read().strip().lower()
                except OSError:
                    state = 'unknown'
                battery = 'Battery: ' + percent + '% (' + state + ')'
                break
            except (OSError, ValueError):
                continue
    except OSError:
        pass
    wifi = 'Wi-Fi status unavailable'
    volume = 'Audio status unavailable'
    try:
        wifi = 'Wi-Fi: ' + _run_local_command(['nmcli', '-t', '-f', 'WIFI', 'radio'])
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        pass
    try:
        volume = 'Audio: ' + _run_local_command(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'])
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        pass
    return '\n'.join([
        'Paksa OS system status',
        'Operating system: ' + platform.platform(),
        'Processor architecture: ' + platform.machine(),
        'Disk free: ' + str(round(disk.free / (1024 ** 3), 1)) + ' GB of ' + str(round(disk.total / (1024 ** 3), 1)) + ' GB',
        'Memory available: ' + (str(round(memory_available / 1024)) + ' MB of ' + str(round(memory_total / 1024)) + ' MB' if memory_total else 'unavailable'),
        battery, wifi, volume,
    ])


def handle_local_command(text):
    """Only explicit, allowlisted desktop actions; never execute user-provided shell text."""
    command = re.sub(r'\s+', ' ', text.strip().lower())
    if command in ('help', 'what can you do', 'what can paksa ai do', 'show local commands'):
        return True, (
            'Free Paksa OS assistant — available without an API key:\n'
            '• Open apps: browser, files, terminal, text editor, calculator, settings, system monitor, software center, screenshot, photos, video player, music player, office, writer, spreadsheet.\n'
            '• System status: battery, memory, disk space, Wi-Fi and audio volume.\n'
            '• Network: network status, Wi-Fi status, Bluetooth status, Wi-Fi on/off.\n'
            '• Controls: volume up/down/mute/unmute; brightness up/down; Bluetooth on/off; lock screen.\n'
            '• Maintenance: check for available system updates (read-only); open the software center to install updates.\n'
            '• Workflows: create and run saved desktop routines from allowlisted apps using the Workflows button.\n'
            '• Notifications: say “notify me <message>” to show a desktop notification.\n'
            'These are local, allowlisted actions. Paksa AI never runs arbitrary shell commands.'
        )
    if command in ('system status', 'show system status', 'check system status', 'system info', 'computer status', 'device status', 'battery status', 'what is my battery level', 'how much disk space', 'how much ram', 'how is my computer'):
        try:
            return True, _system_status()
        except Exception as exc:
            return True, 'Could not read all system details: ' + str(exc)
    action = None
    response = ''
    commands = {
        'volume up': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%+'], 'Volume increased by 5%.'),
        'turn volume up': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%+'], 'Volume increased by 5%.'),
        'increase volume': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%+'], 'Volume increased by 5%.'),
        'volume down': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%-'], 'Volume decreased by 5%.'),
        'turn volume down': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%-'], 'Volume decreased by 5%.'),
        'decrease volume': (['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%-'], 'Volume decreased by 5%.'),
        'mute': (['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '1'], 'Audio muted.'),
        'mute volume': (['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '1'], 'Audio muted.'),
        'unmute': (['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0'], 'Audio unmuted.'),
        'unmute volume': (['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0'], 'Audio unmuted.'),
        'wifi on': (['nmcli', 'radio', 'wifi', 'on'], 'Wi-Fi enabled.'),
        'turn wifi on': (['nmcli', 'radio', 'wifi', 'on'], 'Wi-Fi enabled.'),
        'turn on wifi': (['nmcli', 'radio', 'wifi', 'on'], 'Wi-Fi enabled.'),
        'wifi off': (['nmcli', 'radio', 'wifi', 'off'], 'Wi-Fi disabled.'),
        'turn wifi off': (['nmcli', 'radio', 'wifi', 'off'], 'Wi-Fi disabled.'),
        'turn off wifi': (['nmcli', 'radio', 'wifi', 'off'], 'Wi-Fi disabled.'),
        'bluetooth on': (['bluetoothctl', 'power', 'on'], 'Bluetooth enabled.'),
        'turn on bluetooth': (['bluetoothctl', 'power', 'on'], 'Bluetooth enabled.'),
        'bluetooth off': (['bluetoothctl', 'power', 'off'], 'Bluetooth disabled.'),
        'turn off bluetooth': (['bluetoothctl', 'power', 'off'], 'Bluetooth disabled.'),
        'lock screen': (['loginctl', 'lock-session'], 'Locking the screen.'),
        'lock my computer': (['loginctl', 'lock-session'], 'Locking the screen.'),
        'lock my screen': (['loginctl', 'lock-session'], 'Locking the screen.'),
        'brightness up': (['brightnessctl', 'set', '+5%'], 'Screen brightness increased by 5%.'),
        'brightness down': (['brightnessctl', 'set', '5%-'], 'Screen brightness decreased by 5%.'),
    }
    if command in commands:
        action, response = commands[command]
    elif command in ('wifi status', 'check wifi'):
        try:
            return True, 'Wi-Fi: ' + _run_local_command(['nmcli', '-t', '-f', 'WIFI', 'radio'])
        except Exception as exc:
            return True, 'Could not read Wi-Fi status: ' + str(exc)
    elif command in ('bluetooth status', 'check bluetooth'):
        try:
            output = _run_local_command(['bluetoothctl', 'show'])
            state = next((line.strip() for line in output.splitlines() if 'Powered:' in line), 'Power state unavailable')
            return True, 'Bluetooth: ' + state
        except Exception as exc:
            return True, 'Could not read Bluetooth status: ' + str(exc)
    elif command in ('network status', 'show network status', 'internet status', 'connection status'):
        try:
            output = _run_local_command([
                'nmcli', '-t', '-f', 'DEVICE,TYPE,STATE,CONNECTION', 'device', 'status'
            ], timeout=12)
            return True, 'Network connections (device:type:state:connection):\n' + (output or 'No network devices reported.')
        except Exception as exc:
            return True, 'Could not read network status: ' + str(exc)
    elif command in ('check for updates', 'check system updates', 'available updates'):
        try:
            output = _run_local_command(['apt-get', '-s', 'upgrade'], timeout=30)
            packages = [
                line[4:].strip() for line in output.splitlines()
                if line.startswith('Inst ')
            ]
            if not packages:
                return True, 'No package upgrades are currently listed. This is a read-only check; no updates were installed.'
            preview = '\n'.join('• ' + name for name in packages[:25])
            suffix = '\n…and ' + str(len(packages) - 25) + ' more.' if len(packages) > 25 else ''
            return True, 'Available package updates: ' + str(len(packages)) + '\\n' + preview + suffix + '\nNo changes were made. Open Software Center to review and install updates.'
        except Exception as exc:
            return True, 'Could not check updates: ' + str(exc)
    elif command in ('open software center', 'open updates', 'manage updates'):
        app = LOCAL_APPS['software center']
        executable = shutil.which(app[0])
        if not executable:
            return True, 'The software center is not installed.'
        try:
            subprocess.Popen([executable], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            return True, 'Opened Software Center. Review updates there before installing.'
        except OSError as exc:
            return True, 'Could not open Software Center: ' + str(exc)
    else:
        notification = re.fullmatch(r'(?:notify me|show notification|send notification)\s+(.+)', text.strip(), re.IGNORECASE)
        if notification:
            message = notification.group(1).strip()
            if not message:
                return True, 'Please include a short notification message.'
            if len(message) > 240:
                return True, 'Notification text is limited to 240 characters.'
            executable = shutil.which('notify-send')
            if not executable:
                return True, 'Desktop notifications are unavailable because notify-send is not installed.'
            try:
                subprocess.run([executable, 'Paksa AI', message], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                               text=True, timeout=5, check=True)
                return True, 'Desktop notification sent.'
            except (OSError, subprocess.SubprocessError) as exc:
                return True, 'Could not show the notification: ' + str(exc)
        match = re.fullmatch(r'(?:open|launch|start)\s+(.+)', command)
        if not match:
            return False, ''
        app_name = match.group(1).strip()
        if app_name not in LOCAL_APPS:
            return True, 'I can open these installed apps: ' + ', '.join(sorted(LOCAL_APPS)) + '.'
        action = LOCAL_APPS[app_name]
        executable = shutil.which(action[0])
        if not executable:
            return True, 'The ' + app_name + ' application is not installed.'
        try:
            subprocess.Popen(
                [executable] + action[1:], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
            )
            return True, 'Opened ' + app_name + '.'
        except OSError as exc:
            return True, 'Could not open ' + app_name + ': ' + str(exc)
    try:
        _run_local_command(action)
        return True, response
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        return True, 'Could not complete that local action: ' + str(exc)




def _chatgpt_token_key(client_id):
    return CHATGPT_TOKEN_PREFIX + client_id


def load_chatgpt_access_token(profile):
    secure_keyring()
    client_id = profile.get('client_id', '')
    raw = keyring.get_password(KEYRING_SERVICE, _chatgpt_token_key(client_id))
    if not raw:
        raise RuntimeError('The saved ChatGPT connection is missing from the secure keyring. Sign in again.')
    credentials = json.loads(raw)
    if 'chatgpt.tokens.use.direct' not in credentials.get('scopes', []):
        raise RuntimeError('This ChatGPT account is signed in, but it has not enabled ChatGPT plan usage. Free local OS assistance remains available.')
    if float(credentials.get('expires_at', 0)) > time.time() + 120:
        return credentials.get('access_token', '')
    refresh_token = credentials.get('refresh_token')
    if not refresh_token:
        raise RuntimeError('The ChatGPT session expired. Sign in again to reconnect.')
    form = urllib.parse.urlencode({
        'grant_type': 'refresh_token',
        'client_id': client_id,
        'refresh_token': refresh_token,
        'resource': 'https://api.openai.com/v1',
    }).encode('utf-8')
    request = urllib.request.Request(
        CHATGPT_TOKEN_ENDPOINT, data=form,
        headers={'Content-Type': 'application/x-www-form-urlencoded'}, method='POST',
    )
    try:
        with oauth_urlopen(request, timeout=30) as response:
            refreshed = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise RuntimeError('ChatGPT sign-in expired or was revoked. Please sign in again.') from exc
    credentials.update(refreshed)
    credentials['expires_at'] = time.time() + int(refreshed.get('expires_in', 3600))
    credentials['scopes'] = refreshed.get('scope', ' '.join(credentials.get('scopes', []))).split()
    keyring.set_password(KEYRING_SERVICE, _chatgpt_token_key(client_id), json.dumps(credentials))
    if 'chatgpt.tokens.use.direct' not in credentials['scopes']:
        raise RuntimeError('ChatGPT plan access is not enabled for this account.')
    return credentials.get('access_token', '')


class ChatGPTSignInWorker(QThread):
    authorization_url = pyqtSignal(str)
    succeeded = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, host_id):
        super().__init__()
        self.host_id = host_id
        self.server = None

    def run(self):
        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('ascii').rstrip('=')
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).decode('ascii').rstrip('=')
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        try:
            secure_keyring()

            class CallbackHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(handler):
                    parsed = urllib.parse.urlparse(handler.path)
                    if parsed.path != '/auth/callback':
                        handler.send_error(404)
                        return
                    values = urllib.parse.parse_qs(parsed.query)
                    handler.server.callback = {key: entries[0] for key, entries in values.items() if entries}
                    body = (
                        '<!doctype html><html><head><meta charset="utf-8"><title>Paksa AI</title></head>'
                        '<body style="font-family:sans-serif;padding:3rem;text-align:center">'
                        '<h2>Paksa AI sign-in received</h2><p>You can close this tab and return to Paksa AI.</p></body></html>'
                    ).encode('utf-8')
                    handler.send_response(200)
                    handler.send_header('Content-Type', 'text/html; charset=utf-8')
                    handler.send_header('Content-Length', str(len(body)))
                    handler.send_header('Cache-Control', 'no-store')
                    handler.end_headers()
                    handler.wfile.write(body)

                def log_message(self, format_string, *args):
                    return

            self.server = http.server.HTTPServer(('127.0.0.1', 0), CallbackHandler)
            self.server.timeout = 1
            redirect_uri = 'http://127.0.0.1:' + str(self.server.server_port) + '/auth/callback'
            params = {
                'client_id': 'dynamic_agent_client',
                'agent_name_hint': 'Paksa AI',
                'ext_agent_host_id': self.host_id,
                'response_type': 'code',
                'redirect_uri': redirect_uri,
                'scope': 'openid profile email offline_access resource.invoke chatgpt.tokens.use.direct',
                'resource': 'https://api.openai.com/v1',
                'state': state,
                'nonce': nonce,
                'code_challenge_method': 'S256',
                'code_challenge': challenge,
            }
            url = 'https://auth.openai.com/api/accounts/authorize?' + urllib.parse.urlencode(params)
            self.authorization_url.emit(url)
            deadline = time.monotonic() + 240
            callback = None
            while time.monotonic() < deadline and not self.isInterruptionRequested():
                self.server.handle_request()
                callback = getattr(self.server, 'callback', None)
                if callback is not None:
                    break
            if self.isInterruptionRequested():
                return
            if callback is None:
                raise RuntimeError('ChatGPT sign-in timed out. Please try again.')
            if not secrets.compare_digest(callback.get('state', ''), state):
                raise RuntimeError('ChatGPT sign-in state validation failed. Start again.')
            if callback.get('error'):
                if callback['error'] == 'access_denied':
                    raise RuntimeError('Sign-in or ChatGPT plan permission was declined. You can still use the free local OS assistant.')
                raise RuntimeError('ChatGPT sign-in was not completed: ' + callback['error'])
            code = callback.get('code', '')
            client_id = callback.get('client_id', '')
            if not code or not client_id or client_id == 'dynamic_agent_client':
                raise RuntimeError('ChatGPT did not return a valid registered client. Please retry sign-in.')
            exchange = urllib.parse.urlencode({
                'grant_type': 'authorization_code',
                'client_id': client_id,
                'code': code,
                'code_verifier': verifier,
                'redirect_uri': redirect_uri,
                'resource': 'https://api.openai.com/v1',
            }).encode('utf-8')
            request = urllib.request.Request(
                CHATGPT_TOKEN_ENDPOINT, data=exchange,
                headers={'Content-Type': 'application/x-www-form-urlencoded'}, method='POST',
            )
            try:
                with oauth_urlopen(request, timeout=30) as response:
                    credentials = json.loads(response.read().decode('utf-8'))
            except urllib.error.HTTPError as exc:
                raise RuntimeError('ChatGPT could not complete the sign-in exchange. Please retry.') from exc
            id_token = credentials.get('id_token', '')
            if not id_token:
                raise RuntimeError('ChatGPT did not return a verifiable account identity.')
            jwks = jwt.PyJWKClient(CHATGPT_JWKS_URL)
            signing_key = jwks.get_signing_key_from_jwt(id_token).key
            claims = jwt.decode(
                id_token, signing_key, algorithms=['RS256'],
                audience=client_id, issuer='https://auth.openai.com',
                options={'require': ['exp', 'iat', 'iss', 'sub', 'aud']},
            )
            if not secrets.compare_digest(str(claims.get('nonce', '')), nonce):
                raise RuntimeError('ChatGPT identity nonce validation failed. Please retry sign-in.')
            if callback.get('iss') and callback['iss'] != 'https://auth.openai.com':
                raise RuntimeError('ChatGPT authorization issuer validation failed.')
            scopes = credentials.get('scope', callback.get('scope', '')).split()
            credentials['scopes'] = scopes
            credentials['expires_at'] = time.time() + int(credentials.get('expires_in', 3600))
            profile = {
                'client_id': client_id,
                'subject': claims.get('sub', ''),
                'email': claims.get('email', ''),
                'name': claims.get('name', claims.get('preferred_username', 'ChatGPT user')),
                'sharing': 'chatgpt.tokens.use.direct' in scopes,
                'scopes': scopes,
            }
            if not profile['subject']:
                raise RuntimeError('ChatGPT returned no stable account identifier.')
            if profile['sharing'] and not credentials.get('access_token'):
                raise RuntimeError('ChatGPT granted plan usage but returned no access token.')
            keyring.set_password(KEYRING_SERVICE, _chatgpt_token_key(client_id), json.dumps(credentials))
            self.succeeded.emit(profile)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if self.server is not None:
                self.server.server_close()

class PromptEdit(QPlainTextEdit):
    sendRequested = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.sendRequested.emit()
            return
        super().keyPressEvent(event)


def _security_audit():
    """Read-only local security posture checks. Never changes system configuration."""
    findings = []

    def check(label, command, timeout=10):
        try:
            output = _run_local_command(command, timeout=timeout)
            return output
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            return None

    firewall = check('firewall', ['ufw', 'status'])
    if firewall is None:
        findings.append(('UNKNOWN', 'Host firewall', 'UFW status could not be read; verify the active firewall manually.'))
    elif re.search(r'^Status:\\s*active\\s*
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
        self.mic_stream_worker = None
        self.voice_output_item_id = None
        self.voice_output_content_index = 0
        self.voice_output_duration_ms = 0
        self.voice_playback_started_at = None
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
        self.file_tools_button = QPushButton('File tools')
        self.file_tools_button.setToolTip('Create folders, rename or move files, and delete files with confirmation. Limited to your home folder.')
        self.file_tools_button.clicked.connect(self.open_file_tools)
        self.workflows_button = QPushButton('Workflows')
        self.workflows_button.setToolTip('Create and run approved desktop workflows using allowlisted applications.')
        self.workflows_button.clicked.connect(self.open_workflows)
        self.security_button = QPushButton('Security check')
        self.security_button.setToolTip('Run a read-only review of common system security controls.')
        self.security_button.clicked.connect(self.open_security_check)
        self.settings_button = QPushButton('Settings')
        self.settings_button.clicked.connect(self.open_settings)
        self.new_chat_button = QPushButton('New chat')
        self.new_chat_button.clicked.connect(self.new_chat)
        self.export_button = QPushButton('Export chat')
        self.export_button.clicked.connect(self.export_chat)
        self.image_button = QPushButton('Attach image')
        self.image_button.clicked.connect(self.attach_image)
        self.screen_button = QPushButton('Capture screen')
        self.screen_button.setToolTip('Capture a screen image for review. Nothing is sent until you explicitly send your message.')
        self.screen_button.clicked.connect(self.capture_screen)
        self.pdf_button = QPushButton('Attach PDF')
        self.pdf_button.clicked.connect(self.attach_pdf)
        self.voice_button = QPushButton('Record voice')
        self.voice_button.setToolTip('Record speech, transcribe it, then review the text before sending.')
        self.voice_button.clicked.connect(self.toggle_voice_input)
        self.conversation_voice_button = QPushButton('Voice conversation')
        self.conversation_voice_button.setToolTip('Start a live microphone stream. Automatic speech detection creates turns; speaking while Paksa AI talks interrupts playback.')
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
        top.addWidget(self.file_tools_button)
        top.addWidget(self.workflows_button)
        top.addWidget(self.security_button)
        top.addWidget(self.settings_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.image_button)
        bottom.addWidget(self.screen_button)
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
        self.chatgpt_profile = QSettings('PaksaIT', 'PaksaAI').value('chatgpt_profile', {})
        if isinstance(self.chatgpt_profile, str):
            try:
                self.chatgpt_profile = json.loads(self.chatgpt_profile)
            except json.JSONDecodeError:
                self.chatgpt_profile = {}
        self.chatgpt_signin_worker = None
        self.chatgpt_signin_button = QPushButton('Continue with ChatGPT')
        self.chatgpt_signin_button.clicked.connect(self.toggle_chatgpt_signin)
        self.open_chatgpt_button = QPushButton('Open ChatGPT Free')
        self.open_chatgpt_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/')))
        self.chatgpt_account_label = QLabel('Free local assistant')
        self.manage_usage_button = QPushButton('Manage usage')
        self.manage_usage_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/settings/usage')))
        self.manage_usage_button.setVisible(False)
        if self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Disconnect ChatGPT')
            self.chatgpt_account_label.setText(('ChatGPT plan connected: ' if self.chatgpt_profile.get('sharing') else 'ChatGPT signed in: ') + self.chatgpt_profile.get('email', 'account'))
            self.manage_usage_button.setVisible(bool(self.chatgpt_profile.get('sharing')))
        account_row = QHBoxLayout()
        account_row.addWidget(self.chatgpt_signin_button)
        account_row.addWidget(self.open_chatgpt_button)
        account_row.addWidget(self.chatgpt_account_label)
        account_row.addWidget(self.manage_usage_button)
        account_row.addStretch(1)
        layout.insertLayout(1, account_row)
        self.append('Paksa AI', 'Welcome to Paksa AI Free. Basic OS assistance works locally without an API key. Type “help” to see what I can do. Connect ChatGPT or add your own API key for general cloud AI chat.')

    def append(self, speaker, text):
        self.transcript.appendPlainText(speaker + '\n' + text + '\n')

    def toggle_chatgpt_signin(self):
        if self.chatgpt_profile.get('client_id'):
            answer = QMessageBox.question(
                self, 'Disconnect ChatGPT',
                'Disconnect this ChatGPT account from Paksa AI on this device?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            client_id = self.chatgpt_profile.get('client_id', '')
            try:
                secure_keyring()
                keyring.delete_password(KEYRING_SERVICE, _chatgpt_token_key(client_id))
            except keyring.errors.PasswordDeleteError:
                pass
            except Exception as exc:
                QMessageBox.warning(self, 'Could not disconnect', str(exc))
                return
            self.chatgpt_profile = {}
            QSettings('PaksaIT', 'PaksaAI').remove('chatgpt_profile')
            self.chatgpt_signin_button.setText('Continue with ChatGPT')
            self.chatgpt_account_label.setText('Free local assistant')
            self.manage_usage_button.setVisible(False)
            self.status.setText('ChatGPT disconnected; local assistant remains available')
            return
        if self.chatgpt_signin_worker and self.chatgpt_signin_worker.isRunning():
            return
        settings = QSettings('PaksaIT', 'PaksaAI')
        host_id = settings.value('chatgpt_host_id', '')
        if not host_id:
            host_id = 'urn:uuid:' + str(uuid.uuid4())
            settings.setValue('chatgpt_host_id', host_id)
        self.chatgpt_signin_button.setEnabled(False)
        self.chatgpt_signin_button.setText('Opening ChatGPT…')
        self.status.setText('Waiting for secure ChatGPT sign-in…')
        self.chatgpt_signin_worker = ChatGPTSignInWorker(host_id)
        self.chatgpt_signin_worker.authorization_url.connect(self.open_chatgpt_authorization)
        self.chatgpt_signin_worker.succeeded.connect(self.on_chatgpt_signed_in)
        self.chatgpt_signin_worker.failed.connect(self.on_chatgpt_signin_failed)
        self.chatgpt_signin_worker.finished.connect(self.on_chatgpt_signin_finished)
        self.chatgpt_signin_worker.start()

    def open_chatgpt_authorization(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, 'Could not open browser', 'Open this address in your browser to continue:\n' + url)

    def on_chatgpt_signed_in(self, profile):
        self.chatgpt_profile = profile
        QSettings('PaksaIT', 'PaksaAI').setValue('chatgpt_profile', json.dumps(profile))
        self.chatgpt_signin_button.setText('Disconnect ChatGPT')
        self.chatgpt_account_label.setText(
            ('ChatGPT plan connected: ' if profile.get('sharing') else 'ChatGPT signed in: ')
            + profile.get('email', 'account')
        )
        self.manage_usage_button.setVisible(bool(profile.get('sharing')))
        if profile.get('sharing'):
            self.append('Paksa AI', 'ChatGPT account connected. Eligible AI requests can use your authorized ChatGPT plan allowance. Manage app usage in ChatGPT Settings.')
            self.status.setText('ChatGPT plan connected')
        else:
            self.append('Paksa AI', 'ChatGPT sign-in succeeded. This account has not authorized ChatGPT plan usage; free local OS assistance remains available. ChatGPT plan usage in this open-source integration currently requires an eligible Plus or Pro plan.')
            self.status.setText('Signed in — free local mode')
        self.chatgpt_signin_button.setEnabled(True)

    def on_chatgpt_signin_failed(self, error):
        self.status.setText('ChatGPT sign-in not completed')
        QMessageBox.warning(self, 'ChatGPT sign-in', error)

    def on_chatgpt_signin_finished(self):
        self.chatgpt_signin_button.setEnabled(True)
        if not self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Continue with ChatGPT')

    def open_file_tools(self):
        FileToolsDialog(self).exec()


    def open_workflows(self):
        DesktopWorkflowDialog(self).exec()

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

    def capture_screen(self):
        """Capture the primary display only after an explicit request and review."""
        screen = QApplication.primaryScreen()
        if screen is None:
            QMessageBox.warning(self, 'Screen capture unavailable', 'No desktop display is available to capture.')
            return
        if QMessageBox.question(
            self, 'Capture desktop screen',
            'The screenshot may contain private messages, passwords, financial details or other sensitive information. '
            'Capture the primary display now? You will be able to review it before attaching; it will not be sent automatically.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            pixmap = screen.grabWindow(0)
            if pixmap.isNull():
                raise RuntimeError(
                    'The desktop compositor did not provide a screenshot. On Wayland, screen capture may require '
                    'a desktop portal or compositor permission that is not available in this session.'
                )
            if pixmap.width() > 1600 or pixmap.height() > 1200:
                pixmap = pixmap.scaled(
                    1600, 1200, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            preview = QDialog(self)
            preview.setWindowTitle('Paksa AI — Review screen capture')
            preview.setMinimumSize(560, 380)
            note = QLabel(
                'Review the screenshot carefully. It may expose private information to the cloud model '
                'if you later send it. Close this window to discard it.'
            )
            note.setWordWrap(True)
            image = QLabel()
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setPixmap(pixmap)
            image.setMinimumSize(480, 280)
            image.setScaledContents(False)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
            )
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Attach for next message')
            buttons.accepted.connect(preview.accept)
            buttons.rejected.connect(preview.reject)
            layout = QVBoxLayout(preview)
            layout.addWidget(note)
            layout.addWidget(image, 1)
            layout.addWidget(buttons)
            if preview.exec() != QDialog.DialogCode.Accepted:
                self.status.setText('Screen capture discarded')
                return
            from PyQt6.QtCore import QBuffer, QByteArray, QIODevice
            data = QByteArray()
            buffer = QBuffer(data)
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                raise RuntimeError('Could not prepare the screenshot for attachment.')
            saved = pixmap.save(buffer, 'PNG')
            buffer.close()
            if not saved or not data:
                raise RuntimeError('Could not encode the screenshot as PNG.')
            encoded = base64.b64encode(bytes(data)).decode('ascii')
            self.pending_attachments.append({
                'type': 'input_image',
                'image_url': 'data:image/png;base64,' + encoded,
                'detail': 'auto',
            })
            self.status.setText('Screen capture attached for your next message')
        except Exception as exc:
            QMessageBox.warning(self, 'Could not capture screen', str(exc))

    def open_security_check(self):
        dialog = SecurityCheckDialog(self)
        dialog.exec()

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
            self.voice_output_item_id = None
            self.voice_playback_started_at = None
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
        self.voice_playback_started_at = None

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
            self.status.setText('Opening live Realtime voice session…')
            self.voice_session_worker = PersistentVoiceSessionWorker(
                api_key, self.voice_selector.currentText(), self.build_voice_context()
            )
            self.voice_session_worker.ready.connect(self.on_voice_session_ready)
            self.voice_session_worker.turn_completed.connect(self.on_voice_session_turn_completed)
            self.voice_session_worker.speech_started.connect(self.on_voice_session_speech_started)
            self.voice_session_worker.failed.connect(self.on_voice_session_failure)
            self.voice_session_worker.finished.connect(self.on_voice_session_ended)
            self.voice_session_worker.start()
            return
        if not self.voice_session_active:
            return
        if self.mic_stream_worker is None:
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
        if self.mic_stream_worker is not None:
            return
        worker = MicrophoneStreamWorker()
        worker.audio_chunk.connect(self.voice_session_worker.queue_audio)
        worker.failed.connect(self.on_microphone_stream_failure)
        worker.finished.connect(self.on_microphone_stream_finished)
        self.mic_stream_worker = worker
        worker.start()
        self.conversation_voice_button.setText('Mute microphone')
        self.status.setText('Live microphone active — speak naturally; silence ends each turn')

    def finish_voice_session_recording(self):
        worker = self.mic_stream_worker
        self.mic_stream_worker = None
        if worker is not None:
            worker.stop_stream()
            worker.wait(2500)
            # Append a short silence tail so server VAD can close a phrase
            # when the user mutes the microphone mid-turn.
            if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
                self.voice_session_worker.queue_audio(b'\\x00' * 33600)
        self.conversation_voice_button.setText('Resume microphone')
        self.status.setText('Microphone muted — voice session remains connected')

    def on_microphone_stream_failure(self, error):
        self.finish_voice_session_recording()
        QMessageBox.warning(self, 'Microphone streaming failed', error)

    def on_microphone_stream_finished(self):
        if self.mic_stream_worker is not None and not self.mic_stream_worker.isRunning():
            self.mic_stream_worker = None
            if self.voice_session_active:
                self.conversation_voice_button.setText('Resume microphone')

    def on_voice_session_speech_started(self):
        # Stop local playback immediately. WebSocket playback duration is estimated
        # from the local player clock and used to truncate unheard audio server-side.
        if self.playback_process is not None and self.playback_process.poll() is None:
            elapsed_ms = 0
            if self.voice_playback_started_at is not None:
                elapsed_ms = int((time.monotonic() - self.voice_playback_started_at) * 1000)
            elapsed_ms = min(max(0, elapsed_ms), self.voice_output_duration_ms)
            item_id = self.voice_output_item_id
            content_index = self.voice_output_content_index
            self.stop_audio()
            if item_id and self.voice_session_worker is not None:
                self.voice_session_worker.truncate_output(item_id, content_index, elapsed_ms)
        self.status.setText('You are speaking — Paksa AI is listening')

    def on_voice_session_turn_completed(
        self, transcript, answer_transcript, audio_path, item_id, content_index, duration_ms
    ):
        if transcript:
            self.messages.append({'role': 'user', 'content': [{'type': 'input_text', 'text': transcript}]})
            self.append('You (voice)', transcript)
        answer = answer_transcript or '[Spoken response generated by Paksa AI]'
        self.messages.append({'role': 'assistant', 'content': answer})
        self.append('Paksa AI (voice)', answer)
        self.speech_path = audio_path
        self.voice_output_item_id = item_id
        self.voice_output_content_index = content_index
        self.voice_output_duration_ms = duration_ms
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
            self.voice_playback_started_at = time.monotonic()
            self.stop_audio_button.setEnabled(True)
            self.status.setText('Playing response — speak to interrupt')
            self.playback_timer.start()
        except Exception as exc:
            self.cleanup_speech_file()
            QMessageBox.warning(self, 'Playback failed', str(exc))

    def on_voice_session_failure(self, error):
        self.finish_voice_session_recording()
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Voice session failed')
        self.status.setText('Voice session failed')
        QMessageBox.warning(self, 'Voice conversation failed', error)

    def end_voice_session(self):
        self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.status.setText('Closing voice session…')
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Closing…')
        self.end_voice_session_button.setEnabled(False)

    def on_voice_session_ended(self):
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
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
        if self.chatgpt_signin_worker is not None and self.chatgpt_signin_worker.isRunning():
            self.chatgpt_signin_worker.requestInterruption()
            self.chatgpt_signin_worker.wait(1500)
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.voice_session_worker.wait(2500)
        self.stop_audio()
        super().closeEvent(event)

    def send_message(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        local_handled, local_answer = handle_local_command(prompt)
        if local_handled:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': local_answer})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant', local_answer)
            self.prompt.clear()
            self.status.setText('Local task completed')
            return
        auth_type = None
        api_key = None
        if self.chatgpt_profile.get('client_id') and self.chatgpt_profile.get('sharing'):
            auth_type = 'chatgpt'
        else:
            try:
                secure_keyring()
                api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
                if api_key:
                    auth_type = 'api'
            except Exception:
                api_key = None
        if not auth_type:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': 'Free local mode can handle basic Paksa OS tasks. Type help to see commands.'})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant',
                'I can handle basic Paksa OS tasks locally without an API key. Type “help” to see available commands. For general AI chat, connect an eligible ChatGPT plan or add your own OpenAI API key in Settings.')
            self.status.setText('Free local mode — no cloud AI connection')
            self.prompt.clear()
            return
        model = QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL)
        user_content = [{'type': 'input_text', 'text': prompt}]
        user_content.extend(self.pending_attachments)
        self.messages.append({'role': 'user', 'content': user_content})
        self.append('You', prompt + (' [with ' + str(len(self.pending_attachments)) + ' attachment(s)]' if self.pending_attachments else ''))
        self.pending_attachments.clear()
        self.prompt.clear()
        self.send_button.setEnabled(False)
        self.status.setText('Thinking with ' + ('your ChatGPT plan…' if auth_type == 'chatgpt' else 'OpenAI API…'))
        self.worker = ResponseWorker(api_key, model, list(self.messages), auth_type=auth_type, profile=self.chatgpt_profile)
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
    app.setDesktopFileName('paksa-ai')  # gives the window its own icon
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main()), firewall, re.I | re.M):
        findings.append(('PASS', 'Host firewall', 'UFW reports active.'))
    elif re.search(r'^Status:\\s*inactive\\s*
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
        self.mic_stream_worker = None
        self.voice_output_item_id = None
        self.voice_output_content_index = 0
        self.voice_output_duration_ms = 0
        self.voice_playback_started_at = None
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
        self.file_tools_button = QPushButton('File tools')
        self.file_tools_button.setToolTip('Create folders, rename or move files, and delete files with confirmation. Limited to your home folder.')
        self.file_tools_button.clicked.connect(self.open_file_tools)
        self.workflows_button = QPushButton('Workflows')
        self.workflows_button.setToolTip('Create and run approved desktop workflows using allowlisted applications.')
        self.workflows_button.clicked.connect(self.open_workflows)
        self.settings_button = QPushButton('Settings')
        self.settings_button.clicked.connect(self.open_settings)
        self.new_chat_button = QPushButton('New chat')
        self.new_chat_button.clicked.connect(self.new_chat)
        self.export_button = QPushButton('Export chat')
        self.export_button.clicked.connect(self.export_chat)
        self.image_button = QPushButton('Attach image')
        self.image_button.clicked.connect(self.attach_image)
        self.screen_button = QPushButton('Capture screen')
        self.screen_button.setToolTip('Capture a screen image for review. Nothing is sent until you explicitly send your message.')
        self.screen_button.clicked.connect(self.capture_screen)
        self.pdf_button = QPushButton('Attach PDF')
        self.pdf_button.clicked.connect(self.attach_pdf)
        self.voice_button = QPushButton('Record voice')
        self.voice_button.setToolTip('Record speech, transcribe it, then review the text before sending.')
        self.voice_button.clicked.connect(self.toggle_voice_input)
        self.conversation_voice_button = QPushButton('Voice conversation')
        self.conversation_voice_button.setToolTip('Start a live microphone stream. Automatic speech detection creates turns; speaking while Paksa AI talks interrupts playback.')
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
        top.addWidget(self.file_tools_button)
        top.addWidget(self.workflows_button)
        top.addWidget(self.settings_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.image_button)
        bottom.addWidget(self.screen_button)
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
        self.chatgpt_profile = QSettings('PaksaIT', 'PaksaAI').value('chatgpt_profile', {})
        if isinstance(self.chatgpt_profile, str):
            try:
                self.chatgpt_profile = json.loads(self.chatgpt_profile)
            except json.JSONDecodeError:
                self.chatgpt_profile = {}
        self.chatgpt_signin_worker = None
        self.chatgpt_signin_button = QPushButton('Continue with ChatGPT')
        self.chatgpt_signin_button.clicked.connect(self.toggle_chatgpt_signin)
        self.open_chatgpt_button = QPushButton('Open ChatGPT Free')
        self.open_chatgpt_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/')))
        self.chatgpt_account_label = QLabel('Free local assistant')
        self.manage_usage_button = QPushButton('Manage usage')
        self.manage_usage_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/settings/usage')))
        self.manage_usage_button.setVisible(False)
        if self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Disconnect ChatGPT')
            self.chatgpt_account_label.setText(('ChatGPT plan connected: ' if self.chatgpt_profile.get('sharing') else 'ChatGPT signed in: ') + self.chatgpt_profile.get('email', 'account'))
            self.manage_usage_button.setVisible(bool(self.chatgpt_profile.get('sharing')))
        account_row = QHBoxLayout()
        account_row.addWidget(self.chatgpt_signin_button)
        account_row.addWidget(self.open_chatgpt_button)
        account_row.addWidget(self.chatgpt_account_label)
        account_row.addWidget(self.manage_usage_button)
        account_row.addStretch(1)
        layout.insertLayout(1, account_row)
        self.append('Paksa AI', 'Welcome to Paksa AI Free. Basic OS assistance works locally without an API key. Type “help” to see what I can do. Connect ChatGPT or add your own API key for general cloud AI chat.')

    def append(self, speaker, text):
        self.transcript.appendPlainText(speaker + '\n' + text + '\n')

    def toggle_chatgpt_signin(self):
        if self.chatgpt_profile.get('client_id'):
            answer = QMessageBox.question(
                self, 'Disconnect ChatGPT',
                'Disconnect this ChatGPT account from Paksa AI on this device?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            client_id = self.chatgpt_profile.get('client_id', '')
            try:
                secure_keyring()
                keyring.delete_password(KEYRING_SERVICE, _chatgpt_token_key(client_id))
            except keyring.errors.PasswordDeleteError:
                pass
            except Exception as exc:
                QMessageBox.warning(self, 'Could not disconnect', str(exc))
                return
            self.chatgpt_profile = {}
            QSettings('PaksaIT', 'PaksaAI').remove('chatgpt_profile')
            self.chatgpt_signin_button.setText('Continue with ChatGPT')
            self.chatgpt_account_label.setText('Free local assistant')
            self.manage_usage_button.setVisible(False)
            self.status.setText('ChatGPT disconnected; local assistant remains available')
            return
        if self.chatgpt_signin_worker and self.chatgpt_signin_worker.isRunning():
            return
        settings = QSettings('PaksaIT', 'PaksaAI')
        host_id = settings.value('chatgpt_host_id', '')
        if not host_id:
            host_id = 'urn:uuid:' + str(uuid.uuid4())
            settings.setValue('chatgpt_host_id', host_id)
        self.chatgpt_signin_button.setEnabled(False)
        self.chatgpt_signin_button.setText('Opening ChatGPT…')
        self.status.setText('Waiting for secure ChatGPT sign-in…')
        self.chatgpt_signin_worker = ChatGPTSignInWorker(host_id)
        self.chatgpt_signin_worker.authorization_url.connect(self.open_chatgpt_authorization)
        self.chatgpt_signin_worker.succeeded.connect(self.on_chatgpt_signed_in)
        self.chatgpt_signin_worker.failed.connect(self.on_chatgpt_signin_failed)
        self.chatgpt_signin_worker.finished.connect(self.on_chatgpt_signin_finished)
        self.chatgpt_signin_worker.start()

    def open_chatgpt_authorization(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, 'Could not open browser', 'Open this address in your browser to continue:\n' + url)

    def on_chatgpt_signed_in(self, profile):
        self.chatgpt_profile = profile
        QSettings('PaksaIT', 'PaksaAI').setValue('chatgpt_profile', json.dumps(profile))
        self.chatgpt_signin_button.setText('Disconnect ChatGPT')
        self.chatgpt_account_label.setText(
            ('ChatGPT plan connected: ' if profile.get('sharing') else 'ChatGPT signed in: ')
            + profile.get('email', 'account')
        )
        self.manage_usage_button.setVisible(bool(profile.get('sharing')))
        if profile.get('sharing'):
            self.append('Paksa AI', 'ChatGPT account connected. Eligible AI requests can use your authorized ChatGPT plan allowance. Manage app usage in ChatGPT Settings.')
            self.status.setText('ChatGPT plan connected')
        else:
            self.append('Paksa AI', 'ChatGPT sign-in succeeded. This account has not authorized ChatGPT plan usage; free local OS assistance remains available. ChatGPT plan usage in this open-source integration currently requires an eligible Plus or Pro plan.')
            self.status.setText('Signed in — free local mode')
        self.chatgpt_signin_button.setEnabled(True)

    def on_chatgpt_signin_failed(self, error):
        self.status.setText('ChatGPT sign-in not completed')
        QMessageBox.warning(self, 'ChatGPT sign-in', error)

    def on_chatgpt_signin_finished(self):
        self.chatgpt_signin_button.setEnabled(True)
        if not self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Continue with ChatGPT')

    def open_file_tools(self):
        FileToolsDialog(self).exec()


    def open_workflows(self):
        DesktopWorkflowDialog(self).exec()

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

    def capture_screen(self):
        """Capture the primary display only after an explicit request and review."""
        screen = QApplication.primaryScreen()
        if screen is None:
            QMessageBox.warning(self, 'Screen capture unavailable', 'No desktop display is available to capture.')
            return
        if QMessageBox.question(
            self, 'Capture desktop screen',
            'The screenshot may contain private messages, passwords, financial details or other sensitive information. '
            'Capture the primary display now? You will be able to review it before attaching; it will not be sent automatically.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            pixmap = screen.grabWindow(0)
            if pixmap.isNull():
                raise RuntimeError(
                    'The desktop compositor did not provide a screenshot. On Wayland, screen capture may require '
                    'a desktop portal or compositor permission that is not available in this session.'
                )
            if pixmap.width() > 1600 or pixmap.height() > 1200:
                pixmap = pixmap.scaled(
                    1600, 1200, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            preview = QDialog(self)
            preview.setWindowTitle('Paksa AI — Review screen capture')
            preview.setMinimumSize(560, 380)
            note = QLabel(
                'Review the screenshot carefully. It may expose private information to the cloud model '
                'if you later send it. Close this window to discard it.'
            )
            note.setWordWrap(True)
            image = QLabel()
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setPixmap(pixmap)
            image.setMinimumSize(480, 280)
            image.setScaledContents(False)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
            )
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Attach for next message')
            buttons.accepted.connect(preview.accept)
            buttons.rejected.connect(preview.reject)
            layout = QVBoxLayout(preview)
            layout.addWidget(note)
            layout.addWidget(image, 1)
            layout.addWidget(buttons)
            if preview.exec() != QDialog.DialogCode.Accepted:
                self.status.setText('Screen capture discarded')
                return
            from PyQt6.QtCore import QBuffer, QByteArray, QIODevice
            data = QByteArray()
            buffer = QBuffer(data)
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                raise RuntimeError('Could not prepare the screenshot for attachment.')
            saved = pixmap.save(buffer, 'PNG')
            buffer.close()
            if not saved or not data:
                raise RuntimeError('Could not encode the screenshot as PNG.')
            encoded = base64.b64encode(bytes(data)).decode('ascii')
            self.pending_attachments.append({
                'type': 'input_image',
                'image_url': 'data:image/png;base64,' + encoded,
                'detail': 'auto',
            })
            self.status.setText('Screen capture attached for your next message')
        except Exception as exc:
            QMessageBox.warning(self, 'Could not capture screen', str(exc))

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
            self.voice_output_item_id = None
            self.voice_playback_started_at = None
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
        self.voice_playback_started_at = None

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
            self.status.setText('Opening live Realtime voice session…')
            self.voice_session_worker = PersistentVoiceSessionWorker(
                api_key, self.voice_selector.currentText(), self.build_voice_context()
            )
            self.voice_session_worker.ready.connect(self.on_voice_session_ready)
            self.voice_session_worker.turn_completed.connect(self.on_voice_session_turn_completed)
            self.voice_session_worker.speech_started.connect(self.on_voice_session_speech_started)
            self.voice_session_worker.failed.connect(self.on_voice_session_failure)
            self.voice_session_worker.finished.connect(self.on_voice_session_ended)
            self.voice_session_worker.start()
            return
        if not self.voice_session_active:
            return
        if self.mic_stream_worker is None:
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
        if self.mic_stream_worker is not None:
            return
        worker = MicrophoneStreamWorker()
        worker.audio_chunk.connect(self.voice_session_worker.queue_audio)
        worker.failed.connect(self.on_microphone_stream_failure)
        worker.finished.connect(self.on_microphone_stream_finished)
        self.mic_stream_worker = worker
        worker.start()
        self.conversation_voice_button.setText('Mute microphone')
        self.status.setText('Live microphone active — speak naturally; silence ends each turn')

    def finish_voice_session_recording(self):
        worker = self.mic_stream_worker
        self.mic_stream_worker = None
        if worker is not None:
            worker.stop_stream()
            worker.wait(2500)
            # Append a short silence tail so server VAD can close a phrase
            # when the user mutes the microphone mid-turn.
            if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
                self.voice_session_worker.queue_audio(b'\\x00' * 33600)
        self.conversation_voice_button.setText('Resume microphone')
        self.status.setText('Microphone muted — voice session remains connected')

    def on_microphone_stream_failure(self, error):
        self.finish_voice_session_recording()
        QMessageBox.warning(self, 'Microphone streaming failed', error)

    def on_microphone_stream_finished(self):
        if self.mic_stream_worker is not None and not self.mic_stream_worker.isRunning():
            self.mic_stream_worker = None
            if self.voice_session_active:
                self.conversation_voice_button.setText('Resume microphone')

    def on_voice_session_speech_started(self):
        # Stop local playback immediately. WebSocket playback duration is estimated
        # from the local player clock and used to truncate unheard audio server-side.
        if self.playback_process is not None and self.playback_process.poll() is None:
            elapsed_ms = 0
            if self.voice_playback_started_at is not None:
                elapsed_ms = int((time.monotonic() - self.voice_playback_started_at) * 1000)
            elapsed_ms = min(max(0, elapsed_ms), self.voice_output_duration_ms)
            item_id = self.voice_output_item_id
            content_index = self.voice_output_content_index
            self.stop_audio()
            if item_id and self.voice_session_worker is not None:
                self.voice_session_worker.truncate_output(item_id, content_index, elapsed_ms)
        self.status.setText('You are speaking — Paksa AI is listening')

    def on_voice_session_turn_completed(
        self, transcript, answer_transcript, audio_path, item_id, content_index, duration_ms
    ):
        if transcript:
            self.messages.append({'role': 'user', 'content': [{'type': 'input_text', 'text': transcript}]})
            self.append('You (voice)', transcript)
        answer = answer_transcript or '[Spoken response generated by Paksa AI]'
        self.messages.append({'role': 'assistant', 'content': answer})
        self.append('Paksa AI (voice)', answer)
        self.speech_path = audio_path
        self.voice_output_item_id = item_id
        self.voice_output_content_index = content_index
        self.voice_output_duration_ms = duration_ms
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
            self.voice_playback_started_at = time.monotonic()
            self.stop_audio_button.setEnabled(True)
            self.status.setText('Playing response — speak to interrupt')
            self.playback_timer.start()
        except Exception as exc:
            self.cleanup_speech_file()
            QMessageBox.warning(self, 'Playback failed', str(exc))

    def on_voice_session_failure(self, error):
        self.finish_voice_session_recording()
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Voice session failed')
        self.status.setText('Voice session failed')
        QMessageBox.warning(self, 'Voice conversation failed', error)

    def end_voice_session(self):
        self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.status.setText('Closing voice session…')
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Closing…')
        self.end_voice_session_button.setEnabled(False)

    def on_voice_session_ended(self):
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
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
        if self.chatgpt_signin_worker is not None and self.chatgpt_signin_worker.isRunning():
            self.chatgpt_signin_worker.requestInterruption()
            self.chatgpt_signin_worker.wait(1500)
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.voice_session_worker.wait(2500)
        self.stop_audio()
        super().closeEvent(event)

    def send_message(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        local_handled, local_answer = handle_local_command(prompt)
        if local_handled:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': local_answer})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant', local_answer)
            self.prompt.clear()
            self.status.setText('Local task completed')
            return
        auth_type = None
        api_key = None
        if self.chatgpt_profile.get('client_id') and self.chatgpt_profile.get('sharing'):
            auth_type = 'chatgpt'
        else:
            try:
                secure_keyring()
                api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
                if api_key:
                    auth_type = 'api'
            except Exception:
                api_key = None
        if not auth_type:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': 'Free local mode can handle basic Paksa OS tasks. Type help to see commands.'})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant',
                'I can handle basic Paksa OS tasks locally without an API key. Type “help” to see available commands. For general AI chat, connect an eligible ChatGPT plan or add your own OpenAI API key in Settings.')
            self.status.setText('Free local mode — no cloud AI connection')
            self.prompt.clear()
            return
        model = QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL)
        user_content = [{'type': 'input_text', 'text': prompt}]
        user_content.extend(self.pending_attachments)
        self.messages.append({'role': 'user', 'content': user_content})
        self.append('You', prompt + (' [with ' + str(len(self.pending_attachments)) + ' attachment(s)]' if self.pending_attachments else ''))
        self.pending_attachments.clear()
        self.prompt.clear()
        self.send_button.setEnabled(False)
        self.status.setText('Thinking with ' + ('your ChatGPT plan…' if auth_type == 'chatgpt' else 'OpenAI API…'))
        self.worker = ResponseWorker(api_key, model, list(self.messages), auth_type=auth_type, profile=self.chatgpt_profile)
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
    app.setDesktopFileName('paksa-ai')  # gives the window its own icon
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main()), firewall, re.I | re.M):
        findings.append(('WARN', 'Host firewall', 'UFW reports inactive. Review firewall policy before enabling it; remote access rules matter.'))
    else:
        findings.append(('REVIEW', 'Host firewall', firewall[:350].replace('\\n', ' ')))

    apparmor = check('apparmor', ['aa-status'])
    if apparmor is None:
        findings.append(('WARN', 'AppArmor', 'AppArmor status could not be verified.'))
    elif re.search(r'profiles are in enforce mode', apparmor, re.I):
        findings.append(('PASS', 'AppArmor', next((line.strip() for line in apparmor.splitlines() if 'profiles are in enforce mode' in line), 'Enforcement is reported.')))
    else:
        findings.append(('REVIEW', 'AppArmor', 'AppArmor responded, but enforce-mode status needs review.'))

    secure_boot = check('secure boot', ['mokutil', '--sb-state'])
    if secure_boot is None:
        findings.append(('UNKNOWN', 'Secure Boot', 'Firmware Secure Boot state could not be read.'))
    elif re.search(r'SecureBoot enabled', secure_boot, re.I):
        findings.append(('PASS', 'Secure Boot', 'Firmware reports Secure Boot enabled.'))
    elif re.search(r'SecureBoot disabled', secure_boot, re.I):
        findings.append(('WARN', 'Secure Boot', 'Firmware reports Secure Boot disabled.'))
    else:
        findings.append(('REVIEW', 'Secure Boot', secure_boot[:250].replace('\\n', ' ')))

    updates = check('automatic updates', ['systemctl', 'is-enabled', 'apt-daily-upgrade.timer'])
    if updates is None:
        findings.append(('UNKNOWN', 'Automatic updates', 'Could not verify apt-daily-upgrade.timer.'))
    elif updates.strip() in ('enabled', 'static', 'indirect'):
        findings.append(('PASS', 'Automatic updates', 'apt-daily-upgrade.timer is ' + updates.strip() + '.'))
    else:
        findings.append(('WARN', 'Automatic updates', 'apt-daily-upgrade.timer reports: ' + updates.strip()[:120]))

    ssh = check('SSH service', ['systemctl', 'is-active', 'ssh'])
    if ssh is None:
        findings.append(('UNKNOWN', 'SSH service', 'Could not determine whether the SSH service is active.'))
    elif ssh.strip() == 'active':
        findings.append(('REVIEW', 'SSH service', 'SSH service is active. Confirm that remote access is intentional and secured.'))
    else:
        findings.append(('PASS', 'SSH service', 'SSH service is not active (' + ssh.strip() + ').'))

    listeners = check('listening ports', ['ss', '-H', '-lnt'])
    if listeners is None:
        findings.append(('UNKNOWN', 'Listening TCP ports', 'Could not inspect listening TCP sockets.'))
    else:
        rows = [line.strip() for line in listeners.splitlines() if line.strip()]
        findings.append(('REVIEW' if rows else 'PASS', 'Listening TCP ports',
                         ('Review local TCP listeners; this does not prove internet exposure:\\n' + '\\n'.join(rows[:15]))
                         if rows else 'No listening TCP sockets were reported.'))

    try:
        simulated = _run_local_command(['apt-get', '-s', 'upgrade'], timeout=35)
        packages = [line[5:].split()[0] for line in simulated.splitlines() if line.startswith('Inst ')]
        findings.append(('WARN' if packages else 'PASS', 'Pending package updates',
                         str(len(packages)) + ' package update(s) listed by a read-only apt simulation.' if packages
                         else 'No package upgrades listed by the read-only apt simulation.'))
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        findings.append(('UNKNOWN', 'Pending package updates', 'Could not check package updates: ' + str(exc)[:180]))

    counts = {level: sum(1 for item in findings if item[0] == level) for level in ('PASS', 'WARN', 'REVIEW', 'UNKNOWN')}
    lines = [
        'PAKSA OS — READ-ONLY SECURITY POSTURE CHECK',
        'This is a basic local configuration review, not a penetration test or guarantee of security.',
        'No settings were changed and no services were started or stopped.',
        '',
        'Summary: ' + ', '.join(level + ' ' + str(counts[level]) for level in counts),
        '',
    ]
    for level, label, detail in findings:
        lines.extend([level + ' — ' + label, detail, ''])
    lines.append('Recommended: review WARN/REVIEW/UNKNOWN findings, install updates from trusted signed repositories, keep backups, and investigate unexpected listeners.')
    return '\\n'.join(lines)


class SecurityCheckDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Paksa AI — Security check')
        self.resize(680, 520)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setPlaceholderText('Run a read-only security posture check.')
        run_button = QPushButton('Run security check')
        copy_button = QPushButton('Copy report')
        close_button = QPushButton('Close')
        run_button.clicked.connect(self.run_check)
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(self.report.toPlainText()))
        close_button.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addWidget(run_button)
        buttons.addWidget(copy_button)
        buttons.addStretch(1)
        buttons.addWidget(close_button)
        layout = QVBoxLayout(self)
        note = QLabel('Checks common protections without changing settings or requesting administrator privileges. Some checks may be unavailable on other Linux configurations.')
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addWidget(self.report, 1)
        layout.addLayout(buttons)

    def run_check(self):
        self.report.setPlainText('Checking local security posture…')
        QApplication.processEvents()
        try:
            self.report.setPlainText(_security_audit())
        except Exception as exc:
            self.report.setPlainText('Security check could not complete: ' + str(exc))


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
        self.mic_stream_worker = None
        self.voice_output_item_id = None
        self.voice_output_content_index = 0
        self.voice_output_duration_ms = 0
        self.voice_playback_started_at = None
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
        self.file_tools_button = QPushButton('File tools')
        self.file_tools_button.setToolTip('Create folders, rename or move files, and delete files with confirmation. Limited to your home folder.')
        self.file_tools_button.clicked.connect(self.open_file_tools)
        self.workflows_button = QPushButton('Workflows')
        self.workflows_button.setToolTip('Create and run approved desktop workflows using allowlisted applications.')
        self.workflows_button.clicked.connect(self.open_workflows)
        self.settings_button = QPushButton('Settings')
        self.settings_button.clicked.connect(self.open_settings)
        self.new_chat_button = QPushButton('New chat')
        self.new_chat_button.clicked.connect(self.new_chat)
        self.export_button = QPushButton('Export chat')
        self.export_button.clicked.connect(self.export_chat)
        self.image_button = QPushButton('Attach image')
        self.image_button.clicked.connect(self.attach_image)
        self.screen_button = QPushButton('Capture screen')
        self.screen_button.setToolTip('Capture a screen image for review. Nothing is sent until you explicitly send your message.')
        self.screen_button.clicked.connect(self.capture_screen)
        self.pdf_button = QPushButton('Attach PDF')
        self.pdf_button.clicked.connect(self.attach_pdf)
        self.voice_button = QPushButton('Record voice')
        self.voice_button.setToolTip('Record speech, transcribe it, then review the text before sending.')
        self.voice_button.clicked.connect(self.toggle_voice_input)
        self.conversation_voice_button = QPushButton('Voice conversation')
        self.conversation_voice_button.setToolTip('Start a live microphone stream. Automatic speech detection creates turns; speaking while Paksa AI talks interrupts playback.')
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
        top.addWidget(self.file_tools_button)
        top.addWidget(self.workflows_button)
        top.addWidget(self.settings_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.image_button)
        bottom.addWidget(self.screen_button)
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
        self.chatgpt_profile = QSettings('PaksaIT', 'PaksaAI').value('chatgpt_profile', {})
        if isinstance(self.chatgpt_profile, str):
            try:
                self.chatgpt_profile = json.loads(self.chatgpt_profile)
            except json.JSONDecodeError:
                self.chatgpt_profile = {}
        self.chatgpt_signin_worker = None
        self.chatgpt_signin_button = QPushButton('Continue with ChatGPT')
        self.chatgpt_signin_button.clicked.connect(self.toggle_chatgpt_signin)
        self.open_chatgpt_button = QPushButton('Open ChatGPT Free')
        self.open_chatgpt_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/')))
        self.chatgpt_account_label = QLabel('Free local assistant')
        self.manage_usage_button = QPushButton('Manage usage')
        self.manage_usage_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://chatgpt.com/settings/usage')))
        self.manage_usage_button.setVisible(False)
        if self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Disconnect ChatGPT')
            self.chatgpt_account_label.setText(('ChatGPT plan connected: ' if self.chatgpt_profile.get('sharing') else 'ChatGPT signed in: ') + self.chatgpt_profile.get('email', 'account'))
            self.manage_usage_button.setVisible(bool(self.chatgpt_profile.get('sharing')))
        account_row = QHBoxLayout()
        account_row.addWidget(self.chatgpt_signin_button)
        account_row.addWidget(self.open_chatgpt_button)
        account_row.addWidget(self.chatgpt_account_label)
        account_row.addWidget(self.manage_usage_button)
        account_row.addStretch(1)
        layout.insertLayout(1, account_row)
        self.append('Paksa AI', 'Welcome to Paksa AI Free. Basic OS assistance works locally without an API key. Type “help” to see what I can do. Connect ChatGPT or add your own API key for general cloud AI chat.')

    def append(self, speaker, text):
        self.transcript.appendPlainText(speaker + '\n' + text + '\n')

    def toggle_chatgpt_signin(self):
        if self.chatgpt_profile.get('client_id'):
            answer = QMessageBox.question(
                self, 'Disconnect ChatGPT',
                'Disconnect this ChatGPT account from Paksa AI on this device?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            client_id = self.chatgpt_profile.get('client_id', '')
            try:
                secure_keyring()
                keyring.delete_password(KEYRING_SERVICE, _chatgpt_token_key(client_id))
            except keyring.errors.PasswordDeleteError:
                pass
            except Exception as exc:
                QMessageBox.warning(self, 'Could not disconnect', str(exc))
                return
            self.chatgpt_profile = {}
            QSettings('PaksaIT', 'PaksaAI').remove('chatgpt_profile')
            self.chatgpt_signin_button.setText('Continue with ChatGPT')
            self.chatgpt_account_label.setText('Free local assistant')
            self.manage_usage_button.setVisible(False)
            self.status.setText('ChatGPT disconnected; local assistant remains available')
            return
        if self.chatgpt_signin_worker and self.chatgpt_signin_worker.isRunning():
            return
        settings = QSettings('PaksaIT', 'PaksaAI')
        host_id = settings.value('chatgpt_host_id', '')
        if not host_id:
            host_id = 'urn:uuid:' + str(uuid.uuid4())
            settings.setValue('chatgpt_host_id', host_id)
        self.chatgpt_signin_button.setEnabled(False)
        self.chatgpt_signin_button.setText('Opening ChatGPT…')
        self.status.setText('Waiting for secure ChatGPT sign-in…')
        self.chatgpt_signin_worker = ChatGPTSignInWorker(host_id)
        self.chatgpt_signin_worker.authorization_url.connect(self.open_chatgpt_authorization)
        self.chatgpt_signin_worker.succeeded.connect(self.on_chatgpt_signed_in)
        self.chatgpt_signin_worker.failed.connect(self.on_chatgpt_signin_failed)
        self.chatgpt_signin_worker.finished.connect(self.on_chatgpt_signin_finished)
        self.chatgpt_signin_worker.start()

    def open_chatgpt_authorization(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, 'Could not open browser', 'Open this address in your browser to continue:\n' + url)

    def on_chatgpt_signed_in(self, profile):
        self.chatgpt_profile = profile
        QSettings('PaksaIT', 'PaksaAI').setValue('chatgpt_profile', json.dumps(profile))
        self.chatgpt_signin_button.setText('Disconnect ChatGPT')
        self.chatgpt_account_label.setText(
            ('ChatGPT plan connected: ' if profile.get('sharing') else 'ChatGPT signed in: ')
            + profile.get('email', 'account')
        )
        self.manage_usage_button.setVisible(bool(profile.get('sharing')))
        if profile.get('sharing'):
            self.append('Paksa AI', 'ChatGPT account connected. Eligible AI requests can use your authorized ChatGPT plan allowance. Manage app usage in ChatGPT Settings.')
            self.status.setText('ChatGPT plan connected')
        else:
            self.append('Paksa AI', 'ChatGPT sign-in succeeded. This account has not authorized ChatGPT plan usage; free local OS assistance remains available. ChatGPT plan usage in this open-source integration currently requires an eligible Plus or Pro plan.')
            self.status.setText('Signed in — free local mode')
        self.chatgpt_signin_button.setEnabled(True)

    def on_chatgpt_signin_failed(self, error):
        self.status.setText('ChatGPT sign-in not completed')
        QMessageBox.warning(self, 'ChatGPT sign-in', error)

    def on_chatgpt_signin_finished(self):
        self.chatgpt_signin_button.setEnabled(True)
        if not self.chatgpt_profile.get('client_id'):
            self.chatgpt_signin_button.setText('Continue with ChatGPT')

    def open_file_tools(self):
        FileToolsDialog(self).exec()


    def open_workflows(self):
        DesktopWorkflowDialog(self).exec()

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

    def capture_screen(self):
        """Capture the primary display only after an explicit request and review."""
        screen = QApplication.primaryScreen()
        if screen is None:
            QMessageBox.warning(self, 'Screen capture unavailable', 'No desktop display is available to capture.')
            return
        if QMessageBox.question(
            self, 'Capture desktop screen',
            'The screenshot may contain private messages, passwords, financial details or other sensitive information. '
            'Capture the primary display now? You will be able to review it before attaching; it will not be sent automatically.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            pixmap = screen.grabWindow(0)
            if pixmap.isNull():
                raise RuntimeError(
                    'The desktop compositor did not provide a screenshot. On Wayland, screen capture may require '
                    'a desktop portal or compositor permission that is not available in this session.'
                )
            if pixmap.width() > 1600 or pixmap.height() > 1200:
                pixmap = pixmap.scaled(
                    1600, 1200, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            preview = QDialog(self)
            preview.setWindowTitle('Paksa AI — Review screen capture')
            preview.setMinimumSize(560, 380)
            note = QLabel(
                'Review the screenshot carefully. It may expose private information to the cloud model '
                'if you later send it. Close this window to discard it.'
            )
            note.setWordWrap(True)
            image = QLabel()
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setPixmap(pixmap)
            image.setMinimumSize(480, 280)
            image.setScaledContents(False)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
            )
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Attach for next message')
            buttons.accepted.connect(preview.accept)
            buttons.rejected.connect(preview.reject)
            layout = QVBoxLayout(preview)
            layout.addWidget(note)
            layout.addWidget(image, 1)
            layout.addWidget(buttons)
            if preview.exec() != QDialog.DialogCode.Accepted:
                self.status.setText('Screen capture discarded')
                return
            from PyQt6.QtCore import QBuffer, QByteArray, QIODevice
            data = QByteArray()
            buffer = QBuffer(data)
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                raise RuntimeError('Could not prepare the screenshot for attachment.')
            saved = pixmap.save(buffer, 'PNG')
            buffer.close()
            if not saved or not data:
                raise RuntimeError('Could not encode the screenshot as PNG.')
            encoded = base64.b64encode(bytes(data)).decode('ascii')
            self.pending_attachments.append({
                'type': 'input_image',
                'image_url': 'data:image/png;base64,' + encoded,
                'detail': 'auto',
            })
            self.status.setText('Screen capture attached for your next message')
        except Exception as exc:
            QMessageBox.warning(self, 'Could not capture screen', str(exc))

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
            self.voice_output_item_id = None
            self.voice_playback_started_at = None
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
        self.voice_playback_started_at = None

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
            self.status.setText('Opening live Realtime voice session…')
            self.voice_session_worker = PersistentVoiceSessionWorker(
                api_key, self.voice_selector.currentText(), self.build_voice_context()
            )
            self.voice_session_worker.ready.connect(self.on_voice_session_ready)
            self.voice_session_worker.turn_completed.connect(self.on_voice_session_turn_completed)
            self.voice_session_worker.speech_started.connect(self.on_voice_session_speech_started)
            self.voice_session_worker.failed.connect(self.on_voice_session_failure)
            self.voice_session_worker.finished.connect(self.on_voice_session_ended)
            self.voice_session_worker.start()
            return
        if not self.voice_session_active:
            return
        if self.mic_stream_worker is None:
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
        if self.mic_stream_worker is not None:
            return
        worker = MicrophoneStreamWorker()
        worker.audio_chunk.connect(self.voice_session_worker.queue_audio)
        worker.failed.connect(self.on_microphone_stream_failure)
        worker.finished.connect(self.on_microphone_stream_finished)
        self.mic_stream_worker = worker
        worker.start()
        self.conversation_voice_button.setText('Mute microphone')
        self.status.setText('Live microphone active — speak naturally; silence ends each turn')

    def finish_voice_session_recording(self):
        worker = self.mic_stream_worker
        self.mic_stream_worker = None
        if worker is not None:
            worker.stop_stream()
            worker.wait(2500)
            # Append a short silence tail so server VAD can close a phrase
            # when the user mutes the microphone mid-turn.
            if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
                self.voice_session_worker.queue_audio(b'\\x00' * 33600)
        self.conversation_voice_button.setText('Resume microphone')
        self.status.setText('Microphone muted — voice session remains connected')

    def on_microphone_stream_failure(self, error):
        self.finish_voice_session_recording()
        QMessageBox.warning(self, 'Microphone streaming failed', error)

    def on_microphone_stream_finished(self):
        if self.mic_stream_worker is not None and not self.mic_stream_worker.isRunning():
            self.mic_stream_worker = None
            if self.voice_session_active:
                self.conversation_voice_button.setText('Resume microphone')

    def on_voice_session_speech_started(self):
        # Stop local playback immediately. WebSocket playback duration is estimated
        # from the local player clock and used to truncate unheard audio server-side.
        if self.playback_process is not None and self.playback_process.poll() is None:
            elapsed_ms = 0
            if self.voice_playback_started_at is not None:
                elapsed_ms = int((time.monotonic() - self.voice_playback_started_at) * 1000)
            elapsed_ms = min(max(0, elapsed_ms), self.voice_output_duration_ms)
            item_id = self.voice_output_item_id
            content_index = self.voice_output_content_index
            self.stop_audio()
            if item_id and self.voice_session_worker is not None:
                self.voice_session_worker.truncate_output(item_id, content_index, elapsed_ms)
        self.status.setText('You are speaking — Paksa AI is listening')

    def on_voice_session_turn_completed(
        self, transcript, answer_transcript, audio_path, item_id, content_index, duration_ms
    ):
        if transcript:
            self.messages.append({'role': 'user', 'content': [{'type': 'input_text', 'text': transcript}]})
            self.append('You (voice)', transcript)
        answer = answer_transcript or '[Spoken response generated by Paksa AI]'
        self.messages.append({'role': 'assistant', 'content': answer})
        self.append('Paksa AI (voice)', answer)
        self.speech_path = audio_path
        self.voice_output_item_id = item_id
        self.voice_output_content_index = content_index
        self.voice_output_duration_ms = duration_ms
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
            self.voice_playback_started_at = time.monotonic()
            self.stop_audio_button.setEnabled(True)
            self.status.setText('Playing response — speak to interrupt')
            self.playback_timer.start()
        except Exception as exc:
            self.cleanup_speech_file()
            QMessageBox.warning(self, 'Playback failed', str(exc))

    def on_voice_session_failure(self, error):
        self.finish_voice_session_recording()
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Voice session failed')
        self.status.setText('Voice session failed')
        QMessageBox.warning(self, 'Voice conversation failed', error)

    def end_voice_session(self):
        self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.status.setText('Closing voice session…')
        self.voice_session_active = False
        self.conversation_voice_button.setEnabled(False)
        self.conversation_voice_button.setText('Closing…')
        self.end_voice_session_button.setEnabled(False)

    def on_voice_session_ended(self):
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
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
        if self.chatgpt_signin_worker is not None and self.chatgpt_signin_worker.isRunning():
            self.chatgpt_signin_worker.requestInterruption()
            self.chatgpt_signin_worker.wait(1500)
        if self.mic_stream_worker is not None:
            self.finish_voice_session_recording()
        if self.voice_session_worker is not None and self.voice_session_worker.isRunning():
            self.voice_session_worker.stop_session()
            self.voice_session_worker.wait(2500)
        self.stop_audio()
        super().closeEvent(event)

    def send_message(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        local_handled, local_answer = handle_local_command(prompt)
        if local_handled:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': local_answer})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant', local_answer)
            self.prompt.clear()
            self.status.setText('Local task completed')
            return
        auth_type = None
        api_key = None
        if self.chatgpt_profile.get('client_id') and self.chatgpt_profile.get('sharing'):
            auth_type = 'chatgpt'
        else:
            try:
                secure_keyring()
                api_key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
                if api_key:
                    auth_type = 'api'
            except Exception:
                api_key = None
        if not auth_type:
            self.messages.append({'role': 'user', 'content': prompt})
            self.messages.append({'role': 'assistant', 'content': 'Free local mode can handle basic Paksa OS tasks. Type help to see commands.'})
            self.append('You', prompt)
            self.append('Paksa AI — Free local assistant',
                'I can handle basic Paksa OS tasks locally without an API key. Type “help” to see available commands. For general AI chat, connect an eligible ChatGPT plan or add your own OpenAI API key in Settings.')
            self.status.setText('Free local mode — no cloud AI connection')
            self.prompt.clear()
            return
        model = QSettings('PaksaIT', 'PaksaAI').value('model', DEFAULT_MODEL)
        user_content = [{'type': 'input_text', 'text': prompt}]
        user_content.extend(self.pending_attachments)
        self.messages.append({'role': 'user', 'content': user_content})
        self.append('You', prompt + (' [with ' + str(len(self.pending_attachments)) + ' attachment(s)]' if self.pending_attachments else ''))
        self.pending_attachments.clear()
        self.prompt.clear()
        self.send_button.setEnabled(False)
        self.status.setText('Thinking with ' + ('your ChatGPT plan…' if auth_type == 'chatgpt' else 'OpenAI API…'))
        self.worker = ResponseWorker(api_key, model, list(self.messages), auth_type=auth_type, profile=self.chatgpt_profile)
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
    app.setDesktopFileName('paksa-ai')  # gives the window its own icon
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())