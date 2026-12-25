#!/usr/bin/env python3
"""Robot des murs d'options (lecture seule). Options GLD (Yahoo, source non officielle) + prix spot de l'or -> murs.json."""
import json, sys, time, datetime as dt, urllib.request
import yfinance as yf

def spot():
    for url, lire in (("https://api.gold-api.com/price/XAU", lambda j: j["price"]),
                      ("https://xaus.com/api/v1/spot", lambda j: j["xau"]["price"])):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "aurelis-murs"})
            p = float(lire(json.load(urllib.request.urlopen(req, timeout=20))))
            if 500 < p < 20000:
                return p
        except Exception as e:
            print("prix indisponible :", url, e)
    sys.exit("Aucun prix de l'or : murs.json inchangé.")

def main():
    gld = yf.Ticker("GLD")
    px = float(gld.history(period="1d", interval="1m")["Close"].dropna().iloc[-1])
    limite = (dt.date.today() + dt.timedelta(days=35)).isoformat()
    calls, puts = {}, {}
    for ech in [e for e in gld.options if e <= limite]:
        ch = gld.option_chain(ech)
        for table, total in ((ch.calls, calls), (ch.puts, puts)):
            for k, oi in zip(table["strike"], table["openInterest"]):
                if oi == oi and oi > 0:
                    total[float(k)] = total.get(float(k), 0) + int(oi)
        time.sleep(1)
    haut = {k: v for k, v in calls.items() if px < k <= px * 1.08}
    bas = {k: v for k, v in puts.items() if px * 0.92 <= k < px}
    if not haut or not bas:
        sys.exit("Positions ouvertes absentes : murs.json inchangé.")
    kh, kb = max(haut, key=haut.get), max(bas, key=bas.get)
    xau = spot()
    out = {"t": int(time.time() * 1000), "xau": round(xau, 2), "hi": round(xau * kh / px, 2), "lo": round(xau * kb / px, 2),
           "oiHi": haut[kh], "oiLo": bas[kb], "src": "GLD"}
    with open("murs.json", "w") as f:
        json.dump(out, f)
    print(out)

main()
