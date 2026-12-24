"""Export CSV simple pour le journal de trades AURELIS."""
import csv
from pathlib import Path

def export_trades_csv(trades: list[dict], out_path: str = "aurelis_trades_export.csv") -> Path:
    path = Path(out_path)
    fieldnames = ["time_gmt1", "ticket", "strategy", "symbol", "side", "lot", "pnl_usd"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for t in trades:
            writer.writerow({k: t.get(k, "") for k in fieldnames})
    return path
