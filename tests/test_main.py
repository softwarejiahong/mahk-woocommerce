import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import main
from main import build_customer_payload, read_customers


class ReadCustomersTests(unittest.TestCase):
    def test_reads_requested_fields_and_normalizes_mobile_header(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "members.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=[
                        "user_membership_id",
                        "name_of_applicant",
                        "membership_type",
                        "membership_expiry_date",
                        "email_address",
                        "mobile__whatsapp",
                        "ignored_column",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "user_membership_id": "O-1445-23",
                        "name_of_applicant": "Elaine Ng",
                        "membership_type": "ordinary",
                        "membership_expiry_date": "20251231",
                        "email_address": "elaine@example.com",
                        "mobile__whatsapp": "6229818",
                        "ignored_column": "ignored",
                    }
                )

            rows = list(read_customers(csv_path))

        self.assertEqual(rows[0][0], 2)
        self.assertEqual(rows[0][1]["membership_expiry_date"], "20251231")
        self.assertEqual(rows[0][1]["mobile_whatsapp"], "6229818")
        self.assertNotIn("ignored_column", rows[0][1])

    def test_rejects_missing_required_headers(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "members.csv"
            csv_path.write_text("email_address\nelaine@example.com\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing required columns"):
                list(read_customers(csv_path))


class BuildCustomerPayloadTests(unittest.TestCase):
    def test_maps_name_phone_and_membership_metadata(self) -> None:
        payload = build_customer_payload(
            {
                "user_membership_id": "O-1445-23",
                "name_of_applicant": "Elaine Ng",
                "membership_type": "ordinary",
                "membership_expiry_date": "20251231",
                "email_address": "elaine@example.com",
                "mobile_whatsapp": "6229818",
            }
        )

        self.assertEqual(payload["first_name"], "Elaine")
        self.assertEqual(payload["last_name"], "Ng")
        self.assertEqual(payload["billing"], {"phone": "6229818"})
        self.assertEqual(
            payload["meta_data"],
            [
                {"key": "mahk_membership_id", "value": "O-1445-23"},
                {"key": "membership_type", "value": "ordinary"},
                {"key": "membership_expiry_date", "value": "20251231"},
                {"key": "mobile_whatsapp", "value": "6229818"},
            ],
        )


class WooCommerceClientTests(unittest.TestCase):
    def test_creates_client_with_v3_and_https_configuration(self) -> None:
        with (
            patch.multiple(
                main,
                STORE_URL="https://shop.example/",
                CONSUMER_KEY="ck_test",
                CONSUMER_SECRET="cs_test",
            ),
            patch("main.API") as api_class,
        ):
            client = main.create_api_client()

        self.assertIs(client, api_class.return_value)
        api_class.assert_called_once_with(
            url="https://shop.example",
            consumer_key="ck_test",
            consumer_secret="cs_test",
            wp_api=True,
            version="wc/v3",
            timeout=30,
            verify_ssl=True,
            query_string_auth=False,
        )

    def test_posts_customer_and_returns_created_id(self) -> None:
        client = Mock()
        client.post.return_value.status_code = 201
        client.post.return_value.json.return_value = {"id": 123}
        payload = {"email": "elaine@example.com"}

        customer_id = main.create_customer(client, payload)

        self.assertEqual(customer_id, 123)
        client.post.assert_called_once_with(
            "customers",
            payload,
            allow_redirects=False,
        )


class PreviewTests(unittest.TestCase):
    def test_preview_does_not_call_the_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "members.csv"
            csv_path.write_text(
                "user_membership_id,name_of_applicant,membership_type,"
                "membership_expiry_date,email_address,mobile_whatsapp\n"
                "O-1445-23,Elaine Ng,ordinary,20251231,elaine@example.com,6229818\n",
                encoding="utf-8",
            )
            output = io.StringIO()
            with (
                patch("sys.argv", ["main.py", str(csv_path)]),
                patch("main.create_customer") as create_customer,
                redirect_stdout(output),
            ):
                exit_code = main.main()

        self.assertEqual(exit_code, 0)
        self.assertIn("preview only", output.getvalue())
        create_customer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
