"""Offline CLI checks. Run: python3 tests/test_fetch_data.py"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import call, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fetch_data as fetch  # noqa: E402


class FetchDataTests(unittest.TestCase):
    def test_etf_preview(self):
        output = io.StringIO()
        with patch.object(fetch, "download") as download, redirect_stdout(output):
            self.assertEqual(fetch.main(["--etf", "--dry-run"]), 0)
        download.assert_not_called()
        self.assertEqual(output.getvalue(),
                         "extensive/data/ (10y): SPY, QQQ, DIA, IWM, VTI, EFA, GLD, TLT\n")

    def test_download_selection(self):
        bnf = call(fetch.BNF_TICKERS, "5y", 200, os.path.join(fetch.BASE, "bnf", "data"))
        directory = os.path.join(fetch.BASE, "extensive", "data")
        extensive = call(fetch.EXTENSIVE_TICKERS, "10y", 500, directory)
        etf = call(fetch.ETF_TICKERS, "10y", 500, directory)
        for args, expected in [
            ([], [bnf, extensive]),
            (["--bnf"], [bnf]),
            (["--extensive"], [extensive]),
            (["--bnf", "--extensive"], [bnf, extensive]),
            (["--etf"], [etf]),
            (["--bnf", "--etf"], [bnf, etf]),
            (["--extensive", "--etf"], [extensive]),
        ]:
            with self.subTest(args=args), patch.object(fetch, "download") as download:
                self.assertEqual(fetch.main(args), 0)
                self.assertEqual(download.call_args_list, expected)


if __name__ == "__main__":
    unittest.main()
