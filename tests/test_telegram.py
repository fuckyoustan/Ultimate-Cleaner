import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import send_telegram


class TelegramTests(unittest.TestCase):
    def test_message_and_document_requests_contain_expected_payload(self):
        with patch.object(send_telegram, '_request', return_value={'ok': True}) as request:
            send_telegram.send_telegram_message('token', 'chat', 'Tests failed; no ZIP')
            self.assertEqual(request.call_args.args[1], 'sendMessage')
            self.assertEqual(json.loads(request.call_args.args[2]), {'chat_id': 'chat', 'text': 'Tests failed; no ZIP'})
            with tempfile.TemporaryDirectory() as temporary:
                document = Path(temporary) / 'module.zip'
                document.write_bytes(b'PK-test-module')
                send_telegram.send_telegram_document('token', 'chat', document, 'v1 | TEST')
            self.assertEqual(request.call_args.args[1], 'sendDocument')
            self.assertIn(b'PK-test-module', request.call_args.args[2])
            self.assertIn(b'v1 | TEST', request.call_args.args[2])

    def test_upload_size_and_caption_are_checked_before_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            document = Path(temporary) / 'module.zip'
            document.write_bytes(b'PK')
            with patch.object(send_telegram, '_request') as request:
                with self.assertRaises(ValueError):
                    send_telegram.send_telegram_document('token', 'chat', document, 'x' * 1025)
                with patch.object(send_telegram, 'MAX_DOCUMENT_BYTES', 1, create=True):
                    with self.assertRaises(ValueError):
                        send_telegram.send_telegram_document('token', 'chat', document, 'caption')
                request.assert_not_called()

    def test_network_error_never_prints_token(self):
        token = '123:secret-token'
        with patch('urllib.request.urlopen', side_effect=URLError(f'https://api.telegram.org/bot{token}/sendMessage')):
            with self.assertRaises(RuntimeError) as raised:
                send_telegram.send_telegram_message(token, 'chat', 'test')
            self.assertNotIn(token, str(raised.exception))


if __name__ == '__main__':
    unittest.main()
