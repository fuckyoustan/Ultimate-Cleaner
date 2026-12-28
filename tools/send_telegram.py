#!/usr/bin/env python3
"""Send a build status or module ZIP to a Telegram chat."""

import argparse
import json
import os
from pathlib import Path
import secrets
import urllib.error
import urllib.request


MAX_DOCUMENT_BYTES = 50 * 1024 * 1024
MAX_CAPTION_CHARACTERS = 1024
MAX_MESSAGE_CHARACTERS = 4096


def _request(token, method, body, content_type):
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError("Telegram request failed; check network access and bot configuration") from error
    if not result.get("ok"):
        raise RuntimeError(f"Telegram rejected the request: {result.get('description', 'unknown error')}")
    return result


def send_telegram_message(token, chat_id, text):
    if not token or not chat_id or not text:
        raise ValueError("Telegram credentials and message are required")
    if len(text) > MAX_MESSAGE_CHARACTERS:
        raise ValueError("Telegram message exceeds the supported text length")
    body = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    return _request(token, "sendMessage", body, "application/json; charset=utf-8")


def send_telegram_document(token, chat_id, document, caption):
    if not token or not chat_id or not caption:
        raise ValueError("Telegram credentials and caption are required")
    path = Path(document)
    if not path.is_file():
        raise ValueError("module ZIP does not exist")
    if path.stat().st_size > MAX_DOCUMENT_BYTES:
        raise ValueError("module ZIP exceeds the supported Telegram document size")
    if len(caption) > MAX_CAPTION_CHARACTERS:
        raise ValueError("Telegram caption exceeds the supported caption length")
    boundary = f"----ultimate-cleaner-{secrets.token_hex(16)}"
    chunks = []
    fields = (("chat_id", str(chat_id)), ("caption", caption))
    for name, value in fields:
        chunks.extend((
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode("utf-8"),
            b"\r\n",
        ))
    chunks.extend((
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="document"; filename="{path.name}"\r\n'.encode(),
        b"Content-Type: application/zip\r\n\r\n",
        path.read_bytes(),
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ))
    return _request(token, "sendDocument", b"".join(chunks), f"multipart/form-data; boundary={boundary}")


def main():
    parser = argparse.ArgumentParser()
    delivery = parser.add_mutually_exclusive_group(required=True)
    delivery.add_argument("--text")
    delivery.add_argument("--document", type=Path)
    parser.add_argument("--caption", default="")
    args = parser.parse_args()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if args.document:
        send_telegram_document(token, chat_id, args.document, args.caption)
    else:
        send_telegram_message(token, chat_id, args.text)
    print("Telegram delivery succeeded")


if __name__ == "__main__":
    main()
