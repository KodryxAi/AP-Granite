#!/usr/bin/env python3
"""Base agent class for all poultry supply chain agents."""

import os, json
from datetime import datetime, timedelta
from pathlib import Path


class BaseAgent:
    """Every agent inherits from this."""

    def __init__(self, name, data_dir, memory_dir):
        self.name = name
        self.data_dir = Path(data_dir)
        self.memory_dir = Path(memory_dir)
        self.memory_file = self.memory_dir / f"{name}_memory.json"
        self._local_memory = self._load_memory()

    def _load_memory(self):
        if self.memory_file.exists():
            with open(self.memory_file) as f:
                return json.load(f)
        return {"runs": [], "accuracy": 0.0, "last_refined": None}

    def _save_memory(self):
        with open(self.memory_file, "w") as f:
            json.dump(self._local_memory, f, indent=2, default=str)

    def get_priority(self, context):
        """Return priority score 0-100. Higher = run first."""
        return 50

    def run(self, context, retry=False):
        """Execute agent logic. Override in subclass."""
        raise NotImplementedError

    def _log_run(self, result):
        self._local_memory["runs"].append({
            "timestamp": datetime.now().isoformat(),
            "result_summary": str(result)[:100],
        })
        self._local_memory["runs"] = self._local_memory["runs"][-100:]
        self._save_memory()

    def _load_csv(self, filename, date_col="date"):
        import csv
        path = self.data_dir / filename
        if not path.exists():
            return []
        rows = []
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
        return rows
