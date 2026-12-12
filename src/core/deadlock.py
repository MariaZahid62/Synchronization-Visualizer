"""Wait-for graph construction and cycle detection (deadlock detection, section 12.4).

A *wait-for graph* has one node per thread.  An edge  A -> B  means
"thread A is waiting for a resource that thread B currently holds".
With exclusive resources, a cycle in this graph is a deadlock.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

Graph = Dict[str, List[str]]


def build_wait_for_graph(
    holders: Dict[str, Iterable[str]],
    waiting: Dict[str, Tuple[str, float]],
) -> Tuple[Graph, Dict[Tuple[str, str], str]]:
    """Return (graph, edge_labels).

    holders : resource -> set of threads that currently hold it
    waiting : thread   -> (resource it waits for, time the wait started)
    edge_labels maps (waiter, holder) -> name of the resource causing the edge.
    """
    graph: Graph = {}
    labels: Dict[Tuple[str, str], str] = {}
    for thread, (resource, _since) in waiting.items():
        for holder in holders.get(resource, ()):
            if holder != thread:
                graph.setdefault(thread, []).append(holder)
                labels[(thread, holder)] = resource
    return graph, labels


def find_cycle(graph: Graph) -> Optional[List[str]]:
    """Depth-first search; returns the nodes of the first cycle found, or None."""
    WHITE, GRAY, BLACK = 0, 1, 2
    colour: Dict[str, int] = {}
    stack: List[str] = []

    def dfs(node: str) -> Optional[List[str]]:
        colour[node] = GRAY
        stack.append(node)
        for nxt in graph.get(node, ()):
            state = colour.get(nxt, WHITE)
            if state == GRAY:                       # back-edge  ->  cycle
                return stack[stack.index(nxt):]
            if state == WHITE:
                found = dfs(nxt)
                if found:
                    return found
        stack.pop()
        colour[node] = BLACK
        return None

    for start in list(graph):
        if colour.get(start, WHITE) == WHITE:
            cycle = dfs(start)
            if cycle:
                return cycle
    return None
