# smtp_server.py
import asyncio
import base64
import email

from db import store_mail, verify_user, is_user, get_user_id, create_user, user_pwd
from utils import load_config, generate_password, get_random_words
from minilog import mini_log

config = load_config()


class SMTPProtocol(asyncio.Protocol):
    def __init__(self):
        self.transport = None
        self.buffer = b""
        self.state = "GREETING"
        self.mail_from = None
        self.rcpt_to = []
        self.authenticated_user = None
        self._auth_step = None
        self.domain = config['app']['domain']
        self.admin = config['app']['admin']
        self.token = config['app']['token']
        self.auth_count = 0

    def connection_made(self, transport):
        self.transport = transport
        peer = transport.get_extra_info("peername")
        mini_log(f"SMTP connection from {peer}", level="INFO")
        self._send_line("220 SMTP Service Ready")

    def data_received(self, data: bytes):
        self.buffer += data
        while b"\r\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\r\n", 1)
            if self.state == "DATA":
                # Message handling (dot‑stuffing)
                if line == b".":
                    self._handle_message(self.current_message)
                    self.state = "COMMAND"
                    self._send_line("250 OK: message accepted")
                else:
                    if line.startswith(b".."):
                        # Double dot in line is really one dot
                        line = line[1:]
                    self.current_message += line + b"\r\n"
                continue

            self._process_command(line.decode(errors="ignore"))

    def connection_lost(self, exc):
        mini_log("SMTP connection closed", level="INFO")
        self.transport = None

    def _send_line(self, text: str) -> None:
        self.transport.write((text + "\r\n").encode())
        mini_log(f">> {text}", level="DEBUG")

    def _process_command(self, line: str) -> None:
        if not line:
            return

        mini_log(f"<< {line}", level="DEBUG")

        parts = line.strip().split()
        cmd = parts[0].upper()
        args = " ".join(parts[1:]) if len(parts) > 1 else ""

        if self._auth_step == "USER":
            try:
                username = base64.b64decode(parts[0]).decode()
            except Exception:
                self._send_line("501 Invalid username payload")
                self._auth_step = None
                return
            self._pending_username = username
            self._auth_step = "PASS"
            self._send_line("334 UGFzc3dvcmQ6")  # "Password:" in Base64
            return

        if self._auth_step == "PASS":
            try:
                password = base64.b64decode(parts[0]).decode()
            except Exception:
                self._send_line("501 Invalid password payload")
                self._auth_step = None
                return
            if verify_user(self._pending_username, password):
                self.authenticated_user = self._pending_username
                self._send_line("235 Authentication successful")
            else:
                self._send_line("535 Authentication failed")
            self._auth_step = None
            return

        if cmd in ("EHLO", "HELO"):
            self._hello()
        elif cmd == "HELP":
            self._help()
        elif cmd == "MAIL":
            self._mail(args)
        elif cmd == "RCPT":
            self._rcpt(args)
        elif cmd == "DATA":
            self._data()
        elif cmd == "RSET":
            self._rset()
        elif cmd == "NOOP":
            self._noop()
        elif cmd == "QUIT":
            self._quit()
        elif cmd == "VRFY":
            self._vrfy(args)
        elif cmd == "AUTH":
            self.auth_count += 1
            # TODO: authentication limits
            if self.auth_count > 1:
                # Disallow failure
                self.transport.close()
                return
            self._handle_auth(args)
        # Special commands (non RFC)
        elif cmd == "USERGEN":
            self._usergen(args)
        elif cmd == "PASSGEN":
            self._passgen(args)
        elif cmd == "USERADD":
            self._useradd(parts)
        elif cmd == "USERPWD":
            self._userpwd(parts)
        else:
            self._send_line(f"502 Command not implemented: {cmd}")

    def _handle_auth(self, arg_str: str) -> None:
        """
        Syntax:
            AUTH LOGIN
            AUTH LOGIN <base64(username)>
            AUTH PLAIN <base64(payload)>
            AUTH TOKEN <A-Za-z0-9>
        """
        parts = arg_str.split()
        if not parts:
            self._send_line("501 Missing mechanism")
            return

        mech = parts[0].upper()
        if mech == "LOGIN":
            # AUTH LOGIN
            if len(parts) == 1:
                self._auth_step = "USER"
                self._send_line("334 VXNlcm5hbWU6")  # "Username:" in Base64
                return
            if len(parts) == 2:
                try:
                    username = base64.b64decode(parts[1]).decode()
                except Exception:
                    self._send_line("501 Invalid username payload")
                    return
                self._pending_username = username
                self._auth_step = "PASS"
                self._send_line("334 UGFzc3dvcmQ6")  # "Password:" in Base64
                return
            self._send_line("501 Too many arguments for AUTH LOGIN")
            return

        elif mech == "PLAIN":
            if len(parts) != 2:
                self._send_line("501 PLAIN requires a single Base64 argument")
                return
            try:
                payload = base64.b64decode(parts[1])
                # Incoming Format: \0username\0password
                _, username, password = payload.split(b"\0")
                username = username.decode()
                password = password.decode()
            except Exception:
                self._send_line("501 Invalid PLAIN payload")
                return

            if verify_user(username, password):
                self.authenticated_user = username
                self._send_line("235 Authentication successful")
                self.auth_count = 0
            else:
                self._send_line("535 Authentication failed")
            return

        elif mech == "TOKEN":
            if len(parts) != 2:
                self._send_line("501 TOKEN requires a single alphanumeric argument")
            else:
                token = parts[1]
                if token.isalnum():
                    if token == self.token:
                        self.authenticated_user = self.admin
                        self._send_line("235 Authentication successful")
                    else:
                        self._send_line("535 Authentication failed")
                else:
                    self._send_line("501 Invalid TOKEN payload")
        else:
            self._send_line(f"504 Unrecognized authentication mechanism: {mech}")
        return

    def _handle_message(self, raw_bytes: bytes) -> None:
        try:
            msg = email.message_from_bytes(raw_bytes)
        except Exception as exc:
            self._send_line("501 Invalid message format")
            mini_log(f"Parsing error: {str(exc)}", level="ERROR")
            return

        # OK
        from_addr = msg.get("From", self.mail_from or "unknown")

        # OK
        subject = msg.get("Subject", "N/A")

        # Unique recipients (don't replicate same mail)
        self.rcpt_to = list(dict.fromkeys(self.rcpt_to))

        user_ids = []
        for r in self.rcpt_to:
            user_ids.append(get_user_id(r))

        n = 0
        for uid in user_ids:
            if uid <= 0:
                continue
            n += 1
            store_mail(uid, from_addr, subject, raw_bytes)

        mini_log(
            f"Saved messages - from: {from_addr} – subject: {subject} – recipients: {n} - totale recipients: {len(user_ids)}",
            level="INFO")

    def _hello(self) -> None:
        self._send_line("250-SMTP Service")
        # OK, Required!
        self._send_line("250-AUTH LOGIN PLAIN")
        self._send_line("250 HELP")

    def _help(self) -> None:
        self._send_line("250-EHLO")
        self._send_line("250-HELO")
        self._send_line("250-HELP This message")
        self._send_line("250-MAIL FROM:<local sender mailbox>")
        self._send_line("250-RCPT TO:<local recipient mailbox>")
        self._send_line("250-DATA <mail body>")
        self._send_line("250-RSET")
        self._send_line("250-NOOP")
        self._send_line("250-AUTH LOGIN")
        self._send_line("250-AUTH LOGIN <base64(username)>")
        self._send_line("250-AUTH PLAIN <base64(payload)>")
        self._send_line("250-AUTH TOKEN <A-Za-z0-9>")
        self._send_line("250-VRFY")
        self._send_line("250 QUIT")

    def _data(self) -> None:
        if not self.authenticated_user:
            self._send_line("530 Authentication required")
            return
        if not self.mail_from or not self.rcpt_to:
            self._send_line("503 Bad sequence of commands")
            return
        self.state = "DATA"
        self.current_message = b""
        self._send_line("354 End data with <CR><LF>.<CR><LF>")

    def _rset(self) -> None:
        self.mail_from = None
        self.rcpt_to.clear()
        self.state = "COMMAND"
        self._send_line("250 OK")

    def _noop(self) -> None:
        self._send_line("250 OK")

    def _quit(self) -> None:
        self._send_line("221 Bye")
        # Non standard, but we do it:
        self.transport.close()

    def _usergen(self, token: str) -> None:
        # USERGEN <token>
        if token != self.token:
            self._send_line("501 Invalid Token")
            return
        while True:
            choice = get_random_words(2)
            username = f"{choice[0]}.{choice[1]}@{self.domain}"
            if not is_user(username):
                break
        self._send_line(f"250 {username}")

    def _passgen(self, token: str) -> None:
        # PASSGEN <token>
        if token != self.token:
            self._send_line("501 Invalid Token")
            return
        password = generate_password()
        self._send_line(f"250 {password}")

    def _mail(self, args):
        if not self.authenticated_user:
            self._send_line("530 Authentication required")
            return

        if args.upper().startswith("FROM:"):
            self.mail_from = args[5:].strip("<>")
            if self.admin == self.authenticated_user:
                # Administrators don't need to match senders
                self._send_line("250 OK")
            else:
                # Other users may need to match
                if config['app']['matchsender']:
                    if self.mail_from == self.authenticated_user:
                        self._send_line("250 OK")
                    else:
                        self._send_line("553 Sender mismatch")
                else:
                    self._send_line("250 OK")
        else:
            self._send_line("501 Syntax error in parameters or arguments")
        return

    def _rcpt(self, args):
        if not self.authenticated_user:
            self._send_line("530 Authentication required")
            return

        if args.upper().startswith("TO:"):
            rcpt = args[3:].strip("<>")
            self.rcpt_to.append(rcpt)
            self._send_line("250 OK")
            return

        self._send_line("501 Syntax error in parameters or arguments")
        return

    def _vrfy(self, args):
        username = args.strip('<>').lower()
        if is_user(username):
            self._send_line("250 OK")
            return
        self._send_line(f"550 <{username}>: Recipient address rejected: User unknown in mailbox table")

    def _useradd(self, parts):
        # USERADD <token> <email address> <clear password>
        token = parts[1]
        if token != self.token:
            self._send_line("501 Invalid Token")
        username = parts[2].lower()
        password = parts[3]
        if is_user(username):
            self._send_line("550 Requested action not taken: mailbox unavailable")
            return
        create_user(username, password)
        self._verify_user(username, password)

    def _userpwd(self, parts):
        # USERPWD <token> <email address> <new clear password>
        token = parts[1]
        if token != self.token:
            self._send_line("501 Invalid Token")
            return
        username = parts[2].lower()
        password = parts[3]
        if not is_user(username):
            self._send_line("550 Requested action not taken: mailbox unavailable")
            return
        user_pwd(username, password)
        self._verify_user(username, password)
        return

    def _verify_user(self, username, password):
        if verify_user(username, password):
            self._send_line(f"250 OK")
            return
        self._send_line("553 Requested action not taken: mailbox name not allowed")


# -----------------------------------------------------------------
# Avvio del server
# -----------------------------------------------------------------
async def start_smtp(host: str = "0.0.0.0", port: int = 25) -> None:
    loop = asyncio.get_running_loop()
    server = await loop.create_server(
        lambda: SMTPProtocol(),
        host,
        port,
    )
    addr = server.sockets[0].getsockname()
    mini_log(f"SMTP server listening on {addr[0]}:{addr[1]}", level="ALWAYS")

    async with server:
        await server.serve_forever()
