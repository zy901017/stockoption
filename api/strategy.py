"""
Vercel Python Serverless function for option strategy recommendations.

This module defines a single HTTP handler class compatible with the
Vercel Python runtime.  It exposes a GET endpoint at `/api/strategy`
which accepts query parameters for the underlying symbol, the
trading objective and an optional number of top strategies to return.
It uses the OptionStrategySystem defined in the same repository to
evaluate the market regime, generate candidate structures, score them
and return a JSON response.

Example usage::

    GET /api/strategy?symbol=AAPL&objective=trend&top=2

The response will contain a JSON object with keys ``ok`` and
``data``.  If ``ok`` is ``True``, ``data`` holds the symbol,
objective, regime, proxies, top candidates, candidate count and
generation timestamp.  If an error occurs, ``ok`` is ``False`` and
``error`` contains a message.

Note
----
* Vercel automatically detects this file under the `api/` directory and
  deploys it as a Python serverless function.  Do not wrap the handler
  in AWS Lambda style signatures.  Instead, define a subclass of
  :class:`http.server.BaseHTTPRequestHandler` as shown below.
* Set any required environment variables (e.g. FINNHUB_API_KEY) via
  Vercel project settings.
"""

from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
from option_strategy_system import OptionStrategySystem


class handler(BaseHTTPRequestHandler):
    """HTTP request handler for the option strategy API."""

    def do_GET(self) -> None:
        """Handle GET requests to the strategy endpoint.

        Query Parameters
        ----------------
        symbol : str, optional
            Underlying ticker symbol, defaults to ``AAPL`` if not provided.
        objective : str, optional
            Trading objective, defaults to ``income``.  Valid values are
            ``income``, ``trend`` and ``volatility``.  Invalid values
            will be treated as ``income``.
        top or top_n : int, optional
            Number of top strategies to return.  If omitted or invalid,
            defaults to ``1``.

        The handler writes a JSON response with keys ``ok`` and either
        ``data`` or ``error``.
        """
        try:
            # Parse the query string from the request path
            query = parse_qs(urlparse(self.path).query)

            # Extract symbol, defaulting to AAPL
            symbol = (query.get('symbol', ['AAPL'])[0] or 'AAPL').upper()

            # Extract objective and normalise
            objective = (query.get('objective', ['income'])[0] or 'income').lower()
            if objective not in {'income', 'trend', 'volatility', 'event', 'hedge'}:
                objective = 'income'

            # Extract top_n parameter, support both `top` and `top_n`
            top_str = query.get('top', query.get('top_n', ['1']))[0]
            try:
                top_n = int(top_str)
                if top_n <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                top_n = 1

            # Instantiate the strategy system and get results
            system = OptionStrategySystem()
            data = system.get_top_strategies(symbol, objective, top_n)

            # Build success response
            body_dict = {
                'ok': True,
                'data': data,
            }
            body = json.dumps(body_dict, ensure_ascii=False).encode('utf-8')

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            # Disable caching by always sending fresh data
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        except Exception as e:
            # On any exception, return a 500 error with details
            error_body = json.dumps({
                'ok': False,
                'error': str(e),
            }, ensure_ascii=False).encode('utf-8')
            self.send_response(500)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(error_body)