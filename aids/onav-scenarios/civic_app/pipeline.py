"""A small batch pipeline over records."""
from dataclasses import dataclass, field


@dataclass
class PipelineSettings:
    """How a batch runs."""
    batch_size: int = 100
    skip_sources: list[str] = field(default_factory=list)


def batches(items: list, settings: PipelineSettings) -> list[list]:
    """Items in batches of settings.batch_size, the last one possibly shorter."""
    size = max(1, settings.batch_size)
    return [items[i:i + size] for i in range(0, len(items), size)]
