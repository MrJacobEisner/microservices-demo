#!/bin/bash
# End-to-end API flow through edge-router: login, add to cart, checkout, list orders.
set -e
H=${HOST:-http://localhost}
J=$(mktemp)
fail(){ echo "FAIL: $*"; exit 1; }
curl -sf -c $J -b $J -u user:password $H/login >/dev/null || fail login
ITEM=$(curl -sf $H/catalogue | python3 -c 'import sys,json;print(min(json.load(sys.stdin),key=lambda s:s["price"])["id"])')
curl -sf -c $J -b $J -XDELETE $H/cart >/dev/null || true
curl -sf -c $J -b $J -H 'Content-Type: application/json' -d "{\"id\":\"$ITEM\"}" $H/cart >/dev/null || fail add-to-cart
curl -sf -c $J -b $J -H 'Content-Type: application/json' -d "{\"id\":\"$ITEM\"}" $H/cart >/dev/null || fail add-to-cart2
CART=$(curl -sf -c $J -b $J $H/cart); echo "cart: $CART"
echo "$CART" | python3 -c 'import sys,json;c=json.load(sys.stdin);assert c and c[0]["quantity"]==2, c' || fail cart-quantity
ORDER=$(curl -s -w '\n%{http_code}' -c $J -b $J -XPOST $H/orders); echo "order: $ORDER"
echo "$ORDER" | tail -1 | grep -q '^20[01]$' || fail checkout
ORDERS=$(curl -sf -c $J -b $J $H/orders); echo "orders count: $(echo "$ORDERS" | python3 -c 'import sys,json;print(len(json.load(sys.stdin)))')"
echo "cart after checkout: $(curl -sf -c $J -b $J $H/cart)"
echo PASS
