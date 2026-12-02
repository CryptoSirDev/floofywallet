"""Safe links to public transaction details."""
import re
from html import escape
from .explorer_client import DEFAULT_BASE_URL


def tx_link_html(txid):
    text = escape(str(txid))
    if not isinstance(txid, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', txid):
        return text
    return f'<a style="color:#0879DF" href="{DEFAULT_BASE_URL}/tx/{txid}">{text}</a>'
