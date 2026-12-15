"""Simulator adapter contracts and implementations."""

from abc import ABC, abstractmethod


class SimulatorAdapter(ABC):
    """Lifecycle boundary for a simulator or waveform source."""

    @abstractmethod
    def validate_input(self, request): ...

    @abstractmethod
    def prepare(self, request, workspace): ...

    @abstractmethod
    def execute(self, prepared): ...

    @abstractmethod
    def parse_results(self, execution): ...

    def cleanup(self, workspace):
        """Release adapter resources; run folders are retained as evidence."""
