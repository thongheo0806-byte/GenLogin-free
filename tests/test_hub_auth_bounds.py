"""Structural timing and concurrency regressions, no timing-flaky thresholds."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from autumn_genlogin import team_sync as hubmod


class AuthenticationBoundsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.hub=hubmod.TeamHub(Path(self.temp.name)/"hub.sqlite3")
        self.hub.register("existing","synthetic-valid-password")

    def test_unknown_and_known_bad_password_use_same_current_kdf(self):
        original=hubmod._scrypt_key
        for username in ("existing","missing"):
            with patch.object(hubmod,"_scrypt_key",wraps=original) as derive:
                with self.assertRaises(hubmod.HubError) as caught:
                    self.hub.login(username,"synthetic-incorrect-password")
                self.assertEqual((caught.exception.status,caught.exception.message),
                                 (401,"Invalid credentials"))
                self.assertEqual(derive.call_count,1)
                self.assertEqual(derive.call_args.kwargs,
                    {"log_n":hubmod.CURRENT_SCRYPT_LOG_N,"dklen":64})

    def test_login_and_registration_share_bounded_wait_capacity(self):
        held=[]
        try:
            for _ in range(hubmod.AUTH_KDF_SLOTS):
                self.assertTrue(hubmod._AUTH_SLOTS.acquire(blocking=False))
                held.append(True)
            with patch.object(hubmod,"_scrypt_key") as derive, patch.object(
                    hubmod, "AUTH_SLOT_TIMEOUT", 0):
                for operation in (
                    lambda:self.hub.login("existing","synthetic-valid-password"),
                    lambda:self.hub.login("missing","synthetic-valid-password"),
                    lambda:self.hub.register("newuser","synthetic-valid-password"),
                ):
                    with self.assertRaises(hubmod.HubError) as caught:
                        operation()
                    self.assertEqual(caught.exception.status,503)
                derive.assert_not_called()
        finally:
            for _ in held:
                hubmod._AUTH_SLOTS.release()
        self.assertTrue(self.hub.login("existing","synthetic-valid-password"))

    def test_authentication_waits_for_a_slot_and_releases_it(self):
        slots = unittest.mock.Mock()
        slots.acquire.return_value = True
        with patch.object(hubmod, "_AUTH_SLOTS", slots):
            with hubmod._auth_slot():
                slots.acquire.assert_called_once_with(timeout=2.0)
                slots.release.assert_not_called()
            slots.release.assert_called_once_with()

    def test_login_retries_503_once_with_jitter(self):
        client = hubmod.CloudClient("http://127.0.0.1:8899")
        busy = hubmod.HubError(503, "busy")
        with patch.object(client, "request", side_effect=[busy, {"token": "fixture"}]) as request, \
                patch.object(hubmod.time, "sleep") as sleep:
            self.assertTrue(client.login("user", "password"))
            self.assertEqual(client.token, "fixture")
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args_list[0], request.call_args_list[1])
            self.assertTrue(0.1 <= sleep.call_args.args[0] <= 0.5)

    def test_login_does_not_retry_other_errors_or_retry_twice(self):
        client = hubmod.CloudClient("http://127.0.0.1:8899")
        for status, calls in ((401, 1), (429, 1), (503, 2)):
            with self.subTest(status=status), \
                    patch.object(client, "request", side_effect=hubmod.HubError(status, "fixture")) as request, \
                    patch.object(hubmod.time, "sleep"):
                with self.assertRaises(hubmod.HubError):
                    client.login("user", "password")
                self.assertEqual(request.call_count, calls)
                self.assertIsNone(client.token)

    def test_auth_slot_released_on_derivation_failure(self):
        with patch.object(hubmod,"_scrypt_key",side_effect=RuntimeError("fixture")):
            with self.assertRaises(RuntimeError):
                self.hub.login("existing","synthetic-valid-password")
        held=[]
        try:
            for _ in range(hubmod.AUTH_KDF_SLOTS):
                self.assertTrue(hubmod._AUTH_SLOTS.acquire(blocking=False))
                held.append(True)
        finally:
            for _ in held:
                hubmod._AUTH_SLOTS.release()


if __name__=="__main__":
    unittest.main()
