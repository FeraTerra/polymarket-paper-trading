"""Reference Polymarket Binary-Claim Market Maker for Fera Terra L3 FIFO Backtesting.

Models three Polymarket CLOB realities that naive mid-price paper traders miss:
1. $0.001 tick queues with 5,000-15,000 shares resting ahead of newly posted maker orders.
2. Conditional Token Framework (CTF) collateral splits required before quoting YES asks.
3. Cancel-window adverse selection when breaking macro news sweeps stale quotes.
"""

from __future__ import annotations

import contextlib
from typing import Optional

from arenatwin.proxy_gateway import FaultInjectedError, SimulationSession
from arenatwin.types import MarketSpec


class ArenaTwinBot:
    """Inventory-skewing passive Polymarket market maker with non-self BBO tracking."""

    def __init__(
        self,
        *,
        half_spread_ticks: int = 1,
        quote_size_lots: int = 150,
        requote_threshold_ticks: int = 2,
        max_inventory_lots: int = 1200,
    ) -> None:
        self.half_spread_ticks = int(half_spread_ticks)
        self.quote_size_lots = int(quote_size_lots)
        self.requote_threshold_ticks = int(requote_threshold_ticks)
        self.max_inventory_lots = int(max_inventory_lots)
        self._active_bid_coid: Optional[str] = None
        self._active_ask_coid: Optional[str] = None
        self._quoted_mid_ticks: Optional[int] = None
        self._seeded_markets: set[int] = set()

    def _net_inventory_lots(self, session: SimulationSession, market_id: int) -> int:
        inv = 0
        for fill in session.real_fills:
            if fill.market_id == market_id:
                inv += fill.qty_lots if fill.side == "bid" else -fill.qty_lots
        return inv

    def on_tick(
        self,
        session: SimulationSession,
        spec: MarketSpec,
        best_bid_usd: float,
        best_ask_usd: float,
        mid_usd: float,
        step_idx: int,
    ) -> None:
        if (
            spec.kind == "claim"
            and spec.venue == "polymarket"
            and not getattr(session, "allow_synthetic_short", False)
            and spec.market_id not in self._seeded_markets
        ):
            seed_lots = max(self.max_inventory_lots, self.quote_size_lots * 4)
            with contextlib.suppress(Exception):
                session.split_claim_position(spec.symbol, spec.lots_to_size(seed_lots))
            self._seeded_markets.add(spec.market_id)

        active_bid_tr = None
        if self._active_bid_coid:
            tr = session.orders_by_client_id.get(self._active_bid_coid)
            if tr is None or tr.status != "open":
                self._active_bid_coid = None
            else:
                active_bid_tr = tr

        active_ask_tr = None
        if self._active_ask_coid:
            tr = session.orders_by_client_id.get(self._active_ask_coid)
            if tr is None or tr.status != "open":
                self._active_ask_coid = None
            else:
                active_ask_tr = tr

        eff_bb = best_bid_usd
        eff_ba = best_ask_usd
        if active_bid_tr is not None or active_ask_tr is not None:
            bk = session.shadow.get_l3_book(spec.market_id, depth=4, l3_depth=16)
            if active_bid_tr is not None:
                rem_b = max(0, active_bid_tr.qty_lots - active_bid_tr.filled_lots_real)
                b_lvls = bk.get("bids") or []
                if len(b_lvls) >= 2 and int(b_lvls[0][0]) == active_bid_tr.price_ticks and int(b_lvls[0][1]) <= rem_b:
                    eff_bb = spec.ticks_to_price(int(b_lvls[1][0]))
            if active_ask_tr is not None:
                rem_a = max(0, active_ask_tr.qty_lots - active_ask_tr.filled_lots_real)
                a_lvls = bk.get("asks") or []
                if len(a_lvls) >= 2 and int(a_lvls[0][0]) == active_ask_tr.price_ticks and int(a_lvls[0][1]) <= rem_a:
                    eff_ba = spec.ticks_to_price(int(a_lvls[1][0]))
            if eff_bb > 0.0 and eff_ba > 0.0:
                mid_usd = 0.5 * (eff_bb + eff_ba)

        mid_t = spec.price_to_ticks(mid_usd)
        inv_lots = self._net_inventory_lots(session, spec.market_id)

        need_requote = (
            self._quoted_mid_ticks is None
            or abs(mid_t - self._quoted_mid_ticks) >= self.requote_threshold_ticks
            or (self._active_bid_coid is None and self._active_ask_coid is None)
        )
        if not need_requote:
            return

        for coid in (self._active_bid_coid, self._active_ask_coid):
            if coid is not None:
                with contextlib.suppress(FaultInjectedError):
                    session.cancel_order(client_order_id=coid)
        self._active_bid_coid = None
        self._active_ask_coid = None

        skew_ticks = int(round(-2.0 * (inv_lots / max(1, self.max_inventory_lots))))
        reservation_t = mid_t + skew_ticks

        bb_t = spec.price_to_ticks(eff_bb) if eff_bb > 0 else (reservation_t - self.half_spread_ticks)
        ba_t = spec.price_to_ticks(eff_ba) if eff_ba > 0 else (reservation_t + self.half_spread_ticks)
        bid_t = max(1, min(bb_t, reservation_t - self.half_spread_ticks + 1))
        ask_t = min(spec.claim_cap_ticks - 1, max(ba_t, reservation_t + self.half_spread_ticks - 1))
        if ask_t <= bid_t:
            ask_t = min(spec.claim_cap_ticks - 1, bid_t + 1)

        sz = spec.lots_to_size(self.quote_size_lots)
        if inv_lots < self.max_inventory_lots and bid_t < ask_t:
            with contextlib.suppress(FaultInjectedError):
                r_b = session.submit_order(
                    symbol=spec.symbol,
                    side="bid",
                    price_usd=spec.ticks_to_price(bid_t),
                    size=sz,
                    post_only=True,
                )
                if r_b.get("ok"):
                    self._active_bid_coid = str(r_b["client_order_id"])

        if inv_lots > -self.max_inventory_lots and ask_t > bid_t:
            with contextlib.suppress(FaultInjectedError):
                r_a = session.submit_order(
                    symbol=spec.symbol,
                    side="ask",
                    price_usd=spec.ticks_to_price(ask_t),
                    size=sz,
                    post_only=True,
                )
                if r_a.get("ok"):
                    self._active_ask_coid = str(r_a["client_order_id"])

        self._quoted_mid_ticks = mid_t
