# PayPal POS Inventory Change Recorder

This project receives PayPal Point of Sale (formerly iZettle) inventory
webhooks, validates them, and stores the resulting inventory changes in
Amazon Aurora DSQL.

## The problem this solves

Businesses often spend hours trying to separate manual inventory adjustments
from inventory changes caused by purchases. PayPal POS inventory events provide
the balance changes, but do not reliably identify the cause of each change.

This project is intended to give businesses a dependable record of those
changes—including the before-and-after quantities—so they can reconcile the
record later using their own process. It records the incoming changes; it does
not classify them as purchases or manual adjustments, and does not discard
purchase-related events.

## AWS processing pipeline

```text
PayPal POS
    -> API Gateway
    -> SQS
    -> Lambda
    -> Aurora DSQL
```

1. **API Gateway** receives the webhook request. Its mapping template creates
   an envelope containing the original JSON request body and headers. Map
   PayPal's `X-iZettle-Signature` header to the envelope's `signature` field,
   which is the header name the Lambda currently reads, then send the envelope
   to SQS.
2. **SQS** buffers the message and invokes the Lambda through an event source
   mapping. The Lambda receives an AWS SQS event with a `Records` array. Each
   record's `body` is a JSON string containing the API Gateway envelope.
3. **Lambda** parses the envelope and validates its body against either the
   subscription schema or inventory event schema.
4. For an **inventory event**, Lambda retrieves stored signing keys and checks
   the `sha256=` HMAC-SHA256 signature before processing the event.
5. Lambda converts each before/after balance into an inventory row and writes
   it to **Aurora DSQL**.
6. When an active **subscription object** is received from SQS, Lambda stores
   the signing key for that subscription. A later object for the same
   subscription updates its existing key.

The current handler reads only `Records[0]`. Configure the SQS event source
mapping with a batch size of `1` unless the handler is updated to process every
record in a batch. If Lambda processing fails, SQS retries the message; set a
redrive policy with a dead-letter queue and configure the queue's visibility
timeout longer than the Lambda timeout.

### Subscribe to the PayPal POS webhook

Deploy the AWS endpoint first, then create a PayPal POS Pusher webhook
subscription for `InventoryBalanceChanged`. This project does not create the
subscription automatically. Use the public HTTPS API Gateway invoke URL as the
destination, including any required stage or route path.

The subscription requires an OAuth access token authorized for the
`READ:PRODUCT` scope. Generate a unique version-1 UUID for the subscription,
then send a `POST` request to
`https://pusher.izettle.com/organizations/self/subscriptions` with a body like:

```json
{
  "uuid": "<your version-1 UUID>",
  "transportName": "WEBHOOK",
  "eventNames": ["InventoryBalanceChanged"],
  "destination": "<your public API Gateway HTTPS URL>",
  "contactEmail": "<your contact email>"
}
```

Use the same `uuid` value for the matching Lambda environment variable, such as
`DALA_SUBSCRIPTION_UUID`. The API response includes the subscription's
`signingKey`, which is used to verify incoming webhook requests. The
subscription must be active for the Lambda to accept its events.

Creating the subscription does not itself write its `signingKey` to DSQL. The
Lambda only stores a key when it receives an active subscription object through
SQS. Make sure this initial key handoff is completed before inventory events
arrive; this repository does not include a subscription-creation or
key-provisioning command.

See PayPal POS's [Create subscriptions guide](https://developer.zettle.com/docs/api/pusher/user-guides/create-subscriptions)
for authorization, UUID generation, and verification details, and the
[Pusher API reference](https://developer.zettle.com/docs/api/pusher/api-reference-md)
for supported events and subscription endpoints.

#### Signature verification compatibility

Before using this integration with live PayPal POS webhooks, verify that the
signature implementation matches PayPal's current specification. The official
guide describes signing `<timestamp>.<payload>` and sending the result in
`X-iZettle-Signature`. The current `webhook_validation()` implementation in
`app/utils.py` instead calculates HMAC-SHA256 over `json.dumps(body)` and reads
the envelope field `signature`. Mapping the header in API Gateway does not
change the signed message, so this implementation may reject genuine PayPal
webhooks until the verification logic is aligned with the official guide.

### Inventory duplicate handling

An inventory row is considered a duplicate when all of the following fields
match: timestamp, organization UUID, product UUID, variant UUID, before
quantity, and after quantity. The database needs this unique constraint for
the insert's `ON CONFLICT DO NOTHING` behavior:

```sql
ALTER TABLE inventory
ADD CONSTRAINT uq_inventory_balance_record
UNIQUE (timestamp, organization_uuid, product_uuid, variant_uuid, "before", "after");
```

Check for and resolve existing duplicate rows before adding this constraint.
The migration will fail if duplicates already exist.

### Aurora DSQL tables

Create the tables once in the Aurora DSQL console, or run the SQL below
against the cluster with a SQL client. The application does not create tables
or apply schema migrations at startup. These statements match the current
models in `app/db/models.py`;

## Requirements and local setup

- Python 3.13 or newer
- [uv](https://docs.astral.sh/uv/)
- AWS credentials with access to the Aurora DSQL cluster

Install dependencies from the repository root:

```bash
uv sync
```

For local execution, put the following in a root `.env` file or configure them
in the shell:

| Variable | Purpose |
| --- | --- |
| `DSQL_DB_CLUSTER` | Full Aurora DSQL endpoint hostname (not just the cluster ID) |
| `DSQL_USER` | Aurora DSQL database user |
| `DALA_SUBSCRIPTION_UUID` | Your Dala webhook subscription UUID |
| `ART_SUBSCRIPTION_UUID` | Your Art webhook subscription UUID |
| `CAFE_SUBSCRIPTION_UUID` | Your Cafe webhook subscription UUID |

`DSQL_DB_CLUSTER` and `DSQL_USER` are required when the Lambda application
initializes. Set the subscription UUID variable for each shop you use to the
UUID assigned to that shop's webhook subscription in PayPal POS; there are no
default shop IDs. Dala, Art, and Cafe are the names used for this setup; you
can replace them with your own merchant or shop names. If you do, update
`validate_subscription_event` in `app/utils.py` to read the matching
environment-variable names. The Lambda currently recognizes only the three
names shown above.

The Lambda execution role needs CloudWatch Logs permissions, SQS
receive/delete/get-attributes permissions for the event source mapping, and
Aurora DSQL database-connect permission. If the SQS queue uses a
customer-managed KMS key, grant the required decrypt permission.

## AWS infrastructure setup

The repository does not include infrastructure-as-code. Create and configure
these AWS resources separately before deploying:

- An API Gateway HTTPS endpoint with an integration that sends the webhook
  envelope to SQS.
- An SQS queue, a Lambda event source mapping, and preferably a dead-letter
  queue. Set the event source batch size to `1`.
- A Lambda function using the Python 3.13 runtime, the `x86_64` architecture,
  and `lambda_function.lambda_handler` as its handler. Configure the
  environment variables above and attach an execution role with the required
  permissions.
- An Aurora DSQL cluster and the tables described above. Set
  `DSQL_DB_CLUSTER` to the full cluster endpoint hostname and `DSQL_USER` to
  the database user. The Lambda role and local AWS credentials must be
  authorized to connect to the cluster.

The deployment workflow updates the code of an existing Lambda function; it
does not create AWS resources or configure the function, trigger, environment
variables, or permissions.

## Tests

Run the test suite from the repository root:

```bash
uv run pytest -q
```

## Deployment

The Lambda handler is `lambda_function.lambda_handler`. Build the deployment
ZIP from the repository root:

```bash
python app/packages/lambda_zip_script.py
```

The GitHub Actions workflow at `.github/workflows/lambda_deployment.yaml`
deploys the package when changes are pushed to `main`. Configure these GitHub
secrets for deployment (repository-level or in the `production` GitHub
Environment, which the deploy job uses):

- `AWS_ROLE_TO_ASSUME`
- `AWS_REGION`
- `AWS_LAMBDA_FUNCTION_NAME`

Configure the AWS role's GitHub OIDC trust policy to allow this repository's
deployment workflow to assume it. The deployment workflow only updates the
Lambda code package; it does not apply database or AWS infrastructure changes.

## Versioning

The project version is maintained in `pyproject.toml` and currently is
`0.1.0`. Releases use `MAJOR.MINOR.PATCH` version numbers and matching Git tags
(for example, `v0.1.0`). During the `0.x` stage, increment the patch number for
fixes and the minor number for new functionality. Use `1.0.0` once the
behavior and stored data schema are stable for users to rely on.