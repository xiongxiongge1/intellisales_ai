from app.utils.snowflake_id import SnowflakeIdGenerator


def test_snowflake_id_contains_current_timestamp_and_worker_id() -> None:
    generator = SnowflakeIdGenerator(worker_id=27, clock_ms=lambda: 1_800_000_000_000)

    generated_id = generator.next_id()

    numeric_id = int(generated_id)
    assert generated_id.isdigit()
    assert generator.extract_timestamp_ms(numeric_id) == 1_800_000_000_000
    assert generator.extract_worker_id(numeric_id) == 27


def test_snowflake_id_is_monotonic_when_created_in_same_millisecond() -> None:
    generator = SnowflakeIdGenerator(worker_id=3, clock_ms=lambda: 1_800_000_000_000)

    first_id = int(generator.next_id())
    second_id = int(generator.next_id())

    assert second_id > first_id
