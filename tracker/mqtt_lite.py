"""Minimal MQTT 3.1.1 client (stdlib only): CONNECT, SUBSCRIBE (QoS 0), PUBLISH (QoS 0, retain), PING.

Enough for the tracker: it subscribes to Frigate's event topics and publishes
its own state. No TLS, no QoS 1/2 delivery guarantees (QoS>0 publishes from the
broker are accepted and acknowledged).
"""
from __future__ import annotations

import socket
import struct
import time


class MQTTError(Exception):
    pass


def _enc_str(s: str | bytes) -> bytes:
    b = s.encode() if isinstance(s, str) else s
    return struct.pack("!H", len(b)) + b


def _enc_len(n: int) -> bytes:
    out = bytearray()
    while True:
        byte, n = n % 128, n // 128
        out.append(byte | (0x80 if n else 0))
        if not n:
            return bytes(out)


class MQTTClient:
    def __init__(self, host: str, port: int = 1883, user: str = "", password: str = "",
                 client_id: str = "petcam-tracker", keepalive: int = 30):
        self.host, self.port = host, port
        self.user, self.password = user, password
        self.client_id, self.keepalive = client_id, keepalive
        self.sock: socket.socket | None = None
        self._buf = b""
        self._last_tx = 0.0
        self._pid = 0
        self.will: tuple[str, bytes, bool] | None = None

    # ------------------------------------------------------------------ low level
    def _send(self, ptype: int, payload: bytes) -> None:
        assert self.sock is not None
        self.sock.sendall(bytes([ptype]) + _enc_len(len(payload)) + payload)
        self._last_tx = time.monotonic()

    def _read_exact(self, n: int, deadline: float) -> bytes | None:
        assert self.sock is not None
        while len(self._buf) < n:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self.sock.settimeout(remaining)
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                return None
            if not chunk:
                raise MQTTError("connection closed by broker")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def _read_packet(self, timeout: float) -> tuple[int, bytes] | None:
        deadline = time.monotonic() + timeout
        hdr = self._read_exact(1, deadline)
        if hdr is None:
            return None
        mult, length = 1, 0
        while True:
            b = self._read_exact(1, deadline + 5)
            if b is None:
                raise MQTTError("truncated header")
            length += (b[0] & 0x7F) * mult
            if not b[0] & 0x80:
                break
            mult *= 128
        body = self._read_exact(length, deadline + 10) if length else b""
        if body is None:
            raise MQTTError("truncated packet")
        return hdr[0], body

    def _next_pid(self) -> int:
        self._pid = self._pid % 65535 + 1
        return self._pid

    # ------------------------------------------------------------------ API
    def connect(self, timeout: float = 10.0) -> None:
        self.close()
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        self._buf = b""
        flags = 0x02  # clean session
        payload = _enc_str(self.client_id)
        if self.will:
            topic, msg, retain = self.will
            flags |= 0x04 | (0x20 if retain else 0)
            payload += _enc_str(topic) + _enc_str(msg)
        if self.user:
            flags |= 0x80
            payload += _enc_str(self.user)
            if self.password:
                flags |= 0x40
                payload += _enc_str(self.password)
        var = _enc_str("MQTT") + bytes([4, flags]) + struct.pack("!H", self.keepalive)
        self._send(0x10, var + payload)
        pkt = self._read_packet(timeout)
        if not pkt or pkt[0] >> 4 != 2:
            raise MQTTError("no CONNACK")
        if pkt[1][1] != 0:
            raise MQTTError(f"connection refused, code {pkt[1][1]}")

    def subscribe(self, *topics: str) -> None:
        body = struct.pack("!H", self._next_pid())
        for t in topics:
            body += _enc_str(t) + b"\x00"
        self._send(0x82, body)

    def publish(self, topic: str, payload: str | bytes, retain: bool = False) -> None:
        data = payload.encode() if isinstance(payload, str) else payload
        self._send(0x30 | (0x01 if retain else 0), _enc_str(topic) + data)

    def loop(self, timeout: float = 1.0) -> list[tuple[str, bytes]]:
        """Read packets for up to `timeout` s; returns received (topic, payload)."""
        msgs: list[tuple[str, bytes]] = []
        if time.monotonic() - self._last_tx > self.keepalive / 2:
            self._send(0xC0, b"")
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            pkt = self._read_packet(max(0.0, remaining)) if remaining > 0 or self._buf else None
            if pkt is None:
                break
            ptype, body = pkt
            if ptype >> 4 == 3:  # PUBLISH
                qos = (ptype >> 1) & 0x03
                tlen = struct.unpack("!H", body[:2])[0]
                topic = body[2:2 + tlen].decode("utf-8", "replace")
                pos = 2 + tlen
                if qos:
                    pid = body[pos:pos + 2]
                    pos += 2
                    self._send(0x40, pid)  # PUBACK (QoS 2 not fully supported; good enough)
                msgs.append((topic, body[pos:]))
            if time.monotonic() >= deadline and not self._buf:
                break
        return msgs

    def close(self) -> None:
        if self.sock:
            try:
                self._send(0xE0, b"")
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None
