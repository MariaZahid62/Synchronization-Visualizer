"""Headless runner: reads a JSON input file, runs one simulation, writes a JSON result.

Usage: python3 src/cli.py samples/input/<file>.json samples/output/<file>.json
"""
import json
import sys

from core.dining_philosophers import DiningPhilosophersSimulation
from core.producer_consumer import ProducerConsumerSimulation
from core.race_condition import RaceConditionSimulation
from core.readers_writers import ReadersWritersSimulation

SIMS = {"producer_consumer": ProducerConsumerSimulation, "readers_writers": ReadersWritersSimulation,
        "dining_philosophers": DiningPhilosophersSimulation, "race_condition": RaceConditionSimulation}


def main(source, target):
    with open(source, encoding="utf-8") as fh:
        config = json.load(fh)
    sim = SIMS[config.pop("simulation")](**config)
    sim.start()
    finished = sim.done_event.wait(60)
    result = sim.stats()
    result["finished"] = finished
    sim.stop()
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    print(f"{source} -> {target}: {result['notes']}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
