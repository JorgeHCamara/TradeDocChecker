"""Market profiles: what differs between the markets the checker supports.

The pipeline, the checks, OCR and the eval are shared. A profile holds only
the market-specific details, and every trade is checked with the profile of
the market the goods ship from:

    commodities     which commodities the market trades, with the standard
                    bushel weight (lb) used to convert bushels to metric tons
    company_forms   legal-form words ignored when comparing company names
    prompt_notes    extra instructions for the extraction prompt

The Brazil profile keeps the checker's original rules and adds no prompt notes,
so the Brazilian extraction prompt is unchanged. (The schema's commodity list is
shared and now includes the Canadian commodities.)
"""

from dataclasses import dataclass

# Legal-form words common to both markets' trading partners.
COMMON_COMPANY_FORMS = frozenset({
    "ltd", "limited", "pte", "plc", "inc", "incorporated", "llc",
    "corp", "corporation", "co", "company",
    "sa", "ag", "gmbh", "bv", "nv", "srl", "spa",
})


@dataclass(frozen=True)
class MarketProfile:
    id: str  # "br" or "ca"
    name: str
    description: str  # shown in the web app
    commodities: dict[str, float]  # commodity -> standard bushel weight in lb
    company_forms: frozenset[str]
    prompt_notes: str = ""

    def lb_per_bushel(self, commodity: str | None) -> float | None:
        return self.commodities.get(commodity) if commodity else None


BRAZIL = MarketProfile(
    id="br",
    name="Brazil",
    description="Brazilian export trades: soybean and corn contracts and their commercial invoices.",
    commodities={"soybeans": 60, "corn": 56},
    company_forms=COMMON_COMPANY_FORMS | {"ltda", "eireli"},
)

# Bushel weights: the standard Canadian weights as commonly published (wheat and
# durum 60 lb, canola 50, barley 48, oats 34, soybeans 60, corn 56). Confirm against
# the Canadian Grain Commission's tables before relying on them for real trades.
CANADA = MarketProfile(
    id="ca",
    name="Canada",
    description="Canadian export trades: canola, wheat, durum and soybean contracts and their "
    "commercial invoices, in English or French.",
    commodities={"canola": 50, "wheat": 60, "durum": 60, "barley": 48, "oats": 34, "soybeans": 60, "corn": 56},
    company_forms=COMMON_COMPANY_FORMS | {"ltee", "limitee", "ulc", "lp", "senc", "inc"},
    prompt_notes="""

Canadian documents:
- They may be in English, French or both. Extract the same fields whatever the language.
- French number format uses spaces (or periods) between thousands and a comma for decimals: \
"61 250,000" is 61250 and "12 296 490,00" is 12296490.
- Dates written only with numbers are ambiguous in Canada: "05/11/2026" can be 5 November or \
May 11. If both the day and the month are 12 or less (and not the same number) and the document \
does not make the order clear, return null for that date's value (and still give its source). \
Never guess. When one \
number is above 12 ("18/11/2026"), the order is clear.""",
)

MARKETS: dict[str, MarketProfile] = {m.id: m for m in (BRAZIL, CANADA)}
DEFAULT_MARKET = "br"


def get_market(market_id: str | None) -> MarketProfile:
    """The profile for a market id; None means the default (Brazil)."""
    market = MARKETS.get(market_id or DEFAULT_MARKET)
    if market is None:
        raise ValueError(f"unknown market {market_id!r}; choose one of {', '.join(MARKETS)}")
    return market
