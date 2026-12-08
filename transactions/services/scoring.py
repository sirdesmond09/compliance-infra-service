from dataclasses import dataclass
from decimal import Decimal

import requests
from django.conf import settings


class ScoringUnavailable(Exception):
    """The model gave no usable answer: timeout, connection error, 5xx or bad body."""


@dataclass
class ModelResult:
    risk_score: Decimal
    decision: str
    version: str


class ScoringClient:
    """Calls the scoring model."""

    session = requests.Session()

    def score(self, amount, currency, sender_account, receiver_account, timeout):
        payload = {
            "amount": str(amount),
            "currency": currency,
            "sender_account": sender_account,
            "receiver_account": receiver_account,
        }
        try:
            response = self.session.post(
                f"{settings.SCORING_MODEL_URL}/predict", json=payload, timeout=timeout
            )
            response.raise_for_status()
            body = response.json()
            return ModelResult(
                risk_score=Decimal(str(body["risk_score"])),
                decision=body["decision"],
                version=body["model_version"],
            )
        except (requests.RequestException, ValueError, KeyError) as exc:
            raise ScoringUnavailable(str(exc)) from exc
