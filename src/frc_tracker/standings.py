"""Turn a list of saved matches into a rankings table."""

from __future__ import annotations

from typing import Any

from .scoring import SIDES


def compute_standings(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank every team that appears in ``matches``.

    Ranking score is average ranking points per match. Ties are broken by average
    match score, then by lower team number. This is a simplified tiebreaker, not
    the full official FIRST sort order (see DESIGN.md).
    """
    teams: dict[int, dict[str, Any]] = {}

    for match in matches:
        result = match["result"]
        for side in SIDES:
            mine = result[side]
            for team in match[side]["teams"]:
                row = teams.setdefault(
                    team,
                    {"team": team, "played": 0, "wins": 0, "losses": 0, "ties": 0,
                     "ranking_points": 0, "score_total": 0, "best_score": 0},
                )
                row["played"] += 1
                row["ranking_points"] += mine["rp"]["total"]
                row["score_total"] += mine["total"]
                row["best_score"] = max(row["best_score"], mine["total"])
                if result["winner"] == "tie":
                    row["ties"] += 1
                elif result["winner"] == side:
                    row["wins"] += 1
                else:
                    row["losses"] += 1

    rows = []
    for row in teams.values():
        played = row["played"]
        rows.append({
            "team": row["team"],
            "played": played,
            "wins": row["wins"],
            "losses": row["losses"],
            "ties": row["ties"],
            "ranking_points": row["ranking_points"],
            "avg_rp": round(row["ranking_points"] / played, 2),
            "avg_score": round(row["score_total"] / played, 1),
            "best_score": row["best_score"],
        })

    rows.sort(key=lambda r: (-r["avg_rp"], -r["avg_score"], r["team"]))

    # Teams level on both numbers share a rank (1, 2, 2, 4 ...).
    for index, row in enumerate(rows):
        previous = rows[index - 1] if index else None
        if previous and (previous["avg_rp"], previous["avg_score"]) == (row["avg_rp"], row["avg_score"]):
            row["rank"] = previous["rank"]
        else:
            row["rank"] = index + 1
    return rows
