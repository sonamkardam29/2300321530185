# Stage 1

## Problem Statement
Users lose track of important notifications due to high volume. We need a **Priority Inbox** that always surfaces the top *n* most important unread notifications first.

---

## Priority Definition

Priority is determined by two factors:

| Factor   | Rule                              | Values                        |
|----------|-----------------------------------|-------------------------------|
| **Type** | Placement > Result > Event        | 3 / 2 / 1                     |
| **Recency** | More recent = higher priority  | POSIX timestamp (epoch float) |

### Score Formula

```
priority_score = type_weight × 10¹² + timestamp_epoch
```

The large multiplier (`10¹²`) guarantees that **type always dominates**. Within the same type, recency breaks ties. This matches the stated requirement: *"placement > result > event"* with recency as secondary factor.

**Example (n = 10):**

| Rank | Type      | Message                       | Timestamp           | Score               |
|------|-----------|-------------------------------|---------------------|---------------------|
| 1    | Placement | CSX Corporation hiring        | 2026-04-22 17:51:18 | 3000001745343078    |
| 2    | Placement | Advanced Micro Devices hiring | 2026-04-22 17:49:42 | 3000001745342982    |
| 3    | Result    | mid-sem                       | 2026-04-22 17:51:30 | 2000001745343090    |
| 4    | Result    | mid-sem                       | 2026-04-22 17:50:54 | 2000001745343054    |
| …    | …         | …                             | …                   | …                   |

---

## Algorithm: Fixed-Size Min-Heap

### Why a heap instead of sort?

| Approach            | Time Complexity | Space Complexity | Streaming? |
|---------------------|-----------------|------------------|------------|
| Sort all + slice    | O(M log M)      | O(M)             | ❌ No      |
| **Fixed-size heap** | **O(M log N)**  | **O(N)**         | **✅ Yes** |

Where `M` = total notifications, `N` = desired top count.

### How it works

1. Maintain a **min-heap** of size at most `N`.
2. For each incoming notification, push it onto the heap (`-score` so Python's min-heap behaves as a max-priority queue).
3. If heap size exceeds `N`, pop the item with the **lowest priority** (cheapest O(log N) operation).
4. After all notifications are processed, the heap contains exactly the top-N items.
5. Extract and reverse to get descending order.

### Handling continuous incoming notifications

Because this is a **streaming algorithm**, new notifications can be pushed one by one without reprocessing the historical list. The heap always holds the current top-N regardless of how many total items have been seen.

```
Incoming stream → push(−score, notif) → if len > N: pop_min
                                       ↑ heap size stays ≤ N forever
```

This is O(log N) per notification — constant memory regardless of stream length.

---

## Running the Script

```bash
# Top 10 (default)
python priority_inbox.py

# Top 15
python priority_inbox.py 15
```

**Requirements:** Python 3.10+, no third-party libraries (uses only `heapq`, `json`, `urllib.request`).

---

## File Structure

```
notification_app_be/
└── priority_inbox.py   — main script
```

---

## Assumptions

- The API is accessible at `http://4.224.186.213/evaluation-service/notifications`.
- All notifications are treated as **unread** (no read-state persisted — DB not required per spec).
- Timestamps are in UTC (`YYYY-MM-DD HH:MM:SS` format).
- `n` defaults to 10 and can be overridden via CLI argument.