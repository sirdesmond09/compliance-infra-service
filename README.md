# Transaction Monitoring API

This is a small Django and Django REST Framework service that scores transactions for fraud and AML risk on behalf of partner fintechs. Every transaction runs through a set of per-partner rules that can be changed without a code change, and the result is combined with the provided mock scoring model into one final decision. The decision is stored together with the rules that fired, so that it can always be explained later, and partners are notified through signed webhooks once the model's score is completed.

## How to run it

1. Clone the repository and `cd` into it.
2. Create the environment file: `cp .env.example .env`
3. Start everything: `docker compose up`
   - Starts the API (gunicorn), a Celery worker, Celery beat, Postgres, Redis and the mock scoring model.
   - On startup the API runs migrations and seeds the plans (`starter` 60 req/min, `growth` 600 req/min).
4. Utility scripts:
   - `./start.sh`: it builds, migrates, seeds, runs the tests, then start everything only if the tests pass.
   - `./test.sh`: run the tests only (in-memory SQLite, no services needed).



Once everything is running, the interactive API documentation is at `http://localhost:8000/docs/` and the OpenAPI spec is at `http://localhost:8000/schema/`. The quickest way to try the full flow is to import `postman/vantrace.postman_collection.json` into Postman, set the `webhook_url` variable to a free URL from webhook.site, and run the folders in order, since the scripts save the tokens and IDs between requests. 

A typical run goes like this: Register a partner, log in to get a JWT, create an API key on a plan, and register your webhook URL. Then, send transactions to `POST /v1/transactions/` with the `X-API-Key` and `Idempotency-Key` headers, and watch the `transaction.scored` webhooks arrive on webhook.site almost immediately. Finally, you can call `GET /v1/billings/usage/` with the same API key to see how many of its transactions were scored this month.

## Decisions and trade-offs

**Authentication:** Partners register and log in with a username and password and receive a JWT, which they use for everything a person does from a dashboard assuming we are building a frontend interface for them like creating and revoking API keys, editing rules and the blocklist, and setting their webhook URL. Their servers call the scoring and usage endpoints with an API key in the `X-API-Key` header instead. I kept the two completely separate, so that a leaked api key can never be used to create new keys or switch off fraud rules. API keys are shown once when they are created and only the hash is stored. 

**Rate limiting:** Each key belongs to a plan, and plans live in a database table rather than in code, so a limit can be changed or a new plan added without needing to redeploy. The limit is enforced per key with a fixed one-minute window, using an atomic Redis counter that all gunicorn workers share. I accepted the known trade-off of fixed windows, which is that a partner can burst up to twice the limit across a minute boundary, in exchange for a single, atomic Redis call per request. If Redis is unavailable the limiter fails open, because blocking every payment during a cache outage would be worse than briefly not enforcing limits.

**Meeting the 150 ms budget with an unreliable model:** To do this, I measured the mock model and realized that its fastest answer takes about 120 ms, its median is around 210 ms. About one call in ten takes two to four seconds, and about one in ten fails just like the brief rightly said. Since the model can't reliably answer inside the budget, the endpoint was designed to never waits for it. Instead, the API runs the rules, saves the transaction as `pending` with the rules-only decision and replies straight away. Over 20 calls I measured an average of about 22 ms and a 95th percentile of about 54 ms. A Celery task then asks the model, with retries and exponential backoff, saves its score, recomputes the final decision and sends a `transaction.scored` webhook. If the model never answers after every retry, the transaction is marked `failed` and keeps its rules-only decision. A scheduled job re-queues any transaction left pending for more than five minutes, and Redis runs with persistence switched on, so a restart can't silently lose queued work.

**Combining rules and the model:** For this, the brief doesn't say how to combine them, so I chose "the strictest decision wins", ranking approve below review and review below decline. A single red flag should be enough to escalate a payment, and a model approval should never override, for example, a blocklisted receiver. This also means an immediate `review` or `decline` is safe for a partner to act on, while an immediate `approve` is provisional until the webhook confirms it.

**Rules:** Rules are built per partner and are created with sensible defaults when the partner registers so that partners can change a threshold or switch a rule off through the assumed client interface based on their business needs, and every change is written to an internal audit log. 

**Usage and billing:** Usage is counted straight from the transactions table i.e the number of transactions the model scored for a key in the current calendar month. I chose this over a separate counter so that there's only one source of truth for what a partner is billed for. Replays, rate-limited requests, and transactions the model never scored aren't counted.

**Other assumptions:**

- The ₦5,000,000 threshold only applies to NGN transactions, since comparing it with an amount in another currency would be meaningless. 
- A key keeps its plan for life, and a partner who wants a different plan creates a new key, which keeps each key's usage tied to one plan. 

## What I would do with more time

- **Put DDoS protection at the edge,** with an application firewall or CDN and connection limits at the load balancer or nginx. An application-level rate limiter protects the expensive parts of the system and keeps usage fair, but it can't stop a volumetric attack, because the traffic has to reach the application first.
- **Use a transactional outbox for background jobs:** Today a job is queued once the database transaction commits, and a scheduled sweeper re-queues anything stuck in pending. Writing jobs to an outbox table in the same transaction, with a separate relay publishing them, would make sure no job is ever lost, without depending on the sweeper.
- **Tell partners when the model fails for good.** If the model never answers after every retry, the transaction keeps its rules-only decision, but the partner currently isn't notified. I would send a final webhook for that case too.
- **Add a risk-based fallback while a score is pending,** so that payments above a configurable amount go to review until the model confirms them, instead of being provisionally approved on the rules alone.
- **Offer a pre-check endpoint** that partners can call earlier in their checkout flow, so the model's score is often ready by the time the real transaction arrives and can be included in the immediate response.
- **Improve observability** with structured logs, per-request timing, metrics for queue depth and model failure rates, and alerts on webhook delivery failures and stuck pending transactions.

## How I used AI tools

For this project, I used Claude Code as a pair programmer. I made the design decisions myself, one feature at a time, and used it to compare options, draft each file once I had agreed the approach, and help me measure and debug. I reviewed every file as it was written, often sent it back with changes, and ran the tests and latency measurements myself with my own scripts to ensure accuracy.

These are the main places where I pushed back, and what it changed in the code:

- **Rule dispatch:** It first suggested resolving each rule's method by name with `getattr`, and then a strategy pattern with one class per rule. Building method names from strings hides the call path and turns a typo into a runtime error, and a class per rule is unnecessary abstraction for three rules, so I went with a single `RuleEngine` class with one explicit method per rule. As a result, the partner's rules are loaded in one query, every rule call is visible in one place, and adding a rule only means writing one new method.
- **Calling the model in the request:** It initially suggested waiting up to about 100 ms for the model before falling back. I measured the model and found its fastest response is around 120 ms, so the wait almost never succeeded while still adding latency to every request and tying up a gunicorn worker. I moved scoring entirely into a Celery task, so the request path now makes no network call at all, the timeout and caching code that existed only for the in-request call is gone, and the average response time dropped to about 22 ms.
- **Webhook events.** It designed two events per transaction, one when it's first decided and another when the score arrives. I reduced this to a single `transaction.scored` event, which is queued from one place in the scoring task and keeps webhook writes out of the request path. It also halves the outbound traffic, reduces redundancy and means partners don't have to reconcile two events that could arrive out of order after retries.
- **Billing storage:** It suggested a separate usage counter table. I kept usage counted from the transactions table, so each scored transaction is written once instead of also updating a second table that has to be kept in sync. There's no billing model or reconciliation job to maintain, the usage endpoint is a single indexed count, and every billed unit can be traced back to its transaction.
- **Code structure.** I moved validation, persistence and audit logging into DRF serializers, grouped related logic into service classes, put tunable values in `config/constants.py`, and exposed all choices from one module. That keeps the views to a few lines each, and means a plan limit or retry count is changed in one file. I used `transaction.on_commit` so a background job can never run against a row that hasn't been committed. 
- **Combining decisions.** I questioned the "strictest decision wins" rule until the reasoning was explicit: decisions only ever escalate, the result is deterministic, and a model approval can't override a hard control like a blocklisted receiver. Because of that, the scoring task works out the final decision in a single line from the stored rules decision and the model's decision, without re-reading or re-running the rules.
- **Where its input changed my plan:** When I wanted to save the fired rules in a background task to shorten the request, it pointed out that a restart at the wrong moment would lose the explanation for a decision, so I kept them in the same database transaction as the payment and added a scheduled sweeper for transactions stuck in pending. It also spotted that Django was opening a new database connection on every request, which I fixed with persistent connections in the settings.py.
