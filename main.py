import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit

from requests import Response
from requests.exceptions import RequestException
from woocommerce import API


# Fill these in before running with --apply. Use the store's HTTPS URL.
STORE_URL = ""
CONSUMER_KEY = ""
CONSUMER_SECRET = ""

CSV_FIELDS = (
    "user_membership_id",
    "name_of_applicant",
    "membership_type",
    "membership_expiry_date",
    "email_address",
    "mobile_whatsapp",
)


class WooCommerceAPIError(Exception):
    """An error returned by or encountered while calling the WooCommerce API."""


def normalize_header(header: str) -> str:
    return re.sub(r"_+", "_", header.strip().lower().replace(" ", "_"))


def read_customers(
    csv_path: Path,
) -> Iterator[tuple[int, dict[str, str]]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise ValueError("The CSV file is empty or has no header row.")

        column_map: dict[str, str] = {}
        for header in reader.fieldnames:
            if not header:
                continue
            normalized = normalize_header(header)
            if normalized in column_map:
                raise ValueError(
                    f"Duplicate CSV columns after header normalization: {header}"
                )
            column_map[normalized] = header

        missing = [field for field in CSV_FIELDS if field not in column_map]
        if missing:
            raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")

        for line_number, row in enumerate(reader, start=2):
            yield line_number, {
                field: (row.get(column_map[field]) or "").strip()
                for field in CSV_FIELDS
            }


def build_customer_payload(customer: dict[str, str]) -> dict[str, object]:
    name_parts = customer["name_of_applicant"].split(maxsplit=1)
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""

    return {
        "email": customer["email_address"],
        "first_name": first_name,
        "last_name": last_name,
        "billing": {"phone": customer["mobile_whatsapp"]},
        "meta_data": [
            {"key": "mahk_membership_id", "value": customer["user_membership_id"]},
            {"key": "membership_type", "value": customer["membership_type"]},
            {
                "key": "membership_expiry_date",
                "value": customer["membership_expiry_date"],
            },
            {"key": "mobile_whatsapp", "value": customer["mobile_whatsapp"]},
        ],
    }


def create_api_client() -> API:
    store_url = STORE_URL.strip().rstrip("/")
    if not CONSUMER_KEY or not CONSUMER_SECRET:
        raise ValueError("Set CONSUMER_KEY and CONSUMER_SECRET in main.py first.")

    parsed_url = urlsplit(store_url)
    if (
        parsed_url.scheme != "https"
        or not parsed_url.netloc
        or not parsed_url.hostname
    ):
        raise ValueError("STORE_URL must be a valid HTTPS URL.")
    if (
        parsed_url.username
        or parsed_url.password
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise ValueError("STORE_URL must not contain credentials, a query, or a fragment.")
    return API(
        url=store_url,
        consumer_key=CONSUMER_KEY,
        consumer_secret=CONSUMER_SECRET,
        wp_api=True,
        version="wc/v3",
        timeout=30,
        verify_ssl=True,
        query_string_auth=False,
    )


def create_customer(client: API, payload: dict[str, object]) -> int:
    try:
        response = client.post(
            "customers",
            payload,
            allow_redirects=False,
        )
    except RequestException as error:
        raise WooCommerceAPIError(f"Network error: {error}") from error

    if not 200 <= response.status_code < 300:
        try:
            response_data = response.json()
        except ValueError:
            message = response.text or "No error details returned."
        else:
            message = (
                str(response_data.get("message", response_data))
                if isinstance(response_data, dict)
                else str(response_data)
            )
        raise WooCommerceAPIError(f"HTTP {response.status_code}: {message}")

    try:
        response_data = response.json()
    except ValueError as error:
        raise WooCommerceAPIError("The API returned invalid JSON.") from error
    if not isinstance(response_data, dict) or not isinstance(
        response_data.get("id"), int
    ):
        raise WooCommerceAPIError("The API response did not contain a customer ID.")
    return response_data["id"]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create WooCommerce customers from a membership CSV."
    )
    parser.add_argument("csv_file", type=Path, help="Path to the CSV export")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create customers in WooCommerce (default: preview only)",
    )
    args = parser.parse_args()

    api_client: API | None = None
    if args.apply:
        try:
            api_client = create_api_client()
        except ValueError as error:
            print(error, file=sys.stderr)
            return 2

    created = 0
    failed = 0
    processed = 0
    try:
        for line_number, customer in read_customers(args.csv_file):
            processed += 1
            if not customer["email_address"]:
                failed += 1
                print(f"CSV row {line_number}: missing email_address; skipped.")
                continue

            payload = build_customer_payload(customer)
            if not args.apply:
                print(
                    f"CSV row {line_number}: ready for "
                    f"{customer['email_address']} (preview only)."
                )
                continue

            assert api_client is not None
            try:
                customer_id = create_customer(api_client, payload)
            except WooCommerceAPIError as error:
                failed += 1
                print(f"CSV row {line_number}: failed: {error}", file=sys.stderr)
            else:
                created += 1
                print(
                    f"CSV row {line_number}: created WooCommerce customer "
                    f"{customer_id}."
                )
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        print(f"Could not process CSV: {error}", file=sys.stderr)
        return 2

    if not args.apply:
        print(f"Previewed {processed} rows; {failed} skipped.")
        return 1 if failed else 0

    print(f"Finished: {created} created, {failed} failed or skipped.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
