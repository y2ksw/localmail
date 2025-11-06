# pop3_server.py
import asyncio

from db import (
    get_user_id,
    verify_user,
    fetch_mail,
    delete_mail,
    list_mails,
    stat_mails,
)
from minilog import mini_log


class POP3Protocol(asyncio.Protocol):
    def __init__(self):
        self.transport = None
        self.buf = b""
        self.state = "AUTH"
        self.username = None
        self.user_id = None

    def connection_made(self, transport):
        self.transport = transport
        self._send_line(b"+OK POP3 server ready")

    def data_received(self, data):
        self.buf += data
        while b"\r\n" in self.buf:
            line, self.buf = self.buf.split(b"\r\n", 1)
            asyncio.create_task(self._process(line.decode(errors="ignore")))

    async def _process(self, line):
        parts = line.split()
        if not parts:
            return
        verb = parts[0].upper()
        args = parts[1:]

        mini_log(f"<< {line}", level="DEBUG")

        if self.state == "AUTH":
            if verb == "CAPA":
                self._send_line(b"-ERR unknown or unsupported command")
                return
            if verb == "USER" and args:
                self.username = args[0]
                self._send_line(b"+OK user accepted")
                return
            if verb == "PASS" and args:
                if not self.username:
                    self._send_line(b"-ERR USER required first")
                    return
                pwd = args[0]
                if verify_user(self.username, pwd):
                    self.user_id = get_user_id(self.username)
                    self.state = "TRANSACTION"
                    self._send_line(b"+OK authenticated")
                else:
                    self._send_line(b"-ERR invalid credentials")
                return
            if verb == "QUIT":
                self._send_line(b"+OK goodbye")
                self.transport.close()
                return
            self._send_line(b"-ERR command not allowed before authentication")
            return

        # -------------------------------------------------
        # TRANSACTION
        # -------------------------------------------------
        if self.state == "TRANSACTION":
            if verb == "HELP":
                help_lines = [
                    "+OK POP3 Help Follows",
                    "USER <username>",
                    "PASS <password>",
                    "STAT",
                    "LIST",
                    "UIDL",
                    "RETR <msg-id>",
                    "DELE <msg-id>",
                    "QUIT",
                    "HELP",
                ]
                await self._send_multiline(help_lines)
                return

            if verb == "STAT":
                mails, total = stat_mails(self.user_id)
                self._send_line(f"+OK {mails} {total}".encode())
                return

            if verb == "LIST":
                mails = list_mails(self.user_id)
                lines = ["+OK listing messages"]
                for mail_id, size in mails:
                    lines.append(f"{mail_id} {size}")
                await self._send_multiline(lines)
                return

            if verb == "UIDL":
                mails = list_mails(self.user_id)
                lines = ["+OK scan listing follows"]
                for mail_id, size in mails:
                    lines.append(f"{mail_id} id_{mail_id}_size_{size}")
                await self._send_multiline(lines)
                return

            if verb == "RETR" and args:
                try:
                    mid = int(args[0])
                except ValueError:
                    self._send_line(b"-ERR invalid message number")
                    return
                raw = fetch_mail(mid, self.user_id)
                if raw is None:
                    self._send_line(b"-ERR no such message")
                    return
                lines = [f"+OK {len(raw)} octets"]
                for ln in raw.splitlines():
                    if ln.startswith(b"."):
                        ln = b"." + ln
                    lines.append(ln.decode(errors="replace"))
                # lines.append(".")
                await self._send_multiline(lines)
                return

            if verb == "DELE" and args:
                try:
                    mid = int(args[0])
                except ValueError:
                    self._send_line(b"-ERR invalid message number")
                    return
                delete_mail(mid, self.user_id)
                self._send_line(f"+OK message {mid} deleted".encode())
                return

            if verb == "QUIT":
                self.state = "UPDATE"
                self._send_line(b"+OK signing off")
                # self.transport.close()
                return

            self._send_line(b"-ERR unknown or unsupported command")
            return

        self._send_line(b"-ERR unexpected state")

        return

    def _send_line(self, txt: bytes):
        self.transport.write(txt + b"\r\n")
        mini_log(f">> {txt.decode()}", level="DEBUG")

    async def _send_multiline(self, lines):
        for ln in lines:
            self._send_line(ln.encode())
        self._send_line(b".")


async def start_pop3(host="0.0.0.0", port=110):
    loop = asyncio.get_running_loop()
    server = await loop.create_server(lambda: POP3Protocol(), host, port)
    addr = server.sockets[0].getsockname()
    mini_log(f"POP3 server listening on {addr[0]}:{addr[1]}", level="ALWAYS")

    async with server:
        await server.serve_forever()
