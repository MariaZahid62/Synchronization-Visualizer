# Synchronization Visualizer
Interactive multithreaded Operating Systems simulation in Python - Bahria University, CSC 320 (Operating Systems), Semester Project.

## Group members
| Name | Roll no. |
|---|---|
| Usman Ahmed | 134 |
| Maria Zahid | 062 |

Instructor Name: [Sabira Feroz]

## Build and run (Ubuntu 22.04+)
```bash
sudo apt install make python3-tk python3-matplotlib python3-pil.imagetk
make            # check that all sources compile
make test       # automated tests
make run        # open the application
make samples    # run samples/input/*.json, write results to samples/output/
```

## Project structure
```
Makefile  README.md  requirements.txt
src/main.py     GUI entry point
src/cli.py      headless runner for the sample files
src/core/       simulation engine (threads, locks, semaphores, detection)
src/gui/        Tkinter screens
tests/          automated tests
samples/        sample input and output
docs/           report, slides, diagrams, contribution table
```
There is no `include/` folder because Python has no header files.

## Architecture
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
