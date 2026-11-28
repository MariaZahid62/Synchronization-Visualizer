"""Shared constants: thread states, simulation statuses and log levels."""


class ThreadState:
    NEW = "New"
    THINKING = "Thinking"
    HUNGRY = "Hungry"
    EATING = "Eating"
    RUNNING = "Running"
    WAITING = "Waiting"
    CRITICAL = "Critical Section"
    TERMINATED = "Terminated"


class SimStatus:
    IDLE = "Idle"
    RUNNING = "Running"
    PAUSED = "Paused"
    STOPPED = "Stopped"
    FINISHED = "Finished"


class Level:
    INFO = "INFO"
    SYNC = "SYNC"
    WARN = "WARN"
    ALERT = "ALERT"
