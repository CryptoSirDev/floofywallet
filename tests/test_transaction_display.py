from decimal import Decimal
from floofywallet.transaction_display import amount_html

def test_received_amount():
    assert amount_html(Decimal("10")) == '<span style="color: #21864B;">+10.00000000 FLOOF</span>'

def test_sent_amount():
    assert amount_html(Decimal("-1.00227")) == '<span style="color: #B44A4A;">-1.00227000 FLOOF</span>'

def test_neutral_amount():
    assert amount_html(Decimal("-0")) == '<span style="color: #6283A3;">0.00000000 FLOOF</span>'
