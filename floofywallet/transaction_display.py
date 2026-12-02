"""Shared amount presentation for dashboard and history."""

def amount_html(amount):
    color = "#21864B" if amount > 0 else ("#B44A4A" if amount < 0 else "#6283A3")
    value = f"{amount:+.8f}" if amount else "0.00000000"
    return f'<span style="color: {color};">{value} FLOOF</span>'
