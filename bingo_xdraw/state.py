"""Thread-safe game state shared between the GUI (main thread) and the
read-only web server (background thread).

The pure list operations live in bingo_xdraw.utils; this class owns the two
lists and serializes every mutation/snapshot with a lock so the HTTP handler
never sees a half-updated list.
"""

import threading
from typing import Dict, List, Optional, Tuple

from bingo_xdraw.utils import add_number, cancel_withdraw, withdraw_number


class GameState:
    def __init__(self, bingo_numbers: Optional[List[int]] = None,
                 withdrawn_numbers: Optional[List[int]] = None) -> None:
        self._lock = threading.Lock()
        self._bingo_numbers: List[int] = list(bingo_numbers or [])
        self._withdrawn_numbers: List[int] = list(withdrawn_numbers or [])

    # -- mutations (GUI thread) -------------------------------------------

    def withdraw(self) -> Optional[int]:
        with self._lock:
            return withdraw_number(self._bingo_numbers, self._withdrawn_numbers)

    def cancel_withdraw(self) -> Optional[int]:
        with self._lock:
            return cancel_withdraw(self._bingo_numbers, self._withdrawn_numbers)

    def add_number(self, number: int) -> Tuple[bool, str]:
        with self._lock:
            return add_number(self._bingo_numbers, self._withdrawn_numbers, number)

    def reset(self, max_bingo_number: int) -> None:
        with self._lock:
            self._bingo_numbers = list(range(1, max_bingo_number + 1))
            self._withdrawn_numbers = []

    # -- reads (GUI thread and web server thread) --------------------------

    @property
    def bingo_numbers(self) -> List[int]:
        with self._lock:
            return list(self._bingo_numbers)

    @property
    def withdrawn_numbers(self) -> List[int]:
        with self._lock:
            return list(self._withdrawn_numbers)

    def snapshot(self) -> Dict:
        """Consistent point-in-time copy of the whole game state."""
        with self._lock:
            return {
                "last_withdrawn": self._withdrawn_numbers[-1] if self._withdrawn_numbers else None,
                "withdrawn_numbers": list(self._withdrawn_numbers),
                "bingo_numbers": list(self._bingo_numbers),
                "available_count": len(self._bingo_numbers),
                "withdrawn_count": len(self._withdrawn_numbers),
                "total_count": len(self._bingo_numbers) + len(self._withdrawn_numbers),
            }
