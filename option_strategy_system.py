"""
This is a copy of the OptionStrategySystem module so that the Vercel
serverless function can import it without dependency on external files.  See
the root-level option_strategy_system.py for the full documentation.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import os
import json
import urllib.request
import random
import math
import statistics


class DataEngine:
    def __init__(self):
        # Read API credentials from environment variables.  Set these in Vercel
        # under Project Settings → Environment Variables.
        self.finnhub_api_key = os.environ.get('FINNHUB_API_KEY')
        self.ibkr_client_id = os.environ.get('IBKR_CLIENT_ID')
        self.ibkr_api_key = os.environ.get('IBKR_API_KEY')

        self._price_cache: Dict[str, float] = {}
        self._option_chain_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._historical_cache: Dict[str, Any] = {}

    def fetch_current_positions(self) -> List[Dict[str, Any]]:
        return []

    def fetch_option_chain(self, symbol: str, expiry: Optional[str] = None) -> List[Dict[str, Any]]:
        return []

    def fetch_real_time_price(self, symbol: str) -> float:
        """
        Fetch the latest price for the given symbol using Finnhub API.

        Parameters
        ----------
        symbol : str
            Ticker symbol for which to retrieve the price.

        Returns
        -------
        float
            Latest traded price in dollars.  Defaults to 0.0 if no
            data is available.
        """
        if not self.finnhub_api_key:
            return 0.0
        url = f"https://finnhub.io/api/v1/quote?symbol={symbol}&token={self.finnhub_api_key}"
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                return data.get('c', 0.0)  # 'c' field is the current price
        except Exception:
            return 0.0

    def fetch_historical_prices(self, symbol: str, period: str = '1y', interval: str = '1d') -> Any:
        """
        Retrieve historical price data for a symbol using Finnhub API.

        Parameters
        ----------
        symbol : str
            Ticker symbol.
        period : str, optional
            Total lookback window, e.g. '6mo' or '1y'.
        interval : str, optional
            Granularity (currently supports daily '1d').

        Returns
        -------
        Dict[str, Any]
            A dictionary with a 'prices' key mapping to a list of closing
            prices ordered oldest to newest.
        """
        # If no API key, fall back to synthetic data
        if not self.finnhub_api_key:
            return self._generate_synthetic_prices(symbol, period)

        # Determine period in months
        months = 12
        if period.endswith('mo'):
            try:
                months = int(period[:-2])
            except ValueError:
                months = 6
        elif period.endswith('y'):
            try:
                years = int(period[:-1])
                months = years * 12
            except ValueError:
                months = 12

        # Convert months to seconds
        end_ts = int(datetime.utcnow().timestamp())
        start_ts = int((datetime.utcnow() - timedelta(days=30 * months)).timestamp())

        # Finnhub resolution 'D' corresponds to daily
        resolution = 'D'
        url = (f"https://finnhub.io/api/v1/stock/candle?"
               f"symbol={symbol}&resolution={resolution}"
               f"&from={start_ts}&to={end_ts}&token={self.finnhub_api_key}")
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                if data.get('s') != 'ok' or not data.get('c'):
                    # Fall back if API returns no data
                    return self._generate_synthetic_prices(symbol, period)
                return {'prices': data.get('c', [])}
        except Exception:
            return self._generate_synthetic_prices(symbol, period)

    def _generate_synthetic_prices(self, symbol: str, period: str) -> Dict[str, List[float]]:
        """
        Generate synthetic price series when real data is unavailable.
        """
        cache_key = (symbol, period, 'synthetic')
        if cache_key in self._historical_cache:
            return self._historical_cache[cache_key]

        length = 252  # approximate number of trading days in a year
        if period.endswith('mo'):
            try:
                months = int(period[:-2])
                length = max(20, months * 21)
            except ValueError:
                length = 6 * 21
        elif period.endswith('y'):
            try:
                years = int(period[:-1])
                length = max(20, years * 252)
            except ValueError:
                length = 1 * 252

        base = 100.0
        prices: List[float] = []
        for i in range(length):
            price = base + 2.0 * math.sin(i / 20.0) + random.uniform(-1.0, 1.0)
            prices.append(price)

        result = {'prices': prices}
        self._historical_cache[cache_key] = result
        return result


class RegimeEngine:
    def __init__(self, data_engine: DataEngine):
        self.data_engine = data_engine

    def evaluate_regime(self, symbol: str) -> Dict[str, str]:
        """
        Evaluate the current market regime for a given symbol.
        """
        hist = self.data_engine.fetch_historical_prices(symbol, period='6mo', interval='1d')
        prices = hist.get('prices', []) if isinstance(hist, dict) else []
        n = len(prices)
        if n < 20:
            return {'trend': 'neutral', 'volatility': 'neutral', 'skew': 'neutral'}

        short_ma = sum(prices[-20:]) / 20.0
        long_ma = sum(prices[-60:]) / 60.0 if n >= 60 else sum(prices) / n

        if short_ma > long_ma * 1.02:
            trend = 'bull'
        elif short_ma < long_ma * 0.98:
            trend = 'bear'
        else:
            trend = 'neutral'

        returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, n)]
        mean_ret = sum(returns) / len(returns)
        variance = sum((r - mean_ret) ** 2 for r in returns) / max(1, len(returns) - 1)
        vol = math.sqrt(variance) * math.sqrt(252)

        if vol > 0.40:
            vol_regime = 'high'
        elif vol > 0.25:
            vol_regime = 'elevated'
        elif vol < 0.15:
            vol_regime = 'low'
        else:
            vol_regime = 'neutral'

        return {'trend': trend, 'volatility': vol_regime, 'skew': 'neutral'}


class PositioningProxyEngine:
    def __init__(self, data_engine: DataEngine):
        self.data_engine = data_engine

    def compute_proxies(self, symbol: str) -> Dict[str, Any]:
        """
        Compute simplified positioning proxies for the given symbol.
        """
        hist = self.data_engine.fetch_historical_prices(symbol, period='6mo', interval='1d')
        prices = hist.get('prices', []) if isinstance(hist, dict) else []
        if len(prices) < 60:
            return {'oi_density': 0.5, 'skew_level': 0.5, 'term_slope': 0.5}

        range_20 = max(prices[-20:]) - min(prices[-20:])
        range_60 = max(prices[-60:]) - min(prices[-60:])
        oi_density = 0.5
        if range_60 > 0:
            oi_density = min(1.0, max(0.0, range_20 / range_60))

        returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices))]
        try:
            skew = statistics.mean((r - statistics.mean(returns)) ** 3 for r in returns)
            skew_level = max(0.0, min(1.0, 0.5 + skew * 10.0))
        except Exception:
            skew_level = 0.5

        def ann_vol(window):
            if len(returns) < window:
                return 0.0
            subset = returns[-window:]
            mu = sum(subset) / len(subset)
            var = sum((r - mu) ** 2 for r in subset) / max(1, len(subset) - 1)
            return math.sqrt(var) * math.sqrt(252)

        vol_short = ann_vol(20)
        vol_long = ann_vol(60)
        term_slope = 0.5
        if vol_long > 0:
            ratio = vol_short / vol_long
            term_slope = max(0.0, min(1.0, ratio))

        return {
            'oi_density': round(oi_density, 3),
            'skew_level': round(skew_level, 3),
            'term_slope': round(term_slope, 3),
        }


@dataclass
class StrategyCandidate:
    name: str
    legs: List[Dict[str, Any]]
    objective: str
    notes: Optional[str] = None


class StrategyRouter:
    def route(self, symbol: str, regime: Dict[str, str], objective: str) -> List[StrategyCandidate]:
        candidates: List[StrategyCandidate] = []
        trend = regime.get('trend', 'neutral')
        vol = regime.get('volatility', 'neutral')
        if objective == 'income':
            if vol in ['high', 'elevated']:
                candidates.append(StrategyCandidate(
                    name='Iron Condor',
                    legs=[
                        {'type': 'put', 'direction': 'short', 'strike_offset': -0.1},
                        {'type': 'put', 'direction': 'long', 'strike_offset': -0.2},
                        {'type': 'call', 'direction': 'short', 'strike_offset': 0.1},
                        {'type': 'call', 'direction': 'long', 'strike_offset': 0.2},
                    ],
                    objective=objective,
                    notes='High IV; short premium collected'
                ))
            else:
                candidates.append(StrategyCandidate(
                    name='Put Calendar Spread',
                    legs=[
                        {'type': 'put', 'direction': 'long', 'expiry_offset': 2},
                        {'type': 'put', 'direction': 'short', 'expiry_offset': 1},
                    ],
                    objective=objective,
                    notes='Low IV; collect theta while owning vega'
                ))
        elif objective == 'trend':
            if trend in ['bull', 'up']:
                candidates.append(StrategyCandidate(
                    name='Call Debit Spread',
                    legs=[
                        {'type': 'call', 'direction': 'long', 'strike_offset': 0.0},
                        {'type': 'call', 'direction': 'short', 'strike_offset': 0.05},
                    ],
                    objective=objective,
                    notes='Directional play with limited risk'
                ))
                candidates.append(StrategyCandidate(
                    name='PMCC',
                    legs=[
                        {'type': 'stock', 'direction': 'long', 'quantity': 100},
                        {'type': 'call', 'direction': 'short', 'strike_offset': 0.1, 'expiry_offset': 1},
                    ],
                    objective=objective,
                    notes='Poor man covered call: synthetic long stock with call income'
                ))
            elif trend in ['bear', 'down']:
                candidates.append(StrategyCandidate(
                    name='Put Debit Spread',
                    legs=[
                        {'type': 'put', 'direction': 'long', 'strike_offset': 0.0},
                        {'type': 'put', 'direction': 'short', 'strike_offset': -0.05},
                    ],
                    objective=objective,
                    notes='Bearish directional play'
                ))
        elif objective == 'volatility':
            if vol in ['low', 'neutral']:
                candidates.append(StrategyCandidate(
                    name='Long Straddle',
                    legs=[
                        {'type': 'call', 'direction': 'long', 'strike_offset': 0.0},
                        {'type': 'put', 'direction': 'long', 'strike_offset': 0.0},
                    ],
                    objective=objective,
                    notes='Expecting volatility expansion'
                ))
            elif vol in ['high', 'elevated']:
                candidates.append(StrategyCandidate(
                    name='Iron Fly',
                    legs=[
                        {'type': 'call', 'direction': 'short', 'strike_offset': 0.0},
                        {'type': 'call', 'direction': 'long', 'strike_offset': 0.1},
                        {'type': 'put', 'direction': 'short', 'strike_offset': 0.0},
                        {'type': 'put', 'direction': 'long', 'strike_offset': -0.1},
                    ],
                    objective=objective,
                    notes='Short volatility structure with limited risk'
                ))
        return candidates


class ScoreEngine:
    def __init__(self, data_engine: DataEngine):
        self.data_engine = data_engine

    def score(self, candidates: List[StrategyCandidate], objective: str) -> List[Dict[str, Any]]:
        """Compute JSON‑friendly scores for a list of candidates."""
        scored_list: List[Dict[str, Any]] = []
        for c in candidates:
            # Placeholder: constant score for each candidate.  Replace with domain‑specific scoring logic.
            score = 0.5
            scored_list.append({
                'score': score,
                'name': c.name,
                'objective': c.objective,
                'notes': c.notes,
                'legs': c.legs
            })
        scored_list.sort(key=lambda x: x['score'], reverse=True)
        return scored_list


class OptionStrategySystem:
    def __init__(self):
        self.data_engine = DataEngine()
        self.regime_engine = RegimeEngine(self.data_engine)
        self.positioning_engine = PositioningProxyEngine(self.data_engine)
        self.strategy_router = StrategyRouter()
        self.score_engine = ScoreEngine(self.data_engine)

    def get_best_strategy(self, symbol: str, objective: str) -> Dict[str, Any]:
        """Return the single top‑ranked strategy for the given symbol and objective."""
        data = self.get_top_strategies(symbol, objective, top_n=1)
        top = data.get('top_candidates', [])
        return top[0] if top else {}

    def get_top_strategies(self, symbol: str, objective: str, top_n: int = 1) -> Dict[str, Any]:
        """Determine the top N strategies for a symbol and objective."""
        regime = self.regime_engine.evaluate_regime(symbol)
        proxies = self.positioning_engine.compute_proxies(symbol)
        candidates = self.strategy_router.route(symbol, regime, objective)
        scored = self.score_engine.score(candidates, objective)
        n = max(1, top_n)
        top_list = scored[:n] if scored else []
        price = self.data_engine.fetch_real_time_price(symbol)
        metrics = self._compute_stock_metrics(symbol)

        return {
            'symbol': symbol,
            'objective': objective,
            'price': price,
            'regime': regime,
            'proxies': proxies,
            'metrics': metrics,
            'top_candidates': top_list,
            'candidates_count': len(scored),
            'generated_at': datetime.utcnow().isoformat() + 'Z'
        }

    def _compute_stock_metrics(self, symbol: str) -> Dict[str, Any]:
        """
        Compute a set of descriptive statistics for the underlying symbol.
        """
        hist = self.data_engine.fetch_historical_prices(symbol, period='6mo', interval='1d')
        prices = hist.get('prices', []) if isinstance(hist, dict) else []
        n = len(prices)
        if n < 40:
            return {
                'beta': None,
                'sharpe_ratio': None,
                'relative_strength_vs_spy': None,
                'volatility_pct': None,
                'momentum_6m': None,
                'put_call_ratio': None
            }

        returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, n)]

        # Beta approximation
        vol_stock = 0.0
        if returns:
            mu = sum(returns) / len(returns)
            var = sum((r - mu) ** 2 for r in returns) / max(1, len(returns) - 1)
            vol_stock = math.sqrt(var) * math.sqrt(252)
        market_vol = 0.20
        beta = vol_stock / market_vol if market_vol > 0 else None

        # Sharpe ratio
        sharpe_ratio = None
        if returns:
            mean_ret = sum(returns) / len(returns)
            std_ret = math.sqrt(sum((r - mean_ret) ** 2 for r in returns) / max(1, len(returns) - 1))
            if std_ret > 0:
                sharpe_ratio = (mean_ret * 252) / (std_ret * math.sqrt(252))

        # Relative strength vs SPY (approximate: benchmark 6%)
        if prices:
            momentum_6m = (prices[-1] - prices[0]) / prices[0]
        else:
            momentum_6m = None
        relative_strength = None
        if momentum_6m is not None:
            relative_strength = momentum_6m - 0.06

        volatility_pct = vol_stock
        put_call_ratio = 1.0

        return {
            'beta': round(beta, 3) if beta is not None else None,
            'sharpe_ratio': round(sharpe_ratio, 3) if sharpe_ratio is not None else None,
            'relative_strength_vs_spy': round(relative_strength, 3) if relative_strength is not None else None,
            'volatility_pct': round(volatility_pct, 3) if volatility_pct is not None else None,
            'momentum_6m': round(momentum_6m, 3) if momentum_6m is not None else None,
            'put_call_ratio': round(put_call_ratio, 3),
        }
