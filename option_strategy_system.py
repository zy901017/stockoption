"""
This is a copy of the OptionStrategySystem module so that the Vercel
serverless function can import it without dependency on external files.  See
the root-level option_strategy_system.py for the full documentation.  This
version is identical to the original at the time of project creation.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Any, Optional


class DataEngine:
    def __init__(self):
        # Read API credentials from environment variables.  Set these in Vercel
        # under Project Settings → Environment Variables.
        import os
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
        Fetch the latest price for the given symbol.

        In this demonstration implementation we return a placeholder
        value because no external API calls are made.  In a real
        deployment you should use the Finnhub API, IBKR or another
        reliable data provider to obtain the current market price.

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
        # Placeholder for demonstration.  Replace with actual API call.
        return 100.0

    def fetch_historical_prices(self, symbol: str, period: str = '1y', interval: str = '1d') -> Any:
        """
        Retrieve historical price data for a symbol.

        The returned object should contain at least a list of closing
        prices ordered oldest to newest.  The ``period`` argument
        defines the total lookback window (e.g. '6mo' for six months)
        and ``interval`` defines the granularity (e.g. '1d' for daily).

        In this demo implementation we return a synthetic price
        series so that downstream computations have something to
        operate on.  In production you should call your data provider
        (Finnhub, IBKR, etc.) and cache results in
        ``self._historical_cache`` as appropriate.

        Parameters
        ----------
        symbol : str
            Ticker symbol.
        period : str, optional
            Total lookback window.  Supported formats include
            ``'6mo'``, ``'1y'``.  Defaults to ``'1y'``.
        interval : str, optional
            Granularity.  Defaults to daily ('1d').

        Returns
        -------
        Dict[str, Any]
            A dictionary with a ``'prices'`` key mapping to a list of
            floats representing closing prices.
        """
        # Return cached synthetic data if available
        cache_key = (symbol, period, interval)
        if cache_key in self._historical_cache:
            return self._historical_cache[cache_key]

        # Generate a simple synthetic price series that oscillates
        # around 100 with small random noise.  This allows the
        # demonstrator to compute statistics without real data.
        import random
        import math

        length = 252  # approximate number of trading days in a year
        if period.endswith('mo'):
            months = int(period[:-2])
            length = max(20, months * 21)
        elif period.endswith('y'):
            years = int(period[:-1])
            length = max(20, years * 252)

        base = 100.0
        prices: List[float] = []
        for i in range(length):
            # Simple oscillating pattern with noise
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

        This simplified implementation derives the regime from the
        underlying price series.  It classifies the trend based on
        moving average comparisons and volatility relative to a
        baseline.  Skew is not computed without an option chain, so
        it remains 'neutral'.

        Parameters
        ----------
        symbol : str
            The ticker symbol to evaluate.

        Returns
        -------
        Dict[str, str]
            A dictionary with keys ``trend``, ``volatility`` and
            ``skew`` indicating the assessed market regime.
        """
        # Fetch historical prices (6 months of daily data) from the data engine.
        hist = self.data_engine.fetch_historical_prices(symbol, period='6mo', interval='1d')
        prices = hist.get('prices', []) if isinstance(hist, dict) else []
        n = len(prices)
        if n < 20:
            # Not enough data: return neutral values
            return {'trend': 'neutral', 'volatility': 'neutral', 'skew': 'neutral'}

        # Compute simple moving averages
        short = sum(prices[-20:]) / 20.0  # 20‑day MA
        long = sum(prices[-60:]) / 60.0   # 60‑day MA

        if short > long * 1.02:
            trend = 'bull'
        elif short < long * 0.98:
            trend = 'bear'
        else:
            trend = 'neutral'

        # Compute realised volatility (annualised std dev of daily returns)
        import math
        returns = [ (prices[i] - prices[i-1]) / prices[i-1] for i in range(1, n) ]
        # Annualised standard deviation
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

        # Skew is neutral in this simplified version
        return {'trend': trend, 'volatility': vol_regime, 'skew': 'neutral'}


class PositioningProxyEngine:
    def __init__(self, data_engine: DataEngine):
        self.data_engine = data_engine

    def compute_proxies(self, symbol: str) -> Dict[str, Any]:
        """
        Compute simplified positioning proxies for the given symbol.

        In lieu of full option chain data, this implementation uses
        placeholder values derived from the underlying price history.
        The proxies include:

        * ``oi_density`` – an estimate of where open interest is
          concentrated relative to the current price.  Here it is
          approximated as the ratio between the 20‑day price range and
          the 60‑day range (values near 1 imply concentrated OI).
        * ``skew_level`` – a dummy indicator of put/call skew based on
          recent returns (positive skew when returns skew negative).
        * ``term_slope`` – a simple proxy for the implied volatility
          term structure using the realised volatility trend.

        Parameters
        ----------
        symbol : str
            Ticker symbol.

        Returns
        -------
        Dict[str, Any]
            A dictionary with ``oi_density``, ``skew_level`` and
            ``term_slope`` values between 0 and 1.
        """
        hist = self.data_engine.fetch_historical_prices(symbol, period='6mo', interval='1d')
        prices = hist.get('prices', []) if isinstance(hist, dict) else []
        if len(prices) < 60:
            return {'oi_density': 0.5, 'skew_level': 0.5, 'term_slope': 0.5}

        # Open interest density proxy: ratio of recent range to longer range
        range_20 = max(prices[-20:]) - min(prices[-20:])
        range_60 = max(prices[-60:]) - min(prices[-60:])
        oi_density = 0.5
        if range_60 > 0:
            oi_density = min(1.0, max(0.0, range_20 / range_60))

        # Skew level proxy: based on distribution of returns (left‑skewed → high)
        returns = [ (prices[i] - prices[i-1]) / prices[i-1] for i in range(1, len(prices)) ]
        import statistics
        try:
            skew = statistics.mean((r - statistics.mean(returns)) ** 3 for r in returns)
            # Normalise roughly to [0,1]
            skew_level = max(0.0, min(1.0, 0.5 + skew * 10.0))
        except Exception:
            skew_level = 0.5

        # Term structure slope proxy: compare vol over short and longer windows
        import math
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
            # Ratio >1 implies inverted term structure (short vol higher)
            term_slope = max(0.0, min(1.0, ratio))

        return {
            'oi_density': round(oi_density, 3),
            'skew_level': round(skew_level, 3),
            'term_slope': round(term_slope, 3)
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
        """Compute JSON‑friendly scores for a list of candidates.

        This implementation returns a list of dictionaries where each
        entry contains only serialisable fields.  In a production
        environment you should replace the placeholder scoring logic
        with proper evaluation of expected return, risk, probability of
        profit, cost, etc.

        Parameters
        ----------
        candidates : List[StrategyCandidate]
            Candidate strategies returned by the router.
        objective : str
            The objective guiding the scoring (e.g. 'income', 'trend').

        Returns
        -------
        List[Dict[str, Any]]
            A list of dictionaries containing the candidate details and
            its score, sorted from highest to lowest score.
        """
        scored_list: List[Dict[str, Any]] = []
        for c in candidates:
            # Placeholder: constant score for each candidate.  Replace
            # with domain‑specific scoring logic.
            score = 0.5
            scored_list.append({
                'score': score,
                'name': c.name,
                'objective': c.objective,
                'notes': c.notes,
                'legs': c.legs
            })
        # Sort by score descending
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
        """Return the single top‑ranked strategy for the given symbol and objective.

        This method is a convenience wrapper around
        :meth:`get_top_strategies` and simply returns the first entry
        from the list of top candidates.  It preserves backward
        compatibility with earlier versions that expected only the
        candidate and its score.

        Parameters
        ----------
        symbol : str
            Underlying ticker.
        objective : str
            Trading objective: 'income', 'trend', 'volatility', 'event' or
            'hedge'.

        Returns
        -------
        Dict[str, Any]
            The best candidate dictionary with keys 'score', 'name',
            'objective', 'notes' and 'legs'.  If no candidates are
            available, an empty dictionary is returned.
        """
        data = self.get_top_strategies(symbol, objective, top_n=1)
        top = data.get('top_candidates', [])
        return top[0] if top else {}

    def get_top_strategies(self, symbol: str, objective: str, top_n: int = 1) -> Dict[str, Any]:
        """Determine the top N strategies for a symbol and objective.

        This method evaluates the market regime and positioning proxies,
        generates candidate strategies via the router, scores them and
        returns up to ``top_n`` of the highest‑ranked candidates along
        with context such as the regime, proxies and generation
        timestamp.  All returned objects are serialisable.

        Parameters
        ----------
        symbol : str
            Underlying ticker.
        objective : str
            Trading objective.
        top_n : int, optional
            Number of top candidates to return (default 1).  If fewer
            candidates exist than ``top_n``, all candidates are
            returned.

        Returns
        -------
        Dict[str, Any]
            A dictionary containing symbol, objective, regime,
            proxies, the list of top candidates, the total candidate
            count and a timestamp.
        """
        # Evaluate current market regime and positioning proxies
        regime = self.regime_engine.evaluate_regime(symbol)
        proxies = self.positioning_engine.compute_proxies(symbol)
        # Generate candidate structures
        candidates = self.strategy_router.route(symbol, regime, objective)
        # Score candidates
        scored = self.score_engine.score(candidates, objective)
        # Clamp top_n to the number of scored candidates
        n = max(1, top_n)
        top_list = scored[:n] if scored else []
        # Fetch additional contextual information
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

        These metrics are inspired by common factors used in quantitative
        analysis.  They are approximate and based solely on the
        historical prices returned from the data engine.  If the
        underlying data is insufficient, reasonable defaults are
        provided.

        Returns
        -------
        Dict[str, Any]
            Dictionary containing beta, sharpe_ratio,
            relative_strength_vs_spy, volatility_pct,
            momentum_6m and put_call_ratio.
        """
        # Fetch six months of daily prices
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

        # Compute daily returns
        returns = [ (prices[i] - prices[i-1]) / prices[i-1] for i in range(1, n) ]

        # Beta approximation: relative to a synthetic market index (SPY) if available
        # Since we don't fetch SPY data in this demo, we approximate beta as
        # the ratio of stock volatility to a fixed market volatility (20%)
        import math
        import statistics
        vol_stock = 0.0
        if returns:
            mu = sum(returns) / len(returns)
            var = sum((r - mu) ** 2 for r in returns) / max(1, len(returns) - 1)
            vol_stock = math.sqrt(var) * math.sqrt(252)
        market_vol = 0.20
        beta = vol_stock / market_vol if market_vol > 0 else None

        # Sharpe ratio: mean excess return / std deviation
        sharpe_ratio = None
        if returns:
            mean_ret = sum(returns) / len(returns)
            std_ret = math.sqrt(sum((r - mean_ret) ** 2 for r in returns) / max(1, len(returns) - 1))
            if std_ret > 0:
                sharpe_ratio = (mean_ret * 252) / (std_ret * math.sqrt(252))

        # Relative strength vs SPY: 6 month return difference
        # Without market data, approximate by comparing to an assumed 6% market return
        if prices:
            momentum_6m = (prices[-1] - prices[0]) / prices[0]
        else:
            momentum_6m = None
        market_return = 0.06  # assumed 6% benchmark over 6 months
        relative_strength = None
        if momentum_6m is not None:
            relative_strength = momentum_6m - market_return

        # Volatility as a percentage (annualised)
        volatility_pct = vol_stock

        # Put/Call ratio placeholder (no option chain available)
        put_call_ratio = 1.0

        return {
            'beta': round(beta, 3) if beta is not None else None,
            'sharpe_ratio': round(sharpe_ratio, 3) if sharpe_ratio is not None else None,
            'relative_strength_vs_spy': round(relative_strength, 3) if relative_strength is not None else None,
            'volatility_pct': round(volatility_pct, 3) if volatility_pct is not None else None,
            'momentum_6m': round(momentum_6m, 3) if momentum_6m is not None else None,
            'put_call_ratio': round(put_call_ratio, 3) if put_call_ratio is not None else None
        }