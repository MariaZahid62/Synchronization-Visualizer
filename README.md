# Synchronization Visualizer
Interactive multithreaded Operating Systems simulation - Bahria University, CSC 320 (Operating Systems), Semester Project.

Real Python threads, `Lock`s, `Semaphore`s and `Condition` variables demonstrate the three classic
synchronization problems, plus deadlock detection, starvation detection, performance comparison and report export.

## Run (VS Code)
```bash
pip install -r requirements.txt        # matplotlib (Tkinter ships with Python on Windows/macOS)
python main.py
# Linux only, if Tkinter is missing:  sudo apt install python3-tk
```
Run the automated tests (no GUI needed):  `python -m unittest discover -s tests -v`

## Project structure
```
main.py                    entry point
core/                      simulation engine - no GUI code
  constants.py             thread states, statuses, log levels
  primitives.py            TrackedLock / TrackedSemaphore (report every wait/acquire/release)
  monitor.py               thread states, ownership, logs, statistics, deadlock + starvation detection
  deadlock.py              wait-for graph + cycle detection (DFS)
  base.py                  BaseSimulation: start/pause/resume/stop/reset, speed, watchdog thread
  producer_consumer.py     Producer-Consumer   (2 semaphores + mutex)
  readers_writers.py       Readers-Writers     (Condition; reader / writer / fair FIFO policies)
  dining_philosophers.py   Dining Philosophers (unsafe / resource ordering / waiter) + recovery
  race_condition.py        shared-counter race with and without a mutex
  benchmark.py             fixed-workload strategy comparison (headless)
  reports.py               CSV / JSON export
gui/                       Tkinter presentation layer
  app.py                   window, sidebar, status bar, 100 ms refresh loop
  base_screen.py           shared layout of the simulation screens
  dashboard.py  pc_screen.py  rw_screen.py  dp_screen.py  race_screen.py
  monitor_screen.py        monitoring dashboard (+ wait-for graph, alerts)
  performance_screen.py    Matplotlib charts, results table, report export
  widgets.py  drawing.py  theme.py
tests/test_synchronization.py
```

## Architecture (report section 8)
`GUI -> Simulation controller (BaseSimulation) -> Simulation modules -> Tracked primitives -> Monitor -> Reports`

* Worker threads never touch Tkinter. The GUI polls `Monitor.snapshot()` every 100 ms (thread-safe copy);
  deadlock/starvation alerts travel from the watchdog thread to the GUI through a `queue.Queue`.
* Every blocking call polls with a 0.1 s timeout, so **Stop** and **deadlock recovery** always work,
  even while all philosophers are deadlocked.

## Requirement coverage
| Requirement | Where |
|---|---|
| Producer-Consumer: bounded buffer, empty/full semaphores, mutex | `core/producer_consumer.py`, Producer-Consumer screen |
| Readers-Writers: locks + condition variable, reader/writer priority, active readers / waiting writers | `core/readers_writers.py`, Readers-Writers screen |
| Dining Philosophers: 5 threads, 5 fork locks, unsafe (deadlock) and safe modes | `core/dining_philosophers.py`, Dining Philosophers screen |
| Deadlock detection (12.4): resource tracking, wait-for graph, cycle search | `core/monitor.py`, `core/deadlock.py`; graph drawn in Monitoring |
| Deadlock prevention / recovery | resource ordering, waiter semaphore, "Resolve deadlock" / auto-recover |
| Starvation detection + prevention (7.1, 12.5) | per-thread wait timers vs configurable threshold; FIFO fair policy; auto-switch to fair on starvation |
| Race condition / mutual exclusion | Race Condition screen |
| Live thread monitoring, resource ownership, semaphore values, event log | thread table on every screen + Monitoring dashboard |
| Start / Pause / Resume / Stop / Reset, speed control | control bar on every simulation screen |
| Performance comparison (7.2): execution time, avg wait, throughput, completed ops, starvation events | Performance & Reports screen |
| Reports (7.3): logs, statistics, configuration as CSV and JSON | Performance & Reports -> Export |

### 12.5 Starvation detection algorithm (for the report)
1. Every time a thread starts waiting for a resource the monitor stores `(resource, start_time)`.
2. The watchdog thread wakes every 250 ms and computes `waited = now - start_time` for every waiting thread.
3. If `waited >= threshold` (configurable) and the thread was not yet flagged in this wait, a starvation event
   is recorded, an alert is raised and the thread is highlighted red.
4. Prevention: the **fair** policy serves threads in FIFO ticket order (readers may still share); with
   *auto-switch* enabled the simulation changes to this policy as soon as starvation is detected.
5. When the thread finally acquires the resource, its flag is cleared and the waiting time is recorded.

## Suggested demo script
1. **Dining Philosophers** -> Strategy *Unsafe* -> Start: all five grab the left fork, red *DEADLOCK* banner and
   alert appear. Press *Resolve deadlock now* (or tick *Auto-recover*). Reset, choose *resource ordering* - no deadlock.
2. **Readers-Writers** -> *Reader priority* -> Start: writers turn red (starving). Switch the policy to *Fair* live.
3. **Race Condition**: run *No lock*, then *Mutex* - compare lost updates in the history table.
4. **Performance & Reports**: *Run all comparisons*, show charts, export CSV/JSON.

## Limitations (report 4.3)
Simulated at application level (no kernel changes). Results depend on the host's thread scheduling; the
benchmark runs at 4x speed. Python's GIL means threads interleave rather than run in parallel, which does not
affect the correctness of the synchronization logic being demonstrated.
