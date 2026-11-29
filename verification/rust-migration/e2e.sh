#!/bin/bash
set -u
B=http://localhost
J=$(mktemp); rm -f $J
until curl -sf $B/catalogue >/dev/null; do sleep 2; done
sleep 5
echo "## health"; for h in carts orders shipping queue-master; do echo "$h: $(docker run --rm --network ${PROJECT:-rust}_default curlimages/curl:8.11.1 -s http://$h/health 2>/dev/null)"; done
echo; echo "## catalogue (real seeded data)"; curl -s "$B/catalogue?size=3" | python3 -c 'import json,sys; [print(" ",i["name"],i["price"],i["id"]) for i in json.load(sys.stdin)]'
echo; echo "## login as seeded user 'user'"; curl -s -c $J -b $J -o /dev/null -w "HTTP %{http_code}\n" -u user:password $B/login
echo "## empty cart"; curl -s -c $J -b $J -o /dev/null -w "HTTP %{http_code}\n" -X DELETE $B/cart
ID=$(curl -s "$B/catalogue?size=20" | python3 -c 'import json,sys; print([i for i in json.load(sys.stdin) if i["name"]=="Colourful"][0]["id"])')
echo "## add 2x Colourful ($ID) to cart"; for n in 1 2; do curl -s -c $J -b $J -o /dev/null -w "HTTP %{http_code}\n" -H 'Content-Type: application/json' -d "{\"id\":\"$ID\"}" $B/cart; done
echo "## cart contents"; curl -s -c $J -b $J $B/cart; echo
echo "## place order"; curl -s -c $J -b $J -w "\nHTTP %{http_code}\n" -X POST $B/orders | python3 -c 'import sys; d=sys.stdin.read(); print(d[:600])'
echo "## order history"; curl -s -c $J -b $J $B/orders | python3 -c 'import json,sys; o=json.load(sys.stdin); print("  orders for this user:",len(o)); x=o[-1]; print("  latest:",x["_links"]["self"]["href"],x["date"],"total=",x["total"],"items=",len(x["items"]))'
echo "## cart after order"; curl -s -c $J -b $J $B/cart; echo
sleep 2
echo "## queue-master received:"; docker logs ${PROJECT:-rust}-queue-master-1 2>&1 | grep -i "shipment" | tail -3
echo "## orders-db document count:"; docker exec ${PROJECT:-rust}-orders-db-1 mongo --quiet data --eval 'db.customerOrder.count()'
