import json
import math
import sys
import threading
import urllib.error
import urllib.request

from PySide6.QtCore import QTimer, Signal, Qt
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QVBoxLayout,
)

from ui_main_window import Ui_MainWindow

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView

    _WEBVIEW_AVAILABLE = True
except ImportError:
    _WEBVIEW_AVAILABLE = False


class MainWindow(QMainWindow, Ui_MainWindow):
    price_updated = Signal(str, str, float)

    def __init__(self):
        super(MainWindow, self).__init__()
        self.setupUi(self)
        self.resize(300, 300)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self._symbol = "BTCUSDT"
        self._tv_symbol = "BYBIT:BTCUSDT.P"
        self._price_interval = "1"
        self._kline_limit = 2
        self._last_price = None
        self._fetching = False
        self._chart_enabled = _WEBVIEW_AVAILABLE
        self.pushButton.setCheckable(True)
        self.pushButton.setChecked(True)
        self.pushButton.setText("Hide Chart")
        self.pushButton.toggled.connect(self._on_chart_toggle)
        self.horizontalSlider.setMinimum(30)
        self.horizontalSlider.setMaximum(100)
        self.horizontalSlider.setValue(100)
        self.horizontalSlider.valueChanged.connect(self._on_opacity_changed)
        if self._chart_enabled:
            self._init_charts()
        else:
            self.sub_price.setText("Chart unavailable: install PySide6-Addons")
        self._apply_text_style()
        self.price_updated.connect(self._apply_price)
        self._timer = QTimer(self)
        self._timer.setInterval(2_000)
        self._timer.timeout.connect(self.fetch_price)
        self.fetch_price()
        self._timer.start()

    def fetch_price(self):
        if self._fetching:
            return
        self._fetching = True
        threading.Thread(target=self._fetch_price_worker, daemon=True).start()

    def _fetch_price_worker(self):
        url = (
            "https://api.bybit.com/v5/market/kline"
            f"?category=linear&symbol={self._symbol}"
            f"&interval={self._price_interval}&limit={self._kline_limit}"
        )
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "coin-app",
                "Accept": "application/json",
            },
        )
        price_text = "Price unavailable"
        detail_text = ""
        price = float("nan")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = response.read().decode("utf-8")
            data = json.loads(payload)
            raw_list = data["result"]["list"]
            price = float(raw_list[0][4])
            price_text = f"{price:,.2f}"
        except (urllib.error.URLError, ValueError, KeyError, TypeError) as exc:
            detail_text = str(exc) or exc.__class__.__name__
        self.price_updated.emit(price_text, detail_text, price)

    def _apply_price(self, price_text, detail_text, price_value):
        self.sub_price.setText(detail_text)
        self.setWindowTitle(f"{self._symbol}")
        if not math.isnan(price_value):
            arrow = "-"
            if self._last_price is None:
                self.main_price.setStyleSheet(
                    "font-size: 20px; font-weight: 600; letter-spacing: 1px;"
                )
            elif price_value > self._last_price:
                arrow = "^"
                self.main_price.setStyleSheet(
                    "font-size: 20px; font-weight: 600; "
                    "letter-spacing: 1px; color: #1a8f3c;"
                )
            elif price_value < self._last_price:
                arrow = "v"
                self.main_price.setStyleSheet(
                    "font-size: 20px; font-weight: 600; "
                    "letter-spacing: 1px; color: #c0392b;"
                )
            self._last_price = price_value
            self.main_price.setText(f"{price_text} {arrow}")
        else:
            self.main_price.setText(price_text)
        self._fetching = False

    def _init_charts(self):
        chart_specs = [
            (self.mychart1, "1"),
            (self.mychart2, "15"),
            (self.mychart3, "60"),
            (self.mychart4, "D"),
        ]
        self._chart_views = []
        for widget, interval in chart_specs:
            layout = widget.layout()
            if layout is None:
                layout = QVBoxLayout(widget)
            webview = QWebEngineView(widget)
            webview.setHtml(self._tradingview_html(interval))
            layout.addWidget(webview)
            self._chart_views.append(webview)

    def _apply_text_style(self):
        self.main_price.setStyleSheet(
            "font-size: 20px; font-weight: 600; letter-spacing: 1px;"
        )
        self.sub_price.setStyleSheet("font-size: 12px; color: #666;")

    def _on_chart_toggle(self, checked):
        self.mychart1.setVisible(checked)
        self.mychart2.setVisible(checked)
        self.mychart3.setVisible(checked)
        self.mychart4.setVisible(checked)
        self.pushButton.setText("Hide Chart" if checked else "Show Chart")

    def _on_opacity_changed(self, value):
        self.setWindowOpacity(value / 100.0)

    def _tradingview_html(self, interval):
        return f"""<!doctype html>
<html>
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
      html, body {{
        margin: 0;
        padding: 0;
        height: 100%;
        background: #ffffff;
      }}
      #tv-chart {{
        height: 100%;
      }}
    </style>
  </head>
  <body>
    <div id="tv-chart"></div>
    <script src="https://s3.tradingview.com/tv.js"></script>
    <script>
      new TradingView.widget({{
        autosize: true,
        symbol: "{self._tv_symbol}",
        interval: "{interval}",
        timezone: "Etc/UTC",
        theme: "light",
        style: "1",
        locale: "en",
        hide_top_toolbar: true,
        allow_symbol_change: false,
        container_id: "tv-chart"
      }});
    </script>
  </body>
</html>"""


app = QApplication(sys.argv)
with open("./styles/main_style.qss", "r", encoding="utf-8") as f:
    app.setStyleSheet(f.read())

window = MainWindow()
window.show()
sys.exit(app.exec())
