# Import members as WooCommerce customers

`main.py` reads a CSV export and creates one WooCommerce customer per row. It
uses the `woocommerce` Python client for the REST API.

The CSV must include these headers (column order does not matter):

```text
user_membership_id,name_of_applicant,membership_type,membership_expiry_date,email_address,mobile_whatsapp
```

Additional columns are ignored. Header capitalization, spaces, and repeated
underscores are normalized, so a `mobile__whatsapp` header also works. Dates
and membership IDs are kept as text.

The script maps the applicant's first word to WooCommerce `first_name` and the
remaining name to `last_name`. Email is stored as the customer email; the phone
number is stored as the billing phone and as `mobile_whatsapp` metadata. The
membership ID is stored as `mahk_membership_id` metadata, and the membership
type and expiry date are stored under their column names.

## Run

First preview the CSV; this does not contact the store or create customers:

```bash
python main.py members.csv
```

To send customer creation requests:

1. Fill in `STORE_URL`, `CONSUMER_KEY`, and `CONSUMER_SECRET` in `main.py`.
   Use an HTTPS store URL and WooCommerce REST API keys with permission to
   create customers.
2. Run:

   ```bash
   python main.py members.csv --apply
   ```

The script processes rows individually and reports failures without stopping
the remaining rows. Keep API keys private and do not commit them to source
control.
