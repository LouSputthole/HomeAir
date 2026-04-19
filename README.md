# Cellar Direct

A user-facing wine ordering site for vineyard-direct Italian and French wines, shipped to the US.

## Running locally

It's a static site — open `index.html` in a browser, or serve the directory:

```bash
python3 -m http.server 8000
# then visit http://localhost:8000
```

## Structure

- `index.html` — home (hero, regions, featured wines, how it works)
- `catalog.html` — browse with country / region / varietal / price filters
- `wine.html` — single wine detail page (`wine.html?id=<id>`)
- `cart.html` — cart with localStorage persistence
- `checkout.html` — shipping, payment, age verification
- `confirmation.html` — order confirmation
- `request.html` — custom wine request form
- `data.js` — sample wine catalog (placeholder until we wire up a backend)
- `app.js` — shared cart, header/footer, age gate
- `styles.css` — theme

## Next up (not yet built)

- Vineyard/producer admin flow — intake, pricing, inventory, order routing
- Real backend (orders, requests, payments, shipping integration)
- Payment processor (Stripe with delayed capture)
- Compliance: state-by-state shipping rules, licensing, carrier handoff
