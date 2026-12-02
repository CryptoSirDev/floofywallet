from decimal import Decimal as D
from floofywallet.explorer_client import AddressTransaction, net_received_total

def tx(i, amount, received, sent):
    return AddressTransaction(str(i)*64, 1, 1, D(amount), D(received), D(sent))

def test_change_is_not_income():
    rows = [tx(1,'10','10','0'), tx(2,'-1.00227','8.99773','10')]
    assert net_received_total(rows,2) == D('10')

def test_incomplete_or_duplicate_history_is_unknown():
    row = tx(1,'10','10','0')
    assert net_received_total([row],2) is None
    assert net_received_total([row,row],2) is None

def test_empty_and_neutral():
    assert net_received_total([],0) == D('0')
    assert net_received_total([tx(1,'0','10','10')],1) == D('0')
