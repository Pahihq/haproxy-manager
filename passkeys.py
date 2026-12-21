"""WebAuthn ceremonies for a single administrator account."""
import json
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from urllib.parse import urlsplit


class PasskeyError(ValueError):
    pass


class Passkeys:
    def __init__(self, path, origin, name, username):
        import webauthn
        from webauthn.helpers import structs
        from webauthn.helpers.exceptions import WebAuthnException

        self.api = webauthn
        self.structs = structs
        self.verify_error = WebAuthnException
        self.path = path
        self.origin = origin
        self.rp_id = urlsplit(origin).hostname
        self.name = name
        self.username = username
        self.user_id = name.encode()
        self.pending = {}
        self.lock = threading.Lock()
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS passkeys (id BLOB PRIMARY KEY, public_key BLOB NOT NULL, sign_count INTEGER NOT NULL)')

    def options(self, register, binding):
        s = self.structs
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            rows = db.execute('SELECT id FROM passkeys').fetchall()
            keys = [s.PublicKeyCredentialDescriptor(id=row[0]) for row in rows]
            if register:
                if len(keys) >= 16:
                    raise PasskeyError('Достигнут лимит ключей доступа.')
                options = self.api.generate_registration_options(
                    rp_id=self.rp_id, rp_name=self.name, user_id=self.user_id,
                    user_name=self.username, exclude_credentials=keys,
                    authenticator_selection=s.AuthenticatorSelectionCriteria(
                        resident_key=s.ResidentKeyRequirement.REQUIRED,
                        user_verification=s.UserVerificationRequirement.REQUIRED),
                )
            else:
                if not keys:
                    raise PasskeyError('Сначала войдите с паролем и добавьте ключ доступа.')
                options = self.api.generate_authentication_options(
                    rp_id=self.rp_id, allow_credentials=keys,
                    user_verification=s.UserVerificationRequirement.REQUIRED,
                )
            now = time.monotonic()
            self.pending = {key: value for key, value in self.pending.items() if value[3] > now}
            if len(self.pending) >= 512:
                raise PasskeyError('Слишком много запросов. Повторите позже.')
            request = secrets.token_urlsafe(24)
            self.pending[request] = (register, binding, options.challenge, now + 180)
            return {'request': request, 'options': json.loads(self.api.options_to_json(options))}

    def finish(self, register, binding, payload):
        request = payload.get('request')
        credential = payload.get('credential')
        if not isinstance(request, str) or not isinstance(credential, dict):
            raise PasskeyError('Некорректный ответ ключа доступа.')
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            pending = self.pending.get(request)
            if not pending or pending[:2] != (register, binding) or pending[3] <= time.monotonic():
                raise PasskeyError('Запрос устарел. Повторите действие.')
            del self.pending[request]
            expected = dict(credential=credential, expected_challenge=pending[2],
                            expected_origin=self.origin, expected_rp_id=self.rp_id,
                            require_user_verification=True)
            try:
                if register:
                    if db.execute('SELECT COUNT(*) FROM passkeys').fetchone()[0] >= 16:
                        raise PasskeyError('Достигнут лимит ключей доступа.')
                    result = self.api.verify_registration_response(**expected)
                    db.execute('INSERT INTO passkeys VALUES (?, ?, ?)',
                               (result.credential_id, result.credential_public_key, result.sign_count))
                    return
                parsed = self.api.helpers.parse_authentication_credential_json(credential)
                row = db.execute('SELECT public_key, sign_count FROM passkeys WHERE id = ?',
                                 (parsed.raw_id,)).fetchone()
                if not row or parsed.response.user_handle not in (None, self.user_id):
                    raise PasskeyError('Ключ доступа не распознан.')
                result = self.api.verify_authentication_response(
                    **expected, credential_public_key=row[0], credential_current_sign_count=row[1])
                db.execute('UPDATE passkeys SET sign_count = ? WHERE id = ?',
                           (result.new_sign_count, result.credential_id))
            except PasskeyError:
                raise
            except (self.verify_error, sqlite3.IntegrityError, ValueError, TypeError, KeyError) as exc:
                raise PasskeyError('Не удалось подтвердить ключ доступа.') from exc
