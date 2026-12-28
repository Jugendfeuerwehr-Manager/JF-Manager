"""Word to PDF: container or local program, and what users read when it fails."""

from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

from documents.services import pdf

URL = "http://pdf:3000"


def answer(status=200, content=b"%PDF-1.7 fertig"):
    response = requests.Response()
    response.status_code = status
    response._content = content
    return response


@override_settings(PDF_SERVICE_URL=URL + "/")
class ContainerTests(SimpleTestCase):
    def setUp(self):
        patcher = patch.object(requests.Session, "post", return_value=answer())
        self.post = patcher.start()
        self.addCleanup(patcher.stop)

    def test_available_without_a_local_program(self):
        with patch.object(pdf, "_program", return_value=None):
            self.assertTrue(pdf.is_available())

    def test_each_file_is_converted_in_order_under_a_neutral_name(self):
        self.post.side_effect = [answer(content=b"%PDF eins"), answer(content=b"%PDF zwei")]
        self.assertEqual(pdf.to_pdf([b"1", b"2"]), [b"%PDF eins", b"%PDF zwei"])
        first, second = self.post.call_args_list
        self.assertEqual(first.args, (URL + pdf.SERVICE_PATH,))
        self.assertEqual(first.kwargs["files"], {"files": ("dokument.docx", b"1")})
        self.assertEqual(second.kwargs["files"], {"files": ("dokument.docx", b"2")})
        self.assertFalse(first.kwargs["allow_redirects"])
        self.assertEqual(first.kwargs["timeout"], (pdf.CONNECT_SECONDS, pdf.TIMEOUT_SECONDS))

    def test_nothing_to_convert_asks_nobody(self):
        self.assertEqual(pdf.to_pdf([]), [])
        self.post.assert_not_called()

    def test_problems_become_messages_that_can_be_shown(self):
        cases = [
            (requests.ConnectionError("pdf:3000"), "nicht erreichbar"),
            (requests.ConnectTimeout("pdf:3000"), "nicht erreichbar"),
            (requests.ReadTimeout("pdf:3000"), pdf.FAILED),
            ([answer(503, b"busy")], pdf.FAILED),
            ([answer(302, b"%PDF")], pdf.FAILED),
            ([answer(200, b"<html>")], pdf.FAILED),
        ]
        for effect, message in cases:
            with self.subTest(effect=repr(effect)), self.assertLogs(pdf.logger, "ERROR"):
                self.post.side_effect = effect
                with self.assertRaises(pdf.PdfUnavailable) as caught:
                    pdf.to_pdf([b"1"])
                self.assertIn(message, str(caught.exception))
                self.assertNotIn("3000", str(caught.exception))


@override_settings(PDF_SERVICE_URL="")
class LocalTests(SimpleTestCase):
    def test_without_container_and_program_only_word_is_left(self):
        with patch.object(pdf, "_program", return_value=None):
            self.assertFalse(pdf.is_available())
            with self.assertRaisesMessage(pdf.PdfUnavailable, "nicht eingerichtet"):
                pdf.to_pdf([b"1"])

    def test_local_program_is_enough(self):
        with patch.object(pdf, "_program", return_value="/usr/bin/soffice"):
            self.assertTrue(pdf.is_available())
