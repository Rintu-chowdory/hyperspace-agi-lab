import json
import unittest
from unittest.mock import patch

from hyperspace_lab.client import (
    OllamaClient,
    OllamaConnectionError,
)


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self, amount: int = -1):
        return self.payload[:amount]


class FakeOpener:
    def __init__(self, payload: dict):
        self.payload = payload
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        return FakeResponse(self.payload)


class OllamaClientTests(unittest.TestCase):
    def test_refuses_public_hosts(self):
        with self.assertRaises(ValueError):
            OllamaClient("https://api.example.com")
        with self.assertRaises(ValueError):
            OllamaClient("http://8.8.8.8:11434")

    def test_accepts_loopback_and_private_bridge(self):
        self.assertEqual(
            OllamaClient("http://127.0.0.1:11434").base_url,
            "http://127.0.0.1:11434",
        )
        self.assertEqual(
            OllamaClient("172.17.0.1:11434").base_url,
            "http://172.17.0.1:11434",
        )

    def test_generation_is_non_streaming_and_bounded(self):
        fake = FakeOpener({
            "model": "qwen2.5:0.5b",
            "response": "Hello from a mocked local model.",
            "done": True,
            "total_duration": 123456789,
        })
        with patch("hyperspace_lab.client.urllib.request.build_opener", return_value=fake):
            result = OllamaClient("127.0.0.1:11434").generate(
                "Say hello", max_tokens=64
            )

        self.assertEqual(result.response, "Hello from a mocked local model.")
        self.assertTrue(result.done)
        self.assertEqual(fake.request.full_url, "http://127.0.0.1:11434/api/generate")
        body = json.loads(fake.request.data.decode("utf-8"))
        self.assertFalse(body["stream"])
        self.assertNotIn("format", body)
        self.assertEqual(body["options"]["num_predict"], 64)
        self.assertLessEqual(fake.timeout, 120)


    def test_json_mode_requests_ollama_json_format(self):
        fake = FakeOpener({"model": "qwen2.5:0.5b", "response": "{}", "done": True})
        with patch("hyperspace_lab.client.urllib.request.build_opener", return_value=fake):
            OllamaClient("127.0.0.1:11434").generate("Return JSON", json_mode=True)
        body = json.loads(fake.request.data.decode("utf-8"))
        self.assertEqual(body["format"], "json")


    def test_generation_accepts_bounded_cpu_options(self):
        fake = FakeOpener({"model": "qwen2.5:0.5b", "response": "OK", "done": True})
        with patch("hyperspace_lab.client.urllib.request.build_opener", return_value=fake):
            OllamaClient("127.0.0.1:11434").generate(
                "hello", num_ctx=1024, num_batch=64, num_thread=2
            )
        body = json.loads(fake.request.data.decode("utf-8"))
        self.assertEqual(body["options"]["num_ctx"], 1024)
        self.assertEqual(body["options"]["num_batch"], 64)
        self.assertEqual(body["options"]["num_thread"], 2)

    def test_generation_validates_input(self):
        client = OllamaClient()
        with self.assertRaises(ValueError):
            client.generate(" ")
        with self.assertRaises(ValueError):
            client.generate("hello", max_tokens=513)
        with self.assertRaises(ValueError):
            client.generate("hello", temperature=3)

    def test_network_failure_is_reported_as_local_connection_error(self):
        fake = FakeOpener({})
        fake.open = lambda request, timeout: (_ for _ in ()).throw(
            OSError("connection refused")
        )
        with patch("hyperspace_lab.client.urllib.request.build_opener", return_value=fake):
            with self.assertRaises(OllamaConnectionError):
                OllamaClient().generate("hello")


if __name__ == "__main__":
    unittest.main()
