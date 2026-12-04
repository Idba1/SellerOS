"""Provider-free, catalogue-grounded reply drafting."""
from __future__ import annotations

from dataclasses import dataclass

from .context import AssistantReplyContext


@dataclass(frozen=True)
class DraftResult:
    draft: str
    facts: tuple[dict, ...]
    seller_confirmation: tuple[str, ...]


def generate_catalogue_grounded_draft(context: AssistantReplyContext) -> DraftResult:
    """Create a polite reviewable draft without an external provider."""

    facts = tuple(
        {
            "product_name": fact.product_name,
            "variant_name": fact.variant_name,
            "price_bdt": f"{fact.selling_price:.2f}",
            "availability": fact.availability,
        }
        for fact in context.facts
    )
    if not facts:
        return DraftResult(
            draft=(
                "ওয়ালাইকুম আসসালাম! আপনার পছন্দের পণ্য/ভ্যারিয়েন্টটির নাম বা সাইজটি "
                "একটু পরিষ্কার করে জানাবেন? আমি ক্যাটালগ দেখে নিশ্চিত করে জানাতে পারব।"
            ),
            facts=(),
            seller_confirmation=("পণ্যটি শনাক্ত না হওয়া পর্যন্ত দাম ও স্টক নিশ্চিত করা যাচ্ছে না।",),
        )

    lines = ["ওয়ালাইকুম আসসালাম! Rupkotha-তে আগ্রহের জন্য ধন্যবাদ।"]
    for fact in facts:
        availability = "স্টকে আছে" if fact["availability"] == "available" else "এই মুহূর্তে স্টকে নেই"
        variant = f" ({fact['variant_name']})" if fact["variant_name"] else ""
        lines.append(
            f"{fact['product_name']}{variant}: {fact['price_bdt']} BDT — {availability}."
        )
    confirmations: list[str] = []
    message = context.message_for_provider.casefold()
    if any(token in message for token in ("delivery", "charge", "ডেলিভারি", "চার্জ", "savar", "ঢাকা")):
        confirmations.append("আপনার এলাকার ডেলিভারি চার্জ ও সময় seller confirmation-এর পর জানানো হবে।")
    if any(token in message for token in ("cash", "cod", "payment", "পেমেন্ট", "ক্যাশ")):
        confirmations.append("পেমেন্ট/Cash on Delivery availability seller confirmation-এর পর নিশ্চিত করা হবে।")
    if any(token in message for token in ("discount", "offer", "ছাড়", "অফার")):
        confirmations.append("কোনো discount বা offer নিশ্চিতভাবে বলা হয়নি; seller review প্রয়োজন।")
    if confirmations:
        lines.extend(confirmations)
    lines.append("অর্ডার নিশ্চিত করার আগে অনুগ্রহ করে আপনার পছন্দের ভ্যারিয়েন্ট ও ঠিকানা জানাবেন।")
    return DraftResult(draft="\n".join(lines), facts=facts, seller_confirmation=tuple(confirmations))
