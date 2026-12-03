"""Experimental FloofyWallet desktop client. Run: python -m floofywallet.desktop."""
import sys
from html import escape
from io import BytesIO
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from PyQt5.QtCore import QObject, QThread, Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QPixmap, QRegion
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QCheckBox, QRadioButton, QButtonGroup, QInputDialog,
)

import qrcode

from .recovery import retry_latest
from .recovery_preview import preview_replacement
from .transaction_display import amount_html
from .projected_balance import outgoing_projection
from .transaction_links import tx_link_html
from .addresses import validate_address
from .explorer_client import ExplorerClient, ExplorerError, net_received_total
from .coin_selection import preview_selection
from .send_plan import make_send_plan
from .offline_signing import RBF_SEQUENCE
from .signing_bridge import sign_verified_plan_offline
from .keys import decode_wif
from .gateway_client import GatewayReader, GATEWAY
from .core_broadcast import SubmissionUncertain, SubmissionRejected
from .submission_journal import SubmissionJournal, ReservedInputs
import sqlite3
from .decimal_input import parse_decimal_input
from .core_reader import CoreReadError, verify_outpoint_batch
from .vault import VaultError, generate_wallet, encrypt_wif, decrypt_wif, load_vault, save_vault, address_from_wif

ASSETS = Path(__file__).resolve().parent / "assets"
BLUE = "#0879DF"
NAVY = "#09204D"
STYLE = """
QMainWindow, QWidget#root { background: #F3FAFF; }
QFrame#sidebar { background: #FFFFFF; border-right: 1px solid #D9EAF7; }
QFrame#hero { background: #DDF3FF; border-radius: 22px; }
QFrame#panel { background: white; border: 1px solid #D8EAF7; border-radius: 18px; }
QLabel { color: #09204D; font-family: 'Segoe UI'; }
QLabel#muted { color: #6283A3; }
QLabel#big { font-size: 33px; font-weight: 800; }
QLabel#heading { font-size: 23px; font-weight: 800; }
QPushButton { background: #E8F5FF; border: 0; border-radius: 12px; padding: 12px 16px;
              color: #09204D; font: 600 12px 'Segoe UI'; text-align: left; }
QPushButton:hover { background: #D3EDFF; }
QPushButton#selected { background: #0879DF; color: white; }
QPushButton#primary { background: #0879DF; color: white; text-align: center; }
QPushButton:disabled { color: #8B9CAC; background: #E9EEF3; }
QLineEdit { background: white; color: #09204D; border: 1px solid #B7D7EE;
            border-radius: 10px; padding: 12px; font: 12px 'Segoe UI'; }
"""


def label(text, size=13, bold=False, muted=False):
    w = QLabel(text)
    w.setWordWrap(True)
    w.setStyleSheet("font-size: %dpx; font-weight: %d; color: %s;" %
                    (size, 750 if bold else 400, "#6283A3" if muted else NAVY))
    return w


def panel():
    f = QFrame()
    f.setObjectName("panel")
    f.setLayout(QVBoxLayout())
    f.layout().setContentsMargins(22, 20, 22, 20)
    f.layout().setSpacing(10)
    return f


class AddressWorker(QObject):
    finished = pyqtSignal(object, object, object, bool)
    failed = pyqtSignal(str)

    def __init__(self, address, core_settings=None):
        super().__init__()
        self.address = address
        self.core_settings = core_settings

    def run(self):
        try:
            if self.core_settings:
                try:
                    SubmissionJournal().reconcile(self.address, GatewayReader())
                except Exception:
                    pass  # Keep reservations when Core is unavailable.
            client = ExplorerClient()
            summary = client.get_address(self.address)
            history = client.get_address_transactions(self.address)
            utxos = client.get_all_address_utxos(self.address)
            has_more = False
            self.finished.emit(summary, history, utxos, has_more)
        except (ExplorerError, ValueError, OSError) as exc:
            self.failed.emit(str(exc))
        except Exception:
            self.failed.emit("Unexpected explorer response")


class CoreCheckWorker(QObject):
    finished = pyqtSignal(str)
    verified = pyqtSignal(object)

    def __init__(self, utxos, address):
        super().__init__()
        self.utxos, self.address = tuple(utxos), address

    def run(self):
        try:
            reader = GatewayReader()
            info = reader.blockchain_info()
            if info.get("chain") != "main" or info.get("initialblockdownload") is not False:
                raise CoreReadError("Core is not ready on FloofyChain mainnet")
            results = verify_outpoint_batch(reader, self.utxos, self.address)
            snapshot = tuple((u.txid, u.vout, u.amount) for u in self.utxos)
            self.verified.emit(snapshot)
            self.finished.emit(
                f"Wallet Gateway verified all {len(results)} reported UTXO(s). "
                "Read-only check.")
        except (CoreReadError, ValueError, OSError) as exc:
            self.finished.emit("Core check failed: " + str(exc))
        except Exception:
            self.finished.emit("Core check failed unexpectedly")


class CoreDiagnosticWorker(QObject):
    finished = pyqtSignal(str)

    def __init__(self):
        super().__init__()

    def run(self):
        try:
            info = GatewayReader().blockchain_info()
            chain = info.get("chain")
            blocks = info.get("blocks")
            headers = info.get("headers")
            ibd = info.get("initialblockdownload")
            if chain != "main":
                message = "WARNING: Core is not on mainnet. Check your RPC endpoint."
            elif type(blocks) is not int or type(headers) is not int or type(ibd) is not bool:
                message = "Core replied, but blockchain status is incomplete."
            else:
                state = "Syncing / initial download" if ibd else "Initial download finished"
                message = (
                    f"Wallet Gateway connected (mainnet; genesis verified). Blocks: {blocks}; "
                    f"headers: {headers}. {state}. "
                    "This does not verify any wallet UTXOs or guarantee full synchronization.")
            self.finished.emit(message)
        except (CoreReadError, ValueError, OSError) as exc:
            self.finished.emit("Core diagnostic failed: " + str(exc))
        except Exception:
            self.finished.emit("Core diagnostic failed unexpectedly")


class WalletWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FloofyWallet — 1.0.1")
        self.resize(1190, 760)
        self.setMinimumSize(900, 600)
        self.thread = None
        self.worker = None
        self.core_thread = None
        self.core_worker = None
        self.diagnostic_thread = None
        self.diagnostic_worker = None
        self.core_verified_snapshot = None
        self.last_signed_result = None
        self.core_check_address = None
        self.utxo_revision = 0
        self.core_check_revision = None
        self.wallet_address = None
        self.active_vault_path = None
        self.reported_utxos = None
        self.utxo_page_complete = False
        self.history_mode = 'wallet'
        self.requested_address = None
        self.requested_mode = None
        self.wallet_refresh_queued = False
        self.wallet_generation = 0
        self.requested_generation = None
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(225)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 25, 18, 20)
        side.setSpacing(10)
        side.addWidget(label("✦  FloofyWallet", 21, True))
        side.addSpacing(25)
        self.nav = {}
        for name in ("Dashboard", "Receive", "Send", "History", "Settings"):
            b = QPushButton(name)
            b.clicked.connect(lambda checked=False, n=name: self.show_page(n))
            side.addWidget(b)
            self.nav[name] = b
        side.addStretch()
        mascot = self.image_label("Incubator_Icon.png", 150, 150, fallback="Floofy_Icone.png")
        side.addWidget(mascot, alignment=Qt.AlignHCenter)
        credit = QLabel('Made by: <a href="https://github.com/CryptoSirDev" style="color: #0879DF; text-decoration: underline;">CryptoSirDev</a>')
        credit.setAlignment(Qt.AlignCenter)
        credit.setOpenExternalLinks(True)
        credit.setStyleSheet("font: 11px 'Segoe UI'; color: #6283A3;")
        side.addWidget(credit, alignment=Qt.AlignHCenter)
        outer.addWidget(sidebar)

        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.welcome = self.make_welcome()
        self.pages.addWidget(self.welcome)
        self.dashboard = self.make_dashboard()
        self.pages.addWidget(self.dashboard)
        self.receive = self.make_receive()
        self.pages.addWidget(self.receive)
        self.send = self.make_send()
        self.pages.addWidget(self.send)
        self.history_page = self.make_history()
        self.pages.addWidget(self.history_page)
        self.settings = self.make_settings()
        self.pages.addWidget(self.settings)
        self.show_page("Welcome")
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_active_wallet)
        self.refresh_timer.start(30000)

    def refresh_active_wallet(self):
        if self.wallet_address and self.pages.currentWidget() != self.send and not (self.pages.currentWidget() == self.history_page and self.history_mode == "public"):
            self.load_address(self.wallet_address, "wallet")

    def image_label(self, filename, width, height, fallback=None):
        """Crop transparent margins before fitting an asset into its display area."""
        w = QLabel()
        w.setAlignment(Qt.AlignCenter)
        w.setFixedSize(width, height)
        path = ASSETS / filename
        if not path.is_file() and fallback:
            path = ASSETS / fallback
        pix = QPixmap(str(path))
        if pix.isNull():
            w.setText("Image unavailable")
            w.setStyleSheet("font-size: 11px;")
            return w
        if pix.hasAlphaChannel():
            bounds = QRegion(pix.mask()).boundingRect()
            if bounds.isValid() and not bounds.isEmpty():
                pix = pix.copy(bounds)
        elif filename == "Incubator_Icon.png":
            # Some exported PNGs have opaque black padding instead of transparency.
            # Detect it only when all four corners are nearly black.
            sample = pix.toImage().scaled(400, 400, Qt.KeepAspectRatio, Qt.FastTransformation)
            corners = (
                sample.pixelColor(0, 0),
                sample.pixelColor(sample.width() - 1, 0),
                sample.pixelColor(0, sample.height() - 1),
                sample.pixelColor(sample.width() - 1, sample.height() - 1),
            )
            if all(max(c.red(), c.green(), c.blue()) < 25 for c in corners):
                left, top = sample.width(), sample.height()
                right, bottom = -1, -1
                for y in range(sample.height()):
                    for x in range(sample.width()):
                        c = sample.pixelColor(x, y)
                        if max(c.red(), c.green(), c.blue()) > 35:
                            left, top = min(left, x), min(top, y)
                            right, bottom = max(right, x), max(bottom, y)
                if right >= left and bottom >= top:
                    scale_x = pix.width() / sample.width()
                    scale_y = pix.height() / sample.height()
                    pad_x = max(2, int((right - left + 1) * scale_x * 0.06))
                    pad_y = max(2, int((bottom - top + 1) * scale_y * 0.06))
                    x0 = max(0, int(left * scale_x) - pad_x)
                    y0 = max(0, int(top * scale_y) - pad_y)
                    x1 = min(pix.width(), int((right + 1) * scale_x) + pad_x)
                    y1 = min(pix.height(), int((bottom + 1) * scale_y) + pad_y)
                    pix = pix.copy(x0, y0, x1 - x0, y1 - y0)
        w.setPixmap(pix.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return w

    def make_dashboard(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(28, 26, 28, 26)
        col.setSpacing(20)
        hero = QFrame()
        hero.setObjectName("hero")
        hero.setMinimumHeight(170)
        h = QHBoxLayout(hero)
        h.setContentsMargins(25, 15, 25, 15)
        words = QVBoxLayout()
        words.addWidget(label("FloofyWallet", 35, True))
        words.addWidget(label("Your FLOOF, your keys, your future.", 15))
        words.addStretch()
        h.addLayout(words, 1)
        h.addWidget(self.image_label("Floofy_Icon.png", 205, 150, fallback="logo.png"))
        col.addWidget(hero)

        wallet_card = panel()
        wallet_card.layout().addWidget(label("Your wallet address", 15, True))
        address_row = QHBoxLayout()
        self.dashboard_address = QLineEdit()
        self.dashboard_address.setReadOnly(True)
        address_row.addWidget(self.dashboard_address, 1)
        copy_address = QPushButton("Copy address")
        copy_address.clicked.connect(self.copy_receive_address)
        address_row.addWidget(copy_address)
        wallet_card.layout().addLayout(address_row)
        self.status = label("Explorer data may be delayed.", 11, muted=True)
        wallet_card.layout().addWidget(self.status)
        col.addWidget(wallet_card)

        stats = QHBoxLayout()
        balance = panel()
        balance.layout().addWidget(label("Total balance", 14, True))
        self.balance_label = label("— FLOOF", 29, True)
        balance.layout().addWidget(self.balance_label)
        self.pending_outgoing_label = label("", 13)
        self.pending_outgoing_label.setStyleSheet("font-size: 13px; color: #B83D3D;")
        self.projected_balance_label = label("", 15, True)
        self.projected_balance_label.setToolTip("Estimated balance after pending outgoing transactions; not spendable balance.")
        for widget in (self.pending_outgoing_label, self.projected_balance_label):
            balance.layout().addWidget(widget)
            widget.hide()
        stats.addWidget(balance, 2)
        received = panel()
        received.layout().addWidget(label("Received", 14, True))
        self.received_label = label("—", 19, True)
        received.layout().addWidget(self.received_label)
        stats.addWidget(received, 1)
        txs = panel()
        txs.layout().addWidget(label("Transactions", 14, True))
        self.txcount_label = label("—", 19, True)
        txs.layout().addWidget(self.txcount_label)
        stats.addWidget(txs, 1)
        col.addLayout(stats)

        activity = panel()
        activity.layout().addWidget(label("Recent transactions", 19, True))
        self.activity = label("No address loaded yet.", 12, muted=True)
        self.activity.setTextFormat(Qt.RichText)
        activity.layout().addWidget(self.activity)
        self.utxo_count = label("UTXOs: —", 12, muted=True)
        activity.layout().addWidget(self.utxo_count)
        col.addWidget(activity)
        col.addStretch()
        scroll.setWidget(content)
        return scroll

    def make_welcome(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(16)
        layout.addWidget(self.image_label("Floofy_Icon.png", 210, 180, fallback="logo.png"), alignment=Qt.AlignHCenter)
        welcome_title = label("Welcome to FloofyWallet", 30, True)
        welcome_title.setWordWrap(False)
        welcome_title.setAlignment(Qt.AlignCenter)
        layout.addWidget(welcome_title)
        slogan = label("Your FLOOF, your keys, your future.", 16)
        slogan.setAlignment(Qt.AlignCenter)
        layout.addWidget(slogan)
        layout.addWidget(label("Experimental mainnet release. Not independently audited. Use disposable wallets and small test amounts only.", 14, muted=True))
        for title, action in (("Create new wallet", self.create_wallet),
                              ("Import existing wallet (WIF)", self.import_wallet),
                              ("Unlock wallet", self.open_wallet)):
            button = QPushButton(title)
            button.setObjectName("primary")
            button.clicked.connect(action)
            layout.addWidget(button)
        layout.addStretch()
        return w

    def recovery_dialog(self, wif, address):
        dialog = QDialog(self)
        dialog.setWindowTitle("Recovery key — shown once")
        dialog.resize(660, 300)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label("Save this WIF offline. Anyone with it controls the wallet.", 13, True))
        field = QLineEdit(wif)
        field.setReadOnly(True)
        field.setEchoMode(QLineEdit.Password)
        layout.addWidget(field)
        show = QCheckBox("Show recovery WIF")
        show.toggled.connect(lambda visible: field.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password))
        layout.addWidget(show)
        copy = QPushButton("Copy WIF (clipboard is not secure)")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(wif))
        layout.addWidget(copy)
        layout.addWidget(label("Public address: " + address, 12))
        confirmed = QCheckBox("I have saved my recovery WIF.")
        layout.addWidget(confirmed)
        proceed = QPushButton("Continue to wallet")
        proceed.setObjectName("primary")
        proceed.setEnabled(False)
        confirmed.toggled.connect(proceed.setEnabled)
        proceed.clicked.connect(dialog.accept)
        layout.addWidget(proceed)
        return dialog.exec_() == QDialog.Accepted

    def make_receive(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(36, 30, 36, 30)
        layout.setSpacing(15)
        layout.addWidget(label("Receive FLOOF", 26, True))
        layout.addWidget(label("Share only this public address to receive FLOOF. Never share your WIF.", 13, muted=True))

        card = panel()
        card.layout().addWidget(label("Your unlocked wallet address", 16, True))
        self.receive_address = QLineEdit()
        self.receive_address.setReadOnly(True)
        self.receive_address.setPlaceholderText("Unlock a wallet to see its address")
        card.layout().addWidget(self.receive_address)

        self.receive_qr = QLabel()
        self.receive_qr.setAlignment(Qt.AlignCenter)
        self.receive_qr.setMinimumHeight(280)
        card.layout().addWidget(self.receive_qr)

        self.receive_copy = QPushButton("Copy public address")
        self.receive_copy.setObjectName("primary")
        self.receive_copy.clicked.connect(self.copy_receive_address)
        card.layout().addWidget(self.receive_copy)
        self.receive_feedback = label("", 12, muted=True)
        card.layout().addWidget(self.receive_feedback)
        layout.addWidget(card)
        layout.addWidget(label(
            "QR contains the public address only (no WIF). "
            "Explorer balances may lag behind the blockchain. Use small test amounts only.",
            12, muted=True))
        layout.addStretch()
        self.update_receive()
        return w

    def update_receive(self):
        address = self.wallet_address
        self.receive_address.setText(address or "")
        self.receive_copy.setEnabled(bool(address))
        self.receive_feedback.setText("")
        if not address:
            self.receive_qr.clear()
            self.receive_qr.setText("Unlock a wallet to display its QR code.")
            return
        # Plain address, rather than an unsupported payment URI scheme.
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                           box_size=8, border=4)
        qr.add_data(address)
        qr.make(fit=True)
        buffer = BytesIO()
        qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
        pixmap = QPixmap()
        if pixmap.loadFromData(buffer.getvalue(), "PNG"):
            self.receive_qr.setPixmap(pixmap.scaled(
                280, 280, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.receive_qr.setText("QR unavailable. Copy the address above.")

    def copy_receive_address(self):
        if not self.wallet_address:
            return
        QApplication.clipboard().setText(self.wallet_address)
        self.receive_feedback.setText("Public address copied to clipboard.")

    def make_send(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(15)
        layout.addWidget(label("Send FLOOF", 26, True))
        layout.addWidget(label(
            "Enter a recipient and amount. A Wallet Gateway connection is required to send FLOOF.", 13, muted=True))
        card = panel()
        card.layout().addWidget(label("Destination address", 15, True))
        self.send_destination = QLineEdit()
        self.send_destination.setPlaceholderText("FloofyChain mainnet address (F...)")
        card.layout().addWidget(self.send_destination)
        self.destination_error = label("", 12)
        self.destination_error.setStyleSheet("color: #b42318;")
        card.layout().addWidget(self.destination_error)
        card.layout().addWidget(label("Amount (FLOOF)", 15, True))
        self.send_amount = QLineEdit()
        self.send_amount.setPlaceholderText("e.g. 10.00000000")
        card.layout().addWidget(self.send_amount)
        self.amount_error = label("", 12)
        self.amount_error.setStyleSheet("color: #b42318;")
        card.layout().addWidget(self.amount_error)
        self.send_destination.textChanged.connect(self.on_send_fields_changed)
        self.send_amount.textChanged.connect(self.on_send_fields_changed)
        card.layout().addWidget(label("Estimated network fee (FLOOF)", 15, True))
        self.send_fee = QLineEdit()
        self.send_fee.setReadOnly(True)
        self.send_fee.setText("Unavailable — UTXOs and fee rate not verified")
        card.layout().addWidget(self.send_fee)
        self.send_utxo_status = label("UTXO status: no data loaded. Explorer data is not proof of spendability.", 12, muted=True)
        card.layout().addWidget(self.send_utxo_status)
        self.send_utxo_status.hide()
        layout.addWidget(card)
        demo_card = panel()
        demo_card.layout().addWidget(label("Offline demonstration — fictional FLOOF", 15, True))
        self.demo_mode = QCheckBox("Use fictional UTXOs for this preview only")
        self.demo_mode.setChecked(False)
        self.demo_mode.toggled.connect(self.on_send_fields_changed)
        demo_card.layout().addWidget(self.demo_mode)
        demo_card.layout().addWidget(label(
            "Demo inputs: 6 + 6 + 20 FLOOF. No wallet balances are changed. "
            "Sending remains disabled.", 12, muted=True))
        layout.addWidget(demo_card)
        demo_card.hide()
        self.send_feedback = label(
            "Network fee will be calculated automatically once verified UTXOs "
            "and fee estimation are implemented. No manual fee entry.", 12, muted=True)
        layout.addWidget(self.send_feedback)
        preview = QPushButton("Preview transaction")
        preview.setObjectName("primary")
        preview.clicked.connect(self.preview_send)
        layout.addWidget(preview)
        self.send_preview = panel()
        self.send_preview.layout().addWidget(label("No transaction preview yet.", 13, muted=True))
        layout.addWidget(self.send_preview)
        self.coin_preview = label(
            "Automatic coin-selection preview: waiting for explorer UTXOs. "
            "Not a spendability check.", 12, muted=True)
        layout.addWidget(self.coin_preview)
        self.coin_preview.hide()
        fees = panel()
        fees.layout().addWidget(label("Transaction Fee — Preview", 16, True))
        fees.layout().addWidget(label(
            "Core 4.0.4 reference rate, not a live network recommendation. "
            "The wallet handles UTXO selection internally.", 12, muted=True))
        self.fee_choice = QButtonGroup(self)
        self.fee_recommended = QRadioButton("Recommended (Core reference): 0.01000000 FLOOF/kB")
        self.fee_custom = QRadioButton("Custom fee rate (FLOOF/kB)")
        self.fee_choice.addButton(self.fee_recommended)
        self.fee_choice.addButton(self.fee_custom)
        self.fee_recommended.setChecked(True)
        fees.layout().addWidget(self.fee_recommended)
        fees.layout().addWidget(self.fee_custom)
        self.custom_fee_rate = QLineEdit()
        self.custom_fee_rate.setPlaceholderText("e.g. 0.02000000")
        self.custom_fee_rate.setText("0.02000000")
        self.custom_fee_rate.setEnabled(False)
        fees.layout().addWidget(self.custom_fee_rate)
        self.fee_recommended.toggled.connect(self.update_fee_preview)
        self.fee_recommended.toggled.connect(self.on_send_fields_changed)
        self.custom_fee_rate.textChanged.connect(self.update_fee_preview)
        self.custom_fee_rate.textChanged.connect(self.on_send_fields_changed)
        self.fee_result = label("", 13, True)
        fees.layout().addWidget(self.fee_result)
        fees.layout().addWidget(label(
            "Illustration only. A higher fee may improve priority but cannot guarantee confirmation. "
            "The actual Send fee remains unavailable until UTXOs and serialization are verified.", 12, muted=True))
        layout.addWidget(fees)
        fees.hide()
        self.update_fee_preview()
        layout.addStretch()
        scroll.setWidget(w)
        return scroll

    def diagnose_local_core(self):
        if self.diagnostic_thread is not None:
            return
        try:
            GatewayReader()
        except ValueError as exc:
            self.core_diagnostic_status.setText(str(exc))
            return
        self.core_diagnostic_button.setEnabled(False)
        self.core_diagnostic_status.setText("Connecting to Wallet Gateway (read-only)...")
        self.diagnostic_thread = QThread(self)
        self.diagnostic_worker = CoreDiagnosticWorker()
        self.diagnostic_worker.moveToThread(self.diagnostic_thread)
        self.diagnostic_thread.started.connect(self.diagnostic_worker.run)
        self.diagnostic_worker.finished.connect(self.core_diagnostic_status.setText)
        self.diagnostic_worker.finished.connect(self.diagnostic_thread.quit)
        self.diagnostic_worker.finished.connect(self.diagnostic_worker.deleteLater)
        self.diagnostic_thread.finished.connect(self.diagnostic_thread.deleteLater)
        self.diagnostic_thread.finished.connect(self.diagnostic_finished)
        self.diagnostic_thread.start()

    def diagnostic_finished(self):
        self.diagnostic_thread = None
        self.diagnostic_worker = None
        self.core_diagnostic_button.setEnabled(True)

    def verify_local_core(self):
        if self.core_thread is not None:
            return
        if self.demo_mode.isChecked():
            self.core_check_status.setText("Turn off fictional demo mode before checking real UTXOs.")
            return
        if self.wallet_address is None or self.reported_utxos is None or not self.utxo_page_complete:
            self.core_check_status.setText("Load a complete explorer UTXO list first.")
            return
        if not self.reported_utxos:
            self.core_check_status.setText("Explorer reports no UTXOs for this wallet.")
            return
        try:
            # Reject nonlocal URLs before starting a worker.
            GatewayReader()
        except ValueError as exc:
            self.core_check_status.setText(str(exc))
            return
        self.core_verified_snapshot = None
        self.core_check_address = self.wallet_address
        self.core_check_revision = self.utxo_revision
        self.core_check_button.setEnabled(False)
        self.core_check_status.setText("Checking every explorer UTXO with Wallet Gateway...")
        self.core_thread = QThread(self)
        self.core_worker = CoreCheckWorker(tuple(self.reported_utxos), self.wallet_address)
        self.core_worker.moveToThread(self.core_thread)
        self.core_thread.started.connect(self.core_worker.run)
        self.core_worker.verified.connect(self.record_core_verification)
        self.core_worker.finished.connect(self.record_core_check_status)
        self.core_worker.finished.connect(self.core_thread.quit)
        self.core_worker.finished.connect(self.core_worker.deleteLater)
        self.core_thread.finished.connect(self.core_thread.deleteLater)
        self.core_thread.finished.connect(self.core_check_finished)
        self.core_thread.start()

    def core_check_is_current(self):
        return (self.wallet_address == self.core_check_address
                and self.core_check_revision == self.utxo_revision
                and self.utxo_page_complete
                and self.reported_utxos is not None)

    def record_core_check_status(self, message):
        if self.core_check_is_current():
            self.core_check_status.setText(message)
        else:
            self.core_check_status.setText("Core result discarded: wallet or UTXOs changed.")

    def record_core_verification(self, snapshot):
        if (self.core_check_is_current()
                and tuple((u.txid, u.vout, u.amount) for u in self.reported_utxos) == snapshot):
            self.core_verified_snapshot = snapshot
            self.send_utxo_status.setText(
                f"WALLET GATEWAY: all {len(snapshot)} reported UTXO(s) verified against the "
                "wallet P2PKH script, amount and confirmations.")

    def core_check_finished(self):
        self.core_thread = None
        self.core_worker = None
        self.core_check_button.setEnabled(True)

    def update_fee_preview(self, *_):
        custom = self.fee_custom.isChecked()
        self.custom_fee_rate.setVisible(custom)
        self.custom_fee_rate.setEnabled(custom)
        try:
            rate = parse_decimal_input(self.custom_fee_rate.text()) if custom else Decimal("0.01000000")
            if not rate.is_finite() or rate < Decimal("0.01000000") or rate > Decimal("100"):
                raise ValueError("Fee rate must be between 0.01000000 and 100 FLOOF/kB")
            self.fee_result.setText(
                f"Selected reference rate: {rate:.8f} FLOOF/kB\n"
                "Transaction fee: unavailable until verified UTXOs and transaction size are known.")
        except (InvalidOperation, ValueError):
            self.fee_result.setText("Enter a valid custom rate of at least 0.01000000 FLOOF/kB.")

    def clear_send_preview(self):
        self.last_signed_result = None
        box = self.send_preview.layout()
        while box.count():
            item = box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        box.addWidget(label("No transaction preview yet.", 13, muted=True))

    def on_send_fields_changed(self, *_):
        self.clear_send_preview()
        self.send_fee.setText("Unavailable — preview required")
        self.update_fee_preview()
        self.send_feedback.setText("Enter a destination and amount, then preview the transaction.")
        self.coin_preview.setText("Automatic coin-selection preview: waiting for a new preview.")
        address = self.send_destination.text().strip()
        amount_text = self.send_amount.text().strip()
        self.destination_error.setText(
            "Invalid FloofyChain destination address." if address and not validate_address(address) else "")
        self.amount_error.setText("")
        if amount_text:
            try:
                value = parse_decimal_input(amount_text)
                unit = Decimal("0.00000001")
                if not value.is_finite() or value <= 0 or value != value.quantize(unit):
                    self.amount_error.setText("Enter a positive amount with at most 8 decimal places.")
            except (InvalidOperation, ValueError):
                self.amount_error.setText("Enter a valid decimal amount.")

    def preview_send(self):
        self.clear_send_preview()
        try:
            address = self.send_destination.text().strip()
            amount_text = self.send_amount.text().strip()
            amount = parse_decimal_input(amount_text)
            if not self.wallet_address or not self.active_vault_path or not self.utxo_page_complete or not self.reported_utxos:
                raise ValueError("Open a wallet and refresh its balance first.")
            if not validate_address(address) or amount <= 0:
                raise ValueError("Enter a valid address and positive amount.")
            rate = Decimal("0.01000000")
            selection = preview_selection(SubmissionJournal().available(self.reported_utxos), amount, rate)
            owner, path, revision = self.wallet_address, self.active_vault_path, self.utxo_revision
            snapshot = tuple((u.txid,u.vout,u.amount) for u in self.reported_utxos)
            plan = make_send_plan(selection.selected, address, amount, owner, selection.change, selection.estimated_fee, sequence=RBF_SEQUENCE)
        except (ValueError, InvalidOperation, OSError, sqlite3.Error) as exc:
            self.send_feedback.setText(str(exc))
            return
        self.send_fee.setText(f"{selection.estimated_fee:.8f} FLOOF")
        self.send_feedback.setText("Review the amount and fee before sending.")
        box = self.send_preview.layout()
        while box.count():
            item = box.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        box.addWidget(label("Review transaction", 16, True))
        box.addWidget(label("To: " + address, 12))
        box.addWidget(label(f"Amount: {amount:.8f} FLOOF", 14))
        box.addWidget(label(f"Total: {amount + selection.estimated_fee:.8f} FLOOF", 15, True))
        button = QPushButton("Confirm send")
        button.setObjectName("primary")
        def current():
            return (self.wallet_address == owner and self.active_vault_path == path and self.utxo_revision == revision
                    and self.send_destination.text().strip() == address and self.send_amount.text().strip() == amount_text and self.utxo_page_complete
                    and self.reported_utxos is not None and tuple((u.txid,u.vout,u.amount) for u in self.reported_utxos) == snapshot)
        def send():
            if not current():
                self.clear_send_preview(); return
            password = self.password_dialog("Confirm send — wallet password")
            if password is None or not current(): return
            button.setEnabled(False)
            try:
                reader = GatewayReader()
                verify_outpoint_batch(reader, plan.inputs, owner)
                wif = decrypt_wif(load_vault(path), password)
                private, compressed = decode_wif(wif)
                raw = sign_verified_plan_offline(plan, private, owner, verified_snapshot=snapshot, current_snapshot=snapshot, compressed=compressed)
                del private, wif
                txid = reader.submit(raw, plan, owner, rate, journal=SubmissionJournal(), recovery_password=password)
                del password
            except SubmissionRejected as exc:
                self.clear_send_preview()
                self.load_address(owner)
                reason = {-22: "Transaction decoding failed.", -25: "Transaction inputs or validation failed.", -26: "Transaction rejected by Core policy or consensus."}[exc.code]
                QMessageBox.warning(self, "Core rejected submission", reason + "\nFunds remain reserved until verified.\nTXID: " + str(exc))
                return
            except SubmissionUncertain as exc:
                self.clear_send_preview()
                self.load_address(owner)
                QMessageBox.warning(self, "Submission uncertain", "Check this transaction before trying again:\n" + str(exc))
                return
            except ReservedInputs as exc:
                self.clear_send_preview()
                QMessageBox.warning(self, "Funds reserved", str(exc))
                return
            except Exception:
                button.setEnabled(True)
                QMessageBox.warning(self, "Send failed", "Transaction not submitted. Check wallet password, balance and Wallet Gateway connection.")
                return
            self.clear_send_preview()
            self.reported_utxos = None
            self.utxo_revision += 1
            self.send_amount.clear()
            message = QMessageBox(self)
            message.setWindowTitle("Transaction submitted")
            message.setIcon(QMessageBox.Information)
            message.setTextFormat(Qt.RichText)
            message.setTextInteractionFlags(Qt.TextBrowserInteraction)
            message.setText("Awaiting confirmation. TXID:<br>" + tx_link_html(txid))
            for link_label in message.findChildren(QLabel):
                link_label.setOpenExternalLinks(True)
            copy_button = message.addButton("Copy TXID", QMessageBox.ActionRole)
            copy_button.clicked.connect(lambda: QApplication.clipboard().setText(txid))
            message.addButton(QMessageBox.Ok)
            message.setDefaultButton(QMessageBox.Ok)
            message.exec_()
            self.load_address(owner)
        button.clicked.connect(send)
        box.addWidget(button)

    def make_history(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(36, 36, 36, 36)
        outer.setSpacing(14)
        outer.addWidget(label("Transaction history", 26, True))
        outer.addWidget(label("Confirmed transactions for your unlocked wallet address. Explorer data may be delayed.", 13, muted=True))
        modes = QHBoxLayout()
        self.wallet_history_button = QPushButton("My wallet")
        self.public_history_button = QPushButton("Explore address")
        self.wallet_history_button.clicked.connect(lambda: self.switch_history_mode("wallet"))
        self.public_history_button.clicked.connect(lambda: self.switch_history_mode("public"))
        modes.addWidget(self.wallet_history_button)
        modes.addWidget(self.public_history_button)
        outer.addLayout(modes)
        self.history_address = label("No wallet unlocked", 13, True)
        outer.addWidget(self.history_address)
        self.public_address_input = QLineEdit()
        self.public_address_input.setPlaceholderText("Paste a public FloofyChain address")
        self.public_address_input.returnPressed.connect(self.refresh_wallet_history)
        outer.addWidget(self.public_address_input)
        self.public_address_input.hide()
        refresh = QPushButton("Refresh history")
        refresh.setObjectName("primary")
        refresh.clicked.connect(self.refresh_wallet_history)
        outer.addWidget(refresh)
        self.history_note = label("No history loaded yet.", 12, muted=True)
        outer.addWidget(self.history_note)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.history_rows = QWidget()
        self.history_layout = QVBoxLayout(self.history_rows)
        self.history_layout.setContentsMargins(0, 0, 0, 0)
        self.history_layout.setSpacing(9)
        self.history_layout.addStretch()
        scroll.setWidget(self.history_rows)
        outer.addWidget(scroll, 1)
        return w

    def clear_history(self):
        while self.history_layout.count():
            item = self.history_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.history_layout.addStretch()

    def switch_history_mode(self, mode):
        self.history_mode = mode
        self.public_address_input.setVisible(mode == "public")
        self.history_address.setVisible(mode == "wallet")
        for button, active in ((self.wallet_history_button, mode == "wallet"),
                               (self.public_history_button, mode == "public")):
            button.setObjectName("selected" if active else "")
            button.style().unpolish(button)
            button.style().polish(button)
        self.clear_history()
        self.history_note.setText("Enter an address and refresh." if mode == "public"
                                  else "Click Refresh history to load your transactions.")

    def refresh_wallet_history(self):
        address = self.wallet_address if self.history_mode == "wallet" else self.public_address_input.text().strip()
        if not address or not validate_address(address):
            self.history_note.setText("Enter a valid FloofyChain address.")
            return
        self.history_note.setText("Loading confirmed transactions…")
        self.load_address(address, self.history_mode)

    def populate_history(self, transactions, txcount):
        self.clear_history()
        if self.history_mode == "wallet" and self.wallet_address:
            try:
                transactions = SubmissionJournal().merge(self.wallet_address, transactions)
            except (OSError, sqlite3.Error):
                self.history_note.setText("Local transaction journal unavailable; sending is blocked.")
                return
        self.history_note.setText(
            f"Showing {len(transactions)} transaction(s), including local submissions; explorer page "
            f"of {txcount} reported. Not a complete history if more exist."
        )
        if not transactions:
            self.history_note.setText("No confirmed transactions on the first explorer page.")
            return
        for tx in sorted(transactions, key=lambda t: (t.timestamp, t.txid), reverse=True):
            card = panel()
            when = datetime.fromtimestamp(tx.timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            direction = "Received" if tx.amount > 0 else ("Sent" if tx.amount < 0 else "Neutral / internal")
            amount_label = label(f"{direction}&nbsp;&nbsp;&nbsp;&nbsp;{amount_html(tx.amount)}", 15, True)
            amount_label.setTextFormat(Qt.RichText)
            card.layout().addWidget(amount_label)
            card.layout().addWidget(label(f"{when}    •    " + getattr(tx, "state", f"Confirmed · Block {tx.block_height}" if tx.block_height else "Pending"), 12, muted=True))
            tx_label = label("TXID: " + tx_link_html(tx.txid), 11)
            tx_label.setTextFormat(Qt.RichText)
            tx_label.setTextInteractionFlags(Qt.TextBrowserInteraction)
            tx_label.setOpenExternalLinks(True)
            card.layout().addWidget(tx_label)
            copy_button = QPushButton("Copy TXID")
            copy_button.clicked.connect(lambda checked=False, txid=tx.txid: QApplication.clipboard().setText(txid))
            card.layout().addWidget(copy_button)
            if self.history_mode == "wallet" and self.wallet_address:
                from .recovery_ui import actions
                try:
                    available = actions(SubmissionJournal(), self.wallet_address, tx.txid)
                    if available:
                        recover = QPushButton("Recovery options")
                        recover.clicked.connect(lambda checked=False, t=tx.txid: self.recovery_options(t))
                        card.layout().addWidget(recover)
                except (ValueError, OSError, sqlite3.Error):
                    pass
            self.history_layout.insertWidget(self.history_layout.count() - 1, card)

    def recovery_options(self, txid):
        owner, path = self.wallet_address, self.active_vault_path
        if not owner or not path or self.history_mode != "wallet":
            return
        from .recovery_ui import actions
        journal, reader = SubmissionJournal(), GatewayReader()
        labels = {"recheck": "Recheck transaction", "retry": "Retry broadcast", "increase": "Increase fee"}
        try:
            choices = [labels[k] for k in actions(journal, owner, txid)]
            if not choices:
                return
            action, ok = QInputDialog.getItem(self, "Transaction recovery", "Action:", choices, 0, False)
            if not ok or (owner, path) != (self.wallet_address, self.active_vault_path):
                return
            if action not in [labels[k] for k in actions(journal, owner, txid)]:
                raise ValueError("Recovery state changed")
            if action == "Recheck transaction":
                if not reader.reconciliation_ready():
                    raise ValueError("Gateway not ready")
                journal.reconcile(owner, reader)
                QMessageBox.information(self, "Recovery", "Recheck completed. Unknown transactions remain reserved.")
            else:
                fee = None
                if action == "Increase fee":
                    value, ok = QInputDialog.getText(self, "Increase fee", "New total fee in FLOOF (maximum 0.1):")
                    if not ok: return
                    fee = parse_decimal_input(value)
                elif QMessageBox.question(self, "Retry broadcast", "Retransmit the same signed transaction if unknown?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
                password = self.password_dialog("Authorize recovery — wallet password")
                if password is None or self.wallet_address != owner or self.active_vault_path != path: return
                wif = decrypt_wif(load_vault(path), password)
                if address_from_wif(wif) != owner: raise ValueError("Wallet mismatch")
                if fee is None:
                    del wif
                    state = retry_latest(reader,journal,txid,owner,password)
                    QMessageBox.information(self,"Recovery", "Gateway result: " + state)
                else:
                    original, replacement = preview_replacement(reader,journal,txid,owner,password,fee)
                    message = f"Recipient: {original.outputs[0][0]}\nAmount: {original.outputs[0][1]:.8f} FLOOF\nOld fee: {Decimal(original.fee_atoms)/100000000:.8f} FLOOF\nNew fee: {fee:.8f} FLOOF\nOnly change is reduced. Submit replacement?"
                    if QMessageBox.question(self,"Confirm fee increase",message,QMessageBox.Yes | QMessageBox.No,QMessageBox.No) != QMessageBox.Yes: return
                    if self.wallet_address != owner or self.active_vault_path != path: return
                    private, compressed = decode_wif(wif)
                    snapshot = tuple((u.txid,u.vout,u.amount) for u in replacement.inputs)
                    raw = sign_verified_plan_offline(replacement,private,owner,verified_snapshot=snapshot,current_snapshot=snapshot,compressed=compressed)
                    del private,wif
                    new_id = reader.submit_replacement(txid,owner,original,replacement,raw,password,journal,incremental_rate=Decimal('.0001'),max_fee=Decimal('.1'),rate=Decimal('.01'))
                    QMessageBox.information(self,"Replacement submitted",new_id)
        except (SubmissionRejected, SubmissionUncertain) as exc:
            QMessageBox.warning(self,"Recovery submission", "Submission rejected or uncertain. Funds remain reserved. TXID: " + str(exc))
        except Exception:
            QMessageBox.warning(self,"Recovery unavailable", "Check password, transaction eligibility, fee and Gateway connection. Reservations are preserved.")
        finally:
            self.clear_send_preview()
            self.reported_utxos = None
            self.utxo_revision += 1
            if self.wallet_address == owner:
                self.load_address(owner)

    def make_settings(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(36, 36, 36, 36)
        layout.setSpacing(14)
        layout.addWidget(label("Encrypted wallet", 26, True))
        layout.addWidget(label("Experimental mainnet release. Not independently audited. Use disposable wallets and small test amounts only.", 13, muted=True))
        self.wallet_status = label("No wallet opened", 14, True)
        layout.addWidget(self.wallet_status)
        for title, callback in (
            ("Create another wallet", self.create_wallet),
            ("Import another wallet (WIF)", self.import_wallet),
            ("Lock wallet", self.lock_wallet),
        ):
            button = QPushButton(title)
            button.clicked.connect(callback)
            layout.addWidget(button)
        layout.addWidget(label("Advanced — Network diagnostics", 18, True))
        self.show_core_tools = QCheckBox("Show Wallet Gateway verification tools (advanced)")
        self.show_core_tools.setChecked(False)
        layout.addWidget(self.show_core_tools)
        core_card = panel()
        core_card.layout().addWidget(label("Verify explorer UTXO with Wallet Gateway — READ ONLY", 15, True))
        core_card.layout().addWidget(label(
            "Checks every explorer-reported UTXO. Does not prove key ownership. "
            "No RPC credentials required.", 12, muted=True))
        core_card.layout().addWidget(label(GATEWAY, 12))
        self.core_diagnostic_button = QPushButton("Test Wallet Gateway connection (no wallet funds required)")
        self.core_diagnostic_button.clicked.connect(self.diagnose_local_core)
        core_card.layout().addWidget(self.core_diagnostic_button)
        self.core_diagnostic_status = label("Core connection not tested.", 13, True)
        core_card.layout().addWidget(self.core_diagnostic_status)
        core_card.layout().addWidget(label(
            "Diagnostic checks network status and genesis hash. It never accesses wallet keys, "
            "sends transactions, or changes Core settings.", 12, muted=True))
        self.core_check_button = QPushButton("Verify all explorer UTXOs with Wallet Gateway")
        self.core_check_button.clicked.connect(self.verify_local_core)
        core_card.layout().addWidget(self.core_check_button)
        self.core_check_status = label("No Wallet Gateway verification performed.", 13, True)
        core_card.layout().addWidget(self.core_check_status)
        layout.addWidget(core_card)
        core_card.setVisible(False)
        self.show_core_tools.toggled.connect(core_card.setVisible)
        layout.addStretch()
        scroll.setWidget(w)
        return scroll

    def password_dialog(self, title, confirm=False):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        form = QFormLayout(dialog)
        password = QLineEdit()
        password.setEchoMode(QLineEdit.Password)
        form.addRow("Password (12+ characters):", password)
        repeated = None
        if confirm:
            repeated = QLineEdit()
            repeated.setEchoMode(QLineEdit.Password)
            form.addRow("Confirm password:", repeated)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        if dialog.exec_() != QDialog.Accepted:
            return None
        value = password.text()
        if len(value) < 12 or (repeated is not None and repeated.text() != value):
            QMessageBox.warning(self, "Password error", "Use 12+ characters and matching passwords.")
            return None
        return value

    def save_test_wallet(self, wif, password):
        # Generate and encrypt once; retry only the destination filename.
        vault = encrypt_wif(wif, password)
        suggested = ""
        while True:
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save encrypted wallet", suggested, "Floofy vault (*.floofvault)")
            if not filename:
                return False
            path = Path(filename)
            if path.suffix.lower() != ".floofvault":
                path = path.with_suffix(".floofvault")
            suggested = str(path)
            if path.exists():
                QMessageBox.warning(
                    self, "File exists",
                    "This vault already exists. Please choose another filename. "
                    "Existing vaults are never overwritten.")
                continue
            try:
                save_vault(path, vault)
            except FileExistsError:
                QMessageBox.warning(
                    self, "File exists",
                    "Another file now uses this name. Choose another filename.")
                continue
            return path

    def activate_wallet(self, path, address):
        self.wallet_generation += 1
        self.last_signed_result = None
        self.clear_send_preview()
        self.utxo_revision += 1
        self.reported_utxos = None
        self.core_verified_snapshot = None
        self.utxo_page_complete = False
        self.wallet_address = address
        self.active_vault_path = str(path)
        self.history_address.setText("Wallet: " + address)
        self.dashboard_address.setText(address)
        self.switch_history_mode("wallet")
        self.clear_history()
        self.history_note.setText("Loading confirmed transactions…")
        self.wallet_status.setText("Unlocked wallet: " + address)
        self.update_receive()
        self.show_page("Dashboard")

    def create_wallet(self):
        if QMessageBox.warning(self, "Experimental mainnet wallet",
                "Create a new wallet on FloofyChain mainnet? Use a disposable wallet and small test amounts only. "
                "You must record the recovery WIF offline.",
                QMessageBox.Ok | QMessageBox.Cancel) != QMessageBox.Ok:
            return
        password = self.password_dialog("Create new wallet", confirm=True)
        if password is None:
            return
        try:
            wif, address = generate_wallet()
            path = self.save_test_wallet(wif, password)
            if path:
                if self.recovery_dialog(wif, address):
                    self.activate_wallet(path, address)
                else:
                    self.show_page("Welcome")
        except (OSError, ValueError, VaultError) as exc:
            QMessageBox.warning(self, "Wallet error", str(exc))

    def import_wallet(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Import existing wallet (WIF)")
        form = QFormLayout(dialog)
        field = QLineEdit()
        field.setEchoMode(QLineEdit.Password)
        form.addRow("WIF private key:", field)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        if dialog.exec_() != QDialog.Accepted:
            return
        wif = field.text().strip()
        try:
            address_from_wif(wif)
        except ValueError:
            QMessageBox.warning(self, "Invalid WIF", "Invalid FloofyChain mainnet WIF.")
            return
        password = self.password_dialog("Encrypt imported WIF", confirm=True)
        if password is None:
            return
        try:
            path = self.save_test_wallet(wif, password)
            if path:
                self.activate_wallet(path, address_from_wif(wif))
        except (OSError, ValueError, VaultError) as exc:
            QMessageBox.warning(self, "Wallet error", str(exc))

    def open_wallet(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Open encrypted wallet", "", "Floofy vault (*.floofvault)")
        if not filename:
            return
        password = self.password_dialog("Unlock wallet")
        if password is None:
            return
        try:
            vault = load_vault(filename)
            wif = decrypt_wif(vault, password)
            address = address_from_wif(wif)
            del wif
            self.activate_wallet(filename, address)
        except (OSError, ValueError, VaultError) as exc:
            QMessageBox.warning(self, "Cannot unlock", str(exc))

    def lock_wallet(self):
        self.wallet_generation += 1
        self.wallet_refresh_queued = False
        self.last_signed_result = None
        self.clear_send_preview()
        self.utxo_revision += 1
        self.wallet_address = None
        self.active_vault_path = None
        self.reported_utxos = None
        self.core_verified_snapshot = None
        self.utxo_page_complete = False
        self.history_address.setText("No wallet unlocked")
        self.clear_history()
        self.history_note.setText("Wallet locked; history cleared.")
        self.wallet_status.setText("Wallet locked")
        self.update_receive()
        self.dashboard_address.clear()
        self.public_address_input.clear()
        self.switch_history_mode("wallet")
        self.balance_label.setText("— FLOOF")
        self.show_projection(None)
        self.received_label.setText("—")
        self.txcount_label.setText("—")
        self.activity.setText("No address loaded yet.")
        self.utxo_count.setText("UTXOs: —")
        self.status.setText("Wallet locked.")
        self.send_destination.clear()
        self.send_amount.clear()
        self.send_fee.setText("Unavailable — UTXOs and fee rate not verified")
        self.send_feedback.setText("Wallet locked. Transaction preview only.")
        self.send_utxo_status.setText("UTXO data: not loaded or verified")
        self.coin_preview.setText("Automatic coin-selection preview: wallet locked.")
        self.show_page("Welcome")

    def make_simple_page(self, title, description):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(36, 36, 36, 36)
        layout.addWidget(label(title, 26, True))
        layout.addWidget(label(description, 14, muted=True))
        layout.addStretch()
        return w

    def show_page(self, name):
        if self.wallet_address is None and name != "Welcome":
            name = "Welcome"
        index = ("Welcome", "Dashboard", "Receive", "Send", "History", "Settings").index(name)
        for button in self.nav.values():
            button.setVisible(self.wallet_address is not None)
        self.pages.setCurrentIndex(index)
        if name in ("Dashboard", "History") and self.wallet_address and not (name == "History" and self.history_mode == "public"):
            self.load_address(self.wallet_address, "wallet")
        for key, button in self.nav.items():
            button.setObjectName("selected" if key == name else "")
            button.style().unpolish(button)
            button.style().polish(button)

    def load_address(self, address, mode="wallet"):
        address = address.strip()
        if not validate_address(address):
            QMessageBox.warning(self, "Invalid address", "Enter a valid FloofyChain mainnet address.")
            return
        if self.thread is not None:
            if mode == "wallet" and address == self.wallet_address:
                self.wallet_refresh_queued = True
            return
        self.requested_generation = self.wallet_generation
        self.status.setText("Loading explorer data…")
        self.requested_address = address
        self.requested_mode = mode
        self.thread = QThread()
        self.worker = AddressWorker(address, True if mode == "wallet" else None)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.loaded)
        self.worker.failed.connect(self.load_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.finished.connect(self.cleanup_worker)
        self.thread.start()

    def cleanup_worker(self):
        self.thread = None
        self.worker = None
        if self.wallet_refresh_queued:
            self.wallet_refresh_queued = False
            if self.wallet_address:
                self.load_address(self.wallet_address, "wallet")

    def show_projection(self, projection):
        self.pending_outgoing_label.hide()
        self.projected_balance_label.hide()
        if projection is None:
            return
        debit, projected = projection
        if debit is not None:
            self.pending_outgoing_label.setText(f"Pending outgoing: −{debit:.8f} FLOOF")
            self.pending_outgoing_label.show()
        self.projected_balance_label.setText(
            f"Projected balance: {projected:.8f} FLOOF" if projected is not None
            else "Projected balance: awaiting verification")
        self.projected_balance_label.show()

    def loaded(self, summary, history, utxos, has_more):
        requested = self.requested_address
        mode = self.requested_mode
        if mode == "public":
            if self.history_mode == "public" and requested == self.public_address_input.text().strip():
                self.populate_history(history, summary.txcount)
            return
        if self.requested_generation != self.wallet_generation or requested != self.wallet_address or self.wallet_address is None:
            return
        if self.history_mode == "wallet":
            self.populate_history(history, summary.txcount)
        self.balance_label.setText(f"{summary.balance:.8f} FLOOF")
        received = net_received_total(history, summary.txcount)
        self.received_label.setText(f"{received:.8f}" if received is not None else "—")
        self.received_label.setToolTip("Net incoming credits; excludes change. Unavailable if history is incomplete.")
        self.txcount_label.setText(str(summary.txcount))
        self.utxo_count.setText(f"Explorer UTXOs across reported pages: {len(utxos)} (spendability not verified)")
        if self.reported_utxos != tuple(utxos) or self.utxo_page_complete != (not has_more):
            self.utxo_revision += 1
            self.clear_send_preview()
        self.reported_utxos = tuple(utxos)
        self.core_verified_snapshot = None
        self.utxo_page_complete = not has_more
        if has_more:
            self.send_utxo_status.setText(
                f"Explorer reports {len(utxos)} UTXO(s) on first page; more pages exist.")
            self.coin_preview.setText(
                "Automatic selection unavailable: explorer UTXO pagination is incomplete.")
        else:
            self.send_utxo_status.setText(
                f"Explorer reports {len(utxos)} UTXO(s) across all reported pages. "
                "Spendability NOT verified.")
            self.coin_preview.setText(
                "Explorer pagination complete within safety limits; "
                "enter an amount and click Preview. Spendability NOT verified.")
        try:
            journal = SubmissionJournal()
            self.show_projection(outgoing_projection(summary, history, journal.transactions(self.wallet_address)))
            history = journal.merge(self.wallet_address, history)
        except (OSError, sqlite3.Error):
            self.show_projection((None, None))
        if not history:
            self.activity.setText("No confirmed transactions in the first page.")
        else:
            lines = []
            for tx in history[:5]:
                when = datetime.fromtimestamp(tx.timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                lines.append(f"{escape(when)}&nbsp;&nbsp;&nbsp;&nbsp;{escape(tx.txid[:12])}…&nbsp;&nbsp;&nbsp;&nbsp;{amount_html(tx.amount)}&nbsp;&nbsp;{escape(getattr(tx, "state", "Confirmed" if tx.block_height else "Pending"))}")
            self.activity.setText("<br><br>".join(lines))
        self.status.setText(f"Explorer: {summary.source} • Read-only • Data may be stale")

    def load_failed(self, error):
        if self.requested_mode == "public":
            if self.history_mode == "public":
                self.history_note.setText("Could not load explorer history: " + error)
        elif self.requested_generation == self.wallet_generation and self.requested_address == self.wallet_address:
            self.status.setText("Could not load wallet data: " + error)
            self.show_projection((None, None))
            self.utxo_revision += 1
            self.reported_utxos = None
            self.core_verified_snapshot = None
            self.utxo_page_complete = False
            self.send_utxo_status.setText("UTXO data unavailable — fee cannot be estimated")
            self.coin_preview.setText("Automatic coin-selection preview: explorer data unavailable.")
            if self.history_mode == "wallet":
                self.populate_history([], 0)
                self.history_note.setText("Explorer unavailable — showing local submissions only.")


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = WalletWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
