import threading
import time
from collections.abc import Callable


class SnowflakeIdGenerator:
    """生成兼容 Java 常见雪花算法的 64 位数字主键。

    CRM 业务表里近期数据主要是 19 位数字 ID，时间戳部分符合雪花算法。
    这里用于测试项目的新增数据，避免继续使用 AI 会话里的 uuid 风格 ID。
    """

    twepoch = 1_288_834_974_657
    worker_id_bits = 10
    sequence_bits = 12
    max_worker_id = (1 << worker_id_bits) - 1
    sequence_mask = (1 << sequence_bits) - 1
    worker_id_shift = sequence_bits
    timestamp_left_shift = sequence_bits + worker_id_bits

    def __init__(self, worker_id: int = 1, clock_ms: Callable[[], int] | None = None) -> None:
        if worker_id < 0 or worker_id > self.max_worker_id:
            raise ValueError(f"worker_id 必须在 0 到 {self.max_worker_id} 之间")
        self.worker_id = worker_id
        self.clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self._lock = threading.Lock()
        self._last_timestamp = -1
        self._sequence = 0

    def next_id(self) -> str:
        """返回字符串形式的雪花 ID，方便直接写入 varchar 主键字段。"""
        with self._lock:
            timestamp = self.clock_ms()
            if timestamp < self._last_timestamp:
                raise RuntimeError("系统时钟回拨，暂时不能生成雪花 ID")

            if timestamp == self._last_timestamp:
                self._sequence = (self._sequence + 1) & self.sequence_mask
                if self._sequence == 0:
                    timestamp = self._wait_next_millisecond(timestamp)
            else:
                self._sequence = 0

            self._last_timestamp = timestamp
            numeric_id = (
                ((timestamp - self.twepoch) << self.timestamp_left_shift)
                | (self.worker_id << self.worker_id_shift)
                | self._sequence
            )
            return str(numeric_id)

    def extract_timestamp_ms(self, snowflake_id: int) -> int:
        """从雪花 ID 中反解毫秒时间戳，用于测试和排查数据。"""
        return (snowflake_id >> self.timestamp_left_shift) + self.twepoch

    def extract_worker_id(self, snowflake_id: int) -> int:
        """从雪花 ID 中反解 worker_id，用于确认生成来源。"""
        return (snowflake_id >> self.worker_id_shift) & self.max_worker_id

    def _wait_next_millisecond(self, current_timestamp: int) -> int:
        """同一毫秒序列号耗尽时等待下一毫秒。"""
        timestamp = self.clock_ms()
        while timestamp <= current_timestamp:
            timestamp = self.clock_ms()
        return timestamp
