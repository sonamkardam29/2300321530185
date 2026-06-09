"""
Priority Inbox — Stage 1
Fetches notifications from the API and returns the top-N highest-priority unread notifications.

Priority Score Formula:
  - Type weight:  Placement = 3, Result = 2, Event = 1
  - Recency:      seconds_since_epoch of the Timestamp (higher = more recent)
  - Final score:  type_weight * 1e12 + timestamp_epoch
    (multiplier keeps type dominance while recency breaks ties within a type)

Efficiency note (handles continuous incoming notifications):
  We use a min-heap of fixed size N. For every incoming notification we push
  it; if the heap exceeds N we pop the smallest. This keeps memory O(N) and
  time O(M log N) for M total notifications — ideal for a stream.
"""

import heapq
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import NamedTuple

# ── Configuration ────────────────────────────────────────────────────────────

API_URL = "http://4.224.186.213/evaluation-service/notifications"
TOP_N   = 10          # change to 15, 20, etc. as needed

TYPE_WEIGHT = {
    "Placement": 3,
    "Result":    2,
    "Event":     1,
}

# ── Data model ───────────────────────────────────────────────────────────────

class Notification(NamedTuple):
    id:        str
    type:      str
    message:   str
    timestamp: str   # raw string from API  "2026-04-22 17:51:30"

# ── Helpers ──────────────────────────────────────────────────────────────────

def parse_timestamp(ts: str) -> float:
    """Return POSIX timestamp (float).  Handles both space and T separators."""
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return 0.0


def priority_score(n: Notification) -> float:
    """Higher score = higher priority."""
    weight  = TYPE_WEIGHT.get(n.type, 0)
    recency = parse_timestamp(n.timestamp)
    return weight * 1e12 + recency


# ── Fetching ─────────────────────────────────────────────────────────────────

def fetch_notifications() -> list[Notification]:
    """GET the notification API and return a list of Notification objects."""
    try:
        with urllib.request.urlopen(API_URL, timeout=10) as resp:
            raw = json.loads(resp.read().decode())
    except urllib.error.URLError as exc:
        print(f"[ERROR] Could not reach API: {exc}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as exc:
        print(f"[ERROR] Invalid JSON from API: {exc}", file=sys.stderr)
        sys.exit(1)

    notifications = raw.get("notifications", [])
    return [
        Notification(
            id        = item["ID"],
            type      = item["Type"],
            message   = item["Message"],
            timestamp = item["Timestamp"],
        )
        for item in notifications
    ]


# ── Core Algorithm ───────────────────────────────────────────────────────────

def top_n_priority(notifications: list[Notification], n: int) -> list[Notification]:
    """
    Return the top-N notifications by priority using a min-heap of size N.

    Why a heap instead of a full sort?
    - Full sort: O(M log M) time, O(M) space — processes everything.
    - Fixed-size min-heap: O(M log N) time, O(N) space.
    When M >> N (thousands of notifications, top 10 wanted) the heap is
    significantly faster and uses far less memory. Critically, it also works
    as a streaming algorithm — new notifications can be pushed one-by-one
    without reprocessing the whole list.

    The heap stores (-score, notification) so Python's min-heap becomes a
    max-priority queue (smallest negative = highest score stays at top).
    """
    heap: list[tuple[float, int, Notification]] = []   # (-score, tiebreak, notif)
    counter = 0  # stable tiebreaker so NamedTuple comparison is never reached

    for notif in notifications:
        score = priority_score(notif)
        heapq.heappush(heap, (-score, counter, notif))
        counter += 1
        if len(heap) > n:
            heapq.heappop(heap)   # remove lowest-priority item

    # Extract in priority order (highest first)
    result = []
    while heap:
        result.append(heapq.heappop(heap)[2])
    result.reverse()
    return result


# ── Display ──────────────────────────────────────────────────────────────────

def display(notifications: list[Notification]) -> None:
    print(f"\n{'─'*62}")
    print(f"  🔔  TOP {len(notifications)} PRIORITY NOTIFICATIONS")
    print(f"{'─'*62}")
    for rank, n in enumerate(notifications, start=1):
        score = priority_score(n)
        print(
            f"  #{rank:<2}  [{n.type:<10}]  {n.message:<25}  "
            f"ts={n.timestamp}  score={score:.0f}"
        )
    print(f"{'─'*62}\n")


# ── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else TOP_N
    print(f"Fetching notifications from {API_URL} …")
    all_notifications = fetch_notifications()
    print(f"Received {len(all_notifications)} notifications total.")
    top = top_n_priority(all_notifications, n)
    display(top)